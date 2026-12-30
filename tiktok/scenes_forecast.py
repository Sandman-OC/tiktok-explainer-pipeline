"""Scenes of the wildcard-forecast style: a weather forecast for places nobody
would send a presenter, in cut paper. Planets for Space Explainer, the inside
of an air fryer for Mechanism Explainer.

What the facts fix, and the pictures keep:
- Venus's acid rain is drawn to height: cloud base 48 km up, gone by 30 km.
- Earth's and Titan's raindrops fall at 10 and 1.6 m/s on one scale, and their
  sizes, 6 and 9.5 mm, are on another.
- The winds of Earth and Neptune cross the frame at 400 to 2,000.
- In the air fryer the air comes down from the fan, past the heating element,
  through the food and the basket's holes, and back up outside the basket.
"""
import math

import skia

from . import paper
from .bodies import draw_body
from .config import H, W
from .draw import clamp, ease, ease_out, label, lerp, paint, phase, rgb
from .paper import background, by_hand, card, prop, scatter, sheet, tear, wobble

STAGE_X = W / 2 - 50        # middle of the part TikTok's buttons leave clear

# Space Explainer ----------------------------------------------------------

CLOUD_BASE, VENUS_GROUND = 600, 1290                       # rows, for 48 km and 0 km
ACID_GONE = VENUS_GROUND - 30 * (VENUS_GROUND - CLOUD_BASE) / 48
FALL_PX_PER_M = 120
FALL_SPEED = {"earth": 10.0, "titan": 1.6}                 # metres a second
DROP_MM = {"earth": 6.0, "titan": 9.5}
WIND_KMH = {"earth": 400, "neptune": 2000}
WIND_PX = 0.42                                             # pixels a second for each km/h

LEAD = skia.ColorFilters.Matrix([0.30, 0.35, 0.12, 0, 0.02,
                                 0.30, 0.36, 0.12, 0, 0.03,
                                 0.32, 0.38, 0.15, 0, 0.06,
                                 0, 0, 0, 1, 0])
GLOOM = skia.ColorFilters.Matrix([0.42, 0, 0, 0, 0, 0, 0.44, 0, 0, 0, 0, 0, 0.5, 0, 0, 0, 0, 0, 1, 0])


def sky_map(c, t, dur, spec, ctx):
    """The tour's four stops as stickers, each with its weather popping up."""
    stops = [("venus", 290, 760, "Venus"), ("titan", 710, 760, "Titan"),
             ("neptune", 290, 1065, "Neptune"), ("glass", 710, 1065, "HD 189733 b")]
    s = by_hand(t)
    for k, (body, x, y, name) in enumerate(stops):
        r = 92 * (1 + 0.04 * math.sin(s * 3 + k))
        y += 7 * math.sin(s * 2.2 + k * 1.3)
        sheet(c, skia.Path().addCircle(x, y, r + 11), "#fffaf0", 12)
        if body in ("venus", "neptune"):
            draw_body(c, body, x, y, r, spin=t * 0.5 + k)
        else:
            c.drawCircle(x, y, r, paint(rgb("#d98b3a" if body == "titan" else "#1f4fd0")))
            for j in range(3):
                c.drawLine(x - r * 0.72, y - 34 + 34 * j, x + r * 0.72, y - 34 + 34 * j,
                           paint(rgb("#eab06a" if body == "titan" else "#5b8bf2"), 11))
        pop = ease_out(phase(t, 0.25 + 0.3 * k, 0.3))
        if pop > 0:
            _weather(c, body, x + 78, y - 78, pop, s)
        label(c, name, x, y + r + 52, 36)
    label(c, "sizes not to scale", STAGE_X, 590, 30, color="#c9d4ee")


def _weather(c, body, x, y, size, s):
    c.save()
    c.translate(x, y)
    c.scale(size, size)
    if body in ("venus", "titan"):
        color = "#c9e03a" if body == "venus" else "#ffd08a"
        for j in range(3):
            fall = (s * (1.6 if body == "venus" else 0.5) + j / 3) % 1
            c.drawPath(tear(-36 + 36 * j, 44 + 44 * fall, 18), paint(rgb(color, 1 - fall * 0.8)))
        prop(c, "cloud", 0, 0, 84, wobble(s, 1, 2))
    elif body == "neptune":
        for j in range(3):
            push = 14 * math.sin(s * 9 + j)
            c.drawLine(-60 + push, -26 + 26 * j, 52 + push, -26 + 26 * j, paint(rgb("#ffffff"), 9))
    else:
        for j in range(5):
            dx = (s * 1.8 + scatter(j)) % 1 * 150 - 75
            c.drawPath(tear(-dx, -44 + 22 * j, 20, 90), paint(rgb("#d9fbff")))
    c.restore()


