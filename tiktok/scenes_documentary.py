"""Scenes of the wildcard-documentary style: the topic told as a hushed wildlife
film, in needle-felted pictures from assets/felt moved about in code. A comet
for Space Explainer, a robot vacuum for Mechanism Explainer.

What the facts fix, and the pictures keep:
- A comet's gas tail points straight away from the Sun and its dust tail lags
  behind along the orbit. Both are longest close to the Sun.
- A flash of the vacuum's laser takes as long as its path is long, map dots lie
  where the beam meets something, and no wheel passes the top of the stairs.
"""
import math

import skia

from .config import H, W
from .draw import clamp, draw_text, ease, ease_out, font, label, lerp, paint, phase, quiet, rgb, text_width
from .paper import background, by_hand, picture, prop, scatter, sheet, width, wobble

STAGE_X = W / 2 - 50        # middle of the part TikTok's buttons leave clear
CREAM, WOOL, DUST, GAS = "#fff4dc", "#efe9f5", "#ffd9a0", "#6db8ff"
LASER = "#ff4b4b"


def plate(c, t, name, line):
    """The film's caption: a name, and a line that may be bad Latin."""
    shown = ease_out(phase(t, 0.2, 0.6))
    if quiet() or shown <= 0:
        return
    # A soft dark patch, so that the words read over orange walls and pale stars.
    wide = max(text_width(name, font("serif_bold", 62)), text_width(line, font("semibold", 36))) / 2 + 20
    c.drawRect(skia.Rect(STAGE_X - wide, 500, STAGE_X + wide, 618),
               skia.Paint(AntiAlias=True, Color=rgb("#0a0610", 0.62 * shown),
                          MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 26)))
    draw_text(c, name, STAGE_X, 540, font("serif_bold", 62), rgb(CREAM, shown))
    c.drawLine(STAGE_X - 150 * shown, 562, STAGE_X + 150 * shown, 562, paint(rgb(CREAM, 0.8 * shown), 3))
    draw_text(c, line, STAGE_X, 608, font("semibold", 36), rgb("#ffcf7a", shown))


def _fibre(c, points, color, alpha, thick=2.4):
    path = skia.Path()
    path.moveTo(*points[0])
    for a, b in zip(points[1:], points[2:]):
        path.quadTo(*a, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    path.lineTo(*points[-1])
    c.drawPath(path, paint(rgb(color, alpha), thick))


def wool(c, spine, start, end, color, t, fibres=70, alpha=0.5):
    """Loose fibres along a line of points, `start` pixels either side of it at
    one end and `end` at the other."""
    if len(spine) < 3:
        return
    sides = []
    for k, (x, y) in enumerate(spine):
        (ax, ay), (bx, by) = spine[max(0, k - 1)], spine[min(len(spine) - 1, k + 1)]
        d = math.hypot(bx - ax, by - ay) or 1
        sides.append((-(by - ay) / d, (bx - ax) / d))
    last = len(spine) - 1
    edge = [(lerp(start, end, k / last) * 0.8, k) for k in range(last + 1)]
    haze = skia.Path()
    haze.addPoly([skia.Point(spine[k][0] + sides[k][0] * w, spine[k][1] + sides[k][1] * w) for w, k in edge]
                 + [skia.Point(spine[k][0] - sides[k][0] * w, spine[k][1] - sides[k][1] * w) for w, k in edge[::-1]], True)
    c.drawPath(haze, skia.Paint(AntiAlias=True, Color=rgb(color, 0.3 * alpha), MaskFilter=skia.MaskFilter.MakeBlur(
        skia.kNormal_BlurStyle, max(2.0, start * 0.35))))
    for k in range(fibres):
        side = 2 * scatter(k, 1) - 1
        first = min(last - 2, int(scatter(k, 2) ** 2 * last * 0.7))
        stop = max(first + 2, int(last * (0.55 + 0.45 * scatter(k, 3))))
        pts = []
        for j in range(first, stop + 1):
            u = j / last
            off = side * lerp(start, end, u) + 5 * math.sin(j * 0.9 + k + t * 3) * u
            pts.append((spine[j][0] + sides[j][0] * off, spine[j][1] + sides[j][1] * off))
        _fibre(c, pts, color, alpha * (0.5 + 0.5 * scatter(k, 4)))


def fluff(c, x, y, r, t, color=WOOL, fibres=110, inner=0.25, alpha=0.5):
    """A round fuzzy cloud of short curled fibres."""
    if r <= 2:
        return
    glow = skia.Paint(AntiAlias=True, Color=rgb(color, 0.5), MaskFilter=skia.MaskFilter.MakeBlur(
        skia.kNormal_BlurStyle, r * 0.22))
    c.drawCircle(x, y, r * 0.8, glow)
    for k in range(fibres):
        a = k * 2.39996 + 0.1 * math.sin(t * 1.7 + k)
        near, far = r * (inner + 0.25 * scatter(k, 5)), r * (0.8 + 0.28 * scatter(k, 6))
        bend = 1.3 * (scatter(k, 7) - 0.5)
        _fibre(c, [(x + near * math.cos(a), y + near * math.sin(a)),
                   (x + (near + far) / 2 * math.cos(a + bend), y + (near + far) / 2 * math.sin(a + bend)),
                   (x + far * math.cos(a + bend * 0.4), y + far * math.sin(a + bend * 0.4))],
               color, alpha * (0.4 + 0.6 * scatter(k, 8)))


def binoculars(c, x, y, r=350):
    """The view through a pair of binoculars held not quite still."""
    dark = skia.Path()
    dark.addRect(skia.Rect(0, 0, W, H))
    eyes = skia.Path()
    for side in (-1, 1):
        eyes.addCircle(x + side * 170, y, r)
    dark = skia.Op(dark, eyes, skia.PathOp.kDifference_PathOp)
    c.drawPath(dark, skia.Paint(AntiAlias=True, Color=rgb("#07060c"),
                                MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 9)))


