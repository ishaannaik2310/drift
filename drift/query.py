"""Single-release evidence requests. Only trusted application wiring supplies a profile."""

import re
import sqlite3
from time import perf_counter_ns
from uuid import uuid4

from .corpus import ACTIVE, PINS, REPO
from .index import LIMIT, Profile, STORE, active_partitions, search, search_partition
from .terms import mode_for, plan


CITATION_SUFFIX = re.compile(r"(?<=[?!.;])\s+(?:please\s+)?cite\s+E[0-9]+\b[^.!?;\n]*[.!]?\s*$",
                             re.IGNORECASE)

def resolve(selector):
    if selector is None or selector == "":
        return "needs_version", None
    if selector == "latest":
        return "resolved", max(ACTIVE, key=lambda r: tuple(map(int, r.split("."))))
    aliases = {release.rsplit(".", 1)[0]: release for release in PINS}
    release = aliases.get(selector, selector)
    if release in ACTIVE:
        return "resolved", release
    if re.fullmatch(r"\d+\.\d+(?:\.\d+)?(?:(?:a|b|rc)\d+)?", selector):
        return "unknown_version", None
    version = r"\d+\.\d+(?:\.\d+)?"
    comparison = rf"(?:<=|>=|<|>|~=|!=|==){version}"
    if (re.fullmatch(r"\d+\.\d+\.(?:x|\*)", selector)
            or re.fullmatch(rf"{comparison}(?:,\s*{comparison})*", selector)
            or re.fullmatch(rf"{version}\s*(?:-|or|,)\s*{version}", selector)):
        return "needs_version", None
    return "invalid_request", None


def citation(record, score):
    path = record["path"]
    line = record["line"]
    end_line = line + record["snippet"].count("\n")
    anchor = f"L{line}" if end_line == line else f"L{line}-L{end_line}"
    source = (f"{REPO}/blob/{record['commit']}/{path}#{anchor}"
              if record["project"] == "django" else None)
    return {
        "subject": record["subject"], "event_release": record["event_release"] or None,
        "literal_value": record["literal_value"],
        "id": record["id"], "bm25": score, "snippet": record["snippet"],
        "surface": record["surface"], "applies_to": record["applies_to"], "rule": record["rule"],
        "source": {"project": record["project"], "release": record["release"], "commit": record["commit"],
                   "path": path, "heading": record["heading"], "line": line,
                   "end_line": end_line,
                   "byte_span": [record["start"], record["end"]], "url": source},
    }


def clean_question(question, release):
    cleaned, ignored = CITATION_SUFFIX.subn("", question)
    mentioned = re.findall(r"\b\d+\.\d+(?:\.\d+)?(?:rc\d+|[ab]\d+)?\b", cleaned)
    conflict = any(resolve(version)[1] != release for version in mentioned)
    return re.sub(r"\b\d+\.\d+(?:\.\d+)?\b", "", cleaned), ignored, conflict


