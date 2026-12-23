"""Draw still frames of a topic without making its voice-over, to check a
layout before a full render.

    python -m tiktok.preview TOPIC.json OUT.png [--beats 1,3] [--at 0.2,0.8]

Each beat gets an even share of a 60-second timeline and one panel per
--at fraction; the panels are joined side by side at half size. The cover
is added as the last panel."""
import argparse
import json
from pathlib import Path

import numpy as np
import skia

from . import imagery, render
from .config import H, W


def fake_timing(beats, seconds=60.0):
    each = seconds / len(beats)
    spans = [(i * each, (i + 1) * each - 0.3) for i in range(len(beats))]
    words = []
    for bi, b in enumerate(beats):
        ws = b["text"].split()
        s0, s1 = spans[bi]
        for k, w in enumerate(ws):
            a = s0 + (s1 - s0) * k / len(ws)
            words.append({"w": w, "beat": bi, "start": a, "end": a + (s1 - s0) / len(ws)})
    return spans, words, seconds


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("topic", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--beats", default="")
    ap.add_argument("--at", default="0.5")
    args = ap.parse_args(argv)
    topic = json.loads(args.topic.read_text(encoding="utf-8"))
    account = json.loads((args.topic.parent.parent / "account.json").read_text(encoding="utf-8"))
    beats = topic["beats"]
    spans, words, total = fake_timing(beats)
    # The same imagery switch as make, so the panels match the rendered video.
    imagery.enable(bool(account.get("imagery")))
    ctx = {"kind": account["kind"], "backdrop": "milky-way" if account.get("imagery") else None}
    timing = render.groups(beats, spans, total)
    chunks = render._chunks(words)
    picks = [int(b) - 1 for b in args.beats.split(",") if b] or range(len(beats))
    ats = [float(a) for a in args.at.split(",")]
    panels = []
    arr, surf = render._surface()
    with surf as c:
        for i in picks:
            s0, s1 = spans[i]
            for a in ats:
                render.frame(c, s0 + (s1 - s0) * a, beats, timing, ctx, topic, account, chunks)
                panels.append(arr[::2, ::2, :3].copy())
    cover = args.out.with_suffix(".cover.png")
    render.render_cover(cover, beats, spans, total, ctx, topic, account)
    img = skia.Image.open(str(cover)).toarray(colorType=skia.kBGRA_8888_ColorType)
    panels.append(img[::2, ::2, :3])
    sheet = np.ascontiguousarray(np.concatenate(panels, axis=1))
    bgra = np.dstack([sheet, np.full(sheet.shape[:2], 255, np.uint8)])
    skia.Image.fromarray(bgra, colorType=skia.kBGRA_8888_ColorType).save(str(args.out), skia.kPNG)
    cover.unlink()
    print(f"{len(panels)} panels of {W // 2}x{H // 2} written to {args.out}")


if __name__ == "__main__":
    main()
