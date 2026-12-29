"""Queue finished videos on Buffer and check what it posted.

    python -m tiktok.buffer sync [--dry-run]

One command does the whole weekly round, so the same run can be repeated:

1. Find each account's TikTok channel on Buffer by its handle.
2. Read back every post this pipeline queued and record whether it posted.
   Keep each new reading of Buffer's metrics for the post (views, average
   time watched, shares, comments, reactions).
3. Upload each verified video not yet queued and schedule it, one a day per
   account after the last one queued, alternating day by day between the
   account's `post_slots_sydney` times.

The API key comes from the BUFFER_API_KEY environment variable. It is given
to curl on its standard input, never on a command line, and never written to
a file. Everything the run learns goes to out/buffer/: `ledger.json`, one row
per queued video, and `report.json`, the last run's outcome. `--dry-run`
needs no key: it plans the schedule from the upload packs and changes nothing.
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile
import traceback
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from .config import ACCOUNTS, OUT

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com/uploads"
FOLDER = OUT / "buffer"
LEDGER = FOLDER / "ledger.json"
REPORT = FOLDER / "report.json"

# Buffer's free plan holds at most 10 scheduled posts per channel at a time.
QUEUE_CAP = 10
PER_RUN = 7             # one week of daily posts
WILDCARDS_PER_RUN = 1   # the style test's weekly extra post, on top of PER_RUN
WILDCARD_GAP = timedelta(hours=12)
# A post due sooner than this may not finish uploading on TikTok's side in
# time, so the first new slot is at least this far ahead.
LEAD = timedelta(hours=3)

FINAL = {"sent", "error", "withdrawn"}
WITHDRAW = FOLDER / "withdraw.json"

CHANNELS_QUERY = """
query Channels($org: OrganizationId!) {
  channels(input: {organizationId: $org}) {
    id name displayName service isDisconnected isQueuePaused
  }
}"""

POSTS_QUERY = """
query Posts($org: OrganizationId!, $channels: [ChannelId!], $after: String) {
  posts(first: 50, after: $after, input: {organizationId: $org,
        filter: {channelIds: $channels,
                 status: [draft, error, needs_approval, scheduled, sending, sent]}}) {
    edges { node { id status dueAt sentAt externalLink error { message }
                   metrics { type value } metricsUpdatedAt } }
    pageInfo { hasNextPage endCursor }
  }
}"""

DELETE_POST = """
mutation Delete($id: PostId!) {
  deletePost(input: {id: $id}) {
    ... on DeletePostSuccess { id }
    ... on MutationError { message }
  }
}"""

CREATE_POST = """
mutation Create($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id status dueAt } }
    ... on MutationError { message }
  }
}"""


class BufferError(RuntimeError):
    pass


# ---------- HTTP through curl (see net.py for why not Python's TLS) ----------

def _curl(args, key, body_path=None):
    """Run curl with the Authorization header fed through a config on stdin.
    Returns (status code, body text)."""
    config = f'header = "Authorization: Bearer {key}"\n'
    cmd = ["curl", "-sS", "--max-time", "600", "-K", "-", "-w", "\n%{http_code}", *args]
    if body_path:
        cmd += ["--data-binary", f"@{body_path}"]
    proc = subprocess.run(cmd, input=config.encode(), capture_output=True, check=False)
    if proc.returncode != 0:
        raise BufferError(f"curl failed: {proc.stderr.decode(errors='replace').strip()}")
    text, _, code = proc.stdout.decode("utf-8", errors="replace").rpartition("\n")
    return int(code or 0), text


def graphql(key, query, variables):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"query": query, "variables": variables}, f)
    try:
        code, text = _curl(["-X", "POST", "-H", "Content-Type: application/json", API],
                           key, f.name)
    finally:
        os.unlink(f.name)
    try:
        data = json.loads(text)
    except ValueError:
        raise BufferError(f"HTTP {code}: {text[:300]}")
    if data.get("errors"):
        raise BufferError("; ".join(e.get("message", "?") for e in data["errors"]))
    if code != 200:
        raise BufferError(f"HTTP {code}")
    return data["data"]


def upload(key, org, video: Path):
    """Single-request tus upload, which Buffer accepts for files up to 100 MB.
    The 201 answer is the asset itself, already ready to attach."""
    size = video.stat().st_size
    if size >= 100 * 1024 * 1024:
        raise BufferError(f"{video} is {size} bytes; single uploads stop at 100 MB")
    b64 = lambda s: base64.b64encode(s.encode()).decode()
    meta = f"filename {b64(video.name)},organizationId {b64(org)}"
    code, text = _curl(["-X", "POST", "-H", "Tus-Resumable: 1.0.0",
                        "-H", "Content-Type: application/offset+octet-stream",
                        "-H", f"Upload-Length: {size}", "-H", f"Upload-Metadata: {meta}",
                        UPLOADS], key, str(video))
    if code not in (200, 201):
        raise BufferError(f"upload of {video.name}: HTTP {code}: {text[:300]}")
    asset = json.loads(text)
    if asset.get("status") not in (None, "ready"):
        raise BufferError(f"upload of {video.name}: asset status {asset.get('status')}")
    return asset["id"]


# ---------- planning (no network) ----------

def handle_name(handle):
    return handle.lstrip("@").lower()


def match_channels(accounts, channels):
    """Each account's TikTok channel, matched on the handle Buffer shows."""
    found = {}
    for a in accounts:
        want = handle_name(a["handle"])
        for c in channels:
            names = {handle_name(c.get("name") or ""), handle_name(c.get("displayName") or "")}
            if str(c.get("service", "")).lower() == "tiktok" and want in names:
                found[a["slug"]] = c
    return found


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _first_sunday(year, month):
    d = date(year, month, 1)
    return d + timedelta(days=(6 - d.weekday()) % 7)


