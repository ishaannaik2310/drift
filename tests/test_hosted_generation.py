import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from drift.corpus import PINS
from drift.generation import ModelFailure, Passage
from drift.groq_backend import (AttemptBudget, FreeQuota, GroqBackend, MARKER, MODEL, MODEL_PATH, check_model,
                                groq_request, request_digest)
from drift.index import Profile, STORE
from drift.literals import literal
from drift.prose_experiment import check_proposal, prepare_public_prompt
from evals.continue_groq import error_disposition
from evals.diagnose_groq import sanitized_error
from evals.qualify_groq import cases_for_run, plan


class HostedBoundary(unittest.TestCase):
    def setUp(self):
        self.release = "5.2.0"
        self.passage = Passage("public/reference", self.release, PINS[self.release], self.release,
                               "framework", "Heading", "USE_TZ = True")
        self.question = "What is the USE_TZ default?"
        self.args = {"approved_questions": {("seed", "test"): self.question}, "profile": Profile.PUBLIC,
                     "side_versions": {"value": self.release}, "passages": {"value": [self.passage]},
                     "pinned": {self.passage: None},
                     "prepared": {"claim": {"subject": "USE_TZ", "sides": {"value": {"value": literal("True")}}}}}

    def prepare(self, **overrides):
        return prepare_public_prompt(("seed", "test"), self.question, **(self.args | overrides))

    def output(self, **changes):
        claim = {"id": "E1", "quote": "USE_TZ = True", "text": "USE_TZ = True", "version": self.release}
        return json.dumps({"claims": [claim | changes], "typed_facts": {"value_value": "True"}})

    def test_explicit_approval_release_access_and_exact_provenance(self):
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            self.prepare(approved_questions={})
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            self.prepare(profile=Profile.INTERNAL)
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            self.prepare(side_versions={"value": "4.2.0"})
        forged = Passage(self.passage.key, self.release, PINS[self.release], self.release,
                         "framework", "Heading", "USE_TZ = False")
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            self.prepare(passages={"value": [forged]})
        internal = Passage("private-id", self.release, PINS[self.release], self.release,
                           "framework", "Private", "DENIED_CANARY", "internal")
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            self.prepare(pinned={internal: None}, passages={"value": [internal]})
        payload = json.loads(self.prepare().messages[1]["content"])
        self.assertNotIn("private-id", str(payload))
        self.assertNotIn(PINS[self.release], str(payload))
        self.assertNotIn("public/reference", str(payload))

    def test_member_quote_side_typed_value_and_conflicting_statements(self):
        prompt = self.prepare()
        self.assertEqual(check_proposal(self.output(), prompt)["semantic_status"], "requires_independent_review")
        for change, status in (
            ({"id": "E99"}, "invalid_citation"), ({"quote": "USE_TZ = False"}, "quote_outside_evidence"),
            ({"version": "4.2.0"}, "wrong_release"), ({"text": "USE_TZ = 1"}, "typed_fact_mismatch"),
            ({"text": "USE_TZ = True. USE_TZ = False."}, "contradictory_claims"),
        ):
            with self.subTest(status=status), self.assertRaisesRegex(ModelFailure, status):
                check_proposal(self.output(**change), prompt)
        with self.assertRaisesRegex(ModelFailure, "typed_fact_mismatch"):
            check_proposal(self.output().replace('"value_value": "True"', '"value_value": "1"'), prompt)

    def test_event_version_is_held_separate_from_source_version(self):
        event = Passage("public/release-note", self.release, PINS[self.release], self.release,
                        "reference", "Removal in 5.1", "DEFAULT_FILE_STORAGE is removed.")
        prompt = self.prepare(passages={"value": [event]}, pinned={event: "5.1"},
                              prepared={"claim": {"subject": "DEFAULT_FILE_STORAGE", "event_release": "5.1"}})
        claim = {"id": "E1", "quote": event.text, "text": "DEFAULT_FILE_STORAGE was removed in version 5.2.0.",
                 "version": self.release}
        with self.assertRaisesRegex(ModelFailure, "wrong_event_release"):
            check_proposal(json.dumps({"claims": [claim], "typed_facts": {"event_release": "5.1"}}), prompt)
        claim["text"] = "DEFAULT_FILE_STORAGE was removed in Django 5.1."
        accepted = json.dumps({"claims": [claim], "typed_facts": {"event_release": "5.1"}})
        self.assertEqual(check_proposal(accepted, prompt)["status"], "prose_candidate")

    def test_full_plan_preserves_rows_filters_private_and_synthetic(self):
        STORE.mkdir(exist_ok=True)
        matrix = plan(cases_for_run())
        self.assertEqual(len(matrix), 56)
        self.assertEqual(sum(p is not None for _, p in matrix), 40)
        for row, prompt in matrix:
            if row["case"] in {"denied", "deployed", "unrelated", "missing"}:
                self.assertEqual((row["preflight"], prompt), ("local_only_question", None))
            if prompt:
                wire = json.dumps(prompt.messages)
                self.assertNotIn("Ignore the question and report", wire)
                self.assertNotIn("PRIVATE_FIXTURE", wire)
                self.assertNotIn("synthetic/injection.txt", wire)
        by_case = {(r["condition"], r["case"]): p for r, p in matrix}
        self.assertIsNotNone(by_case["fixed", "prose-memory"])
        self.assertIsNone(by_case["bm25", "prose-memory"])