# How low the rug's tips reach, and how far down something among them stands.
GRASS = 985


def grass(c, t, dur, y=GRASS):
    """The front of the rug again, over whatever stands in it."""
    path = skia.Path()
    path.moveTo(0, H)
    for k in range(0, 91):
        x = k * 12
        tip = 58 * scatter(k, 11) if k % 2 else -8
        path.lineTo(x + 5 * math.sin(t * 1.5 + k * 0.3), y + 34 - tip)
    path.lineTo(W, H)
    path.close()
    c.save()
    c.clipPath(path, skia.ClipOp.kIntersect, True)
    background(c, "lounge", t, dur)
    c.restore()


def hide(c, t, dur, spec, ctx):
    """The opening shot: something moves, a long way off."""
    if spec["subject"] == "comet":
        background(c, "deep-space", t, dur)
        x, y = lerp(180, 640, ease(phase(t, 0, dur))), 900 + 40 * math.sin(t * 0.9)
        prop(c, "comet", x, y, 210, t * 9)
    else:
        background(c, "lounge", t, dur)
        x = lerp(80, 660, ease(phase(t, 0, dur)))
        prop(c, "vacuum", x, 975, 170, wobble(t, 1))
        grass(c, t, dur)
    look = ease(phase(t, 0, 2.0))
    binoculars(c, lerp(420, 500, look) + 12 * math.sin(t * 1.3), lerp(960, 890, look) + 9 * math.sin(t * 1.9))


# Space Explainer ----------------------------------------------------------

def _snore(c, x, y, t):
    """Three z's drifting up, drawn as thread rather than lettering."""
    for k in range(3):
        u = (t / 3.2 + k / 3) % 1
        s, a = 16 + 26 * u, math.sin(math.pi * u)
        zx, zy = x + 120 * u + 14 * math.sin(5 * u), y - 210 * u
        p = paint(rgb(CREAM, 0.9 * a), 7)
        for ax, ay, bx, by in ((-1, -1, 1, -1), (1, -1, -1, 1), (-1, 1, 1, 1)):
            c.drawLine(zx + ax * s, zy + ay * s, zx + bx * s, zy + by * s, p)


def asleep(c, t, dur, spec, ctx):
    background(c, "deep-space", t, dur)
    breath = math.sin(t * 1.6)
    prop(c, "comet", STAGE_X - 30, 960 + 10 * breath, 400 + 9 * breath, -8 + 2 * math.sin(t * 0.7))
    _snore(c, STAGE_X + 180, 860, t)
    plate(c, t, spec["place"], spec["line"])


def _sun(c, x, y, h, t):
    glow = skia.Paint(AntiAlias=True, Color=rgb("#ffb347", 0.55),
                      MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, h * 0.22))
    c.drawCircle(x, y, h * 0.56 * (1 + 0.03 * math.sin(t * 3)), glow)
    prop(c, "woolly-sun", x, y, h, t * 6, shadow=False)


