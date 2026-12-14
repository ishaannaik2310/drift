import json
import shutil

from drift.corpus import (ACTIVE, DOC, GLOBAL, MANIFEST, PATHS, RELEASE_NOTES, TEMPLATE, CorpusError, parse,
                          verified_files)
from drift.index import build
from drift.ingest import Source, assignments, settings
from tests.support import GOLD, LocalCase


class Ingestion(LocalCase):
    def setUp(self):
        super().setUp()
        self.files = verified_files(MANIFEST)

    def copy_manifest(self):
        dest = self.temp / "corpus"
        shutil.copytree(MANIFEST.parent, dest)
        return dest / MANIFEST.name

    def test_all_allowlisted_pinned_blobs_and_notices(self):
        self.assertEqual(len(self.files), sum(len(PATHS) + len(RELEASE_NOTES[r]) for r in ACTIVE))
        for release in ACTIVE:
            self.assertIn(b"Django Software Foundation", self.files[release, "LICENSE"])

    def test_proposed_source_spans_and_independent_expected_values(self):
        records = parse(self.files)
        for case in GOLD["facts"]:
            release = case["release"]
            for surface in ("framework", "template"):
                for path, line in case[surface + "_evidence"]:
                    rec, = [r for r in records if (r.release, r.path, r.line) == (release, path, line)]
                    self.assertEqual(rec.surface, surface)
                    self.assertIn(str(case[surface]), rec.snippet)
                    self.assertEqual(self.files[release, path][rec.start:rec.end], rec.snippet.encode())
                    self.assertEqual(rec.snippet.encode(), self.files[release, path].splitlines()[line - 1])

    def test_crlf_checkout_preserves_canonical_records(self):
        manifest = self.copy_manifest()
        for release, path in self.files:
            (manifest.parent / release / path).write_bytes(self.files[release, path].replace(b"\n", b"\r\n"))
        self.assertEqual(parse(self.files), parse(verified_files(manifest)))

    def test_missing_modified_and_relocked_bytes_fail(self):
        manifest = self.copy_manifest()
        src = manifest.parent / ACTIVE[0] / DOC
        src.write_bytes(src.read_bytes() + b"x")
        with self.assertRaisesRegex(CorpusError, "source_integrity"):
            verified_files(manifest)
        src.unlink()
        with self.assertRaisesRegex(CorpusError, "unreadable_corpus"):
            verified_files(manifest)
        meta = json.loads(manifest.read_bytes())
        meta["files"][0]["sha256"] = "0" * 64
        manifest.write_text(json.dumps(meta))
        with self.assertRaisesRegex(CorpusError, "invalid_source_lock"):
            verified_files(manifest)

    def test_wrong_commit_duplicate_missing_and_path_escapes(self):
        manifest = self.temp / "manifest.json"
        for path in ("../LICENSE", r"..\LICENSE", "C:/LICENSE", "//server/share", "LICENSE:stream",
                     GLOBAL, None, "bad-pin"):
            with self.subTest(path=path):
                meta = json.loads(MANIFEST.read_bytes())
                if path == "bad-pin":
                    meta["pins"][ACTIVE[0]] = "0" * 40
                elif path is None:
                    meta["files"].pop()
                else:
                    meta["files"][0]["path"] = path
                manifest.write_text(json.dumps(meta))
                with self.assertRaisesRegex(CorpusError, "invalid_source_(pin|allowlist)"):
                    verified_files(manifest)

    def test_fail_closed_malformed_rst_and_inert_directives(self):
        source = self.files[ACTIVE[0], DOC]
        marker = b".. setting:: USE_TZ\n"
        i = source.index(marker)
        expected = b"Default: ``False``"
        for data in (source.replace(b"``USE_TZ``\n----------", b"malformed heading\n----------", 1), source + marker, source[:i] + marker,
                     source[:i] + source[i:].replace(expected, b".. include:: ../../outside", 1),
                     source[:i] + source[i:].replace(expected, expected + b"\nDefault: other", 1),
                     b"\xff"):
            with self.subTest(length=len(data)), self.assertRaises(CorpusError):
                list(settings(Source(ACTIVE[0], DOC, data)))

    def test_assignment_requires_unique_literal_and_keeps_source_heading(self):
        data = self.files[ACTIVE[0], TEMPLATE]
        original = assignments(Source(ACTIVE[0], TEMPLATE, data), template=True)
        self.assertEqual(next(r for r in original if r.subject == "USE_TZ").heading, "Internationalization")
        for modified in (data + b"\nUSE_TZ = False\n", data + b"\nUSE_TZ = function()\n"):
            with self.assertRaises(CorpusError):
                list(assignments(Source(ACTIVE[0], TEMPLATE, modified), template=True))
        for replacement in (b"USE_TZ = function()", b"USE_TZ = {{ unsafe }}"):
            modified = data.replace(b"USE_TZ = True", replacement)
            parsed = assignments(Source(ACTIVE[0], TEMPLATE, modified), template=True)
            self.assertFalse(any(r.subject == "USE_TZ" for r in parsed))

    def test_conflict_blocks_activation_and_identical_payloads_keep_provenance(self):
        files = dict(self.files)
        files[ACTIVE[0], GLOBAL] = files[ACTIVE[0], GLOBAL].replace(b"\nUSE_TZ = False", b"\nUSE_TZ = True")
        with self.assertRaisesRegex(CorpusError, "conflicting_framework_sources"):
            parse(files)
        templates = [r for r in parse(self.files) if r.surface == "template" and r.subject == "USE_TZ"]
        self.assertEqual(templates[0].snippet, templates[1].snippet)
        self.assertNotEqual(templates[0].occurrence_id, templates[1].occurrence_id)

    def test_invalid_build_does_not_create_catalog(self):
        with self.assertRaises(CorpusError):
            build(self.temp / "absent", self.root)
        self.assertFalse(self.root.exists())