def sydney_offset(t):
    """Sydney's UTC offset at UTC time `t`. Daylight time (UTC+11) runs from
    the first Sunday of October to the first Sunday of April; both changes
    happen at 16:00 UTC the Saturday before. Windows Python has no tz
    database without the tzdata package, which this stdlib-only module
    avoids."""
    t = t.astimezone(timezone.utc)
    ends = datetime.combine(_first_sunday(t.year, 4), time(16), timezone.utc) - timedelta(days=1)
    starts = datetime.combine(_first_sunday(t.year, 10), time(16), timezone.utc) - timedelta(days=1)
    return timedelta(hours=10 if ends <= t < starts else 11)


def sydney_date(t):
    return (t.astimezone(timezone.utc) + sydney_offset(t)).date()


def at_sydney(d, hhmm):
    hh, mm = (int(x) for x in hhmm.split(":"))
    naive = datetime.combine(d, time(hh, mm), timezone.utc)
    return naive - sydney_offset(naive - timedelta(hours=11))


def slot_for(account, d):
    """The posting test alternates the account's Sydney times day by day, so
    each weekday gets every slot over a fortnight."""
    times = account["post_slots_sydney"]
    return times[d.toordinal() % len(times)]


def days(account, rows, now, count):
    """The next `count` posting days for one account as (Sydney date, slot,
    UTC time), each at least LEAD from now: first the days of withdrawn
    posts that no other post has taken, at their old time, then one a day
    after the last day queued."""
    live = [r for r in rows if r.get("due_at") and r.get("status") != "withdrawn"
            and not r.get("wildcard")]
    queued = {sydney_date(parse_time(r["due_at"])) for r in live}
    out = []
    for r in sorted(rows, key=lambda r: r.get("due_at") or ""):
        if r.get("status") != "withdrawn" or r.get("wildcard") or len(out) >= count:
            continue
        t = parse_time(r["due_at"])
        d = sydney_date(t)
        if d not in queued and t >= now + LEAD and d not in [o[0] for o in out]:
            out.append((d, r.get("slot_sydney") or slot_for(account, d), t))
    d = max([sydney_date(now)] + [q + timedelta(days=1) for q in queued])
    while len(out) < count:
        slot = slot_for(account, d)
        t = at_sydney(d, slot)
        if t >= now + LEAD:
            out.append((d, slot, t))
        d += timedelta(days=1)
    return out


def pending(rows):
    return [r for r in rows if r.get("post_id") and r.get("status") not in FINAL]


def interleave(posts):
    """Alternate the styles of a style test day by day, so each style gets
    every weekday and slot over the test; one style keeps pack order."""
    groups = {}
    for p in posts:
        groups.setdefault(p.get("style") or "2d", []).append(p)
    out = []
    while any(groups.values()):
        for g in groups.values():
            if g:
                out.append(g.pop(0))
    return out