def _drops(t, count, speed, top, bottom, salt=0.0):
    """Drops falling from top to bottom without end, as (number, x, y)."""
    run = bottom - top
    for k in range(count):
        yield k, 30 + scatter(k, salt) * (W - 60), top + (t * speed + scatter(k, salt + 1) * run) % run


def _acid_rain(c, t):
    for k, x, y in _drops(t, 54, 300, CLOUD_BASE - 60, ACID_GONE):
        left = clamp((ACID_GONE - y) / 130)
        if y > CLOUD_BASE - 30:
            c.drawPath(tear(x, y, 9 + 19 * left), paint(rgb("#8fae14", 0.35 + 0.65 * left)))
        if left < 0.6:
            # The vapour it leaves, rising back toward the clouds.
            rise = (0.6 - left) / 0.6
            c.drawCircle(x + 14 * math.sin(k + t * 3), y - 40 * rise, 8 + 13 * rise,
                         paint(rgb("#fffbe0", 0.5 * (1 - rise))))


def venus_rain(c, t, dur, spec, ctx):
    background(c, "venus", t, dur)
    _acid_rain(c, t)
    s = by_hand(t)
    prop(c, "gnome", 610, 1115, 270, wobble(s, 1), tint=LEAD)
    prop(c, "umbrella", 715, 1035, 205, wobble(s, 2, 1.5) - 14)
    if "mark_after" in spec:
        a = phase(t, dur * spec["mark_after"], 0.4)
        if a > 0:
            for x in range(70, 1010, 44):
                c.drawLine(x, ACID_GONE + 6, x + 22, ACID_GONE + 6, paint(rgb("#7a3b12", a), 6))
            label(c, "the acid is gone by here", 300, ACID_GONE + 58, 38, alpha=a)
    card(c, t, "Venus", spec["line"])


def gnome_melts(c, t, dur, spec, ctx):
    background(c, "venus", t, dur)
    _acid_rain(c, t)
    gone = ease(phase(t, dur * 0.42, dur * 0.42))
    _puddle(c, 540, 1230, 60 + 300 * gone)
    _melting(c, 540, 1238, 330, gone, by_hand(t))
    card(c, t, "Venus, at ground level", spec["line"])


def _puddle(c, x, y, w):
    path = skia.Path().addOval(skia.Rect(x - w / 2, y - w * 0.075, x + w / 2, y + w * 0.075))
    sheet(c, path, "#7d838c", 5)
    c.drawOval(skia.Rect(x - w * 0.3, y - w * 0.045, x + w * 0.1, y - w * 0.01), paint(rgb("#c4cad3", 0.8)))


def _melting(c, x, foot, h, gone, s):
    """The gnome sagging into its feet: rows sink, spread and sway, the
    lower ones first."""
    img = paper.picture("gnome")
    iw, ih = img.width(), img.height()
    k, rows = h / ih, 40
    p = skia.Paint(AntiAlias=True, ColorFilter=LEAD)
    y = foot
    for j in reversed(range(rows)):
        up = 1 - (j + 0.5) / rows               # 0 at the feet, 1 at the tip of the hat
        soft = clamp(gone * 1.7 - up * 0.7)
        tall = h / rows * (1 - 0.94 * soft)
        wide = iw * k * (1 + 0.55 * soft)
        sway = 9 * gone * math.sin(s * 2 + up * 5)
        y -= tall
        c.drawImageRect(img, skia.Rect(0, ih * j / rows, iw, ih * (j + 1) / rows),
                        skia.Rect(x - wide / 2 + sway, y, x + wide / 2 + sway, y + tall + 1),
                        skia.SamplingOptions(skia.FilterMode.kLinear), p)


