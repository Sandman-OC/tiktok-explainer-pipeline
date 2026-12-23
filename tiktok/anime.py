"""Original anime characters for the wildcard-anime style: the topic's
scenes play on a screen between two characters, one per side, who take
turns to speak the narration in a speech bubble.

Every character is drawn here from curves: head-and-shoulders portraits in
jackets, cel-shaded with dark outlines. No AI image tool or traced art made
them. Each one's colours and props come from the thing it stands for, such
as Jupiter's bands and red spot or a brass gear hair clip. They are fully
clothed, stay head-and-shoulders and only explain the topic.

A topic names its two characters in "cast" (left, then right), and a beat
may name its speaker; otherwise the two take turns, beat by beat.
"""
import math

import numpy as np
import skia

from .config import SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W
from .draw import font


def col(h, a=1.0):
    h = h.lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(max(0, min(1, a)) * 255))


def gear_outline(cx, cy, r, n, ang, m):
    tip, root = r + 0.85 * m, r - 1.05 * m
    p = math.tau / n
    pts = []
    for k in range(n):
        c = ang + k * p
        for fr, rr in ((-0.5, root), (-0.4, root), (-0.3, root), (-0.1, tip), (0.0, tip), (0.1, tip),
                       (0.3, root), (0.4, root)):
            a = c + fr * p
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return np.array(pts)


INK = "#2b2140"


# ---------------------------------------------------------------- paint helpers
def fillp(c_, a=1.0):
    return skia.Paint(AntiAlias=True, Color=col(c_, a))


def strokep(c_, w, a=1.0):
    p = skia.Paint(AntiAlias=True, Color=col(c_, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w)
    p.setStrokeCap(skia.Paint.kRound_Cap)
    p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def shape(c, path, fill, ow, outline=INK, a=1.0):
    c.drawPath(path, fillp(fill, a))
    if ow:
        c.drawPath(path, strokep(outline, ow))


def oval(cx, cy, rx, ry):
    p = skia.Path()
    p.addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry))
    return p


def poly_path(pts):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    p.close()
    return p


def sparkle(c, x, y, r, a, color="#ffffff"):
    if a <= 0.02:
        return
    p = skia.Path()
    p.moveTo(x, y - r)
    p.quadTo(x, y, x + r, y)
    p.quadTo(x, y, x, y + r)
    p.quadTo(x, y, x - r, y)
    p.quadTo(x, y, x, y - r)
    p.close()
    c.drawPath(p, fillp(color, a))


