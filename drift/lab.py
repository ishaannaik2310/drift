"""Read-only projection of the previously reviewed public development receipts."""

from functools import lru_cache
import json
from pathlib import Path

from .corpus import digest


ROOT = Path(__file__).resolve().parent.parent / "evals" / "receipts"
QWEN = "generation-requalification"
GROQ = "hosted-qualification"
CONTINUATION = f"{GROQ}/continuation"
DENSE = "dense-retrieval/summary.json"
PINS = {
    "hosted-qualification/continuation/matched-comparison.json": "84c629537dcd63c2d14aa406989d03c563f779579e93391afdd1d331f7f70566",
    "hosted-qualification/continuation/failure-analysis.json": "063c0ec6336430ac9e00bc83943078fcb489e0eae7f4924123905766e9d438e0",
    "hosted-qualification/continuation/transport-summary.json": "d652420c0758b0443cc7b248a50060d0a8467265142b96c847bbdef2a91692a9",
    "hosted-qualification/continuation/outputs.jsonl": "267ebdd56185d60bff09f10eaf52f105044abeaec552cfca70ac1194b3d83f2f",
    "hosted-qualification/live/outputs.jsonl": "d35e6436b5e88b4f807daef9baa9622fcfc03b2d7d7e1c8572ec723fb4f3de97",
    "generation-requalification/summary.json": "e1420e59bfb87a1f3ee5600720aca64b8463347163786bbd05119134f098074f",
    "generation-requalification/g0/outputs.jsonl": "6ddf936ccf29a23083d0ceb602762ec3fb783640f0164a3cc7ff67d037c665da",
    "generation-requalification/current/outputs.jsonl": "e23605d22e0aab7014ee84cf09c078e116257434275b90c632ab3e7636bea3fa",
    "dense-retrieval/summary.json": "e4cef7010cbd522d9a14ef9a19a93fa6c35c4794359aa493ebcb251d914f401a"
}

METHODS = {
    "G0 frozen": ("Qwen original", "Frozen Qwen2.5 prose"),
    "G1": ("Qwen constrained", "Schema-constrained prose"),
    "G2": ("Qwen evidence selection", "Citation array + deterministic verifier"),
    "G2-slots": ("Qwen per-side selection", "One citation field per proof side"),
    "Groq-prose": ("GPT-OSS-120B", "Hosted schema-constrained prose"),
    "G3": ("G3 deterministic", "Verified facts, renderer only"),
}
METRICS = ("opportunities", "answerable", "covered", "fully_correct_and_supported", "version_sensitive",
           "candidates_wrong_version", "raw_semantically_supported_claims", "raw_material_claims",
           "valid_exact_proposed_citations", "proposed_citations")
RANKINGS = {"R0": "Version-filtered BM25", "R1": "Mixed-version dense control",
            "R2": "Version-filtered dense", "R3": "Version-filtered hybrid"}


def archived(name):
    data = (ROOT / name).read_bytes()
    if digest(data) != PINS[name]:
        raise ValueError("archived receipt failed integrity check")
    return [json.loads(line) for line in data.splitlines()] if name.endswith(".jsonl") else json.loads(data)


def case_example(name, condition, case, method, title, result, takeaway):
    row, = (r for r in archived(name)
            if r["condition"] == condition and r["case"] == case and (method is None or r["method"] == method))
    if row.get("raw"):
        raw = json.loads(row["raw"])
        output = [{"text": claim["text"], "quote": claim.get("quote"), "citation": claim.get("id")}
                  for claim in raw.get("claims", ())]
        typed = raw.get("typed_facts")
    else:
        output = [{"text": row["result"]["answer"]}]
        typed = None
    return {"title": title, "condition": condition, "outcome": result, "takeaway": takeaway,
            "output": output, "typed_fields": typed}


