import json
from contextlib import closing
from dataclasses import replace
import shutil
import sqlite3
from unittest.mock import patch

import numpy as np

from drift.corpus import Occurrence, digest
from drift.dense import DenseSearch, artifact_path, build_embeddings, cosine_top, reciprocal_rank
from drift.index import Profile, activate, active_partitions
from drift.query import query
from tests.support import LocalCase, observable


Q = "Which option chooses automatic daylight compensation?"
R = "4.2.0"


class FakeEmbedding:
    dimension = 2
    max_tokens = 10
    fingerprint = "test-embedding-v1"
    np = np

    def encode(self, texts, *, query=False):
        vectors = [(1.0, 0.0) if query or "target" in t else (0.0, 1.0) for t in texts]
        return np.asarray(vectors, dtype=np.float32).reshape(-1, 2), [1 for _ in texts]


def record(release, name, body, *, access="public", applies=None, surface="reference"):
    return Occurrence(release, name, "Synthetic fixture", 1, 0, len(body),
                      body, surface, "test-fixture", applies or release, digest(body.encode()),
                      access=access, project="synthetic", subject="EXAMPLE")


class DenseIsolation(LocalCase):
    def setUp(self):
        super().setUp()
        self.adapter = FakeEmbedding()
        self.public = record(R, "a.txt", "target timezone information")
        self.other = record("5.0.0", "a.txt", self.public.snippet)
        self.private = record(R, "private.txt", "target restricted canary", access="internal")
        self.inapplicable = record(R, "historical.txt", "target obsolete", applies="5.0.0")
        self.template = record(R, "template.txt", "target template only", surface="template")
        self.base = [self.public, self.other, self.inapplicable, self.template]
        self.publish(self.base)

    def publish(self, records, *, embeddings=True):
        activate(records, self.root)
        if embeddings:
            build_embeddings(self.root, self.adapter)

    def ask(self, method="dense", profile=Profile.PUBLIC, selector=R):
        return query("django", selector, Q, root=self.root, retrieval=method, profile=profile,
                     dense_search=DenseSearch(self.adapter))

    def path(self, profile=Profile.PUBLIC):
        return artifact_path(self.root, active_partitions(self.root, profile)[R])

    def test_dense_has_no_bm25_or_exact_symbol_prerequisite(self):
        self.assertEqual(self.ask("lexical")["evidence"], [])
        with patch("drift.query.search_partition", side_effect=AssertionError("lexical search reached")):
            result = self.ask()
        self.assertEqual([e["id"] for e in result["evidence"]], [self.public.occurrence_id])
        self.assertEqual(result["eligible_dense_candidates"], 1)
        other = self.ask(selector="5.0.0")
        self.assertEqual(other["evidence"][0]["id"], self.other.occurrence_id)
        self.assertNotEqual(self.public.occurrence_id, self.other.occurrence_id)

    def test_private_perturbation_has_internal_positive_control(self):
        before = {m: observable(self.ask(m)) for m in ("dense", "hybrid")}
        internal0 = {m: observable(self.ask(m, Profile.INTERNAL)) for m in before}
        self.publish([*self.base, self.private])
        for method in before:
            self.assertEqual(observable(self.ask(method)), before[method])
            internal = observable(self.ask(method, Profile.INTERNAL))
            self.assertNotEqual(internal, internal0[method])
            self.assertIn(self.private.occurrence_id, [e["id"] for e in internal["evidence"]])

    def test_selected_array_never_contains_ineligible_vectors(self):
        self.publish([*self.base, self.private])
        inspected = []
        def inspect(np_module, records, matrix, vector, mode, limit):
            self.assertEqual({row["id"] for row in records},
                             {self.public.occurrence_id, self.template.occurrence_id})
            hits, n = cosine_top(np_module, records, matrix, vector, mode, limit)
            inspected.append(n)
            return hits, n
        with patch("drift.dense.cosine_top", side_effect=inspect):
            response = self.ask()
        self.assertEqual(inspected, [1])
        self.assertEqual([e["id"] for e in response["evidence"]], [self.public.occurrence_id])

    def test_other_release_cannot_change_dense_or_hybrid(self):
        before = {m: observable(self.ask(m)) for m in ("dense", "hybrid")}
        positive = self.ask(selector="5.0.0")
        peer = record("5.0.0", "another.txt", "target additional evidence")
        self.publish([*self.base, peer])
        self.assertNotEqual(self.ask(selector="5.0.0")["view_id"], positive["view_id"])
        self.assertEqual({m: observable(self.ask(m)) for m in before}, before)

    def test_missing_stale_and_misrouted_vectors_fail_closed(self):
        old = self.path().read_bytes()
        self.publish(self.base, embeddings=False)
        self.assertEqual(self.ask()["reason"], "embeddings_missing")
        self.path().write_bytes(old)
        self.assertEqual(self.ask()["reason"], "embeddings_stale")
        self.assertNotEqual(self.ask("lexical")["status"], "embeddings_unavailable")
        self.publish([*self.base, self.private])
        shutil.copyfile(self.path(Profile.INTERNAL), self.path())
        self.assertEqual(self.ask("hybrid")["status"], "embeddings_unavailable")
        self.assertEqual(self.ask("hybrid")["evidence"], [])

    def test_corruption_dimension_and_artifact_binding(self):
        for mutation, reason in (
            ("UPDATE artifact SET matrix=zeroblob(length(matrix))", "embedding_artifact_corrupt"),
            ("UPDATE artifact SET meta=json_set(meta,'$.dimension',7)", "embedding_dimension_mismatch"),
            ("UPDATE artifact SET meta=json_set(meta,'$.ids[0]','tampered')", "embedding_artifact_incompatible"),
            ("UPDATE artifact SET meta=json_set(meta,'$.model','tampered')", "embedding_artifact_incompatible"),
        ):
            with self.subTest(reason=reason):
                build_embeddings(self.root, self.adapter)
                with closing(sqlite3.connect(self.path())) as db, db:
                    db.execute(mutation)
                self.assertEqual(self.ask()["reason"], reason)
        self.path().write_bytes(b"not a database")
        self.assertEqual(self.ask()["reason"], "embedding_artifact_corrupt")

    def test_unknown_version_does_not_invoke_model(self):
        self.assertEqual(self.ask("dense", selector="4.2.1")["status"], "unknown_version")

    def test_unsealed_lexical_payload_cannot_bind_vectors(self):
        artifact, _ = active_partitions(self.root, Profile.PUBLIC)[R]
        with closing(sqlite3.connect(self.root / artifact)) as db, db:
            db.execute("UPDATE occurrences SET payload=json_set(payload,'$.snippet','changed')")
        self.assertEqual(self.ask()["reason"], "embedding_partition_integrity")

    def test_build_detects_concurrent_activation(self):
        from drift.dense import EmbeddingError

        old = active_partitions(self.root, Profile.PUBLIC)
        with patch("drift.dense.partition_snapshot",
                   side_effect=[{("public", r): e for r, e in old.items()}, {}]):
            with self.assertRaisesRegex(EmbeddingError, "embedding_index_changed"):
                build_embeddings(self.root, self.adapter, profiles=(Profile.PUBLIC,))


class ExactRanking(LocalCase):
    def test_deterministic_dense_and_rrf_ties(self):
        rows = [{"id": ident, "surface": "reference", "rule": "x"} for ident in ("b", "a")]
        matrix = np.array([[1, 0], [1, 0]], dtype=np.float32)
        rank, n = cosine_top(np, rows, matrix, matrix[0], "reference", 2)
        self.assertEqual((n, [r["id"] for r, _ in rank]), (2, ["a", "b"]))
        fusion = reciprocal_rank([(rows[0], -1), (rows[1], -100)],
                                 [(rows[1], .6), (rows[0], .5)], 60, 2)
        self.assertEqual([e["row"]["id"] for e in fusion], ["a", "b"])
        self.assertEqual(fusion[0]["rrf"], fusion[1]["rrf"])