# ---------------------------------------------------------------- characters
# All four designs are original: colours and props come from the object each
# one stands for (Jupiter's bands and red spot, Earth's oceans and clouds,
# a brass gear clip, steel glasses and a gear badge).
CAST = {
    # Space Explainer
    "jupiter": dict(skin="#ffe3cf", skin_sh="#f2c2a6", hair="#f3dfb8", hair_sh="#d9b98a", stripes=["#c98a5a", "#8d5a3b"],
                    eye_top="#6b3510", eye_bot="#f0a030", male=True, coat="#a0613c", coat_sh="#7a4529", trim="#f2dcb5",
                    brooch="#d8483a", calm=True),
    "earth": dict(skin="#ffe6d6", skin_sh="#f4c4ae", hair="#3d7fe0", hair_sh="#2a5db0", spots="#4cbf6a",
                  eye_top="#155e4a", eye_bot="#5fd3a0", male=False, coat="#5fb4ff", coat_sh="#3d8fe0", trim="#ffffff",
                  cloud=True),
    "saturn": dict(skin="#ffe6d6", skin_sh="#f2c4ae", hair="#f1d98f", hair_sh="#cfae5c", stripes=["#e2c27a", "#b8934a"],
                   eye_top="#5a4210", eye_bot="#e8c050", male=False, coat="#c9a24f", coat_sh="#a07c34", trim="#fff4d6",
                   ring="#e9dcb4"),
    "mars": dict(skin="#ffe3cf", skin_sh="#f2c2a6", hair="#d0532b", hair_sh="#9c3618", spots="#8a2c12",
                 eye_top="#5a1606", eye_bot="#ff8a4a", male=True, coat="#7a2d1a", coat_sh="#5a1e10", trim="#f0b48a",
                 brooch="#ffffff"),
    "moon": dict(skin="#fff0e6", skin_sh="#f2d2c2", hair="#d8d8de", hair_sh="#a6a6b0", spots="#b8b8c2",
                 eye_top="#3a3a52", eye_bot="#a8b0d8", male=False, coat="#6c6f86", coat_sh="#50526a", trim="#e8e8f0",
                 calm=True),
    "sun": dict(skin="#ffe3cf", skin_sh="#f2c2a6", hair="#ffc23a", hair_sh="#f08a1a", eye_top="#8a3a00", eye_bot="#ffd050",
                male=True, coat="#f06a1a", coat_sh="#c24c0c", trim="#fff1b0", brooch="#ffe680", rays="#ffd23f"),
    # Mechanism Explainer
    "small-gear": dict(skin="#ffe3cf", skin_sh="#f2c2a6", hair="#ff8a2a", hair_sh="#d9641a", eye_top="#7a2e05",
                       eye_bot="#ffb347", male=False, coat="#ff9f1c", coat_sh="#d97c0c", trim="#5a3a22",
                       gearclip="#e0b040"),
    "big-gear": dict(skin="#ffe6d6", skin_sh="#f2c4ae", hair="#8aa2c4", hair_sh="#62799e", eye_top="#1d3a66",
                     eye_bot="#7fb0f0", male=True, coat="#34466e", coat_sh="#24324f", trim="#aab8c6", glasses=True,
                     badge="#aab8c6", calm=True),
}


def bangs(tips, valley, side=1.12, side_y=-0.32, top=-2.0):
    """Head cap plus pointed front locks; tips run right to left as (x, y)."""
    p = skia.Path()
    p.moveTo(-side, side_y)
    p.cubicTo(-side * 1.12, top, side * 1.12, top, side, side_y)
    px, py = side, side_y
    for i, (tx, ty) in enumerate(tips):
        p.quadTo(px, (py + ty) / 2, tx, ty)
        nx = (tx + tips[i + 1][0]) / 2 if i + 1 < len(tips) else -side
        ny = valley if i + 1 < len(tips) else side_y
        p.quadTo(nx, (ny + ty) / 2, nx, ny)
        px, py = nx, ny
    p.close()
    return p


def face_path():
    p = skia.Path()
    p.moveTo(-1.0, -0.55)
    p.cubicTo(-1.02, 0.05, -0.92, 0.45, -0.6, 0.8)
    p.cubicTo(-0.4, 1.0, -0.15, 1.12, 0.0, 1.18)
    p.cubicTo(0.15, 1.12, 0.4, 1.0, 0.6, 0.8)
    p.cubicTo(0.92, 0.45, 1.02, 0.05, 1.0, -0.55)
    p.cubicTo(0.9, -1.2, -0.9, -1.2, -1.0, -0.55)
    p.close()
    return p


def body_path():
    p = skia.Path()
    p.moveTo(-0.45, 1.45)
    p.cubicTo(-1.2, 1.5, -1.95, 1.75, -2.15, 2.6)
    p.lineTo(-2.45, 7.2)
    p.lineTo(2.45, 7.2)
    p.lineTo(2.15, 2.6)
    p.cubicTo(1.95, 1.75, 1.2, 1.5, 0.45, 1.45)
    p.close()
    return p


