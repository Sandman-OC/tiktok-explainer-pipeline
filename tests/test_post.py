"""Post captions keep to the limits of a scheduler such as Buffer, which may
post these packs: at most 5 hashtags and 2,200 characters."""
import json
import unittest

from tiktok.config import ACCOUNTS
from tiktok.post import ai_label, caption


def load(path):
    return json.loads((ACCOUNTS / path).read_text(encoding="utf-8"))


class Caption(unittest.TestCase):
    def setUp(self):
        self.account = load("space/account.json")
        self.topic = load("space/topics/03-jupiter-grape.json")

    def test_topic_tags_then_account_tags_up_to_five(self):
        tags = caption(self.topic, self.account).split("\n\n")[-1].split()
        self.assertEqual(tags, ["#jupiter", "#planets", "#astronomy", "#space", "#science"])

    def test_a_tag_on_both_lists_counts_once(self):
        self.topic["hashtags"] = ["#jupiter", "#space"]
        tags = caption(self.topic, self.account).split("\n\n")[-1].split()
        self.assertEqual(tags, ["#jupiter", "#space", "#science", "#solarsystem", "#learnontiktok"])

    def test_more_than_five_topic_tags_is_refused(self):
        self.topic["hashtags"] = ["#a", "#b", "#c", "#d", "#e", "#f"]
        with self.assertRaises(ValueError):
            caption(self.topic, self.account)

    def test_caption_over_2200_characters_is_refused(self):
        self.topic["caption"] = "Jupiter. " * 250
        with self.assertRaises(ValueError):
            caption(self.topic, self.account)


    def test_emoji_count_twice_as_buffer_counts_them(self):
        # 1,090 planet emoji are 1,090 characters but 2,180 UTF-16 units;
        # with the hashtags the caption passes 2,200 only as Buffer counts.
        self.topic["caption"] = "🪐" * 1090
        with self.assertRaises(ValueError):
            caption(self.topic, self.account)


class AiLabel(unittest.TestCase):
    """Every post on both accounts carries TikTok's AI-generated label, the
    voiceless loops included, so the accounts mark every post the same way."""

    def test_a_loop_without_narration_keeps_the_label_on(self):
        account = load("mechanisms/account.json")
        topic = load("mechanisms/drafts/hammer-drill-loop.json")
        label = ai_label(topic, account)
        self.assertIs(label["label_on"], True)
        self.assertIsNone(label["voice"])

    def test_a_narrated_video_names_its_synthetic_voice(self):
        account = load("space/account.json")
        label = ai_label(load("space/topics/03-jupiter-grape.json"), account)
        self.assertIs(label["label_on"], True)
        self.assertIn(account["voice"], label["voice"])


if __name__ == "__main__":
    unittest.main()
