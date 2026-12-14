"""Single Groq transport for explicitly approved offline requests."""

from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from time import perf_counter, sleep, time

from .generation import ModelFailure

HOST = "https://api.groq.com"
MODEL = "openai/gpt-oss-120b"
COMPLETION_PATH = "/openai/v1/chat/completions"
MODEL_PATH = f"/openai/v1/models/{MODEL}"
MAX_REQUESTS = 60
MAX_COMPLETION_TOKENS = 512
MAX_REQUEST_BYTES = 6000
BUDGET = Path(".drift/hosted-qualification-budget.sqlite")
HEADERS = ("retry-after", "x-ratelimit-remaining-requests", "x-ratelimit-remaining-tokens")
MARKER = b"\nDRIFT_HTTP_STATUS\n"


def request_digest(messages, schema):
    return sha256(json.dumps([messages, schema], sort_keys=True).encode()).hexdigest()


def windows_key():
    key = os.environ.get("GROQ_API_KEY")
    if not key and os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as handle:
                key, _ = winreg.QueryValueEx(handle, "GROQ_API_KEY")
        except FileNotFoundError:
            key = None
    if not isinstance(key, str) or not re.fullmatch(r"gsk_[A-Za-z0-9_-]{15,160}", key):
        raise ModelFailure("groq_key_unavailable")
    return key


def groq_request(path, body=None, *, key=None):
    """Use the Windows client for a wall-clock deadline and bounded TLS response."""
    if (path, body is None) not in ((MODEL_PATH, True), (COMPLETION_PATH, False)):
        raise ModelFailure("invalid_provider_endpoint")
    key = key if key is not None else windows_key()
    config = "header = " + json.dumps("Authorization: Bearer " + key) + "\n"
    if body is not None:
        wire = json.dumps(body, separators=(",", ":"))
        config += 'header = "Content-Type: application/json"\n'
        config += "data-binary = " + json.dumps(wire) + "\n"
    system_root = Path(os.environ.get("SystemRoot", "C:/Windows"))
    curl = system_root / "System32/curl.exe"
    writeout = MARKER.decode() + "%{response_code}\n" + "\n".join(
        "%header{" + name + "}" for name in HEADERS)
    args = [str(curl), "-q", "--silent", "--noproxy", "*", "--proto", "=https",
            "--connect-timeout", "8", "--max-time", "25", "--max-filesize", "65536",
            "--write-out", writeout, "--config", "-", HOST + path]
    failure = None
    try:
        process = subprocess.run(args, input=config.encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 env={"SystemRoot": str(system_root)}, timeout=28)
    except subprocess.TimeoutExpired:
        failure = "model_timeout"
    except OSError:
        failure = "transport_unavailable"
    if failure:
        raise ModelFailure(failure)
    if process.returncode:
        raise ModelFailure("model_timeout" if process.returncode == 28 else "transport_error")
    raw, marker, trailer = process.stdout.rpartition(MARKER)
    values = trailer.split(b"\n")
    if not marker or len(values) != 1 + len(HEADERS) or not re.fullmatch(rb"\d{3}", values[0]):
        raise ModelFailure("runtime_response_error")
    headers = {name: int(value) for name, value in zip(HEADERS, values[1:], strict=True)
               if re.fullmatch(rb"\d{1,9}", value)}
    decoded = None
    claim_payload = None
    try:
        decoded = json.loads(raw)
        claim_payload = decoded["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError, RecursionError):
        pass
    if key.encode() in raw or key in json.dumps(decoded, ensure_ascii=False):
        raise ModelFailure("sensitive_provider_response")
    if isinstance(claim_payload, str):
        try:
            returned_claims = json.loads(claim_payload)
        except (ValueError, RecursionError):
            returned_claims = None
        if key in json.dumps(returned_claims, ensure_ascii=False):
            raise ModelFailure("sensitive_provider_response")
    return int(values[0]), headers, raw


def completion_body(messages, schema):
    return {"model": MODEL, "messages": messages, "reasoning_effort": "low", "temperature": 0,
            "max_completion_tokens": MAX_COMPLETION_TOKENS,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "drift_claims", "strict": True, "schema": schema}}}


def serialized_size(body):
    return len(json.dumps(body, separators=(",", ":")).encode())


def check_model(request=groq_request):
    code, _, raw = request(MODEL_PATH)
    if code != 200:
        raise ModelFailure("model_access_unconfirmed")
    try:
        model = json.loads(raw)
        if model["id"] != MODEL or model.get("active", True) is not True:
            raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise ModelFailure("model_access_unconfirmed") from exc
    return MODEL


@dataclass(frozen=True)
class FreeQuota:
    requests_per_minute: int
    requests_per_day: int
    tokens_per_minute: int
    tokens_per_day: int
    input_tokens_per_minute: int = 0
    output_tokens_per_minute: int = 0

    def __post_init__(self):
        required = (self.requests_per_minute, self.requests_per_day, self.tokens_per_minute, self.tokens_per_day)
        optional = (self.input_tokens_per_minute, self.output_tokens_per_minute)
        if any(type(n) is not int or n <= 0 for n in required) or any(type(n) is not int or n < 0 for n in optional):
            raise ValueError("quota numbers must come from the Free organization and project limits")
        if bool(optional[0]) != bool(optional[1]):
            raise ValueError("provide both split token limits or neither")


