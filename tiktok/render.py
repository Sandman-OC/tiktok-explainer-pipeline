"""Frame-by-frame rendering: the beat's scene, then the headline, brand,
captions and source credit on top, piped straight into ffmpeg."""
import math
import subprocess

import imageio_ffmpeg
import numpy as np
import skia

from . import (anime, anime_art, gamehold, imagery, layout, planets3d, scenes_arcade, scenes_documentary,
               scenes_forecast, scenes_household, scenes_mechanism, scenes_science, scenes_sky, scenes_street, styles)
from .config import CAPTION_Y, CREDIT_Y, FPS, H, HEADLINE_Y, SAFE_LEFT, SAFE_RIGHT, W
from .draw import Starfield, draw_block, draw_text, font, gradient_rect, no_text, paint, rgb, text_width, wrap

FADE = 0.35   # crossfade between scenes, seconds
# Over the last half second the picture fades back to the first frame, so the
# video ends where it began and TikTok's replay runs on without a jump. The
# voice-over's silent tail is longer than this, so no caption is on screen.
LOOP_FADE = 0.5
_stars = Starfield()


MODULES = {"science": (scenes_science, scenes_sky, scenes_forecast, scenes_arcade, scenes_documentary),
           "mechanism": (scenes_mechanism, scenes_household, scenes_street, scenes_forecast, scenes_arcade,
                         scenes_documentary)}


def context(topic, account):
    """What every frame of the topic draws with: the account's kind, its
    imagery and the topic's style. Switches the bodies' imagery and 3D
    planets on or off to match, so make and preview draw alike. Every drawing
    run starts here, layout sweeps included, so it first waits out a hold on
    the Game mode widget."""
    gamehold.wait_while_held(f"drawing of {topic.get('id', 'topic')}")
    use_imagery = styles.shows_imagery(topic, account)
    imagery.enable(use_imagery)
    planets3d.enable(use_imagery and styles.planets3d(topic))
    return {"kind": account["kind"], "backdrop": "milky-way" if use_imagery else None,
            "look": styles.look(topic), "cast": styles.has_cast(topic),
            "whole_frame": styles.whole_frame(topic),
            "art": anime_art.Look(topic, account) if styles.has_art(topic) else None}


def scene_table(kind):
    return {k: v for m in MODULES[kind] for k, v in m.SCENES.items()}


def sound_table(kind):
    return {k: v for m in MODULES[kind] for k, v in m.SOUNDS.items()}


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
    if ctx.get("cast"):
        # The anime style plays the scene on a screen above its characters.
        if ctx.get("art"):
            ctx["art"].room(c)
        else:
            anime.room(c, ctx["kind"], t)
        anime.on_screen(c, lambda sc: _draw_scene(sc, beats, timing, i, t, ctx))
    else:
        _draw_scene(c, beats, timing, i, t, ctx)


def _draw_scene(c, beats, timing, i, t, ctx):
    s0, s1, o = timing[i]
    spec = beats[o]["visual"]
    if ctx["kind"] == "science":
        if ctx.get("backdrop"):
            imagery.draw_backdrop(c, t, ctx["backdrop"])
        _stars.draw(c, t, backdrop=bool(ctx.get("backdrop")))
    elif ctx["kind"] == "mechanism" and not ctx.get("whole_frame"):
        scenes_mechanism.background(c, t)
    scene_table(ctx["kind"])[spec["type"]](c, t - s0, s1 - s0, spec, ctx)


def sound_events(beats, timing, ctx, total):
    """Every sound effect in the video as [(seconds, kind)]: each scene's own
    clicks and ticks, a whoosh as a new scene comes in, and one as the
    picture loops back to the start."""
    sounds = sound_table(ctx["kind"])
    events, seen = [], set()
    for i, (s0, s1, o) in enumerate(timing):
        if o in seen:
            continue
        seen.add(o)
        spec = beats[o]["visual"]
        if o > 0:
            events.append((max(0.0, s0 - 0.3), "whoosh"))
        fn = sounds.get(spec.get("type"))
        if fn:
            events += [(s0 + at, kind) for at, kind in fn(spec, s1 - s0) if at < s1 - s0]
    if len(seen) > 1:
        events.append((max(0.0, total - LOOP_FADE - 0.3), "whoosh"))
    return events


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
                draw_text(c, word, x, y, f, col, align="left", outline=13, outline_color=rgb("#000000"),
                          role="caption")
                x += text_width(word + " ", f)
                wi += 1
            y += 92
        return


