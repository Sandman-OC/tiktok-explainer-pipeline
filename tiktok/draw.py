"""Drawing helpers on top of skia: colours, text, easing, backgrounds."""
import contextlib
import math
import random

import skia

from . import layout
from .config import FONTS, H, LABEL_FLOOR, SAFE_LEFT, SAFE_RIGHT, W

_typefaces = {}


def font(kind: str, size: float) -> skia.Font:
    if kind not in _typefaces:
        _typefaces[kind] = skia.Typeface.MakeFromFile(str(FONTS[kind]))
    f = skia.Font(_typefaces[kind], size)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setSubpixel(True)
    return f


def rgb(hexstr: str, alpha: float = 1.0) -> int:
    h = hexstr.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return skia.Color(r, g, b, int(max(0, min(1, alpha)) * 255))


def paint(color, stroke: float = 0, aa=True, cap=skia.Paint.kRound_Cap) -> skia.Paint:
    p = skia.Paint(AntiAlias=aa, Color=color)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


# Easing ---------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    """Smooth in and out, 0..1 -> 0..1."""
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def phase(t, start, dur):
    """Progress 0..1 of an animation that starts at `start` and lasts `dur`."""
    return clamp((t - start) / dur) if dur > 0 else float(t >= start)


# Text -----------------------------------------------------------------

def text_width(s: str, f: skia.Font) -> float:
    return f.measureText(s)


def wrap(s: str, f: skia.Font, max_w: float):
    lines, cur = [], ""
    for word in s.split():
        trial = (cur + " " + word).strip()
        if cur and text_width(trial, f) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


_quiet = False


@contextlib.contextmanager
def no_text():
    """Scenes drawn inside this draw no words: a cover's title replaces them."""
    global _quiet
    _quiet = True
    try:
        yield
    finally:
        _quiet = False


def quiet() -> bool:
    """True inside no_text(), so a label's leader line can be left out with it."""
    return _quiet


def text_box(s: str, f: skia.Font, x0: float, y: float, outline=0) -> skia.Rect:
    """The rectangle the letters of s cover, outline included, when drawn
    from x0 on baseline y."""
    b = skia.Rect()
    f.measureText(s, skia.TextEncoding.kUTF8, b)
    pad = outline / 2
    return skia.Rect.MakeLTRB(x0 + b.left() - pad, y + b.top() - pad,
                              x0 + b.right() + pad, y + b.bottom() + pad)


def draw_text(c: skia.Canvas, s: str, x: float, y: float, f: skia.Font, color,
              align="center", outline=0, outline_color=None, shadow=True, role="label"):
    """Text on baseline y. The outline's and shadow's opacity are scaled by
    the letters' own, so a word fading in shows no dark copy of itself first.
    role says what the text is for the layout record (tiktok/layout.py)."""
    w = text_width(s, f)
    if _quiet:
        return w
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    a = skia.ColorGetA(color) / 255
    if shadow:
        sp = paint(skia.Color(0, 0, 0, round(110 * a)))
        sp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, f.getSize() * 0.06))
        c.drawString(s, x0 + 2, y + 4, f, sp)
    if outline:
        oc = outline_color or rgb("#000000")
        c.drawString(s, x0, y, f, paint(skia.ColorSetA(oc, round(skia.ColorGetA(oc) * a)),
                                        stroke=outline))
    c.drawString(s, x0, y, f, paint(color))
    layout.note(c, role, s, text_box(s, f, x0, y, outline), a)
    return w


def lowest_baseline(size: float) -> float:
    """The lowest baseline a label of this size may take so that its letters
    stay above LABEL_FLOOR, clear of the captions."""
    return LABEL_FLOOR - font("bold", size).getMetrics().fDescent - size * 0.08


def label(c, text, x, y, size=44, color="#ffffff", alpha=1.0, align="center"):
    """A diagram label: bold, outlined so it reads over any drawing, and
    raised to lowest_baseline() if y would put it in the caption line."""
    if alpha <= 0 or not text:
        return
    draw_text(c, text, x, min(y, lowest_baseline(size)), font("bold", size), rgb(color, alpha),
              align=align, outline=size * 0.16, outline_color=rgb("#000000", 0.8))


def keep_inside(text, x, size):
    """Centre x moved so a label of this size stays inside TikTok's safe area."""
    half = text_width(text, font("bold", size)) / 2 + 10
    return clamp(x, SAFE_LEFT + half, SAFE_RIGHT - half)


