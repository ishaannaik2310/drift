"""Score new comparison cases and pair the unchanged lexical suite with its prior receipt."""

import argparse
import json
import math
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from drift.comparison import compare
from drift.corpus import MANIFEST, PINS, digest, parse, verified_files
from drift.index import LIMIT, STORE, activate
from .evaluate_retrieval import DATASET, evaluate, jsonl, partition_rows, source_key, summarize


CASES = Path("evals/comparison.dev.jsonl")
BEFORE = Path("evals/receipts/lexical-expansion")


def evaluate_case(root, case):
    started = perf_counter_ns()
    result = compare("django", case["subject"], root=root, **case["options"])
    elapsed = (perf_counter_ns() - started) // 1000
    sides = result["sides"]
    verdict = result["verdict"]
    matched, counts, eligible = [], [], 0
    for side, expected in zip(sides, case["gold"], strict=True):
        release = side["resolved_version"]
        gold = {source_key(e) for e in expected}
        counts.append(len(gold))
        keys = set()
        records = partition_rows(root, release) if release else {}
        for e in side["evidence"]:
            row = records.get(e["id"])
            evidence_key = source_key(e["source"])
            valid = (row is not None and row["access"] == "public"
                     and source_key(row) == evidence_key and row["snippet"] == e["snippet"]
                     and e["applies_to"] == release == e["source"]["release"]
                     and e["source"]["commit"] == PINS[release])
            if valid:
                keys.add(evidence_key)
                eligible += 1
        matched.append(len(gold & keys))
    actual_count = sum(len(s["evidence"]) for s in sides)
    allowed_citations = {s["side"]: {e["id"] for e in s["evidence"]} for s in sides}
    supported = all(ids and set(ids) <= allowed_citations[side] for side, ids in verdict.get("support", {}).items())
    if verdict["kind"] != "insufficient_evidence":
        supported = supported and bool(verdict.get("support"))
    passed = (result["status"] == case["expected_status"] and verdict["kind"] == case["expected_verdict"]
              and verdict.get("event_release") == case["event_release"]
              and [s["status"] for s in sides] == case["expected_sides"]
              and (case["values"] is None or [s["observation"].get("value") for s in sides] == case["values"])
              and all(len(s["evidence"]) <= LIMIT for s in sides)
              and counts == matched and eligible == actual_count and supported)
    return dict(id=case["id"], elapsed_us=elapsed, gold_counts=counts, matched=matched,
                eligible=eligible, evidence_count=actual_count, passed=passed, result=result)


def run(destination):
    destination.mkdir(parents=True, exist_ok=False)
    cases = jsonl(CASES)
    files = verified_files(MANIFEST)
    for case in cases:
        for side in case["gold"]:
            for e in side:
                assert e["commit"] == PINS[e["release"]]
                assert files[e["release"], e["path"]][slice(*e["byte_span"])].decode() == e["text"]
    evaluate(DATASET, BEFORE, destination / "lexical")
    previous = jsonl(BEFORE / "after.jsonl")
    current = jsonl(destination / "lexical" / "after.jsonl")
    previous_summary = json.loads((BEFORE / "summary.json").read_bytes())
    assert previous_summary["dataset_sha256"] == digest(DATASET.read_bytes())
    assert [(r["id"], r["gold_count"]) for r in previous] == [(r["id"], r["gold_count"]) for r in current]
    with TemporaryDirectory(dir=STORE) as temporary:
        root = Path(temporary)
        activate(parse(files), root)
        results = [evaluate_case(root, c) for c in cases]
    elapsed = sorted(r["elapsed_us"] for r in results)
    summary = {
        "existing_paired_before": summarize(previous),
        "existing_paired_after": summarize(current),
        "changed_case_outcomes": [{"id": a["id"], "before": a["outcome"], "after": b["outcome"]}
                                  for a, b in zip(previous, current, strict=True) if a["outcome"] != b["outcome"]],
        "new_cases_sha256": digest(CASES.read_bytes()),
        "new_comparisons": {"cases": len(results), "passed": sum(r["passed"] for r in results),
                            "gold_passages": sum(sum(r["gold_counts"]) for r in results),
                            "matched_gold_passages": sum(sum(r["matched"]) for r in results),
                            "evidence": sum(r["evidence_count"] for r in results),
                            "eligible": sum(r["eligible"] for r in results),
                            "end_to_end_p50_us": median(elapsed),
                            "end_to_end_p95_us": elapsed[math.ceil(.95 * len(elapsed)) - 1]},
    }
    with ((destination / "cases.jsonl").open("x", encoding="utf-8", newline="\n") as audit,
          (destination / "summary.json").open("x", encoding="utf-8", newline="\n") as stats):
        for row in results:
            audit.write(json.dumps(row) + "\n")
        stats.write(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return all(row["passed"] for row in results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if run(args.output) else 1)
