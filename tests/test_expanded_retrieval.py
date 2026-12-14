from drift.corpus import PINS, STORAGE
from tests.support import IndexedCase


class ExpandedRetrieval(IndexedCase):
    def test_prose_default_query_has_exact_release_and_source(self):
        result = self.ask("5.2", "What time zone does Django use by default?")
        self.assertEqual(result["resolved_version"], "5.2.0")
        self.assertEqual({e["subject"] for e in result["evidence"]}, {"TIME_ZONE"})
        for e in result["evidence"]:
            self.assertIn("America/Chicago", e["snippet"])
            self.assertEqual(e["source"]["commit"], PINS["5.2.0"])
        debug = self.ask("4.2", "Which boolean is the framework default for DEBUG?")
        self.assertEqual({e["subject"] for e in debug["evidence"]}, {"DEBUG"})

    def test_removal_and_change_intents_are_distinct(self):
        removed = self.ask("5.2", "When was DEFAULT_FILE_STORAGE removed?")
        evidence, = removed["evidence"]
        self.assertEqual((evidence["event_release"], evidence["applies_to"], evidence["rule"]),
                         ("5.1", "5.2.0", "release-removal"))
        self.assertTrue(evidence["source"]["path"].endswith("/5.1.txt"))
        older = self.ask("4.2", "What is the default for DEFAULT_FILE_STORAGE?")
        self.assertIn("django.core.files.storage.FileSystemStorage", older["evidence"][0]["snippet"])
        changed = self.ask("5.0", "What changed about the USE_TZ default?")
        self.assertEqual(changed["evidence"][0]["rule"], "release-default-change")
        for release, question in (
            ("5.0", "Was USE_TZ removed?"),
            ("5.0", "Was DiscoverRunner.build_suite removed?"),
            ("5.2", "Was JSONField removed?"),
            ("5.2", "What is the default for DEFAULT_FILE_STORAGE?"),
        ):
            self.assertEqual(self.ask(release, question)["status"], "insufficient_evidence")

    def test_introduction_and_quote_provenance(self):
        q = "What is the default for FileSystemStorage allow_overwrite?"
        self.assertEqual(self.ask("5.0", q)["status"], "insufficient_evidence")
        e, = self.ask("5.2", q)["evidence"]
        self.assertEqual((e["rule"], e["event_release"], e["source"]["path"]), ("api-default", "5.1", STORAGE))
        self.assertIn(".. versionadded:: 5.1", e["snippet"])
        self.assertTrue(e["source"]["url"].endswith("#L83-L86"))
        q = "What does CompositePrimaryKey support?"
        self.assertEqual(self.ask("5.0", q)["status"], "insufficient_evidence")
        self.assertIn("multiple fields", self.ask("5.2", q)["evidence"][0]["snippet"])

    def test_unsupported_qualifiers_and_non_default_descriptions_abstain(self):
        for question in (
            "Is USE_TZ True by default on Oracle?",
            "Does my site use DEBUG by default?",
            "What is the default for FileSystemStorage?",
            "What is the default for UNINDEXED_SETTING?",
        ):
            with self.subTest(question=question):
                self.assertEqual(self.ask("5.2", question)["status"], "insufficient_evidence")
