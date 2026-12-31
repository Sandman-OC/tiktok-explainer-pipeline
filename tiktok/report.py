"""Write the weekly report of the posting test from what sync and stats kept.

    python -m tiktok.report [--out out/buffer/report-<date>.md]

Per video: views at 48 hours, average watched share (Buffer's average time
watched over the video's length), and shares and saves per 1,000 views,
beside the rival medians the growth research measured, and likes per
1,000 views. Per account: followers, the median views at 48 hours of each
posting slot, and per video style the median likes and saves per 1,000
views, the measures the style test is judged on."""
import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone

from .buffer import FOLDER, iso, load_accounts, load_ledger, parse_time
from .stats import readings

# Medians per 1,000 plays across the rival videos read for the growth
# research on 23 Dec 2026: how-it-works rivals for mechanism accounts, space
# rivals for science accounts.
RIVALS = {"mechanism": {"shares": 1.5, "saves": 3.8},
          "science": {"shares": 2.6, "saves": 8.2}}


def video_id(link):
    m = re.search(r"/video/(\d+)", link or "")
    return m.group(1) if m else None


def public_series(row, public):
    """This post's public readings, oldest first: by the video id in Buffer's
    link, or else by the caption the video page shows."""
    vid = video_id(row.get("external_link"))
    caption = (row.get("caption") or "").split("\n\n")[0][:60]
    out = [r for r in public if r.get("kind") == "video" and r["account"] == row["account"]
           and (r["video_id"] == vid if vid else caption and r["desc"].startswith(caption))]
    return sorted(out, key=lambda r: r["at"])


def at_hours(series, posted, hours=48):
    """Plays at `hours` after posting, read straight between the readings on
    either side; None until a reading after that moment exists."""
    target = posted + timedelta(hours=hours)
    before = [r for r in series if parse_time(r["at"]) <= target]
    after = [r for r in series if parse_time(r["at"]) >= target]
    if not after:
        return None
    b = before[-1] if before else {"at": iso(posted), "plays": 0}
    a = after[0]
    tb, ta = parse_time(b["at"]), parse_time(a["at"])
    if ta == tb:
        return a["plays"]
    f = (target - tb) / (ta - tb)
    return round(b["plays"] + f * (a["plays"] - b["plays"]))


def per_thousand(n, views):
    return round(1000 * n / views, 1) if views else None


def video_row(row, public, account):
    series = public_series(row, public)
    latest = series[-1] if series else {}
    posted = parse_time(latest.get("posted") or row.get("sent_at") or row["due_at"])
    buffer_m = (row.get("metrics_history") or [{}])[-1]
    seconds = latest.get("seconds")
    watched = buffer_m.get("averageTimeWatched")
    views = latest.get("plays") or buffer_m.get("views")
    return {
        "account": row["account"], "topic": row["topic"], "slot": row.get("slot_sydney"),
        "status": row.get("status"), "posted": iso(posted) if series or row.get("sent_at") else None,
        "link": row.get("external_link"), "views_48h": at_hours(series, posted) if series else None,
        "views": views, "watched_share": round(watched / seconds, 2) if watched and seconds else None,
        "shares_per_1k": per_thousand(latest.get("shares", buffer_m.get("shares", 0)), views),
        "saves_per_1k": per_thousand(latest.get("saves", 0), views),
        "likes_per_1k": per_thousand(latest.get("likes", buffer_m.get("reactions", 0)), views),
        "style": row.get("style") or "2d", "wildcard": bool(row.get("wildcard")),
        "rival": RIVALS.get(account["kind"], {}), "error": row.get("error"),
        "due_at": row.get("due_at"), "withdraw_reason": row.get("withdraw_reason"),
    }


def median_of(rows, key):
    v = [r[key] for r in rows if r[key] is not None]
    return statistics.median(v) if v else None