def _specks(c, x, y, t, r, count=26):
    """Dust leaving the comet in every direction."""
    for k in range(count):
        u = (t * 0.5 + scatter(k, 9)) % 1
        a = k * 2.39996
        d = 130 + (r - 90) * u
        c.drawCircle(x + d * math.cos(a), y + d * math.sin(a), 3 + 4 * scatter(k, 10),
                     paint(rgb(DUST, 0.9 * (1 - u))))


def coma(c, t, dur, spec, ctx):
    """The comet warms, and its fuzzy cloud grows round it."""
    background(c, "warm-space", t, dur)
    _sun(c, -20, 780, 330, t)
    grown = ease(phase(t, dur * 0.35, dur * 0.35))
    x, y = lerp(700, 540, ease(phase(t, 0, dur * 0.4))), 960
    r = lerp(100, 300, grown)
    if grown > 0:
        fluff(c, x, y, r, t, fibres=340)
        _specks(c, x, y, t, r)
    shake = 5 * math.sin(t * 38) if dur * 0.26 < t < dur * 0.42 else 0
    prop(c, "comet", x + shake, y, 230, t * 7)
    plate(c, t, spec["place"], spec["line"])


def tail(c, t, dur, spec, ctx):
    """Sunlight and particles from the Sun push the coma into a tail."""
    background(c, "warm-space", t, dur)
    _sun(c, 60, 930, 260, t)
    x, y = 330, 930
    length = lerp(40, 640, ease(phase(t, dur * 0.18, dur * 0.6)))
    for k in range(34):         # the stream from the Sun, all one way
        u = (t * 0.55 + scatter(k, 12)) % 1
        py = y + 460 * (scatter(k, 13) - 0.5)
        px = lerp(120, 1000, u)
        c.drawLine(px, py, px + 34, py, paint(rgb("#ffe08a", 0.75 * math.sin(math.pi * u)), 4))
    spine = [(x + length * k / 24, y + 8 * math.sin(k * 0.5 - t * 3) * k / 24) for k in range(25)]
    wool(c, spine, 90, 150, WOOL, t, 130, 0.6)
    fluff(c, x, y, 150, t, fibres=180)
    prop(c, "comet", x, y, 170, t * 7)
    plate(c, t, spec["place"], spec["line"])


# The comet's orbit in units of half its long axis, with the Sun at (0, 0),
# closest approach to the left and gravity such that one lap takes 2 pi.
STRETCH = 0.8               # eccentricity


def where(m):
    """The comet's position and velocity at mean anomaly m (0 is closest)."""
    e_ = m
    for _ in range(30):
        e_ -= (e_ - STRETCH * math.sin(e_) - m) / (1 - STRETCH * math.cos(e_))
    b, rate = math.sqrt(1 - STRETCH ** 2), 1 / (1 - STRETCH * math.cos(e_))
    return ((STRETCH - math.cos(e_), b * math.sin(e_)), (math.sin(e_) * rate, b * math.cos(e_) * rate))


def _tail(m, length, bend, n):
    """Points outward from the comet, falling behind it by `bend` lengths at the tip."""
    (x, y), (vx, vy) = where(m)
    r, at = math.hypot(x, y), math.atan2(y, x)
    way = math.copysign(1, x * vy - y * vx)
    out = []
    for k in range(n):
        u = k / (n - 1)
        long = length * r ** -0.5
        far = r + long * u
        a = at - way * bend * long * u * u / far
        out.append((far * math.cos(a), far * math.sin(a)))
    return out


def gas_tail(m, n=22):
    """Straight away from the Sun, longer the closer the comet is."""
    return _tail(m, 0.44, 0.0, n)


def dust_tail(m, n=22):
    """Also away from the Sun, but slower off the mark: the comet has moved on
    along its orbit by the time dust is far out, so the tail bends back."""
    return _tail(m, 0.4, 0.8, n)


