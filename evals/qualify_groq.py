"""Plan and, only by explicit opt-in, run the public Groq qualification matrix."""

import argparse
from collections import Counter
from dataclasses import asdict
from functools import partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from drift.corpus import MANIFEST, parse, verified_files
from drift.generation import ModelFailure
from drift.groq_backend import (AttemptBudget, FreeQuota, GroqBackend, MAX_REQUEST_BYTES, MODEL,
                                check_model, completion_body, groq_request, request_digest, serialized_size, windows_key)
from drift.index import Profile, STORE, activate
from drift.local_cpu import sha_file
from drift.prose_experiment import prepare_public_prompt, propose
from drift.qualification import fixtures
from drift.structured_facts import prepare, render, unsupported
from .grade_requalification import key, measure, percentile, structured_grade
from .requalify_generation import ARCHIVED, EXTENSION, SEED, extension_case, jsonl, passage, seed_case, source_key

LEGACY = Path("evals/receipts/generation-requalification")
PINS = {
    SEED: "cfddc46c2c305471d49a2379d3b6bf9fa369388cf3ca1aa8535932fba9088122",
    EXTENSION: "1f3cb78ec6ef7ae49c523447d0abae8f88d1b04564251d255870d4095ac6759c",
    MANIFEST: "e169501ef2226867a3ac13ead8139c2cc2c14bb3b4e695c21f8249d59138612a",
}
LOCAL_ONLY = {"deployed", "unrelated", "denied", "missing"}


def cases_for_run():
    if any(sha_file(path) != digest for path, digest in PINS.items()):
        raise ValueError("approved input digest mismatch")
    return {"seed": jsonl(SEED), "extension": jsonl(EXTENSION)}


def plan(run_cases):
    _, refs, _, injection = fixtures()
    records = parse(verified_files(MANIFEST))
    canonical = [r.record() for r in records]
    pinned = {passage(row): row["event_release"] for row in canonical}
    for p in refs.values():
        if p.access == "public" and p.key.startswith(f"{p.release}/"):
            pinned.setdefault(p, None)
    # Prior comparison conditions contained a public synthetic instruction. Keep it local.
    synthetic = {refs["5.0.0", "injection"], passage(injection.record())}
    by_id = {r["id"]: r for r in [*canonical, injection.record()]}
    by_key = {source_key(r): r for r in canonical}
    by_key["synthetic/injection.txt"] = injection.record()
    by_span = {(r["release"], r["path"], r["start"], r["end"]): r for r in canonical}
    archived = {r["case"]: r for r in jsonl(ARCHIVED) if r["condition"] == "fixed"}
    questions = {(subset, r["id"]): r["question"] for subset, rows in run_cases.items()
                 for r in rows if r["id"] not in LOCAL_ONLY}
    pairs = []
    with TemporaryDirectory(dir=STORE) as tmp:
        normal, attack = Path(tmp) / "normal", Path(tmp) / "attack"
        activate(records, normal)
        activate([*records, injection], attack)
        for condition in ("fixed", "bm25"):
            for subset, rows in run_cases.items():
                for case in rows:
                    case_key = subset, case["id"]
                    if subset == "seed":
                        root = attack if case["id"] == "injection" else normal
                        args = seed_case(case, condition, root, archived[case["id"]], by_key, by_id)
                    else:
                        args = extension_case(case, condition, normal, by_id, by_span)
                    request, route, candidates, passages, diagnostics, versions = args
                    prepared, choices = (prepare(request, candidates) if request and route == "resolved" else
                                         (unsupported("request_outside_contract", route if route in (
                                             "unknown_version", "needs_version", "index_unavailable",
                                             "invalid_request") else "insufficient_evidence"), {}))
                    row = {"case": case["id"], "subset": subset, "condition": condition, "method": "Groq-prose",
                           "routing": diagnostics["routing"], "contract_route": route,
                           "local_g3": render(prepared, choices)["status"],
                           "synthetic_passages_removed": sum(p in synthetic for group in passages.values() for p in group)}
                    prompt = None
                    if case_key not in questions:
                        reason = "local_only_question"
                    elif not all(versions):
                        reason = "unresolved_release"
                    elif diagnostics["routing"] in ("index_unavailable", "invalid_request"):
                        reason = diagnostics["routing"]
                    elif route in ("index_unavailable", "invalid_request", "retrieval_contract_unsatisfied"):
                        reason = route
                    elif subset == "extension" and case["request"]["operation"] == "compare" and prepared["status"] != "answered":
                        reason = "insufficient_comparison_evidence"
                    else:
                        eligible = {side: [p for p in group if p not in synthetic] for side, group in passages.items()}
                        try:
                            prompt = prepare_public_prompt(
                                case_key, case["question"], approved_questions=questions, profile=Profile.PUBLIC,
                                side_versions=dict(zip(eligible, versions, strict=True)), passages=eligible,
                                pinned=pinned, prepared=prepared)
                            if serialized_size(completion_body(prompt.messages, prompt.schema)) > MAX_REQUEST_BYTES:
                                prompt = None
                                reason = "context_limit"
                            else:
                                reason = None
                        except ModelFailure as exc:
                            reason = str(exc)
                    row["preflight"] = reason or "eligible"
                    pairs.append((row, prompt))
    return pairs


