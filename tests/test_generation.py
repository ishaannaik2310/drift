from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock

from drift.generation import ModelFailure, answer
from drift.corpus import MANIFEST, PINS, verified_files
from drift.index import Profile, STORE
from drift.local_cpu import LocalCPU, sha_file, verify_runtime
from drift.qualification import fixtures
from tests.test_citations import P, R, output


class Generation(unittest.TestCase):
    def test_review_bound_to_proposal_and_all_six_verified_source_spans(self):
        review = json.loads(Path("evals/use_tz.review.json").read_bytes())
        self.assertEqual(review["proposal_sha256"], sha_file(Path("evals/use_tz.proposed.json")))
        sources = verified_files(MANIFEST)
        self.assertEqual(len(review["spans"]), 6)
        facts = set()
        for span in review["spans"]:
            data = sources[span["release"], span["path"]]
            self.assertEqual(span["commit"], PINS[span["release"]])
            self.assertEqual(data[slice(*span["byte_span"])].decode(), span["text"])
            self.assertEqual(data.splitlines()[span["line"] - 1].decode(), span["text"])
            facts.add((span["release"], span["surface"], span["value"]))
        self.assertEqual(len(facts), 4)

    def test_structured_success_and_rejected_outputs_do_not_render(self):
        for raw, status in [(output(), "answered"), (output(ident="E99"), "ineligible_citation"),
                            ("garbage", "invalid_model_output"), ('{"claims":[]}', "insufficient_evidence")]:
            model = Mock()
            model.complete.return_value = (raw, {})
            result = answer(model, "USE_TZ?", R, [P], surface="framework")
            self.assertEqual(result["status"], status)
            self.assertEqual(bool(result["claims"]), status == "answered")

    def test_denied_passage_never_enters_model_or_public_receipt(self):
        model = Mock()
        model.complete.return_value = (output(), {})
        receipt = {}
        deny = replace(P, access="internal", text="INTERNAL-ONLY")
        answer(model, "USE_TZ?", R, [deny, P], surface="framework", receipt=receipt)
        self.assertNotIn("INTERNAL-ONLY", str(model.complete.call_args) + json.dumps(receipt))
        model.reset_mock()
        result = answer(model, "USE_TZ?", R, [deny], surface="framework")
        self.assertEqual(result["reason"], "no_eligible_context")
        model.complete.assert_not_called()
        with self.assertRaises(ValueError):
            answer(model, "q", R, [deny], profile=Profile.INTERNAL, surface="framework", receipt={})

    def test_timeout_and_busy_limits(self):
        cpu = LocalCPU({"request_seconds": .02, "max_tokens": 80, "seed": 42})
        cpu.proc = Mock()
        def hang(*args):
            time.sleep(.06)
            raise ConnectionResetError
        cpu.request = hang
        result = answer(cpu, "q", R, [P], surface="framework")
        self.assertEqual(result["status"], "model_timeout")
        cpu.proc.kill.assert_called()
        with cpu.lock, self.assertRaisesRegex(ModelFailure, "model_busy"):
            cpu.complete([])

    def test_context_limit_and_absent_artifact(self):
        self.assertEqual(answer(Mock(), "q", R, [replace(P, text="x" * 513)],
                                surface="framework")["status"], "context_limit")
        STORE.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=STORE) as tmp, self.assertRaisesRegex(ModelFailure, "model_unavailable"):
            verify_runtime(Path(tmp))

    def test_verified_supplemental_sources_and_history_policy(self):
        _, refs, _, _ = fixtures()
        self.assertEqual(refs[R, "debug"].text, "DEBUG = False")
        self.assertEqual(refs["5.0.0", "zone"].text, 'TIME_ZONE = "America/Chicago"')
        for version, key in [(R, "future"), ("5.0.0", "historical")]:
            model = Mock()
            result = answer(model, "Default?", version, [refs[version, key]], surface="framework")
            self.assertEqual(result["reason"], "no_eligible_context")
            model.complete.assert_not_called()
