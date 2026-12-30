"""The wild card told as a weather forecast. Asked for on 29 Dec 2026 for the
weeks after the anime wild cards: a playful format led by pictures and
animation instead of characters, with an odd comment allowed at the end, as
long as facts stay checked, drawings agree with them (such as which way things
move) and jokes are never taken for facts."""
import unittest
from unittest import mock

import numpy as np
import skia

from tests.test_layout import load, recorded
from tiktok import cutouts, factcheck, layout, paper, render, rules, scenes_forecast as sf, styles
from tiktok.config import H, W
from tiktok.post import ai_label
from tiktok.preview import fake_timing

SPACE = "space/drafts/space-weather-forecast.json"
FRYER = "mechanisms/drafts/air-fryer-forecast.json"


def scene_of(path, kind, nth=0):
    return [b["visual"] for b in load(path)[0]["beats"] if b["visual"].get("type") == kind][nth]


def pixels(kind, t, dur, spec, rows=slice(0, H), cols=slice(0, W), scenes=sf.SCENES):
    """One picture of a scene as RGB, or only the named part of it."""
    surf = skia.Surface(cols.stop - cols.start, rows.stop - rows.start)
    with surf as c:
        c.translate(-cols.start, -rows.start)
        scenes[kind](c, t, dur, spec, {})
    return surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, :3].astype(int)


def clear_labels(test, path):
    """Labels clear of the captions, the title and each other, at three
    pictures a second on the preview's even timing."""
    topic, account = load(path)
    beats = topic["beats"]
    spans, words, total = fake_timing(beats)
    ctx, timing = render.context(topic, account), render.groups(beats, spans, total)
    chunks = render._chunks(words)
    frames = [recorded(lambda c: render.frame(c, k / 3, beats, timing, ctx, topic, account, chunks))
              for k in range(int(total * 3))]
    title = render.still_layer(topic, account)[1]
    test.assertEqual(layout.problems({"fps": 3, "title": title, "frames": frames}), [])


class Told(unittest.TestCase):
    def setUp(self):
        self.topic, self.account = load(SPACE)

    def test_a_fact_after_a_joke_is_refused(self):
        self.topic["beats"].append(self.topic["beats"][1])
        self.assertEqual(rules.problems(self.topic),
                         ["a fact follows a joke; jokes close the video, so nobody takes one for a fact"])

    def test_a_number_in_a_joke_is_still_checked(self):
        self.topic["claims"], self.topic["min_sources"] = {}, 1
        self.topic["beats"] = [{"text": "Venus lost 37 nil.", "kind": "joke", "visual": {"type": "sport"}}]
        self.assertEqual(factcheck.check(self.topic)["problems"],
                         ["beat 1: number 37 is in no cited quote or derivation"])

    def test_a_forecast_keeps_to_its_own_accounts_scenes(self):
        self.topic["beats"][1]["visual"] = {"type": "chip_dry"}
        self.assertEqual(styles.problems(self.topic, self.account),
                         ["every scene of a \"wildcard-forecast\" topic is one of Space Explainer's forecast scenes"])

    def test_the_ai_label_record_names_the_ai_made_paper(self):
        made = ai_label(self.topic, self.account)["visuals"]["ai_generated_pictures"]
        self.assertEqual(made, ["the cut-paper backgrounds and props, made in ComfyUI with FLUX.2 klein 4B"])


