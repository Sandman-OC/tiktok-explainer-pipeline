"""Turn one approved topic file into a finished TikTok post folder.

    python -m tiktok.make accounts/space/topics/01-sun.json [--check-only]

Steps, each of which stops the run when it fails:
1. fact-check every claim and number against the cached source pages
2. check no private word is in the script, headline, cover or caption
3. speak the script with Kokoro and transcribe it back with Whisper
4. check the narration matches the script and lasts 45 to 90 seconds
5. render the 1080x1920 video with burned-in captions, and the cover
6. write the post caption, the AI-label record and a manifest
"""
import argparse
import json
import sys
import time
from pathlib import Path

from . import factcheck, post
from .config import MAX_SECONDS, MIN_SECONDS, OUT

MIN_MATCH = 0.85   # share of script words Whisper must hear back


def load(topic_path: Path):
    topic = json.loads(topic_path.read_text(encoding="utf-8"))
    account = json.loads((topic_path.parent.parent / "account.json").read_text(encoding="utf-8"))
    return topic, account


def run(topic_path: Path, check_only=False):
    topic, account = load(topic_path)
    out = OUT / account["slug"] / topic["id"]
    out.mkdir(parents=True, exist_ok=True)
    log = {"topic": topic["id"], "account": account["slug"], "steps": {}}

    report = factcheck.check(topic)
    (out / "factcheck.md").write_text(factcheck.markdown(report, topic), encoding="utf-8")
    log["steps"]["factcheck"] = {"passed": report["passed"], "problems": report["problems"]}
    if not report["passed"]:
        raise SystemExit(f"{topic['id']}: fact-check failed:\n  " + "\n  ".join(report["problems"]))

    cap = post.caption(topic, account)
    texts = {"script": " ".join(b["text"] for b in topic["beats"]), "headline": topic["headline"],
             "cover": topic["cover_title"], "caption": cap,
             "labels": json.dumps([b["visual"] for b in topic["beats"]], ensure_ascii=False)}
    problems = post.privacy_problems(texts)
    log["steps"]["privacy"] = {"passed": not problems, "words_checked": len(post.private_words())}
    if problems:
        raise SystemExit(f"{topic['id']}: " + "; ".join(problems))
    if check_only:
        return log

    from . import render, voice
    t0 = time.time()
    v = voice.Voice(account["voice"], account["lang"], account.get("speed", 1.0))
    wav = out / "voiceover.wav"
    spans, total = voice.build_voiceover(topic["beats"], v, wav)
    heard = voice.transcribe(wav)
    words, match = voice.align_words(topic["beats"], spans, heard)
    (out / "heard.txt").write_text(" ".join(h[0] for h in heard), encoding="utf-8")
    log["steps"]["voice"] = {"voice": account["voice"], "seconds": round(total, 2),
                             "script_words_heard": round(match, 3)}
    if match < MIN_MATCH:
        raise SystemExit(f"{topic['id']}: Whisper heard only {match:.0%} of the script")
    if not (MIN_SECONDS <= total <= MAX_SECONDS):
        raise SystemExit(f"{topic['id']}: {total:.1f} s is outside {MIN_SECONDS}-{MAX_SECONDS} s")

    ctx = {"kind": account["kind"]}
    frames = render.render_video(out / "video.mp4", wav, total, topic["beats"], spans, words,
                                 ctx, topic, account)
    render.render_cover(out / "cover.png", topic["beats"], spans, total, ctx, topic, account)
    log["steps"]["render"] = {"frames": frames, "seconds": round(time.time() - t0, 1)}

    (out / "caption.txt").write_text(cap, encoding="utf-8")
    (out / "ai-label.json").write_text(json.dumps(post.ai_label(topic, account), indent=2),
                                       encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    return log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("topics", nargs="+", type=Path)
    ap.add_argument("--check-only", action="store_true",
                    help="fact-check and privacy-check without rendering")
    args = ap.parse_args(argv)
    failed = 0
    for p in args.topics:
        try:
            print(json.dumps(run(p, args.check_only)))
        except (SystemExit, OSError) as e:
            failed += 1
            print(f"{p}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
