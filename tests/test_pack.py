"""Each upload pack post can go straight to Buffer's createPost mutation: the
video file, the caption within Buffer's limits, and TikTok's AI flag, which
is on for these synthetic-voice videos."""
import json
import tempfile
import unittest
from pathlib import Path

from tiktok.config import ACCOUNTS
from tiktok.pack import buffer_post
from tiktok.post import ai_label, caption


class BufferPost(unittest.TestCase):
    def setUp(self):
        self.account = json.loads((ACCOUNTS / "mechanisms/account.json").read_text(encoding="utf-8"))
        self.topic = json.loads((ACCOUNTS / "mechanisms/topics/04-zipper.json")
                                .read_text(encoding="utf-8"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "04-zipper"
        self.folder.mkdir()
        (self.folder / "video.mp4").write_bytes(b"\0" * 1234)
        self.caption = caption(self.topic, self.account)

    def post(self, label):
        probe = {"seconds": 61.2, "width": 1080, "height": 1920}
        return buffer_post(self.folder, self.topic, self.caption, label, probe)

    def test_post_carries_video_caption_and_ai_flag(self):
        p = self.post(ai_label(self.topic, self.account))
        self.assertEqual(p["video"]["file"], "04-zipper/video.mp4")
        self.assertEqual(p["video"]["bytes"], 1234)
        self.assertEqual(p["buffer_create_post"]["text"], self.caption)
        self.assertEqual(p["hashtags"], ["#zipper", "#design", "#everydaythings",
                                         "#howitworks", "#engineering"])
        self.assertIs(p["buffer_create_post"]["metadata"]["tiktok"]["isAiGenerated"], True)
        self.assertEqual(p["buffer_create_post"]["mode"], "addToQueue")

    def test_ai_flag_follows_the_label_record(self):
        label = ai_label(self.topic, self.account)
        label["label_on"] = False
        p = self.post(label)
        self.assertIs(p["buffer_create_post"]["metadata"]["tiktok"]["isAiGenerated"], False)
        self.assertIs(p["ai_generated"], False)

if __name__ == "__main__":
    unittest.main()
