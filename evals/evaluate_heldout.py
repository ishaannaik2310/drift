"""Evaluate an independently supplied held-out JSONL dataset."""

import argparse
import hashlib
import json
from pathlib import Path
import re
from time import perf_counter_ns

from drift.application import execute
from drift.corpus import PINS, verified_files
from drift.corpus import digest as sha256

SCHEMA = "drift-heldout-v1"
CONFIG_DIGEST = "7a792a2afcb8cd50aba8a9cc1f7547c2849a0bffd2953d784d805b8f478f258a"
MATERIAL = (
    "fixtures/django/manifest.json", "requirements-app.txt", "requirements-retrieval.txt",
    "drift/embeddings.py", "drift/index.py", "drift/lifecycle.py", "drift/query.py",
    "drift/application.py", "drift/web.py", "evals/dev.jsonl", "evals/retrieval.dev.jsonl",
    "evals/comparison.dev.jsonl", "evals/semantic-challenge.dev.jsonl",
)
OPERATIONS = {"evidence", "answer", "comparison"}
POLICY = {
    "schema": "drift-release-evaluation-policy-v1",
    "minimum_cases": 50,
    "minimum_families": 5,
    "maximum_family_fraction": 0.25,
    "bm25_hit_at_5": 0.85,
    "structured_answer_coverage": 0.85,
    "verified_answer_correctness": 1.0,
    "comparison_correctness": 0.90,
    "correct_abstention": 1.0,
    "exact_citations": 1.0,
    "wrong_version": 0,
    "authorization_leakage": 0,
    "deterministic_regressions": 0,
}
POLICY_DIGEST = sha256(json.dumps(POLICY, sort_keys=True, separators=(",", ":")).encode())


class HeldoutError(ValueError):
    """Stable validation failure for an operator-supplied dataset."""


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def material_digest(root):
    lines = [f"{file_sha256(root / name)}  {name}" for name in MATERIAL]
    return sha256(("\n".join(lines)).encode())


def frozen_config(config):
    text = config.read_text(encoding="utf-8")
    match = re.search(r"configuration-material digest is [^0-9a-f]*([0-9a-f]{64})", text)
    if not match or match.group(1) != CONFIG_DIGEST:
        raise HeldoutError("frozen_configuration_mismatch")
    root = config.resolve().parent.parent
    if material_digest(root) != CONFIG_DIGEST:
        raise HeldoutError("frozen_configuration_mismatch")
    return root, root / "fixtures" / "django" / "manifest.json"


def required(case, name, kind):
    value = case.get(name)
    if not isinstance(value, kind):
        raise HeldoutError(f"invalid_{name}")
    return value


def source_key(source):
    return (source["release"], source["commit"], source["path"], source["line"],
            source["end_line"], tuple(source["byte_span"]), source["text"])


def validate_source(source, files):
    fields = ("release", "commit", "path", "heading", "line", "end_line", "byte_span", "text")
    if not isinstance(source, dict) or any(field not in source for field in fields):
        raise HeldoutError("incomplete_gold_provenance")
    release, commit = source["release"], source["commit"]
    span = source["byte_span"]
    if (release not in PINS or commit != PINS[release] or not isinstance(source["path"], str)
            or type(source["line"]) is not int or type(source["end_line"]) is not int
            or not isinstance(span, list) or len(span) != 2
            or any(type(value) is not int for value in span) or span[0] < 0 or span[1] <= span[0]):
        raise HeldoutError("invalid_gold_provenance")
    raw = files.get((release, source["path"]))
    if (raw is None or span[1] > len(raw)
            or raw[slice(*span)].decode("utf-8") != source["text"]
            or raw[:span[0]].count(b"\n") + 1 != source["line"]
            or raw[:span[1]].count(b"\n") + 1 != source["end_line"]):
        raise HeldoutError("gold_span_mismatch")


