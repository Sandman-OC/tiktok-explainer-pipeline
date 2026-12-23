"""Planets, moons and the Sun. With imagery switched on (see imagery.py) each
body wears its real surface map, credited on screen; otherwise it is a flat
stylised drawing with simple shading. With 3D planets switched on as well
(see planets3d.py), a body with a map is a Blender render of a lit ball."""
import math
import random

import skia

from . import imagery, planets3d
from .draw import draw_image, paint, rgb, sprite

STYLE = {
    "sun": ("#fff4c2", "#ffb534", "#ff7a1a"),
    "mercury": ("#c9c2b8", "#8f877e", "#5b554f"),
    "venus": ("#f7e3b0", "#d9b46a", "#9c7a3c"),
    "earth": ("#6fc3ff", "#2a76d2", "#123a7a"),
    "moon": ("#e6e6e6", "#a9a9a9", "#6b6b6b"),
    "mars": ("#f0a070", "#c4562b", "#7a2d14"),
    "jupiter": ("#f3dcc0", "#d2a679", "#8c5a34"),
    "saturn": ("#f6e7b8", "#d8bd78", "#9b7f3e"),
    "uranus": ("#d8fbff", "#8fdde6", "#4a9aa8"),
    "neptune": ("#9cc0ff", "#3f6fe0", "#1d3a8f"),
}

_rnd = random.Random(11)
# Continents for the Earth icon: blobs in unit-circle coordinates, with a
# longitude so they can turn with the planet.
_CONTINENTS = [(_rnd.uniform(0, math.tau), _rnd.uniform(-0.6, 0.6), _rnd.uniform(0.18, 0.38))
               for _ in range(7)]
_CRATERS = [(_rnd.uniform(-0.7, 0.7), _rnd.uniform(-0.7, 0.7), _rnd.uniform(0.05, 0.16))
            for _ in range(9)]


# Sprites are painted at this radius once and stretched to any size, because
# skia-python's gradient shaders are too slow to fill every frame.
_R = 256


def _sphere(body):
    def painter(c):
        light, mid, dark = STYLE[body]
        shader = skia.GradientShader.MakeRadial(
            skia.Point(_R * 0.65, _R * 0.65), _R * 1.45,
            [rgb(light), rgb(mid), rgb(dark)], [0.0, 0.55, 1.0])
        c.drawRect(skia.Rect(0, 0, 2 * _R, 2 * _R), skia.Paint(Shader=shader))
    return sprite(("sphere", body), 2 * _R, 2 * _R, painter)


def _shade():
    def painter(c):
        shader = skia.GradientShader.MakeLinear(
            [skia.Point(0, 0), skia.Point(2 * _R, 2 * _R)],
            [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 150)], [0, 0.55, 1])
        c.drawRect(skia.Rect(0, 0, 2 * _R, 2 * _R), skia.Paint(Shader=shader))
    return sprite("shade", 2 * _R, 2 * _R, painter)


_GLOW = 1.6  # glow sprite half-width, in body radii


def _glow():
    def painter(c):
        g = paint(rgb("#ffb534", 0.55))
        g.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, _R * 0.18))
        c.drawCircle(_R * _GLOW, _R * _GLOW, _R * 1.04, g)
    n = int(2 * _R * _GLOW)
    return sprite("glow", n, n, painter)


def draw_body(c: skia.Canvas, body: str, x: float, y: float, r: float,
              spin: float = 0.0, alpha: float = 1.0, ring_tilt: float = 0.42):
    """Draw `body` centred at (x, y) with radius r pixels. `spin` turns
    surface features (radians); ring_tilt is the ring ellipse's height/width."""
    if r < 0.4 or alpha <= 0:
        return
    if alpha < 1:
        c.saveLayerAlpha(None, int(alpha * 255))
    if body == "saturn":
        _rings(c, x, y, r, ring_tilt, back=True)
    if body == "sun":
        draw_image(c, _glow(), skia.Rect(x - r * _GLOW, y - r * _GLOW, x + r * _GLOW, y + r * _GLOW))
    box = skia.Rect(x - r, y - r, x + r, y + r)
    c.save()
    c.clipPath(skia.Path.Circle(x, y, r), doAntiAlias=True)
    if imagery.enabled() and planets3d.enabled() and planets3d.has(body):
        draw_image(c, planets3d.picture(body, spin), box)
    elif imagery.enabled() and imagery.available(body):
        draw_image(c, imagery.sphere(body, r, spin), box)
        if body != "sun":
            draw_image(c, _shade(), box)
    else:
        _drawn_surface(c, body, x, y, r, spin, box)
    c.restore()
    if body == "saturn":
        _rings(c, x, y, r, ring_tilt, back=False)
    if alpha < 1:
        c.restore()


