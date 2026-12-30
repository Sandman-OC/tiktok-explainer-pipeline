"""The game check: heavy steps wait while the Game mode widget is holding work.

Intent: the PC's owner turns the widget on and off on purpose, and asked that
nothing be held unless the widget says so. So an open game alone holds
nothing, and a missing or unreadable record holds nothing. Scheduled posts go
out on time either way.
"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tiktok import buffer, gamehold

# Records the widget wrote: while it paused one program and slowed another
# (SLOWED keeps only the slowed one), and with a Steam game open but the widget
# holding nothing.
PAUSED = r"""{"helper": 17544, "procs": [
 {"pid": 13228, "birth": 134430941274863286, "paused": false, "eco": [0, 0], "io": 2},
 {"pid": 6292, "birth": 134430941276113616, "paused": true, "eco": [0, 0], "io": 2}],
 "jobs": [
 {"name": "Local\\GameModeTest-7af95d01-group-13228-134430941274863286", "rate": [0, 0]},
 {"name": "Local\\GameModeTest-7af95d01-group-6292-134430941276113616", "rate": [0, 0]}]}"""
SLOWED = r"""{"helper": 17544, "procs": [
 {"pid": 13228, "birth": 134430941274863286, "paused": false, "eco": [0, 0], "io": 2}],
 "jobs": [
 {"name": "Local\\GameModeTest-7af95d01-group-13228-134430941274863286", "rate": [0, 0]}]}"""
GAME_OPEN_NO_HOLD = '{"helper": 20244, "procs": [], "jobs": []}'


class GameCheckTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"APPDATA": str(self.folder)}))
        os.environ.pop("TIKTOK_GAME_HOLD", None)
        self.enterContext(mock.patch("tiktok.gamehold.time.sleep", self.sleep))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.later = []
        self.sleeps = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.record(self.later.pop(0))

    def record(self, text, *later):
        """What the widget's record says now, then after each wait."""
        path = self.folder / "infinitary" / "game-mode" / "journal.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.later += later

    def test_waits_until_the_widget_lets_go(self):
        self.record(PAUSED, SLOWED, GAME_OPEN_NO_HOLD)
        gamehold.wait_while_held("render")
        self.assertEqual(self.sleeps, [15.0, 15.0])

    def test_an_open_game_the_widget_is_not_holding_for_holds_nothing(self):
        self.record(GAME_OPEN_NO_HOLD)
        self.assertEqual(gamehold.wait_while_held("render"), 0.0)
        self.assertEqual(self.sleeps, [])

    def test_a_missing_record_holds_nothing(self):
        self.assertEqual(gamehold.wait_while_held("render"), 0.0)
        self.assertEqual(self.sleeps, [])

    def test_an_unreadable_record_holds_nothing(self):
        for text in (PAUSED[:200], "", "null"):
            with self.subTest(text[:20]):
                self.record(text)
                self.assertEqual(gamehold.wait_while_held("render"), 0.0)
        self.assertEqual(self.sleeps, [])

    def test_off_skips_the_check(self):
        os.environ["TIKTOK_GAME_HOLD"] = "off"
        self.record(PAUSED)
        self.assertEqual(gamehold.wait_while_held("render"), 0.0)
        self.assertEqual(self.sleeps, [])

    def test_verify_waits_before_checking_a_video(self):
        from tiktok import verify
        self.record(PAUSED, GAME_OPEN_NO_HOLD)
        problems = verify.check(self.folder)
        self.assertEqual(self.sleeps, [15.0])
        self.assertIn("video.mp4 missing", problems)

    def test_drawing_a_topic_waits_first(self):
        from tiktok import render
        self.record(PAUSED, GAME_OPEN_NO_HOLD)
        ctx = render.context({"id": "01-sun"}, {"kind": "science"})
        self.assertEqual(self.sleeps, [15.0])
        self.assertEqual(ctx["kind"], "science")

    def test_posting_goes_ahead_while_the_widget_holds(self):
        self.record(PAUSED)
        pack = self.folder / "space" / "upload-pack.json"
        pack.parent.mkdir()
        pack.write_text(json.dumps({"posts": [
            {"topic": "01-sun-volume", "buffer_create_post": {"text": "How big is the Sun?"}}]}),
            encoding="utf-8")
        out = self.folder / "buffer"
        with mock.patch.multiple(buffer, OUT=self.folder, FOLDER=out, LEDGER=out / "ledger.json",
                                 REPORT=out / "report.json"):
            report = buffer.sync(dry_run=True)
        self.assertEqual([p["topic"] for p in report["planned"]], ["01-sun-volume"])
        self.assertEqual(self.sleeps, [])


if __name__ == "__main__":
    unittest.main()
