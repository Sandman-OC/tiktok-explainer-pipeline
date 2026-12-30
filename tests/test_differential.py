"""The differential topics show one turn in two scenes: a car on a bend, then
the gears inside its axle. The video posted on 29 Dec 2026 showed two: its car
bent right, which makes the left wheel the outer one, then its gears sped up
the right wheel while the planet gear rolled as if the left were faster. Its
car also drove along the road's inner edge, with the inner wheel off the road."""
import json
import unittest

import numpy as np
import skia

from tiktok import scenes_mechanism
from tiktok.config import ACCOUNTS, H, STAGE_BOTTOM, STAGE_TOP, W

BLUE, ORANGE, STEEL, INK = (0x4a, 0xa8, 0xff), (0xff, 0x9f, 0x1c), (0xaa, 0xb8, 0xc6), (0x0b, 0x16, 0x22)
ROAD = (0x2a, 0x3d, 0x52)


def drawn(spec, at):
    """The scene's pixels as RGB, `at` of the way through a 6-second beat."""
    surf = skia.Surface(W, H)
    with surf as c:
        scenes_mechanism.SCENES[spec["type"]](c, 6.0 * at, 6.0, spec, {})
    return surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3]


def spots(img, color):
    """The rows and columns of the pixels in exactly this colour."""
    return np.nonzero((img == color).all(axis=2))


def side(x, other):
    return "right" if x > other else "left"


def driven_bend(spec):
    """The corner scene once the car has left its whole tracks."""
    img = drawn(spec, 1.0)
    img[:STAGE_TOP + 120] = 0            # the labels, in the tracks' colours
    return img


def outer_wheel(spec):
    """The longer wheel track's colour, and its side of the car on the way in,
    where the car still drives straight up the screen."""
    img = driven_bend(spec)
    tracks = {c: spots(img, c) for c in (BLUE, ORANGE)}
    outer, inner = sorted(tracks, key=lambda c: -len(tracks[c][0]))
    entry = {c: xs[ys > ys.max() - 20].mean() for c, (ys, xs) in tracks.items()}
    return outer, side(entry[outer], entry[inner])


def faster_wheel(spec):
    """The longer speed bar's colour, and its side of the axle."""
    row = drawn(spec, 1.0)[STAGE_TOP + 158:STAGE_TOP + 159]
    row[:, W // 2 - 140:W // 2 + 140] = 0     # the racks, in the same two colours
    bars = {c: spots(row, c)[1] for c in (BLUE, ORANGE)}
    faster = max(bars, key=lambda c: len(bars[c]))
    return faster, side(bars[faster].mean(), W / 2)


def rising_side(spec):
    """The side of the planet gear that climbs. Its pointer starts out level,
    pointing right, and is read before it has turned far."""
    img = drawn(spec, 0.25)
    axle = spots(img[:, W // 2 + 140:W // 2 + 145], STEEL)[0].mean()
    middle = int(axle)
    pointer = spots(img[middle - 40:middle + 40, W // 2 + 25:W // 2 + 40], INK)[0].mean() + middle - 40
    return "right" if pointer < axle else "left"


class OneTurn(unittest.TestCase):
    def check(self, path):
        beats = json.loads((ACCOUNTS / path).read_text(encoding="utf-8"))["beats"]
        scenes = [b["visual"] for b in beats]
        bends = [s for s in scenes if s.get("type") == "corner"]
        turns = [s for s in scenes if s.get("type") == "differential" and s["left"] != s["right"]]
        self.assertTrue(bends and turns)
        for bend in bends:
            for turn in turns:
                with self.subTest(turn=turn):
                    outer = outer_wheel(bend)
                    self.assertEqual(faster_wheel(turn), outer)
                    self.assertEqual(rising_side(turn), outer[1])

    def test_the_topic(self):
        self.check("mechanisms/topics/06-differential.json")

    def test_the_anime_draft(self):
        self.check("mechanisms/drafts/differential-anime.json")

    def test_the_comfyui_draft(self):
        self.check("mechanisms/drafts/differential-comfyui.json")


class Road(unittest.TestCase):
    def test_the_car_drives_down_the_middle_of_the_road(self):
        # The scene takes no settings, so this one drawing is the topic's and
        # the draft's.
        img = driven_bend({"type": "corner"})
        margins = []
        # The tracks' round ends reach just past the road's cut end, so stop there.
        for y, row in enumerate(img[:STAGE_BOTTOM - 40]):
            road, inner, outer = (spots(row[None], c)[1] for c in (ROAD, BLUE, ORANGE))
            if len(inner) and len(outer):
                left = inner.min() - road.min(initial=W)
                right = road.max(initial=0) - outer.max()
                self.assertGreater(min(left, right), 0, f"a wheel track is off the road at row {y}")
                margins.append((left, right))
        # The last row is the way in, where the road runs straight up the screen.
        left, right = margins[-1]
        self.assertAlmostEqual(left, right, delta=2)


if __name__ == "__main__":
    unittest.main()