def eye(c, cd, ex, ey, d, openness, ow):
    """d = -1 for the character's right eye (left of screen), +1 for the other."""
    ew = 0.27
    eh = (0.2 if cd["male"] else 0.29)
    if openness < 0.25:
        p = skia.Path()
        p.moveTo(ex - ew, ey)
        p.quadTo(ex, ey + eh * 0.55, ex + ew, ey)
        c.drawPath(p, strokep(INK, ow * 1.6))
        return
    ry = eh * openness
    sc = oval(ex, ey, ew, ry)
    c.drawPath(sc, fillp("#ffffff"))
    c.save()
    c.clipPath(sc, doAntiAlias=True)
    iris = oval(ex - d * 0.02, ey + ry * 0.08, ew * 0.72, eh * 0.95)
    sh = skia.GradientShader.MakeLinear([skia.Point(0, ey - eh), skia.Point(0, ey + eh)], [col(cd["eye_top"]), col(cd["eye_bot"])])
    c.drawPath(iris, skia.Paint(AntiAlias=True, Shader=sh))
    c.drawPath(iris, strokep(cd["eye_top"], ow * 0.6))
    c.drawPath(oval(ex - d * 0.02, ey + ry * 0.12, ew * 0.3, eh * 0.45), fillp(cd["eye_top"]))
    c.drawPath(oval(ex - d * 0.02 - ew * 0.32, ey - eh * 0.38, ew * 0.26, eh * 0.24), fillp("#ffffff"))
    c.drawPath(oval(ex - d * 0.02 + ew * 0.28, ey + eh * 0.42, ew * 0.11, eh * 0.1), fillp("#ffffff", 0.9))
    if cd.get("calm"):
        # half-lidded: the upper lid sits lower over the iris
        c.drawRect(skia.Rect.MakeLTRB(ex - ew * 1.2, ey - eh * 1.3, ex + ew * 1.2, ey - ry * 0.45), fillp(cd["skin"]))
    c.restore()
    lid_y = ey - ry * (0.45 if cd.get("calm") else 0.92)
    p = skia.Path()
    p.moveTo(ex - d * ew * 1.0, lid_y + eh * 0.25)
    p.cubicTo(ex - d * ew * 0.5, lid_y - eh * 0.25, ex + d * ew * 0.5, lid_y - eh * 0.25, ex + d * ew * 1.12, lid_y + eh * 0.05)
    c.drawPath(p, strokep(INK, ow * 2.2))
    # lash flick at the outer corner
    fx = ex + d * ew * 1.12
    c.drawPath(poly_path([(fx, lid_y + eh * 0.05), (fx + d * 0.1, lid_y - eh * 0.2), (fx - d * 0.02, lid_y - eh * 0.12)]), fillp(INK))
    p = skia.Path()
    p.moveTo(ex + d * ew * 0.2, ey + ry * 0.98)
    p.quadTo(ex + d * ew * 0.75, ey + ry * 0.92, ex + d * ew * 0.95, ey + ry * 0.55)
    c.drawPath(p, strokep(INK, ow * 0.7))


