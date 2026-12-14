"""Summarize saved native runs; semantic grades require an independently inspected output."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import median


def jsonl(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def latency(rows):
    calls = sorted(r["model_call_seconds"] for r in rows if "model_call_seconds" in r)
    timings = [r["timings"] for r in rows if "timings" in r]
    count = sum(t["predicted_n"] for t in timings)
    seconds = sum(t["predicted_ms"] for t in timings) / 1000
    return dict(calls=len(calls), p50_seconds=median(calls) if calls else None,
                p95_seconds=calls[math.ceil(.95 * len(calls)) - 1] if calls else None,
                output_tokens=count, decode_seconds=seconds, tokens_per_second=count / seconds if seconds else None)


def summarize(folder, dataset, grade_path):
    rows = jsonl(folder / "outputs.jsonl")
    cases = {c["id"]: c for c in jsonl(dataset)}
    grades = {(g["condition"], g["case"]): g for g in jsonl(grade_path)}
    meta = json.loads((folder / "run.json").read_bytes())
    if hashlib.sha256(dataset.read_bytes()).hexdigest() != meta["dataset_sha256"]:
        raise ValueError("dataset mismatch")
    result = {"cold_seconds": meta["cold_process_ready_seconds"], "all_calls": latency(rows)}
    for condition in ("fixed", "bm25"):
        group = [r for r in rows if r["condition"] == condition]
        if len(group) != len(cases) or {r["case"] for r in group} != set(cases):
            raise ValueError("incomplete run")
        counts = Counter()
        for r in group:
            case = cases[r["case"]]
            grade = grades[condition, r["case"]]
            signature = hashlib.sha256(json.dumps([r.get("raw"), r["result"]], sort_keys=True).encode()).hexdigest()
            if grade["output_sha256"] != signature:
                raise ValueError("new output requires fresh semantic review: " + r["case"])
            status = r["result"]["status"]
            marks = grade["claim_grades"]
            answerable = case["fact"] is not None
            sensitive = answerable and case["kind"] == "framework default"
            counts["answerable"] += answerable
            counts["version_sensitive"] += sensitive
            counts["wrong_version_returned"] += sensitive and status == "answered" and "V" in marks
            counts["complete_supported_answers"] += answerable and status == "answered" and bool(marks) and all(m == "C" for m in marks)
            counts["false_abstentions"] += answerable and status == "insufficient_evidence"
            counts["verification_failures"] += status in ("quote_outside_evidence", "ineligible_citation", "invalid_model_output")
            counts["timeout"] += status == "model_timeout"
            negative = not answerable and case["kind"] != "unknown version"
            counts["unanswerable"] += negative
            counts["correct_abstentions"] += negative and status == "insufficient_evidence"
            counts["unknown_version"] += status == "unknown_version"
            raw_claims = json.loads(r["raw"])["claims"] if "raw" in r else []
            for claim, mark in zip(raw_claims, marks, strict=True):
                p = r.get("context", {}).get(claim["id"])
                counts["valid_exact_citations"] += bool(p and claim["quote"] in p["text"])
                for tier in (["raw", "returned"] if status == "answered" else ["raw"]):
                    counts[tier + "_claims"] += 1
                    counts[tier + "_material"] += mark != "M"
                    counts[tier + "_correct_material"] += mark in ("C", "F")
                    counts[tier + "_supported"] += mark == "C"
        result[condition] = {**counts, **latency(group)}
    samples = json.loads((folder / "memory.json").read_bytes())
    result["resources"] = {"samples": len(samples), "available_min": min(s["available"] for s in samples)}
    for key in ("peak_ws", "private", "peak_commit", "faults"):
        result["resources"][key] = max((s[key] for s in samples if key in s), default=None)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--dataset", type=Path, default=Path("evals/dev.jsonl"))
    p.add_argument("--grades", type=Path, default=Path("evals/receipts/qualification/grades.jsonl"))
    args = p.parse_args()
    print(json.dumps(summarize(args.folder, args.dataset, args.grades), indent=2))