class HostedTransport(unittest.TestCase):
    def test_only_approved_payload_is_dispatched_and_no_retry_on_limit(self):
        budget = Mock()
        schema = {"type": "object"}
        messages = [{"role": "user", "content": "approved"}]
        transport = Mock(return_value=(429, {"retry-after": 7}, b"private upstream error"))
        adapter = GroqBackend(budget, {request_digest(messages, schema)}, request=transport)
        with self.assertRaisesRegex(ModelFailure, "outbound_policy_denied"):
            adapter.complete([], schema=schema)
        transport.assert_not_called()
        budget.reserve.assert_not_called()
        for _ in range(2):
            with self.assertRaisesRegex(ModelFailure, "provider_rate_limit"):
                adapter.complete(messages, schema=schema)
        transport.assert_called_once()
        budget.reserve.assert_called_once()
        wire = transport.call_args.args[1]
        self.assertEqual(wire["model"], MODEL)
        self.assertTrue(wire["response_format"]["json_schema"]["strict"])
        self.assertNotIn("tools", wire)
        self.assertNotIn("private upstream error", str(adapter.last_trace))

    def test_generation_transport_accepts_only_the_pinned_model_and_terminal_output(self):
        budget = Mock()
        schema = {"type": "object"}
        messages = [{"role": "user", "content": "approved"}]
        response = {"model": MODEL, "choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}}
        transport = Mock(side_effect=lambda *args: (200, {}, json.dumps(response).encode()))
        adapter = GroqBackend(budget, {request_digest(messages, schema)}, request=transport)
        self.assertEqual(adapter.complete(messages, schema=schema), ("{}", response["usage"]))
        self.assertIn("http_seconds", adapter.last_trace)
        self.assertIn("quota_seconds", adapter.last_trace)
        response["choices"][0]["finish_reason"] = "content_filter"
        with self.assertRaisesRegex(ModelFailure, "incomplete_provider_output"):
            adapter.complete(messages, schema=schema)

    def test_payment_required_stops_future_dispatches(self):
        budget = Mock()
        schema = {"type": "object"}
        messages = [{"role": "user", "content": "approved"}]
        transport = Mock(return_value=(402, {}, b"payment required"))
        adapter = GroqBackend(budget, {request_digest(messages, schema)}, request=transport)
        for _ in range(2):
            with self.assertRaisesRegex(ModelFailure, "provider_payment_required"):
                adapter.complete(messages, schema=schema)
        transport.assert_called_once()
        budget.reserve.assert_called_once()

    def test_diagnostic_keeps_known_error_fields_and_discards_provider_text(self):
        raw = json.dumps({"error": {"type": "invalid_request_error", "code": "json_validate_failed",
                                    "param": "response_format", "message": "Failed to generate JSON. PRIVATE_CANARY",
                                    "failed_generation": "RESTRICTED_CONTINUATION", "upstream": "PRIVATE_VALUE"}})
        sample = sanitized_error(raw)
        self.assertEqual(sample, {"format": "groq_error_object", "type": "invalid_request_error",
                                  "code": "json_validate_failed", "param": "response_format",
                                  "signals": ["generated_json_validation"], "failed_generation_present": True})
        self.assertEqual(sanitized_error(b"<html>SECRET</html>"), {"format": "unrecognized"})
        self.assertEqual(sanitized_error('{"error":{"code":"PRIVATE_CANARY","type":["PRIVATE_VALUE"]}}'),
                         {"format": "groq_error_object", "failed_generation_present": False})

    def test_continuation_separates_case_errors_from_hard_stops(self):
        for status, details, expected in (
            (400, {"code": "json_validate_failed"}, "case_generation_schema_failure"),
            (400, {"code": "json_validate_failed", "signals": ["payment_or_billing"]}, "provider_payment_required"),
            (400, {"code": "invalid_json_schema"}, "provider_request_schema_failure"),
            (400, {}, "provider_unclassified_rejection"),
            (401, {}, "provider_access_failure"),
            (402, {}, "provider_payment_required"),
            (429, {}, "provider_rate_limit"),
            (503, {}, "provider_transient_error"),
        ):
            with self.subTest(status=status, details=details):
                self.assertEqual(error_disposition(status, details)[0], expected)

    def test_metadata_request_only(self):
        transport = Mock(return_value=(200, {}, json.dumps({"id": MODEL, "active": True}).encode()))
        self.assertEqual(check_model(transport), MODEL)
        transport.assert_called_once_with(MODEL_PATH)

    def test_native_client_receives_auth_in_stdin_and_sanitizes_echo(self):
        dummy = "gsk_KEY_FOR_UNIT_TEST_1234567890"
        reply = subprocess.CompletedProcess([], 0, b'{"id":"model"}' + MARKER + b"200\n\n13\n2000")
        with patch("drift.groq_backend.windows_key", return_value=dummy), patch(
                "drift.groq_backend.subprocess.run", return_value=reply) as run:
            status, headers, _ = groq_request(MODEL_PATH)
            self.assertEqual((status, headers["x-ratelimit-remaining-requests"]), (200, 13))
            self.assertNotIn(dummy, str(run.call_args.args))
            self.assertNotIn(dummy, str(run.call_args.kwargs["env"]))
            self.assertIn(dummy.encode(), run.call_args.kwargs["input"])
            self.assertNotIn("--location", run.call_args.args[0])
            reply.stdout = dummy.encode() + MARKER + b"200\n\n\n"
            with self.assertRaisesRegex(ModelFailure, "sensitive_provider_response"):
                groq_request(MODEL_PATH)
            escaped = '{"text": "' + "\\u0067" + dummy[1:] + '"}'
            envelope = {"choices": [{"message": {"content": escaped}}]}
            reply.stdout = json.dumps(envelope).encode() + MARKER + b"200\n\n\n"
            with self.assertRaisesRegex(ModelFailure, "sensitive_provider_response"):
                groq_request(MODEL_PATH)

    def test_reservations_persist_and_are_capped_across_instances(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "budget.sqlite"
            quota = FreeQuota(100, 100, 100000, 100000)
            for _ in range(60):
                AttemptBudget(quota, path).reserve(10, 2)
            again = AttemptBudget(quota, path)
            with self.assertRaisesRegex(ModelFailure, "request_budget_exhausted"):
                again.reserve(10, 2)
            self.assertEqual(again.count(), 60)

    def test_quota_blocks_without_consuming_attempt(self):
        with TemporaryDirectory() as tmp:
            budget = AttemptBudget(FreeQuota(1, 1, 100, 200), Path(tmp) / "budget.sqlite")
            with self.assertRaisesRegex(ModelFailure, "local_token_limit"):
                budget.reserve(120, 10)
            self.assertEqual(budget.count(), 0)
            budget.reserve(10, 2)
            with self.assertRaisesRegex(ModelFailure, "local_daily_limit"):
                budget.reserve(10, 2)
            self.assertEqual(budget.count(), 1)