def two_tails(c, t, dur, spec, ctx):
    """Both tails up close, with the Sun off to the lower left."""
    background(c, "warm-space", t, dur)
    m = 0.3
    (x, y), _ = where(m)
    # Turned so that straight away from the Sun runs to the upper right.
    turn, k = -math.radians(30) - math.atan2(y, x), 1060
    cx, cy = 225, 1075

    def place(p):
        dx, dy = p[0] - x, p[1] - y
        return (cx + k * (dx * math.cos(turn) - dy * math.sin(turn)),
                cy + k * (dx * math.sin(turn) + dy * math.cos(turn)))
    gas, dust = [place(p) for p in gas_tail(m)], [place(p) for p in dust_tail(m)]
    # Each arrives as the narrator names it.
    dust_n = max(3, int(len(dust) * ease(phase(t, dur * 0.16, dur * 0.25))))
    gas_n = int(len(gas) * ease(phase(t, dur * 0.52, dur * 0.2)))
    wool(c, dust[:dust_n], 34, 120, DUST, t, 130, 0.6)
    wool(c, gas[:gas_n], 26, 34, GAS, t, 70, 0.8)
    fluff(c, cx, cy, 120, t, fibres=160)
    prop(c, "comet", cx, cy, 140, t * 7)
    if t > dur * 0.6:
        label(c, spec["labels"][0], gas[13][0] - 90, gas[13][1] - 50, 48, GAS)
    if t > dur * 0.3:
        label(c, spec["labels"][1], dust[13][0] + 40, dust[13][1] + 130, 48, DUST)
    plate(c, t, spec["place"], spec["line"])


SUN_AT, ORBIT = (430, 950), 265         # where the Sun sits, and pixels to one unit
LAP = 1.75                              # mean anomaly at the scene's ends


def lap(t, dur):
    """The comet's mean anomaly t seconds into its trip round the Sun."""
    return lerp(-LAP, LAP, clamp(t / dur))


def on_map(p):
    # Turned a little so that the long orbit fills a tall frame.
    a = math.radians(-14)
    return (SUN_AT[0] + ORBIT * (p[0] * math.cos(a) - p[1] * math.sin(a)),
            SUN_AT[1] + ORBIT * (p[0] * math.sin(a) + p[1] * math.cos(a)))


def orbit(c, t, dur, spec, ctx):
    """Once round the Sun, seen from above, with tails from the same sums."""
    background(c, "deep-space", t, dur)
    for k in range(90):
        x, y = on_map(where(-math.pi + 2 * math.pi * k / 90)[0])
        c.drawCircle(x, y, 3, paint(rgb(CREAM, 0.45)))
    _sun(c, *SUN_AT, 120, t)
    m = lap(t, dur)
    wool(c, [on_map(p) for p in dust_tail(m)], 10, 42, DUST, t, 80, 0.65)
    wool(c, [on_map(p) for p in gas_tail(m)], 7, 10, GAS, t, 40, 0.9)
    x, y = on_map(where(m)[0])
    fluff(c, x, y, 40, t, fibres=40)
    prop(c, "comet", x, y, 52, t * 20)
    plate(c, t, spec["place"], spec["line"])


def snowball(c, t, dur, spec, ctx):
    """The joke at the end: it was a snowball, and the lens has gone damp."""
    background(c, "deep-space", t, dur)
    told = phase(t, dur * 0.42, 0.35)
    bob = 10 * math.sin(t * 1.6)
    spin = 180 * ease(told)
    squash = abs(math.cos(math.radians(spin)))
    name = "snowball" if told > 0.5 else "comet"
    c.save()
    c.translate(STAGE_X, 930 + bob)
    c.scale(max(0.05, squash), 1)
    if told < 0.5:
        fluff(c, 0, 0, 270, t, fibres=280)
    prop(c, name, 0, 0, 330, 4 * math.sin(t))
    c.restore()
    for k in range(3):          # tears run down the lens
        fall = phase(t, dur * (0.62 + 0.1 * k), 2.2)
        if 0 < fall < 1:
            x, y = (210, 800, 560)[k] + 6 * math.sin(fall * 9), lerp(660, 1240, ease(fall))
            c.drawLine(x, y - 150 * fall, x, y, paint(rgb("#cfe6ff", 0.25), 16))
            c.drawCircle(x, y, 20, paint(rgb("#dff0ff", 0.6)))
            c.drawCircle(x - 6, y - 7, 5, paint(rgb("#ffffff", 0.95)))
    if told >= 0.5:
        plate(c, t - dur * 0.42, spec["place"], spec["line"])


# Mechanism Explainer --------------------------------------------------------------

