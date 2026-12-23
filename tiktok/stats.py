"""Read each account's public TikTok numbers, signed out, and keep them.

    python -m tiktok.stats [--every-hours 6]

Each round reads the account's public profile embed (followers and its
newest videos), then each of the account's videos seen so far that is under
MAX_AGE old, from its public page: plays, shares, saves, comments, likes and
length. Every reading is appended to out/buffer/public-stats.jsonl, so a
video's views at 48 hours can be read later from the readings either side.
Buffer's own metrics leave out saves and refresh only about once a day,
which is why this reads TikTok directly. It needs no key and no sign-in.
With --every-hours it repeats until stopped."""
import argparse
import json
import re
import sys
import time as clock
from datetime import datetime, timedelta, timezone

from .buffer import FOLDER, iso, load_accounts
from .net import get

STATS = FOLDER / "public-stats.jsonl"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
MAX_AGE = timedelta(days=35)


def script_json(page, script_id):
    m = re.search(rf'<script[^>]*id="{script_id}"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise ValueError(f"no {script_id} block on the page")
    return json.loads(m.group(1))


def parse_profile(page, handle):
    data = script_json(page, "__FRONTITY_CONNECT_STATE__")["source"]["data"]
    user = data[f"/embed/@{handle}"]
    return {"followers": int(user["userInfo"]["followerCount"]),
            "videos": [{"id": v["id"], "desc": v.get("desc", "")} for v in user["videoList"]]}


def parse_video(page):
    item = script_json(page, "__UNIVERSAL_DATA_FOR_REHYDRATION__")[
        "__DEFAULT_SCOPE__"]["webapp.video-detail"]["itemInfo"]["itemStruct"]
    st = item.get("statsV2") or item["stats"]
    n = lambda k: int(st.get(k) or 0)
    return {"posted": iso(datetime.fromtimestamp(int(item["createTime"]), timezone.utc)),
            "desc": item.get("desc", ""), "seconds": int(item["video"]["duration"]),
            "plays": n("playCount"), "shares": n("shareCount"), "saves": n("collectCount"),
            "comments": n("commentCount"), "likes": n("diggCount")}


def readings():
    if not STATS.exists():
        return []
    return [json.loads(line) for line in STATS.read_text(encoding="utf-8").splitlines() if line]


def append(rows):
    FOLDER.mkdir(parents=True, exist_ok=True)
    with STATS.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def round_once(now=None):
    now = now or datetime.now(timezone.utc)
    old = readings()
    out = []
    for a in load_accounts():
        handle = a["handle"].lstrip("@")
        try:
            page, _ = get(f"https://www.tiktok.com/embed/@{handle}", UA)
            prof = parse_profile(page.decode("utf-8", errors="replace"), handle)
        except (OSError, ValueError, KeyError) as e:
            out.append({"at": iso(now), "account": a["slug"], "kind": "error",
                        "error": f"profile: {e}"})
            continue
        out.append({"at": iso(now), "account": a["slug"], "kind": "profile",
                    "followers": prof["followers"]})
        ids = {v["id"] for v in prof["videos"]}
        last_posted = {}
        for r in old:
            if r.get("kind") == "video" and r["account"] == a["slug"]:
                last_posted[r["video_id"]] = r["posted"]
        ids |= {v for v, posted in last_posted.items()
                if now - datetime.fromisoformat(posted.replace("Z", "+00:00")) < MAX_AGE}
        for vid in sorted(ids):
            try:
                page, _ = get(f"https://www.tiktok.com/@{handle}/video/{vid}", UA)
                v = parse_video(page.decode("utf-8", errors="replace"))
            except (OSError, ValueError, KeyError) as e:
                out.append({"at": iso(now), "account": a["slug"], "kind": "error",
                            "video_id": vid, "error": f"video: {e}"})
                continue
            out.append({"at": iso(now), "account": a["slug"], "kind": "video",
                        "video_id": vid, **v})
    append(out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--every-hours", type=float)
    args = ap.parse_args(argv)
    while True:
        rows = round_once()
        print(json.dumps({"at": iso(datetime.now(timezone.utc)), "readings": len(rows),
                          "errors": sum(r["kind"] == "error" for r in rows)}), flush=True)
        if not args.every_hours:
            return 0
        clock.sleep(args.every_hours * 3600)


if __name__ == "__main__":
    sys.exit(main())
