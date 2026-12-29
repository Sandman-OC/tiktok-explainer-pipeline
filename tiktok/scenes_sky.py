"""More animated diagrams for the science account: how the planets move and
spin, how big the biggest things are, and what a person is made of.

Scenes follow the same contract as scenes_science. Orbits, sizes, spins and
falls are drawn from the figures in each topic file; Mars's path across the
sky is worked out from the two planets' real orbits."""
import math
import random
from datetime import date, timedelta

import numpy as np
import skia

from .bodies import draw_body
from .config import SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W
from .draw import (Room, clamp, draw_image, ease, ease_out, keep_inside, label, lerp, paint,
                   phase, rgb, sprite)
from .scenes_science import ACCENT, MID_Y
from .sound import count_events

CENTRE = (SAFE_LEFT + SAFE_RIGHT) / 2     # between TikTok's buttons and the left edge
FAINT = "#9fb4d8"
GREEN = "#7fe08a"


def _note(c, spec, t):
    """The scene's one-line note, under the drawing."""
    label(c, spec.get("note", ""), CENTRE, STAGE_BOTTOM, 40, alpha=ease(phase(t, 0.3, 0.5)))


# Mars going backwards -------------------------------------------------------

# Mean orbits of the Earth-Moon pair and Mars at J2000 and their change per
# century: semi-major axis (AU), eccentricity, inclination, mean longitude,
# longitude of perihelion and of the ascending node (degrees). From JPL's
# "Approximate Positions of the Planets", ssd.jpl.nasa.gov/planets/approx_pos.html,
# which gives them for 1800 to 2050.
_ELEMENTS = {
    "earth": ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
              (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    "mars": ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
             (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
}
J2000 = date(2000, 1, 1)
OPPOSITION = (date(2027, 2, 19) - J2000).days     # Earth passes between Mars and the Sun


def position(planet, day):
    """(x, y, z) of a planet round the Sun in AU, `day` days after J2000, in
    the plane of Earth's orbit with x toward the March equinox."""
    at0, rate = _ELEMENTS[planet]
    a, e, inc, lon, peri, node = (p + r * day / 36525 for p, r in zip(at0, rate))
    m = math.radians((lon - peri) % 360)
    ecc = m
    for _ in range(8):
        ecc -= (ecc - e * math.sin(ecc) - m) / (1 - e * math.cos(ecc))
    x, y = a * (math.cos(ecc) - e), a * math.sqrt(1 - e * e) * math.sin(ecc)
    w, o, i = math.radians(peri - node), math.radians(node), math.radians(inc)
    u, v = x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)
    return (u * math.cos(o) - v * math.sin(o) * math.cos(i),
            u * math.sin(o) + v * math.cos(o) * math.cos(i), v * math.sin(i))


def mars_in_sky(day):
    """Where Mars stands among the stars seen from Earth: its longitude along
    the Sun's yearly path and its height above it, in degrees. The longitude
    grows as Mars moves the usual way, eastward."""
    e, m = position("earth", day), position("mars", day)
    dx, dy, dz = (m[k] - e[k] for k in range(3))
    return math.degrees(math.atan2(dy, dx)) % 360, math.degrees(math.atan2(dz, math.hypot(dx, dy)))


def moving_back(day):
    """True while Mars drifts backwards, westward, among the stars."""
    return mars_in_sky(day + 0.5)[0] < mars_in_sky(day - 0.5)[0]


def date_text(day):
    d = J2000 + timedelta(days=round(day))
    return f"{d.day} {d:%b %Y}"


def retrograde(c, t, dur, spec, ctx):
    """Mars's 2027 loop two ways at once. Above, the patch of sky it crosses,
    with its trail. Below, Earth and Mars seen from above on their orbits to
    scale, and the line of sight from one to the other.

    spec: from_day, to_day (days before or after 19 February 2027, when Earth
    passes between Mars and the Sun)."""
    d0, d1 = spec.get("from_day", -80), spec.get("to_day", 80)
    now = OPPOSITION + lerp(d0, d1, ease(phase(t, 0.2, max(0.5, dur - 0.6))))
    mid_lon, mid_lat = mars_in_sky(OPPOSITION)

    # The sky, east to the left as it looks from the northern half of the
    # world, which also matches the orbits below: eastward is anticlockwise.
    sky = skia.Rect(SAFE_LEFT, STAGE_TOP + 10, SAFE_RIGHT, STAGE_TOP + 200)
    per_deg = sky.width() / 34

    def at(day):
        lon, lat = mars_in_sky(day)
        return (sky.centerX() - (lon - mid_lon) * per_deg,
                sky.centerY() + 2 - (lat - mid_lat) * per_deg)

    rr = skia.RRect.MakeRectXY(sky, 18, 18)
    c.drawRRect(rr, paint(rgb("#060b1c", 0.92)))
    c.save()
    c.clipRRect(rr, doAntiAlias=True)
    rnd = random.Random(5)
    for _ in range(46):
        c.drawCircle(rnd.uniform(sky.left(), sky.right()), rnd.uniform(sky.top(), sky.bottom()),
                     rnd.uniform(1.0, 3.4), paint(rgb("#e8eeff", rnd.uniform(0.35, 0.9))))
    day, prev = OPPOSITION + min(d0, -80), None
    while day <= now:
        p = at(day)
        if prev:
            c.drawLine(*prev, *p, paint(rgb(ACCENT if moving_back(day) else FAINT, 0.95), stroke=6))
        prev, day = p, day + 2
    draw_body(c, "mars", *at(now), 15)
    c.restore()
    c.drawRRect(rr, paint(rgb("#ffffff", 0.35), stroke=3))
    back = moving_back(now)
    label(c, "Mars in our sky", sky.left() + 22, sky.top() + 46, 32, alpha=0.95, align="left")
    label(c, "backwards" if back else "forwards", sky.right() - 22, sky.top() + 46, 32,
          ACCENT if back else FAINT, align="right")

    # The orbits from above, turned so that Mars on 19 February is straight up.
    sx, sy, au = CENTRE, STAGE_BOTTOM - 60, 268
    turn = math.radians(90 - mid_lon)

    def plan(planet, d):
        x, y, _ = position(planet, d)
        return (sx + au * (x * math.cos(turn) - y * math.sin(turn)),
                sy - au * (x * math.sin(turn) + y * math.cos(turn)))

    for planet, reach in (("earth", 88), ("mars", 135)):
        path = skia.Path()
        for k in range(-30, 31):
            p = plan(planet, OPPOSITION + reach * k / 30)
            path.moveTo(*p) if k == -30 else path.lineTo(*p)
        c.drawPath(path, paint(rgb("#ffffff", 0.32), stroke=3))
    (ex, ey), (px, py) = plan("earth", now), plan("mars", now)
    ln = math.hypot(px - ex, py - ey)
    ux, uy = (px - ex) / ln, (py - ey) / ln
    # The line of sight, with an arrowhead just past Mars.
    far = ln + 52
    tip = (ex + ux * far, ey + uy * far)
    line = paint(rgb(ACCENT, 0.9), stroke=5)
    c.drawLine(ex, ey, *tip, line)
    for s in (-1, 1):
        c.drawLine(*tip, tip[0] - 22 * ux + s * 12 * uy, tip[1] - 22 * uy - s * 12 * ux, line)
    draw_body(c, "sun", sx, sy, 34)
    draw_body(c, "earth", ex, ey, 26, spin=t * 0.8)
    draw_body(c, "mars", px, py, 22, spin=t * 0.6)
    fade = ease(phase(t, 0.2, 0.5))
    # Names sit on the side the sight line does not lean to.
    label(c, "Earth", ex + (-86 if ux > 0 else 86), ey + 12, 34, alpha=fade)
    label(c, "Mars", px + (-80 if ux > 0 else 80), py + 12, 34, alpha=fade)
    label(c, "Sun", sx, sy + 74, 34, alpha=fade)
    label(c, date_text(now), SAFE_LEFT, STAGE_BOTTOM, 40, ACCENT, align="left")


def overtake(c, t, dur, spec, ctx):
    """Two cars going the same way along a road, seen from above. Yours is in
    the faster lane, and the line of sight past the other car lands on a row
    of trees: as you pass, that point slides backwards.

    spec: yours, theirs (the two names), note."""
    p = lerp(-1, 1, ease(phase(t, 0.2, max(0.5, dur - 0.6))))
    trees, theirs, yours = STAGE_TOP + 90, MID_Y + 30, MID_Y + 210
    c.drawRect(skia.Rect(SAFE_LEFT, theirs - 90, SAFE_RIGHT, yours + 90), paint(rgb("#3a4149")))
    # The road and the trees run past to the left as both cars go right.
    run = 330 * p
    for k in range(12):
        x = SAFE_LEFT - 260 + (k * 130 - run) % (12 * 130)
        if SAFE_LEFT <= x and x + 70 <= SAFE_RIGHT:
            c.drawRect(skia.Rect(x, (theirs + yours) / 2 - 5, x + 70, (theirs + yours) / 2 + 5),
                       paint(rgb("#ffffff", 0.8)))
    for k in range(14):
        x = CENTRE + (k - 6.5) * 110 - run * 0.35
        if SAFE_LEFT + 40 < x < SAFE_RIGHT - 40:
            c.drawCircle(x, trees, 40, paint(rgb("#2f8f57")))
            c.drawCircle(x - 9, trees - 10, 20, paint(rgb("#4fb878")))
    you, them = CENTRE + 150 * p, CENTRE - 30 * p
    # The sight line, carried on from your car past theirs to the trees.
    far = (yours - trees - 48) / (yours - theirs)
    x = you + (them - you) * far
    c.drawLine(you, yours, x, trees + 48, paint(rgb(ACCENT, 0.9), stroke=6))
    c.drawCircle(x, trees + 48, 16, paint(rgb(ACCENT)))
    for cx, cy, color in ((you, yours, "#3f8efc"), (them, theirs, "#e2574c")):
        for dx, dy, w, h, col, r in ((-105, -46, 210, 92, color, 30), (12, -36, 40, 72, "#16222e", 10),
                                     (-82, -34, 26, 68, "#16222e", 8)):
            c.drawRoundRect(skia.Rect.MakeXYWH(cx + dx, cy + dy, w, h), r, r, paint(rgb(col)))
    fade = ease(phase(t, 0.2, 0.5))
    label(c, spec.get("yours", ""), you - 160, yours + 14, 38, alpha=fade)
    label(c, spec.get("theirs", ""), them + 222, theirs + 14, 38, alpha=fade)
    _note(c, spec, t)


# A star in its constellation ----------------------------------------------------

# Orion's main stars: right ascension and declination (degrees, J2000),
# magnitude and colour.
_ORION = {"betelgeuse": (88.79, 7.41, 0.5, "#ff8a4a"), "bellatrix": (81.28, 6.35, 1.6, "#cfe0ff"),
          "alnitak": (85.19, -1.94, 1.8, "#cfe0ff"), "alnilam": (84.05, -1.20, 1.7, "#cfe0ff"),
          "mintaka": (83.00, -0.30, 2.2, "#cfe0ff"), "saiph": (86.94, -9.67, 2.1, "#cfe0ff"),
          "rigel": (78.63, -8.20, 0.1, "#dfeaff"), "meissa": (83.78, 9.93, 3.4, "#cfe0ff")}
_ORION_LINES = ("betelgeuse meissa", "meissa bellatrix", "betelgeuse bellatrix", "betelgeuse alnitak",
                "bellatrix mintaka", "alnitak alnilam", "alnilam mintaka", "alnitak saiph",
                "mintaka rigel", "saiph rigel")


def orion(c, t, dur, spec, ctx):
    """The constellation Orion as the northern half of the world sees it,
    climbing a little, with Betelgeuse picked out.

    spec: star (the name by Betelgeuse), note."""
    per_deg, rise = 31, 26 * (1 - ease_out(phase(t, 0.0, dur)))

    def at(name):
        ra, dec, _, _ = _ORION[name]
        return (CENTRE - (ra - 83.7) * per_deg * math.cos(math.radians(dec)),
                MID_Y - 20 - dec * per_deg + rise)
    drawn = ease(phase(t, 0.3, 1.0))
    for pair in _ORION_LINES:
        (x0, y0), (x1, y1) = map(at, pair.split())
        c.drawLine(x0, y0, lerp(x0, x1, drawn), lerp(y0, y1, drawn), paint(rgb("#ffffff", 0.35), stroke=3))
    for name, (_, _, mag, color) in _ORION.items():
        x, y = at(name)
        r = 17 - 3.2 * mag
        c.drawCircle(x, y, r * 2.1, paint(rgb(color, 0.22)))
        c.drawCircle(x, y, r, paint(rgb(color)))
    x, y = at("betelgeuse")
    ring = ease(phase(t, 0.7, 0.5))
    c.drawCircle(x, y, 54 + 5 * math.sin(t * 4), paint(rgb(ACCENT, ring), stroke=5))
    text = spec.get("star", "")
    label(c, text, keep_inside(text, x - 40, 44), y - 78, 44, ACCENT, alpha=ring)
    _note(c, spec, t)


# Big things against the planets' orbits ---------------------------------------

def _red_star():
    n = 512

    def painter(cc):
        shader = skia.GradientShader.MakeRadial(
            skia.Point(n / 2, n / 2), n / 2,
            [rgb("#ffd9a0"), rgb("#ff8a3c"), rgb("#d9421c"), rgb("#a62a12")], [0.0, 0.45, 0.85, 1.0])
        cc.drawCircle(n / 2, n / 2, n / 2, skia.Paint(Shader=shader, AntiAlias=True))
    return sprite("red-giant", n, n, painter)


GLOW = 1.75        # how far a black hole's glow reaches, in shadow radii


def _black_hole(c, x, y, r, t):
    """A black hole's shadow with the ring of light round it, brighter on one
    side."""
    shader = skia.GradientShader.MakeRadial(
        skia.Point(x, y), r * GLOW,
        [rgb("#ffe9c4"), rgb("#ffb65c"), rgb("#ff7a1a", 0.55), rgb("#ff5a10", 0.0)],
        [1.0 / GLOW, 1.14 / GLOW, 1.32 / GLOW, 1.0])
    c.drawCircle(x, y, r * GLOW, skia.Paint(Shader=shader, AntiAlias=True))
    c.drawArc(skia.Rect(x - r * 1.06, y - r * 1.06, x + r * 1.06, y + r * 1.06),
              math.degrees(t * 0.7) % 360, 110, False, paint(rgb("#fff8e6", 0.85), stroke=max(1.5, r * 0.1)))
    c.drawCircle(x, y, r, paint(rgb("#000000")))


# Where the four inner planets start, in radians clockwise from the right. Names
# sit straight over or under the rings, so each dot begins where a beat's length
# of travel never brings it next to another planet's name.
PLANET_START = (math.pi + 0.1, math.pi + 0.35, 0.7, math.pi / 2 + 0.7)


def big_centre(c, t, dur, spec, ctx):
    """Something huge drawn where our Sun is, with the planets' orbits round
    it to the same scale, while the camera pulls back or moves in. The dots
    that mark the planets are not to scale.

    spec: view_from_km, view_to_km (half the stage's width, at the start and
    end); orbits [{body, km, label}]; and in the middle any of sun_km (the
    Sun's radius), star_km (a red giant's radius) with star_from (the share
    of it shown at the start, so it can swell), hole_km (a black hole's
    shadow radius); centre_label; suns (how many Suns to lay across the
    shadow); other {km, label}, a second shadow beside the first; note."""
    half = (SAFE_RIGHT - SAFE_LEFT) / 2
    p = ease(phase(t, 0.3, max(0.4, dur * 0.7)))
    v0 = spec["view_from_km"]
    s = half / math.exp(lerp(math.log(v0), math.log(spec.get("view_to_km", v0)), p))
    cx, cy = CENTRE, MID_Y - 10
    fade = ease(phase(t, 0.2, 0.5))
    top, bottom = STAGE_TOP - 10, STAGE_BOTTOM - 40
    c.save()
    c.clipRect(skia.Rect(0, top, W, bottom))
    other = spec.get("other")
    if other:
        r = other["km"] * s
        # Far enough right that its glow stops short of the first.
        beside = cx + r * (GLOW + 0.15)
        _black_hole(c, beside, cy, r, t)
    star = 0.0
    if spec.get("star_km"):
        star = spec["star_km"] * s * lerp(spec.get("star_from", 1.0), 1.0, p)
        puff = star * (1 + 0.012 * math.sin(t * 1.6))
        c.drawCircle(cx, cy, puff * 1.06, paint(rgb("#ff6a2a", 0.22)))
        draw_image(c, _red_star(), skia.Rect(cx - puff, cy - puff, cx + puff, cy + puff), 0.96)
    names = []
    for i, o in enumerate(spec.get("orbits", [])):
        r = o["km"] * s
        if r < 14:
            continue
        c.drawCircle(cx, cy, r, paint(rgb("#ffffff", 0.75 if r < star else 0.45), stroke=3))
        # Each goes round at its own rate, slower the wider its orbit (Kepler).
        a = PLANET_START[i] - t * 0.6 * (spec["orbits"][0]["km"] / o["km"]) ** 1.5
        draw_body(c, o["body"], cx + r * math.cos(a), cy + r * math.sin(a), 13)
        # Names go over and under their rings by turns, so close ones clear.
        names.append((o["label"], cy + r + 38 if i % 2 else cy - r - 12))
    hole = spec.get("hole_km", 0) * s
    if hole:
        _black_hole(c, cx, cy, max(2.0, hole), t)
        # Shrunk to a speck, it needs a ring to be found.
        c.drawCircle(cx, cy, 24, paint(rgb(ACCENT, ease(phase(-hole, -12, 8))), stroke=4))
        n = spec.get("suns", 0)
        shown = n * ease_out(phase(t, 0.6, dur * 0.6))
        for k in range(math.ceil(shown)):
            d = 2 * hole / n
            c.drawCircle(cx - hole + d * (k + 0.5), cy, d * 0.46 * clamp(shown - k), paint(rgb(ACCENT)))
    sun = spec.get("sun_km", 0) * s
    if sun:
        draw_body(c, "sun", cx, cy, max(3.0, sun))
    c.restore()
    # A name that would crowd one already there fades.
    room = Room(gap=16)
    text = spec.get("centre_label", "")
    if text:
        r = max(star, hole, sun)
        y = cy + (r + 66 if r < half * 0.6 else 16)
        label(c, text, cx, y, 44, ACCENT, alpha=fade * room.place(text, cx, y, 44))
    for text, y in sorted(names, key=lambda n: n[1]):
        if top + 34 < y < STAGE_BOTTOM:
            label(c, text, cx, y, 34, alpha=fade * room.place(text, cx, y, 34))
    if other:
        text = other["label"]
        label(c, text, beside, cy + 16, 44, ACCENT, alpha=ease(phase(p, 0.9, 0.1)))
    _note(c, spec, t)


# Planets spinning side by side --------------------------------------------------

def spins(c, t, dur, spec, ctx):
    """Four planets drawn the same size, each turning at its real rate while
    a clock counts the hours. The red line on each is one meridian, and the
    dial round it fills once a turn.

    spec: hours (hours shown over the beat), bodies [{body, hours, label,
    note}] where note takes the turn counter's place at the end."""
    run = max(0.5, dur - 1.0)
    now = spec["hours"] * phase(t, 0.0, run)
    r = 118
    done = t >= run
    for i, b in enumerate(spec["bodies"]):
        x = CENTRE + (-1 if i % 2 == 0 else 1) * 215
        y = STAGE_TOP + 140 + (i // 2) * 385
        turns = now / b["hours"]
        ang = math.tau * turns
        draw_body(c, b["body"], x, y, r, spin=ang)
        if math.cos(ang) > 0:        # else the meridian is on the far side
            half = skia.Path()
            for k in range(25):
                lat = math.pi * (k / 24 - 0.5)
                px, py = x + r * math.sin(ang) * math.cos(lat), y + r * math.sin(lat)
                half.moveTo(px, py) if k == 0 else half.lineTo(px, py)
            c.drawPath(half, paint(rgb("#ff5a5a", 0.95), stroke=6))
        dial = skia.Rect(x - r - 18, y - r - 18, x + r + 18, y + r + 18)
        c.drawOval(dial, paint(rgb(GREEN if turns >= 1 else "#ffffff", 0.35), stroke=8))
        c.drawArc(dial, -90, 360 * (turns % 1.0), False,
                  paint(rgb(GREEN if turns >= 1 else ACCENT), stroke=8))
        label(c, b["label"], x, y + r + 66, 38)
        label(c, b["note"] if done else f"{turns:.1f} turns", x, y + r + 112, 36, ACCENT)
    label(c, f"{now:.0f} {'hour' if round(now) == 1 else 'hours'}", CENTRE, STAGE_TOP + 352, 46)


# The Moon's one face --------------------------------------------------------------

def moon_face(c, t, dur, spec, ctx):
    """Two Moons circling Earth, seen from above, each over the face it shows
    us. The left one turns once per orbit, as the real one does; the right
    one does not turn, so we would see all of it. Drawn as a loop.

    spec: orbits (whole orbits over the beat), left, right (the two names),
    title (over the row of faces), note."""
    a = math.tau * spec.get("orbits", 1) * (t / dur if dur else 0)
    for side, spinning, name in ((-1, True, spec["left"]), (1, False, spec["right"])):
        # At the top of the orbit the marker reaches 178 px above y; it must stay
        # under the side's name, whose letters end about 40 px below STAGE_TOP.
        x, y, orbit, r = CENTRE + side * 215, STAGE_TOP + 240, 128, 36
        c.drawCircle(x, y, orbit, paint(rgb("#ffffff", 0.3), stroke=3))
        draw_body(c, "earth", x, y, 48, spin=t * 0.9)
        # Anticlockwise, as seen from above the north pole, from below Earth.
        ang = math.pi / 2 - a
        mx, my = x + orbit * math.cos(ang), y + orbit * math.sin(ang)
        face = ang + math.pi if spinning else -math.pi / 2     # where its near side points
        c.drawCircle(mx, my, r, paint(rgb("#5c6270")))
        near = skia.Path()
        near.addArc(skia.Rect(mx - r, my - r, mx + r, my + r), math.degrees(face) - 90, 180)
        c.drawPath(near, paint(rgb("#f2f2ee")))
        c.drawCircle(mx, my, r, paint(rgb("#ffffff", 0.7), stroke=2))
        c.drawLine(mx, my, mx + 50 * math.cos(face), my + 50 * math.sin(face),
                   paint(rgb("#ff5a5a"), stroke=6))
        label(c, name, x, STAGE_TOP + 28, 38)
        # The real Moon keeps one face to us; the other carries every part of
        # itself past us.
        draw_body(c, "moon", x, STAGE_BOTTOM - 175, 108, spin=0.0 if spinning else a)
    label(c, spec.get("title", ""), CENTRE, STAGE_BOTTOM - 308, 38, ACCENT)
    label(c, spec.get("note", ""), CENTRE, STAGE_BOTTOM, 40)


# The same drop on four worlds -----------------------------------------------------

DROP_AT = 0.5      # seconds into the beat when the balls are let go


def fall_seconds(height_m, gravity):
    """How long a ball takes to fall height_m from rest with no air."""
    return math.sqrt(2 * height_m / gravity)


def drop_race(c, t, dur, spec, ctx):
    """A ball dropped from the same height on several worlds at once, in real
    time, with a stopwatch over each that stops as it lands.

    spec: height_m, lanes [{body, gravity, label, value}] where value is the
    fall's length as shown once it lands, title (the height)."""
    lanes = spec["lanes"]
    top, ground = STAGE_TOP + 170, STAGE_BOTTOM - 150
    width = (SAFE_RIGHT - SAFE_LEFT) / len(lanes)
    since = max(0.0, t - DROP_AT)
    rad = 24
    for i, b in enumerate(lanes):
        x = SAFE_LEFT + width * (i + 0.5)
        need = fall_seconds(spec["height_m"], b["gravity"])
        landed = since >= need
        c.save()
        c.clipRect(skia.Rect(x - width / 2 + 6, ground, x + width / 2 - 6, STAGE_BOTTOM - 62))
        draw_body(c, b["body"], x, ground + 330, 330, spin=0.6)
        c.restore()
        for k in range(5):
            yy = lerp(top, ground, k / 4)
            c.drawLine(x - 60, yy, x + 60, yy, paint(rgb("#ffffff", 0.16), stroke=2))
        if landed:
            puff = phase(since, need, 0.45)
            for k in (-2, -1, 1, 2):
                c.drawCircle(x + k * (20 + 26 * puff), ground - 8 - 10 * puff, 9 + 8 * puff,
                             paint(rgb("#ffffff", 0.5 * (1 - puff))))
        y = lerp(top, ground, min(1.0, (since / need) ** 2)) - rad
        c.drawCircle(x, y, rad, paint(rgb("#ff5a5a")))
        c.drawCircle(x - 7, y - 8, 7, paint(rgb("#ffffff", 0.75)))
        label(c, b["value"] if landed else f"{since:.1f} s", x, top - 78, 54,
              GREEN if landed else "#ffffff")
        label(c, b["label"], x, STAGE_BOTTOM - 14, 38)
    label(c, spec.get("title", ""), CENTRE, STAGE_TOP + 20, 40, ACCENT)


# What a person is made of -------------------------------------------------------

_FIGURE = (300, 700)       # the figure's own size, before scaling to the stage


def _figure_path():
    """A standing person: head, shoulders, body, arms and legs."""
    path = skia.Path.Circle(150, 62, 56)
    for x0, y0, x1, y1, r in ((18, 134, 282, 206, 36), (74, 134, 226, 420, 40),
                              (18, 142, 66, 410, 24), (234, 142, 282, 410, 24),
                              (76, 360, 144, 692, 30), (156, 360, 224, 692, 30)):
        part = skia.Path()
        part.addRoundRect(skia.Rect(x0, y0, x1, y1), r, r)
        path = skia.Op(path, part, skia.kUnion_PathOp)
    return path


_filled = None


def fill_height(share):
    """How far down the figure the surface sits, from 0 at the crown to 1 at
    the soles, when `share` of its area is filled from the feet up."""
    global _filled
    if _filled is None:
        w, h = _FIGURE
        px = np.zeros((h, w, 4), np.uint8)
        with skia.Surface(px) as cc:
            cc.drawPath(_figure_path(), paint(rgb("#ffffff")))
        rows = np.concatenate([[0], (px[:, :, 3] > 127).sum(axis=1)[::-1].cumsum()])
        _filled = rows / rows[-1]
    return 1 - float(np.searchsorted(_filled, clamp(share))) / _FIGURE[1]


def body_makeup(c, t, dur, spec, ctx):
    """A person filled from the feet up in bands, each taking its true share
    of the figure's area.

    spec: parts [{label, share, color}] from the bottom up (shares add to
    100), title, note, still (true to start full)."""
    k = 0.9
    x0, y0 = SAFE_LEFT + 70, STAGE_TOP + 66
    p = 100.0 if spec.get("still") else 100 * ease(phase(t, 0.3, max(0.5, min(dur * 0.6, 3.2))))
    figure = _figure_path()
    c.save()
    c.translate(x0, y0)
    c.scale(k, k)
    c.drawPath(figure, paint(rgb("#1b2540")))
    c.save()
    c.clipPath(figure, doAntiAlias=True)
    below, tags = 0.0, []
    for part in spec["parts"]:
        hi = min(below + part["share"], p)
        if hi > below:
            ya, yb = (fill_height(q / 100) * _FIGURE[1] for q in (below, hi))
            c.drawRect(skia.Rect(0, yb, _FIGURE[0], ya + 1), paint(rgb(part["color"])))
            tags.append((part, y0 + k * (ya + yb) / 2, ease(phase(p, below, part["share"]))))
        below += part["share"]
    c.restore()
    c.drawPath(figure, paint(rgb("#ffffff", 0.75), stroke=4))
    c.restore()
    # Names in a column on the right, spread apart where the bands are thin.
    size, gap = 42, 54
    ys, lowest = [], STAGE_BOTTOM - 80
    for _, band, _ in tags:
        ys.append(min(band + size * 0.35, lowest))
        lowest = ys[-1] - gap
    highest = STAGE_TOP + 92
    for i in reversed(range(len(ys))):
        ys[i] = max(ys[i], highest)
        highest = ys[i] + gap
    tx = x0 + k * _FIGURE[0] + 80
    for (part, band, a), y in zip(tags, ys):
        c.drawLine(x0 + k * _FIGURE[0] * 0.5, band, tx - 14, y - size * 0.35,
                   paint(rgb("#ffffff", 0.55 * a), stroke=3))
        label(c, part["label"], tx, y, size, part["color"], alpha=a, align="left")
    label(c, spec.get("title", ""), CENTRE, STAGE_TOP + 20, 42, alpha=ease(phase(t, 0.2, 0.5)))
    _note(c, spec, t)


# Where the atoms came from ----------------------------------------------------------

HYDROGEN, HELIUM, CARBON = "#7cc4ff", "#ffe08a", "#aeb7c6"


def _atom(c, x, y, r, color, a=1.0):
    c.drawCircle(x, y, r * 1.5, paint(rgb(color, 0.22 * a)))
    c.drawCircle(x, y, r, paint(rgb(color, a)))
    c.drawCircle(x - r * 0.3, y - r * 0.32, r * 0.3, paint(rgb("#ffffff", 0.7 * a)))


def _flash(c, x, y, r, alpha, blur):
    p = paint(rgb("#fff0cc", alpha))
    p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    c.drawCircle(x, y, r, p)


def star_forge(c, t, dur, spec, ctx):
    """Where atoms are made. mode "big_bang": light atoms flying out from one
    point. mode "burn": inside a star, three helium atoms at a time meet and
    join into one carbon atom. mode "burst": the star blows apart and throws
    its atoms out.

    spec: mode, title (over the drawing), note, light, heavy (the names of
    the atoms going in and coming out, for "burn"), and for "burst" atoms
    [{label, color}] and red (true when it is a red giant that bursts)."""
    cx, cy = CENTRE, MID_Y - 10
    mode = spec["mode"]
    fade = ease(phase(t, 0.3, 0.5))
    rnd = random.Random(3)
    if mode == "big_bang":
        flash = 1 - ease(phase(t, 0.0, 1.2))
        if flash > 0:
            _flash(c, cx, cy, 90 + 260 * (1 - flash), 0.9 * flash, 40)
        out = ease_out(phase(t, 0.1, max(0.6, dur * 0.8)))
        for _ in range(110):
            ang, d, r = rnd.uniform(0, math.tau), 430 * rnd.uniform(0.15, 1.0) * out, rnd.uniform(7, 13)
            color = HELIUM if rnd.random() < 0.08 else HYDROGEN
            _atom(c, cx + d * math.cos(ang), cy + d * 0.7 * math.sin(ang), r, color)
    elif mode == "burn":
        draw_body(c, "sun", cx, cy, 280 + 4 * math.sin(t * 2.4), spin=t * 0.1)
        c.drawCircle(cx, cy, 236, paint(rgb("#7a2a08", 0.72)))
        for k in range(5):
            # Each group runs its own cycle: fall together, join, fade.
            u = (t / BURN_CYCLE + k / 5) % 1.0
            ang = k * math.tau / 5 + 0.4
            gx, gy = cx + 128 * math.cos(ang), cy + 128 * math.sin(ang)
            if u < JOINED:
                close = 71 - 62 * ease(u / JOINED)
                for j in range(3):
                    b = j * math.tau / 3 + t * 1.6
                    _atom(c, gx + close * math.cos(b), gy + close * math.sin(b), 13, HELIUM, ease(u / 0.12))
            else:
                v = (u - JOINED) / (1 - JOINED)
                if v < 0.35:
                    c.drawCircle(gx, gy, 26 + 90 * v, paint(rgb("#ffffff", 0.7 * (1 - v / 0.35)), stroke=6))
                _atom(c, gx, gy, 25, CARBON, 1 - ease((v - 0.7) / 0.3))
        for text, color, x in ((spec.get("light", ""), HELIUM, SAFE_LEFT + 200),
                               (spec.get("heavy", ""), CARBON, SAFE_RIGHT - 200)):
            label(c, text, x, STAGE_BOTTOM - 62, 42, color, alpha=fade)
    else:
        boom = burst_at(dur)
        atoms = spec["atoms"]
        if t < boom:
            r = 150 + 40 * ease(phase(t, 0.0, boom))
            if spec.get("red"):
                draw_image(c, _red_star(), skia.Rect(cx - r, cy - r, cx + r, cy + r))
            else:
                draw_body(c, "sun", cx, cy, r)
        else:
            out = ease_out(phase(t, boom, max(0.6, dur - boom)))
            flash = 1 - phase(t, boom, 0.9)
            if flash > 0:
                _flash(c, cx, cy, 190 + 160 * out, 0.95 * flash, 50)
            c.drawOval(skia.Rect.MakeXYWH(cx - 40 - 350 * out, cy - 40 - 260 * out, 80 + 700 * out, 80 + 520 * out),
                       paint(rgb("#ff9a5a", 0.35 * (1 - out * 0.7)), stroke=26))
            for k in range(96):
                ang, d = rnd.uniform(0, math.tau), 420 * rnd.uniform(0.35, 1.0) * out
                _atom(c, cx + d * math.cos(ang), cy + d * 0.72 * math.sin(ang), rnd.uniform(9, 16),
                      atoms[k % len(atoms)]["color"])
        step = (SAFE_RIGHT - SAFE_LEFT) / len(atoms)
        for k, atom in enumerate(atoms):
            label(c, atom["label"], SAFE_LEFT + step * (k + 0.5), STAGE_BOTTOM - 62, 42, atom["color"],
                  alpha=ease(phase(t, boom + 0.2, 0.4)))
    label(c, spec.get("title", ""), cx, STAGE_TOP + 20, 44, alpha=fade)
    _note(c, spec, t)


BURN_CYCLE = 2.6       # seconds for one group of atoms to meet, join and fade
JOINED = 0.55          # how far through its cycle a group joins


def burst_at(dur):
    """Seconds into the beat when the star blows."""
    return min(1.0, dur * 0.25)


SCENES = {f.__name__: f for f in (retrograde, overtake, orion, big_centre, spins, moon_face,
                                  drop_race, body_makeup, star_forge)}


# Sounds -----------------------------------------------------------------------------

def _spins_sounds(spec, dur):
    # A tick each time a planet finishes a turn.
    run = max(0.5, dur - 1.0)
    return sorted(e for b in spec["bodies"]
                  for e in count_events(lambda t, h=b["hours"]: spec["hours"] * phase(t, 0.0, run) / h,
                                        dur, "tick"))


def _moon_sounds(spec, dur):
    # Four ticks an orbit, one at each quarter.
    return count_events(lambda t: 4 * spec.get("orbits", 1) * t / dur, dur, "tick")


def _drop_sounds(spec, dur):
    ends = sorted(DROP_AT + fall_seconds(spec["height_m"], b["gravity"]) for b in spec["lanes"])
    return [(e, "thump") for e in ends if e < dur]


def _forge_sounds(spec, dur):
    if spec["mode"] == "burst":
        return [(burst_at(dur), "thump")]
    if spec["mode"] == "burn":
        # A pop as each of the five groups joins.
        return count_events(lambda t: 5 * (t / BURN_CYCLE - JOINED) + 5, dur, "pop")
    return [(0.1, "whoosh")]


SOUNDS = {"spins": _spins_sounds, "moon_face": _moon_sounds, "drop_race": _drop_sounds,
          "star_forge": _forge_sounds}