def character(c, who, cx, cy, s, t, talk=0.0, blink=(), tilt=0.0, flip=False):
    """Bust portrait with its face centre at (cx, cy) and s pixels per face half-width."""
    cd = CAST[who]
    ow = 3.0 / s
    c.save()
    c.translate(cx, cy)
    c.rotate(tilt)
    c.scale(-s if flip else s, s)
    male = cd["male"]
    if cd.get("rays"):
        for k in range(9):
            a = math.pi * (1.1 + 0.8 * k / 8) + 0.05 * math.sin(t * 2 + k)
            tip = (1.95 * math.cos(a), -0.6 + 1.85 * math.sin(a))
            base = [(1.2 * math.cos(a - 0.16), -0.6 + 1.2 * math.sin(a - 0.16)),
                    (1.2 * math.cos(a + 0.16), -0.6 + 1.2 * math.sin(a + 0.16))]
            shape(c, poly_path([base[0], tip, base[1]]), cd["rays"], ow)
    # back hair
    p = skia.Path()
    if male:
        p.moveTo(-1.12, -0.5)
        p.cubicTo(-1.3, 0.2, -1.25, 0.7, -1.0, 1.0)
        p.lineTo(1.0, 1.0)
        p.cubicTo(1.25, 0.7, 1.3, 0.2, 1.12, -0.5)
    else:
        p.moveTo(-1.15, -0.6)
        p.cubicTo(-1.4, 0.6, -1.45, 1.6, -1.2, 2.35)
        p.lineTo(1.2, 2.35)
        p.cubicTo(1.45, 1.6, 1.4, 0.6, 1.15, -0.6)
    p.cubicTo(1.25, -2.15, -1.25, -2.15, -1.15 if not male else -1.12, -0.6 if not male else -0.5)
    p.close()
    shape(c, p, cd["hair_sh"], ow)
    # body: jacket, collar and props
    bp = body_path()
    shape(c, bp, cd["coat"], ow)
    c.save()
    c.clipPath(bp, doAntiAlias=True)
    c.drawPath(poly_path([(0.6, 1.3), (2.6, 2.0), (2.8, 7.4), (0.9, 7.4)]), fillp(cd["coat_sh"]))
    c.restore()
    neck = poly_path([(-0.3, 0.8), (-0.32, 1.62), (0.32, 1.62), (0.3, 0.8)])
    shape(c, neck, cd["skin"], ow)
    c.drawPath(poly_path([(-0.31, 0.95), (0.31, 0.95), (0.32, 1.3), (-0.32, 1.22)]), fillp(cd["skin_sh"]))
    collar = skia.Path()
    collar.moveTo(-0.62, 1.38)
    collar.lineTo(0.0, 2.15)
    collar.lineTo(0.62, 1.38)
    collar.lineTo(0.95, 1.55)
    collar.lineTo(0.15, 2.6)
    collar.lineTo(-0.15, 2.6)
    collar.lineTo(-0.95, 1.55)
    collar.close()
    shape(c, collar, cd["trim"], ow)
    if cd.get("brooch"):
        shape(c, oval(0.0, 2.05, 0.2, 0.13), cd["brooch"], ow)
        c.drawPath(oval(-0.06, 2.0, 0.07, 0.035), fillp("#ffffff", 0.7))
    if cd.get("badge"):
        c.save()
        g = gear_outline(-1.15, 2.85, 0.22, 8, t * 1.2, 0.07)
        shape(c, poly_path([tuple(q) for q in g]), cd["badge"], ow)
        c.drawPath(oval(-1.15, 2.85, 0.07, 0.07), fillp(cd["coat"]))
        c.restore()
    if cd.get("gearclip") is None and cd.get("cloud"):
        shape(c, oval(1.1, 2.6, 0.16, 0.16), "#c9ccd6", ow)   # a small Moon pin
        c.drawPath(oval(1.06, 2.56, 0.04, 0.04), fillp("#9aa0ae"))
    if cd.get("gearclip"):
        # a pocket with a wrench patch on the jacket
        shape(c, poly_path([(0.9, 2.7), (1.6, 2.6), (1.65, 3.25), (0.95, 3.35)]), cd["coat_sh"], ow)
    # face
    fp = face_path()
    shape(c, fp, cd["skin"], ow)
    # shadow the bangs cast on the forehead
    tips = ([(0.98, 0.05), (0.62, -0.18), (0.28, 0.02), (-0.08, -0.2), (-0.42, 0.0), (-0.75, -0.15), (-1.0, 0.12)] if male else
            [(1.0, 0.3), (0.66, -0.06), (0.3, 0.06), (-0.04, -0.14), (-0.36, 0.06), (-0.7, -0.04), (-1.02, 0.32)])
    valley = -0.5 if male else -0.42
    c.save()
    c.clipPath(fp, doAntiAlias=True)
    c.save()
    c.translate(0.03, 0.12)
    c.drawPath(bangs(tips, valley), fillp(cd["skin_sh"]))
    c.restore()
    c.restore()
    # blush, eyes, brows, nose, mouth
    for d in (-1, 1):
        c.drawPath(oval(d * 0.56, 0.47, 0.17, 0.07), fillp("#ff8fa8", 0.45))
        for k in range(3):
            x = d * 0.56 + (k - 1) * 0.07
            c.drawLine(x + 0.03, 0.43, x - 0.02, 0.51, strokep("#ff6f8f", ow * 0.5, 0.7))
    openness = 1.0
    for b0 in blink:
        if b0 <= t < b0 + 0.12:
            openness = 0.1
        elif b0 + 0.12 <= t < b0 + 0.18:
            openness = 0.6
    for d in (-1, 1):
        eye(c, cd, d * 0.43, 0.12, d, openness, ow)
        bp_ = skia.Path()
        by = -0.26 if male else -0.3
        bp_.moveTo(d * 0.2, by + 0.02)
        bp_.quadTo(d * 0.42, by - 0.1, d * 0.68, by + 0.02)
        c.drawPath(bp_, strokep(cd["hair_sh"] if not male else INK, ow * (1.4 if male else 1.0)))
    c.drawLine(0.03, 0.5, 0.0, 0.55, strokep(cd["skin_sh"], ow * 1.2))
    if talk > 0.05:
        m = skia.Path()
        m.moveTo(-0.13, 0.76)
        m.quadTo(0.0, 0.74, 0.13, 0.76)
        m.quadTo(0.1, 0.76 + 0.22 * talk, 0.0, 0.77 + 0.24 * talk)
        m.quadTo(-0.1, 0.76 + 0.22 * talk, -0.13, 0.76)
        m.close()
        shape(c, m, "#8a2b3a", ow * 0.8)
        c.save()
        c.clipPath(m, doAntiAlias=True)
        c.drawPath(oval(0.0, 0.78 + 0.22 * talk, 0.09, 0.07), fillp("#ff8a9a"))
        c.restore()
    else:
        m = skia.Path()
        m.moveTo(-0.11, 0.77)
        m.quadTo(0.0, 0.85, 0.11, 0.77)
        c.drawPath(m, strokep(INK, ow * 0.9))
    if cd.get("glasses"):
        for d in (-1, 1):
            c.drawPath(oval(d * 0.43, 0.12, 0.33, 0.27), strokep(INK, ow * 1.1))
            c.drawLine(d * 0.43 - 0.18, 0.02, d * 0.43 - 0.06, -0.06, strokep("#ffffff", ow * 1.2, 0.8))
        c.drawLine(-0.1, 0.08, 0.1, 0.08, strokep(INK, ow * 1.1))
    # front hair: cap and bangs, with stripes or patches for the planets
    hp = bangs(tips, valley)
    shape(c, hp, cd["hair"], 0)
    c.save()
    c.clipPath(hp, doAntiAlias=True)
    if cd.get("stripes"):
        for k, yy in enumerate((-1.48, -1.2, -0.95, -0.7, -0.42, -0.15)):
            wave = skia.Path()
            wave.moveTo(-1.4, yy)
            for i in range(8):
                x0 = -1.4 + i * 0.35
                wave.quadTo(x0 + 0.17, yy + (0.05 if i % 2 else -0.05), x0 + 0.35, yy)
            wave.lineTo(1.4, yy + 0.11)
            wave.lineTo(-1.4, yy + 0.11)
            wave.close()
            c.drawPath(wave, fillp(cd["stripes"][k % 2], 0.85))
    if cd.get("spots"):
        for (x, y, rx, ry) in ((-0.55, -1.3, 0.3, 0.17), (0.4, -1.05, 0.24, 0.22), (0.78, -0.4, 0.15, 0.24), (-0.2, -0.6, 0.18, 0.11)):
            c.drawPath(oval(x, y, rx, ry), fillp(cd["spots"]))
    c.drawPath(oval(0.0, -0.05, 1.6, 0.42), fillp(cd["hair_sh"], 0.55))  # shade near the tips
    # the shine band across the top of the head
    ring = skia.Path()
    ring.moveTo(-0.85, -1.3)
    ring.quadTo(0.0, -1.62, 0.85, -1.3)
    ring.lineTo(0.66, -1.17)
    for i in range(6):
        x = 0.66 - (i + 1) * 0.22
        ring.lineTo(x + 0.1, -1.23 if i % 2 else -1.1)
    ring.lineTo(-0.85, -1.3)
    ring.close()
    c.drawPath(ring, fillp("#ffffff", 0.55))
    c.restore()
    c.drawPath(hp, strokep(INK, ow))
    if cd.get("ring"):
        band = skia.Path()
        band.addOval(skia.Rect.MakeLTRB(-1.75, -1.42, 1.75, -0.98))
        # Tilted like the planet's rings, so it reads as a ring, not a halo.
        band.transform(skia.Matrix.RotateDeg(-12, skia.Point(0, -1.2)))
        c.drawPath(band, strokep(INK, ow * 2 + 0.16))
        c.drawPath(band, strokep(cd["ring"], 0.16))
        c.drawPath(band, strokep(cd["hair_sh"], 0.04))
    # side locks frame the face
    for d in (-1, 1):
        lk = skia.Path()
        lk.moveTo(d * 1.08, -0.45)
        lk.quadTo(d * 1.24, 0.35, d * 0.98, 1.15 if not male else 0.55)
        lk.quadTo(d * 0.94, 0.45, d * 0.8, -0.2)
        lk.close()
        shape(c, lk, cd["hair"], ow)
    # a single stray strand on top
    ah = skia.Path()
    ah.moveTo(0.02, -1.5)
    ah.cubicTo(0.08, -1.92, 0.46, -2.0, 0.52, -1.78)
    ah.cubicTo(0.36, -1.86, 0.2, -1.78, 0.14, -1.48)
    ah.close()
    shape(c, ah, cd["hair"], ow)
    if cd.get("cloud"):
        for (x, y, r) in ((-0.98, -1.12, 0.17), (-0.79, -1.27, 0.2), (-0.59, -1.17, 0.16)):
            c.drawPath(oval(x, y, r, r * 0.9), strokep(INK, ow * 2))
        for (x, y, r) in ((-0.98, -1.12, 0.17), (-0.79, -1.27, 0.2), (-0.59, -1.17, 0.16)):
            c.drawPath(oval(x, y, r, r * 0.9), fillp("#ffffff"))
    if cd.get("gearclip"):
        g = gear_outline(0.84, -1.18, 0.2, 8, -t * 2.5, 0.07)
        shape(c, poly_path([tuple(q) for q in g]), cd["gearclip"], ow)
        c.drawPath(oval(0.84, -1.18, 0.07, 0.07), fillp(cd["hair_sh"]))
    c.restore()


