"""The synthesised sound replays without a seam: TikTok loops a video from its
last frame to its first, so the bed's end must run into its start and an
effect cut off by the end must finish at the start."""
import unittest

import numpy as np

from tiktok.config import SAMPLE_RATE
from tiktok.sound import BED_ALONE, BED_UNDER_VOICE, bed, effects_track, mix


class BedSeam(unittest.TestCase):
    def test_last_sample_leads_into_first_like_any_other_step(self):
        for kind in ("science", "mechanism"):
            for seconds in (8.0, 9.37, 59.91):
                with self.subTest(kind=kind, seconds=seconds):
                    b = bed(seconds, kind)
                    steps = np.abs(np.diff(b))
                    seam = abs(b[0] - b[-1])
                    # A seam is a click: a jump far above the bed's own
                    # sample-to-sample movement.
                    self.assertLessEqual(seam, np.percentile(steps, 99.9))


class EffectWrap(unittest.TestCase):
    def test_a_chime_near_the_end_finishes_at_the_start(self):
        n = 8 * SAMPLE_RATE
        track = effects_track(n, [(7.9, "chime")])
        # The chime rings for 1.6 s, so 1.5 s of it lands at the start.
        self.assertGreater(np.max(np.abs(track[: SAMPLE_RATE])), 0.01)
        self.assertEqual(np.max(np.abs(track[2 * SAMPLE_RATE: 7 * SAMPLE_RATE])), 0.0)


class BedLevel(unittest.TestCase):
    def test_bed_sits_lower_under_the_voice_than_alone(self):
        n = 10 * SAMPLE_RATE
        silent = mix(np.zeros(n), "science", [])
        voice = np.zeros(n)
        t = np.arange(n) / SAMPLE_RATE
        voice[: 5 * SAMPLE_RATE] = 0.5 * np.sin(2 * np.pi * 200 * t[: 5 * SAMPLE_RATE])
        spoken = mix(voice, "science", []) - voice
        self.assertAlmostEqual(np.sqrt(np.mean(silent.astype(float) ** 2)), BED_ALONE, places=3)
        under = spoken[SAMPLE_RATE: 4 * SAMPLE_RATE].astype(float)
        self.assertAlmostEqual(np.sqrt(np.mean(under ** 2)), BED_UNDER_VOICE, delta=0.004)


if __name__ == "__main__":
    unittest.main()