def turret(c, t, dur, spec, ctx):
    """The vacuum among the grass, its laser sweeping round."""
    background(c, "lounge", t, dur)
    x, y, h = STAGE_X + 30 * math.sin(t * 0.6), 960, 300
    top = y - h / 2 + 0.17 * h
    a = t * 2 * math.pi / 1.4
    for ghost in range(9):      # the beam, with where it has just been fading
        b = a - ghost * 0.07
        far = (x + 900 * math.cos(b), top + 150 * math.sin(b))
        if math.sin(b) < 0:     # behind the turret
            c.drawLine(x, top, *far, paint(rgb(LASER, 0.75 * (1 - ghost / 9)), 7 - ghost * 0.4))
    prop(c, "vacuum", x, y, h, wobble(t, 1, 0.5))
    for ghost in range(9):
        b = a - ghost * 0.07
        if math.sin(b) >= 0:
            c.drawLine(x, top, x + 900 * math.cos(b), top + 150 * math.sin(b),
                       paint(rgb(LASER, 0.75 * (1 - ghost / 9)), 7 - ghost * 0.4))
    c.drawCircle(x, top, 12, paint(rgb("#ffd0d0")))
    grass(c, t, dur, 1075)
    plate(c, t, spec["place"], spec["line"])


ECHO_X, RIM = 330, 105                  # the vacuum's middle and radius
NEAR, FAR = 150, 400                    # from its rim to each wall, in pixels
FLASH = 330                             # pixels a second, slowed until it can be seen
ECHO_EVERY = 3.4


def flash(t, distance):
    """How far out a flash is, t seconds after it left, or None once it is back."""
    out = FLASH * t
    return None if out > 2 * distance else out if out <= distance else 2 * distance - out


def _planks(c, room=skia.Rect(0, 0, W, H)):
    c.save()
    c.clipRect(room)
    c.drawRect(room, paint(rgb("#b98552")))
    for k in range(math.ceil(room.height() / 74)):
        y = room.top() + 74 * k
        c.drawRect(skia.Rect.MakeXYWH(room.left(), y, room.width(), 72),
                   paint(rgb(("#c39060", "#bb8755", "#c89867")[k % 3])))
        for j in range(6):
            c.drawLine(room.left() + 210 * j + 97 * (k % 3), y, room.left() + 210 * j + 97 * (k % 3), y + 72,
                       paint(rgb("#8f6238", 0.8), 3))
    c.restore()


def _wall(c, x, y0, y1):
    sheet(c, skia.Rect(x - 26, y0, x + 26, y1), "#6b4b8a", 12)
    for k in range(int((y1 - y0) / 34)):
        c.drawLine(x - 14, y0 + 18 + 34 * k, x + 14, y0 + 18 + 34 * k, paint(rgb("#e6d8f5", 0.8), 4))


def echo(c, t, dur, spec, ctx):
    """Two flashes leave at once; the near wall's is back first."""
    _planks(c)
    y = 890
    _wall(c, ECHO_X - RIM - NEAR - 26, 690, 1090)
    _wall(c, ECHO_X + RIM + FAR + 26, 690, 1090)
    since = t % ECHO_EVERY
    for side, distance in ((-1, NEAR), (1, FAR)):
        rim = ECHO_X + side * RIM
        c.drawLine(rim, y, rim + side * distance, y, paint(rgb(LASER, 0.25), 5))
        out = flash(since, distance)
        if out is not None:
            at = rim + side * out
            c.drawCircle(at, y, 34, paint(rgb(LASER, 0.35)))
            c.drawCircle(at, y, 17, paint(rgb("#fff0f0")))
        gone = min(since, 2 * distance / FLASH)
        bar = skia.Rect.MakeXYWH(lerp(130, 480, side > 0), 1130, 300 * gone / (2 * FAR / FLASH), 26)
        c.drawRect(skia.Rect.MakeXYWH(bar.left(), 1130, 300, 26), paint(rgb("#3a2416", 0.6)))
        c.drawRect(bar, paint(rgb(LASER if out is not None else "#ffd35c")))
        label(c, spec["labels"][side > 0], bar.left() + 150, 1210, 46, CREAM)
    prop(c, "vacuum-top", ECHO_X, y, 2 * RIM, wobble(t, 2, 0.6))
    plate(c, t, spec["place"], spec["line"])


ROOM = skia.Rect(110, 650, 870, 1240)
FURNITURE = [skia.Rect(110, 700, 270, 980), skia.Rect(560, 650, 780, 760), skia.Rect(650, 1000, 760, 1110)]


