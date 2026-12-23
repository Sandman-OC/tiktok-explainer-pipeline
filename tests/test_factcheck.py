"""The fact-check pass the approved plan asks for: "sourced script, fact-check
pass against the sources". A video may only say what its source page says.

The page text below is NASA's own sentence from science.nasa.gov/sun/facts/
as read on 23 Dec 2026; tests hand it to the checker in place of a download."""
import unittest
from unittest import mock

from tiktok import factcheck

SUN_PAGE = ("Our Sun is a medium-sized star with a radius of about 435,000 miles "
            "(700,000 kilometers). Many stars are much larger – but the Sun is far more "
            "massive than our home planet: it would take more than 330,000 Earths to match "
            "the mass of the Sun, and it would take 1.3 million Earths to fill the Sun’s volume.")


def topic(text, quote="it would take 1.3 million Earths to fill the Sun's volume", **extra):
    t = {"id": "t", "headline": "How many Earths fit in the Sun?", "cover_title": "", "caption": "",
         "sources": {"nasa-sun": "https://science.nasa.gov/sun/facts/"},
         "claims": {"vol": {"source": "nasa-sun", "quote": quote}},
         "beats": [{"text": text, "claims": ["vol"], "visual": {"type": "stat"}}]}
    t.update(extra)
    return t


def run(t):
    page = {"url": "https://science.nasa.gov/sun/facts/", "retrieved": "2026-12-23",
            "text": factcheck.normalize(SUN_PAGE)}
    with mock.patch.object(factcheck, "fetch", return_value=page):
        return factcheck.check(t)


class FactCheck(unittest.TestCase):
    def test_sourced_script_passes(self):
        r = run(topic("It would take 1.3 million Earths to fill the Sun."))
        self.assertTrue(r["passed"], r["problems"])

    def test_quote_missing_from_page_fails(self):
        r = run(topic("It would take 1.3 million Earths.", quote="it would take 1.5 million Earths"))
        self.assertFalse(r["passed"])
        self.assertIn("claim vol: quote not found on https://science.nasa.gov/sun/facts/", r["problems"])

    def test_number_not_in_any_quote_fails(self):
        r = run(topic("It would take 1.4 million Earths to fill the Sun."))
        self.assertEqual(r["problems"], ["beat 1: number 1.4 is in no cited quote or derivation"])

    def test_on_screen_label_numbers_are_checked(self):
        t = topic("It would take 1.3 million Earths to fill the Sun.")
        t["beats"][0]["visual"] = {"type": "stat", "value": "1.5 million"}
        self.assertEqual(run(t)["problems"], ["beat 1: number 1.5 is in no cited quote or derivation"])

    def test_derived_number_is_recomputed(self):
        ok = run(topic("That is 2 in a row.", derived=[{"value": "2", "expr": "700000 / 350000"}]))
        self.assertTrue(ok["passed"], ok["problems"])
        bad = run(topic("That is 3 in a row.", derived=[{"value": "3", "expr": "700000 / 350000"}]))
        self.assertIn("derived 3 from 700000 / 350000 gives 2", bad["problems"])

    def test_sentence_without_a_claim_fails(self):
        t = topic("It would take 1.3 million Earths to fill the Sun.")
        t["beats"].append({"text": "Most people guess wrong.", "visual": {"type": "stat"}})
        self.assertIn("beat 2 states something but cites no claim", run(t)["problems"])

    def test_curly_quotes_on_the_page_match_straight_quotes(self):
        # The page writes Sun’s; scripts are typed with a straight apostrophe.
        r = run(topic("Fill the Sun's volume with 1.3 million Earths."))
        self.assertTrue(r["claims"][0]["found"])


if __name__ == "__main__":
    unittest.main()