class Drawings(unittest.TestCase):
    """What the pictures show against the figures the topics quote."""

    def test_acid_rain_is_gone_30_of_the_48_km_up_to_the_clouds(self):
        spec, sky = scene_of(SPACE, "venus_rain"), slice(620, 1250)
        wet = np.zeros(630, bool)
        for t in np.arange(0.6, 2.2, 0.2):
            img = pixels("venus_rain", t, 100.0, spec, sky)
            # Green leads red only in the acid.
            wet |= ((img[..., 1] - img[..., 0] > 15) & (img[..., 2] < 90)).any(axis=1)
        lowest = sky.start + np.nonzero(wet)[0].max()
        height_km = 48 * (sf.VENUS_GROUND - lowest) / (sf.VENUS_GROUND - sf.CLOUD_BASE)
        self.assertGreaterEqual(height_km, 29)
        self.assertLess(height_km, 34)

    def test_titans_drops_fall_at_1_6_metres_a_second_to_earths_10(self):
        spec = scene_of(SPACE, "fall_race")

        def speed(x, seconds):
            """How fast one lane's picture moves down, by best match."""
            a, b = (pixels("fall_race", t, 100.0, spec, slice(660, 1150), slice(x - 175, x + 175))
                    for t in (1.0, 1.0 + seconds))
            misses = [np.abs(b[d:300 + d] - a[:300]).mean() for d in range(150)]
            return int(np.argmin(misses)) / seconds
        earth, titan = speed(290, 0.05), speed(690, 0.3)
        self.assertAlmostEqual(earth / titan, 10 / 1.6, delta=0.3)

    def test_neptunes_wind_carries_the_gnome_5_times_as_fast_as_earths(self):
        spec = scene_of(SPACE, "wind_race")

        def gnomes(t):
            """Where the gnome is in each lane, Earth's first."""
            with mock.patch.object(sf, "prop") as prop:
                pixels("wind_race", t, 100.0, spec, slice(0, 1))
            return [call.args[2] for call in prop.call_args_list if call.args[1] == "gnome"]
        earth, neptune = np.subtract(gnomes(1.1), gnomes(1.0))
        self.assertGreater(earth, 0)
        self.assertAlmostEqual(neptune / earth, 2000 / 400, delta=0.01)

    def test_the_glass_flies_sideways(self):
        spec = scene_of(SPACE, "glass_rain")
        # Pale drops only: the sky behind them stands still.
        a, b = (pixels("glass_rain", t, 100.0, spec, slice(620, 900), slice(100, 900)).min(axis=2) > 190
                for t in (1.0, 1.01))
        shared = {(dx, dy): (b[20 + dy:260 + dy, 60 - dx:700 - dx] & a[20:260, 60:700]).sum()
                  for dx in range(-40, 41) for dy in range(-20, 21, 2)}
        dx, dy = max(shared, key=shared.get)
        self.assertGreater(abs(dx), 8)
        self.assertGreater(abs(dx), 5 * abs(dy))

    def test_hot_air_blows_down_through_the_basket_and_back_up_outside_it(self):
        for side in (-1, 1):
            measure = skia.PathMeasure(sf.air_path(side), True)
            inside, outside = [], []
            for d in np.linspace(0, measure.getLength(), 200, endpoint=False):
                at, way = measure.getPosTan(d)
                if sf.BASKET_TOP < at.y() < sf.BASKET_FLOOR - 40:
                    (inside if abs(at.x() - sf.MIDDLE) < sf.BASKET_HALF else outside).append(way.y())
            with self.subTest(side=side):
                self.assertGreater(min(inside), 0.9)
                self.assertLess(max(outside), -0.9)
        # The fan, the heater, the food, then the holes, on the way down.
        self.assertLess(sf.FAN_Y, sf.HEATER_Y)
        self.assertLess(sf.HEATER_Y, sf.BASKET_TOP)

    def test_the_chip_is_past_140_degrees_only_once_it_is_golden(self):
        spec = scene_of(FRYER, "chip_brown")

        def rises(t):
            """Whether the red column reaches past the 140 mark."""
            img = pixels("chip_brown", t, 10.0, spec, slice(740, 1080), slice(800, 801))[:, 0]
            red = np.nonzero((img[:, 0] > 180) & (img[:, 1] < 90))[0].min()
            mark = np.nonzero(img.max(axis=1) < 70)[0]
            return not len(mark) or red < mark.min()
        self.assertEqual([rises(1.0), rises(9.5)], [False, True])


class Labels(unittest.TestCase):
    def test_space_weather(self):
        clear_labels(self, SPACE)

    def test_air_fryer(self):
        clear_labels(self, FRYER)


class CutOut(unittest.TestCase):
    """Props came out with holes and green edges on the first try."""

    def test_a_drawn_prop_put_back_on_its_green_sheet_is_cut_out_whole(self):
        for name in ("gnome", "cow", "chip"):
            prop = paper.picture(name).toarray(colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType)
            solid = prop[..., 3:] / 255.0
            sheet = np.pad(np.where(solid > 0, prop[..., :3] * solid + np.array([60, 200, 50]) * (1 - solid),
                                    [60, 200, 50]), ((30, 30), (30, 30), (0, 0)), mode="edge")
            sheet[:30], sheet[-30:], sheet[:, :30], sheet[:, -30:] = ([60, 200, 50],) * 4
            out = cutouts.cut_out(sheet.round().astype(np.uint8))
            with self.subTest(prop=name):
                kept = (out[..., 3] > 128).sum() / (prop[..., 3] > 128).sum()
                self.assertAlmostEqual(kept, 1, delta=0.02)
                seen = out[out[..., 3] > 128].astype(int)
                self.assertLessEqual((seen[:, 1] - seen[:, [0, 2]].max(axis=1)).max(), 1)


if __name__ == "__main__":
    unittest.main()
