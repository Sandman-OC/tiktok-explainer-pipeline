"""The household models are fact-checked: the brief for the Mechanism Explainer
style-test models asks that "each model is fact-checked for how the
mechanism really works". Every model has a record of source quotes, every
labelled part cites one, and every quote must be on its source page.

The page text below is the sentence from Wikipedia's Kettle article as read
on 24 Dec 2026; tests hand it to the checker in place of a download."""
import copy
import unittest
from unittest import mock

from tiktok import factcheck, modelfacts

KETTLE_PAGE = ("Most electric kettles are fitted with a steam switch. A bimetallic strip, heated "
               "through a pipe by the steam produced as the water comes to the boil, flexes, and "
               "cuts off the current.")


class Records(unittest.TestCase):
    def test_every_kit_model_has_a_record_and_every_record_a_model(self):
        records = {p.stem for p in modelfacts.FACTS.glob("*.json")}
        self.assertEqual(set(modelfacts.models()), records)

    def test_every_labelled_part_cites_a_claim_its_record_holds(self):
        for model in modelfacts.models():
            with self.subTest(model=model):
                self.assertEqual(modelfacts.gaps(modelfacts.record(model)), [])

    def test_a_part_citing_a_missing_claim_is_reported(self):
        rec = copy.deepcopy(modelfacts.record("kettle"))
        rec["parts"]["switch"] = ["trips"]
        self.assertEqual(modelfacts.gaps(rec), ["part switch cites unknown claim trips"])


class Quotes(unittest.TestCase):
    def test_a_quote_missing_from_its_page_fails_the_model(self):
        # The kettle's record also quotes the Bimetallic strip article, which
        # this page is not, so that one quote is not found.
        page = {"url": "https://en.wikipedia.org/wiki/Kettle", "retrieved": "2026-12-24",
                "text": factcheck.normalize(KETTLE_PAGE)}
        with mock.patch.object(factcheck, "fetch", return_value=page):
            problems = modelfacts.check("kettle")
        self.assertEqual(problems, ["claim bend: quote not found on https://en.wikipedia.org/wiki/Bimetallic_strip"])


if __name__ == "__main__":
    unittest.main()
