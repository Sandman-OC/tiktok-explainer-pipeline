"""The game check: heavy steps wait while a game runs and start once it closes.

Intent: rendering, encoding and speech can make a game on the same PC freeze,
and the chosen fix was to hold that work while a Steam game or a full-screen
app runs. The game is made up; the window styles are what Windows reports for
each kind of window.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tiktok import gamehold

GAME = r"C:\Program Files (x86)\Steam\steamapps\common\Example Game\ExampleGame.exe"
# Steam lets a library sit in any folder on any drive.
GAME_ELSEWHERE = GAME.replace(r"C:\Program Files (x86)\Steam", r"E:\Games")
STEAM_CLIENT = r"C:\Program Files (x86)\Steam\steam.exe"
STEAM_HELPER = r"C:\Program Files (x86)\Steam\bin\cef\cef.win64\steamwebhelper.exe"
REDIST = r"C:\Program Files (x86)\Steam\steamapps\common\Steamworks Shared\_CommonRedist\vcredist\2022\VC_redist.x64.exe"

MONITOR = (0, 0, 1920, 1080)
# (window rect, style, class) as GetForegroundWindow gives them on a 1920x1080 monitor
FULL_SCREEN = ((0, 0, 1920, 1080), 2516582408, "TkTopLevel")
MAXIMISED = ((-8, -8, 1928, 1040), 399441928, "TkTopLevel")
DESKTOP = ((0, 0, 1920, 1080), 2516582400, "Progman")
# The same maximised window with the taskbar set to hide: Windows then lets it
# reach the bottom edge too, 8 px past it like the other three.
MAXIMISED_NO_TASKBAR = ((-8, -8, 1928, 1088), 399441928, "TkTopLevel")


class SteamGameTest(unittest.TestCase):
    def test_a_program_in_a_steam_library_is_a_game(self):
        self.assertEqual(gamehold.steam_game(GAME), "Example Game")
        self.assertEqual(gamehold.steam_game(GAME_ELSEWHERE), "Example Game")

    def test_the_steam_client_alone_is_not_a_game(self):
        self.assertIsNone(gamehold.steam_game(STEAM_CLIENT))
        self.assertIsNone(gamehold.steam_game(STEAM_HELPER))

    def test_a_steam_redistributable_installer_is_not_a_game(self):
        self.assertIsNone(gamehold.steam_game(REDIST))


class FullScreenTest(unittest.TestCase):
    def test_a_full_screen_window_covers_its_monitor(self):
        rect, style, cls = FULL_SCREEN
        self.assertTrue(gamehold.covers_monitor(rect, MONITOR, style, cls))

    def test_a_maximised_window_is_not_full_screen(self):
        rect, style, cls = MAXIMISED
        self.assertFalse(gamehold.covers_monitor(rect, MONITOR, style, cls))

    def test_a_maximised_window_over_a_hidden_taskbar_is_not_full_screen(self):
        rect, style, cls = MAXIMISED_NO_TASKBAR
        self.assertFalse(gamehold.covers_monitor(rect, MONITOR, style, cls))

    def test_the_desktop_is_not_full_screen(self):
        rect, style, cls = DESKTOP
        self.assertFalse(gamehold.covers_monitor(rect, MONITOR, style, cls))


class WaitTest(unittest.TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("TIKTOK_GAME_HOLD", None)
        self.sleeps = []
        p = mock.patch("tiktok.gamehold.time.sleep", self.sleeps.append)
        p.start()
        self.addCleanup(p.stop)

    def playing(self, *readings):
        return mock.patch("tiktok.gamehold.game_now", side_effect=list(readings))

    def test_waits_until_the_game_closes(self):
        with self.playing("Steam game Example Game", "Steam game Example Game", None):
            gamehold.wait_while_playing("render")
        self.assertEqual(self.sleeps, [15.0, 15.0])

    def test_starts_at_once_with_no_game(self):
        with self.playing(None):
            self.assertEqual(gamehold.wait_while_playing("render"), 0.0)
        self.assertEqual(self.sleeps, [])

    def test_off_skips_the_check(self):
        os.environ["TIKTOK_GAME_HOLD"] = "off"
        with self.playing("Steam game Example Game", None) as check:
            gamehold.wait_while_playing("render")
        check.assert_not_called()
        self.assertEqual(self.sleeps, [])

    def test_verify_waits_before_checking_a_video(self):
        from tiktok import verify
        with self.playing("Steam game Example Game", None), tempfile.TemporaryDirectory() as d:
            problems = verify.check(Path(d))
        self.assertEqual(self.sleeps, [15.0])
        self.assertIn("video.mp4 missing", problems)

    def test_drawing_a_topic_waits_first(self):
        from tiktok import render
        with self.playing("full-screen window 'Example Game'", None):
            ctx = render.context({"id": "01-sun"}, {"kind": "science"})
        self.assertEqual(self.sleeps, [15.0])
        self.assertEqual(ctx["kind"], "science")


if __name__ == "__main__":
    unittest.main()
