"""The style test chosen for weeks 5 to 8: Mechanism Explainer tests 3D studio
against 3D low-poly, Space Explainer tests flat with real images against 3D
planets, and each account adds one wild-card post a week, anime characters
first, then formats led by pictures. These rules keep each post to one style, so the test compares
styles and nothing else."""
import copy
import json
import re
import unittest

from tiktok.config import ACCOUNTS, ROOT
from tiktok.styles import CHARACTERS, STYLES, problems


def load(path):
    return json.loads((ACCOUNTS / path).read_text(encoding="utf-8"))


HIT = load("mechanisms/account.json")
CTS = load("space/account.json")


class EveryTopic(unittest.TestCase):
    def test_every_topic_and_draft_keeps_the_style_rules(self):
        for path in sorted(ACCOUNTS.glob("*/*/*.json")):
            account = json.loads((path.parent.parent / "account.json").read_text(encoding="utf-8"))
            topic = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(topic=path.name):
                self.assertEqual(problems(topic, account), [])

    def test_every_style_the_test_plan_names_is_one_the_pipeline_makes(self):
        plan = (ROOT / "TEST_PLAN.md").read_text(encoding="utf-8")
        section = plan.split("## Style test")[1].split("\n## ")[0]
        named = set(re.findall(r"`([a-z0-9-]+)`", section)) - {"style", "2d"}
        self.assertEqual(named, {"3d-studio", "3d-lowpoly", "flat-real-images", "3d-planets",
                                 "wildcard-anime", "wildcard-comfyui", "wildcard-forecast",
                                 "wildcard-arcade", "wildcard-documentary"})
        self.assertLessEqual(named, set(STYLES))


class ThreeD(unittest.TestCase):
    def setUp(self):
        self.topic = load("mechanisms/drafts/pin-tumbler-lock-3d-lowpoly.json")

    def test_a_low_poly_topic_with_a_flat_scene_is_refused(self):
        self.topic["beats"][3]["visual"] = {"type": "corner"}
        self.assertEqual(problems(self.topic, HIT),
                         ["every scene of a \"3d-lowpoly\" topic is a cutaway3d scene or a stat card"])

    def test_a_3d_scene_in_a_topic_without_a_3d_style_is_refused(self):
        del self.topic["style"]
        self.assertEqual(problems(self.topic, HIT),
                         ["a \"2d\" topic has no 3D scenes; give it a 3d style"])

    def test_a_scene_cannot_pick_its_own_look(self):
        self.topic["beats"][0]["visual"]["look"] = "studio"
        self.assertEqual(problems(self.topic, HIT),
                         ["a scene sets no look of its own; the topic's style sets it"])

    def test_the_other_accounts_style_is_refused(self):
        self.topic["style"] = "3d-planets"
        self.assertIn("style \"3d-planets\" is not one of Mechanism Explainer's styles",
                      problems(self.topic, HIT))

    def test_an_unknown_style_is_refused(self):
        self.topic["style"] = "3d-clay"
        self.assertIn("unknown style \"3d-clay\"", problems(self.topic, HIT)[0])


class Planets(unittest.TestCase):
    def test_3d_planets_need_the_accounts_real_imagery(self):
        topic = load("space/drafts/jupiter-grape-3d.json")
        account = dict(CTS, imagery=False)
        self.assertEqual(problems(topic, account),
                         ["style \"3d-planets\" shows real imagery, which Space Explainer has switched off"])