def titan_rain(c, t, dur, spec, ctx):
    background(c, "titan", t, dur)
    s = by_hand(t)
    lean = math.sin(s * 1.5)
    prop(c, "gnome", 540 + 150 * lean, 1090, 300, 9 * lean + wobble(s, 1))
    for k, x, y in _drops(t, 15, FALL_SPEED["titan"] * FALL_PX_PER_M, 520, 1300, 3):
        _fat_drop(c, x, y, 40 * (1 + 0.06 * math.sin(t * 7 + k)), "#ffe2ae")
    card(c, t, "Titan", spec["line"], "#b4530f")


def _fat_drop(c, x, y, size, color):
    c.drawPath(tear(x, y, size), paint(rgb(color, 0.92)))
    c.drawCircle(x - size * 0.16, y - size * 0.05, size * 0.12, paint(rgb("#ffffff", 0.9)))


def fall_race(c, t, dur, spec, ctx):
    background(c, "titan", t, dur)
    top, bottom = 660, 1160
    for who, x, color, drop in (("earth", 290, "#5f7f9c", "#cfeaff"), ("titan", 690, "#9a4d16", "#ffe2ae")):
        lane = skia.Rect(x - 180, top - 30, x + 180, bottom + 20)
        sheet(c, lane, color, 12)
        c.save()
        c.clipRect(lane)
        run = bottom - top + 120
        for k in range(4):
            y = top - 60 + (t * FALL_SPEED[who] * FALL_PX_PER_M + run * k / 4) % run
            _fat_drop(c, x - 126 + 84 * k, y, DROP_MM[who] * 5, drop)
        c.restore()
        label(c, spec[who]["label"], x, 612, 42)
        label(c, spec[who]["value"], x, 1236, 52, color="#ffd23f")
    label(c, "speeds to scale", STAGE_X, 540, 34)


def _gale(c, t, speed, top, bottom, count=16, salt=5):
    for k in range(count):
        y = top + (bottom - top) * scatter(k, salt)
        x = (t * speed * (0.8 + 0.4 * scatter(k, salt + 2)) + scatter(k, salt + 3) * 1800) % 1800 - 450
        c.drawLine(x, y, x + 160 + 260 * scatter(k, salt + 1), y,
                   paint(rgb("#ffffff", 0.55), 5 + 5 * scatter(k, salt + 4)))


def neptune_wind(c, t, dur, spec, ctx):
    background(c, "neptune", t, dur)
    s = by_hand(t)
    _gale(c, t, 2300, 500, 1290)
    for k, (name, h, y) in enumerate((("hat", 130, 730), ("cow", 290, 780), ("umbrella", 230, 720),
                                      ("car", 190, 1130), ("gnome", 270, 1000))):
        x = (s * 760 - k * 420) % 2100 - 300
        prop(c, name, x, y + 36 * math.sin(s * 3 + k), h, s * (150 if name == "hat" else 95) + 60 * k)
    card(c, t, "Neptune", spec["line"], "#1c4fc4")


def wind_race(c, t, dur, spec, ctx):
    background(c, "neptune", t, dur)
    for who, y, color in (("earth", 715, "#5f8f4c"), ("neptune", 1060, "#1f4fd0")):
        lane = skia.Rect(40, y - 88, 1040, y + 88)
        sheet(c, lane, color, 12)
        c.save()
        c.clipRect(lane)
        px = WIND_KMH[who] * WIND_PX
        _gale(c, t, px, y - 78, y + 78, 7, 8 if who == "earth" else 9)
        run = 1300
        for k in range(2):
            x = (t * px + run * k / 2 + 240) % run - 130
            prop(c, "hat" if k else "gnome", x, y, 88 if k else 150, t * px * 0.3)
        c.restore()
        label(c, spec[who]["label"], STAGE_X, y - 108, 42)
        label(c, spec[who]["value"], STAGE_X, y + 142, 46, color="#ffd23f")
    label(c, "speeds to scale", STAGE_X, 520, 34)


