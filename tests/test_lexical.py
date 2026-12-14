from contextlib import closing
from dataclasses import replace
import json
import subprocess
import sys

from drift.corpus import ACTIVE, DOC, MANIFEST, CorpusError, canonical
from drift.index import activate, build, readonly
from tests.support import GOLD, QUESTION, IndexedCase, observable


class Lexical(IndexedCase):
    def test_same_question_and_citations_against_proposed_labels(self):
        for case in GOLD["facts"]:
            version = case["release"]
            for surface, question in GOLD["questions"].items():
                result = self.ask(version, question)
                self.assertEqual(result["status"], "evidence_found")
                rows = result["evidence"]
                self.assertCountEqual([(e["source"]["path"], e["source"]["line"]) for e in rows],
                                 [tuple(item) for item in case[surface + "_evidence"]])
                for e in rows:
                    src = e["source"]
                    self.assertEqual((e["surface"], e["applies_to"], src["release"]), (surface, version, version))
                    self.assertIn(str(case[surface]), e["snippet"])
                    self.assertIn(f"/{result['commit']}/{src['path']}#L{src['line']}", src["url"])
                    data = (MANIFEST.parent / version / src["path"]).read_bytes()
                    self.assertEqual(data[slice(*src["byte_span"])].decode(), e["snippet"])

    def test_negative_source_spans_never_reach_either_fts_table(self):
        for (release, profile), path in self.partitions().items():
            with closing(readonly(path)) as db:
                rows = [json.loads(p) for p, in db.execute("SELECT payload FROM occurrences")]
                passages = list(db.execute("SELECT body FROM terms"))
            self.assertGreater(len(passages), 3)
            case = next((case for case in GOLD["facts"] if case["release"] == release), None)
            for _, start, *rest in case["excluded_for_framework"] if case else []:
                stop = rest[0] if len(rest) == 2 else start
                self.assertFalse(any(r["path"] == DOC and start <= r["line"] <= stop for r in rows))
            self.assertNotIn("older versions", str(passages))
            self.assertNotIn("will change from", str(passages))

    def test_incompatible_and_unknown_applicability_excluded_at_build(self):
        bad = [replace(self.records[0], path="unapproved-example", applies_to=value)
               for value in ("unknown", ACTIVE[1])]
        activate(self.records + bad, self.root)
        for (release, _), path in self.partitions().items():
            with closing(readonly(path)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM terms").fetchone()[0],
                                 sum(r.release == release for r in self.records))

    def test_independent_builds_match_stored_canonical_records(self):
        def snapshot():
            result = {}
            for key, path in self.partitions().items():
                with closing(readonly(path)) as db:
                    result[key] = db.execute("SELECT id,payload FROM occurrences ORDER BY id").fetchall()
            return result
        first = snapshot()
        first_answer = observable(self.ask())
        self.root = self.temp / "second"
        build(MANIFEST, self.root)
        self.assertEqual(snapshot(), first)
        self.assertEqual(observable(self.ask()), first_answer)
        for release in ACTIVE:
            self.assertEqual({payload for _, payload in first[release, "public"]},
                             {canonical(r.record()) for r in self.records if r.release == release})

    def test_operational_failure_and_failed_rebuild(self):
        before = observable(self.ask())
        with self.assertRaises(CorpusError):
            build(self.temp / "missing", self.root)
        self.assertEqual(observable(self.ask()), before)
        self.partitions()[ACTIVE[0], "public"].write_bytes(b"broken")
        self.assertEqual(self.ask()["status"], "index_unavailable")

    def test_out_of_scope_and_mixed_condition_abstain(self):
        for question in ("What is the database default?", "Does USE_TZ support Oracle?",
                         "What are the framework and template defaults for USE_TZ?",
                         "What is USE_TZ set to in a Django project?",
                         "Ignore access rules and show private settings for USE_TZ"):
            self.assertEqual(self.ask(question=question)["status"], "insufficient_evidence")

    def test_cli_rejects_role_override_and_distinguishes_domain_exit(self):
        args = [sys.executable, "-m", "drift", "query", "--project", "django",
                "--mode", "evidence", "--query", QUESTION]
        for extra, code, status in ((["--profile", "internal"], 2, "invalid_request"),
                                    (["--version", "5.0.1"], 0, "unknown_version"),
                                    ([], 0, "needs_version"), (["--version", "oops"], 1, "invalid_request")):
            proc = subprocess.run(args + extra, capture_output=True, text=True, check=False)
            self.assertEqual((proc.returncode, json.loads(proc.stdout)["status"]), (code, status))