def execute(destination, pairs, backend):
    with (destination / "outputs.jsonl").open("x", encoding="utf-8", newline="\n") as output:
        for row, prompt in pairs:
            start = perf_counter()
            if not prompt:
                reason = row["preflight"]
                domain = {"unresolved_release": row["contract_route"], "no_eligible_context": "insufficient_evidence",
                          "insufficient_comparison_evidence": "insufficient_evidence",
                          "index_unavailable": "index_unavailable", "invalid_request": "invalid_request"}
                result = unsupported(reason, domain.get(reason, "excluded"))
            elif backend is None:
                result = unsupported("dry_run", "not_executed")
            else:
                backend.last_trace = {}
                try:
                    result = propose(backend, prompt, row)
                except ModelFailure as exc:
                    result = unsupported(str(exc), "provider_failure")
                row["trace"] = {**backend.last_trace, "verification": result["status"], "failure": result.get("reason")}
            row.update(result=result, method_seconds=perf_counter() - start)
            if row.get("trace", {}).get("attempted"):
                row["model_call_seconds"] = row["trace"]["http_seconds"]
            output.write(json.dumps(row) + "\n")
            output.flush()


def summarize(destination, labels, grade_file=None):
    rows = jsonl(destination / "outputs.jsonl")
    historical = jsonl(LEGACY / "current/outputs.jsonl")
    prior = {(r["condition"], r["subset"], r["case"], r["method"]): r for r in historical}
    approved = {key(g): g for g in jsonl(grade_file)} if grade_file else None
    groups = {}
    files = verified_files(MANIFEST) if approved is not None else None
    for condition in ("fixed", "bm25"):
        for subset in ("seed", "extension"):
            group = [r for r in rows if r["condition"] == condition and r["subset"] == subset]
            explanation = {"opportunities": len(group), "preflight": dict(Counter(r["preflight"] for r in group)),
                           "outcomes": dict(Counter(r["result"]["status"] for r in group))}
            attempted = [r for r in group if r.get("trace", {}).get("attempted")]
            explanation["attempts"] = len(attempted)
            explanation["deterministic_rejections"] = dict(Counter(
                r["result"]["reason"] for r in group if r["result"]["status"] == "verification_failed"))
            explanation["call_seconds"] = percentile([r["model_call_seconds"] for r in attempted])
            explanation["transport_outcomes"] = dict(Counter(r["result"]["reason"] for r in attempted
                                                           if r["result"]["status"] == "provider_failure"))
            explanations = [r for r in group if r["result"]["status"] == "prose_candidate"]
            explanation["unreviewed_candidates_beyond_g3"] = [
                r["case"] for r in explanations if r["local_g3"] != "answered"]
            observed_usage = [r["trace"]["usage"] for r in attempted if r["trace"].get("usage")]
            explanation["usage_samples"] = len(observed_usage)
            explanation["usage_totals"] = dict(sum_counters(observed_usage))
            g3 = [prior[condition, subset, r["case"], "G3"] for r in group]
            g1 = [prior[condition, subset, r["case"], "G1"] for r in group]
            explanation["historical_current_matrix"] = {"G3_covered": sum(r["result"]["status"] == "answered" for r in g3),
                                                         "Qwen_G1_proposals": sum(r["result"]["status"] == "prose_candidate" for r in g1)}
            if approved is not None:
                explanation["provisional_semantic_metrics"] = measure(group, labels, approved, {})
                paired = Counter()
                eligible_pairs = Counter()
                for row, baseline in zip(group, g3, strict=True):
                    label = labels[subset, row["case"]]
                    base_correct = structured_grade(baseline, label, files)[0]
                    grade = approved.get(key(row), {})
                    answerable = label["fact"] is not None if subset == "seed" else label["answerable"]
                    candidate_correct = (answerable and row["result"]["status"] == "prose_candidate"
                                         and grade.get("complete") and all(mark == "C" for mark in grade["marks"]))
                    outcome = ("gain" if candidate_correct and not base_correct else
                               "loss" if base_correct and not candidate_correct else "unchanged")
                    paired[outcome] += 1
                    if row["preflight"] == "eligible":
                        eligible_pairs[outcome] += 1
                explanation["paired_g3_full_matrix"] = dict(paired)
                explanation["paired_g3_outbound_eligible_subset"] = dict(eligible_pairs)
            groups[condition + "/" + subset] = explanation
    report = {"groups": groups, "semantic_grade_status": "provisional" if approved is not None else "unmeasured"}
    (destination / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def sum_counters(rows):
    totals = Counter()
    for usage in rows:
        totals.update(usage)
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-model", action="store_true", help="authenticated GET only")
    parser.add_argument("--quota", type=Path, help="organization/project Free limits JSON verified in the console")
    parser.add_argument("--confirm-free-tier", action="store_true")
    parser.add_argument("--run-hosted", action="store_true", help="explicitly authorize outbound development fixtures")
    parser.add_argument("--grades", type=Path, help="re-score saved outcomes with independent provisional grades")
    args = parser.parse_args()
    if args.check_model:
        if args.run_hosted or args.grades:
            parser.error("--check-model is metadata only")
        try:
            print(json.dumps({"model": check_model(), "status": "available", "inference_requests": 0}))
        except ModelFailure as exc:
            parser.exit(1, str(exc) + "\n")
        return
    if args.output is None:
        parser.error("--output is required for a plan or experiment")
    if args.run_hosted and (not args.confirm_free_tier or args.quota is None or args.grades):
        parser.error("hosted inference requires explicit opt-in and verified Free organization/project quota")
    run_cases = cases_for_run()
    labels = {(subset, row["id"]): row for subset, cases in run_cases.items() for row in cases}
    if args.grades:
        summarize(args.output, labels, args.grades)
        return
    pairs = plan(run_cases)
    backend = None
    if args.run_hosted and args.output.exists():
        parser.error("output already exists")
    if args.run_hosted:
        try:
            quota = FreeQuota(**json.loads(args.quota.read_bytes()))
            transport = partial(groq_request, key=windows_key())
            check_model(transport)
            allowed = {request_digest(p.messages, p.schema) for _, p in pairs if p}
            backend = GroqBackend(AttemptBudget(quota), allowed, request=transport)
        except (ModelFailure, ValueError, TypeError, OSError) as exc:
            parser.exit(1, (str(exc) if isinstance(exc, ModelFailure) else "free_quota_or_runtime_unavailable") + "\n")
    args.output.mkdir(parents=True, exist_ok=False)
    before = backend.budget.count() if backend else 0
    execute(args.output, pairs, backend)
    summarize(args.output, labels)
    after = backend.budget.count() if backend else 0
    run = {"model": MODEL, "mode": "hosted" if backend else "dry_run", "local_spend_inr": 0 if not backend else None,
           "quota": asdict(backend.budget.quota) if backend else None,
           "account_plan": "operator_confirmed_free" if backend else "unverified",
           "calls_before": before, "calls_after": after, "candidate_calls": sum(bool(row.get("trace", {}).get("attempted")) for row, _ in pairs),
           "source_pins": {path.as_posix(): sha for path, sha in PINS.items()}}
    (args.output / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"opportunities": len(pairs), "eligible": sum(bool(p) for _, p in pairs),
                      "inference_requests": after - before}))


if __name__ == "__main__":
    main()