# ---------------------------------------------------------------- the layout
# The scene plays on a screen in the upper half, at this scale. The screen
# shows the stage and a little above and below it, where some scenes draw
# their top labels and lowest parts. The characters stand below it, the speech bubble between,
# and the faces stay above TikTok's caption area.
SCALE = 0.6
SHOWN = (STAGE_TOP - 60, STAGE_BOTTOM + 50)   # the full-frame rows the screen shows
SCREEN = skia.Rect.MakeLTRB(W / 2 - W * SCALE / 2, 460,
                            W / 2 + W * SCALE / 2, 460 + (SHOWN[1] - SHOWN[0]) * SCALE)
CREDIT_Y = SCREEN.bottom() + 40        # the source and imagery lines, under the screen
BUBBLE = (1062, 1134)                  # top and bottom of the speech bubble
FACE_Y, FACE_S = 1362, 100             # face centre and half-width, pixels
SEATS = (300, 780)                     # face centre x of the left and right character
ROOM = {"science": ("#1d1546", "#5a3a86"), "mechanism": ("#ffd9ec", "#c9d3ff")}
SAY = "#d9336b"                        # the word being spoken, in the bubble


def room(c, kind, t):
    """The backdrop behind the screen and the characters."""
    top, bottom = ROOM[kind]
    sh = skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, 1920)], [col(top), col(bottom)])
    c.drawRect(skia.Rect.MakeWH(W, 1920), skia.Paint(Shader=sh))
    rng = np.random.default_rng(7)
    for _ in range(26):
        x, y, r = rng.uniform(0, W), rng.uniform(0, 1920), rng.uniform(6, 16)
        a = 0.25 + 0.35 * (0.5 + 0.5 * math.sin(t * 1.6 + x))
        _sparkle(c, x, y, r, a, "#ffffff")


