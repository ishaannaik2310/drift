"""Shared public request boundary for the CLI and loopback application."""

import importlib.util
import json
import logging
import re
from threading import Lock
from time import perf_counter_ns
from uuid import uuid4

from .comparison import FAILURES, INDEX_ERRORS, compare
from .corpus import ACTIVE, PINS
from .index import LIMIT, Profile, STORE, active_partitions, open_partition, search_partition
from .query import clean_question, query, resolve
from .structured_facts import FactRequest, Side, prepare, render, requested_value, unsupported
from .terms import symbol_key


LOG = logging.getLogger("drift.request")
SEMANTIC_SLOT = Lock()
FAULTS = {"invalid_request": 400, "index_unavailable": 503, "embeddings_unavailable": 503,
          "internal_error": 500, "generation_disabled": 409, "lab_unavailable": 503, "embeddings_busy": 503}
EVENT_QUESTION = re.compile(
    r"when\s+was\s+([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s+(introduced|added|removed)\s*[?.]?",
    re.IGNORECASE,
)
EMBEDDING_REASONS = {
    "embedding_runtime_unavailable", "embedding_runtime_incompatible", "embedding_model_integrity",
    "embedding_model_missing", "embedding_model_incompatible", "embedding_inference_failed",
    "embedding_invalid_output", "embedding_partition_integrity", "embedding_partition_ineligible",
    "embedding_dimension_mismatch", "embedding_invalid_vectors", "embeddings_missing",
    "embedding_artifact_corrupt", "embeddings_stale", "embedding_artifact_incompatible",
}
QUALIFIED_SUBJECT = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+\b")
PRIVATE_SCOPE = re.compile(r"\b(?:private|internal|restricted|runbook|deployment|deployed|my|our)\b", re.IGNORECASE)
VALUE_MODES = {"framework": "compare-framework", "template": "template",
               "introduced": "compare-capability", "removed": "compare-capability"}


def rejected(reason="invalid_input", status="invalid_request"):
    return {"request_id": uuid4().hex, "status": status, "reason": reason, "trace": []}