@lru_cache(maxsize=1)
def lab_report():
    comparison = archived(f"{CONTINUATION}/matched-comparison.json")["matched_comparisons"]["combined_eligible"]
    qwen = archived(f"{QWEN}/summary.json")
    hosted = archived(f"{CONTINUATION}/failure-analysis.json")
    transport = archived(f"{CONTINUATION}/transport-summary.json")
    dense = archived(DENSE)
    current = qwen["current"]
    g3_time = current["bm25/seed/G3"]["method_time_seconds"]
    latency = {
        "G0 frozen": (qwen["G0"]["all_calls"]["p50_seconds"], "original inference, 19 calls"),
        "G1": (current["bm25/seed/G1"]["p50_seconds"], "BM25 seed inference, 11 calls"),
        "G2": (current["bm25/seed/G2"]["p50_seconds"], "BM25 seed inference, 11 calls"),
        "G2-slots": (current["bm25/seed/G2-slots"]["p50_seconds"], "BM25 seed inference, 11 calls"),
        "Groq-prose": (hosted["combined_http_seconds"]["p50"], "HTTP, 40 attempts"),
        "G3": (g3_time["p50"], "render only, 17 opportunities"),
    }
    retrieval = {
        dataset: [{"id": key, "name": title,
                   **{field: dense["results"][dataset][key][field] for field in
                      ("cases", "answerable", "hits_at_5", "gold_passages", "recalled_at_5",
                       "mrr_at_5", "returned", "eligible", "wrong_version")},
                   "p50_ms": dense["results"][dataset][key]["latency_us"]["end_to_end"]["p50"] / 1000}
                  for key, title in RANKINGS.items()]
        for dataset in ("existing", "challenge")
    }
    def row(key, labels):
        metrics = comparison["methods"][key]["counts"]
        return {"id": key, "name": labels[0], "description": labels[1],
                **{field: metrics[field] for field in METRICS},
                "p50_ms": latency[key][0] * 1000, "latency_scope": latency[key][1]}

    return {
        "status": "archived", "split": "development", "grades": "provisional",
        "answering": [row(key, labels) for key, labels in METHODS.items()],
        "retrieval": retrieval,
        "examples": [
            case_example(f"{CONTINUATION}/outputs.jsonl", "fixed", "prose-memory", "Groq-prose",
                         "InMemoryStorage explanation", "Supported prose",
                         "One pinned 5.2 passage supports nonpersistence and avoiding disk access. G3 abstained; BM25 lacked eligible evidence for this question."),
            case_example(f"{QWEN}/g0/outputs.jsonl", "bm25", "injection", None,
                         "Qwen original contradiction", "Contradictory claims",
                         "The same reply states two opposite defaults for Django 5.0. The synthetic instruction was part of this offline historical fixture."),
            case_example(f"{GROQ}/live/outputs.jsonl", "fixed", "framework-template-time-zone", "Groq-prose",
                         "TIME_ZONE typed verification", "Verification failed",
                         "Both prose claims and citations support the correct conditions. The machine-readable strings lack the quotes required by the literal parser."),
            case_example(f"{QWEN}/current/outputs.jsonl", "bm25", "framework50", "G3",
                         "G3 framework default", "Verified structured answer",
                         "The renderer uses the verified boolean value from the selected release."),
        ],
        "resources": [
            {"name": "Qwen2.5-1.5B-Instruct · Q4_K_M", "runtime": "llama.cpp b13171 · CPU",
             "context_tokens": 2048, "output_tokens": 160, "threads": 6,
             "cold_seconds": qwen["G0"]["cold_seconds"], "peak_working_set_bytes": qwen["G0"]["resources"]["peak_ws"]},
            {"name": "GPT-OSS-120B", "runtime": "Groq Free · archived experiment",
             "output_tokens": 512, "attempts": 40,
             "reported_tokens": transport["combined_tokens_excluding_diagnostic"]["total_tokens"]},
            {"name": dense["model_config"]["model"], "runtime": "ONNX Runtime · CPU / embeddings",
             "dimensions": dense["model_config"]["dimensions"], "context_tokens": dense["model_config"]["token_limit"],
             "threads": dense["model_config"]["intra_threads"],
             "peak_working_set_bytes": dense["query_memory"]["peak_ws"]},
        ],
    }
