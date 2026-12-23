"""The shape rules from the growth research: a 3 to 6 word title on screen
from the first frame, captions and first sentences that open with the words
people search, and loops of 7 to 10 seconds with no voice."""
import copy
import json
import unittest

from tiktok.config import ACCOUNTS
from tiktok.rules import problems


def load(path):
    return json.loads((ACCOUNTS / path).read_text(encoding="utf-8"))


class Narrated(unittest.TestCase):
    def setUp(self):
        self.topic = load("space/topics/11-sunlight-8-minutes.json")

    def test_the_topic_as_written_keeps_every_rule(self):
        self.assertEqual(problems(self.topic), [])

    def test_a_seven_word_title_is_refused(self):
        self.topic["hook"] = "SUNLIGHT TAKES EIGHT MINUTES TO REACH US"
        self.assertEqual(len(problems(self.topic)), 1)
        self.assertIn("hook has 7 words", problems(self.topic)[0])

    def test_a_two_word_title_is_refused(self):
        self.topic["hook"] = "SUNLIGHT DELAY"
        self.assertIn("hook has 2 words", problems(self.topic)[0])

    def test_a_caption_that_buries_the_search_phrase_is_refused(self):
        self.topic["caption"] = "Fun fact: " + self.topic["caption"]
        self.assertEqual(problems(self.topic),
                         [f"caption does not start with the search phrase \"{self.topic['search_phrase']}\""])

    def test_a_first_sentence_without_the_search_phrase_is_refused(self):
        self.topic["beats"][0]["text"] = "Light from the Sun is quick, but not instant."
        self.assertEqual(len(problems(self.topic)), 1)
        self.assertIn("first spoken sentence", problems(self.topic)[0])

    def test_a_missing_search_phrase_is_refused(self):
        del self.topic["search_phrase"]
        self.assertIn("no search_phrase", problems(self.topic)[0])

    def test_opening_on_a_still_number_is_refused(self):
        self.topic["beats"][0]["visual"] = {"type": "stat", "value": "8", "unit": "minutes"}
        self.assertEqual(problems(self.topic), ["the first scene is a still; videos open on motion"])


class Loop(unittest.TestCase):
    def setUp(self):
        self.topic = load("mechanisms/drafts/reciprocating-saw-loop.json")

    def test_the_loop_as_written_keeps_every_rule(self):
        self.assertEqual(problems(self.topic), [])

    def test_a_loop_longer_than_ten_seconds_is_refused(self):
        self.topic["seconds"] = 12
        self.assertEqual(problems(self.topic), ["loop is 12 s; loops last 7 to 10 s"])

    def test_a_loop_shorter_than_seven_seconds_is_refused(self):
        self.topic["seconds"] = 5
        self.assertEqual(problems(self.topic), ["loop is 5 s; loops last 7 to 10 s"])

    def test_a_loop_with_narration_is_refused(self):
        self.topic["beats"][0]["text"] = "A saw blade goes back and forth."
        self.assertEqual(problems(self.topic), ["a loop has no narration, so its beats carry no text"])


class EveryTopic(unittest.TestCase):
    def test_every_queued_topic_and_draft_keeps_the_rules(self):
        files = sorted(ACCOUNTS.glob("*/topics/*.json")) + sorted(ACCOUNTS.glob("*/drafts/*.json"))
        self.assertGreater(len(files), 28)
        for f in files:
            with self.subTest(topic=f.name):
                self.assertEqual(problems(json.loads(f.read_text(encoding="utf-8"))), [])


if __name__ == "__main__":
    unittest.main()