def plan(account, packed, rows, now):
    """Which packed posts to queue now, and when: topics not yet in the
    ledger, at most PER_RUN, and no more than the free plan's queue holds.
    A post with a `post_on` Sydney date, such as a sky-event video, takes
    that day if it falls in this run's days and waits for a later run if it
    falls after them; the rest fill the other days in pack order, styles
    alternating.

    A `wildcard` post is the style test's weekly extra, so it takes no day
    of its own: it goes WILDCARD_GAP after the middle day's post."""
    done = {r["topic"] for r in rows if r.get("post_id") and not r.get("replace")}
    todo = [p for p in packed if p["topic"] not in done]
    wild = [p for p in todo if p.get("wildcard")]
    todo = [p for p in todo if not p.get("wildcard")]
    room = max(0, QUEUE_CAP - len(pending(rows)))
    window = days(account, rows, now, min(PER_RUN, room))
    if not window:
        return []
    first, last = window[0][0], window[-1][0]
    fixed, free = {}, []
    for p in todo:
        on = date.fromisoformat(p["post_on"]) if p.get("post_on") else None
        if on and first <= on <= last and on not in fixed:
            fixed[on] = p
        elif on and on > last:
            continue
        else:
            free.append(p)
    free = interleave(free)
    out = []
    for d, slot, t in window:
        p = fixed.get(d) or (free.pop(0) if free else None)
        if p is None:
            continue
        out.append((p, t, slot))
    room -= len(out)
    if out and wild and room > 0:
        _, t, _ = out[len(out) // 2]
        for p in wild[:min(WILDCARDS_PER_RUN, room)]:
            out.append((p, t + WILDCARD_GAP, "wildcard"))
    return out


def create_input(post, channel_id, asset_id, due):
    """The pack's createPost input, scheduled for a set time instead of
    Buffer's queue, which this pipeline does not configure."""
    inp = json.loads(json.dumps(post["buffer_create_post"]))
    inp.update({"channelId": channel_id, "mode": "customScheduled", "dueAt": iso(due),
                "needsApproval": False})
    inp["assets"] = [{"video": {"id": asset_id}}]
    return inp


# ---------- the run ----------

def load_accounts():
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(ACCOUNTS.glob("*/account.json"))]


def load_pack(slug):
    path = OUT / slug / "upload-pack.json"
    if not path.exists():
        return []
    posts = json.loads(path.read_text(encoding="utf-8"))["posts"]
    for p in posts:
        topic = ACCOUNTS / slug / "topics" / f"{p['topic']}.json"
        if topic.exists():
            t = json.loads(topic.read_text(encoding="utf-8"))
            p.update({k: t.get(k) for k in ("post_on", "style", "wildcard")})
    return posts


def load_ledger():
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []


def save(path, data):
    FOLDER.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def refresh(key, org, channel_ids, ledger, now):
    """Copy Buffer's current state of every ledger post into the ledger."""
    by_id = {r["post_id"]: r for r in ledger
             if r.get("post_id") and r.get("status") != "withdrawn"}
    seen, after = 0, None
    gone = {r["post_id"]: r for r in ledger if r.get("status") == "withdrawn"}
    while True:
        data = graphql(key, POSTS_QUERY, {"org": org, "channels": channel_ids, "after": after})
        conn = data["posts"]
        for edge in conn["edges"]:
            n = edge["node"]
            if n["id"] in gone and n["status"] != "draft":
                gone[n["id"]]["still_on_buffer"] = n["status"]
            r = by_id.get(n["id"])
            if r is None:
                continue
            seen += 1
            r.update({"status": n["status"], "sent_at": n.get("sentAt"),
                      "external_link": n.get("externalLink"),
                      "error": (n.get("error") or {}).get("message"), "checked_at": iso(now)})
            record_metrics(r, n)
        if not conn["pageInfo"]["hasNextPage"]:
            break
        after = conn["pageInfo"]["endCursor"]
    for r in by_id.values():
        if r.get("checked_at") != iso(now):
            r.update({"status": "missing", "checked_at": iso(now)})
    return seen


def record_metrics(row, node):
    """Keep every new reading of Buffer's metrics. Buffer refreshes them about
    once a day, and the free plan reaches back only 31 days, so the ledger is
    the lasting record."""
    stamp = node.get("metricsUpdatedAt")
    if not node.get("metrics") or not stamp:
        return
    history = row.setdefault("metrics_history", [])
    if history and history[-1]["at"] == stamp:
        return
    history.append({"at": stamp, **{m["type"]: m["value"] for m in node["metrics"]}})


def withdraw(key, ledger, now, report):
    """Take back the posts withdraw.json names, before they post. Each entry
    is {account, topic, reason}; the ledger keeps the row, marked withdrawn
    with the reason, so the topic is never queued again.

    An entry that also names the `post_id` takes back that one post so a
    corrected render of the same topic can be queued. Without the id, the
    next run would take the corrected post back too."""
    if not WITHDRAW.exists():
        return
    for w in json.loads(WITHDRAW.read_text(encoding="utf-8")):
        rows = [r for r in ledger if r["account"] == w["account"] and r["topic"] == w["topic"]
                and r.get("post_id") and w.get("post_id", r["post_id"]) == r["post_id"]]
        for r in rows:
            if r.get("status") == "withdrawn":
                continue
            if r.get("status") in ("sent", "sending"):
                report["errors"].append(f"{w['account']} {w['topic']}: already {r['status']}; "
                                        "not withdrawn")
                continue
            res = graphql(key, DELETE_POST, {"id": r["post_id"]})["deletePost"]
            if "id" not in res:
                report["errors"].append(f"{w['account']} {w['topic']}: {res.get('message')}")
                continue
            r.update({"status": "withdrawn", "withdrawn_at": iso(now),
                      "withdraw_reason": w["reason"], "replace": "post_id" in w})
            report.setdefault("withdrawn", []).append(
                {"account": w["account"], "topic": w["topic"], "due_at": r["due_at"]})
        save(LEDGER, ledger)


