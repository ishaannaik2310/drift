import json
import unittest
from dataclasses import replace

from drift.corpus import PINS
from drift.generation import ModelFailure, Passage, context, validate
from drift.index import Profile


R = "4.2.0"
P = Passage("settings#44", R, PINS[R], R, "framework", "USE_TZ", "USE_TZ = False")


def output(text="The default is False.", ident="E1", quote="False"):
    return json.dumps({"claims": [{"text": text, "id": ident, "quote": quote}]})


class Citations(unittest.TestCase):
    def check(self, raw, mapping=None):
        return validate(raw, {"E1": P} if mapping is None else mapping, R, Profile.PUBLIC, "framework")

    def test_literal_offset_and_source_identity(self):
        self.assertEqual(self.check(output())[0]["quote_chars"], [9, 14])
        self.assertEqual(self.check(output())[0]["source_key"], P.key)

    def test_fabricated_citation_and_invented_quote(self):
        for raw, reason in [(output(ident="E99"), "ineligible_citation"),
                            (output(quote="True"), "quote_outside_evidence")]:
            with self.assertRaisesRegex(ModelFailure, reason):
                self.check(raw)

    def test_duplicate_fields_and_invalid_shapes(self):
        for raw in ["{}", '{"claims":[],"claims":[]}', '{"claims":"answer"}', "not json",
                    '{"claims":[null]}', output(quote=" "), '{"claims":[],"extra":1}']:
            with self.subTest(raw=raw), self.assertRaisesRegex(ModelFailure, "invalid_model_output"):
                self.check(raw)

    def test_policy_checked_before_prompt_and_again_at_verification(self):
        for p in (replace(P, access="internal"), replace(P, release="5.0.0"), replace(P, applies_to="unknown"),
                  replace(P, surface="template"), replace(P, commit=PINS["5.0.0"])):
            self.assertEqual(context([p], R, Profile.PUBLIC, "framework"), {})
            with self.assertRaisesRegex(ModelFailure, "ineligible_citation"):
                self.check(output(), {"E1": p})

    def test_valid_attribution_does_not_establish_entailment(self):
        claim = self.check(output(text="The framework default is True."))
        self.assertEqual(claim[0]["quote"], "False")