def style_line(style, rows):
    cell = lambda x: "n/a" if x is None else str(x)
    return (f"| {style} | {len(rows)} | {cell(median_of(rows, 'likes_per_1k'))} | "
            f"{cell(median_of(rows, 'saves_per_1k'))} | {cell(median_of(rows, 'views_48h'))} |")


def build(now=None):
    now = now or datetime.now(timezone.utc)
    ledger, public = load_ledger(), readings()
    accounts = {a["slug"]: a for a in load_accounts()}
    # A swapped-out post shares its caption with the post that replaced it, so
    # public_series would give it that post's views and count them twice.
    swapped = [r for r in ledger if r.get("replace")]
    rows = [video_row(r, public, accounts[r["account"]]) for r in ledger
            if r["account"] in accounts and not r.get("replace")]
    lines = [f"# Posting test report, {now.date().isoformat()}", ""]
    for slug, a in accounts.items():
        mine = [r for r in rows if r["account"] == slug]
        prof = [r for r in public if r.get("kind") == "profile" and r["account"] == slug]
        followers = prof[-1]["followers"] if prof else None
        sent = [r for r in mine if r["status"] == "sent"]
        failed = [r for r in mine if r["status"] in ("error", "missing")]
        pulled = [r for r in mine if r["status"] == "withdrawn"]
        lines += [f"## {a['brand']} ({a['handle']})", "",
                  f"- Followers: {followers if followers is not None else 'not read'}",
                  f"- Queued {len(mine)}, posted {len(sent)}, failed {len(failed)}, "
                  f"withdrawn {len(pulled)}", ""]
        for r in pulled:
            lines.append(f"- Withdrawn before posting: {r['topic']}, due {r['due_at']}. "
                         f"{r['withdraw_reason']}")
        for r in swapped:
            if r["account"] == slug:
                lines.append(f"- Replaced before posting: {r['topic']}. {r.get('withdraw_reason')}")
        if pulled or any(r["account"] == slug for r in swapped):
            lines.append("")
        for slot in a.get("post_slots_sydney", []):
            v = [r["views_48h"] for r in mine if r["slot"] == slot and r["views_48h"] is not None]
            med = statistics.median(v) if v else None
            lines.append(f"- Slot {slot} Sydney: median views at 48 h "
                         f"{med if med is not None else 'n/a'} over {len(v)} videos")
        styles = list(dict.fromkeys(r["style"] for r in mine))
        if len(styles) > 1:
            lines += ["", "| Style | Videos | Median likes/1k | Median saves/1k | Median views 48 h |",
                      "| --- | --- | --- | --- | --- |"]
            for st in styles:
                lines.append(style_line(st, [r for r in mine if r["style"] == st]))
        rival = RIVALS.get(a["kind"], {})
        lines += ["", f"Rival medians per 1,000 views: {rival.get('shares')} shares, "
                  f"{rival.get('saves')} saves.", "",
                  "| Topic | Style | Slot | Status | Views 48 h | Views | Watched | Likes/1k | Shares/1k | Saves/1k |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in mine:
            cell = lambda x: "" if x is None else str(x)
            status = r["status"] + (f" ({r['error']})" if r["error"] else "")
            topic = f"[{r['topic']}]({r['link']})" if r["link"] else r["topic"]
            lines.append(f"| {topic} | {r['style']} | {cell(r['slot'])} | {status} | "
                         f"{cell(r['views_48h'])} | {cell(r['views'])} | {cell(r['watched_share'])} | "
                         f"{cell(r['likes_per_1k'])} | "
                         f"{cell(r['shares_per_1k'])} | {cell(r['saves_per_1k'])} |")
        lines.append("")
    return "\n".join(lines), rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    text, rows = build()
    path = args.out or FOLDER / f"report-{datetime.now(timezone.utc).date().isoformat()}.md"
    FOLDER.mkdir(parents=True, exist_ok=True)
    open(path, "w", encoding="utf-8").write(text + "\n")
    (FOLDER / "report-rows.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