class WildCard(unittest.TestCase):
    def setUp(self):
        self.topic = load("space/drafts/jupiter-grape-anime.json")

    def test_an_anime_topic_without_the_wildcard_flag_is_refused(self):
        # The buffer gives a wild card no day of its own only when the flag is set.
        del self.topic["wildcard"]
        self.assertEqual(len(problems(self.topic, CTS)), 1)
        self.assertIn("\"wildcard\": true goes with a wildcard style", problems(self.topic, CTS)[0])

    def test_the_wildcard_flag_on_an_a_b_style_is_refused(self):
        topic = load("space/drafts/jupiter-grape-3d.json")
        topic["wildcard"] = True
        self.assertIn("\"wildcard\": true goes with a wildcard style", problems(topic, CTS)[0])

    def test_a_character_from_the_other_account_is_refused(self):
        self.topic["cast"] = ["earth", "big-gear"]
        found = problems(self.topic, CTS)
        self.assertIn("\"big-gear\" is not a Space Explainer character; characters are "
                      + ", ".join(CHARACTERS["science"]), found)

    def test_one_character_is_not_a_cast(self):
        self.topic["cast"] = ["earth", "earth"]
        self.assertIn("an anime topic names two different characters in \"cast\"",
                      problems(self.topic, CTS))

    def test_a_speaker_outside_the_cast_is_refused(self):
        self.topic["beats"][2]["speaker"] = "saturn"
        self.assertEqual(problems(self.topic, CTS),
                         ["beat 3's speaker \"saturn\" is not in the cast"])

    def test_the_characters_need_narration_to_speak(self):
        loop = load("space/drafts/crab-pulsar-loop.json")
        loop.update(style="wildcard-anime", wildcard=True, cast=["sun", "moon"])
        self.assertEqual(problems(loop, CTS),
                         ["the anime characters speak the narration, so they need an explainer, not a loop"])

    def test_a_cast_on_a_topic_of_another_style_is_refused(self):
        topic = copy.deepcopy(self.topic)
        topic.update(style="flat-real-images")
        del topic["wildcard"]
        self.assertEqual(problems(topic, CTS),
                         ["only an anime topic has a cast; this one is \"flat-real-images\""])



class Rendering(unittest.TestCase):
    def test_the_two_3d_looks_render_into_separate_caches(self):
        # Sharing one cache would show the studio frames in a low-poly video.
        from tiktok.cutaway3d import folder
        from tiktok.styles import look
        studio = load("mechanisms/drafts/pin-tumbler-lock-3d.json")
        low = load("mechanisms/drafts/pin-tumbler-lock-3d-lowpoly.json")
        spec = studio["beats"][0]["visual"]
        self.assertEqual(low["beats"][0]["visual"], spec)
        a, pa, _ = folder(spec, 5.0, look(studio))
        b, pb, _ = folder(spec, 5.0, look(low))
        self.assertNotEqual(a, b)
        self.assertEqual((pa["look"], pb["look"]), ("studio", "lowpoly"))

    def test_a_part_not_on_show_gets_no_label(self):
        # A key fob's radio signal exists only while it flies; its label
        # pointed at empty air before and after. These are the anchors Blender
        # wrote for the fob's first frame, before the button is pressed.
        import tempfile
        from pathlib import Path
        from unittest import mock

        import skia

        from tiktok import cutaway3d, scenes_mechanism
        from tiktok.config import H, W
        first = {"button": [290.2, 925.3], "battery": [281.4, 1023.2], "chip": [320.1, 963.1],
                 "antenna": [341.8, 868.7], "radio signal": None, "code": None,
                 "receiver": [675.5, 1031.8], "lock": [848.5, 845.3]}
        spec = {"type": "cutaway3d", "model": "keyfob",
                "labels": ["button", "antenna", "radio signal", "code", "receiver"]}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "anchors.json").write_text(json.dumps([first]), encoding="utf-8")
            skia.Surface(W, H).makeImageSnapshot().save(str(out / "frame_0001.png"))
            drawn = []
            with mock.patch.object(cutaway3d, "ensure", return_value=out), \
                    mock.patch.object(scenes_mechanism, "_tag",
                                      side_effect=lambda c, part, *a: drawn.append(part)):
                cutaway3d.cutaway3d(skia.Surface(W, H).getCanvas(), 9.0, 10.0, spec, {})
        self.assertEqual(drawn, ["button", "antenna", "receiver"])

    def test_without_named_speakers_the_two_characters_take_turns(self):
        from tiktok.anime import speaker_of
        topic = load("mechanisms/drafts/differential-anime.json")
        for b in topic["beats"]:
            b.pop("speaker", None)
        self.assertEqual([speaker_of(topic, i) for i in range(4)],
                         ["small-gear", "big-gear", "small-gear", "big-gear"])
        topic["beats"][1]["speaker"] = "small-gear"
        self.assertEqual(speaker_of(topic, 1), "small-gear")


if __name__ == "__main__":
    unittest.main()