class Room:
    """Space for labels that can crowd each other, such as the names of
    bodies a zoom pushes together. Place them most important first: each one
    fades as it comes within `gap` pixels of one placed before, by as much as
    that one is visible, so of two labels that overlap at most one is ever
    over half visible, and nothing pops in or out between frames."""

    def __init__(self, gap=40):
        self.gap, self.placed = gap, []

    def place(self, text, x, y, size, most=1.0, avoid=()):
        """How visible a centred label at (x, y) may be, up to `most`. It
        keeps clear of the rectangles in `avoid` as if they were labels."""
        f = font("bold", size)
        y = min(y, lowest_baseline(size))
        box = text_box(text, f, x - text_width(text, f) / 2, y, size * 0.16)
        a = most
        for other, shown in [*self.placed, *((r, 1.0) for r in avoid)]:
            apart = max(other.left() - box.right(), box.left() - other.right(),
                        other.top() - box.bottom(), box.top() - other.bottom())
            a *= 1 - shown * (1 - clamp(apart / self.gap))
        self.placed.append((box, a))
        return a


def draw_block(c, s, x, y, f, color, max_w, line_h=None, align="center", **kw):
    """Wrapped text whose first baseline is at y; returns the block height."""
    line_h = line_h or f.getSize() * 1.15
    lines = wrap(s, f, max_w)
    for i, line in enumerate(lines):
        draw_text(c, line, x, y + i * line_h, f, color, align=align, **kw)
    return len(lines) * line_h


# Cached gradients ------------------------------------------------------
# skia-python's CPU gradient shaders fill about 70 times slower than drawing
# an image, so every gradient is painted once into a small image and that
# image is stretched into place. Stretching stays fast only while the canvas
# is not rotated; a rotated canvas falls back to skia's slow path.

_sprites = {}
_LINEAR = skia.SamplingOptions(skia.FilterMode.kLinear)


def sprite(key, w, h, painter):
    """An image w x h pixels that painter(canvas) draws once and is reused."""
    img = _sprites.get(key)
    if img is None:
        surf = skia.Surface(w, h)
        cc = surf.getCanvas()
        cc.clear(skia.ColorTRANSPARENT)
        painter(cc)
        img = _sprites[key] = surf.makeImageSnapshot()
    return img


def draw_image(c, img, rect, alpha=1.0):
    p = skia.Paint(AntiAlias=True)
    if alpha < 1:
        p.setAlphaf(max(0.0, alpha))
    c.drawImageRect(img, rect, _LINEAR, p)


def gradient_rect(c, rect, colors, positions=None, vertical=True, steps=512):
    """rect filled with a linear gradient running top to bottom (or left to
    right when vertical is False) through colors at positions."""
    colors, positions = tuple(colors), tuple(positions) if positions else None
    w, h = (1, steps) if vertical else (steps, 1)
    end = skia.Point(0, steps) if vertical else skia.Point(steps, 0)

    def paint_strip(cc):
        shader = skia.GradientShader.MakeLinear([skia.Point(0, 0), end], list(colors),
                                                list(positions) if positions else None)
        cc.drawRect(skia.Rect(0, 0, w, h), skia.Paint(Shader=shader))

    draw_image(c, sprite(("strip", vertical, colors, positions, steps), w, h, paint_strip), rect)


# Backgrounds ----------------------------------------------------------

class Starfield:
    """Fixed stars that drift slowly; seeded so every render is identical."""

    def __init__(self, seed=7, n=420):
        rnd = random.Random(seed)
        self.stars = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.6, 2.6),
                       rnd.uniform(0.25, 1.0), rnd.uniform(0, math.tau), rnd.uniform(0.2, 1.0))
                      for _ in range(n)]

    def draw(self, c, t, top="#05070f", bottom="#0b1430", backdrop=False):
        """Over a photograph (backdrop) only the brightest third of the
        stars are drawn, and no gradient."""
        if not backdrop:
            gradient_rect(c, skia.Rect(0, 0, W, H), [rgb(top), rgb(bottom)])
        p = skia.Paint(AntiAlias=True)
        for x, y, r, a, ph, depth in self.stars:
            if backdrop and a < 0.75:
                continue
            yy = (y + t * 6 * depth) % H
            tw = 0.75 + 0.25 * math.sin(t * 1.7 + ph)
            p.setColor(skia.Color(235, 240, 255, int(255 * a * tw)))
            c.drawCircle(x, yy, r * 0.8, p)


def pill(c, cx, cy, w, h, color):
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2),
                                      h / 2, h / 2), paint(color))