_overlay_cache = {}


def still_layer(topic, account):
    """The still layer as an image, and the layout notes of its text."""
    cast = styles.has_cast(topic)
    key = (topic["id"], topic["hook"], account["slug"], cast)
    if key not in _overlay_cache:
        # The still layer costs about 60 ms to draw, more than the scene
        # itself, so it is drawn once per video and reused on every frame.
        arr = np.zeros((H, W, 4), np.uint8)
        layer = skia.Surface(arr, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
        with layer as lc, layout.recording() as notes:
            _still_overlay(lc, topic, account, cast)
        _overlay_cache.clear()
        _overlay_cache[key] = (layer.makeImageSnapshot(), notes)
    return _overlay_cache[key]


def draw_overlay(c, t, topic, account, chunks, ctx):
    """Everything drawn over the scene: the still layer (scrims, brand, hook
    title, credits), then the captions for time t."""
    cast = styles.has_cast(topic)
    img = still_layer(topic, account)[0]
    if cast:
        # The characters speak the captions in a bubble, under the title.
        speaking = anime_art.speaking_at(ctx.get("mouths"), t)
        if ctx.get("art"):
            ctx["art"].cast_layer(c, topic, t, chunks, speaking)
        else:
            anime.cast_layer(c, topic, t, chunks, speaking=speaking)
        c.drawImage(img, 0, 0)
        return
    c.drawImage(img, 0, 0)
    draw_captions(c, chunks, t, account["accent"])


_opening_cache = {}


def opening_title(topic, account):
    """The title over a ComfyUI opening shot. The source line is left off,
    because it belongs to the scenes that follow."""
    if topic["id"] not in _opening_cache:
        arr = np.zeros((H, W, 4), np.uint8)
        layer = skia.Surface(arr, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
        with layer as c:
            _still_overlay(c, topic, account, source=False)
        _opening_cache.clear()
        _opening_cache[topic["id"]] = layer.makeImageSnapshot()
    return _opening_cache[topic["id"]]


def _still_overlay(c, topic, account, cast=False, source=True):
    # Top scrim for the headline, bottom scrim for the captions.
    gradient_rect(c, skia.Rect(0, 0, W, 600), [skia.Color(0, 0, 0, 190), skia.Color(0, 0, 0, 0)])
    if not cast:
        # Fades out again below the credit line so the scrim leaves no hard edge.
        gradient_rect(c, skia.Rect(0, 1150, W, 1780),
                      [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 150), skia.Color(0, 0, 0, 150),
                       skia.Color(0, 0, 0, 0)], [0.0, 0.3, 0.55, 1.0])

    brand = account["brand"].upper()
    bf = font("bold", 30)
    bw = text_width(brand, bf)
    c.drawCircle(W / 2 - bw / 2 - 22, 196, 8, paint(rgb(account["accent"])))
    draw_text(c, brand, W / 2 + 0, 206, bf, rgb("#ffffff", 0.85), shadow=False, role="title")
    # The short hook title is on screen from the first frame; the longer
    # headline goes in the caption. A third line would reach down into the
    # stage, over the diagram's top labels, so a long hook is set a little
    # smaller to keep to two.
    hook, size = topic["hook"].upper(), 84
    while size > 64 and len(wrap(hook, font("black", size), 920)) > 2:
        size -= 2
    draw_block(c, hook, W / 2, HEADLINE_Y + 76, font("black", size), rgb("#ffffff"),
               920, line_h=94, outline=12, outline_color=rgb("#000000"), role="title")
    if not source:
        return
    lines = credit_lines(topic, account)
    one = " · ".join(lines)
    f = font("semibold", 30 if len(lines) == 1 else 26)
    if text_width(one, f) <= SAFE_RIGHT - SAFE_LEFT:
        lines = [one]
    # Two lines start higher so the second stays above TikTok's caption area;
    # the anime style keeps them between its screen and the speech bubbles.
    pitch = 30 if cast else 32
    y = anime.CREDIT_Y - 8 * (len(lines) - 1) if cast else CREDIT_Y - pitch * (len(lines) - 1)
    # draw_text scales the outline by the letters' 0.8 opacity, leaving it at 0.7.
    for k, line in enumerate(lines):
        draw_text(c, line, SAFE_LEFT, y + k * pitch, f, rgb("#ffffff", 0.8), align="left",
                  outline=5, outline_color=rgb("#000000", 0.7 / 0.8), role="title")


def credit_lines(topic, account):
    """The source credit, then one line naming the imagery and its licence
    when the video shows any (CC BY 4.0 asks for the credit on screen)."""
    lines = ["Source: " + topic["credit"]]
    used = imagery.credit(topic, account)
    if used:
        lines.append("Imagery: " + used)
    return lines


def _surface():
    arr = np.zeros((H, W, 4), np.uint8)
    # BGRA is skia's native order on this platform; an RGBA target makes every
    # image draw take a conversion path about 100 times slower.
    surf = skia.Surface(arr, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
    return arr, surf


def frame(c, t, beats, timing, ctx, topic, account, chunks):
    """Draw the frame at t."""
    c.clear(skia.ColorBLACK)
    art = ctx.get("art")
    if not art:
        _frame(c, t, beats, timing, ctx, topic, account, chunks)
        return

    def over_opening(at):
        c.drawImage(opening_title(topic, account), 0, 0)
        if at is not None and at < art.dissolve_at:
            draw_captions(c, chunks, at, account["accent"])

    # The video starts on its opening shot, so that is what it fades back to,
    # not the first scene.
    inner = {k: v for k, v in ctx.items() if k != "end"}
    art.frame(c, t, ctx.get("mouths"), ctx.get("end"), LOOP_FADE, over_opening,
              lambda: _frame(c, t, beats, timing, inner, topic, account, chunks))


def _frame(c, t, beats, timing, ctx, topic, account, chunks):
    """The scene at t under its title and words. Each layer of a crossfade
    tells the layout record how visible it leaves its text: the incoming scene
    covers the outgoing."""
    i = max(k for k in range(len(beats)) if timing[k][0] <= t or k == 0)
    s0, _, o = timing[i]
    end = ctx.get("end")
    back = 0
    if end and t > end - LOOP_FADE:
        back = int(round(255 * min(1.0, (t - (end - LOOP_FADE)) / LOOP_FADE)))
    with layout.faded(1 - back / 255):
        if i == o and i > 0 and t - s0 < FADE:
            a = int(255 * (t - s0) / FADE)
            with layout.faded(1 - a / 255):
                draw_scene(c, beats, timing, i - 1, s0 - 1e-3, ctx)
            c.saveLayerAlpha(None, a)
            with layout.faded(a / 255):
                draw_scene(c, beats, timing, i, t, ctx)
            c.restore()
        else:
            draw_scene(c, beats, timing, i, t, ctx)
    if back:
        c.saveLayerAlpha(None, back)
        with layout.faded(back / 255):
            draw_scene(c, beats, timing, 0, 0.0, ctx)
        c.restore()
    draw_overlay(c, t, topic, account, chunks, ctx)


def render_video(path, wav, total, beats, spans, words, ctx, topic, account):
    gamehold.wait_while_held(f"render and encode of {topic['id']}")
    timing = groups(beats, spans, total)
    chunks = _chunks(words)
    n = int(math.ceil(total * FPS))
    ctx = {**ctx, "end": (n - 1) / FPS}
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           # The voice can end a fraction of a frame before the last frame, and
           # -shortest would then drop that frame, which completes the fade back
           # to the start; padding the audio keeps every frame.
           "-i", str(wav), "-map", "0:v", "-map", "1:a", "-af", "apad",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", "-map_metadata", "-1",
           "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    arr, surf = _surface()
    frames = []
    with surf as c:
        for k in range(n):
            with layout.recording() as notes:
                frame(c, k / FPS, beats, timing, ctx, topic, account, chunks)
            frames.append(notes)
            proc.stdin.write(arr.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding " + str(path))
    layout.write(path.with_name("layout.json"), FPS, still_layer(topic, account)[1], frames)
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
        if ctx.get("cast"):
            if ctx.get("art"):
                ctx["art"].cast_layer(c, topic, 0.0, (), ("", "shut"))
            else:
                anime.cast_layer(c, topic, 0.0, still=True)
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