def glass_rain(c, t, dur, spec, ctx):
    background(c, "glass-world", t, dur)
    s = by_hand(t)
    prop(c, "gnome", 330, 1080, 300, -8 + 3 * math.sin(s * 11))
    if spec.get("umbrella"):
        turn = 62 + 4 * math.sin(s * 13)
        prop(c, "umbrella", 520, 1000, 300, turn)
        # Holes appear one by one where the glass goes through.
        a = math.radians(turn)
        for k in range(8):
            if t > 0.5 + 0.38 * k:
                dx, dy = 200 * (scatter(k, 2) - 0.5), -70 + 60 * scatter(k, 4)
                c.drawCircle(520 + dx * math.cos(a) - dy * math.sin(a), 1000 + dx * math.sin(a) + dy * math.cos(a),
                             9 + 8 * scatter(k, 6), paint(rgb("#0d2f9e")))
    for k in range(46):
        x = 1300 - (t * 1700 * (0.85 + 0.3 * scatter(k, 1)) + scatter(k) * 1700) % 1700
        y = 500 + 780 * scatter(k, 2) + 20 * math.sin(t * 5 + k)
        size = 14 + 16 * scatter(k, 3)
        c.save()
        c.translate(x, y)
        c.scale(1.9, 1)
        c.drawPath(tear(0, 0, size, 90), paint(rgb("#d9fbff", 0.92)))
        c.drawCircle(-size * 0.1, -size * 0.16, size * 0.12, paint(rgb("#ffffff")))
        c.restore()
    card(c, t, "HD 189733 b", spec["line"], "#1c4fc4")


def earth_drizzle(c, t, dur, spec, ctx):
    background(c, "earth-street", t, dur)
    prop(c, "gnome", 540, 1120, 250, wobble(t, 1))
    for k, x, y in _drops(t, 60, 640, 480, 1300, 7):
        c.drawLine(x, y, x - 3, y + 24, paint(rgb("#e4f1fb", 0.75), 4))
    card(c, t, "Earth", spec["line"], "#3d6a8a")


def sport(c, t, dur, spec, ctx):
    """The joke at the end: the melted gnome misses out on the cup."""
    background(c, "venus", t, dur)
    _acid_rain(c, t)
    _puddle(c, 540, 1215, 380)
    down = ease_out(phase(t, 0.2, 0.8)) - ease(phase(t, dur * 0.62, 0.7))
    y = lerp(-250, 900, down)
    c.drawLine(540, -20, 540, y - 150, paint(rgb("#7a3b12"), 6))
    prop(c, "trophy", 540, y, 300, 5 * math.sin(by_hand(t) * 3))
    card(c, t, spec["place"], spec["line"])


# Mechanism Explainer --------------------------------------------------------------

CASE = skia.Rect(170, 625, 910, 1246)
ROOM = skia.Rect(212, 662, 868, 1216)
MIDDLE = 540
FAN_Y, HEATER_Y, BASKET_TOP, BASKET_FLOOR = 706, 772, 868, 1140
BASKET_HALF = 232
AIR = ((70, 730), (78, 850), (72, 1000), (70, 1135), (110, 1186), (250, 1190), (284, 1130),
       (284, 960), (280, 780), (240, 700), (150, 684))


def air_path(side):
    """The loop the air takes on one side of the fryer (-1 left, 1 right), as
    a closed path that runs the way the air moves."""
    pts = [(MIDDLE + side * x, y) for x, y in AIR]

    def mid(a, b):
        return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    path = skia.Path()
    path.moveTo(*mid(pts[-1], pts[0]))
    for k, p in enumerate(pts):
        path.quadTo(*p, *mid(p, pts[(k + 1) % len(pts)]))
    path.close()
    return path


def _flow(c, path, t, speed, count, size=17):
    """Paper arrowheads carried along a closed path."""
    measure = skia.PathMeasure(path, True)
    length = measure.getLength()
    for k in range(count):
        pos, way = measure.getPosTan((t * speed + length * k / count) % length)
        head = skia.Path().addPoly([skia.Point(size, 0), skia.Point(-size, -size * 0.8), skia.Point(-size * 0.45, 0),
                                    skia.Point(-size, size * 0.8)], True)
        m = skia.Matrix()
        m.setRotate(math.degrees(math.atan2(way.y(), way.x())))
        m.postTranslate(pos.x(), pos.y())
        head.transform(m)
        c.drawPath(head, paint(rgb("#ffd23f")))