def _sparkle(c, x, y, r, a, color):
    p = skia.Path()
    p.moveTo(x, y - r)
    p.quadTo(x, y, x + r, y)
    p.quadTo(x, y, x, y + r)
    p.quadTo(x, y, x - r, y)
    p.quadTo(x, y, x, y - r)
    p.close()
    c.drawPath(p, fillp(color, a))


def on_screen(c, draw):
    """Run draw(c) with the full-frame scene shrunk onto the screen."""
    rr = skia.RRect.MakeRectXY(SCREEN, 34, 34)
    c.save()
    c.clipRRect(rr, doAntiAlias=True)
    c.translate(W / 2, SCREEN.centerY())
    c.scale(SCALE, SCALE)
    c.translate(-W / 2, -(SHOWN[0] + SHOWN[1]) / 2)
    draw(c)
    c.restore()
    c.drawRRect(rr, strokep(INK, 9))
    c.drawRRect(rr, strokep("#ffffff", 3, 0.8))


def speaker_of(topic, beat):
    cast = topic["cast"]
    return topic["beats"][beat].get("speaker") or cast[beat % 2]


def _current(chunks, t):
    """The caption chunk on screen at t, as the render's captions time it."""
    for k, ch in enumerate(chunks):
        start = ch[0]["start"]
        end = chunks[k + 1][0]["start"] if k + 1 < len(chunks) else ch[-1]["end"] + 0.6
        end = min(end, ch[-1]["end"] + 0.6)
        if start <= t < end:
            return ch
    return None


