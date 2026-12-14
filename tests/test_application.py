"""Local ASGI and CLI integration tests, without a test-only HTTP dependency."""

import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from drift.application import SEMANTIC_SLOT
from drift.corpus import MANIFEST, parse, verified_files
from drift.embeddings import EmbeddingError
from drift.index import STORE, activate
from drift.web import create_app
from tests.support import QUESTION
from tests.test_authorization import synthetic


REPO = Path(__file__).resolve().parent.parent
PRIVATE = "DRIFT_PRIVATE_BOUNDARY_CANARY"


async def exchange(app, path, body=None, *, headers=None, client="127.0.0.1", query=b""):
    raw = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
    fields = {"host": "127.0.0.1:8765"}
    if body is not None:
        fields.update({"content-type": "application/json", "content-length": str(len(raw))})
    fields.update(headers or {})
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}, "http_version": "1.1",
             "scheme": "http", "method": "GET" if body is None else "POST", "path": path, "raw_path": path.encode(),
             "root_path": "", "query_string": query, "headers": [(k.encode(), v.encode()) for k, v in fields.items()],
             "client": (client, 17555), "server": ("127.0.0.1", 8765)}
    messages = []
    first = True

    async def receive():
        nonlocal first
        if first:
            first = False
            return {"type": "http.request", "body": raw, "more_body": False}
        await asyncio.Future()

    async def send(message):
        messages.append(message)

    await asyncio.wait_for(app(scope, receive, send), 10)
    start = messages[0]
    payload = b"".join(m.get("body", b"") for m in messages[1:])
    return start["status"], dict(start["headers"]), json.loads(payload)


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in {"request_id", "us", "elapsed_us"}}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


