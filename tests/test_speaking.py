"""The account owner's rule of 30 Dec 2026 for every video where characters
speak: "make sure their mouths match the speech as well as their voices
matching their bodies", after a video in which two people shared one voice.
Each character has its own voice, its mouth follows the sounds it speaks, and
the listener's mouth stays shut."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import skia
import soundfile as sf

from tiktok import artwork, lipsync, render, styles, voice
from tiktok.config import ACCOUNTS, ANIME_ART, FPS, H, SAMPLE_RATE, W


def load(path):
    return json.loads((ACCOUNTS / path).read_text(encoding="utf-8"))


CTS = load("space/account.json")
HIT = load("mechanisms/account.json")
GRAPE = load("space/drafts/jupiter-grape-comfyui.json")
CARS = load("mechanisms/drafts/differential-comfyui.json")


class OwnVoice(unittest.TestCase):
    def test_two_characters_on_one_voice_are_refused(self):
        account = copy.deepcopy(CTS)
        account["voices"]["jupiter"] = account["voices"]["earth"]
        self.assertIn("\"earth\" shares a voice with \"jupiter\" in account.json", styles.problems(GRAPE, account))

    def test_a_character_without_a_voice_is_refused(self):
        account = copy.deepcopy(HIT)
        del account["voices"]["big-gear"]
        self.assertEqual(styles.problems(CARS, account), ["\"big-gear\" has no voice in account.json"])


class Speech(unittest.TestCase):
    """Two real lines spoken by the two characters who say them in the video."""

    @classmethod
    def setUpClass(cls):
        cls.reader = lipsync.KokoroTimed()
        cls.topic = {**GRAPE, "beats": [dict(GRAPE["beats"][k]) for k in (1, 4)]}      # Jupiter, then Earth
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "voice.wav"
            cls.spans, cls.total, cls.speaking = voice.build_cast_voiceover(cls.topic, CTS, wav, cls.reader)
            cls.audio, _ = sf.read(str(wav), dtype="float32")

    def pitch(self, span):
        """The middle pitch of a stretch of the voice-over, in hertz."""
        x, n, found = self.audio[int(span[0] * SAMPLE_RATE):int(span[1] * SAMPLE_RATE)], 960, []
        for k in range(0, len(x) - n, n):
            f = x[k:k + n] - x[k:k + n].mean()
            if np.sqrt(np.mean(f ** 2)) > 0.03:
                a = np.correlate(f, f, "full")[n - 1:]
                found.append(SAMPLE_RATE / (60 + np.argmax(a[60:370])))
        return np.median(found)

    def test_the_man_speaks_lower_than_the_woman(self):
        # Typical speaking pitch: men about 85 to 155 Hz, women about 165 to 255 Hz.
        self.assertLess(self.pitch(self.spans[0]), 160)
        self.assertGreater(self.pitch(self.spans[1]), 160)

    def test_only_the_speakers_mouth_moves_and_only_during_the_line(self):
        for who, (start, end) in zip(("jupiter", "earth"), self.spans):
            moving = [k / FPS for k, (w, _) in enumerate(self.speaking) if w == who]
            self.assertGreater(len(moving), (end - start) * FPS / 3)
            self.assertGreaterEqual(min(moving), start - 0.15)
            self.assertLessEqual(max(moving), end)

    def test_the_lips_meet_on_every_b_of_the_basketball_line(self):
        # "About as big as a basketball." has four b sounds.
        text = voice.speakable(self.topic["beats"][0]["text"])
        audio, sounds = self.reader.say(text, CTS["voices"]["jupiter"], CTS["lang"])
        line = lipsync.shapes(sounds, len(audio) / SAMPLE_RATE)
        closed = [any(s == "shut" for s in line[max(0, int(a * FPS) - 3):int(b * FPS) + 1])
                  for p, a, b in sounds if p == "b"]
        self.assertEqual(closed, [True] * 4)
        self.assertGreater(len({s for s in line if s != "shut"}), 2)


    def test_the_mouth_shuts_when_the_voice_takes_a_breath(self):
        # "It also has 115 officially recognised moons": the voice stops for
        # 0.3 s after "has", with no comma written there.
        topic = {**GRAPE, "beats": [dict(GRAPE["beats"][9])]}
        with tempfile.TemporaryDirectory() as tmp:
            _, _, speaking = voice.build_cast_voiceover(topic, CTS, Path(tmp) / "voice.wav", self.reader)
            audio, _ = sf.read(str(Path(tmp) / "voice.wav"), dtype="float32")
        step, longest, run = SAMPLE_RATE // FPS, 0, 0
        for k, (_, shape) in enumerate(speaking[:len(audio) // step]):
            silent = np.sqrt(np.mean(audio[k * step:(k + 1) * step] ** 2)) < lipsync.QUIET
            run = run + 1 if silent and shape != "shut" else 0
            longest = max(longest, run)
        self.assertLessEqual(longest / FPS, 0.2)


def picture(topic, account, t, mouths):
    """The finished frame at t, drawn the way the video draws it."""
    beats = topic["beats"]
    spans = [(k * 5.0, k * 5.0 + 4.7) for k in range(len(beats))]
    total = 5.0 * len(beats)
    ctx = {**ART[account["slug"]], "mouths": mouths, "end": total}
    surf = skia.Surface(W, H)
    with surf as c:
        render.frame(c, t, beats, render.groups(beats, spans, total), ctx, topic, account, [])
    return surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3].astype(int)


ART = {}


class HeadTracks(unittest.TestCase):
    """A mouth can only stay on a face the maker has followed all the way."""

    def test_a_head_that_turned_away_is_refused(self):
        # Pictures 0, 30, 36 and 56 of a clip whose speaker turned to look
        # aside: the mouth shrank to a dot on her chin.
        self.assertTrue(artwork.lost([[[0.999, 0.001, -1.111], [-0.004, 0.998, 3.766]],
                                      [[0.778, 0.067, 11.0], [0.003, 0.794, 266.114]],
                                      [[-0.035, 0.137, 215.529], [-0.066, 0.087, 1176.804]],
                                      [[-0.062, 0.156, 205.766], [-0.074, 0.075, 1195.374]]]))

    def test_every_speaker_in_the_kept_artwork_was_followed(self):
        checked = 0
        for path in ANIME_ART.rglob("clip.json"):
            for who, head in json.loads(path.read_text(encoding="utf-8"))["heads"].items():
                with self.subTest(clip=path.parent.name, who=who):
                    self.assertFalse(artwork.lost(head["places"]))
                    checked += 1
        self.assertGreaterEqual(checked, 5)     # two people in each room, and one opening shot


class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for topic, account in ((GRAPE, CTS), (CARS, HIT)):
            ART[account["slug"]] = render.context(topic, account)

    @classmethod
    def tearDownClass(cls):
        ART.clear()

    def changed(self, topic, account, t, who):
        """The columns that change when this character says an open sound."""
        frames = lipsync.frames(5.0 * len(topic["beats"]))
        shut = picture(topic, account, t, [("", "shut")] * frames)
        said = picture(topic, account, t, [(who, "open")] * frames)
        return np.nonzero(np.abs(shut - said).max(axis=2) > 24)[1]

    def test_only_the_speakers_face_changes_in_the_room(self):
        for topic, account in ((GRAPE, CTS), (CARS, HIT)):
            left, right = topic["cast"]
            with self.subTest(account=account["slug"]):
                a, b = (self.changed(topic, account, 7.0, who) for who in (left, right))
                self.assertGreater(min(len(a), len(b)), 100)
                self.assertLess(a.max(), W / 2)
                self.assertGreater(b.min(), W / 2)

    def test_the_woman_in_the_opening_shot_speaks_too(self):
        # She is on screen while her voice is heard, before the room appears.
        self.assertGreater(len(self.changed(GRAPE, CTS, 1.0, "earth")), 100)

    def test_the_video_ends_on_its_opening_picture(self):
        # TikTok replays a video at once, so the last frame is the first.
        for topic, account in ((GRAPE, CTS), (CARS, HIT)):
            with self.subTest(account=account["slug"]):
                first, last = (picture(topic, account, t, None) for t in (0.0, 5.0 * len(topic["beats"])))
                room = picture(topic, account, 7.0, None)
                self.assertLess(np.abs(first - last).mean(), 1)
                self.assertGreater(np.abs(first - room).mean(), 20)


if __name__ == "__main__":
    unittest.main()
