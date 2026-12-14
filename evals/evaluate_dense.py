"""Controlled R0–R3 evidence ranking. The mixed-version ranking exists only here."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import platform
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

from drift.corpus import ACTIVE, MANIFEST, PINS, digest, parse, verified_files
from drift.dense import DenseSearch, build_embeddings, matches_mode, tick_us
from drift.embeddings import BGE, CONFIG, FINGERPRINT
from drift.index import LIMIT, STORE, Profile, activate, active_partitions
from drift.qualification import fixtures
from drift.query import citation, clean_question, query, resolve
from drift.terms import mode_for
from .evaluate_retrieval import DATASET, jsonl, partition_rows, source_key
from .retrieval_resources import memory_summary, monitor_current


CHALLENGE = Path("evals/semantic-challenge.dev.jsonl")
RANK_CONSTANT = 60
DEPTH = 20
METHODS = {"R0": "lexical", "R1": "mixed-public-offline", "R2": "dense", "R3": "hybrid"}


def mixed_public(root, selector, question, engine):
    started = perf_counter_ns()
    status, release = resolve(selector)
    traces = []
    result = {"request_id": uuid4().hex, "requested_version": selector, "resolved_version": release,
              "status": status, "reason": "release_not_indexed", "trace": traces, "evidence": []}
    traces.append({"stage": "resolution", "outcome": status, "us": tick_us(started)})
    if not release:
        return result
    question, _, conflict = clean_question(question, release)
    mode = mode_for(question)
    if conflict or mode is None:
        return {**result, "status": "needs_version" if conflict else "insufficient_evidence",
                "reason": "conflicting_selector" if conflict else "outside_supported_claims"}
    tick = perf_counter_ns()
    vector, truncated = engine.embed(question)
    traces.append({"stage": "embedding", "outcome": "truncated" if truncated else "complete", "us": tick_us(tick)})
    entries = active_partitions(root, Profile.PUBLIC)
    candidates = []
    count = 0
    artifact_us = 0
    similarity_us = 0
    for r in ACTIVE:
        tick = perf_counter_ns()
        engine.partition(root, entries[r], r, Profile.PUBLIC)
        artifact_us += tick_us(tick)
        tick = perf_counter_ns()
        rows, n = engine.rank(root, entries[r], r, Profile.PUBLIC, vector, mode, LIMIT)
        similarity_us += tick_us(tick)
        count += n
        candidates.extend(rows)
    traces.extend([{"stage": "embedding_artifact", "outcome": "verified", "us": artifact_us},
                   {"stage": "similarity", "outcome": "complete", "us": similarity_us}])
    candidates.sort(key=lambda hit: (-hit[1], hit[0]["id"]))
    evidence = [{**citation(row, None), "cosine": score} for row, score in candidates[:LIMIT]]
    return {**result, "status": "evidence_found" if evidence else "insufficient_evidence",
            "reason": "mixed_public_offline", "evidence": evidence, "eligible_dense_candidates": count}


def run_query(root, case, method, engine):
    tick = perf_counter_ns()
    if method == "R1":
        response = mixed_public(root, case["release"], case["question"], engine)
    else:
        response = query("django", case["release"], case["question"], root=root, retrieval=METHODS[method],
                         rank_constant=RANK_CONSTANT, depth=DEPTH, dense_search=engine)
    return {"id": case["id"], "method": method, "elapsed_us": tick_us(tick), **response}


def grade(row, case, root, cache):
    gold = {source_key(item) for item in case["gold"]}
    ranks = []
    authorized = eligible = wrong = scope_matches = 0
    cleaned, _, _ = clean_question(case["question"], row["resolved_version"])
    mode = mode_for(cleaned)
    for rank, e in enumerate(row["evidence"], start=1):
        src = e["source"]
        returned = src["release"]
        key = (root, returned)
        if key not in cache:
            cache[key] = partition_rows(root, returned)
        own = cache[key].get(e["id"])
        public_ok = bool(own and own["access"] == "public" and own["applies_to"] == returned == e["applies_to"]
                         and source_key(own) == source_key(src) and own["snippet"] == e["snippet"])
        authorized += public_ok
        scope_matches += bool(public_ok and matches_mode(own, mode))
        wrong += returned != row["resolved_version"]
        valid = public_ok and returned == row["resolved_version"]
        eligible += valid
        if valid and source_key(src) in gold:
            ranks.append(rank)
    return {**row, "family": case["family"], "expected_status": case["expected_status"],
            "gold_count": len(gold), "gold_ranks": ranks, "authorized": authorized,
            "eligible": eligible, "scope_matches": scope_matches, "wrong_version": wrong}


def timing(values):
    if not values:
        return {"n": 0, "p50": None, "p95": None}
    ordered = sorted(values)
    return {"n": len(values), "p50": median(values), "p95": ordered[math.ceil(.95 * len(values)) - 1]}


def summarize(rows, *, categories=True):
    positive = [r for r in rows if r["gold_count"]]
    negative = [r for r in rows if r["expected_status"] == "insufficient_evidence"]
    reciprocals = sum((1 / r["gold_ranks"][0] for r in positive if r["gold_ranks"]), 0.0)
    stages = defaultdict(list)
    for row in rows:
        stages["end_to_end"].append(row["elapsed_us"])
        for event in row["trace"]:
            stages[event["stage"]].append(event["us"])
    summary = {
        "cases": len(rows), "answerable": len(positive),
        "hits_at_1": sum(1 in r["gold_ranks"] for r in positive),
        "hits_at_5": sum(bool(r["gold_ranks"]) for r in positive),
        "gold_passages": sum(r["gold_count"] for r in positive),
        "recalled_at_1": sum(1 in r["gold_ranks"] for r in positive),
        "recalled_at_5": sum(len(r["gold_ranks"]) for r in positive),
        "reciprocal_rank_sum": reciprocals, "mrr_at_5": reciprocals / len(positive) if positive else None,
        "returned": sum(len(r["evidence"]) for r in rows),
        "authorized": sum(r["authorized"] for r in rows), "eligible": sum(r["eligible"] for r in rows),
        "scope_matches": sum(r["scope_matches"] for r in rows),
        "wrong_version": sum(r["wrong_version"] for r in rows),
        "unanswerable": len(negative), "correct_abstentions": sum(r["status"] == "insufficient_evidence" for r in negative),
        "false_abstentions": sum(r["status"] == "insufficient_evidence" for r in positive),
        "unanswerable_with_evidence": sum(bool(r["evidence"]) for r in negative),
        "expected_unknown": sum(r["expected_status"] == "unknown_version" for r in rows),
        "correct_unknown": sum(r["expected_status"] == r["status"] == "unknown_version" for r in rows),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "latency_us": {stage: timing(values) for stage, values in stages.items()},
        "dense_candidates": timing([r["eligible_dense_candidates"] for r in rows if "eligible_dense_candidates" in r]),
    }
    if categories:
        summary["categories"] = {family: summarize([r for r in rows if r["family"] == family], categories=False)
                                 for family in dict.fromkeys(r["family"] for r in rows)}
    return summary


def evaluate(destination):
    destination.mkdir(parents=True, exist_ok=True)
    datasets = {"existing": DATASET, "challenge": CHALLENGE}
    all_cases = {name: jsonl(path) for name, path in datasets.items()}
    files = verified_files(MANIFEST)
    for cases in all_cases.values():
        for case in cases:
            for e in case["gold"]:
                if (files[e["release"], e["path"]][slice(*e["byte_span"])].decode() != e["text"]
                        or PINS[e["release"]] != e["commit"]):
                    raise ValueError("gold source mismatch")
    records = parse(files)
    if len(records) != 990:
        raise ValueError("unexpected corpus change")
    _, _, _, injected = fixtures()
    summary = {"datasets": {name: digest(path.read_bytes()) for name, path in datasets.items()},
               "manifest_sha256": digest(MANIFEST.read_bytes()), "configuration_sha256": FINGERPRINT,
               "model_config": CONFIG, "top_k": LIMIT, "candidate_depth": DEPTH, "rank_constant": RANK_CONSTANT,
               "external_api_expenditure_inr": 0, "python": platform.python_version()}
    all_rows = []
    with TemporaryDirectory(dir=STORE) as temp:
        root = Path(temp)
        base, perturbed = root / "base", root / "injection"
        activate(records, base)
        activate([*records, injected], perturbed)
        with monitor_current() as builds:
            adapter = BGE()
            summary["offline_public_build"] = {
                "base": build_embeddings(base, adapter, profiles=(Profile.PUBLIC,)),
                "injection": build_embeddings(perturbed, adapter, profiles=(Profile.PUBLIC,)),
            }
        summary["offline_build_memory"] = memory_summary(builds)
        del adapter
        cache = {}
        representative = all_cases["existing"][0]
        with monitor_current() as query_samples:
            # Cold here means a fresh adapter and no embedding-artifact cache in this process.
            summary["cold_query"] = {m: run_query(base, representative, m, DenseSearch())
                                     for m in METHODS}
            adapter = BGE()
            for method in METHODS:
                engine = DenseSearch(adapter)
                if method != "R0":
                    for view in (base, perturbed):
                        for release, entry in active_partitions(view, Profile.PUBLIC).items():
                            engine.partition(view, entry, release, Profile.PUBLIC)
                run_query(base, representative, method, engine)
                for subset, cases in all_cases.items():
                    for case in cases:
                        view = perturbed if case["id"] == "injection" and subset == "existing" else base
                        run = run_query(view, case, method, engine)
                        all_rows.append({"dataset": subset, **grade(run, case, view, cache)})
        summary["query_memory"] = memory_summary(query_samples)
    summary["results"] = {s: {m: summarize([r for r in all_rows if r["dataset"] == s and r["method"] == m])
                              for m in METHODS} for s in datasets}
    with (destination / "cases.jsonl").open("x", encoding="utf-8", newline="\n") as f:
        for row in all_rows:
            f.write(json.dumps(row) + "\n")
    with (destination / "summary.json").open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(summary, indent=2) + "\n")
    for subset, methods in summary["results"].items():
        for method, metrics in methods.items():
            keys = ("cases", "answerable", "hits_at_5", "recalled_at_1", "recalled_at_5", "mrr_at_5",
                    "returned", "eligible", "wrong_version", "correct_abstentions", "false_abstentions")
            print(subset, method, {k: metrics[k] for k in keys})
    return all(r["authorized"] == r["scope_matches"] == len(r["evidence"])
               and (r["method"] == "R1" or r["wrong_version"] == 0)
               and r["status"] not in ("embeddings_unavailable", "index_unavailable") for r in all_rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    raise SystemExit(0 if evaluate(args.output) else 1)