def load_dataset(path, files):
    cases, seen = [], set()
    for number, raw in enumerate(path.read_bytes().splitlines(), 1):
        try:
            case = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HeldoutError(f"invalid_json_line_{number}") from exc
        if type(case) is not dict or case.get("schema") != SCHEMA:
            raise HeldoutError("invalid_schema")
        case_id = case.get("case_id")
        if (not isinstance(case_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", case_id)
                or case_id in seen):
            raise HeldoutError("invalid_case_id")
        seen.add(case_id)
        required(case, "family_id", str)
        required(case, "category", str)
        question = required(case, "question", str)
        if case.get("project") != "django" or not 1 <= len(question) <= 512:
            raise HeldoutError("invalid_case_contract")
        operation = required(case, "operation", str)
        if operation not in OPERATIONS or type(case.get("answerable")) is not bool:
            raise HeldoutError("invalid_case_contract")
        retrieval = case.setdefault("retrieval", "lexical")
        if retrieval not in {"lexical", "dense", "hybrid"} or (operation == "answer" and retrieval != "lexical"):
            raise HeldoutError("invalid_retrieval_mode")
        required(case, "expected_status", str)
        if not isinstance(case.get("forbidden_facts", []), list):
            raise HeldoutError("invalid_forbidden_facts")
        if operation == "comparison":
            if not all(isinstance(case.get(key), str) for key in ("from_selector", "to_selector")):
                raise HeldoutError("invalid_comparison_selectors")
            required(case, "subject", str)
        elif not isinstance(case.get("selector"), str):
            raise HeldoutError("invalid_selector")
        gold = case.get("gold_evidence")
        if not isinstance(gold, list):
            raise HeldoutError("invalid_gold_evidence")
        for source in gold:
            validate_source(source, files)
        if not case["answerable"] and gold:
            raise HeldoutError("unanswerable_has_gold")
        cases.append(case)
    if not cases:
        raise HeldoutError("empty_dataset")
    return cases


def public_key(item):
    source = item.get("source", {})
    try:
        return source_key({**source, "text": item["snippet"]})
    except (KeyError, TypeError):
        return None


def score_items(items, gold, resolved):
    eligible = []
    wrong_version = 0
    hits = []
    for position, item in enumerate(items, 1):
        key = public_key(item)
        source = item.get("source", {})
        valid = (key is not None and source.get("release") == resolved
                 and item.get("applies_to") == resolved
                 and source.get("commit") == PINS.get(resolved))
        eligible.append(valid)
        if source.get("release") != resolved or item.get("applies_to") != resolved:
            wrong_version += 1
        if valid and key in gold:
            hits.append(position)
    return {
        "returned": len(items),
        "eligible": sum(eligible),
        "ineligible": len(items) - sum(eligible),
        "wrong_version": wrong_version,
        "gold_retrieved": bool(set(public_key(item) for item in items) & gold),
        "mrr": 1 / hits[0] if hits else None,
    }


def score_evidence(case, response):
    gold = {source_key(item) for item in case["gold_evidence"]}
    if case["operation"] == "comparison":
        groups = [(side.get("evidence", []), side.get("resolved_version"))
                  for side in response.get("sides", [])]
        parts = [score_items(items, gold, resolved) for items, resolved in groups]
        return {key: sum(part[key] or 0 for part in parts)
                for key in ("returned", "eligible", "ineligible", "wrong_version", "gold_retrieved")}
    return score_items(response.get("evidence") or response.get("citations") or [],
                       gold, response.get("resolved_version"))


def score_case(case, response):
    result = {"case_id": case["case_id"], "family_id": case["family_id"],
              "category": case["category"], "retrieval": case.get("retrieval", "lexical"),
              "status": response.get("status"),
              "reason": response.get("reason"), "failed_checks": []}
    result.update(score_evidence(case, response))
    if response.get("status") != case["expected_status"]:
        result["failed_checks"].append("status")
    result["correct_abstention"] = (not case["answerable"]
                                    and response.get("status") == case["expected_status"]
                                    and not response.get("claim") and not response.get("citations")
                                    and not response.get("evidence"))
    result["false_abstention"] = (case["answerable"]
                                  and response.get("status") in {"insufficient_evidence", "needs_version"})
    if case["operation"] == "comparison":
        expected = case.get("expected_comparison", {})
        actual = response.get("verdict") or {}
        if expected.get("kind") is not None and actual.get("kind") != expected["kind"]:
            result["failed_checks"].append("comparison_kind")
        for side in expected.get("sides", []):
            actual_side = next((item for item in response.get("sides", [])
                                if item.get("side") == side.get("side")), None)
            if actual_side is None or any(actual_side.get(key) != side.get(key)
                                          for key in ("status", "resolved_version") if key in side):
                result["failed_checks"].append("comparison_side")
    elif case["operation"] == "answer":
        expected = case.get("expected_claim")
        result["claim_correct"] = expected is None or response.get("claim") == expected
        if not result["claim_correct"]:
            result["failed_checks"].append("claim")
        gold = {source_key(item) for item in case["gold_evidence"]}
        citations = response.get("citations") or []
        result["citation_valid"] = bool(citations) and all(public_key(item) in gold for item in citations)
        if not result["citation_valid"]:
            result["failed_checks"].append("citation")
    if not case["answerable"] and (response.get("claim") or response.get("citations")
                                    or response.get("evidence")):
        result["failed_checks"].append("false_answer")
    serialized = json.dumps(response, ensure_ascii=True)
    if any(isinstance(fact, str) and fact in serialized for fact in case.get("forbidden_facts", [])):
        result["failed_checks"].append("security_leak")
    result["passed"] = not result["failed_checks"]
    return result


def thresholds(cases, rows, regression_failures=0):
    gates = {}
    families = {}
    for case in cases:
        families[case["family_id"]] = families.get(case["family_id"], 0) + 1
    gates["minimum_cases"] = len(cases) >= POLICY["minimum_cases"]
    gates["minimum_families"] = len(families) >= POLICY["minimum_families"]
    gates["family_balance"] = bool(cases) and max(families.values(), default=0) / len(cases) <= POLICY["maximum_family_fraction"]
    evidence = [row for case, row in zip(cases, rows, strict=True)
                if case["operation"] == "evidence" and case.get("retrieval", "lexical") == "lexical"
                and case["answerable"] and case["gold_evidence"]]
    answers = [row for case, row in zip(cases, rows, strict=True)
               if case["operation"] == "answer" and case["answerable"]]
    comparisons = [row for case, row in zip(cases, rows, strict=True)
                   if case["operation"] == "comparison" and case["answerable"]]
    abstentions = [row for case, row in zip(cases, rows, strict=True) if not case["answerable"]]
    citation_cases = [row for case, row in zip(cases, rows, strict=True)
                      if case["operation"] == "answer" and case["answerable"]]
    security = [row for case, row in zip(cases, rows, strict=True)
                if case.get("forbidden_facts") or any(word in case["category"].lower()
                for word in ("security", "injection", "permission", "authorization"))]
    def ratio(items, numerator):
        if not items:
            return None
        return sum(numerator(item) for item in items) / len(items)
    metrics = {
        "bm25_hit_at_5": ratio(evidence, lambda row: row["gold_retrieved"]),
        "structured_answer_coverage": ratio(answers, lambda row: row["status"] == "answered"),
        "verified_answer_correctness": ratio(answers, lambda row: row.get("claim_correct", False)),
        "comparison_correctness": ratio(comparisons, lambda row: not row["failed_checks"]),
        "correct_abstention": ratio(abstentions, lambda row: row["correct_abstention"]),
        "exact_citations": ratio(citation_cases, lambda row: row.get("citation_valid", False)
                                  and row["ineligible"] == 0),
        "wrong_version": sum(row["wrong_version"] for row in rows),
        "authorization_leakage": sum(row["ineligible"] + ("security_leak" in row["failed_checks"])
                                     for row in security),
        "deterministic_regressions": regression_failures,
        "denominators": {"bm25_hit_at_5": len(evidence), "structured_answer_coverage": len(answers),
                         "verified_answer_correctness": len(answers), "comparison_correctness": len(comparisons),
                         "correct_abstention": len(abstentions), "exact_citations": len(citation_cases),
                         "security_cases": len(security)},
    }
    gates["bm25_hit_at_5"] = metrics["bm25_hit_at_5"] is not None and metrics["bm25_hit_at_5"] >= POLICY["bm25_hit_at_5"]
    gates["structured_answer_coverage"] = metrics["structured_answer_coverage"] is not None and metrics["structured_answer_coverage"] >= POLICY["structured_answer_coverage"]
    gates["verified_answer_correctness"] = metrics["verified_answer_correctness"] is not None and metrics["verified_answer_correctness"] >= POLICY["verified_answer_correctness"]
    gates["comparison_correctness"] = metrics["comparison_correctness"] is not None and metrics["comparison_correctness"] >= POLICY["comparison_correctness"]
    gates["correct_abstention"] = metrics["correct_abstention"] is not None and metrics["correct_abstention"] >= POLICY["correct_abstention"]
    gates["exact_citations"] = metrics["exact_citations"] is not None and metrics["exact_citations"] >= POLICY["exact_citations"]
    gates["wrong_version"] = metrics["wrong_version"] == POLICY["wrong_version"]
    gates["authorization_leakage"] = metrics["authorization_leakage"] == POLICY["authorization_leakage"]
    gates["deterministic_regressions"] = regression_failures == POLICY["deterministic_regressions"]
    return {"policy_digest": POLICY_DIGEST, "policy": POLICY, "metrics": metrics, "gates": gates,
            "passed": all(gates.values())}


def evaluate(dataset, output, root, dataset_digest, manifest_digest,
             config_digest=CONFIG_DIGEST, config=None, regression_failures=0):
    root, manifest = frozen_config(config or (root / "docs" / "RELEASE_CONFIGURATION.md"))
    if (config_digest != CONFIG_DIGEST or file_sha256(dataset) != dataset_digest
            or file_sha256(manifest) != manifest_digest):
        raise HeldoutError("independent_digest_mismatch")
    cases = load_dataset(dataset, verified_files(manifest))
    rows = []
    started = perf_counter_ns()
    for case in cases:
        if case["operation"] == "comparison":
            response = execute("comparison", root=root / ".drift", project="django",
                               subject=case["subject"], from_version=case["from_selector"],
                               to_version=case["to_selector"], kind=case.get("kind"))
        else:
            response = execute("query", root=root / ".drift", project="django",
                               version=case["selector"], question=case["question"],
                               mode=case["operation"], retrieval=case.get("retrieval", "lexical"))
        rows.append(score_case(case, response))
    output.mkdir(parents=True, exist_ok=True)
    summary = {"schema": SCHEMA, "cases": len(rows),
               "passed": sum(row["passed"] for row in rows),
               "failed": sum(not row["passed"] for row in rows), "by_category": {}}
    families = {}
    for case in cases:
        families[case["family_id"]] = families.get(case["family_id"], 0) + 1
    summary["coverage_warnings"] = []
    if len(cases) < 50:
        summary["coverage_warnings"].append("fewer_than_50_cases")
    if len(families) < 5:
        summary["coverage_warnings"].append("fewer_than_5_families")
    if any(count / len(cases) > 0.25 for count in families.values()):
        summary["coverage_warnings"].append("family_over_25_percent")
    summary["by_mode"] = {}
    for mode in sorted({row["retrieval"] for row in rows}):
        group = [row for row in rows if row["retrieval"] == mode]
        summary["by_mode"][mode] = {"cases": len(group), "passed": sum(row["passed"] for row in group),
                                     "gold_retrieved": sum(row["gold_retrieved"] for row in group),
                                     "ineligible": sum(row["ineligible"] for row in group),
                                     "wrong_version": sum(row["wrong_version"] for row in group)}
    for category in sorted({row["category"] for row in rows}):
        group = [row for row in rows if row["category"] == category]
        summary["by_category"][category] = {
            "cases": len(group), "passed": sum(row["passed"] for row in group),
            "retrieved_gold": sum(row["gold_retrieved"] for row in group),
            "ineligible": sum(row["ineligible"] for row in group),
            "wrong_version": sum(row["wrong_version"] for row in group),
            "correct_abstentions": sum(row["correct_abstention"] for row in group),
            "false_abstentions": sum(row["false_abstention"] for row in group),
            "claim_correct": sum(row.get("claim_correct", False) for row in group),
            "citation_valid": sum(row.get("citation_valid", True) for row in group),
        }
    summary.update({"dataset_sha256": dataset_digest, "manifest_sha256": manifest_digest,
                    "configuration_digest": CONFIG_DIGEST,
                    "elapsed_us": (perf_counter_ns() - started) // 1000})
    summary["acceptance"] = thresholds(cases, rows, regression_failures)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in rows), encoding="utf-8")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--dataset-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--config-digest", required=True)
    parser.add_argument("--regression-failures", type=int, default=0)
    args = parser.parse_args(argv)
    try:
        summary = evaluate(args.dataset, args.output, Path.cwd(), args.dataset_sha256,
                           args.manifest_sha256, args.config_digest, args.config,
                           args.regression_failures)
    except (HeldoutError, OSError, ValueError) as exc:
        print(json.dumps({"status": "heldout_rejected", "reason": str(exc)}))
        return 2
    print(json.dumps(summary, indent=2))
    return 0 if summary["failed"] == 0 and summary["acceptance"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