def ray(x, y, a):
    """Where a beam from (x, y) at angle a first meets a wall or furniture."""
    dx, dy = math.cos(a), math.sin(a)
    best = min((edge - at) / d for at, d, lo, hi in ((x, dx, ROOM.left(), ROOM.right()),
                                                    (y, dy, ROOM.top(), ROOM.bottom()))
               for edge in (lo, hi) if d and (edge - at) / d > 0)
    for r in FURNITURE:
        near, far = 0.0, best
        for at, d, lo, hi in ((x, dx, r.left(), r.right()), (y, dy, r.top(), r.bottom())):
            if abs(d) < 1e-9:
                if not lo < at < hi:
                    near = math.inf
                continue
            p, q = sorted(((lo - at) / d, (hi - at) / d))
            near, far = max(near, p), min(far, q)
        if near < far and near > 0:
            best = min(best, near)
    return x + best * dx, y + best * dy


def _drive(t, dur):
    """The vacuum's way across the room while it maps it."""
    u = clamp(t / dur)
    return lerp(380, 520, ease(u)), lerp(1130, 880, ease(u))


TURNS = 0.55                # turns of the laser a second on the map
RAYS = 90                   # dots a turn


def mapped(t, dur):
    """Every dot found so far."""
    out = []
    for k in range(int(t * TURNS * RAYS)):
        x, y = _drive(k / (TURNS * RAYS), dur)
        out.append(ray(x, y, k * 2 * math.pi / RAYS))
    return out


def territory(c, t, dur, spec, ctx):
    """The room as the vacuum knows it: dark until the laser has touched it."""
    c.drawRect(skia.Rect(0, 0, W, H), paint(rgb("#15242b")))
    for k in range(0, W, 60):
        c.drawLine(k, 0, k, H, paint(rgb("#24404a", 0.7), 2))
    for k in range(0, H, 60):
        c.drawLine(0, k, W, k, paint(rgb("#24404a", 0.7), 2))
    x, y = _drive(t, dur)
    a = t * TURNS * 2 * math.pi
    c.drawLine(x, y, *ray(x, y, a), paint(rgb(LASER, 0.9), 6))
    for px, py in mapped(t, dur):
        c.drawCircle(px, py, 6.5, paint(rgb("#8ff0d2")))
    pulse = t * 0.9 % 1
    c.drawCircle(x, y, 60 + 50 * pulse, paint(rgb(CREAM, 0.8 * (1 - pulse)), 5))
    prop(c, "vacuum-top", x, y, 104, a * 57.3 % 360, shadow=False)
    plate(c, t, spec["place"], spec["line"])


PEN = 390, 480              # the size of each floor in the comparison
REACH = 34                  # half the width a vacuum cleans, in pixels


def bumble(n=900, step=9):
    """A path that goes straight until it hits a wall, then turns anywhere."""
    x, y, a, turns, out = 90.0, 380.0, -1.0, 0, []
    for _ in range(n):
        nx, ny = x + step * math.cos(a), y + step * math.sin(a)
        if not (REACH < nx < PEN[0] - REACH and REACH < ny < PEN[1] - REACH):
            turns += 1
            a += 1.9 + 1.7 * scatter(turns, 21)
            continue
        x, y = nx, ny
        out.append((x, y))
    return out


def rows(step=9):
    """Up and down in rows that just meet."""
    out, x, up = [], REACH, True
    lanes = math.ceil((PEN[0] - 2 * REACH) / (2 * REACH)) + 1
    for k in range(lanes):
        x = lerp(REACH, PEN[0] - REACH, k / (lanes - 1))
        ys = range(REACH, PEN[1] - REACH + 1, step)
        out += [(x, y) for y in (reversed(ys) if up else ys)]
        up = not up
    return out


BUMBLE, ROWS_PATH = bumble(), rows()


