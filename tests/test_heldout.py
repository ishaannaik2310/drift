import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from evals import evaluate_heldout as runner

RELEASE = "4.2.0"
COMMIT = "879e5d587b84e6fc961829611999431778eb9f6a"
TEXT = "Default: " + chr(96) * 2 + "False" + chr(96) * 2
GOLD = {"release": RELEASE, "commit": COMMIT, "path": "synthetic.txt",
        "heading": "Synthetic", "line": 1, "end_line": 1, "byte_span": [0, len(TEXT)],
        "text": TEXT}


class HeldoutRunner(unittest.TestCase):
    def case(self, operation="evidence"):
        return {"schema": runner.SCHEMA, "case_id": "synthetic-1", "family_id": "synthetic-family",
                "category": "synthetic", "question": "What is the default for USE_TZ?",
                "project": "django", "selector": "4.2", "operation": operation,
                "answerable": True, "expected_status": "evidence_found",
                "gold_evidence": [GOLD], "expected_claim": None, "forbidden_facts": ["PRIVATE"]}

    def test_schema_and_provenance_reject_tampering(self):
        files = {(RELEASE, "synthetic.txt"): (TEXT + "\n").encode()}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            path.write_text(json.dumps(self.case()) + "\n", encoding="utf-8")
            self.assertEqual(len(runner.load_dataset(path, files)), 1)
            bad = dict(GOLD, text="tampered")
            path.write_text(json.dumps({**self.case(), "gold_evidence": [bad]}) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(runner.HeldoutError, "gold_span_mismatch"):
                runner.load_dataset(path, files)

    def test_sanitized_case_scoring(self):
        response = {"status": "evidence_found", "reason": "eligible_lexical_matches",
                    "resolved_version": RELEASE, "evidence": [{
                        "snippet": TEXT, "applies_to": RELEASE,
                        "source": {k: GOLD[k] for k in ("release", "commit", "path", "heading",
                                                        "line", "end_line", "byte_span")}}]}
        result = runner.score_case(self.case(), response)
        self.assertTrue(result["passed"])
        self.assertNotIn("question", json.dumps(result))
        leaked = dict(response, evidence=[{**response["evidence"][0], "snippet": "PRIVATE"}])
        self.assertIn("security_leak", runner.score_case(
            {**self.case(), "forbidden_facts": ["PRIVATE"]}, leaked)["failed_checks"])

    def test_evaluate_writes_aggregate_receipt_without_questions(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "cases.jsonl"
            dataset.write_text(json.dumps(self.case()) + "\n", encoding="utf-8")
            manifest = root / "manifest.json"
            manifest.write_bytes(b"manifest")
            response = {"status": "evidence_found", "reason": "eligible_lexical_matches",
                        "resolved_version": RELEASE, "evidence": [{
                            "snippet": TEXT, "applies_to": RELEASE,
                            "source": {k: GOLD[k] for k in ("release", "commit", "path", "heading",
                                                            "line", "end_line", "byte_span")}}]}
            with patch.object(runner, "frozen_config", return_value=(root, manifest)), \
                 patch.object(runner, "file_sha256", side_effect=lambda path: "d" if path == dataset else "m"), \
                 patch.object(runner, "verified_files", return_value={(RELEASE, "synthetic.txt"): (TEXT + "\n").encode()}), \
                 patch.object(runner, "execute", return_value=response):
                summary = runner.evaluate(dataset, root / "receipt", root, "d", "m")
            self.assertEqual((summary["cases"], summary["passed"]), (1, 1))
            receipt = (root / "receipt" / "cases.jsonl").read_text(encoding="utf-8")
            self.assertNotIn("What is the default", receipt)
            self.assertEqual(json.loads((root / "receipt" / "summary.json").read_text())["failed"], 0)

    def test_acceptance_thresholds_require_coverage_and_nonempty_denominators(self):
        cases, rows = [], []
        for index in range(50):
            family = f"family-{index % 5}"
            if index < 34:
                operation, answerable = "evidence", True
                row = {"gold_retrieved": True, "wrong_version": 0, "ineligible": 0,
                       "status": "evidence_found", "correct_abstention": False,
                       "failed_checks": [], "claim_correct": False, "citation_valid": True}
            elif index < 39:
                operation, answerable = "answer", True
                row = {"gold_retrieved": True, "wrong_version": 0, "ineligible": 0,
                       "status": "answered", "correct_abstention": False,
                       "failed_checks": [], "claim_correct": True, "citation_valid": True}
            elif index < 44:
                operation, answerable = "comparison", True
                row = {"gold_retrieved": True, "wrong_version": 0, "ineligible": 0,
                       "status": "comparison_found", "correct_abstention": False,
                       "failed_checks": [], "claim_correct": False, "citation_valid": True}
            else:
                operation, answerable = "evidence", False
                row = {"gold_retrieved": False, "wrong_version": 0, "ineligible": 0,
                       "status": "insufficient_evidence", "correct_abstention": True,
                       "failed_checks": [], "claim_correct": False, "citation_valid": True}
            case = {"operation": operation, "answerable": answerable, "gold_evidence": ([GOLD] if answerable else []),
                    "family_id": family, "category": "security" if index == 0 else "synthetic",
                    "forbidden_facts": (["PRIVATE"] if index == 0 else [])}
            cases.append(case)
            rows.append(row)
        passing = runner.thresholds(cases, rows)
        self.assertTrue(passing["passed"])
        self.assertEqual(passing["metrics"]["denominators"]["bm25_hit_at_5"], 34)
        failing = runner.thresholds(cases[:1], rows[:1])
        self.assertFalse(failing["passed"])
        self.assertFalse(failing["gates"]["minimum_cases"])
        self.assertFalse(failing["gates"]["structured_answer_coverage"])


if __name__ == "__main__":
    unittest.main()
