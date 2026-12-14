"""Partition-aligned embedding artifacts and exact local cosine search."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from .corpus import ACTIVE, PINS, canonical, digest
from .embeddings import BGE, EmbeddingError, passage_text
from .index import INDEX_SCHEMA, Profile, STORE, open_partition, partition_snapshot, readonly


SCHEMA = 1


def tick_us(start):
    return (perf_counter_ns() - start) // 1000


def partition_rows(root, entry, release, profile):
    with open_partition(root, entry, release, profile) as db:
        raw = db.execute("SELECT id,payload FROM occurrences ORDER BY id").fetchall()
    payloads = [payload for _, payload in raw]
    if digest(canonical([INDEX_SCHEMA, release, profile.value, payloads]).encode()) != entry[1]:
        raise EmbeddingError("embedding_partition_integrity")
    records = []
    for ident, payload in raw:
        row = json.loads(payload)
        if (ident != row["id"] or row["release"] != release or row["applies_to"] != release
                or row["access"] not in ("public", profile.value)
                or (row["project"] == "django" and row["commit"] != PINS[release])):
            raise EmbeddingError("embedding_partition_ineligible")
        records.append(row)
    return records


def artifact_path(root, entry):
    return (root.resolve() / entry[0]).with_suffix(".vectors.sqlite")


def binding(entry, release, profile, records, adapter):
    return {"schema": SCHEMA, "generation": Path(entry[0]).parent.name,
            "view_id": entry[1], "release": release, "profile": profile.value,
            "model": adapter.fingerprint, "dimension": adapter.dimension,
            "ids": [r["id"] for r in records]}


def input_digest(records):
    return digest(canonical([passage_text(row) for row in records]).encode())


def check_vectors(np, matrix, count, dimension):
    if matrix.dtype != np.float32 or matrix.shape != (count, dimension):
        raise EmbeddingError("embedding_dimension_mismatch")
    if not np.allclose(np.linalg.norm(matrix, axis=1), 1.0, rtol=0, atol=2e-5):
        raise EmbeddingError("embedding_invalid_vectors")


def write_vectors(target, meta, matrix, lengths):
    data = matrix.tobytes(order="C")
    with TemporaryDirectory(dir=target.parent) as scratch:
        tmp = Path(scratch) / "artifact.sqlite"
        with closing(sqlite3.connect(tmp)) as db, db:
            db.execute("CREATE TABLE artifact(meta TEXT, matrix BLOB)")
            db.execute("INSERT INTO artifact VALUES (?,?)", (canonical({**meta,
                       "matrix_sha256": sha256(data).hexdigest(), "tokens": lengths}), data))
        tmp.replace(target)


def build_embeddings(root=STORE, adapter=None, *, profiles=tuple(Profile)):
    start = perf_counter_ns()
    adapter = adapter or BGE()
    stats = []
    snapshot = partition_snapshot(root, profiles)
    with closing(readonly(root / "catalog.sqlite")) as db:
        # The snapshot is read first. A later switch cannot make this legacy
        # writer target sidecars of a managed generation.
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='index_lifecycle'").fetchone():
            raise EmbeddingError("managed_embeddings_require_candidate")
    for profile in profiles:
        for release in ACTIVE:
            entry = snapshot.get((profile.value, release))
            records = partition_rows(root, entry, release, profile)
            before = perf_counter_ns()
            vectors, lengths = adapter.encode([passage_text(r) for r in records])
            check_vectors(adapter.np, vectors, len(records), adapter.dimension)
            if len(lengths) != len(records):
                raise EmbeddingError("embedding_invalid_lengths")
            target = artifact_path(root, entry)
            write_vectors(target, binding(entry, release, profile, records, adapter), vectors, lengths)
            clipped = [(r["id"], n) for r, n in zip(records, lengths, strict=True) if n > adapter.max_tokens]
            stats.append({"release": release, "profile": profile.value, "rows": len(records),
                          "bytes": target.stat().st_size, "matrix_bytes": vectors.nbytes,
                          "max_tokens_seen": max(lengths, default=0), "input_tokens": sum(lengths),
                          "discarded_tokens": sum(n - adapter.max_tokens for _, n in clipped),
                          "truncated": clipped, "build_us": tick_us(before)})
    if partition_snapshot(root, profiles) != snapshot:
        raise EmbeddingError("embedding_index_changed")
    return {"status": "embeddings_built", "elapsed_us": tick_us(start), "partitions": stats}


def load_vectors(root, entry, release, profile, adapter, *, managed=False):
    records = partition_rows(root, entry, release, profile)
    path = artifact_path(root, entry)
    if not path.is_file():
        raise EmbeddingError("embeddings_missing")
    if path.resolve() != path:
        raise EmbeddingError("embedding_artifact_corrupt")
    expected = binding(entry, release, profile, records, adapter)
    expected_size = len(records) * adapter.dimension * 4
    try:
        with closing(readonly(path)) as db:
            row = db.execute("SELECT meta,length(matrix) FROM artifact").fetchall()
            if len(row) != 1:
                raise EmbeddingError("embedding_artifact_corrupt")
            meta = json.loads(row[0][0])
            if meta["generation"] != expected["generation"] or meta["view_id"] != expected["view_id"]:
                raise EmbeddingError("embeddings_stale")
            if meta["dimension"] != adapter.dimension or row[0][1] != expected_size:
                raise EmbeddingError("embedding_dimension_mismatch")
            if any(key not in meta or meta[key] != value for key, value in expected.items()):
                raise EmbeddingError("embedding_artifact_incompatible")
            lengths = meta["tokens"]
            if (not isinstance(lengths, list) or len(lengths) != len(records)
                    or any(type(n) is not int or n <= 0 for n in lengths)):
                raise EmbeddingError("embedding_invalid_lengths")
            if managed and meta.get("inputs_sha256") != input_digest(records):
                raise EmbeddingError("embedding_artifact_incompatible")
            data, = db.execute("SELECT matrix FROM artifact").fetchone()
        if sha256(data).hexdigest() != meta["matrix_sha256"]:
            raise EmbeddingError("embedding_artifact_corrupt")
        matrix = adapter.np.frombuffer(data, dtype="<f4").reshape(len(records), adapter.dimension)
    except (sqlite3.Error, OSError, TypeError, ValueError, KeyError) as exc:
        raise EmbeddingError("embedding_artifact_corrupt") from exc
    check_vectors(adapter.np, matrix, len(records), adapter.dimension)
    return (records, matrix, lengths) if managed else (records, matrix)


def matches_mode(record, mode):
    if mode == "default":
        return record["surface"] == "framework" or record["rule"] == "api-default"
    if mode == "reference":
        return record["surface"] in ("reference", "framework")
    if mode == "template":
        return record["surface"] == "template"
    if mode == "removal":
        return record["rule"] == "release-removal"
    if mode == "change":
        return record["rule"] == "release-default-change"
    return False


def cosine_top(np, records, vectors, vector, mode, limit):
    selected = [i for i, row in enumerate(records) if matches_mode(row, mode)]
    scores = vectors[selected] @ vector
    rank = sorted(zip(selected, scores, strict=True), key=lambda p: (-float(p[1]), records[p[0]]["id"]))
    return [(records[i], float(score)) for i, score in rank[:limit]], len(selected)


class DenseSearch:
    def __init__(self, adapter=None):
        self.adapter = adapter
        self.cache = {}

    def embed(self, question):
        self.adapter = self.adapter or BGE()
        vectors, lengths = self.adapter.encode([question], query=True)
        check_vectors(self.adapter.np, vectors, 1, self.adapter.dimension)
        return vectors[0], lengths[0] > self.adapter.max_tokens

    def rank(self, root, entry, release, profile, vector, mode, limit):
        records, vectors = self.partition(root, entry, release, profile)
        return cosine_top(self.adapter.np, records, vectors, vector, mode, limit)

    def partition(self, root, entry, release, profile):
        key = (root.resolve(), entry, release, profile)
        if key not in self.cache:
            records = load_vectors(root, entry, release, profile, self.adapter)
            if len(self.cache) >= 8:
                self.cache.clear()
            self.cache[key] = records
        return self.cache[key]


def reciprocal_rank(lexical, dense, rank_constant, limit):
    """Fuse equal-weight ranks. Ties use occurrence ID, independent of score scales."""
    fused = {}
    for source, ranked in (("bm25", lexical), ("cosine", dense)):
        for i, (row, score) in enumerate(ranked, 1):
            entry = fused.setdefault(row["id"], {"row": row, "rrf": 0.0, "bm25": None, "cosine": None})
            if entry[source] is None:
                entry[source] = score
                entry["rrf"] += 1 / (rank_constant + i)
    return sorted(fused.values(), key=lambda e: (-e["rrf"], e["row"]["id"]))[:limit]