def _drawn_surface(c, body, x, y, r, spin, box):
    draw_image(c, _sphere(body), box)
    if r > 3:
        if body == "earth":
            p = paint(rgb("#3f9b4b", 0.9))
            for lon, lat, size in _CONTINENTS:
                a = (lon + spin) % math.tau
                if math.cos(a) > -0.2:
                    cx = x + r * math.sin(a) * math.cos(lat)
                    c.drawOval(skia.Rect.MakeXYWH(cx - r * size * max(0.25, math.cos(a)),
                                                  y + r * lat - r * size * 0.7,
                                                  2 * r * size * max(0.25, math.cos(a)),
                                                  1.4 * r * size), p)
            c.drawOval(skia.Rect.MakeXYWH(x - r, y - r * 1.08, 2 * r, r * 0.35), paint(rgb("#ffffff", 0.85)))
        elif body in ("jupiter", "saturn", "venus"):
            bands = 9 if body == "jupiter" else 6
            for i in range(bands):
                yy = y - r + (i + 0.5) * 2 * r / bands
                col = rgb("#8c5a34", 0.28) if i % 2 else rgb("#fff3dd", 0.22)
                c.drawRect(skia.Rect(x - r, yy - r / bands * 0.6, x + r, yy + r / bands * 0.6), paint(col))
            if body == "jupiter":
                a = (spin % math.tau)
                if math.cos(a) > -0.1:
                    sx = x + r * 0.75 * math.sin(a)
                    w = r * 0.32 * max(0.2, math.cos(a))
                    c.drawOval(skia.Rect.MakeXYWH(sx - w, y + r * 0.28 - r * 0.1, 2 * w, r * 0.2),
                               paint(rgb("#c1442e", 0.95)))
        elif body in ("moon", "mercury"):
            for cx, cy, cr in _CRATERS:
                c.drawCircle(x + cx * r, y + cy * r, cr * r, paint(rgb("#000000", 0.13)))
        elif body == "mars":
            for cx, cy, cr in _CRATERS[:5]:
                c.drawCircle(x + cx * r, y + cy * r, cr * r * 1.6, paint(rgb("#6b2410", 0.25)))
            c.drawOval(skia.Rect.MakeXYWH(x - r * 0.4, y - r * 1.02, r * 0.8, r * 0.22), paint(rgb("#ffffff", 0.8)))
        # Night side, so every body reads as a ball lit from the upper left.
        draw_image(c, _shade(), box)


def _rings(c, x, y, r, tilt, back):
    """Saturn's rings as ellipses; the back half is drawn before the planet."""
    c.save()
    if back:
        c.clipRect(skia.Rect(x - 3 * r, y - 3 * r, x + 3 * r, y))
    else:
        c.clipRect(skia.Rect(x - 3 * r, y, x + 3 * r, y + 3 * r))
    for inner, outer, col in ((1.25, 1.55, "#d8c08a"), (1.6, 2.2, "#efe0b5"), (2.25, 2.35, "#bfa774")):
        mid, width = (inner + outer) / 2 * r, (outer - inner) * r
        # Seen edge-on the rings shrink to a thin line, as they do in reality.
        p = paint(rgb(col, 0.9), stroke=width * min(1.0, tilt / 0.3) + max(0.8, r * 0.012))
        c.drawOval(skia.Rect(x - mid, y - mid * tilt, x + mid, y + mid * tilt), p)
    c.restore()
