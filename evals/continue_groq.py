"""Run the approved, previously undispatched portion of the frozen Groq matrix."""

import argparse
from functools import partial
import json
from pathlib import Path
from time import perf_counter

from drift.generation import ModelFailure
from drift.groq_backend import (AttemptBudget, FreeQuota, GroqBackend, MODEL, check_model, groq_request,
                                request_digest, windows_key)
from drift.local_cpu import sha_file
from drift.prose_experiment import propose
from drift.structured_facts import unsupported
from .diagnose_groq import ROOT, case_key, sanitized_error
from .qualify_groq import cases_for_run, plan
from .requalify_generation import jsonl


DEST = ROOT / "continuation"
FIRST = ("fixed", "extension", "prose-memory")
SAFE_TO_CONTINUE = {"case_generation_schema_failure", "provider_transient_error", "model_timeout",
                    "output_limit", "incomplete_provider_output"}
PAYMENT_CODES = {"blocked_api_access", "payment_required"}


def approved_cases():
    original = ROOT / "live"
    preflight = json.loads((original / "preflight.json").read_bytes())
    if any(sha_file(Path(name)) != digest for name, digest in preflight["frozen_sha256"].items()):
        raise ValueError("frozen experiment file changed")
    diagnostic = json.loads((ROOT / "diagnostic-storages/result.json").read_bytes())
    if (diagnostic["ledger_after"], diagnostic["diagnostic_attempts"]) != (16, 1) or any(
            sha_file(original / name) != digest for name, digest in diagnostic["original_files_sha256"].items()):
        raise ValueError("prior qualification or diagnostic receipt changed")
    expected = {case_key(row): row for row in preflight["matrix"]}
    saved = {case_key(row): row for row in jsonl(original / "outputs.jsonl")}
    rebuilt = plan(cases_for_run())
    if len(expected) != 56 or expected.keys() != saved.keys() or len(rebuilt) != 56:
        raise ValueError("original case matrix changed")
    remaining = []
    for row, prompt in rebuilt:
        name = case_key(row)
        original_row = saved[name]
        digest = request_digest(prompt.messages, prompt.schema) if prompt else None
        if (original_row["preflight"], expected[name]["preflight"], expected[name]["request_digest"]) != (
                row["preflight"], row["preflight"], digest):
            raise ValueError("frozen request mismatch")
        if prompt and not original_row.get("trace", {}).get("attempted"):
            remaining.append((row, prompt, digest))
    if len(remaining) != 25 or {case_key(row) for row, _, _ in remaining} & {
            case_key(row) for row in saved.values() if row.get("trace", {}).get("attempted")}:
        raise ValueError("remaining scope differs from the 25 authorized pairs")
    if sum(case_key(row) == FIRST for row, _, _ in remaining) != 1:
        raise ValueError("priority prose case is missing")
    return sorted(remaining, key=lambda item: 0 if case_key(item[0]) == FIRST else
                  1 if item[0]["condition"] == "bm25" else 2)


def plan_rows(pairs):
    return [{"condition": row["condition"], "subset": row["subset"], "case": row["case"], "request_digest": digest}
            for row, _, digest in pairs]


def error_disposition(status, error):
    signals = set(error.get("signals", ()))
    if status == 402 or error.get("code") in PAYMENT_CODES or "payment_or_billing" in signals:
        return "provider_payment_required", "Provider reported a payment or billing restriction."
    if status in (401, 403) or error.get("code") in {"invalid_api_key", "authentication_error", "permission_error"}:
        return "provider_access_failure", "Provider denied access."
    if status == 429 or error.get("code") == "rate_limit_exceeded" or "rate_limit" in signals:
        return "provider_rate_limit", "Provider quota or rate limit was reached."
    if error.get("code") in {"invalid_json_schema", "invalid_response_format", "invalid_schema"} or (
            "request_schema_validation" in signals):
        return "provider_request_schema_failure", "Provider reported an invalid request schema."
    if status in (400, 422) and (error.get("code") == "json_validate_failed" or (
            "generated_json_validation" in signals and error.get("failed_generation_present"))):
        return "case_generation_schema_failure", "Provider could not validate this case's generated JSON."
    if status in (408, 500, 502, 503, 504):
        return "provider_transient_error", "Provider returned a request timeout or service error."
    return "provider_unclassified_rejection", "Provider rejected the request without an allowlisted case-specific cause."


