"""Reproduce the public lexical development measurement with exact source-span labels."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import math
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from drift.corpus import ACTIVE, MANIFEST, PINS, digest, verified_files, parse
from drift.index import STORE, Profile, activate, readonly
from drift.qualification import fixtures
from drift.query import query


DATASET = Path("evals/retrieval.dev.jsonl")
K = 5


def jsonl(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def source_key(source):
    return (source["release"], source["commit"], source["path"], source["line"], *source["byte_span"])


def partition_rows(root, release):
    with closing(readonly(root / "catalog.sqlite")) as catalog:
        entry = catalog.execute("SELECT artifact FROM active WHERE release=? AND profile='public'", (release,)).fetchone()
    if entry is None:
        return {}
    with closing(readonly(root / entry[0])) as index:
        records = [json.loads(r[0]) for r in index.execute("SELECT payload FROM occurrences")]
    return {r["id"]: {**r, "byte_span": [r["start"], r["end"]]} for r in records}


def run_query(root, case):
    before = perf_counter_ns()
    response = query("django", case["release"], case["question"], root=root, profile=Profile.PUBLIC)
    return {"id": case["id"], "elapsed_us": (perf_counter_ns() - before) // 1000, **response}


def grade(cases, raw, lookup):
    cache = {}
    for case, response in zip(cases, raw, strict=True):
        if case["id"] != response["id"]:
            raise ValueError("case mismatch")
        gold = {source_key(e) for e in case["gold"]}
        release = response["resolved_version"]
        view = "injection" if case["id"] == "injection" else "base"
        key = (view, release)
        if key not in cache:
            cache[key] = lookup(view, release)
        partition = cache[key]
        eligible = []
        hits = []
        for rank, e in enumerate(response["evidence"][:K], 1):
            row = partition.get(e["id"])
            correct_scope = bool(row and row["access"] == "public" and row["applies_to"] == release
                                 and e["applies_to"] == release == case["release"]
                                 and row["release"] == e["source"]["release"] == release
                                 and row["commit"] == e["source"]["commit"]
                                 and source_key(row) == source_key(e["source"])
                                 and row["snippet"] == e["snippet"])
            eligible.append(correct_scope)
            if correct_scope and source_key(e["source"]) in gold:
                hits.append(rank)
        if not all(eligible):
            outcome = "ineligible_evidence"
        elif not gold:
            outcome = "expected_outcome" if (response["status"] == case["expected_status"]
                                              and not response["evidence"]) else "unexpected_outcome"
        elif hits:
            outcome = "retrieved_gold"
        elif not gold.intersection(source_key(e) for e in partition.values()):
            outcome = "gold_absent_from_partition"
        else:
            outcome = response["reason"] if not response["evidence"] else "ranking_miss"
        yield {**response, "family": case["family"], "gold_count": len(gold), "gold_ranks": hits,
               "eligible_count": sum(eligible), "outcome": outcome}


def summarize(rows):
    answerable = [r for r in rows if r["gold_count"]]
    ranks = [r["gold_ranks"] for r in answerable]
    reciprocal_sum = sum((1 / h[0] for h in ranks if h), 0.0)
    latency = defaultdict(list)
    for row in rows:
        latency["end_to_end"].append(row["elapsed_us"])
        for step in row["trace"]:
            latency[step["stage"]].append(step["us"])
    return {
        "cases": len(rows), "answerable": len(answerable),
        "gold_occurrences": sum(r["gold_count"] for r in rows),
        "gold_occurrences_retrieved_at_1": sum(1 in r for r in ranks),
        "gold_occurrences_retrieved_at_5": sum(map(len, ranks)),
        "queries_with_gold_at_1": sum(1 in r for r in ranks),
        "queries_with_gold_at_5": sum(bool(r) for r in ranks),
        "reciprocal_rank_sum_at_5": reciprocal_sum,
        "mrr_at_5": reciprocal_sum / len(answerable),
        "evidence": sum(len(r["evidence"]) for r in rows),
        "eligible_evidence": sum(r["eligible_count"] for r in rows),
        "outcomes": dict(Counter(r["outcome"] for r in rows)),
        "latency_us": {
            step: {"n": len(a), "p50": median(a), "p95": sorted(a)[math.ceil(.95 * len(a)) - 1]}
            for step, a in latency.items()
        },
    }


def evaluate(dataset, before, destination):
    cases = jsonl(dataset)
    paired = [c for c in cases if c["paired"]]
    files = verified_files(MANIFEST)
    for c in cases:
        for e in c["gold"]:
            lo, hi = e["byte_span"]
            assert files[e["release"], e["path"]][lo:hi].decode() == e["text"]
            assert e["commit"] == PINS[e["release"]]
    _, _, _, injected = fixtures()
    STORE.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=STORE) as temporary:
        root = Path(temporary)
        roots = {"base": root / "base", "injection": root / "injection"}
        records = parse(files)
        activate(records, roots["base"])
        activate([*records, injected], roots["injection"])
        expanded = [run_query(roots["injection" if c["id"] == "injection" else "base"], c) for c in cases]
        after = list(grade(cases, expanded, lambda view, release: partition_rows(roots[view], release)))
    frozen = json.loads((before / "baseline_partitions.json").read_bytes())["partitions"]
    old = list(grade(paired, jsonl(before / "before.jsonl"), lambda view, release: frozen[view].get(release, {})))
    ids = {c["id"] for c in paired}
    results = {"dataset_sha256": digest(dataset.read_bytes()), "manifest_sha256": digest(MANIFEST.read_bytes()),
               "k": K, "active_releases": ACTIVE, "external_api_expenditure_inr": 0,
               "before_paired": summarize(old), "after_paired": summarize([r for r in after if r["id"] in ids]),
               "after_expanded": summarize(after)}
    destination.mkdir(parents=True, exist_ok=True)
    for name, rows in (("before", old), ("after", after)):
        (destination / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows),
                                                    encoding="utf-8", newline="\n")
    (destination / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--before", type=Path, default=Path("evals/receipts/lexical-expansion"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evaluate(args.dataset, args.before, args.output)
