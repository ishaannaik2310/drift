"""Read pinned snapshots as data. No Django code or RST directives execute."""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re


PINS = {
    "4.2.0": "879e5d587b84e6fc961829611999431778eb9f6a",
    "5.0.0": "617bcf611f3daa796e4054ba041089ece30a32fc",
    "5.2.0": "9e7cc2b628fe8fd3895986af9b7fc9525034c1b0",
}
ACTIVE = tuple(PINS)
DOC = "docs/ref/settings.txt"
GLOBAL = "django/conf/global_settings.py"
TEMPLATE = "django/conf/project_template/project_name/settings.py-tpl"
STORAGE = "docs/ref/files/storage.txt"
PATHS = ("LICENSE", DOC, GLOBAL, TEMPLATE, STORAGE)
RELEASE_NOTES = {
    "4.2.0": (),
    "5.0.0": ("docs/releases/5.0.txt",),
    "5.2.0": ("docs/releases/5.1.txt", "docs/releases/5.2.txt"),
}
REPO = "https://github.com/django/django"
MANIFEST = Path("fixtures/django/manifest.json")
# Independent lock on the file list checked against GitHub's commit-addressed contents API.
FILES_LOCK = "e9718f5a6bc059eb4acee021a0a428697ea38d23544f3b6c3bd4ab1e577b51fd"


class CorpusError(ValueError):
    """The message is a stable, operator-safe build failure code."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_files(manifest):
    try:
        meta = json.loads(manifest.read_bytes())
        if (meta["schema"], meta["project"], meta["repository"], meta["license"], meta["pins"]) != (
            1, "django", REPO, "BSD-3-Clause", PINS
        ):
            raise CorpusError("invalid_source_pin")
        entries = sorted(meta["files"], key=lambda e: (e["release"], e["path"]))
        if [(e["release"], e["path"]) for e in entries] != sorted(
            (r, p) for r in ACTIVE for p in PATHS + RELEASE_NOTES[r]
        ):
            raise CorpusError("invalid_source_allowlist")
        if digest(canonical(entries).encode()) != FILES_LOCK:
            raise CorpusError("invalid_source_lock")
        root = manifest.resolve().parent
        files = {}
        for entry in entries:
            release, path = entry["release"], entry["path"]
            expected = root / release / path
            if expected.resolve() != expected:
                raise CorpusError("redirected_source_path")
            data = expected.read_bytes()
            # Recover upstream LF bytes only when the recovered bytes match BOTH locks.
            if digest(data) != entry["sha256"]:
                data = data.replace(b"\r\n", b"\n")
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if digest(data) != entry["sha256"] or blob != entry["blob"]:
                raise CorpusError("source_integrity")
            files[release, path] = data
        return files
    except (OSError, RuntimeError, UnicodeError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise CorpusError("unreadable_corpus") from exc


@dataclass(frozen=True)
class Occurrence:
    release: str
    path: str
    heading: str
    line: int
    start: int
    end: int
    snippet: str
    surface: str
    rule: str
    applies_to: str
    source_hash: str
    access: str = "public"
    project: str = "django"
    subject: str = ""
    event_release: str = ""
    literal_value: dict | None = None

    @property
    def occurrence_id(self):
        snapshot = PINS[self.release] if self.project == "django" else self.source_hash
        # The original namespace remains stable for source-span identity.
        key = ["use-tz-spans-v1", self.project, self.release, snapshot,
               self.path, self.start, self.end]
        return digest(canonical(key).encode())

    def record(self):
        subjects = self.subject.split()
        names = {n.lower() for p in subjects for n in (p, p.rsplit(".", 1)[-1])}
        if self.rule in ("api-description", "api-default"):
            name = self.heading.rsplit(" / ", 1)[-1]
            names.add(name.lower())
        return {**asdict(self), "id": self.occurrence_id,
                "subject_names": sorted(names),
                "commit": PINS[self.release] if self.project == "django" else None,
                "text_sha256": digest(self.snippet.encode())}


def parse(files):
    from .ingest import parse_corpus

    return parse_corpus(files)