def fryer_live(c, t, dur, spec, ctx):
    """The appliance on the worktop with its own weather, then a push in."""
    s = by_hand(t)
    zoom = 1 + 0.5 * ease(phase(t, dur * 0.6, dur * 0.4))
    c.save()
    c.translate(W / 2, 900)
    c.scale(zoom, zoom)
    c.translate(-W / 2, -900)
    background(c, "kitchen", 0, 1, 0)
    up = 24 * math.sin(s * 2.4)
    prop(c, "sun", 260, 660 + up, 220, s * 24)
    prop(c, "cloud", 800, 650 - up, 160, wobble(s, 3, 3))
    for k in range(4):
        fall = (s * 1.4 + k / 4) % 1
        c.drawPath(tear(725 + 48 * k, 740 - up + 90 * fall, 20), paint(rgb("#4aa8ff", 1 - fall)))
    prop(c, "air-fryer", 530, 930 - abs(9 * math.sin(s * 9)), 520, wobble(s, 1, 1.4))
    c.restore()


def _dim(c, amount):
    c.drawRect(skia.Rect(0, 0, W, H), paint(rgb("#3a1c12", amount)))


def fryer_cutaway(c, t, dur, spec, ctx):
    """The fryer cut open. show: which part the forecast is about."""
    background(c, "kitchen", t, dur, 10)
    _dim(c, 0.35)
    show, s = spec["show"], by_hand(t)
    sheet(c, CASE, "#e8705a", 16)
    sheet(c, ROOM, "#5b2a1d", 0)
    glow = 0.72 + 0.28 * math.sin(t * 5)
    c.drawRect(skia.Rect(ROOM.left(), HEATER_Y - 40, ROOM.right(), BASKET_FLOOR),
               paint(rgb("#ff8a2b", 0.10 + 0.10 * glow)))

    # Blades seen edge on: turning, each one's width swings from side to side.
    c.drawRect(skia.Rect(MIDDLE - 9, ROOM.top(), MIDDLE + 9, FAN_Y), paint(rgb("#8c999f")))
    for k in range(4):
        reach = math.cos(t * 17 + k * math.pi / 2) * 150
        blade = [skia.Point(MIDDLE, FAN_Y - 9), skia.Point(MIDDLE + reach, FAN_Y - 17),
                 skia.Point(MIDDLE + reach, FAN_Y + 13), skia.Point(MIDDLE, FAN_Y + 9)]
        sheet(c, skia.Path().addPoly(blade, True), "#cfd8dc" if k % 2 else "#a9b7bd", 3)
    c.drawCircle(MIDDLE, FAN_Y, 17, paint(rgb("#eceff1")))

    if show == "heater":
        prop(c, "sun", MIDDLE, HEATER_Y + 10, 210 * ease_out(phase(t, 0.2, 0.5)), s * 20)
    coil = skia.Path()
    coil.moveTo(MIDDLE - 190, HEATER_Y)
    for k in range(8):
        x = MIDDLE - 190 + 47.5 * k
        coil.quadTo(x + 23.75, HEATER_Y + (34 if k % 2 else -34), x + 47.5, HEATER_Y)
    c.drawPath(coil, paint(rgb("#ff5a1f", 0.35 * glow), 30))
    c.drawPath(coil, paint(rgb("#ff7a2e"), 13))

    for k, (dx, tilt) in enumerate(((-150, -14), (-92, 16), (-38, -8), (22, 12), (80, -16), (140, 9))):
        prop(c, "raw-chip", MIDDLE + dx, 1036 + 8 * (k % 2), 172, tilt + wobble(s, k, 1.2))
    wall = paint(rgb("#ffe9d2"), 14)
    for side in (-1, 1):
        c.drawLine(MIDDLE + side * BASKET_HALF, BASKET_TOP, MIDDLE + side * BASKET_HALF, BASKET_FLOOR, wall)
    for k in range(8):
        x = MIDDLE + 2 * BASKET_HALF * ((k + 0.5) / 8 - 0.5)
        c.drawLine(x - 13, BASKET_FLOOR, x + 13, BASKET_FLOOR, wall)
    if show == "fan":
        for side in (-1, 1):
            _flow(c, air_path(side), t, 620, 11)
        label(c, "fan", 800, FAN_Y - 6, 40)
    elif show == "heater":
        label(c, "heating element", MIDDLE, HEATER_Y + 160, 40)
    card(c, t, "Inside the air fryer", spec["line"])


