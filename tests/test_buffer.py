"""The weekly Buffer round queues 7 videos per account, one a day, and never
more than Buffer's free plan holds (10 scheduled posts per channel); it posts
each to that account's own TikTok channel with the pipeline's caption and AI
flag. Days alternate between 7:30 AM and 7:30 PM Sydney time, and a
sky-event video goes out on its set day. From week 5 the style test
alternates two styles and adds one wild-card post a week, 8 posts in all.
Sources: the 60-day TikTok test's brief, the scheduler comparison behind it,
the growth research's changes for the test, and the owner's choice of the
style test."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from tiktok import buffer
from tiktok.buffer import create_input, match_channels, plan, record_metrics
from tiktok.config import ACCOUNTS


def account(slug):
    return json.loads((ACCOUNTS / slug / "account.json").read_text(encoding="utf-8"))


def packed(n):
    return [{"topic": f"{i:02d}-topic", "buffer_create_post": {
        "channelId": None, "text": f"caption {i}\n\n#space", "schedulingType": "automatic",
        "mode": "addToQueue", "assets": [{"video": {"id": None}}],
        "metadata": {"tiktok": {"isAiGenerated": True}}}} for i in range(1, n + 1)]


# Wednesday 23 December 2026, 4:00 PM in Sydney (AEDT, UTC+11)
NOW = datetime(2026, 12, 23, 5, 0, tzinfo=timezone.utc)


def times(got):
    return [t.isoformat() for _, t, _ in got]


class Plan(unittest.TestCase):
    def setUp(self):
        self.cosmos = account("space")

    def test_a_week_is_seven_posts_one_a_day_alternating_slots(self):
        got = plan(self.cosmos, packed(9), [], NOW)
        self.assertEqual([p["topic"] for p, _, _ in got],
                         ["01-topic", "02-topic", "03-topic", "04-topic", "05-topic",
                          "06-topic", "07-topic"])
        # 23 Dec 7:30 PM Sydney is 08:30 UTC; 24 Dec 7:30 AM is 23 Dec 20:30 UTC.
        self.assertEqual(times(got), [
            "2026-12-23T08:30:00+00:00", "2026-12-23T20:30:00+00:00",
            "2026-12-25T08:30:00+00:00", "2026-12-25T20:30:00+00:00",
            "2026-12-27T08:30:00+00:00", "2026-12-27T20:30:00+00:00",
            "2026-12-29T08:30:00+00:00"])
        self.assertEqual([s for _, _, s in got[:2]], ["19:30", "07:30"])

    def test_next_week_follows_the_last_queued_day_and_skips_queued_topics(self):
        rows = [{"account": "space", "topic": "01-topic", "post_id": "p1",
                 "status": "sent", "due_at": "2026-12-23T08:30:00.000Z"},
                {"account": "space", "topic": "02-topic", "post_id": "p2",
                 "status": "scheduled", "due_at": "2026-12-29T08:30:00.000Z"}]
        got = plan(self.cosmos, packed(4), rows, NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["03-topic", "04-topic"])
        # Sydney 30 Dec 7:30 AM, then 31 Dec 7:30 PM
        self.assertEqual(times(got), ["2026-12-29T20:30:00+00:00", "2026-12-31T08:30:00+00:00"])

    def test_queue_never_holds_more_than_ten_scheduled(self):
        rows = [{"account": "space", "topic": f"old-{i}", "post_id": f"p{i}",
                 "status": "scheduled", "due_at": f"2026-12-{24 + i}T08:30:00.000Z"}
                for i in range(6)]
        self.assertEqual(len(plan(self.cosmos, packed(7), rows, NOW)), 4)

    def test_a_slot_too_close_to_now_moves_to_the_next_day(self):
        late = datetime(2026, 12, 23, 6, 0, tzinfo=timezone.utc)   # 5 PM Sydney
        got = plan(self.cosmos, packed(1), [], late)
        self.assertEqual(times(got), ["2026-12-23T20:30:00+00:00"])

    def test_a_sky_event_video_takes_its_day(self):
        posts = packed(3)
        posts[1]["post_on"] = "2026-12-24"       # the full Moon video
        got = plan(self.cosmos, posts, [], NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["01-topic", "02-topic", "03-topic"])
        posts = packed(3)
        posts[0]["post_on"] = "2026-12-24"
        got = plan(self.cosmos, posts, [], NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["02-topic", "01-topic", "03-topic"])

    def test_a_sky_event_video_after_this_week_waits(self):
        posts = packed(2)
        posts[0]["post_on"] = "2027-01-03"
        got = plan(self.cosmos, posts, [], NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["02-topic"])


class Withdrawn(unittest.TestCase):
    """A withdrawn post's day is refilled by a new topic at its old time, or
    left empty; the withdrawn topic is never queued again. Source: the
    owner's call to pull the clockwork posts from Mechanism Explainer' week 1."""

    def rows(self):
        return [{"account": "mechanisms", "topic": "01-topic", "post_id": "p1",
                 "status": "withdrawn", "due_at": "2026-12-23T20:30:00.000Z",
                 "slot_sydney": "07:30"},
                {"account": "mechanisms", "topic": "02-topic", "post_id": "p2",
                 "status": "scheduled", "due_at": "2026-12-25T08:30:00.000Z",
                 "slot_sydney": "19:30"}]

    def test_a_new_topic_takes_the_withdrawn_day_first(self):
        got = plan(account("mechanisms"), packed(4), self.rows(), NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["03-topic", "04-topic"])
        self.assertEqual(times(got), ["2026-12-23T20:30:00+00:00", "2026-12-25T20:30:00+00:00"])

    def test_the_withdrawn_topic_is_not_queued_again(self):
        self.assertEqual(plan(account("mechanisms"), packed(2), self.rows(), NOW), [])


class Replaced(unittest.TestCase):
    """A queued video found faulty is swapped for its corrected render once:
    the old post is taken back, the topic is queued again on the same day,
    and the next run leaves the corrected post alone. Source: week 2 videos
    queued with labels hidden behind their captions."""

    def withdraw(self, ledger):
        deleted = []

        def graphql(key, query, variables):
            deleted.append(variables["id"])
            return {"deletePost": {"id": variables["id"]}}

        with tempfile.TemporaryDirectory() as tmp:
            listed = Path(tmp) / "withdraw.json"
            listed.write_text(json.dumps([{"account": "mechanisms", "topic": "02-topic",
                                           "post_id": "p2", "reason": "label fault"}]),
                              encoding="utf-8")
            with mock.patch.multiple(buffer, WITHDRAW=listed, FOLDER=Path(tmp),
                                     LEDGER=Path(tmp) / "ledger.json", graphql=graphql):
                buffer.withdraw("key", ledger, NOW, {"errors": []})
        return deleted

    def row(self, post_id):
        return {"account": "mechanisms", "topic": "02-topic", "post_id": post_id,
                "status": "scheduled", "due_at": "2026-12-25T08:30:00.000Z",
                "slot_sydney": "19:30"}

    def test_the_corrected_render_takes_the_same_day(self):
        ledger = [self.row("p2")]
        self.assertEqual(self.withdraw(ledger), ["p2"])
        got = plan(account("mechanisms"), packed(2)[1:], ledger, NOW)
        self.assertEqual([p["topic"] for p, _, _ in got], ["02-topic"])
        self.assertEqual(times(got), ["2026-12-25T08:30:00+00:00"])

    def test_the_next_run_keeps_the_corrected_post(self):
        ledger = [self.row("p2")]
        self.withdraw(ledger)
        ledger.append(self.row("p3"))
        self.assertEqual(self.withdraw(ledger), [])
        self.assertEqual(plan(account("mechanisms"), packed(2)[1:], ledger, NOW), [])


class StyleTest(unittest.TestCase):
    def setUp(self):
        self.ticks = account("mechanisms")

    def styled(self):
        posts = packed(8)
        for p in posts[:4]:
            p["style"] = "3d-studio"
        for p in posts[4:7]:
            p["style"] = "3d-lowpoly"
        posts[7].update(style="wildcard-anime", wildcard=True)
        return posts

    def test_a_style_week_is_seven_alternating_posts_and_one_wild_card(self):
        got = plan(self.ticks, self.styled(), [], NOW)
        self.assertEqual([p["style"] for p, _, _ in got],
                         ["3d-studio", "3d-lowpoly", "3d-studio", "3d-lowpoly", "3d-studio",
                          "3d-lowpoly", "3d-studio", "wildcard-anime"])
        # The middle (4th) day posts at 25 Dec 20:30 UTC; the wild card 12 h later.
        self.assertEqual(got[3][1].isoformat(), "2026-12-25T20:30:00+00:00")
        self.assertEqual((got[7][1].isoformat(), got[7][2]),
                         ("2026-12-26T08:30:00+00:00", "wildcard"))

    def test_the_wild_card_never_overfills_the_free_queue(self):
        rows = [{"account": "mechanisms", "topic": f"old-{i}", "post_id": f"p{i}",
                 "status": "scheduled", "due_at": "2026-12-23T08:30:00.000Z"} for i in range(3)]
        got = plan(self.ticks, self.styled(), rows, NOW)
        self.assertEqual(len(got), 7)
        self.assertNotIn("wildcard-anime", [p["style"] for p, _, _ in got])


class Channels(unittest.TestCase):
    def test_each_account_gets_its_own_tiktok_channel(self):
        accounts = [account("space"), account("mechanisms")]
        channels = [
            {"id": "c-tt", "name": "your.space.handle", "displayName": "Space Explainer", "service": "tiktok"},
            {"id": "c-ig", "name": "your.space.handle", "displayName": "Cosmos", "service": "instagram"},
            {"id": "h-tt", "name": "your.mechanism.handle", "displayName": "Mechanism Explainer", "service": "tiktok"},
        ]
        got = match_channels(accounts, channels)
        self.assertEqual({k: v["id"] for k, v in got.items()},
                         {"space": "c-tt", "mechanisms": "h-tt"})


class CreateInput(unittest.TestCase):
    def test_keeps_caption_and_ai_flag_and_sets_the_time(self):
        post = packed(1)[0]
        due = datetime(2026, 12, 23, 20, 30, tzinfo=timezone.utc)
        inp = create_input(post, "c-tt", "asset-1", due)
        self.assertEqual(inp["text"], "caption 1\n\n#space")
        self.assertIs(inp["metadata"]["tiktok"]["isAiGenerated"], True)
        self.assertEqual((inp["channelId"], inp["mode"], inp["dueAt"]),
                         ("c-tt", "customScheduled", "2026-12-23T20:30:00.000Z"))
        self.assertEqual(inp["assets"], [{"video": {"id": "asset-1"}}])
        self.assertIsNone(post["buffer_create_post"]["channelId"])


class Metrics(unittest.TestCase):
    def test_each_new_buffer_reading_is_kept_once(self):
        row = {}
        node = {"metricsUpdatedAt": "2026-12-25T03:00:00Z",
                "metrics": [{"type": "views", "value": 812.0},
                            {"type": "averageTimeWatched", "value": 21.4}]}
        record_metrics(row, node)
        record_metrics(row, node)
        record_metrics(row, dict(node, metricsUpdatedAt="2026-12-26T03:00:00Z",
                                 metrics=[{"type": "views", "value": 1530.0}]))
        self.assertEqual(row["metrics_history"], [
            {"at": "2026-12-25T03:00:00Z", "views": 812.0, "averageTimeWatched": 21.4},
            {"at": "2026-12-26T03:00:00Z", "views": 1530.0}])


if __name__ == "__main__":
    unittest.main()
