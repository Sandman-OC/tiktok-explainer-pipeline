"""The wild card told as a hushed wildlife film. Asked for on 29 Dec 2026: keep
trying playful formats led by pictures and animation, with facts checked and
drawings that agree with them, such as which way things point and move."""
import importlib.util
import math
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from tests.test_forecast import clear_labels, pixels
from tests.test_layout import load
from tiktok import cutouts, scenes_documentary as sd
from tiktok.post import ai_label

COMET = "space/drafts/comet-documentary.json"
VACUUM = "mechanisms/drafts/robot-vacuum-documentary.json"
WORDS = {"place": "", "line": "", "labels": ["", ""]}


def picture(kind, t, dur, rows, cols):
    return pixels(kind, t, dur, WORDS, slice(*rows), slice(*cols), sd.SCENES)


def near(img, rgb, by=12):
    return (np.abs(img - np.array(rgb)).max(axis=2) <= by)


class Comet(unittest.TestCase):
    """The tails drawn on one trip round the Sun, as lines of points."""

    @classmethod
    def setUpClass(cls):
        cls.trip = []
        for t in np.linspace(0, 10, 41):
            with mock.patch.object(sd, "wool") as wool, mock.patch.object(sd, "prop") as prop:
                picture("doc_orbit", t, 10.0, (0, 1), (0, 1))
            dust, gas = (np.array(call.args[1]) for call in wool.call_args_list)
            at = {call.args[1]: np.array(call.args[2:4]) for call in prop.call_args_list}
            cls.trip.append((at["comet"] - at["woolly-sun"], dust - at["comet"], gas - at["comet"]))

    def off_from_anti_sun(self, comet, tail):
        cos = np.dot(comet, tail[-1]) / np.linalg.norm(comet) / np.linalg.norm(tail[-1])
        return math.degrees(math.acos(min(1, cos)))

    def test_the_gas_tail_points_straight_away_from_the_sun(self):
        self.assertLess(max(self.off_from_anti_sun(comet, gas) for comet, _, gas in self.trip), 0.5)

    def test_the_dust_tail_curves_but_still_points_away(self):
        off = [self.off_from_anti_sun(comet, dust) for comet, dust, _ in self.trip]
        self.assertGreater(min(off), 10)
        self.assertLess(max(off), 45)

    def test_both_tails_are_longest_closest_to_the_sun(self):
        by_distance = sorted(self.trip, key=lambda step: np.linalg.norm(step[0]))
        for which in (1, 2):
            lengths = [round(np.linalg.norm(step[which][-1]), 3) for step in by_distance]
            self.assertEqual(lengths, sorted(lengths, reverse=True))
            self.assertGreater(lengths[0], 2 * lengths[-1])

    def test_it_leaves_tail_first(self):
        places = [step[0] for step in self.trip]
        # The last quarter of the trip, on the way out.
        for k in range(31, 40):
            self.assertGreater(np.dot(places[k + 1] - places[k], self.trip[k][2][-1]), 0)


class Vacuum(unittest.TestCase):
    def test_the_far_walls_flash_takes_longer_in_step_with_its_distance(self):
        def home_after(x):
            """When the bar starting at column x turns from red to yellow."""
            for t in np.arange(0.1, 3.3, 0.02):
                if near(picture("doc_echo", t, 9.0, (1140, 1141), (x + 5, x + 6)), (255, 211, 92)).all():
                    return t
        self.assertAlmostEqual(home_after(480) / home_after(130), 400 / 150, delta=0.06)

    def test_every_dot_on_the_map_is_on_a_wall_or_the_front_of_furniture(self):
        img = picture("doc_map", 7.0, 7.0, (640, 1250), (100, 880))
        ys, xs = np.nonzero(near(img, (0x8f, 0xf0, 0xd2), 3))
        self.assertGreater(len(xs), 5000)
        edges = np.full(len(xs), np.inf)
        for r in (sd.ROOM, *sd.FURNITURE):
            x, y = xs + 100, ys + 640
            dx, dy = np.maximum(r.left() - x, x - r.right()), np.maximum(r.top() - y, y - r.bottom())
            outside = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))
            edges = np.minimum(edges, np.where(np.maximum(dx, dy) > 0, outside, -np.maximum(dx, dy)))
        # A dot is 6.5 pixels in radius.
        self.assertLess(edges.max(), 8)

    def test_rows_clean_the_floor_and_the_same_drive_at_random_misses_bits(self):
        def cleaned(x0):
            img = picture("doc_paths", 9.0, 9.0, (730, 1190), (x0 + 10, x0 + 380))
            return near(img, (0xe9, 0xc7, 0x9c)).mean()
        rows, random = cleaned(490), cleaned(60)
        # The vacuum itself covers up to 4% of either floor.
        self.assertGreater(rows, 0.95)
        self.assertLess(random, 0.8)

    def test_it_stops_when_the_floor_ends_and_backs_away(self):
        steps = []
        for t in np.linspace(0, 9, 91):
            with mock.patch.object(sd, "prop") as prop:
                img = picture("doc_cliff", t, 9.0, (sd.FLOOR_Y + 30, sd.FLOOR_Y + 31), (sd.EDGE, sd.EDGE + 60))
            # Yellow below the landing: the beam that found no floor.
            steps.append((prop.call_args.args[2], near(img, (255, 211, 92), 30).any()))
        middle, lost = np.array(steps).T
        self.assertTrue(lost.any())
        self.assertLess(middle.max(), sd.EDGE - 100)
        first, last = np.nonzero(lost)[0][[0, -1]]
        self.assertGreater(middle[first - 5], middle[0])
        self.assertLess(middle[-1], middle[last] - 200)


class Told(unittest.TestCase):
    def test_the_ai_label_record_names_the_ai_made_felt(self):
        made = ai_label(*load(COMET))["visuals"]["ai_generated_pictures"]
        self.assertEqual(made, ["the felt backgrounds and props, made in ComfyUI with FLUX.2 klein 4B"])


@unittest.skipUnless(importlib.util.find_spec("cv2"), "cutting art out needs requirements-art.txt")
class CutOut(unittest.TestCase):
    def test_a_white_felt_ball_keeps_its_green_lit_underside(self):
        import cv2
        # ComfyUI's own picture, which lost its underside on the first try.
        picture = cv2.imread(str(Path(__file__).parent / "pictures" / "snowball-on-green.jpg"))
        out = cutouts.cut_out_wool(picture)
        # The ball spans columns 273 to 752 and rows 252 to 745, read off the picture.
        ball = math.pi / 4 * (752 - 273) * (745 - 252)
        self.assertAlmostEqual((out[..., 3] > 128).sum() / ball, 0.95, delta=0.04)


class Labels(unittest.TestCase):
    """Words clear of the captions, the title and each other."""

    def test_comet(self):
        clear_labels(self, COMET)

    def test_robot_vacuum(self):
        clear_labels(self, VACUUM)


if __name__ == "__main__":
    unittest.main()