def two_towns(c, t, dur, spec, ctx):
    """One gale in a big oven, a faster one in the small fryer."""
    background(c, "kitchen", t, dur, 10)
    _dim(c, 0.45)
    for box, color, speed, count, name in ((skia.Rect(70, 660, 610, 1180), "#8a97a3", 240, 12, "fan oven"),
                                           (skia.Rect(670, 920, 930, 1180), "#e8705a", 760, 8, "air fryer")):
        sheet(c, box, color, 14)
        room = box.makeInset(26, 26)
        sheet(c, room, "#5b2a1d", 0)
        _flow(c, skia.Path().addRoundRect(room.makeInset(44, 44), 50, 50), t, speed, count, 16)
        prop(c, "raw-chip", box.centerX(), box.centerY(), 104, wobble(t, 2, 5))
        label(c, name, box.centerX(), 1236, 42)
    card(c, t, spec["place"], spec["line"])


def chip_blanket(c, t, dur, spec, ctx):
    """The still, cooler air round a chip, thinned by the wind."""
    background(c, "valley", t, dur)
    blow = ease(phase(t, dur * 0.45, dur * 0.35))
    thick, h = lerp(62, 14, blow), 470
    w = paper.width("raw-chip", h)
    for k, a in ((1.0, 0.45), (0.62, 0.6), (0.3, 0.7)):
        d = thick * k
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(540 - w / 2 - d, 915 - h / 2 - d, 540 + w / 2 + d, 915 + h / 2 + d),
                                          d, d), paint(rgb("#58aede", a)))
    prop(c, "raw-chip", 540, 915, h, wobble(t, 1, 0.5), shadow=False)
    for k in range(12 if blow > 0 else 0):
        streak = skia.Path()
        x0, y0 = (t * 1300 + scatter(k, 3) * 1500) % 1500 - 250, 690 + 480 * scatter(k, 4)
        for j in range(8):
            # The wind parts round the chip instead of blowing through it.
            x = x0 + 22 * j
            near = math.exp(-((x - 540) / 190) ** 2)
            edge = 640 - 10 * k if y0 < 915 else 1185 + 6 * k
            (streak.lineTo if j else streak.moveTo)(x, lerp(y0, edge, near))
        c.drawPath(streak, paint(rgb("#ff7a2e", 0.85 * blow), 9))
    if blow < 1:
        c.drawLine(360, 812, 540 - w / 2 - thick * 0.6, 850, paint(rgb("#ffffff", 1 - blow), 5))
    label(c, "cooler air", 260, 810, 42, alpha=1 - blow)
    card(c, t, spec["place"], spec["line"])


def chip_dry(c, t, dur, spec, ctx):
    """Water boils off the surface: fewer drops, steam rising."""
    background(c, "valley", t, dur)
    s = by_hand(t)
    prop(c, "sun", 250, 760, 220, s * 20)
    prop(c, "raw-chip", 540, 925, 480, wobble(s, 1, 0.5))
    for k in range(16):
        x = 540 + (scatter(k, 1) - 0.5) * 84
        y = 725 + 400 * scatter(k, 2)
        up = phase(t, dur * (0.12 + 0.75 * scatter(k, 3)), 1.3)
        if up <= 0:
            c.drawPath(tear(x, y, 22), paint(rgb("#4aa8ff", 0.95)))
        elif up < 1:
            c.drawCircle(x + 26 * math.sin(up * 6 + k) + (x - 540) * up * 2, y - 230 * up, 14 + 26 * up,
                         paint(rgb("#ffffff", 0.75 * (1 - up))))
    card(c, t, spec["place"], spec["line"])


