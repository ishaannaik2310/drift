"""One authorized diagnostic retry of the frozen STORAGES request."""

import argparse
from functools import partial
import json
from pathlib import Path
import re

from drift.generation import ModelFailure
from drift.groq_backend import (AttemptBudget, FreeQuota, GroqBackend, check_model, completion_body, groq_request,
                                request_digest, serialized_size, windows_key)
from drift.local_cpu import sha_file
from drift.prose_experiment import propose
from drift.structured_facts import unsupported
from .qualify_groq import cases_for_run, plan
from .requalify_generation import jsonl


ROOT = Path("evals/receipts/hosted-qualification")
CASE = ("fixed", "extension", "release-unchanged-storages")
ERROR_CODES = frozenset({"invalid_request_error", "invalid_request", "validation_error", "json_validate_failed",
                         "invalid_json_schema", "invalid_response_format", "context_length_exceeded",
                         "max_tokens_exceeded", "max_completion_tokens_exceeded", "model_not_found",
                         "model_decommissioned", "blocked_api_access", "payment_required", "rate_limit_exceeded",
                         "authentication_error", "permission_error", "invalid_api_key", "server_error",
                         "invalid_json", "invalid_parameter", "invalid_schema"})
ERROR_PARAMS = frozenset({"messages", "model", "response_format", "max_completion_tokens", "reasoning_effort",
                          "temperature", "json_schema", "schema"})
SIGNALS = {
    "generated_json_validation": ("failed to generate json", "does not match the expected schema",
                                  "does not match the json schema", "failed to validate json",
                                  "failed to generate valid json", "failed to generate a valid json"),
    "request_schema_validation": ("invalid schema", "schema is invalid", "invalid json schema",
                                  "unsupported schema", "invalid response_format"),
    "token_limit": ("max_completion_tokens", "maximum completion tokens", "maximum number of tokens",
                    "max tokens", "token limit", "context length", "ran out of tokens", "context window"),
    "payment_or_billing": ("payment required", "billing", "spend limit", "blocked_api_access", "upgrade your plan"),
    "rate_limit": ("rate limit", "too many requests"),
}


def sanitized_error(raw):
    try:
        body = json.loads(raw)
        error = body["error"]
        if type(error) is not dict:
            return {"format": "unrecognized"}
    except (TypeError, ValueError, KeyError, RecursionError):
        return {"format": "unrecognized"}
    safe = {"format": "groq_error_object"}
    for field, allowed in (("type", ERROR_CODES), ("code", ERROR_CODES), ("param", ERROR_PARAMS)):
        item = error.get(field)
        if type(item) is str and item in allowed:
            safe[field] = item
    message = error.get("message")
    if isinstance(message, str):
        text = message.lower()
        safe["signals"] = [signal for signal, phrases in SIGNALS.items() if any(p in text for p in phrases)]
    safe["failed_generation_present"] = "failed_generation" in error
    return safe


def case_key(row):
    return row["condition"], row["subset"], row["case"]


def frozen_retry(request_id):
    origin = ROOT / "live"
    frozen = json.loads((origin / "preflight.json").read_text())
    prior = json.loads((origin / "run.json").read_text())
    if prior["account_plan"] != "operator_confirmed_free" or prior["calls_after"] != 15:
        raise ValueError("original Free qualification does not match the diagnostic authorization")
    if any(sha_file(Path(path)) != digest for path, digest in frozen["frozen_sha256"].items()):
        raise ValueError("frozen experiment files changed")
    original, = (row for row in jsonl(origin / "outputs.jsonl") if case_key(row) == CASE)
    if original["trace"].get("http_status") != 400 or not original["trace"].get("attempted"):
        raise ValueError("original failed request does not match")
    failure, = (entry for entry in frozen["matrix"] if case_key(entry) == CASE)
    (_, prompt), = ((row, p) for row, p in plan(cases_for_run()) if case_key(row) == CASE)
    if not prompt or request_digest(prompt.messages, prompt.schema) != failure["request_digest"]:
        raise ValueError("diagnostic request differs from the frozen request")
    destination = ROOT / "diagnostic-storages"
    if destination.exists():
        raise ValueError("diagnostic receipt already exists; no dispatch")
    budget = AttemptBudget(FreeQuota(**prior["quota"]))
    before = budget.count()
    if before != 15:
        raise ValueError("persistent ledger no longer permits this one diagnostic")
    transport = partial(groq_request, key=windows_key())
    check_model(transport)
    destination.mkdir(exist_ok=False)
    record = {"original_provider_request_id": request_id, "original_request_id_source": "operator_console",
              "original_status": 400, "condition": CASE[0], "subset": CASE[1], "case": CASE[2],
              "request_digest": failure["request_digest"],
              "serialized_request_bytes": serialized_size(completion_body(prompt.messages, prompt.schema)),
              "ledger_before": before, "budget_cap": 60,
              "original_files_sha256": {p.name: sha_file(p) for p in origin.iterdir() if p.is_file()}}
    with (destination / "intent.json").open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2)

    def capture(path, body):
        status, headers, raw = transport(path, body)
        if status != 200:
            record["provider_error"] = sanitized_error(raw)
        return status, headers, raw

    adapter = GroqBackend(budget, {failure["request_digest"]}, request=capture)
    try:
        record["result"] = propose(adapter, prompt, record)
    except ModelFailure as exc:
        record["result"] = unsupported(str(exc), "provider_failure")
    record["trace"] = adapter.last_trace
    record["ledger_after"] = budget.count()
    record["diagnostic_attempts"] = record["ledger_after"] - before
    with (destination / "result.json").open("x", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
        f.write("\n")
    if record["diagnostic_attempts"] != 1:
        raise ValueError("unexpected diagnostic ledger delta")
    print(json.dumps({"attempts": record["diagnostic_attempts"], "http_status": record["trace"].get("http_status"),
                      "provider_error": record.get("provider_error"), "result": record["result"]["status"],
                      "ledger_after": record["ledger_after"]}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-request-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"req_[A-Za-z0-9]{15,50}", args.original_request_id):
        parser.error("unexpected provider request ID format")
    frozen_retry(args.original_request_id)


if __name__ == "__main__":
    main()
