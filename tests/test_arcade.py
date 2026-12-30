"""The wild card played as an 8-bit arcade game. Asked for on 29 Dec 2026: keep
trying playful formats led by pictures and animation, with facts checked and
drawings that agree with them, such as which way parts turn."""
import math
import unittest

import numpy as np

from tests.test_forecast import clear_labels, pixels
from tests.test_layout import load
from tiktok import factcheck, imagery, scenes_arcade as sa, styles
from tiktok.pixels import COLS, PX

JUMP = "space/drafts/planet-jump-arcade.json"
COIN = "mechanisms/drafts/coin-check-arcade.json"
ORANGE = (255, 138, 43)


def rows(first, last):
    return slice(first * PX, last * PX)


def picture(kind, t, dur, spec, up, across):
    """Part of a scene with one pixel to each of the game's dots."""
    img = pixels(kind, t, dur, {"place": "", "line": "", "value": "", **spec}, up, across, sa.SCENES)
    return img[PX // 2::PX, PX // 2::PX]


def is_color(img, rgb):
    return (np.abs(img - np.array(rgb)).max(axis=2) < 6)


class Jumps(unittest.TestCase):
    """The player's boots, followed through the pictures 20 times a second."""

    @classmethod
    def setUpClass(cls):
        cls.jumps = {}
        for world, seconds in (("earth", 1.3), ("moon", 5), ("jupiter", 0.9), ("pluto", 12), ("comet", 12)):
            heights = []
            for t in np.arange(0, seconds, 0.05):
                img = picture("arcade_level", t, 100.0, {"world": world}, rows(101, sa.GROUND), rows(78, 89))
                boots = np.nonzero(is_color(img, ORANGE).sum(axis=1) >= 6)[0]
                heights.append(sa.GROUND - 101 - 1 - boots.max() if len(boots) else math.inf)
            cls.jumps[world] = np.array(heights)

    def test_each_worlds_jump_is_as_high_as_its_quoted_figure(self):
        # Metres quoted by the topic's sources; Pluto's is "more than 9".
        dots_per_metre = self.jumps["moon"].max() / 3.6
        for world, metres in (("earth", 0.6), ("jupiter", 0.24)):
            with self.subTest(world=world):
                self.assertAlmostEqual(self.jumps[world].max() / dots_per_metre, metres, delta=0.12)
        self.assertGreater(self.jumps["pluto"].max() / dots_per_metre, 9)
        self.assertLess(self.jumps["pluto"].max() / dots_per_metre, 10)

    def test_each_jump_lasts_as_long_as_the_narration_says(self):
        for world, seconds in (("moon", 4.2), ("pluto", 11.0)):
            with self.subTest(world=world):
                self.assertAlmostEqual((self.jumps[world] > 0).sum() * 0.05, seconds, delta=0.35)

    def test_nobody_comes_back_down_to_the_comet(self):
        up = self.jumps["comet"]
        self.assertEqual(up[0], 0)
        self.assertTrue(np.isinf(up[-100:]).all())
        self.assertTrue((up[1:] >= up[:-1]).all())


class Coin(unittest.TestCase):
    def test_the_coin_turns_the_way_it_rolls_without_slipping(self):
        def bar(t):
            """The coin's column, and the angle of the bar across it, clockwise."""
            img = picture("arcade_beams", t, 10.0, {}, rows(140, 192), rows(72, 103))
            ys, xs = np.nonzero(is_color(img, ORANGE) | is_color(img, (255, 210, 63)))
            x, y = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
            ys, xs = np.nonzero(is_color(img, ORANGE))
            inner = np.hypot(xs - x, ys - y) < sa.RADIUS - 3
            dx, dy = xs[inner] - x, ys[inner] - y
            return x, 0.5 * math.atan2(2 * (dx * dy).mean(), (dx * dx - dy * dy).mean())
        # Between the beams, whose lamps share the coin's colours.
        (x0, a0), (x1, a1) = bar(4.72), bar(4.95)
        turned = (a1 - a0 + math.pi / 2) % math.pi - math.pi / 2
        self.assertGreater(x1 - x0, 3)
        self.assertAlmostEqual(turned, (x1 - x0) / 11.5, delta=0.12)

    def test_a_beam_is_dark_for_exactly_the_coins_width(self):
        beam = sa.BEAM_X[0]
        dark = []
        for x in range(40, 95):
            t = (x + 14) / (COLS + 28) * 10.0
            lamp = picture("arcade_beams", t, 10.0, {}, rows(178, 188), rows(beam - 4, beam + 5))
            dark.append(not is_color(lamp, (255, 210, 63)).any())
        self.assertEqual(sum(dark), 2 * sa.RADIUS + 1)

    def test_the_washer_ends_in_the_tray_and_not_past_the_gate(self):
        img = picture("arcade_reject", 9.9, 10.0, {}, rows(135, 206), rows(0, COLS))
        ys, xs = np.nonzero(is_color(img, (0xb9, 0xc0, 0xcf)))
        self.assertGreater(ys.min() + 135, sa.track(sa.GATE))
        self.assertLess(abs(xs.mean() - sa.GATE), 3)


class Told(unittest.TestCase):
    def test_a_game_drawn_in_code_credits_no_photographs(self):
        topic, account = load(JUMP)
        self.assertEqual(imagery.credit(topic, account), "")

    def test_another_styles_topic_cannot_borrow_a_level(self):
        topic, account = load("mechanisms/drafts/air-fryer-forecast.json")
        topic["beats"][1]["visual"] = {"type": "arcade_boss"}
        self.assertIn("a \"wildcard-forecast\" topic has no arcade scenes; give it the wildcard-arcade style",
                      styles.problems(topic, account))

    def test_a_number_on_the_level_sign_is_checked(self):
        topic, _ = load(JUMP)
        topic["beats"][1]["visual"]["line"] = "WORLD RECORD 77 M"
        self.assertEqual(factcheck.check(topic)["problems"],
                         ["beat 2: number 77 is in no cited quote or derivation"])


class Labels(unittest.TestCase):
    """Lettering clear of the captions, the title and each other."""

    def test_planet_jump(self):
        clear_labels(self, JUMP)

    def test_coin_check(self):
        clear_labels(self, COIN)


if __name__ == "__main__":
    unittest.main()
