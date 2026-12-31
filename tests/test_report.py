"""The weekly report gives each video's views at 48 hours and its likes,
shares and saves per 1,000 views, and per style the median likes and saves
per 1,000 views the style test is judged on. Sources: the growth research's
changes for the 60-day TikTok test, and the owner's choice of the style
test."""
import unittest
from datetime import datetime, timezone
from unittest import mock

from tiktok import report
from tiktok.report import at_hours, style_line, video_row

POSTED = datetime(2026, 12, 23, 20, 30, tzinfo=timezone.utc)


def reading(at, plays, **kw):
    return {"kind": "video", "account": "mechanisms", "video_id": "7600000000000000001",
            "at": at, "posted": "2026-12-23T20:30:00.000Z", "plays": plays, "desc": "", **kw}


class ViewsAt48Hours(unittest.TestCase):
    def test_read_between_the_readings_either_side(self):
        # 48 h after posting is 25 Dec 20:30; readings at 18:30 and 00:30 bracket it.
        series = [reading("2026-12-25T18:30:00.000Z", 900),
                  reading("2026-12-26T00:30:00.000Z", 1200)]
        self.assertEqual(at_hours(series, POSTED), 1000)

    def test_unknown_until_a_reading_after_48_hours(self):
        self.assertIsNone(at_hours([reading("2026-12-25T18:30:00.000Z", 900)], POSTED))


class VideoRow(unittest.TestCase):
    def test_rates_per_thousand_views_from_the_latest_reading(self):
        row = {"account": "mechanisms", "topic": "04-zipper", "status": "sent",
               "due_at": "2026-12-23T20:30:00.000Z",
               "external_link": "https://www.tiktok.com/@your.mechanism.handle/video/7600000000000000001",
               "metrics_history": [{"at": "2026-12-27T03:00:00Z", "averageTimeWatched": 30.5}]}
        public = [reading("2026-12-27T00:30:00.000Z", 4000, shares=6, saves=22, likes=180,
                          seconds=61)]
        got = video_row(row, public, {"kind": "mechanism"})
        self.assertEqual((got["views"], got["likes_per_1k"], got["shares_per_1k"],
                          got["saves_per_1k"], got["watched_share"]), (4000, 45.0, 1.5, 5.5, 0.5))


class Swapped(unittest.TestCase):
    def test_a_swapped_post_does_not_count_the_corrected_one_again(self):
        # Bug found on 1 Jan 2027: the Venus video was swapped twice before it
        # posted, and all three ledger rows took the live post's views. The
        # second video keeps the median from hiding a repeat. The plays are
        # made up, because this file is published.
        text = "That bright morning star before sunrise is Venus."
        venus = {"account": "space", "topic": "08-venus-morning-star", "slot_sydney": "19:30",
                 "due_at": "2026-12-31T08:30:00.000Z", "caption": text}
        sun = {**venus, "topic": "01-sun-volume", "due_at": "2026-12-25T08:30:00.000Z", "status": "sent",
               "caption": "How many Earths fit inside the Sun?"}
        ledger = [sun, {**venus, "status": "withdrawn", "replace": True, "withdraw_reason": "Labels."},
                  {**venus, "status": "withdrawn", "replace": True, "withdraw_reason": "Narration."},
                  {**venus, "status": "sent"}]
        public = [{"kind": "video", "account": "space", "video_id": vid, "posted": posted,
                   "at": at, "plays": plays, "desc": desc}
                  for vid, posted, at, plays, desc in (
                      ("1", "2026-12-25T08:30:00.000Z", "2026-12-27T08:30:00.000Z", 1200, sun["caption"]),
                      ("2", "2026-12-31T08:30:00.000Z", "2027-01-02T08:30:00.000Z", 300, text))]
        with mock.patch.object(report, "load_ledger", return_value=ledger), \
                mock.patch.object(report, "readings", return_value=public):
            page, rows = report.build(datetime(2027, 1, 2, 9, tzinfo=timezone.utc))
        self.assertEqual([r["topic"] for r in rows], ["01-sun-volume", "08-venus-morning-star"])
        self.assertIn("Slot 19:30 Sydney: median views at 48 h 750.0 over 2 videos", page)
        self.assertIn("- Queued 2, posted 2, failed 0, withdrawn 0", page)


class Styles(unittest.TestCase):
    def test_a_style_line_gives_its_median_likes_and_saves(self):
        rows = [{"likes_per_1k": 40.0, "saves_per_1k": 5.0, "views_48h": 900},
                {"likes_per_1k": 60.0, "saves_per_1k": 9.0, "views_48h": None},
                {"likes_per_1k": 50.0, "saves_per_1k": 7.5, "views_48h": 1100}]
        self.assertEqual(style_line("3d-studio", rows), "| 3d-studio | 3 | 50.0 | 7.5 | 1000.0 |")


if __name__ == "__main__":
    unittest.main()
