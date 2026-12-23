"""Frame-by-frame rendering: the beat's scene, then the headline, brand,
captions and source credit on top, piped straight into ffmpeg."""
import math
import subprocess

import imageio_ffmpeg
import numpy as np
import skia

from . import scenes_mechanism, scenes_science
from .config import (CAPTION_Y, CREDIT_Y, FPS, H, HEADLINE_Y, SAFE_LEFT, W)
from .draw import Starfield, draw_block, draw_text, font, gradient_rect, no_text, paint, rgb, text_width, wrap

FADE = 0.35   # crossfade between scenes, seconds
_stars = Starfield()


def scene_table(kind):
    return {"science": scenes_science, "mechanism": scenes_mechanism}[kind].SCENES


def groups(beats, spans, total):
    """Scene timing per beat: a beat whose visual says "continue" keeps the
    previous beat's scene running, so one animation can span sentences.
    Returns [(scene_start, scene_end, owner_index)] per beat."""
    starts = [0.0] + [s for s, _ in spans[1:]]
    ends = starts[1:] + [total]
    owner = []
    for i, b in enumerate(beats):
        owner.append(owner[i - 1] if i and b.get("visual", {}).get("continue") else i)
    out = []
    for i in range(len(beats)):
        o = owner[i]
        last = max(j for j in range(len(beats)) if owner[j] == o)
        out.append((starts[o], ends[last], o))
    return out


def draw_scene(c, beats, timing, i, t, ctx):
    s0, s1, o = timing[i]
    spec = beats[o]["visual"]
    if ctx["kind"] == "science":
        _stars.draw(c, t)
    elif ctx["kind"] == "mechanism":
        scenes_mechanism.background(c, t)
    scene_table(ctx["kind"])[spec["type"]](c, t - s0, s1 - s0, spec, ctx)


def _chunks(words, max_words=3, max_chars=20):
    out, cur = [], []
    for w in words:
        trial = " ".join(x["w"] for x in cur + [w])
        if cur and (len(cur) >= max_words or len(trial) > max_chars or w["beat"] != cur[0]["beat"]):
            out.append(cur)
            cur = []
        cur.append(w)
        if w["w"][-1] in ".,;:?!":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def draw_captions(c, chunks, t, accent):
    for k, ch in enumerate(chunks):
        start = ch[0]["start"]
        end = chunks[k + 1][0]["start"] if k + 1 < len(chunks) else ch[-1]["end"] + 0.6
        end = min(end, ch[-1]["end"] + 0.6)
        if not (start <= t < end):
            continue
        f = font("black", 78)
        words = [x["w"] for x in ch]
        lines = wrap(" ".join(words), f, 860)
        y = CAPTION_Y - (len(lines) - 1) * 46
        wi = 0
        for line in lines:
            parts = line.split()
            x = W / 2 - text_width(line, f) / 2
            for word in parts:
                cur = ch[wi]
                col = rgb(accent) if cur["start"] <= t < cur["end"] + 0.05 else rgb("#ffffff")
                draw_text(c, word, x, y, f, col, align="left", outline=13, outline_color=rgb("#000000"))
                x += text_width(word + " ", f)
                wi += 1
            y += 92
        return


def draw_overlay(c, t, topic, account, chunks):
    # Top scrim for the headline, bottom scrim for the captions.
    gradient_rect(c, skia.Rect(0, 0, W, 600), [skia.Color(0, 0, 0, 190), skia.Color(0, 0, 0, 0)])
    # Fades out again below the credit line so the scrim leaves no hard edge.
    gradient_rect(c, skia.Rect(0, 1150, W, 1780),
                  [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 150), skia.Color(0, 0, 0, 150),
                   skia.Color(0, 0, 0, 0)], [0.0, 0.3, 0.55, 1.0])

    brand = account["brand"].upper()
    bf = font("bold", 30)
    bw = text_width(brand, bf)
    c.drawCircle(W / 2 - bw / 2 - 22, 196, 8, paint(rgb(account["accent"])))
    draw_text(c, brand, W / 2 + 0, 206, bf, rgb("#ffffff", 0.85), shadow=False)
    draw_block(c, topic["headline"], W / 2, HEADLINE_Y + 56, font("black", 62), rgb("#ffffff"),
               900, line_h=72, outline=9, outline_color=rgb("#000000"))
    draw_captions(c, chunks, t, account["accent"])
    draw_text(c, "Source: " + topic["credit"], SAFE_LEFT, CREDIT_Y, font("semibold", 30),
              rgb("#ffffff", 0.8), align="left", outline=5, outline_color=rgb("#000000", 0.7))


def _surface():
    arr = np.zeros((H, W, 4), np.uint8)
    # BGRA is skia's native order on this platform; an RGBA target makes every
    # image draw take a conversion path about 100 times slower.
    surf = skia.Surface(arr, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    return arr, surf


def frame(c, t, beats, timing, ctx, topic, account, chunks):
    c.clear(skia.ColorBLACK)
    i = max(k for k in range(len(beats)) if timing[k][0] <= t or k == 0)
    s0, _, o = timing[i]
    if i == o and i > 0 and t - s0 < FADE:
        draw_scene(c, beats, timing, i - 1, s0 - 1e-3, ctx)
        c.saveLayerAlpha(None, int(255 * (t - s0) / FADE))
        draw_scene(c, beats, timing, i, t, ctx)
        c.restore()
    else:
        draw_scene(c, beats, timing, i, t, ctx)
    draw_overlay(c, t, topic, account, chunks)


def render_video(path, wav, total, beats, spans, words, ctx, topic, account):
    timing = groups(beats, spans, total)
    chunks = _chunks(words)
    n = int(math.ceil(total * FPS))
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-map", "0:v", "-map", "1:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", "-map_metadata", "-1",
           "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    arr, surf = _surface()
    with surf as c:
        for k in range(n):
            frame(c, k / FPS, beats, timing, ctx, topic, account, chunks)
            proc.stdin.write(arr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding " + str(path))
    return n


def render_cover(path, beats, spans, total, ctx, topic, account):
    """The cover: one moment of a scene under the big title. Its words sit in
    the middle 3:4 so the profile grid's crop keeps them."""
    timing = groups(beats, spans, total)
    cov = topic.get("cover", {})
    i = cov.get("beat", 0)
    s0, s1, _ = timing[i]
    arr, surf = _surface()
    with surf as c:
        c.clear(skia.ColorBLACK)
        with no_text():
            draw_scene(c, beats, timing, i, s0 + (s1 - s0) * cov.get("at", 0.9), ctx)
        c.drawRect(skia.Rect(0, 0, W, H), paint(skia.Color(0, 0, 0, 90)))
        brand = account["brand"].upper()
        draw_text(c, brand, W / 2, 420, font("bold", 40), rgb(account["accent"]), shadow=False,
                  outline=6, outline_color=rgb("#000000"))
        f = font("black", 104)
        lines = wrap(topic["cover_title"], f, 940)
        y = 1080 - (len(lines) - 1) * 58
        for line in lines:
            draw_text(c, line, W / 2, y, f, rgb("#ffffff"), outline=16, outline_color=rgb("#000000"))
            y += 116
    skia.Image.fromarray(arr, colorType=skia.kBGRA_8888_ColorType).save(str(path), skia.kPNG)
