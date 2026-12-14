import json
from contextlib import closing
from dataclasses import replace
from shutil import copyfile
import sqlite3
from unittest.mock import patch

from drift import comparison, lifecycle
from drift.corpus import MANIFEST, CorpusError
from drift.dense import DenseSearch, artifact_path, load_vectors
from drift.embeddings import EmbeddingError
from drift.index import Profile, active_partitions
from drift.query import query
from tests.support import LocalCase, observable
from tests.test_dense import FakeEmbedding, R, record


class CountingEncoder(FakeEmbedding):
    def __init__(self):
        self.indexed = []

    def encode(self, texts, *, query=False):
        if not query:
            self.indexed.extend(texts)
        return super().encode(texts, query=query)


class Lifecycle(LocalCase):
    def candidate(self, *rows, adapter=None, root=None):
        return lifecycle.prepare(MANIFEST, root or self.root, adapter=adapter, fixtures=rows)["generation"]

    def publish(self, *rows, adapter=None, root=None):
        root = root or self.root
        gen = self.candidate(*rows, adapter=adapter, root=root)
        self.switch(gen, adapter=adapter, root=root)
        return gen

    def switch(self, generation=None, *, rollback=False, adapter=None, root=None):
        return lifecycle.switch(root or self.root, generation=generation, rollback=rollback,
                                encoder=adapter.fingerprint if adapter else None)

    def ask(self, profile=Profile.PUBLIC, version=R, method="lexical", adapter=None):
        return observable(query("django", version, "Which default setting is EXAMPLE?",
                                root=self.root, profile=profile, retrieval=method,
                                dense_search=DenseSearch(adapter) if adapter else None))

    def path(self, generation, filename):
        return self.root / generation / filename

    def test_prepare_activate_rollback_and_aba(self):
        first = self.publish()
        row = record(R, "added", "EXAMPLE extra docs", surface="framework")
        second = self.candidate(row)
        stale = self.candidate()
        before = self.ask()
        self.assertEqual(lifecycle.metadata(self.root)["active"], first)
        self.switch(second)
        self.assertNotEqual(self.ask(), before)
        self.assertTrue(self.path(first, f"{R}-public.sqlite").is_file())
        self.switch(rollback=True)
        self.assertEqual(self.ask(), before)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "catalog_changed"):
            self.switch(stale)

    def test_bad_manifest_failed_build_and_interruption_leave_active(self):
        first = self.publish()
        malformed = self.temp / "manifest.json"
        malformed.write_bytes(b"{}")
        with self.assertRaises(CorpusError):
            lifecycle.prepare(malformed, self.root)
        for error in (OSError("disk full"), KeyboardInterrupt()):
            with self.subTest(error=type(error)), patch("drift.lifecycle.write_partition", side_effect=error):
                with self.assertRaises(type(error)):
                    self.candidate(record(R, "new", "change"))
                self.assertEqual(lifecycle.metadata(self.root)["active"], first)
                self.assertFalse(list(self.root.glob(".candidate-*")))
        self.publish(record(R, "new", "change"))
        self.assertEqual(lifecycle.metadata(self.root)["previous"], first)

    def test_corruption_and_sqlite_failure_leave_prior_pointers(self):
        first = self.publish()
        second = self.candidate()
        path = self.path(second, f"{R}-public.sqlite")
        saved = path.read_bytes()
        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db, db:
            stored, = db.execute("SELECT seal FROM prepared_generations WHERE generation=?", (second,)).fetchone()
            db.execute("UPDATE prepared_generations SET seal='{}' WHERE generation=?", (second,))
        with self.assertRaisesRegex(lifecycle.LifecycleError, "invalid_generation_seal"):
            self.switch(second)
        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db, db:
            db.execute("UPDATE prepared_generations SET seal=? WHERE generation=?", (stored, second))
        path.write_bytes(saved + b"corrupt")
        with self.assertRaisesRegex(lifecycle.LifecycleError, "sealed_artifact_mismatch"):
            self.switch(second)
        path.write_bytes(saved)
        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db, db:
            db.execute("""CREATE TRIGGER fail_switch BEFORE INSERT ON active WHEN NEW.release='5.2.0'
                          BEGIN SELECT RAISE(ABORT,'fault'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.switch(second)
        self.assertEqual(lifecycle.metadata(self.root)["active"], first)
        self.assertEqual(set(active_partitions(self.root, Profile.PUBLIC)), {"4.2.0", "5.0.0", "5.2.0"})
        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db, db:
            db.execute("DROP TRIGGER fail_switch")
        self.switch(second)
        self.path(first, "parse.json").write_bytes(b"{}")
        with self.assertRaisesRegex(lifecycle.LifecycleError, "sealed_artifact_mismatch"):
            self.switch(rollback=True)
        self.assertEqual(lifecycle.metadata(self.root)["active"], second)

    def test_comparison_pins_both_sides_while_activation_switches(self):
        self.publish()
        second = self.candidate(record("5.0.0", "new", "USE_TZ example"))
        original = comparison.search_partition
        used = []

        def concurrent_switch(root, entry, *args, **kwargs):
            used.append(entry[0].split("/")[0])
            if len(used) == 1:
                self.switch(second)
            return original(root, entry, *args, **kwargs)

        with patch.object(comparison, "search_partition", side_effect=concurrent_switch):
            compared = comparison.compare("django", "USE_TZ", from_version="4.2", to_version="5.0",
                                          root=self.root, profile=Profile.PUBLIC)
        self.assertEqual(compared["verdict"]["kind"], "changed_value")
        self.assertGreaterEqual(len(used), 2)
        self.assertEqual(len(set(used)), 1)
        self.assertNotEqual(used[0], second)

    def test_incremental_rebuild_parity_and_same_id_modified_text_reencoded(self):
        adapter = CountingEncoder()
        kept = record(R, "keep", "keep unchanged")
        old = record(R, "changed", "normal")
        new = replace(old, snippet="target")
        removed = record(R, "deleted", "gone")
        added = record(R, "added", "fresh")
        self.assertEqual(old.occurrence_id, new.occurrence_id)
        first = self.publish(kept, old, removed, adapter=adapter)
        adapter.indexed.clear()
        metrics = lifecycle.prepare(MANIFEST, self.root, adapter=adapter, fixtures=(kept, new, added))
        second = metrics["generation"]
        self.assertEqual(metrics["parse_releases_reused"], 3)
        self.assertEqual(sum(p["lexical_reused"] for p in metrics["partitions"]), 4)
        self.assertEqual(len(adapter.indexed), 4)
        self.assertEqual(sum(text.endswith("\ntarget") for text in adapter.indexed), 2)
        path = self.path(second, f"{R}-public.vectors.sqlite")
        saved = path.read_bytes()
        copyfile(self.path(first, path.name), path)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "sealed_artifact_mismatch"):
            self.switch(second, adapter=adapter)
        entry = tuple(self.read_candidate(second)["partitions"][f"{R}-public"]["entry"])
        with self.assertRaisesRegex(EmbeddingError, "embeddings_stale"):
            load_vectors(self.root, entry, R, Profile.PUBLIC, adapter, managed=True)
        path.write_bytes(saved)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "incompatible_encoder"):
            self.switch(second)
        self.switch(second, adapter=adapter)

        clean = self.temp / "clean"
        self.publish(kept, new, added, adapter=adapter, root=clean)
        for release, profile in lifecycle.PARTITIONS:
            actual = active_partitions(self.root, profile)[release]
            expected = active_partitions(clean, profile)[release]
            rows, vectors, _ = load_vectors(self.root, actual, release, profile, adapter, managed=True)
            clean_rows, clean_vectors, _ = load_vectors(clean, expected, release, profile, adapter, managed=True)
            self.assertEqual(rows, clean_rows)
            adapter.np.testing.assert_array_equal(vectors, clean_vectors)
            self.assertEqual(actual[1], expected[1])
            if release == R:
                ids = {r["id"] for r in rows}
                self.assertIn(added.occurrence_id, ids)
                self.assertNotIn(removed.occurrence_id, ids)
                self.assertEqual(vectors[next(i for i, r in enumerate(rows) if r["id"] == old.occurrence_id)].tolist(),
                                 [1.0, 0.0])

    def read_candidate(self, generation):
        with closing(sqlite3.connect(self.root / "catalog.sqlite")) as db:
            raw, = db.execute("SELECT seal FROM prepared_generations WHERE generation=?", (generation,)).fetchone()
        return json.loads(raw)

    def test_profile_revocation_and_other_release_are_isolated(self):
        adapter = CountingEncoder()
        text = "EXAMPLE target cache report"
        item = record(R, "visibility", text, surface="framework")
        self.publish(item, adapter=adapter)
        public_before = self.ask(adapter=adapter, method="hybrid")
        internal_before = self.ask(Profile.INTERNAL, adapter=adapter, method="hybrid")
        other_before = self.ask(version="5.2", adapter=adapter, method="hybrid")
        denied = replace(item, access="internal")
        self.publish(denied, adapter=adapter)
        self.assertNotIn(text, json.dumps(self.ask(adapter=adapter, method="hybrid")))
        revoked = lifecycle.metadata(self.root)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "rollback_would_restore_restricted_evidence"):
            self.switch(rollback=True, adapter=adapter)
        self.assertEqual(lifecycle.metadata(self.root), revoked)
        self.assertIn(text, json.dumps(public_before))
        internal_result = self.ask(Profile.INTERNAL, adapter=adapter, method="hybrid")
        self.assertIn(text, json.dumps(internal_result))
        self.assertNotEqual(internal_before, internal_result)
        public_revoked = self.ask(adapter=adapter, method="hybrid")
        another = record("5.0.0", "different", "EXAMPLE unrelated release", surface="framework")
        self.publish(replace(denied, snippet="EXAMPLE target private update"), another, adapter=adapter)
        self.assertEqual(self.ask(adapter=adapter, method="hybrid"), public_revoked)
        self.assertEqual(self.ask(version="5.2", adapter=adapter, method="hybrid"), other_before)
        self.assertIn("private update", json.dumps(self.ask(Profile.INTERNAL, adapter=adapter, method="hybrid")))

    def test_rollback_cannot_restore_moved_private_span_from_mixed_source(self):
        old = record(R, "mixed-source", "EXAMPLE target old", surface="framework")
        sibling = replace(record(R, "mixed-source", "EXAMPLE still public", surface="framework"),
                          start=32, end=52)
        self.publish(old, sibling)
        moved = replace(old, start=64, end=81, access="internal")
        self.assertNotEqual(old.occurrence_id, moved.occurrence_id)
        self.publish(moved, sibling)
        with self.assertRaisesRegex(lifecycle.LifecycleError, "rollback_would_restore_restricted_evidence"):
            self.switch(rollback=True)