class Application(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        STORE.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=STORE)
        cls.addClassCleanup(tmp.cleanup)
        cls.workspace = Path(tmp.name).resolve()
        cls.index = cls.workspace / STORE
        cls.records = parse(verified_files(MANIFEST))
        cls.denied = synthetic("4.2.0", "internal", 112, "USE_TZ default " + PRIVATE)
        activate([*cls.records, cls.denied], cls.index)
        cls.app = staticmethod(create_app(cls.index))

    def ask(self, path, body=None, **kwargs):
        return asyncio.run(exchange(self.app, path, body, **kwargs))

    def cli(self, *args):
        env = {**os.environ, "PYTHONPATH": str(REPO)}
        result = subprocess.run([sys.executable, "-m", "drift", *args], cwd=self.workspace, env=env,
                                capture_output=True, text=True, check=False)
        return result.returncode, json.loads(result.stdout)

    def test_evidence_answers_and_comparison_match_cli(self):
        for path, payload, cli in (
            ("/v1/query", {"version": "4.2", "question": QUESTION},
             ["query", "--mode", "evidence", "--project", "django", "--version", "4.2", "--query", QUESTION]),
            ("/v1/answers", {"version": "4.2", "question": QUESTION},
             ["query", "--mode", "answer", "--project", "django", "--version", "4.2", "--query", QUESTION]),
            ("/v1/compare", {"subject": "USE_TZ", "from_version": "4.2", "to_version": "5.0"},
             ["compare", "--project", "django", "--subject", "USE_TZ", "--from", "4.2", "--to", "5.0"]),
        ):
            with self.subTest(path=path):
                status, headers, result = self.ask(path, payload)
                code, expected = self.cli(*cli)
                self.assertEqual((status, code), (200, 0))
                self.assertEqual(stable(result), stable(expected))
                self.assertIn(b"frame-ancestors 'none'", headers[b"content-security-policy"])
                self.assertNotIn(PRIVATE, json.dumps(result))
                self.assertNotIn(self.denied.occurrence_id, json.dumps(result))

    def test_version_resolution_and_g3_scope(self):
        cases = (("4.2", QUESTION, "answered", False),
                 ("5.0", QUESTION, "answered", True),
                 ("4.2", "What does the generated project template set USE_TZ to?", "answered", True),
                 ("5.0.1", QUESTION, "unknown_version", None),
                 (None, QUESTION, "needs_version", None),
                 ("5.0", "What is the Django 4.2 default for USE_TZ?", "needs_version", None),
                 ("latest", "Does InMemoryStorage persist files?", "insufficient_evidence", None),
                 ("4.2", "What is the default for demo.USE_TZ?", "insufficient_evidence", None),
                 ("4.2", "What is the USE_TZ framework default from our private runbook?",
                  "insufficient_evidence", None))
        for version, question, status, value in cases:
            with self.subTest(version=version, question=question):
                _, _, result = self.ask("/v1/answers", {"version": version, "question": question})
                self.assertEqual(result["status"], status)
                self.assertEqual(result["engine"], "g3")
                if status == "answered":
                    self.assertIs(result["claim"]["sides"]["value"]["value"]["value"], value)
                    self.assertEqual(result["resolved_version"], result["citations"][0]["applies_to"])
                else:
                    self.assertFalse(result["citations"])
        _, _, removed = self.ask("/v1/answers", {"version": "5.2", "question": "When was DEFAULT_FILE_STORAGE removed?"})
        self.assertEqual(removed["claim"]["event_release"], "5.1")
        self.assertEqual(removed["citations"][0]["source"]["release"], "5.2.0")
        _, _, introduced = self.ask("/v1/answers", {"version": "5.2", "question":
                                                   "When was FileSystemStorage.allow_overwrite introduced?"})
        self.assertEqual(introduced["claim"]["event_release"], "5.1")

    def test_removal_answer_abstains_when_eligible_positive_evidence_conflicts(self):
        indexed = self.workspace / "conflict"
        setting = next(r for r in self.records if (r.release, r.subject, r.rule) ==
                       ("5.0.0", "DEFAULT_FILE_STORAGE", "global-setting-assignment"))
        conflict = replace(setting, release="5.2.0", applies_to="5.2.0")
        activate([*self.records, conflict], indexed)
        status, _, answer = asyncio.run(exchange(create_app(indexed), "/v1/answers",
                                                 {"version": "5.2", "question":
                                                  "When was DEFAULT_FILE_STORAGE removed?"}))
        self.assertEqual((status, answer["status"], answer["reason"]),
                         (200, "insufficient_evidence", "conflicting_evidence"))
        self.assertEqual(answer["citations"], [])

    def test_comparisons_have_independent_sides_and_partial_status(self):
        _, _, partial = self.ask("/v1/compare", {"subject": "USE_TZ", "from_version": "5.0", "to_version": "5.0.1"})
        self.assertEqual(partial["status"], "partial_comparison")
        self.assertEqual(partial["verdict"]["kind"], "insufficient_evidence")
        self.assertEqual([s["status"] for s in partial["sides"]], ["evidence_found", "unknown_version"])
        _, _, scoped = self.ask("/v1/compare", {"subject": "USE_TZ", "version": "4.2"})
        self.assertEqual(scoped["verdict"]["kind"], "different_values")
        self.assertEqual([s["side"] for s in scoped["sides"]], ["framework", "template"])

    def test_role_origin_remote_host_and_archive_path_overrides_are_rejected(self):
        for extra, wanted in (({"headers": {"x-profile": "internal"}}, 400),
                              ({"headers": {"origin": "https://example.test"}}, 403),
                              ({"headers": {"host": "example.test"}}, 403),
                              ({"client": "192.0.2.1"}, 403),
                              ({"query": b"profile=internal"}, 400)):
            with self.subTest(extra=extra):
                status, _, result = self.ask("/v1/query", {"question": QUESTION, "version": "4.2"}, **extra)
                self.assertEqual(status, wanted)
                self.assertNotIn(PRIVATE, json.dumps(result))
        status, _, result = self.ask("/v1/query", {"question": QUESTION, "profile": PRIVATE})
        self.assertEqual((status, result["reason"]), (400, "invalid_body"))
        self.assertNotIn(PRIVATE, json.dumps(result))
        self.assertEqual(self.ask("/v1/lab", query=b"path=../../.env")[0], 400)

    def test_malformed_payloads_and_failures_never_echo_details(self):
        with self.assertLogs("drift.request", "INFO") as events:
            status, _, result = self.ask("/v1/query", b'{"question":"' + PRIVATE.encode())
            self.assertEqual((status, result["reason"]), (400, "invalid_body"))
            with patch("drift.application.query", side_effect=RuntimeError(PRIVATE)):
                status, _, result = self.ask("/v1/query", {"question": PRIVATE, "version": "4.2"})
            self.assertEqual((status, result["reason"]), (500, "application_failure"))
        self.assertNotIn(PRIVATE, json.dumps(result) + " ".join(events.output))
        self.assertEqual(self.ask("/v1/query", b"x" * 4097)[0], 413)
        self.assertEqual(self.ask("/v1/query", {"question": QUESTION},
                                  headers={"transfer-encoding": "chunked"})[0], 413)
        self.assertEqual(self.ask("/v1/query", b"not-json", headers={"content-type": "text/plain"})[0], 415)

    def test_unavailable_artifacts_and_generation_have_explicit_boundaries(self):
        with patch("drift.dense.DenseSearch.embed", side_effect=EmbeddingError("embedding_model_missing")):
            status, _, result = self.ask("/v1/query", {"version": "5.0", "question": QUESTION, "retrieval": "dense"})
        self.assertEqual((status, result["status"], result["reason"]),
                         (503, "embeddings_unavailable", "embedding_model_missing"))
        with SEMANTIC_SLOT:
            status, _, busy = self.ask("/v1/query", {"version": "5.0", "question": QUESTION, "retrieval": "hybrid"})
            self.assertEqual((status, busy["status"]), (503, "embeddings_busy"))
            self.assertEqual(self.ask("/v1/query", {"version": "5.0", "question": QUESTION})[2]["status"],
                             "evidence_found")
        missing = create_app(self.workspace / "missing")
        self.assertEqual(asyncio.run(exchange(missing, "/readyz"))[0], 503)
        self.assertEqual(self.ask("/readyz")[2]["llm_generation"], "disabled")
        self.assertEqual(self.ask("/v1/generate", {"question": QUESTION})[0], 404)
        self.assertEqual(self.cli("eval", "qualify", "--dataset", "placeholder", "--config", "placeholder")[1]["status"],
                         "generation_disabled")

    def test_lab_is_a_curated_archive(self):
        code, _, archive = self.ask("/v1/lab")
        self.assertEqual((code, archive["status"], archive["grades"]), (200, "archived", "provisional"))
        self.assertEqual({row["id"] for row in archive["answering"]},
                         {"G0 frozen", "G1", "G2", "G2-slots", "Groq-prose", "G3"})
        self.assertIn("InMemoryStorage", json.dumps(archive))
        for key in ("gsk_", ".drift", "Authorization", PRIVATE, "request_digest", "original_provider_request_id"):
            self.assertNotIn(key, json.dumps(archive))