def still_listed(ledger):
    return [f"{r['account']} {r['topic']}: withdrawn but Buffer still lists it as "
            f"{r['still_on_buffer']}" for r in ledger if r.get("still_on_buffer")]


def summary(ledger, now):
    out = {}
    for r in ledger:
        s = out.setdefault(r["account"], {"queued": 0, "sent": 0, "error": 0, "scheduled": 0,
                                          "withdrawn": 0, "overdue": 0, "other": 0})
        s["queued"] += 1
        st = r.get("status")
        if st in ("sent", "error", "scheduled", "withdrawn"):
            s[st] += 1
        else:
            s["other"] += 1
        if st not in FINAL and r.get("due_at") and parse_time(r["due_at"]) < now - timedelta(hours=1):
            s["overdue"] += 1
    return out


def sync(dry_run=False, now=None):
    now = now or datetime.now(timezone.utc)
    report = {"ran_at": iso(now), "dry_run": dry_run, "errors": [], "queued": [], "planned": []}
    ledger = load_ledger()
    accounts = load_accounts()
    key = os.environ.get("BUFFER_API_KEY", "").strip()
    if not dry_run and not key:
        raise SystemExit("BUFFER_API_KEY is not set")
    try:
        channels = {}
        org = None
        if not dry_run:
            orgs = graphql(key, "query { account { organizations { id name } } }", {})
            orgs = orgs["account"]["organizations"]
            report["organizations"] = [{"id": o["id"], "name": o["name"]} for o in orgs]
            all_channels = []
            for o in orgs:
                cs = graphql(key, CHANNELS_QUERY, {"org": o["id"]})["channels"]
                all_channels += [dict(c, organizationId=o["id"]) for c in cs]
            report["channels"] = all_channels
            channels = match_channels(accounts, all_channels)
            for a in accounts:
                if a["slug"] not in channels:
                    report["errors"].append(f"{a['handle']}: no TikTok channel with this handle on Buffer")
            orgs_used = {c["organizationId"] for c in channels.values()}
            if len(orgs_used) > 1:
                raise BufferError("the two TikTok channels sit in different Buffer organizations")
            org = next(iter(orgs_used), None)
            if org and ledger:
                report["refreshed"] = refresh(key, org, [c["id"] for c in channels.values()],
                                              ledger, now)
                save(LEDGER, ledger)
                withdraw(key, ledger, now, report)
                report["errors"] += still_listed(ledger)
        for a in accounts:
            rows = [r for r in ledger if r["account"] == a["slug"]]
            ch = channels.get(a["slug"])
            if not dry_run and (ch is None or ch.get("isDisconnected")):
                if ch is not None:
                    report["errors"].append(f"{a['handle']}: the Buffer channel is disconnected")
                continue
            for post, due, slot in plan(a, load_pack(a["slug"]), rows, now):
                entry = {"account": a["slug"], "topic": post["topic"], "due_at": iso(due),
                         "slot_sydney": slot, "caption": post["buffer_create_post"]["text"],
                         "style": post.get("style"), "wildcard": bool(post.get("wildcard"))}
                if dry_run:
                    report["planned"].append(entry)
                    continue
                video = OUT / a["slug"] / post["video"]["file"]
                entry["asset_id"] = upload(key, org, video)
                res = graphql(key, CREATE_POST,
                              {"input": create_input(post, ch["id"], entry["asset_id"], due)})
                res = res["createPost"]
                if "post" not in res:
                    report["errors"].append(f"{a['handle']} {post['topic']}: {res.get('message')}")
                    continue
                entry.update({"post_id": res["post"]["id"], "status": res["post"]["status"],
                              "due_at": res["post"]["dueAt"] or entry["due_at"],
                              "queued_at": iso(now), "ai_flag": post["buffer_create_post"]
                              ["metadata"]["tiktok"]["isAiGenerated"]})
                ledger.append(entry)
                save(LEDGER, ledger)
                report["queued"].append(entry)
    except (BufferError, OSError, KeyError, ValueError) as e:
        report["errors"].append(f"{type(e).__name__}: {e}")
        report["trace"] = traceback.format_exc(limit=3)
    report["summary"] = summary(ledger, now)
    save(REPORT, report)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["sync"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    report = sync(args.dry_run)
    print(json.dumps({k: report[k] for k in ("ran_at", "errors", "summary")}, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
