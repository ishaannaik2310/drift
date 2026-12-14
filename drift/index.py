"""Build one FTS5 corpus per eligible release/profile pair and activate atomically."""

from contextlib import closing, contextmanager
from enum import Enum
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4

from .corpus import ACTIVE, canonical, digest, parse, verified_files
from .terms import IDENTIFIER, subject_terms, symbol_key, terms


STORE = Path(".drift")
INDEX_SCHEMA = "fts5-v3/typed-literals/bm25-id"
LIMIT = 5


class Profile(Enum):
    PUBLIC = "public"
    INTERNAL = "internal"


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def partition_content(records, release, profile):
    rows = sorted((r for r in records if r.release == r.applies_to == release
                   and r.access in ("public", profile.value)), key=lambda r: r.occurrence_id)
    payloads = [canonical(r.record()) for r in rows]
    identity = digest(canonical([INDEX_SCHEMA, release, profile.value, payloads]).encode())
    return rows, payloads, identity


def term_columns(record):
    subject = record.subject
    if not subject and record.project == "synthetic":
        subject = " ".join(w for w in terms(record.snippet) if IDENTIFIER.fullmatch(w))
    symbols = " ".join(symbol_key(name.rsplit(".", 1)[-1]) for name in subject.split())
    return symbols, subject_terms(subject), f"{record.heading} {record.snippet}"


def write_partition(path, records, release, profile):
    rows, payloads, identity = partition_content(records, release, profile)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE partition(release TEXT, profile TEXT, identity TEXT, schema TEXT)")
        db.execute("INSERT INTO partition VALUES (?,?,?,?)", (release, profile.value, identity, INDEX_SCHEMA))
        db.execute("CREATE TABLE occurrences(id TEXT PRIMARY KEY, surface TEXT, rule TEXT, payload TEXT)")
        db.execute("""CREATE VIRTUAL TABLE terms USING fts5(symbol, subject, body,
                       tokenize="porter unicode61 tokenchars '_'")""")
        for record, payload in zip(rows, payloads):
            rowid = db.execute("INSERT INTO occurrences VALUES (?,?,?,?)",
                               (record.occurrence_id, record.surface, record.rule, payload)).lastrowid
            db.execute("INSERT INTO terms(rowid,symbol,subject,body) VALUES (?,?,?,?)",
                       (rowid, *term_columns(record)))
        db.execute("INSERT INTO terms(terms) VALUES ('integrity-check')")
    return identity


CATALOG_ACTIVE = """CREATE TABLE IF NOT EXISTS active(
    release TEXT, profile TEXT, artifact TEXT, identity TEXT, PRIMARY KEY(release,profile))"""


def activate(records, root):
    """Trusted build wiring. Request data never reaches this entry point."""
    root.mkdir(parents=True, exist_ok=True)
    generation = uuid4().hex
    entries = []
    with TemporaryDirectory(dir=root) as temporary:
        stage = Path(temporary) / generation
        stage.mkdir()
        for release in ACTIVE:
            for profile in Profile:
                name = f"{release}-{profile.value}.sqlite"
                identity = write_partition(stage / name, records, release, profile)
                entries.append((release, profile.value, f"{generation}/{name}", identity))
        stage.rename(root / generation)
    with closing(sqlite3.connect(root / "catalog.sqlite")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        managed = db.execute("SELECT 1 FROM sqlite_master WHERE name='index_lifecycle'").fetchone()
        if managed:
            raise sqlite3.DatabaseError("managed catalog requires lifecycle activation")
        db.execute(CATALOG_ACTIVE)
        db.executemany("INSERT OR REPLACE INTO active VALUES (?,?,?,?)", entries)


def build(manifest, root):
    records = parse(verified_files(manifest))
    activate(records, root)
    return len(records)


FILTERS = {
    "default": "(surface='framework' OR rule='api-default')",
    "reference": "surface IN ('reference','framework')",
    "template": "surface='template'",
    "removal": "rule='release-removal'",
    "change": "rule='release-default-change'",
    "compare-framework": "surface='framework'",
    "compare-default": "(surface='framework' OR rule='release-removal')",
    "compare-capability": "(surface IN ('framework','reference') OR rule='release-removal')",
}


def active_partitions(root, profile):
    """Read a consistent set of immutable partition pointers in one SQLite statement."""
    with closing(readonly(root / "catalog.sqlite")) as catalog:
        rows = catalog.execute("SELECT release, artifact, identity FROM active WHERE profile=?",
                               (profile.value,)).fetchall()
    return {release: (artifact, identity) for release, artifact, identity in rows}


def partition_snapshot(root, profiles):
    """One catalog read for all requested build profiles."""
    with closing(readonly(root / "catalog.sqlite")) as catalog:
        rows = catalog.execute("SELECT profile,release,artifact,identity FROM active").fetchall()
    allowed = {profile.value for profile in profiles}
    return {(profile, release): (artifact, identity) for profile, release, artifact, identity in rows
            if profile in allowed}


def search(root, release, profile, mode, expression):
    entry = active_partitions(root, profile).get(release)
    return search_partition(root, entry, release, profile, mode, expression)


@contextmanager
def open_partition(root, entry, release, profile):
    if not entry:
        raise sqlite3.DatabaseError("missing partition")
    artifact, identity = entry
    expected_name = f"{release}-{profile.value}.sqlite"
    if not re.fullmatch(r"[0-9a-f]{32}/" + re.escape(expected_name), artifact):
        raise sqlite3.DatabaseError("invalid partition path")
    path = root.resolve() / artifact
    if path.resolve() != path:
        raise sqlite3.DatabaseError("redirected partition")
    with closing(readonly(path)) as db:
        if db.execute("SELECT * FROM partition").fetchall() != [(release, profile.value, identity, INDEX_SCHEMA)]:
            raise sqlite3.DatabaseError("partition mismatch")
        yield db


def search_partition(root, entry, release, profile, mode, expression, *, limit=LIMIT, subject=None):
    with open_partition(root, entry, release, profile) as db:
        # Comparisons may require a qualified name. Filter exact scope before spending the budget.
        qualified = " AND EXISTS (SELECT 1 FROM json_each(payload, '$.subject_names') WHERE value=?)" if subject else ""
        args = (expression, subject.lower(), limit) if subject else (expression, limit)
        rows = db.execute(f"""SELECT payload, bm25(terms, 4.0, 2.0, 1.0) AS score
            FROM terms JOIN occurrences ON terms.rowid=occurrences.rowid
            WHERE terms MATCH ? AND {FILTERS[mode]}{qualified} ORDER BY score, id LIMIT ?""",
                          args).fetchall()
    return entry[1], [(json.loads(payload), score) for payload, score in rows]
