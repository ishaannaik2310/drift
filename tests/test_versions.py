import unittest

from drift.query import query, resolve


class Versions(unittest.TestCase):
    def test_exact_alias_latest(self):
        for selector, exact in (("4.2", "4.2.0"), ("4.2.0", "4.2.0"), ("5.0", "5.0.0"),
                                ("5.0.0", "5.0.0"), ("5.2", "5.2.0"), ("5.2.0", "5.2.0"), ("latest", "5.2.0")):
            with self.subTest(selector=selector):
                self.assertEqual(resolve(selector), ("resolved", exact))

    def test_unknown_releases_never_substitute(self):
        for selector in ("5.0.1", "5.1", "5.2.1", "9.0", "5.0rc1", "4.2.0b1"):
            self.assertEqual(resolve(selector), ("unknown_version", None))

    def test_ambiguous_and_invalid(self):
        for selector in (None, "", "4.2.*", ">=4.2,<5.1", "4.2-5.0", "4.2 or 5.0"):
            self.assertEqual(resolve(selector), ("needs_version", None))
        for selector in ("garbage", "../5.0", "4..2", "-", ">="):
            self.assertEqual(resolve(selector), ("invalid_request", None))

    def test_conflicting_and_repeated_in_text_versions(self):
        for mention in ("5.0", "4.2.1", "5.0rc1"):
            result = query("django", "4.2", f"What is the default for USE_TZ in Django {mention}?")
            self.assertEqual((result["status"], result["evidence"]), ("needs_version", []))

    def test_validation_happens_before_storage(self):
        for project, version, question in (("other", "4.2", "USE_TZ"), ("django", [], "USE_TZ"),
                                          ("django", "4.2", ""), ("django", "4.2", "x" * 513)):
            self.assertEqual(query(project, version, question)["status"], "invalid_request")