def _talk(chunk, t):
    """How open the speaking mouth is: it moves only while a word sounds."""
    if not chunk or not any(w["start"] <= t < w["end"] for w in chunk):
        return 0.0
    return 0.35 + 0.65 * abs(math.sin(t * math.tau * 3.5))


def cast_layer(c, topic, t, chunks=(), still=False):
    """Both characters, the speaker animated, and the speech bubble holding
    the words being spoken (the captions, in this style)."""
    chunk = None if still else _current(chunks, t)
    who_talks = speaker_of(topic, chunk[0]["beat"]) if chunk else None
    for side, who in enumerate(topic["cast"]):
        talk = _talk(chunk, t) if who == who_talks else 0.0
        # Blinks at fixed, uneven moments, different for each side.
        blinks = [b + side * 1.3 for b in np.arange(0.8, 400, 3.7)]
        bob = 5 * math.sin(t * 1.7 + side * 2.0)
        lean = (0.035 if side == 0 else -0.035) if who == who_talks else 0.0
        character(c, who, SEATS[side], FACE_Y + bob, FACE_S, t, talk=talk, blink=blinks,
                  tilt=math.degrees(lean), flip=side == 1)
    if chunk:
        _speech(c, chunk, t, SEATS[topic["cast"].index(who_talks)])


def _speech(c, chunk, t, x_speaker):
    f = font("black", 54)
    words = [w["w"] for w in chunk]
    widths = [f.measureText(w + " ") for w in words]
    text_w = sum(widths) - f.measureText(" ")
    half = text_w / 2 + 36
    cx = min(max(x_speaker, SAFE_LEFT + half), SAFE_RIGHT - half)
    y0, y1 = BUBBLE
    tail = poly_path([(x_speaker - 20, y1 - 4), (x_speaker, y1 + 30), (x_speaker + 20, y1 - 4)])
    r = skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(cx - half, y0, cx + half, y1), 30, 30)
    c.drawPath(tail, strokep(INK, 7))
    c.drawRRect(r, strokep(INK, 7))
    c.drawPath(tail, fillp("#ffffff"))
    c.drawRRect(r, fillp("#ffffff"))
    x = cx - text_w / 2
    base = (y0 + y1) / 2 + 54 * 0.36
    for w, ww in zip(chunk, widths):
        on = w["start"] <= t < w["end"] + 0.05
        c.drawString(w["w"], x, base, f, fillp(SAY if on else INK))
        x += ww
