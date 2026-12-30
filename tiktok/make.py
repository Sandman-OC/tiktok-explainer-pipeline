"""Turn one approved topic file into a finished TikTok post folder.

    python -m tiktok.make accounts/space/topics/01-sun.json [--check-only]

Steps, each of which stops the run when it fails:
1. fact-check every claim and number against the cached source pages
2. check the topic's shape (hook title, search phrase, loop length) and that
   no private word is in the script, hook, headline, cover or caption
3. speak the script with Kokoro, each anime character in its own voice, and
   transcribe it back with Whisper (a loop has no voice and skips this)
4. check the narration matches the script and lasts 45 to 90 seconds
5. mix the voice with the synthesised effects and ambient bed
6. render the 1080x1920 video with burned-in captions, and the cover
7. write the post caption, the AI-label record and a manifest
"""
import argparse
import json
import sys
import time
from pathlib import Path

from . import factcheck, post, rules, styles
from .config import MAX_SECONDS, MIN_SECONDS, OUT, SAMPLE_RATE

MIN_MATCH = 0.85   # share of script words Whisper must hear back


def load(topic_path: Path):
    topic = json.loads(topic_path.read_text(encoding="utf-8"))
    account = json.loads((topic_path.parent.parent / "account.json").read_text(encoding="utf-8"))
    return topic, account


def run(topic_path: Path, check_only=False):
    topic, account = load(topic_path)
    out = OUT / account["slug"] / topic["id"]
    out.mkdir(parents=True, exist_ok=True)
    loop = rules.is_loop(topic)
    log = {"topic": topic["id"], "account": account["slug"],
           "format": "loop" if loop else "explainer", "steps": {}}

    report = factcheck.check(topic)
    (out / "factcheck.md").write_text(factcheck.markdown(report, topic), encoding="utf-8")
    log["steps"]["factcheck"] = {"passed": report["passed"], "problems": report["problems"]}
    if not report["passed"]:
        raise SystemExit(f"{topic['id']}: fact-check failed:\n  " + "\n  ".join(report["problems"]))

    shape = rules.problems(topic) + styles.problems(topic, account)
    log["steps"]["shape"] = {"passed": not shape, "problems": shape}
    if shape:
        raise SystemExit(f"{topic['id']}: " + "; ".join(shape))

    cap = post.caption(topic, account)
    texts = {"script": " ".join(b["text"] for b in topic["beats"]), "headline": topic["headline"],
             "hook": topic["hook"], "cover": topic["cover_title"], "caption": cap,
             "labels": json.dumps([b["visual"] for b in topic["beats"]], ensure_ascii=False)}
    problems = post.privacy_problems(texts)
    log["steps"]["privacy"] = {"passed": not problems, "words_checked": len(post.private_words())}
    if problems:
        raise SystemExit(f"{topic['id']}: " + "; ".join(problems))
    if check_only:
        return log

    import numpy as np
    import soundfile as sf

    from . import imagery, planets3d, render, sound, voice
    t0, mouths = time.time(), None
    wav = out / "voiceover.wav"
    if loop:
        total = float(topic["seconds"])
        spans, words = [(0.0, total)], []
        sf.write(str(wav), np.zeros(int(round(total * SAMPLE_RATE)), np.float32), SAMPLE_RATE,
                 subtype="PCM_16")
        log["steps"]["voice"] = {"voice": None, "seconds": total}
    else:
        if styles.has_cast(topic):
            used = {who: account["voices"][who] for who in topic["cast"]}
            spans, total, mouths = voice.build_cast_voiceover(topic, account, wav)
        else:
            used = account["voice"]
            v = voice.Voice(used, account["lang"], account.get("speed", 1.0))
            spans, total = voice.build_voiceover(topic["beats"], v, wav)
        heard = voice.transcribe(wav)
        words, match = voice.align_words(topic["beats"], spans, heard)
        (out / "heard.txt").write_text(" ".join(h[0] for h in heard), encoding="utf-8")
        log["steps"]["voice"] = {"voice": used, "seconds": round(total, 2),
                                 "script_words_heard": round(match, 3)}
        if match < MIN_MATCH:
            raise SystemExit(f"{topic['id']}: Whisper heard only {match:.0%} of the script")
        if not (MIN_SECONDS <= total <= MAX_SECONDS):
            raise SystemExit(f"{topic['id']}: {total:.1f} s is outside {MIN_SECONDS}-{MAX_SECONDS} s")

    ctx = {**render.context(topic, account), "mouths": mouths}
    timing = render.groups(topic["beats"], spans, total)
    if account["kind"] == "mechanism":
        from . import cutaway3d
        cutaway3d.prepare(topic["beats"], timing, ctx["look"])
    if planets3d.enabled():
        planets3d.prepare(topic, account)
    events = render.sound_events(topic["beats"], timing, ctx, total)
    voiced, _ = sf.read(str(wav), dtype="float32")
    mixed = out / "soundtrack.wav"
    sf.write(str(mixed), sound.mix(voiced, account["kind"], events), SAMPLE_RATE, subtype="PCM_16")
    log["steps"]["sound"] = {"effects": len(events),
                             "kinds": sorted({k for _, k in events})}

    frames = render.render_video(out / "video.mp4", mixed, total, topic["beats"], spans, words,
                                 ctx, topic, account)
    render.render_cover(out / "cover.png", topic["beats"], spans, total, ctx, topic, account)
    log["steps"]["render"] = {"frames": frames, "seconds": round(time.time() - t0, 1),
                              "imagery": imagery.used(topic, account), "style": styles.of(topic)}

    (out / "caption.txt").write_text(cap, encoding="utf-8")
    (out / "ai-label.json").write_text(json.dumps(post.ai_label(topic, account), indent=2),
                                       encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    return log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("topics", nargs="+", type=Path)
    ap.add_argument("--check-only", action="store_true",
                    help="fact-check and shape- and privacy-check without rendering")
    args = ap.parse_args(argv)
    failed = 0
    for p in args.topics:
        try:
            print(json.dumps(run(p, args.check_only)))
        except (SystemExit, OSError, ValueError) as e:
            failed += 1
            print(f"{p}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