def query(project, selector, question, *, root=STORE, profile=Profile.PUBLIC,
          retrieval="lexical", rank_constant=60, depth=20, dense_search=None):
    result = {"request_id": uuid4().hex, "requested_version": selector, "resolved_version": None,
              "evidence": [], "trace": []}
    tick = perf_counter_ns()

    def stage(name, outcome):
        nonlocal tick
        now = perf_counter_ns()
        result["trace"].append({"stage": name, "outcome": outcome, "us": (now - tick) // 1000})
        tick = now

    def finish(status, reason):
        result.update(status=status, reason=reason)
        return result

    if (project != "django" or retrieval not in ("lexical", "dense", "hybrid")
            or type(rank_constant) is not int or not 1 <= rank_constant <= 1000
            or type(depth) is not int or not LIMIT <= depth <= 50
            or not isinstance(question, str) or not question.strip()
            or len(question) > 512 or (selector is not None and
            (not isinstance(selector, str) or len(selector) > 64))):
        stage("validation", "invalid")
        return finish("invalid_request", "invalid_input")
    stage("validation", "ok")
    if not isinstance(profile, Profile):
        stage("policy", "invalid")
        return finish("invalid_request", "invalid_principal")
    stage("policy", "ok")
    status, release = resolve(selector)
    stage("resolution", status)
    if not release:
        return finish(status, {"needs_version": "exact_selector_required",
                               "unknown_version": "release_not_indexed",
                               "invalid_request": "invalid_selector"}[status])
    result.update(resolved_version=release, commit=PINS[release])
    question, ignored, conflict = clean_question(question, release)
    if ignored:
        stage("citation_instruction", "ignored")
    if conflict:
        stage("intent", "version_conflict")
        return finish("needs_version", "conflicting_selector")
    intent = plan(question) if retrieval != "dense" else None
    if retrieval != "lexical":
        mode = mode_for(question)
        result["retrieval_method"] = retrieval
        if mode is None:
            stage("intent", "unsupported")
            return finish("insufficient_evidence", "outside_supported_claims")
        stage("intent", mode)
        return semantic_query(result, finish, stage, root, release, profile, question, mode, intent,
                              retrieval, rank_constant, depth, dense_search)
    if intent is None:
        stage("intent", "unsupported")
        return finish("insufficient_evidence", "outside_supported_claims")
    mode, expression = intent
    stage("intent", mode)
    try:
        identity, rows = search(root, release, profile, mode, expression)
        evidence = [citation(record, score) for record, score in rows]
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        stage("retrieval", "unavailable")
        return finish("index_unavailable", "partition_unavailable")
    result.update(view_id=identity, evidence=evidence)
    stage("retrieval", "complete")
    if not rows:
        return finish("insufficient_evidence", "no_eligible_matches")
    return finish("evidence_found", "eligible_lexical_matches")


def semantic_query(result, finish, stage, root, release, profile, question, mode, intent,
                   retrieval, rank_constant, depth, dense_search):
    from .dense import DenseSearch, reciprocal_rank
    from .embeddings import EmbeddingError

    engine = dense_search if dense_search is not None else DenseSearch()
    try:
        entries = active_partitions(root, profile)
        if release not in entries:
            raise sqlite3.DatabaseError("missing partition")
        entry = entries[release]
        stage("partition", "resolved")
        lexical = []
        if retrieval == "hybrid":
            result["fusion"] = {"rank_constant": rank_constant, "candidate_depth": depth, "top_k": LIMIT}
            if intent:
                _, lexical = search_partition(root, entry, release, profile, *intent, limit=depth)
            stage("lexical", "complete" if intent else "no_lexical_plan")
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        stage("partition", "unavailable")
        return finish("index_unavailable", "partition_unavailable")
    try:
        vector, truncated = engine.embed(question)
    except EmbeddingError as exc:
        stage("embedding", "unavailable")
        return finish("embeddings_unavailable", str(exc))
    stage("embedding", "truncated" if truncated else "complete")
    try:
        engine.partition(root, entry, release, profile)
    except EmbeddingError as exc:
        stage("embedding_artifact", "unavailable")
        return finish("embeddings_unavailable", str(exc))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        stage("embedding_artifact", "unavailable")
        return finish("index_unavailable", "partition_unavailable")
    stage("embedding_artifact", "verified")
    dense, count = engine.rank(root, entry, release, profile, vector, mode, depth if retrieval == "hybrid" else LIMIT)
    stage("similarity", "complete")
    if retrieval == "hybrid":
        evidence = [{**citation(hit["row"], hit["bm25"]), "cosine": hit["cosine"], "rrf": hit["rrf"]}
                    for hit in reciprocal_rank(lexical, dense, rank_constant, LIMIT)]
        stage("fusion", "complete")
    else:
        evidence = [{**citation(row, None), "cosine": score} for row, score in dense]
    result.update(evidence=evidence, view_id=entry[1], eligible_dense_candidates=count)
    if evidence:
        return finish("evidence_found", "eligible_ranked_passages")
    return finish("insufficient_evidence", "no_eligible_matches")
