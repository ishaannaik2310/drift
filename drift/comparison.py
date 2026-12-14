"""Compare literal defaults or documented availability on a pinned index generation."""

import re
import sqlite3
from time import perf_counter_ns
from uuid import uuid4

from .corpus import PINS, canonical
from .index import LIMIT, Profile, STORE, active_partitions, search_partition
from .query import citation, resolve
from .terms import symbol_key


SUBJECT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
FAILURES = {"needs_version": "exact_selector_required", "unknown_version": "release_not_indexed",
            "invalid_request": "invalid_selector"}
INDEX_ERRORS = (OSError, sqlite3.Error, KeyError, TypeError, ValueError)


def version_key(version):
    return tuple(int(part) for part in (version + ".0").split(".")[:3])


def capability_identity(evidence):
    if evidence["rule"] in ("api-description", "api-default"):
        return "api", evidence["source"]["heading"].rsplit(" / ", 1)[-1]
    if evidence["rule"] == "release-feature":
        return "api", evidence["subject"].rsplit(".", 1)[-1]
    return "setting", evidence["subject"]


def observation(rows, kind):
    removed = [e for e in rows if e["rule"] == "release-removal"]
    positive = [e for e in rows if e["rule"] != "release-removal"]
    if removed and positive:
        return {"state": "conflict"}
    if removed:
        events = {e["event_release"] for e in removed}
        if len(events) != 1 or None in events:
            return {"state": "conflict"}
        return {"state": "removed", "event_release": next(iter(events)),
                "symbols": sorted({s for e in removed for s in e["subject"].split()}),
                "citation_ids": [e["id"] for e in removed]}
    if not positive:
        return {"state": "unestablished"}
    if kind == "capability":
        entities = {capability_identity(e) for e in positive}
        if len(entities) != 1:
            return {"state": "conflict"}
        identity, = entities
        state = {"state": "present", "identity": list(identity), "citation_ids": [e["id"] for e in positive]}
        events = {e["event_release"] for e in positive if e["event_release"]}
        if len(events) > 1:
            return {"state": "conflict"}
        if events:
            event, = events
            state.update(event_release=event,
                         event_citation_ids=[e["id"] for e in positive if e["event_release"] == event])
        return state
    known = [e for e in positive if e["literal_value"] is not None]
    if not known:
        return {"state": "unestablished"}
    if len({canonical(e["literal_value"]) for e in known}) > 1:
        return {"state": "conflict"}
    return {"state": "defined", "value": known[0]["literal_value"], "identity": ["setting", known[0]["subject"]],
            "citation_ids": [e["id"] for e in known]}


def verdict(sides, scope, kind):
    left, right = sides
    a, b = left["observation"], right["observation"]
    if any(s["status"] not in ("evidence_found", "insufficient_evidence") for s in sides):
        return {"kind": "insufficient_evidence", "reason": "unresolved_side"}
    if any(s["reason"] in ("conflicting_evidence", "evidence_budget_exceeded") for s in sides):
        return {"kind": "insufficient_evidence", "reason": "unverified_side"}
    support = {s["side"]: s["observation"].get("citation_ids", []) for s in sides
               if s["observation"].get("citation_ids")}
    if a["state"] == b["state"] == "defined":
        if a["identity"] == b["identity"]:
            equal = canonical(a["value"]) == canonical(b["value"])
            relation = ("equal_values" if equal else "different_values") if scope == "framework_template" else (
                "unchanged_value" if equal else "changed_value")
            return {"kind": relation, "support": support}

    if scope == "release":
        older, newer = sorted(sides, key=lambda s: version_key(s["resolved_version"]))
        old, new = older["observation"], newer["observation"]
        event = new.get("event_release")
        lower, upper = map(version_key, (older["resolved_version"], newer["resolved_version"]))
        within = bool(event and lower < version_key(event) <= upper)
        if within and new["state"] == "removed" and old["state"] in ("defined", "present"):
            domain, name = old["identity"]
            matches = any(symbol == name or (domain == "api" and symbol.endswith("." + name))
                          for symbol in new["symbols"])
            if matches:
                return {"kind": "removed", "event_release": event, "support": support}
        if within and new["state"] == "present" and old["state"] == "unestablished":
            return {"kind": "introduced", "event_release": event,
                    "support": {newer["side"]: new["event_citation_ids"]}}
        if (kind == "capability" and old["state"] == new["state"] == "present" and not within
                and old["identity"] == new["identity"]):
            return {"kind": "present_in_both", "support": support}
    return {"kind": "insufficient_evidence", "reason": "no_supported_relation"}


