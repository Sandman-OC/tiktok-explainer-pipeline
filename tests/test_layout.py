"""Diagram labels never sit in the caption line or on top of each other, and
verify catches a video where they do. The week 2 renders showed the
seatbelt's "pendulum" label behind the captions for about 15 s, the lift's
"safety wedges" label running into them, its "+25%" card's line drawn in
black as it faded in, and planet names printed over each other, and verify
passed every one."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import skia
import soundfile as sf

from tiktok import layout, render, scenes_mechanism, scenes_science
from tiktok.config import ACCOUNTS, CAPTION_Y, H, SAMPLE_RATE, W
from tiktok.draw import draw_text, font, label, rgb
from tiktok.preview import fake_timing


def load(path):
    path = ACCOUNTS / path
    account = json.loads((path.parent.parent / "account.json").read_text(encoding="utf-8"))
    return json.loads(path.read_text(encoding="utf-8")), account


def record(frames, title=(), fps=10):
    return {"fps": fps, "title": list(title), "frames": frames}


def caption(words, t=0.5):
    """The burned-in caption for these words, timed to show at t."""
    chunk = [{"w": w, "beat": 0, "start": t - 0.1 + k * 0.05, "end": t + 0.4} for k, w in enumerate(words)]
    return [chunk]


def recorded(draw):
    """The layout notes of what draw(canvas) draws on a blank frame."""
    c = skia.PictureRecorder().beginRecording(skia.Rect(0, 0, W, H))
    with layout.recording() as notes:
        draw(c)
    return notes


class Check(unittest.TestCase):
    def test_a_label_on_the_caption_row_is_named(self):
        # Where the seatbelt's pendulum label sat: beside the caption, on its baseline.
        def draw(c):
            draw_text(c, "pendulum", 820, CAPTION_Y, font("bold", 38), rgb("#ffffff"))
            render.draw_captions(c, caption(["the", "pendulum", "keeps"]), 0.5, "#ff9f1c")
        self.assertEqual(layout.problems(record([recorded(draw)])),
                         ["label 'pendulum' sits in the caption line for 0.1 s from 0.0 s"])

    def test_overlapping_labels_are_named_with_how_long_and_when(self):
        # Venus's and Earth's names a few pixels apart, as the zoom left them.
        apart = recorded(lambda c: (label(c, "Venus", 300, 972, 42), label(c, "Earth", 500, 972, 42)))
        close = recorded(lambda c: (label(c, "Venus", 300, 972, 42), label(c, "Earth", 400, 972, 42)))
        self.assertEqual(layout.problems(record([apart, close, close, close])),
                         ["labels 'Earth' and 'Venus' overlap for 0.3 s from 0.1 s"])

    def test_a_label_on_the_title_is_named(self):
        title = recorded(lambda c: draw_text(c, "SNAPS?", 540, 420, font("black", 84), rgb("#ffffff"),
                                             outline=12, role="title"))
        frame = recorded(lambda c: label(c, "falling faster", 540, 430, 48))
        self.assertEqual(layout.problems(record([frame], title)),
                         ["label 'falling faster' runs into the title text 'SNAPS?' for 0.1 s from 0.0 s"])

    def test_labels_crossfading_in_one_place_are_not_a_fault(self):
        # A beat change: the outgoing "ratchet" label under the incoming "pawl".
        frames = []
        for a in (0.2, 0.5, 0.8):
            def draw(c, a=a):
                with layout.faded(1 - a):
                    label(c, "ratchet", 600, 1000, 38)
                with layout.faded(a):
                    label(c, "pawl", 610, 1000, 38)
            frames.append(recorded(draw))
        self.assertEqual(layout.problems(record(frames)), [])

    def test_a_render_without_a_layout_record_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(layout.check(Path(tmp)),
                             ["layout.json missing, so its labels cannot be checked; render it again"])


class Labels(unittest.TestCase):
    def test_a_label_placed_in_the_caption_line_is_raised_above_it(self):
        def draw(c):
            label(c, "safety wedges", 210, CAPTION_Y, 36)
            render.draw_captions(c, caption(["stopping", "the", "car"]), 0.5, "#ff9f1c")
        self.assertEqual(layout.problems(record([recorded(draw)])), [])

    def test_a_fading_line_draws_nothing_before_its_letters_show(self):
        # The lift's "+25%" card: its line starts fading in 0.4 s into the beat.
        topic, _ = load("mechanisms/topics/13-lift-safety-brake.json")
        spec = topic["beats"][2]["visual"]

        def frame(draw_card):
            surf = skia.Surface(W, H)
            with surf as c:
                scenes_mechanism.background(c, 0.0)
                if draw_card:
                    scenes_mechanism.stat(c, 0.3, 6.0, spec, {})
            return surf.makeImageSnapshot().toarray()

        line = slice(int(scenes_mechanism.MID_Y) + 90, int(scenes_mechanism.MID_Y) + 220)
        diff = np.abs(frame(True)[line].astype(int) - frame(False)[line].astype(int))
        self.assertEqual(int(diff.max()), 0)

    def test_a_crowded_planet_name_never_moves_onto_another_planet(self):
        # The end of the planets-by-size zoom: Saturn's name takes the spot
        # under Uranus, and the spot above Uranus lies on Saturn's rings.
        topic, _ = load("space/topics/10-planets-by-size.json")
        spec = topic["beats"][7]["visual"]
        notes = recorded(lambda c: scenes_science.compare(c, 10.0, 10.0, spec, {}))
        self.assertEqual(sorted(n[1] for n in notes if n[0] == "label" and n[6] > layout.VISIBLE),
                         ["Jupiter", "Saturn"])


class Topics(unittest.TestCase):
    """Every topic a fault was found in, drawn three times a second on the
    preview's even timing, captions included: the three week 2 videos the
    faults were first seen in, then those that drawing every topic showed,
    Venus's angle printed over its name and three topics whose top labels
    ran into the hook title."""

    def check(self, path):
        topic, account = load(path)
        beats = topic["beats"]
        spans, words, total = fake_timing(beats)
        ctx = render.context(topic, account)
        timing = render.groups(beats, spans, total)
        chunks = render._chunks(words)
        frames = []
        arr, surf = render._surface()
        with surf as c:
            for k in range(int(total * 3)):
                with layout.recording() as notes:
                    render.frame(c, k / 3, beats, timing, ctx, topic, account, chunks)
                frames.append(notes)
        self.assertEqual(layout.problems(record(frames, render.still_layer(topic, account)[1], 3)), [])

    def test_seatbelt_lock(self):
        self.check("mechanisms/topics/10-seatbelt-lock.json")

    def test_lift_safety_brake(self):
        self.check("mechanisms/topics/13-lift-safety-brake.json")

    def test_planets_by_size(self):
        self.check("space/topics/10-planets-by-size.json")

    def test_venus_morning_star(self):
        self.check("space/topics/08-venus-morning-star.json")

    def test_bike_freewheel(self):
        self.check("mechanisms/topics/03-bike-freewheel.json")

    def test_four_stroke_engine(self):
        # Its hook needed three lines at full size, down over the stroke names.
        self.check("mechanisms/topics/05-four-stroke-engine.json")

    def test_pin_tumbler_lock(self):
        self.check("mechanisms/topics/07-pin-tumbler-lock.json")


class Render(unittest.TestCase):
    def test_a_render_writes_the_layout_record_verify_reads(self):
        topic, account = load("mechanisms/drafts/hammer-drill-loop.json")
        total = float(topic["seconds"])
        with tempfile.TemporaryDirectory() as tmp:
            wav, video = Path(tmp) / "a.wav", Path(tmp) / "video.mp4"
            sf.write(str(wav), np.zeros(int(total * SAMPLE_RATE), np.float32), SAMPLE_RATE)
            frames = render.render_video(video, wav, total, topic["beats"], [(0.0, total)], [],
                                         render.context(topic, account), topic, account)
            saved = json.loads((Path(tmp) / "layout.json").read_text(encoding="utf-8"))
            self.assertEqual(len(saved["frames"]), frames)
            self.assertIn(topic["hook"].upper(), " ".join(n[1] for n in saved["title"]))
            self.assertEqual(layout.check(Path(tmp)), [])


if __name__ == "__main__":
    unittest.main()