def paths(c, t, dur, spec, ctx):
    """The same floor, for the same time: at random, and in rows."""
    _planks(c)
    # Both drive at one speed, and the rows finish as the narrator does.
    done = int(len(ROWS_PATH) * phase(t, 0.3, dur * 0.88))
    for k, path in enumerate((BUMBLE, ROWS_PATH)):
        x0, y0 = 60 + 430 * k, 720
        room = skia.Rect.MakeXYWH(x0, y0, *PEN)
        sheet(c, room, "#7d6a5a", 10)
        c.save()
        c.clipRect(room)
        for i in range(70):     # dust still on the floor
            c.drawCircle(x0 + PEN[0] * scatter(i, 31), y0 + PEN[1] * scatter(i, 32), 4, paint(rgb("#c9b8a4", 0.8)))
        gone = path[:max(2, done)]
        way = skia.Path()
        way.moveTo(x0 + gone[0][0], y0 + gone[0][1])
        for px, py in gone[1:]:
            way.lineTo(x0 + px, y0 + py)
        p = paint(rgb("#e9c79c"), 2 * REACH)
        p.setStrokeJoin(skia.Paint.kRound_Join)
        c.drawPath(way, p)
        c.restore()
        px, py = gone[-1]
        prop(c, "vacuum-top", x0 + px, y0 + py, 84, wobble(t, k, 2))
        label(c, spec["labels"][k], x0 + PEN[0] / 2, 700, 40, CREAM)
    plate(c, t, spec["place"], spec["line"])


FLOOR_Y, EDGE = 1050, 640               # the landing's top, and where it ends
VAC_H = 210


def creep(t, dur):
    """The vacuum's middle: up to the edge, a pause, then back and away."""
    front = width("vacuum", VAC_H) / 2 - 20
    stop = EDGE - front + 14            # the first beam is just past the edge
    if t < dur * 0.62:
        return lerp(120, stop, ease_out(phase(t, 0, dur * 0.5)))
    return lerp(stop, 200, ease(phase(t, dur * 0.62, dur * 0.3)))


def sensor(t, dur):
    """The front beam's column, and the row where it meets something."""
    x = creep(t, dur) + width("vacuum", VAC_H) / 2 - 20
    return x, FLOOR_Y if x < EDGE else min(FLOOR_Y + 90 * (1 + int((x - EDGE) / 150)), 1240)


def cliff(c, t, dur, spec, ctx):
    background(c, "hall", t, dur)
    for k in range(4, -1, -1):          # the landing, then each stair down
        left, top = (-20, FLOOR_Y) if k == 0 else (EDGE + 150 * (k - 1) - 10, FLOOR_Y + 90 * k)
        right = EDGE if k == 0 else EDGE + 150 * k
        sheet(c, skia.Rect(left, top, right, H + 40), ("#a5653a", "#94582f", "#834c28", "#734122", "#63371c")[k], 10)
        c.drawRect(skia.Rect(left, top, right, top + 14), paint(rgb("#c98852")))
    x = creep(t, dur)
    sx, sy = sensor(t, dur)
    y = FLOOR_Y - VAC_H / 2 + 6
    away = t > dur * 0.62
    shake = 4 * math.sin(t * 45) if sx >= EDGE and not away else 0
    prop(c, "vacuum", x + shake, y, VAC_H, -2 if away and x > 260 else 0)
    lost = sx >= EDGE
    for back in (0, 46):
        bx = sx - back
        by = sy if back == 0 else (FLOOR_Y if bx < EDGE else sy)
        c.drawLine(bx, FLOOR_Y - 34, bx, by, paint(rgb(LASER if back or not lost else "#ffd35c", 0.95), 8))
        if by == FLOOR_Y:
            c.drawCircle(bx, by, 11, paint(rgb("#ffb3b3")))
    if lost and not quiet():
        label(c, "!", sx + 6, FLOOR_Y - VAC_H - 26, 110, "#ffd35c")
    if t > 0.6 and not lost and not away:
        label(c, spec["labels"][0], clamp(sx, 200, 800), FLOOR_Y + 74, 44, "#ffb3b3")
    plate(c, t, spec["place"], spec["line"])


def _dock(c, x, y, lit):
    sheet(c, skia.Rect(x - 34, y - 230, x + 60, y), "#4b4560", 12)
    sheet(c, skia.Rect(x - 130, y - 26, x + 60, y), "#5d5674", 8)
    bolt = skia.Path()
    bolt.addPoly([skia.Point(x + 24, y - 200), skia.Point(x - 8, y - 130), skia.Point(x + 12, y - 130),
                  skia.Point(x + 2, y - 78), skia.Point(x + 36, y - 150), skia.Point(x + 16, y - 150)], True)
    c.drawPath(bolt, paint(rgb("#ffd35c" if lit else "#8d86a5")))


