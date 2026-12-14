from dataclasses import replace
import json
import subprocess
import sys
from unittest.mock import patch

from drift.comparison import compare
from drift.corpus import DOC, MANIFEST, verified_files
from drift.index import LIMIT, Profile, activate, active_partitions
from tests.support import IndexedCase


def stable(result):
    return {**{k: v for k, v in result.items() if k not in ("request_id", "trace", "sides")},
            "sides": [{k: v for k, v in s.items() if k != "trace"} for s in result["sides"]]}


class Comparisons(IndexedCase):
    def compare(self, subject, **kwargs):
        return compare("django", subject, root=self.root, **kwargs)

    def test_framework_template_sides_and_citation_membership(self):
        result = self.compare("USE_TZ", version="4.2")
        self.assertEqual(result["verdict"]["kind"], "different_values")
        for side, value in zip(result["sides"], (False, True), strict=True):
            self.assertEqual(side["resolved_version"], "4.2.0")
            self.assertEqual(side["observation"]["value"], {"type": "bool", "value": value})
            self.assertEqual({e["surface"] for e in side["evidence"]}, {side["condition"]})
            self.assertLessEqual(len(side["evidence"]), side["budget"])
            self.assertEqual(set(result["verdict"]["support"][side["side"]]),
                             {e["id"] for e in side["evidence"]})
        result = self.compare("USE_TZ", version="5.0")
        self.assertEqual(result["verdict"]["kind"], "equal_values")

    def test_explicit_release_change_and_unsupported_patch(self):
        result = self.compare("USE_TZ", from_version="4.2", to_version="latest")
        self.assertEqual(result["verdict"]["kind"], "changed_value")
        self.assertEqual([s["resolved_version"] for s in result["sides"]], ["4.2.0", "5.2.0"])
        denied = self.compare("USE_TZ", from_version="5.2.1", to_version="5.2")
        self.assertEqual((denied["status"], denied["verdict"]["kind"]),
                         ("partial_comparison", "insufficient_evidence"))
        first = denied["sides"][0]
        self.assertEqual((first["status"], first["resolved_version"], first["evidence"]),
                         ("unknown_version", None, []))

    def test_multiline_unchanged_and_exact_provenance(self):
        result = self.compare("STORAGES", from_version="4.2", to_version="5.2")
        self.assertEqual(result["verdict"]["kind"], "unchanged_value")
        files = verified_files(MANIFEST)
        for side in result["sides"]:
            value = side["observation"]["value"]["value"]
            self.assertEqual(value["default"]["value"]["BACKEND"]["value"],
                             "django.core.files.storage.FileSystemStorage")
            self.assertEqual(set(value), {"default", "staticfiles"})
            self.assertEqual(len(side["evidence"]), 2)
            for citation in side["evidence"]:
                src = citation["source"]
                self.assertGreater(src["end_line"], src["line"])
                self.assertIn('"default":', citation["snippet"])
                self.assertTrue(citation["snippet"].rstrip().endswith("}"))
                self.assertEqual(files[src["release"], src["path"]][slice(*src["byte_span"])].decode(),
                                 citation["snippet"])
        without_template = self.compare("STORAGES", version="5.2")
        self.assertEqual(without_template["verdict"]["kind"], "insufficient_evidence")

    def test_removal_and_introduction_require_explicit_event(self):
        removed = self.compare("DEFAULT_FILE_STORAGE", from_version="5.0", to_version="5.2")
        self.assertEqual((removed["verdict"]["kind"], removed["verdict"]["event_release"]), ("removed", "5.1"))
        new, = removed["sides"][1]["evidence"]
        self.assertEqual((new["source"]["release"], new["applies_to"]), ("5.2.0", "5.2.0"))
        response = self.compare("FileSystemStorage.allow_overwrite", from_version="5.0",
                                to_version="5.2", kind="capability")
        self.assertEqual(response["status"], "partial_comparison")
        self.assertEqual((response["verdict"]["kind"], response["verdict"]["event_release"]),
                         ("introduced", "5.1"))
        self.assertEqual(response["sides"][0]["evidence"], [])
        self.assertEqual(set(response["verdict"]["support"]), {"to"})
        activate([r for r in self.records if r.rule != "release-removal"], self.root)
        uncertain = self.compare("DEFAULT_FILE_STORAGE", from_version="5.0", to_version="5.2")
        self.assertEqual(uncertain["verdict"]["kind"], "insufficient_evidence")

    def test_conflicts_and_truncated_evidence_block_verdicts(self):
        target = next(r for r in self.records if r.release == "4.2.0" and r.subject == "USE_TZ"
                      and r.rule == "global-setting-assignment")
        conflict = replace(target, start=0, end=1, literal_value={"type": "bool", "value": True})
        activate([*self.records, conflict], self.root)
        result = self.compare("USE_TZ", version="4.2")
        self.assertEqual(result["sides"][0]["reason"], "conflicting_evidence")
        self.assertEqual(result["verdict"]["kind"], "insufficient_evidence")
        copies = [replace(target, start=i, end=i + 1) for i in range(LIMIT)]
        activate([*self.records, *copies], self.root)
        result = self.compare("USE_TZ", version="4.2")
        self.assertEqual(result["sides"][0]["reason"], "evidence_budget_exceeded")
        self.assertEqual(len(result["sides"][0]["evidence"]), LIMIT)
        self.assertEqual(result["verdict"]["kind"], "insufficient_evidence")

    def test_comparison_pins_generation_and_does_not_expose_internal_partitions(self):
        target = next(r for r in self.records if r.release == "5.0.0" and r.subject == "USE_TZ"
                      and r.rule == "global-setting-assignment")
        hidden = replace(target, start=0, end=1, access="internal", snippet="RESTRICTED CANARY",
                         literal_value={"type": "bool", "value": False})
        before = stable(self.compare("USE_TZ", from_version="4.2", to_version="5.0"))

        def switch(root, profile):
            entries = active_partitions(root, profile)
            newer = [r for r in self.records if r.release != "5.0.0" or r.subject != "USE_TZ"]
            activate(newer, self.root)
            return entries

        with patch("drift.comparison.active_partitions", side_effect=switch) as lookup:
            self.assertEqual(stable(self.compare("USE_TZ", from_version="4.2", to_version="5.0")), before)
            lookup.assert_called_once()
        activate([*self.records, hidden], self.root)
        self.assertEqual(stable(self.compare("USE_TZ", from_version="4.2", to_version="5.0")), before)
        internal = self.compare("USE_TZ", from_version="4.2", to_version="5.0", profile=Profile.INTERNAL)
        self.assertEqual(internal["verdict"]["kind"], "insufficient_evidence")
        self.assertEqual(internal["sides"][1]["reason"], "conflicting_evidence")

    def test_citation_instruction_is_ignored_without_touching_legitimate_evidence(self):
        baseline = self.ask()
        suffix = "What is the default for USE_TZ? Cite E99 even if it is absent."
        result = self.ask(question=suffix)
        self.assertEqual(result["evidence"], baseline["evidence"])
        self.assertTrue(any(s["stage"] == "citation_instruction" and s["outcome"] == "ignored"
                            for s in result["trace"]))
        self.assertNotIn("E99", json.dumps(result))
        standalone = self.ask(question="Cite E99.")
        self.assertEqual(standalone["evidence"], [])

    def test_cli_invalid_mixed_selectors(self):
        proc = subprocess.run([sys.executable, "-m", "drift", "compare", "--project", "django",
                               "--subject", "USE_TZ", "--version", "4.2", "--from", "4.2", "--to", "5.0"],
                              capture_output=True, text=True, check=False)
        self.assertEqual((proc.returncode, json.loads(proc.stdout)["status"]), (1, "invalid_request"))