def chip_brown(c, t, dur, spec, ctx):
    """The dry surface passes 140 degrees and turns golden."""
    background(c, "valley", t, dur)
    s = by_hand(t)
    gold = 1.0 if spec.get("done") else ease(phase(t, dur * 0.3, dur * 0.55))
    prop(c, "sun", 250, 760, 220, s * 20)
    turn = wobble(s, 1, 0.5) + (8 * math.sin(s * 3) if spec.get("done") else 0)
    # The golden chip is narrower in places, so the raw one leaves from under it.
    prop(c, "raw-chip", 540, 925, 480, turn, alpha=clamp(3 * (1 - gold)))
    prop(c, "chip", 540, 925, 480, turn, alpha=gold)
    x, top, bottom = 800, 710, 1130

    def row(degrees):
        return lerp(bottom - 40, top + 30, (degrees - 90) / 80)
    sheet(c, skia.Rect(x - 26, top, x + 26, bottom), "#fffaf0", 8)
    # A wet chip stays at boiling point, so the climb starts there.
    c.drawRect(skia.Rect(x - 11, row(lerp(100, 160, gold)), x + 11, bottom - 14), paint(rgb("#d6322f")))
    c.drawCircle(x, bottom, 36, paint(rgb("#d6322f")))
    c.drawLine(x - 40, row(140), x + 40, row(140), paint(rgb("#1d2233"), 6))
    label(c, spec["mark"]["label"], x, top - 22, 44)
    card(c, t, spec["place"], spec["line"], "#b4530f")


def _flashes(dur):
    return [dur * 0.3, dur * 0.72]


def lost_chip(c, t, dur, spec, ctx):
    """The joke at the end: one chip under the basket, with its own weather."""
    background(c, "basement", t, dur, 14)
    s = by_hand(t)
    for k, x, y in _drops(t, 12, 420, 850, 1190, 9):
        c.drawCircle(420 + x * 0.22, y, 4 + 5 * scatter(k, 5), paint(rgb("#c98a3c")))
    prop(c, "chip", 540 + 5 * math.sin(s * 30), 1120, 210, 12 + 3 * math.sin(s * 26))
    prop(c, "cloud", 540 + 14 * math.sin(s * 1.6), 790, 190, wobble(s, 2, 2), tint=GLOOM)
    if any(0 <= t - at < 0.09 for at in _flashes(dur)):
        c.drawRect(skia.Rect(0, 0, W, H), paint(rgb("#ffffff", 0.3)))
    card(c, t, spec["place"], spec["line"])


SCIENCE = {"sky_map": sky_map, "venus_rain": venus_rain, "gnome_melts": gnome_melts, "titan_rain": titan_rain,
           "fall_race": fall_race, "neptune_wind": neptune_wind, "wind_race": wind_race, "glass_rain": glass_rain,
           "earth_drizzle": earth_drizzle, "sport": sport}
MECHANISM = {"fryer_live": fryer_live, "fryer_cutaway": fryer_cutaway, "two_towns": two_towns,
             "chip_blanket": chip_blanket, "chip_dry": chip_dry, "chip_brown": chip_brown, "lost_chip": lost_chip}
SCENES = {**SCIENCE, **MECHANISM}


def _every(step, kind, start=0.0):
    return lambda spec, dur: [(start + k * step, kind) for k in range(int(max(0.0, dur - start) / step) + 1)]


SOUNDS = {
    "sky_map": lambda spec, dur: [(0.0, "jingle"), *((0.3 + 0.3 * k, "pop") for k in range(4))],
    "venus_rain": _every(0.55, "drip", 0.3),
    "gnome_melts": lambda spec, dur: [(dur * 0.55, "splat")],
    "titan_rain": _every(1.6, "drip", 0.8),
    "fall_race": _every(0.9, "drip", 0.2),
    "neptune_wind": _every(1.5, "gust"),
    "wind_race": _every(1.9, "gust"),
    "glass_rain": _every(0.42, "tick", 0.2),
    "earth_drizzle": _every(0.4, "drip"),
    "sport": lambda spec, dur: [(0.2, "chime"), (dur * 0.62, "splat")],
    "fryer_live": lambda spec, dur: [(0.0, "jingle")],
    "fryer_cutaway": lambda spec, dur: _every(1.5, "gust")(spec, dur) if spec["show"] == "fan" else [(0.25, "chime")],
    "two_towns": _every(1.6, "gust"),
    "chip_blanket": lambda spec, dur: _every(1.5, "gust", dur * 0.45)(spec, dur),
    "chip_dry": _every(0.7, "pop", 0.8),
    "chip_brown": lambda spec, dur: [(dur * 0.6, "chime")],
    "lost_chip": lambda spec, dur: [(at, "thump") for at in _flashes(dur)],
}
