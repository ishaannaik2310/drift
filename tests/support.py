from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from drift.corpus import MANIFEST, parse, verified_files
from drift.index import STORE, activate, readonly
from drift.query import query


QUESTION = "What is the default for USE_TZ?"
GOLD = json.loads(Path("evals/use_tz.proposed.json").read_text(encoding="utf-8"))


def observable(result):
    """Request IDs and elapsed times intentionally differ on identical requests."""
    return {**{k: v for k, v in result.items() if k not in ("request_id", "trace")},
            "trace": [{k: v for k, v in event.items() if k != "us"} for event in result["trace"]]}


class LocalCase(unittest.TestCase):
    def setUp(self):
        STORE.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=STORE)
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)
        self.root = self.temp / "index"


class IndexedCase(LocalCase):
    def setUp(self):
        super().setUp()
        self.records = parse(verified_files(MANIFEST))
        activate(self.records, self.root)

    def ask(self, version="4.2", question=QUESTION, **kwargs):
        return query("django", version, question, root=self.root, **kwargs)

    def partitions(self):
        with closing(readonly(self.root / "catalog.sqlite")) as db:
            return {(r, p): self.root / a for r, p, a in
                    db.execute("SELECT release,profile,artifact FROM active")}