class AttemptBudget:
    def __init__(self, quota, path=BUDGET):
        self.path = path
        self.quota = quota
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS attempts (at REAL, input INTEGER, output INTEGER)")

    def reserve(self, input_tokens, output_tokens):
        for _ in range(2):
            delay = self._reserve(input_tokens, output_tokens)
            if delay == 0:
                return
            sleep(delay)
        raise ModelFailure("local_rate_limit")

    def _reserve(self, input_tokens, output_tokens):
        q = self.quota
        need = input_tokens + output_tokens
        with closing(sqlite3.connect(self.path, isolation_level="IMMEDIATE")) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now = time()
            rows = db.execute("SELECT at, input, output FROM attempts ORDER BY at").fetchall()
            if len(rows) >= MAX_REQUESTS:
                raise ModelFailure("request_budget_exhausted")
            day = [row for row in rows if row[0] > now - 86400]
            if len(day) >= q.requests_per_day or sum(i + o for _, i, o in day) + need > q.tokens_per_day:
                raise ModelFailure("local_daily_limit")
            if (need > q.tokens_per_minute or
                    (q.input_tokens_per_minute and (input_tokens > q.input_tokens_per_minute
                                                    or output_tokens > q.output_tokens_per_minute))):
                raise ModelFailure("local_token_limit")
            minute = [row for row in day if row[0] > now - 60]
            for removed in range(len(minute) + 1):
                remaining = minute[removed:]
                inputs = sum(i for _, i, _ in remaining) + input_tokens
                outputs = sum(o for _, _, o in remaining) + output_tokens
                if (len(remaining) < q.requests_per_minute and inputs + outputs <= q.tokens_per_minute
                        and (not q.input_tokens_per_minute or
                             (inputs <= q.input_tokens_per_minute and outputs <= q.output_tokens_per_minute))):
                    if removed:
                        return max(.05, minute[removed - 1][0] + 60 - now + .05)
                    break
            db.execute("INSERT INTO attempts VALUES (?, ?, ?)", (now, input_tokens, output_tokens))
            return 0

    def count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]


def completion_usage(data):
    usage = data.get("usage", {})
    if not isinstance(usage, dict):
        return {}
    return {name: usage[name] for name in ("prompt_tokens", "completion_tokens", "total_tokens")
            if type(usage.get(name)) is int and 0 <= usage[name] <= 131072}


class GroqBackend:
    """Implements the same completion contract as LocalCPU, with an explicit egress allowlist."""
    def __init__(self, budget, approved, *, request=groq_request):
        self.budget = budget
        self.approved = frozenset(approved)
        self.request = request
        self.stopped = None
        self.last_trace = {}

    def complete(self, messages, *, schema=None):
        trace = self.last_trace = {"provider": "groq", "model": MODEL, "attempted": False}
        if request_digest(messages, schema) not in self.approved or schema is None:
            raise ModelFailure("outbound_policy_denied")
        if self.stopped:
            raise ModelFailure(self.stopped)
        body = completion_body(messages, schema)
        size = serialized_size(body)
        if size > MAX_REQUEST_BYTES:
            raise ModelFailure("context_limit")
        reserve_started = perf_counter()
        self.budget.reserve(size + 256, MAX_COMPLETION_TOKENS)
        trace["quota_seconds"] = perf_counter() - reserve_started
        trace["attempted"] = True
        call_started = perf_counter()
        try:
            code, headers, raw = self.request(COMPLETION_PATH, body)
        finally:
            trace["http_seconds"] = perf_counter() - call_started
        trace.update(http_status=code, rate_limit=headers)
        if code == 429:
            self.stopped = "provider_rate_limit"
        elif code in (400, 401, 402, 403, 404):
            self.stopped = {400: "provider_rejected_schema_or_request", 401: "provider_auth_failed",
                            402: "provider_payment_required", 403: "provider_forbidden",
                            404: "provider_model_not_found"}[code]
        elif headers.get("x-ratelimit-remaining-requests") == 0:
            self.stopped = "provider_daily_limit"
        if code != 200:
            raise ModelFailure(self.stopped or "provider_error")
        try:
            data = json.loads(raw)
            trace["usage"] = completion_usage(data)
            if data["model"] != MODEL:
                raise ModelFailure("provider_model_mismatch")
            choice = data["choices"][0]
            if choice.get("finish_reason") == "length":
                raise ModelFailure("output_limit")
            if choice.get("finish_reason") != "stop":
                raise ModelFailure("incomplete_provider_output")
            content = choice["message"]["content"]
            if not isinstance(content, str) or len(content.encode()) > 12000:
                raise ValueError
        except (KeyError, IndexError, AttributeError, TypeError, ValueError, RecursionError) as exc:
            raise ModelFailure("runtime_response_error") from exc
        return content, trace.get("usage", {})