def dispatch(pairs, quota, transport):
    budget = AttemptBudget(quota)
    if budget.count() != 16:
        raise ValueError("continuation requires the original 16 ledger entries; no replay")
    check_model(transport)
    api_error = {}

    def capture(path, body):
        status, headers, raw = transport(path, body)
        if status != 200:
            error = sanitized_error(raw)
            reason, message = error_disposition(status, error)
            api_error.update(http_status=status, rate_limit=headers, provider_error=error, message=message)
            raise ModelFailure(reason)
        return status, headers, raw

    backend = GroqBackend(budget, {digest for _, _, digest in pairs}, request=capture)
    stop = None
    start = perf_counter()
    with (DEST / "outputs.jsonl").open("x", encoding="utf-8", newline="\n") as out:
        for row, prompt, _ in pairs:
            if stop is not None:
                row["result"] = unsupported(stop, "not_dispatched_after_stop")
                row["trace"] = {"attempted": False}
            else:
                api_error.clear()
                backend.last_trace = {}
                case_start = perf_counter()
                try:
                    row["result"] = propose(backend, prompt, row)
                except ModelFailure as exc:
                    reason = str(exc)
                    row["result"] = unsupported(reason, "provider_failure")
                    if reason not in SAFE_TO_CONTINUE:
                        stop = reason
                row["trace"] = {**backend.last_trace, **api_error}
                row["trace"]["verification"] = row["result"]["status"]
                row["method_seconds"] = perf_counter() - case_start
                if row["trace"].get("attempted"):
                    row["model_call_seconds"] = row["trace"]["http_seconds"]
                if backend.stopped is not None:
                    stop = backend.stopped
            out.write(json.dumps(row) + "\n")
            out.flush()
    report = {"model": MODEL, "operator_confirmed_free": True, "ledger_before": 16,
              "ledger_after": budget.count(), "elapsed_seconds": perf_counter() - start,
              "stop_reason": stop, "planned": len(pairs), "retries": 0,
              "additional_expenditure_inr": 0}
    report["attempts"] = report["ledger_after"] - 16
    with (DEST / "run.json").open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-plan", action="store_true")
    parser.add_argument("--confirm-free-tier", action="store_true")
    parser.add_argument("--quota", type=Path)
    args = parser.parse_args()
    pairs = approved_cases()
    rows = plan_rows(pairs)
    if args.record_plan:
        if args.confirm_free_tier or args.quota:
            parser.error("--record-plan is local only")
        DEST.mkdir(exist_ok=False)
        with (DEST / "preflight.json").open("x", encoding="utf-8") as out:
            json.dump({"methodology": "prose first, then BM25, then other fixed; original order within tiers",
                       "hard_stop": "auth, billing, security, quota, invalid shared schema, unclassified rejection",
                       "no_retry": True, "pairs": rows}, out, indent=2)
        print(json.dumps({"recorded_pairs": len(rows), "first": rows[0]}))
        return
    if not args.confirm_free_tier or args.quota is None:
        parser.error("live continuation requires newly confirmed Free account and quota")
    preflight = json.loads((DEST / "preflight.json").read_bytes())
    if rows != preflight["pairs"] or (DEST / "outputs.jsonl").exists():
        raise ValueError("recorded order mismatch or prior dispatch")
    quota = FreeQuota(**json.loads(args.quota.read_bytes()))
    transport = partial(groq_request, key=windows_key())
    result = dispatch(pairs, quota, transport)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