def compare(project, subject, *, version=None, from_version=None, to_version=None,
            kind=None, root=STORE, profile=Profile.PUBLIC):
    start = perf_counter_ns()
    result = {"request_id": uuid4().hex, "subject": subject, "sides": [], "trace": []}
    if (project != "django" or not isinstance(profile, Profile) or not isinstance(subject, str)
            or len(subject) > 128 or not SUBJECT.fullmatch(subject)):
        return {**result, "status": "invalid_request", "reason": "invalid_comparison_input"}
    same_release = version is not None
    if (same_release and (from_version is not None or to_version is not None or kind is not None)
            or not same_release and (from_version is None or to_version is None
                                     or kind not in (None, "default", "template", "capability"))):
        return {**result, "status": "invalid_request", "reason": "invalid_comparison_scope"}
    scope = "framework_template" if same_release else "release"
    kind = kind or "default"
    mode = {"default": "compare-default", "template": "template", "capability": "compare-capability"}
    specs = (("framework", version, "compare-framework", "framework"),
             ("template", version, "template", "template")) if same_release else (
                 ("from", from_version, mode[kind], kind), ("to", to_version, mode[kind], kind))
    result.update(scope=scope, kind=kind)
    for label, selector, filter_mode, condition in specs:
        ok = isinstance(selector, str) and len(selector) <= 64
        status, release = resolve(selector) if ok else ("invalid_request", None)
        result["sides"].append({"side": label, "condition": condition,
                                "requested_version": selector, "resolved_version": release,
                                "commit": PINS.get(release), "budget": LIMIT, "status": status,
                                "reason": FAILURES.get(status), "evidence": [],
                                "observation": {"state": "unestablished"}, "trace": []})
    result["trace"].append({"stage": "resolution", "us": (perf_counter_ns() - start) // 1000})
    if any(s["resolved_version"] for s in result["sides"]):
        try:
            entries = active_partitions(root, profile)
        except INDEX_ERRORS:
            entries = {}
        expression = f'symbol : "{symbol_key(subject.rsplit(".", 1)[-1])}"'
        for side, (_, _, filter_mode, _) in zip(result["sides"], specs, strict=True):
            release = side["resolved_version"]
            if release:
                compare_side(side, entries.get(release), root, profile, filter_mode, expression, subject, kind)
    decision = verdict(result["sides"], scope, kind)
    available = sum(s["status"] == "evidence_found" for s in result["sides"])
    faults = [s for s in result["sides"] if s["status"] in ("invalid_request", "index_unavailable")]
    if faults:
        status = faults[0]["status"]
    elif available == 2:
        status = "evidence_found"
    elif available == 1:
        status = "partial_comparison"
    else:
        status = result["sides"][0]["status"]
    return {**result, "status": status, "verdict": decision}


def compare_side(side, entry, root, profile, mode, expression, subject, kind):
    release = side["resolved_version"]
    start = perf_counter_ns()
    try:
        identity, rows = search_partition(root, entry, release, profile, mode,
                                          expression, limit=LIMIT + 1, subject=subject)
        # Synthetic evidence may exercise authorization in offline indexes but cannot support verdicts.
        evidence = [citation(record, score) for record, score in rows[:LIMIT]
                    if record["project"] == "django" and record["commit"] == PINS[release]
                    and record["release"] == record["applies_to"] == release
                    and record["access"] in ("public", profile.value)]
    except INDEX_ERRORS:
        side.update(status="index_unavailable", reason="partition_unavailable")
        side["trace"].append({"stage": "retrieval", "us": (perf_counter_ns() - start) // 1000})
        return
    checked = perf_counter_ns()
    state = observation(evidence, kind) if len(rows) <= LIMIT else {"state": "unestablished"}
    reason = ("evidence_budget_exceeded" if len(rows) > LIMIT else
              {"conflict": "conflicting_evidence", "unestablished": "no_conclusive_evidence"}.get(
                  state["state"], "supported_observation"))
    status = "evidence_found" if reason == "supported_observation" else "insufficient_evidence"
    side.update(status=status, reason=reason, evidence=evidence, view_id=identity, observation=state)
    side["trace"].extend([{"stage": "retrieval", "us": (checked - start) // 1000},
                          {"stage": "observation", "us": (perf_counter_ns() - checked) // 1000}])