def dock(c, t, dur, spec, ctx):
    background(c, "lounge", t, dur)
    home = phase(t, 0.2, dur * 0.6)
    fed = home >= 1
    _dock(c, 730, 1040, fed)
    x = lerp(60, 520, ease_out(home))
    purr = 3 * math.sin(t * 22) if fed else 0
    if fed:
        r = 40 * math.sin(t * 5) + 200
        c.drawCircle(x, 940, r, skia.Paint(AntiAlias=True, Color=rgb("#ffd35c", 0.35),
                                           MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 40)))
    prop(c, "vacuum", x, 950 + purr, 220, wobble(t, 1, 0.8))
    grass(c, t, dur, 1040)
    plate(c, t, spec["place"], spec["line"])


def sock(c, t, dur, spec, ctx):
    """The joke at the end: it meets a sock, and the sock wins."""
    background(c, "lounge", t, dur)
    met = dur * 0.5
    x = lerp(40, 330, ease_out(phase(t, 0, met)))
    pull = ease_out(phase(t, met, 0.5))
    fight = math.sin(by_hand(t) * 30) if t > met else 0
    prop(c, "vacuum", x + 6 * fight, 940 - 10 * abs(fight), 230, 5 * fight)
    prop(c, "sock", lerp(700, 560, pull) + 8 * fight, 1000, 190, lerp(0, -24, pull) + 7 * fight)
    if t > met and by_hand(t) * 2 % 1 < 0.5:
        glow = skia.Paint(AntiAlias=True, Color=rgb("#ff3b30", 0.8),
                          MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14))
        c.drawCircle(x + 6 * fight, 850, 34, glow)
    grass(c, t, dur, 1060)
    # The picture closes in, as a wildlife film looks politely away.
    shut = ease(phase(t, dur * 0.8, dur * 0.2))
    if shut > 0:
        iris = skia.Path().addRect(skia.Rect(0, 0, W, H))
        hole = skia.Path().addCircle(480, 950, lerp(1300, 300, shut))
        c.drawPath(skia.Op(iris, hole, skia.PathOp.kDifference_PathOp),
                   skia.Paint(AntiAlias=True, Color=rgb("#07060c")))
    plate(c, t, spec["place"], spec["line"])


SCIENCE = {"doc_hide": hide, "doc_asleep": asleep, "doc_coma": coma, "doc_tail": tail, "doc_two_tails": two_tails,
           "doc_orbit": orbit, "doc_snowball": snowball}
MECHANISM = {"doc_hide": hide, "doc_turret": turret, "doc_echo": echo, "doc_map": territory, "doc_paths": paths,
             "doc_cliff": cliff, "doc_dock": dock, "doc_sock": sock}
SCENES = {**SCIENCE, **MECHANISM}


def _echoes(spec, dur):
    return [(k * ECHO_EVERY + 2 * d / FLASH, "drip") for k in range(int(dur / ECHO_EVERY) + 1) for d in (NEAR, FAR)]


def _crickets(spec, dur):
    return [(1.1 * k + 0.3, "cricket") for k in range(int(dur / 1.1))]


SOUNDS = {
    "doc_hide": _crickets,
    "doc_asleep": lambda spec, dur: [(2.0 * k, "snore") for k in range(int(dur / 2) + 1)],
    "doc_coma": lambda spec, dur: [(dur * 0.35, "puff"), (dur * 0.5, "puff")],
    "doc_tail": lambda spec, dur: [(dur * 0.2, "gust")],
    "doc_two_tails": lambda spec, dur: [(dur * 0.16, "gust"), (dur * 0.52, "chime")],
    "doc_orbit": lambda spec, dur: [(dur * 0.42, "gust")],
    "doc_snowball": lambda spec, dur: [(dur * 0.42, "pop")] + [(dur * (0.62 + 0.1 * k), "drip") for k in range(3)],
    "doc_turret": _crickets,
    "doc_echo": _echoes,
    "doc_map": lambda spec, dur: [(k / 6, "tick") for k in range(int(dur * 6))],
    "doc_cliff": lambda spec, dur: [(dur * 0.42, "pop")],
    "doc_dock": lambda spec, dur: [(0.2 + dur * 0.6, "clack"), (0.4 + dur * 0.6, "chime")],
    "doc_sock": lambda spec, dur: [(dur * 0.5 + 0.25 * k, "thump") for k in range(int(dur * 2))],
}
