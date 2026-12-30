"""An 8-bit arcade screen: scenes drawn on a small canvas whose dots are PX
pixels wide, sprites typed as rows of letters, and lettering made of dots."""
import math

import skia

from . import layout
from .config import H, W
from .draw import quiet, rgb

PX = 6                          # screen pixels to a dot
COLS, ROWS = W // PX, H // PX   # 180 by 320 dots

PALETTE = {"K": "#0b0b16", "W": "#f7f7ff", "G": "#9aa3b8", "D": "#4a5068", "V": "#1d2b53", "Y": "#ffd23f",
           "O": "#ff8a2b", "R": "#e8354a", "B": "#2f7cf6", "C": "#6fd3ff", "N": "#7a4a22", "E": "#38b764",
           "P": "#c06be0", "T": "#e9c28a"}

# Each letter is seven rows of five dots, written as the rows' binary values.
_FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30), "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30), "E": (31, 16, 16, 30, 16, 16, 31), "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17), "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12), "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17), "N": (17, 25, 21, 19, 17, 17, 17), "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16), "Q": (14, 17, 17, 17, 21, 18, 13), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "T": (31, 4, 4, 4, 4, 4, 4), "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4), "W": (17, 17, 17, 21, 21, 21, 10), "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4), "Z": (31, 1, 2, 4, 8, 16, 31), "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14), "2": (14, 17, 1, 2, 4, 8, 31), "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14), "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8), "8": (14, 17, 17, 14, 17, 17, 14), "9": (14, 17, 17, 15, 1, 2, 12),
    ".": (0, 0, 0, 0, 0, 12, 12), ",": (0, 0, 0, 0, 12, 4, 8), ":": (0, 12, 12, 0, 12, 12, 0),
    "!": (4, 4, 4, 4, 4, 0, 4), "?": (14, 17, 1, 2, 4, 0, 4), "-": (0, 0, 0, 31, 0, 0, 0),
    "/": (0, 1, 2, 4, 8, 16, 0), "'": (12, 4, 8, 0, 0, 0, 0), "+": (0, 4, 4, 31, 4, 4, 0), " ": (0,) * 7,
}
_images = {}


def dots(color, alpha=1.0):
    return skia.Paint(AntiAlias=False, Color=rgb(PALETTE.get(color, color), alpha))


def screen(c, draw):
    """Run draw(small canvas) and show the result with its dots enlarged."""
    small = skia.Surface(COLS, ROWS)
    with small as sc:
        draw(sc)
    c.drawImageRect(small.makeImageSnapshot(), skia.Rect(0, 0, W, H), skia.SamplingOptions(skia.FilterMode.kNearest))


def box(sc, x, y, w, h, color, alpha=1.0):
    sc.drawRect(skia.Rect.MakeXYWH(round(x), round(y), round(w), round(h)), dots(color, alpha))


def disc(sc, x, y, r, color):
    """A filled circle of whole dots centred on the dot (x, y)."""
    x, y = round(x), round(y)
    for dy in range(-r, r + 1):
        half = int(math.sqrt((r + 0.4) ** 2 - dy * dy))
        box(sc, x - half, y + dy, 2 * half + 1, 1, color)


def sprite(sc, rows, x, y, flip=False):
    """Rows of palette letters with their bottom middle on (x, y); a full
    stop is see-through."""
    key = (tuple(rows), flip)
    if key not in _images:
        surf = skia.Surface(len(rows[0]), len(rows))
        with surf as s:
            for j, row in enumerate(rows):
                for i, dot in enumerate(row[::-1] if flip else row):
                    if dot != ".":
                        box(s, i, j, 1, 1, dot)
        _images[key] = surf.makeImageSnapshot()
    img = _images[key]
    sc.drawImage(img, round(x) - img.width() // 2, round(y) - img.height())


def dither(sc, x, y, w, h, color, gap=2):
    """Every gap-th dot of alternate rows, to shade one colour into another."""
    for j in range(int(h)):
        for i in range((j % 2) * (gap // 2 or 1), int(w), gap):
            box(sc, x + i, y + j, 1, 1, color)


def text_width(s, dot):
    return (6 * len(s) - 1) * dot


def text(c, s, x, y, dot=5, color="W", align="center", alpha=1.0, shade="K"):
    """Dotted lettering, 7 dots tall, standing on y in screen pixels."""
    if quiet() or alpha <= 0:
        return
    s = s.upper()
    w = text_width(s, dot)
    x0 = x - w / 2 if align == "center" else x - w if align == "right" else x
    path = skia.Path()
    for k, letter in enumerate(s):
        for j, row in enumerate(_FONT[letter]):
            for i in range(5):
                if row >> (4 - i) & 1:
                    path.addRect(skia.Rect.MakeXYWH(x0 + (6 * k + i) * dot, y - (7 - j) * dot, dot, dot))
    # An outline as well as a drop shadow keeps small lettering readable on any level.
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (1, 2)):
        c.save()
        c.translate(dx * dot, dy * dot)
        c.drawPath(path, dots(shade, alpha))
        c.restore()
    c.drawPath(path, dots(color, alpha))
    layout.note(c, "label", s, skia.Rect.MakeLTRB(x0 - dot, y - 8 * dot, x0 + w + dot, y + 2 * dot), alpha)


def panel(c, title, line, color="Y"):
    """The level's name and its score line, in a frame under the video's title."""
    if quiet():
        return
    w = max(text_width(title, 6), text_width(line, 5)) + 72
    x, y = W / 2 - 50, 474
    for grow, shade in ((12, "K"), (6, "W"), (0, "V")):
        c.drawRect(skia.Rect.MakeXYWH(x - w / 2 - grow, y - grow, w + 2 * grow, 120 + 2 * grow), dots(shade))
    text(c, title, x, y + 52, 6)
    text(c, line, x, y + 107, 5, color)
