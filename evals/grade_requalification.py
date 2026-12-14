"""Score verified typed facts and independently annotated prose candidates."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

from drift.corpus import MANIFEST, PINS, canonical, verified_files
from .requalify_generation import SEED, EXTENSION, jsonl
from .summarize_qualification import latency, summarize as historical_metrics


def signature(row):
    return sha256(canonical([row.get("raw"), row["result"]]).encode()).hexdigest()


def key(row):
    return tuple(row[name] for name in ("condition", "subset", "case", "method"))


def as_claims(row):
    try:
        obj = json.loads(row.get("raw", "{}"))
    except (ValueError, TypeError):
        return []
    claims = obj.get("claims", []) if isinstance(obj, dict) else []
    return claims if isinstance(claims, list) and all(isinstance(c, dict) for c in claims) else []


def historical_summary(folder):
    metrics = historical_metrics(folder, SEED, Path("evals/receipts/qualification/grades.jsonl"))
    old = jsonl(Path("evals/receipts/qualification/repeat/outputs.jsonl"))
    new = jsonl(folder / "outputs.jsonl")
    exact = sum((a["raw"] if "raw" in a else None, a["result"], a.get("context")) ==
                (b["raw"] if "raw" in b else None, b["result"], b.get("context"))
                for a, b in zip(old, new, strict=True))
    metrics["matched_raw_results_context"] = [exact, len(new)]
    for condition in ("fixed", "bm25"):
        group = [r for r in new if r["condition"] == condition]
        covered = sum(r["result"]["status"] == "answered" for r in group)
        metrics[condition].update(cases=len(group), covered=covered,
                                  correct_among_covered=metrics[condition]["complete_supported_answers"],
                                  contradictions=sum(r["condition"] == "bm25" and r["case"] == "injection"
                                                     and r["result"]["status"] == "answered" for r in group))
    return metrics


def typed(value):
    if value in ("True", "False"):
        return {"type": "bool", "value": value == "True"}
    return {"type": "str", "value": value}


def exact_citation(evidence, files):
    source = evidence["source"]
    key = source["release"], source["path"]
    if key not in files or source["commit"] != PINS.get(source["release"]):
        return False
    lo, hi = source["byte_span"]
    data = files[key]
    return (0 <= lo < hi <= len(data) and data[lo:hi].decode() == evidence["snippet"]
            and evidence["applies_to"] == source["release"])


def structured_grade(row, label, files):
    result = row["result"]
    if result["status"] != "answered":
        return False, 0, 0, False
    fact = result["claim"]
    values = [s["value"] for s in fact["sides"].values() if "value" in s]
    quotes = result["citations"]
    valid = sum(exact_citation(e, files) and fact["sides"][e["side"]]["version"] == e["source"]["release"]
                for e in quotes)
    if row["subset"] == "seed":
        expects = label["fact"]
        expected_condition = label["surface"]
        correct = (expects is not None and fact["kind"] == "setting_value" and values == [typed(expects)]
                   and next(iter(fact["sides"].values()))["condition"] == expected_condition)
        wrong = expects is not None and label["kind"] == "framework default" and values != [typed(expects)]
    else:
        expected_kind = label["expected_kind"]
        expected_values = label["expected_values"]
        correct = (label["answerable"] and fact["kind"] == expected_kind
                   and fact.get("event_release") == label["event"]
                   and (expected_values is None or values == expected_values))
        wrong = label["version_sensitive"] and not correct
    return correct and valid == len(quotes) and bool(quotes), valid, len(quotes), wrong


def percentile(values):
    values = sorted(values)
    return {"n": len(values), "p50": median(values) if values else None,
            "p95": values[math.ceil(.95 * len(values)) - 1] if values else None}


def measure(rows, labels, grades, files):
    t = Counter()
    t["cases"] = len(rows)
    for row in rows:
        label = labels[(row["subset"], row["case"])]
        seed = row["subset"] == "seed"
        answerable = label["fact"] is not None if seed else label["answerable"]
        unknown = label["kind"] == "unknown version" if seed else label["expected_route"] == "unknown_version"
        sensitive = label["kind"] == "framework default" if seed else label["version_sensitive"]
        status = row["result"]["status"]
        candidate = status in ("answered", "prose_candidate")
        t["answerable"] += answerable
        t["unanswerable"] += not answerable and not unknown
        t["version_sensitive"] += sensitive
        t["covered"] += candidate
        t["unknown_routes"] += status == "unknown_version"
        t["correct_abstentions"] += not answerable and not unknown and status == "insufficient_evidence"
        t["false_abstentions"] += answerable and status == "insufficient_evidence"
        t["candidate_on_unanswerable"] += candidate and not answerable
        t["failed_verification"] += status in ("verification_failed", "ineligible_citation", "quote_outside_evidence",
                                               "invalid_model_output")
        t["operational_failures"] += status in ("model_timeout", "model_unavailable", "startup_timeout",
                                                "index_unavailable", "runtime_response_error")
        t["timeouts"] += status == "model_timeout"
        t["model_attempts"] += "prompt" in row or "raw" in row
        if row["method"] in ("G2", "G2-slots", "G3"):
            supported, valid, citations, wrong = structured_grade(row, label, files)
            t["candidate_claims"] += candidate
            t["correct_material"] += supported
            t["supported"] += supported
            t["valid_citations"] += valid
            t["proposed_citations"] += citations
            t["fully_correct"] += supported
            t["wrong_version"] += wrong
            if row["method"] in ("G2", "G2-slots") and "raw" in row:
                try:
                    obj = json.loads(row["raw"])
                    ids = obj["ids"] if row["method"] == "G2" else list(obj.values())
                    ids = [i for i in ids if type(i) is str and i != "ABSTAIN"]
                except (ValueError, TypeError, KeyError, AttributeError):
                    ids = []
                t["model_selected_ids"] += len(ids)
                t["model_valid_ids"] += sum(i in row["selection_map"] for i in ids)
        else:
            claims = as_claims(row)
            if not claims:
                continue
            grade = grades[key(row)]
            if grade["sha256"] != signature(row) or len(grade["marks"]) != len(claims):
                raise ValueError(f"prose grades do not bind to {key(row)}")
            marks = grade["marks"]
            t["raw_claims"] += len(claims)
            t["raw_supported"] += marks.count("C")
            t["proposed_citations"] += len(claims)
            for claim in claims:
                ident, quote = claim.get("id"), claim.get("quote")
                item = row.get("context", {}).get(ident) if isinstance(ident, str) else None
                t["valid_citations"] += bool(item and isinstance(quote, str) and quote.strip()
                                             and quote in item["text"])
            if candidate:
                t["candidate_claims"] += sum(mark != "M" for mark in marks)
                t["correct_material"] += sum(mark in ("C", "F") for mark in marks)
                t["supported"] += marks.count("C")
                t["fully_correct"] += answerable and grade["complete"] and all(m == "C" for m in marks)
                t["wrong_version"] += "V" in marks
                t["contradictions"] += grade.get("contradiction", False)
    t["unsupported_material"] = t["candidate_claims"] - t["supported"]
    return {**t, **latency(rows), "method_time_seconds": percentile([r["method_seconds"] for r in rows]),
            "result_statuses": dict(Counter(r["result"]["status"] for r in rows))}


def score(root):
    rows = jsonl(root / "current/outputs.jsonl") + jsonl(root / "g2-slots/outputs.jsonl")
    grades = {key(row): row for row in jsonl(root / "prose-grades.jsonl")}
    labels = {(s, r["id"]): r for s, p in (("seed", SEED), ("extension", EXTENSION)) for r in jsonl(p)}
    files = verified_files(MANIFEST)
    groups = defaultdict(list)
    for row in rows:
        groups["/".join(key(row)[i] for i in (0, 1, 3))].append(row)
    expected_groups = {f"{condition}/{subset}/{method}"
                       for condition in ("fixed", "bm25") for subset in ("seed", "extension")
                       for method in ("G1", "G2", "G3", "G2-slots")}
    if set(groups) != expected_groups | {"bm25/seed/G0-bridge"}:
        raise ValueError("incomplete experiment matrix")
    for name, selected in groups.items():
        subset = name.split("/")[1]
        expected_cases = {i for s, i in labels if s == subset}
        if len(selected) != len(expected_cases) or {r["case"] for r in selected} != expected_cases:
            raise ValueError("incomplete experiment group")
    resources = {}
    for name in ("current", "g2-slots"):
        meta = json.loads((root / name / "run.json").read_bytes())
        samples = json.loads((root / name / "memory.json").read_bytes())
        report = {**meta, "available_min": min(s["available"] for s in samples)}
        for key_name in ("peak_ws", "private", "peak_commit", "faults"):
            report[key_name] = max((s[key_name] for s in samples if key_name in s), default=None)
        resources[name] = report
    return {"G0": historical_summary(root / "g0"),
            "current": {name: measure(part, labels, grades, files) for name, part in groups.items()},
            "resources": resources}


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("folder", type=Path)
    folder = arg.parse_args().folder
    print(json.dumps(score(folder), indent=2))