def answer(project, selector, question, *, root):
    result = {"request_id": uuid4().hex, "requested_version": selector, "resolved_version": None,
              "engine": "g3", "trace": []}
    tick = perf_counter_ns()

    def stage(name, outcome):
        nonlocal tick
        now = perf_counter_ns()
        result["trace"].append({"stage": name, "outcome": outcome, "us": (now - tick) // 1000})
        tick = now

    def finish(reason, status="insufficient_evidence"):
        return {**result, **unsupported(reason, status)}

    if (project != "django" or not isinstance(question, str) or not question.strip() or len(question) > 512
            or (selector is not None and (not isinstance(selector, str) or len(selector) > 64))):
        stage("validation", "invalid")
        return finish("invalid_input", "invalid_request")
    stage("validation", "ok")
    stage("policy", "public")
    status, release = resolve(selector)
    stage("resolution", status)
    if not release:
        return finish(FAILURES[status], status)
    result.update(resolved_version=release, commit=PINS[release])
    clean, ignored, conflict = clean_question(question, release)
    if ignored:
        stage("citation_instruction", "ignored")
    if conflict:
        return finish("conflicting_selector", "needs_version")
    final_question = re.split(r"(?<=[.!?])\s+", clean.strip())[-1]
    _, request = requested_value(question, selector)
    if PRIVATE_SCOPE.search(final_question) or (
            request and any(name.rsplit(".", 1)[-1].lower() == request.subject.lower()
                            for name in QUALIFIED_SUBJECT.findall(final_question))):
        stage("intent", "unsupported_scope")
        return finish("outside_structured_contract")
    event = EVENT_QUESTION.fullmatch(final_question) if request is None else None
    if event:
        subject, action = event.groups()
        condition = "removed" if action.lower() == "removed" else "introduced"
        if len(subject) <= 128:
            request = FactRequest(subject, "event", (Side("value", selector, condition),))
    stage("intent", request.operation if request else "unsupported")
    if request is None:
        return finish("outside_structured_contract")
    condition = request.sides[0].surface
    expression = f'symbol : "{symbol_key(request.subject.rsplit(".", 1)[-1])}"'
    try:
        entry = active_partitions(root, Profile.PUBLIC).get(release)
        _, rows = search_partition(root, entry, release, Profile.PUBLIC, VALUE_MODES[condition], expression,
                                   limit=LIMIT + 1, subject=request.subject)
        stage("retrieval", "complete")
        if len(rows) > LIMIT:
            stage("verification", "budget_exceeded")
            return finish("evidence_budget_exceeded")
        prepared, choices = prepare(request, {"value": [record for record, _ in rows]}, Profile.PUBLIC)
        output = render(prepared, choices)
    except INDEX_ERRORS:
        stage("retrieval", "unavailable")
        return finish("partition_unavailable", "index_unavailable")
    stage("verification", output["status"])
    return {**result, **output}


def release_list():
    return {"project": "django", "releases": [{"version": release, "alias": release.rsplit(".", 1)[0],
                                               "commit": PINS[release]} for release in ACTIVE]}


def readiness(root=STORE):
    usable = []
    entries = {}
    try:
        entries = active_partitions(root, Profile.PUBLIC)
    except INDEX_ERRORS:
        pass
    for release in ACTIVE:
        try:
            with open_partition(root, entries.get(release), release, Profile.PUBLIC) as db:
                db.execute("SELECT rowid FROM terms LIMIT 1").fetchone()
            usable.append(release)
        except INDEX_ERRORS:
            continue
    from .dense import artifact_path
    from .embeddings import FILES, MODEL_DIR
    complete = len(usable) == len(ACTIVE)
    embedding_files = all((MODEL_DIR / name).is_file() for name in FILES)
    embedding_runtime = all(importlib.util.find_spec(package) is not None
                            for package in ("onnxruntime", "numpy", "tokenizers"))
    vectors = complete and all(artifact_path(root, entries[release]).is_file() for release in ACTIVE)
    optional = "artifacts_present" if embedding_files and embedding_runtime and vectors else "unavailable"
    return {"status": "ready" if complete else "index_unavailable",
            "indexed_releases": usable, "evidence": "ready" if complete else "unavailable",
            "deterministic_answers": "ready" if complete else "unavailable",
            "embeddings": optional, "llm_generation": "disabled"}


def retrieve(project, version, question, *, root, **fields):
    if fields.get("retrieval") not in {"dense", "hybrid"}:
        return query(project, version, question, root=root, profile=Profile.PUBLIC, **fields)
    if not SEMANTIC_SLOT.acquire(blocking=False):
        return {**rejected("embedding_slot_busy", "embeddings_busy"), "requested_version": version,
                "resolved_version": None, "evidence": []}
    try:
        return query(project, version, question, root=root, profile=Profile.PUBLIC, **fields)
    finally:
        SEMANTIC_SLOT.release()


def execute(operation, *, root=STORE, **fields):
    started = perf_counter_ns()
    try:
        if operation == "comparison":
            result = compare(root=root, profile=Profile.PUBLIC, **fields)
        else:
            mode = fields.pop("mode")
            version = fields.pop("version", None)
            question = fields.pop("question")
            project = fields.pop("project")
            if mode == "answer":
                if (fields.get("retrieval", "lexical") != "lexical" or fields.get("rank_constant", 60) != 60
                        or fields.get("depth", 20) != 20):
                    result = rejected("answer_requires_exact_evidence")
                else:
                    result = answer(project, version, question, root=root)
            elif mode == "evidence":
                result = retrieve(project, version, question, root=root, **fields)
                if result["status"] == "embeddings_unavailable":
                    # External adapters can supply text. Keep only known embedding codes.
                    if result.get("reason") not in EMBEDDING_REASONS:
                        result["reason"] = "embedding_artifacts_unavailable"
            else:
                result = rejected("unsupported_mode")
            result["mode"] = mode
    except Exception:
        result = rejected("application_failure", "internal_error")
    result["elapsed_us"] = (perf_counter_ns() - started) // 1000
    log_result(operation, result)
    return result


def log_result(operation, result):
    stages = [{k: entry[k] for k in ("stage", "outcome", "us") if k in entry}
              for entry in result.get("trace", ())]
    for side in result.get("sides", ()):
        stages.extend({"stage": entry["stage"], "side": side["side"], "us": entry["us"]}
                      for entry in side.get("trace", ()))
    LOG.info("%s", json.dumps({"event": "request", "operation": operation, "request_id": result["request_id"],
                              "status": result["status"], "reason": result.get("reason"),
                              "elapsed_us": result.get("elapsed_us", 0),
                              "stages": stages}, separators=(",", ":")))
