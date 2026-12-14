"""Local operator workflow for sealed, immutable index generations."""

from contextlib import closing
from dataclasses import asdict
from hashlib import file_digest
import json
from pathlib import Path
import re
from shutil import copyfile
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

from . import corpus, ingest, literals
from .corpus import ACTIVE, MANIFEST, PINS, CorpusError, Occurrence, canonical, digest, verified_files
from .dense import artifact_path, binding, check_vectors, input_digest, load_vectors, partition_rows, write_vectors
from .embeddings import FINGERPRINT, EmbeddingError, passage_text
from .index import (CATALOG_ACTIVE, INDEX_SCHEMA, STORE, Profile, open_partition, partition_content,
                    readonly, term_columns, write_partition)


class LifecycleError(ValueError):
    """Stable operator-facing failure reason."""


PARTITIONS = tuple((release, profile) for release in ACTIVE for profile in Profile)
GENERATION = re.compile(r"[0-9a-f]{32}")
HASH = re.compile(r"[0-9a-f]{64}")
CATALOG = "catalog.sqlite"
SCHEMA = 1


def hash_file(path):
    if path.resolve() != path.absolute():
        raise LifecycleError("redirected_artifact")
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def elapsed(start):
    return (perf_counter_ns() - start) // 1000


def initialize(db):
    db.execute(CATALOG_ACTIVE)
    db.execute("""CREATE TABLE IF NOT EXISTS index_lifecycle(
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), epoch INTEGER NOT NULL,
        current TEXT, previous TEXT)""")
    db.execute("INSERT OR IGNORE INTO index_lifecycle VALUES (1,0,NULL,NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS prepared_generations(
        generation TEXT PRIMARY KEY, base TEXT NOT NULL, seal TEXT NOT NULL)""")


def read_state(db):
    tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    state = (0, None, None)
    if "index_lifecycle" in tables:
        state = db.execute("SELECT epoch,current,previous FROM index_lifecycle").fetchone()
    rows = db.execute("SELECT * FROM active ORDER BY release,profile").fetchall() if "active" in tables else []
    return (*state, rows)


def read_seal(db, generation):
    if not isinstance(generation, str) or not GENERATION.fullmatch(generation):
        raise LifecycleError("invalid_generation")
    row = db.execute("SELECT base,seal FROM prepared_generations WHERE generation=?", (generation,)).fetchone()
    if row is None:
        raise LifecycleError("unknown_generation")
    try:
        seal = json.loads(row[1])
        partitions = seal["partitions"]
        if (not isinstance(row[0], str) or not isinstance(seal["schema"], int)
                or not isinstance(seal["index_schema"], str) or not isinstance(seal["pins"], dict)
                or not HASH.fullmatch(seal["source_lock"]) or not HASH.fullmatch(seal["parse_sha256"])
                or (seal["encoder"] is not None and not isinstance(seal["encoder"], str))
                or not isinstance(partitions, dict)):
            raise ValueError
        for key, value in partitions.items():
            name, identity = value["entry"]
            if (key not in {f"{tag}-{profile.value}" for tag, profile in PARTITIONS}
                    or name != f"{generation}/{key}.sqlite" or not HASH.fullmatch(identity)
                    or not HASH.fullmatch(value["lexical"])
                    or (seal["encoder"] and not HASH.fullmatch(value["vectors"]))
                    or (not seal["encoder"] and value["vectors"] is not None)):
                raise ValueError
        if "restricted" in seal:
            denied = seal["restricted"]
            if (not isinstance(denied["ids"], list) or any(not HASH.fullmatch(i) for i in denied["ids"])
                    or not isinstance(denied["sources"], list)
                    or any(not isinstance(p, list) or len(p) != 3 or any(not isinstance(s, str) for s in p)
                           for p in denied["sources"])
                    or not isinstance(denied.get("public_rows", []), list)
                    or any(not HASH.fullmatch(i) for i in denied.get("public_rows", []))):
                raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise LifecycleError("invalid_generation_seal") from exc
    return row[0], seal


def baseline(root):
    if not (root / CATALOG).exists():
        return (0, None, None, []), None
    with closing(readonly(root / CATALOG)) as db:
        db.execute("BEGIN")
        state = read_state(db)
        seal = read_seal(db, state[1])[1] if state[1] else None
    return state, seal


def metadata(root=STORE):
    """Operator-only status. Do not use global generation IDs in serving diagnostics."""
    state, seal = baseline(root)
    return {"status": "catalog_status", "active": state[1], "previous": state[2],
            "legacy": bool(state[3]) and seal is None, "vectors": bool(seal and seal["encoder"])}


def needs_vectors(root):
    state, seal = baseline(root)
    if seal:
        return bool(seal["encoder"])
    return any(artifact_path(root, (path, identity)).is_file() for _, _, path, identity in state[3])


def checked_path(root, artifact, expected):
    path = root / artifact
    if not path.is_file() or hash_file(path) != expected:
        raise LifecycleError("sealed_artifact_mismatch")
    return path


def prior_cache(root, generation, seal):
    if not seal:
        return {}
    path = checked_path(root, f"{generation}/parse.json", seal["parse_sha256"])
    return json.loads(path.read_bytes())


def parse_sources(files, cached):
    # Ingestion accepts no RST include expansion. Every input file in the release
    # still participates, so future supported intra-release includes invalidate reuse.
    config = [sys.version, PINS, *[hash_file(Path(module.__file__).resolve())
                                   for module in (corpus, ingest, literals)]]
    results = {}
    records = []
    reused = 0
    for release in ACTIVE:
        sources = [[path, digest(data)] for (tag, path), data in sorted(files.items()) if tag == release]
        key = digest(canonical([config, sources]).encode())
        hit = cached.get(release)
        if hit and hit["key"] == key:
            batch = [Occurrence(**item) for item in hit["records"]]
            reused += 1
        else:
            batch = ingest.parse_release(files, release)
        source_hashes = dict(sources)
        for row in batch:
            raw = files.get((release, row.path), b"")
            if (row.project != "django" or row.release != release or row.applies_to != release
                    or row.access != "public" or row.source_hash != source_hashes.get(row.path)
                    or not 0 <= row.start < row.end <= len(raw)
                    or (row.start > 0 and raw[row.start - 1] != 10)
                    or (row.end < len(raw) and raw[row.end] != 10)
                    or raw[row.start:row.end] != row.snippet.encode()
                    or raw.count(b"\n", 0, row.start) + 1 != row.line):
                raise CorpusError("invalid_occurrence_provenance")
        results[release] = {"key": key, "files": sources, "records": [asdict(row) for row in batch]}
        records.extend(batch)
    return records, results, reused


def validate_lexical(root, entry, release, profile, rows, payloads):
    with open_partition(root, entry, release, profile) as db:
        integrity = db.execute("PRAGMA integrity_check").fetchall()
        occurrences = db.execute("SELECT rowid,id,surface,rule,payload FROM occurrences ORDER BY rowid").fetchall()
        fts = db.execute("SELECT rowid,symbol,subject,body FROM terms ORDER BY rowid").fetchall()
    expected_occurrences = [(i, row.occurrence_id, row.surface, row.rule, payload)
                            for i, (row, payload) in enumerate(zip(rows, payloads, strict=True), 1)]
    expected_terms = [(i, *term_columns(row)) for i, row in enumerate(rows, 1)]
    if integrity != [("ok",)] or occurrences != expected_occurrences or fts != expected_terms:
        raise LifecycleError("lexical_partition_invalid")
    # Reuse copies only from sealed artifacts. New files run FTS5's native
    # postings integrity check inside write_partition before reaching here.


def restrictions(records):
    private = [r for r in records if r.access == Profile.INTERNAL.value and r.release == r.applies_to]
    paths = {(r.project, r.release, r.path) for r in private}
    public = [digest(canonical(r.record()).encode()) for r in records
              if r.access == Profile.PUBLIC.value and r.release == r.applies_to
              and (r.project, r.release, r.path) in paths]
    return {"ids": sorted(r.occurrence_id for r in private),
            "sources": sorted(paths), "public_rows": sorted(public)}


def reusable_vectors(root, old, release, profile, adapter):
    if not old or not old["vectors"]:
        return {}
    entry = tuple(old["entry"])
    checked_path(root, str(artifact_path(root, entry).relative_to(root.resolve())), old["vectors"])
    records, matrix, lengths = load_vectors(root, entry, release, profile, adapter, managed=True)
    return {passage_text(row): (vector, length)
            for row, vector, length in zip(records, matrix, lengths, strict=True)}


def bind_vectors(root, entry, release, profile, adapter, previous):
    records = partition_rows(root, entry, release, profile)
    texts = [passage_text(record) for record in records]
    missing = list(dict.fromkeys(text for text in texts if text not in previous))
    reused = sum(text in previous for text in texts)
    if missing:
        matrix, lengths = adapter.encode(missing)
        check_vectors(adapter.np, matrix, len(missing), adapter.dimension)
        if len(lengths) != len(missing) or any(type(n) is not int or n <= 0 for n in lengths):
            raise EmbeddingError("embedding_invalid_lengths")
        for text, vector, length in zip(missing, matrix, lengths, strict=True):
            previous[text] = vector, length
    matrix = adapter.np.empty((len(texts), adapter.dimension), dtype="<f4")
    lengths = []
    for i, text in enumerate(texts):
        matrix[i], length = previous[text]
        lengths.append(length)
    target = artifact_path(root, entry)
    write_vectors(target, {**binding(entry, release, profile, records, adapter),
                           "inputs_sha256": input_digest(records)}, matrix, lengths)
    load_vectors(root, entry, release, profile, adapter, managed=True)
    return target, len(missing), reused


def prepare(manifest=MANIFEST, root=STORE, *, adapter=None, fixtures=(), rebuild=False):
    """Verify pinned sources, build and seal a candidate, leaving readers on the old generation.

    Fixtures are for a trusted test caller only. The operator CLI takes only the pinned manifest.
    """
    started = perf_counter_ns()
    root = root.resolve()
    files = verified_files(manifest)
    state, prior = baseline(root)
    if adapter is None and (prior and prior["encoder"] or any(
            artifact_path(root, (name, ident)).is_file() for _, _, name, ident in state[3])):
        raise LifecycleError("vector_enabled_update_requires_encoder")
    if rebuild:
        prior = None
    cached = prior_cache(root, state[1], prior)
    records, cache, parse_hits = parse_sources(files, cached)
    fixture_records = list(fixtures)
    if any(row.project != "synthetic" or row.release not in ACTIVE
           or row.access not in (Profile.PUBLIC.value, Profile.INTERNAL.value) for row in fixture_records):
        raise CorpusError("invalid_controlled_fixture")
    records.extend(fixture_records)
    if len({row.occurrence_id for row in records}) != len(records):
        raise CorpusError("duplicate_occurrence")

    root.mkdir(parents=True, exist_ok=True)
    generation = uuid4().hex
    encoder = adapter.fingerprint if adapter else None
    artifacts = {}
    partition_metrics = []
    with TemporaryDirectory(prefix=".candidate-", dir=root) as temporary:
        staging = Path(temporary)
        stage = staging / generation
        stage.mkdir()
        cache_path = stage / "parse.json"
        cache_path.write_bytes(canonical(cache).encode())
        for release, profile in PARTITIONS:
            start = perf_counter_ns()
            key = f"{release}-{profile.value}"
            name = f"{generation}/{key}.sqlite"
            rows, payloads, view_id = partition_content(records, release, profile)
            entry = (name, view_id)
            old = prior["partitions"].get(key) if prior else None
            target = staging / name
            copied = bool(old and prior["index_schema"] == INDEX_SCHEMA and old["entry"][1] == view_id)
            if copied:
                copyfile(checked_path(root, old["entry"][0], old["lexical"]), target)
            else:
                if write_partition(target, rows, release, profile) != view_id:
                    raise LifecycleError("lexical_partition_invalid")
            validate_lexical(staging, entry, release, profile, rows, payloads)
            vector_hash, encoded, reused, vector_size = None, 0, 0, 0
            if adapter:
                previous = reusable_vectors(root, old, release, profile, adapter) if (
                    prior and prior["encoder"] == encoder) else {}
                vectors, encoded, reused = bind_vectors(staging, entry, release, profile, adapter, previous)
                vector_hash, vector_size = hash_file(vectors), vectors.stat().st_size
            artifacts[key] = {"entry": entry, "lexical": hash_file(target), "vectors": vector_hash}
            partition_metrics.append({"partition": key, "rows": len(rows), "lexical_reused": copied,
                                      "new_encoder_inputs": encoded, "reused_vector_rows": reused,
                                      "lexical_bytes": target.stat().st_size, "vector_bytes": vector_size,
                                      "elapsed_us": elapsed(start)})
        seal = {"schema": SCHEMA, "index_schema": INDEX_SCHEMA, "pins": PINS, "source_lock": corpus.FILES_LOCK,
                "encoder": encoder, "parse_sha256": hash_file(cache_path), "partitions": artifacts,
                "restricted": restrictions(records)}
        parse_bytes = cache_path.stat().st_size
        stage.rename(root / generation)
    with closing(sqlite3.connect(root / CATALOG)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        initialize(db)
        if read_state(db) != state:
            raise LifecycleError("catalog_changed")
        db.execute("INSERT INTO prepared_generations VALUES (?,?,?)", (generation, canonical(state), canonical(seal)))
    return {"status": "prepared", "generation": generation, "source_occurrences": len(records),
            "parse_releases_reused": parse_hits, "parse_bytes": parse_bytes, "partitions": partition_metrics,
            "elapsed_us": elapsed(started)}


def validate_seal(root, generation, seal, encoder):
    if (seal["schema"] != SCHEMA or seal["index_schema"] != INDEX_SCHEMA or seal["pins"] != PINS
            or seal["source_lock"] != corpus.FILES_LOCK):
        raise LifecycleError("incompatible_generation")
    if seal["encoder"] not in (None, encoder):
        raise LifecycleError("incompatible_encoder")
    checked_path(root, f"{generation}/parse.json", seal["parse_sha256"])
    if set(seal["partitions"]) != {f"{tag}-{profile.value}" for tag, profile in PARTITIONS}:
        raise LifecycleError("incomplete_generation")
    pointers = []
    for release, profile in PARTITIONS:
        key = f"{release}-{profile.value}"
        artifact = seal["partitions"][key]
        name, identity = artifact["entry"]
        if name != f"{generation}/{key}.sqlite":
            raise LifecycleError("invalid_generation_path")
        checked_path(root, name, artifact["lexical"])
        if seal["encoder"]:
            checked_path(root, f"{generation}/{key}.vectors.sqlite", artifact["vectors"])
        elif (root / generation / f"{key}.vectors.sqlite").exists():
            raise LifecycleError("unexpected_vector_artifact")
        pointers.append((release, profile.value, name, identity))
    return pointers


def validate_rollback_permissions(root, pointers, current):
    denied = current.get("restricted")
    if denied is None:
        raise LifecycleError("rollback_policy_unavailable")
    ids = set(denied["ids"])
    paths = {tuple(path) for path in denied["sources"]}
    allowed = set(denied.get("public_rows", []))
    if not ids and not paths:
        return
    for release, profile, name, identity in pointers:
        if profile != Profile.PUBLIC.value:
            continue
        rows = partition_rows(root, (name, identity), release, Profile.PUBLIC)
        if any(row["id"] in ids or (
            (row["project"], row["release"], row["path"]) in paths and digest(canonical(row).encode()) not in allowed
        ) for row in rows):
            raise LifecycleError("rollback_would_restore_restricted_evidence")


def switch(root=STORE, *, generation=None, rollback=False, encoder=FINGERPRINT):
    """Validate sealed bytes off the write lock, then compare and swap all pointers."""
    root = root.resolve()
    if not (root / CATALOG).is_file():
        raise LifecycleError("catalog_uninitialized")
    with closing(readonly(root / CATALOG)) as db:
        db.execute("BEGIN")
        state = read_state(db)
        if rollback:
            generation = state[2]
            if generation is None:
                raise LifecycleError("no_rollback_generation")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='prepared_generations'").fetchone():
            raise LifecycleError("unknown_generation")
        base, seal = read_seal(db, generation)
        current = read_seal(db, state[1])[1] if rollback else None
    if not rollback and base != canonical(state):
        raise LifecycleError("catalog_changed")
    pointers = validate_seal(root, generation, seal, encoder)
    if rollback:
        validate_rollback_permissions(root, pointers, current)
    with closing(sqlite3.connect(root / CATALOG)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if read_state(db) != state:
            raise LifecycleError("catalog_changed")
        db.execute("DELETE FROM active")
        db.executemany("INSERT INTO active VALUES (?,?,?,?)", pointers)
        db.execute("UPDATE index_lifecycle SET epoch=?,current=?,previous=? WHERE singleton=1",
                   (state[0] + 1, generation, state[1]))
    return {"status": "rolled_back" if rollback else "activated", "generation": generation, "previous": state[1]}
