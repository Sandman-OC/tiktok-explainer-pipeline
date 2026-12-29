"""Diagrams for Mechanism Explainer' technology in buildings and streets: the fire
sprinkler, the loop that lets traffic lights feel a car, satellite
positioning and the escalator, and one more short-loop power tool, the impact
wrench.

Scenes follow the same contract and drawing style as scenes_mechanism, and
each moves by its machine's own working: steps carried round a chain with
their second wheels on their own track, circles whose radii are real
distances, a hammer that turns half a turn between blows."""
import math
import random

import skia

from .bodies import draw_body
from .config import SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W
from .draw import clamp, ease, ease_out, label, lerp, paint, phase, rgb
from .scenes_household import WATER, _bar, _rrect, _tags
from .scenes_mechanism import (ACCENT, BRASS, INK, LINE, MID_Y, STEEL, STEEL_DARK, _caption, _fill,
                               _part)
from .sound import count_events

CENTRE = (SAFE_LEFT + SAFE_RIGHT) / 2     # between TikTok's buttons and the left edge
RED, GREEN, FLAME = "#ff4d4d", "#4cd07d", "#ff8a2a"


def _poly(points):
    path = skia.Path()
    for i, p in enumerate(points):
        path.moveTo(*p) if i == 0 else path.lineTo(*p)
    path.close()
    return path


# Fire sprinkler ---------------------------------------------------------------

BURST_C = 68.0        # the temperature that breaks the bulb


def bulb_temp(spec, t, dur):
    """The bulb's temperature in degrees Celsius over the beat."""
    lo = spec.get("temp_from", 21.0)
    return lerp(lo, spec.get("temp_to", lo), ease(phase(t, 0.3, max(0.3, dur * 0.38))))


def burst_time(spec, dur, step=1 / 240):
    """Seconds into the beat when the bulb breaks, or None. A beat that
    starts at the breaking temperature starts with the water on."""
    if spec.get("temp_from", 21.0) >= BURST_C:
        return 0.0
    t = 0.0
    while t < dur:
        if bulb_temp(spec, t, dur) >= BURST_C - 1e-6:
            return t
        t += step
    return None


def _spray(c, x, y, spread, drop, t, since, n=70):
    """Water leaving a deflector at (x, y) in a dome, `since` seconds after
    it began."""
    rnd = random.Random(9)
    for _ in range(n):
        side, start, speed = rnd.uniform(-1, 1), rnd.random(), rnd.uniform(0.9, 1.3)
        u = (t * speed + start) % 1.0
        if u > since * speed:
            continue
        c.drawCircle(x + spread * side * u, y + drop * u * u - 26 * u * (1 - abs(side)) + 6, 6.5,
                     paint(rgb(WATER, 0.9 * (1 - u * 0.5))))


def _fire(c, x, base, size, t):
    for k, (color, scale) in enumerate(((RED, 1.0), (FLAME, 0.72), ("#ffd54a", 0.42))):
        h, w = 210 * size * scale, 74 * size * scale
        sway = 12 * size * math.sin(t * 7 + k)
        path = skia.Path()
        path.moveTo(x - w, base)
        path.cubicTo(x - w * 1.2, base - h * 0.45, x - w * 0.2 + sway, base - h * 0.55, x + sway, base - h)
        path.cubicTo(x + w * 0.35 + sway, base - h * 0.55, x + w * 1.2, base - h * 0.4, x + w, base)
        path.close()
        c.drawPath(path, paint(rgb(color)))


def sprinkler(c, t, dur, spec, ctx):
    """A fire sprinkler. mode "head": one sprinkler cut open under its pipe;
    its glass bulb props a plug in the pipe's mouth until the liquid inside
    grows enough to break it. mode "room": four sprinklers on one ceiling
    with a fire under one of them.

    spec: mode; temp_from, temp_to (degrees Celsius at the bulb; it breaks at
    68, with the water on from the start where temp_from is there already);
    for "room", all (every one sprays, as in films) or smoke (smoke and
    no fire, so none does); labels, highlight, caption."""
    at = burst_time(spec, dur)
    since = t - at if at is not None and t >= at else None
    if spec.get("mode", "head") == "room":
        _sprinkler_room(c, t, spec, since)
    else:
        _sprinkler_head(c, t, spec, bulb_temp(spec, t, dur), since)
    _caption(c, spec, t)


def _sprinkler_head(c, t, spec, temp, since):
    x, ceiling, mouth = CENTRE + 40, STAGE_TOP + 110, STAGE_TOP + 200
    boss, plate = mouth + 270, mouth + 300
    hot = clamp((temp - 21) / (BURST_C - 21))
    # Hot air climbing to the ceiling.
    if hot > 0:
        for k in range(16):
            u = (t * 0.45 + k / 16) % 1.0
            hx = x + (-330 + 660 * ((k * 7) % 16) / 15) + 18 * math.sin(t * 3 + k)
            hy = lerp(STAGE_BOTTOM - 70, ceiling + 30, u)
            c.drawLine(hx, hy, hx + 12 * math.sin(t * 5 + k), hy - 46,
                       paint(rgb(FLAME, 0.6 * hot * math.sin(math.pi * u)), stroke=9))
    c.drawRect(skia.Rect(SAFE_LEFT, ceiling - 26, SAFE_RIGHT, ceiling), paint(rgb("#c9d2db")))
    # The pipe, full of water, and the collar it ends in.
    _rrect(c, x - 74, STAGE_TOP - 30, x + 74, mouth, _part("pipe", spec, STEEL_DARK), 8)
    c.drawRect(skia.Rect(x - 46, STAGE_TOP - 26, x + 46, mouth + 2), paint(rgb(_part("water", spec, WATER))))
    for k in range(6):
        y = STAGE_TOP - 16 + ((k * 41 + (t * 160 if since is not None else 0)) % 220)
        c.drawCircle(x - 28 + (k * 23) % 58, y, 5, paint(rgb("#ffffff", 0.5)))
    # The frame's two arms and the deflector they hold.
    for s in (-1, 1):
        arm = skia.Path()
        arm.moveTo(x + s * 62, mouth - 6)
        arm.cubicTo(x + s * 128, mouth + 90, x + s * 118, mouth + 200, x + s * 14, boss)
        c.drawPath(arm, paint(rgb(INK), stroke=30))
        c.drawPath(arm, paint(rgb(BRASS), stroke=22))
    _rrect(c, x - 24, boss - 16, x + 24, plate, BRASS, 6)
    if since is None:
        # The bulb and, over it, the plug it props in the pipe's mouth.
        _rrect(c, x - 50, mouth - 16, x + 50, mouth + 14, _part("plug", spec, "#e8c987"), 5)
        glass = skia.RRect.MakeRectXY(skia.Rect(x - 27, mouth + 14, x + 27, boss - 16), 26, 26)
        c.drawRRect(glass, paint(rgb(ACCENT if spec.get("highlight") == "glass bulb" else RED, 0.9)))
        # The bubble the liquid leaves shrinks as the liquid grows.
        c.drawCircle(x, mouth + 48, 15 * (1 - hot) + 1.5, paint(rgb("#ffe1e1", 0.95)))
        c.drawRRect(glass, paint(rgb("#ffffff", 0.85), stroke=5))
    else:
        c.drawRect(skia.Rect(x - 34, mouth, x + 34, boss - 16), paint(rgb(WATER, 0.9)))
        _spray(c, x, plate + 22, 420, STAGE_BOTTOM - 90 - plate, t, since, n=130)
        if since < 0.9:
            rnd = random.Random(4)
            for _ in range(16):
                ang, v = rnd.uniform(0, math.tau), rnd.uniform(180, 520)
                sx, sy = x + v * since * math.cos(ang), mouth + 120 + v * since * math.sin(ang) + 500 * since ** 2
                c.drawPath(_poly([(sx, sy - 14), (sx + 10, sy + 6), (sx - 9, sy + 9)]),
                           paint(rgb("#ffd6d6", 1 - since / 0.9)))
            plug = skia.Rect.MakeXYWH(x - 50 + 330 * since, mouth + 900 * since ** 2, 100, 30)
            c.drawRRect(skia.RRect.MakeRectXY(plug, 5, 5),
                        paint(rgb("#e8c987", 1 - since / 0.9)))
    for k in range(-4, 5):
        _rrect(c, x + k * 32 - 11, plate, x + k * 32 + 11, plate + 20, _part("deflector", spec, BRASS), 4)
    c.drawRect(skia.Rect(x - 140, plate - 3, x + 140, plate + 9), paint(rgb(_part("deflector", spec, BRASS))))
    if "temp_to" in spec:
        tx, top, bulb = SAFE_LEFT + 80, ceiling + 190, STAGE_BOTTOM - 130
        _rrect(c, tx - 17, top, tx + 17, bulb, "#e9eef4", 17)
        c.drawRect(skia.Rect(tx - 7, lerp(bulb, top + 20, temp / 80), tx + 7, bulb), paint(rgb(RED)))
        c.drawCircle(tx, bulb + 10, 32, paint(rgb(RED)))
        c.drawCircle(tx, bulb + 10, 32, paint(rgb(INK), stroke=LINE))
        label(c, f"{temp:.0f}°C", tx, top - 28, 52, ACCENT if temp >= BURST_C - 0.5 else "#ffffff")
    _tags(c, spec, t, {
        "water": (x + 20, ceiling - 60, SAFE_RIGHT - 110, STAGE_TOP + 40),
        "plug": (x + 48, mouth, SAFE_RIGHT - 110, mouth + 20),
        "glass bulb": (x + 24, mouth + 130, SAFE_RIGHT - 110, mouth + 170),
        "deflector": (x + 130, plate, SAFE_RIGHT - 110, plate - 74),
    })


def _sprinkler_room(c, t, spec, since):
    ceiling, floor = STAGE_TOP + 90, STAGE_BOTTOM - 90
    c.drawRect(skia.Rect(SAFE_LEFT, ceiling, SAFE_RIGHT, floor), paint(rgb("#16324a")))
    c.drawRect(skia.Rect(SAFE_LEFT, ceiling - 24, SAFE_RIGHT, ceiling), paint(rgb("#c9d2db")))
    c.drawRect(skia.Rect(SAFE_LEFT, floor, SAFE_RIGHT, floor + 20), paint(rgb("#7d8a96")))
    c.drawRect(skia.Rect(SAFE_LEFT, ceiling - 62, SAFE_RIGHT, ceiling - 38), paint(rgb(WATER)))
    heads = [SAFE_LEFT + (k + 0.5) * (SAFE_RIGHT - SAFE_LEFT) / 4 for k in range(4)]
    fx = heads[1]
    smoke = spec.get("smoke")
    # A smoking toaster, or a burning bin; the fire shrinks under the water.
    for k in range(14):
        u = (t * 0.28 + k / 14) % 1.0
        spread = 40 + 330 * max(0.0, u - 0.55) * (1 if k % 2 else -1)
        c.drawCircle(fx + 24 * math.sin(k * 2.4 + t) + spread * (u > 0.55),
                     lerp(floor - 130, ceiling + 34, min(1, u * 1.5)),
                     20 + 26 * u, paint(rgb("#aab4bd", (0.42 if smoke else 0.2) * (1 - u))))
    if smoke:
        _rrect(c, fx - 66, floor - 96, fx + 66, floor, STEEL, 16)
        c.drawRect(skia.Rect(fx - 40, floor - 104, fx + 40, floor - 92), paint(rgb(INK)))
    else:
        _fire(c, fx, floor - 64, 0.86 * (1 - 0.6 * ease(phase(since, 0.6, 2.4)) if since is not None else 1.0), t)
        _fill(c, _poly([(fx - 78, floor - 84), (fx + 78, floor - 84), (fx + 58, floor), (fx - 58, floor)]),
              "#4b5865")
    for k, x in enumerate(heads):
        c.drawRect(skia.Rect(x - 9, ceiling - 40, x + 9, ceiling + 14), paint(rgb(STEEL_DARK)))
        on = since is not None and not smoke and (spec.get("all") or k == 1)
        if on:
            c.save()
            c.clipRect(skia.Rect(SAFE_LEFT, ceiling, SAFE_RIGHT, floor))
            _spray(c, x, ceiling + 44, 150, floor - ceiling - 60, t + k * 0.13, since)
            c.restore()
        else:
            _rrect(c, x - 7, ceiling + 12, x + 7, ceiling + 40, RED, 6, outline=False)
        c.drawRect(skia.Rect(x - 32, ceiling + 40, x + 32, ceiling + 48), paint(rgb(BRASS)))
    _tags(c, spec, t, {
        "only this one": (fx + 34, ceiling + 44, heads[2] + 60, ceiling + 170),
    })


# Traffic light loop ------------------------------------------------------------

def _car_top(c, x, front, color="#3f8efc"):
    """A car seen from above, its nose at y = front, pointing up the stage."""
    _rrect(c, x - 98, front, x + 98, front + 400, color, 46)
    _rrect(c, x - 78, front + 104, x + 78, front + 168, "#16222e", 18, outline=False)
    _rrect(c, x - 74, front + 300, x + 74, front + 346, "#16222e", 14, outline=False)
    _rrect(c, x - 80, front + 176, x + 80, front + 292, "#62a6ff", 12, outline=False)
    for s in (-1, 1):
        c.drawCircle(x + s * 68, front + 18, 13, paint(rgb("#fff6cf")))


def _bike_top(c, x, front):
    c.drawLine(x, front, x, front + 210, paint(rgb(INK), stroke=16))
    c.drawLine(x, front, x, front + 70, paint(rgb("#d8dde3"), stroke=9))
    c.drawLine(x, front + 140, x, front + 210, paint(rgb("#d8dde3"), stroke=9))
    c.drawLine(x - 44, front + 62, x + 44, front + 62, paint(rgb("#d8dde3"), stroke=10))
    c.drawOval(skia.Rect(x - 46, front + 88, x + 46, front + 146), paint(rgb("#e2574c")))
    c.drawCircle(x, front + 106, 25, paint(rgb("#ffd23f")))


def traffic_loop(c, t, dur, spec, ctx):
    """The wire loop under the road at traffic lights. mode "plan": the lane
    from above, with the loop cut into it behind the stop line, wired to the
    control box. mode "section": the road cut through, with the loop's field
    reaching up into a car's metal floor.

    spec, "plan": vehicle ("car", "bike" or none), arrive (true to roll in
    over the beat, else it is there already), stop ("over" the loop or
    "short" of it), green (true lets the light change once the car is felt),
    camera (true for a camera over the lights in place of the loop).
    spec, "section": car (true for a car over the loop, "arrive" to roll in).
    Both: labels, highlight, caption."""
    if spec.get("mode", "plan") == "section":
        _loop_section(c, t, dur, spec)
    else:
        _loop_plan(c, t, dur, spec)
    _caption(c, spec, t)


def loop_events(spec, dur):
    """(seconds until the vehicle stands still, seconds until the light goes
    green or None) for a "plan" beat."""
    stopped = dur * 0.45 if spec.get("arrive") else 0.0
    felt = spec.get("vehicle") == "car" and spec.get("stop", "over") == "over"
    return stopped, (stopped + dur * 0.3 if felt and spec.get("green") else None)


def _loop_plan(c, t, dur, spec):
    lane, stop_y = 330, STAGE_TOP + 130
    x = CENTRE - 36
    c.drawRect(skia.Rect(x - lane / 2 - 40, STAGE_TOP - 20, x + lane / 2 + 40, STAGE_BOTTOM + 20),
               paint(rgb("#3a4149")))
    for s in (-1, 1):
        c.drawLine(x + s * lane / 2, stop_y, x + s * lane / 2, STAGE_BOTTOM + 20,
                   paint(rgb("#ffffff", 0.8), stroke=8))
    c.drawRect(skia.Rect(x - lane / 2, stop_y - 12, x + lane / 2, stop_y + 12),
               paint(rgb(_part("stop line", spec, "#ffffff"))))
    # The loop: a sawn slot, filled over, with wire in it, and its lead.
    stopped, green_at = loop_events(spec, dur)
    vehicle, short = spec.get("vehicle"), spec.get("stop", "over") == "short"
    over = bool(vehicle) and not short and t >= stopped
    loop = skia.Rect(x - 108, stop_y + 60, x + 108, stop_y + 330)
    felt = over and vehicle == "car"
    wire = ACCENT if felt or spec.get("highlight") == "wire loop" else "#c8743a"
    box = skia.Rect(SAFE_RIGHT - 150, stop_y + 190, SAFE_RIGHT - 20, stop_y + 370)
    lead = skia.Path()
    lead.moveTo(loop.right(), loop.bottom() - 40)
    lead.lineTo(box.left(), loop.bottom() - 40)
    outline = skia.Path()
    outline.addRect(loop)
    camera = spec.get("camera")
    for path in () if camera else (outline, lead):
        c.drawPath(path, paint(rgb("#14181c"), stroke=22))
        c.drawPath(path, paint(rgb(wire), stroke=8))
    if vehicle:
        rest = stop_y + (28 if not short else 372)
        y = lerp(STAGE_BOTTOM + 60, rest, ease_out(phase(t, 0.0, stopped))) if stopped else rest
        c.save()
        c.clipRect(skia.Rect(0, STAGE_TOP - 20, W, STAGE_BOTTOM + 20))
        if vehicle == "car":
            _car_top(c, x, y)
        else:
            _bike_top(c, x, y + 40)
        c.restore()
        if over and not camera:
            # The wire shows through the car, so the loop is seen to work.
            c.drawPath(outline, paint(rgb(wire, 0.75), stroke=6))
    _rrect(c, box.left(), box.top(), box.right(), box.bottom(), _part("control box", spec, "#7c8a97"), 10)
    if felt and not camera:
        beat = 0.5 + 0.5 * math.sin(t * 9)
        c.drawCircle(box.centerX(), box.top() + 44, 15, paint(rgb(ACCENT, 0.4 + 0.6 * beat)))
        for k in range(3):
            u = (t * 1.1 + k / 3) % 1.0
            c.drawCircle(lerp(loop.right(), box.left(), u), loop.bottom() - 40, 9, paint(rgb("#ffffff")))
    # The light on its post, wired up from the box.
    lx, ly = SAFE_RIGHT - 85, STAGE_TOP - 6
    if camera:
        eye = (lx - 78, ly + 120)
        seen = _poly([eye, (x - lane / 2 + 10, stop_y + 30), (x + lane / 2 - 10, stop_y + 440)])
        c.drawPath(seen, paint(rgb(ACCENT, 0.2 + 0.06 * math.sin(t * 5))))
        c.drawPath(seen, paint(rgb(ACCENT, 0.7), stroke=4))
        _rrect(c, eye[0] - 8, eye[1] - 24, lx - 40, eye[1] + 24, "#d8dde3", 8)
        c.drawCircle(*eye, 15, paint(rgb("#12181e")))
    c.drawLine(lx, box.top(), lx, ly + 230, paint(rgb(STEEL_DARK), stroke=14))
    _rrect(c, lx - 46, ly, lx + 46, ly + 240, "#12181e", 20)
    green = green_at is not None and t >= green_at
    for k, (color, on) in enumerate(((RED, not green), ("#ffc83d", False), (GREEN, green))):
        yy = ly + 46 + k * 74
        if on:
            c.drawCircle(lx, yy, 44, paint(rgb(color, 0.3)))
        c.drawCircle(lx, yy, 29, paint(rgb(color, 1.0 if on else 0.16)))
    _tags(c, spec, t, {
        "wire loop": (loop.left(), loop.centerY(), SAFE_LEFT + 84, loop.centerY() + 150),
        "camera": (lx - 60, ly + 96, x + 130, stop_y - 66),
        "stop line": (x - lane / 2 + 10, stop_y, SAFE_LEFT + 84, stop_y - 66),
        "control box": (box.centerX(), box.bottom(), SAFE_RIGHT - 100, box.bottom() + 110),
    })


def _loop_section(c, t, dur, spec):
    road, deep = MID_Y + 160, 70
    c.drawRect(skia.Rect(SAFE_LEFT, road, SAFE_RIGHT, STAGE_BOTTOM - 80), paint(rgb("#3a4149")))
    c.drawRect(skia.Rect(SAFE_LEFT, road, SAFE_RIGHT, road + 8), paint(rgb("#8b96a1")))
    wires = (CENTRE - 170, CENTRE + 170)
    car = spec.get("car")
    p = ease_out(phase(t, 0.2, dur * 0.5)) if car == "arrive" else (1.0 if car else 0.0)
    offset = (1 - p) * 900
    # The field: rings round each side of the loop, swelling and shrinking as
    # its current flips; the car's floor pushes them back down.
    swing = math.sin(math.tau * 0.7 * t)
    near = clamp(1 - offset / 300) if car else 0.0
    c.save()
    c.clipRect(skia.Rect(0, STAGE_TOP, W, STAGE_BOTTOM - 80))
    for wx in wires:
        for k in range(1, 6):
            r = 50 * k * (0.92 + 0.08 * swing)
            top = min(r, lerp(r, 64 + 9 * k, near))
            c.drawOval(skia.Rect(wx - r, road + deep - top - (r - top) * 0.1, wx + r, road + deep + r * 0.55),
                       paint(rgb(_part("magnetic field", spec, "#7cc4ff"),
                                 (0.9 - 0.13 * k) * (0.5 + 0.5 * abs(swing))),
                             stroke=6))
    c.restore()
    for wx in wires:
        c.drawRect(skia.Rect(wx - 12, road, wx + 12, road + deep + 16), paint(rgb("#14181c")))
        c.drawCircle(wx, road + deep, 15, paint(rgb(_part("wire loop", spec, "#c8743a"))))
        c.drawCircle(wx, road + deep, 15, paint(rgb("#ffffff", 0.7), stroke=3))
    if car:
        x, floor = CENTRE + offset, road - 62
        c.save()
        c.clipRect(skia.Rect(0, STAGE_TOP, W, STAGE_BOTTOM))
        body = skia.Path()
        body.moveTo(x - 330, floor)
        body.lineTo(x - 330, floor - 74)
        body.cubicTo(x - 320, floor - 120, x - 230, floor - 122, x - 200, floor - 126)
        body.cubicTo(x - 150, floor - 226, x - 110, floor - 236, x - 60, floor - 236)
        body.lineTo(x + 90, floor - 236)
        body.cubicTo(x + 170, floor - 232, x + 200, floor - 150, x + 230, floor - 126)
        body.cubicTo(x + 330, floor - 118, x + 334, floor - 90, x + 334, floor)
        body.close()
        _fill(c, body, "#3f8efc")
        for window in (((-150, 132), (-100, 208), (6, 208), (6, 132)), ((24, 132), (24, 208), (96, 208), (160, 132))):
            _fill(c, _poly([(x + wx, floor - wy) for wx, wy in window]), "#16222e")
        for s in (-1, 1):
            c.drawCircle(x + s * 215, road - 58, 58, paint(rgb("#14181c")))
            c.drawCircle(x + s * 215, road - 58, 27, paint(rgb(STEEL)))
        c.restore()
        # Currents swirling in the metal floor over the loop.
        if near > 0:
            for k in range(3):
                w, h = 150 - 46 * k, 24 - 7 * k
                oval = skia.Rect(x - w, floor - 6 - h, x + w, floor - 6 + h)
                c.drawOval(oval, paint(rgb(ACCENT, 0.95 * near), stroke=5))
                a = -t * 4 + k
                c.drawCircle(x + w * math.cos(a), floor - 6 + h * math.sin(a), 8, paint(rgb("#ffffff", near)))
    _tags(c, spec, t - (dur * 0.5 if car == "arrive" else 0), {
        "wire loop": (wires[0], road + deep, SAFE_LEFT + 110, STAGE_BOTTOM - 14),
        "magnetic field": (wires[0] - 90, road + deep - 60, SAFE_LEFT + 160, MID_Y - 150),
        "swirling currents": (CENTRE + 60, road - 70, SAFE_RIGHT - 190, STAGE_TOP + 190),
    })


# Satellite positioning ---------------------------------------------------------

SATS = 31
EARTH_KM, ORBIT_KM = 6371, 26600       # Earth's radius and the satellites' orbit's
YOU = (CENTRE + 20, MID_Y + 30)
_OVER = ((SAFE_LEFT + 150, STAGE_TOP + 270), (SAFE_RIGHT - 130, STAGE_TOP + 300),
         (CENTRE + 190, STAGE_BOTTOM - 110), (SAFE_LEFT + 150, STAGE_BOTTOM - 150))
_LINES = ("#ff9f1c", "#7cc4ff", "#7fe08a", "#ffffff")


def _satellite(c, x, y, k=1.0):
    for s in (-1, 1):
        panel = skia.Rect.MakeXYWH(x + s * 34 * k - 21 * k, y - 11 * k, 42 * k, 22 * k)
        c.drawRect(panel, paint(rgb("#2f6fd6")))
        c.drawRect(panel, paint(rgb("#cfe0ff"), stroke=2.5 * k))
    _rrect(c, x - 13 * k, y - 17 * k, x + 13 * k, y + 17 * k, BRASS, 4 * k)


def _phone(c, x, y, k=1.0):
    _rrect(c, x - 34 * k, y - 62 * k, x + 34 * k, y + 62 * k, "#e9eef4", 12 * k)
    c.drawRect(skia.Rect(x - 27 * k, y - 48 * k, x + 27 * k, y + 46 * k), paint(rgb("#1d7a4c")))
    c.drawCircle(x, y - 6 * k, 11 * k, paint(rgb(ACCENT)))


def gps(c, t, dur, spec, ctx):
    """How a phone finds itself by satellite. mode "orbit": the satellites
    round Earth, their orbit's size to scale. mode "delay": one signal on its
    way down, with the time it takes. mode "circles": a map with a circle for
    each satellite's distance; the phone is where they all cross.

    spec: caption; for "delay", value (the travel time shown on arrival); for
    "circles", count (satellites used), before (how many are there from the
    start), slack (pixels every circle starts out too big by, from a wrong
    clock) and slack_to."""
    mode = spec["mode"]
    fade = ease(phase(t, 0.2, 0.5))
    if mode == "orbit":
        cx, cy, r = CENTRE, MID_Y - 20, 370
        spots = []
        for k in range(SATS):
            plane = k % 6
            ang = t * 0.35 + math.tau * (k // 6) / (6 if plane == 0 else 5) + plane * 0.7
            node, inc = math.pi * plane / 3, math.radians(55)
            x, y, z = math.cos(ang), math.sin(ang) * math.cos(inc), math.sin(ang) * math.sin(inc)
            u, v = x * math.cos(node) - y * math.sin(node), x * math.sin(node) + y * math.cos(node)
            spots.append((v, cx + r * u, cy - r * z))
        for v, x, y in spots:
            if v > 0:
                _satellite(c, x, y, 0.55)
        draw_body(c, "earth", cx, cy, r * EARTH_KM / ORBIT_KM, spin=t * 0.25)
        for v, x, y in spots:
            if v <= 0:
                _satellite(c, x, y, 0.85)
    elif mode == "delay":
        sx, sy, px, py = SAFE_LEFT + 160, STAGE_TOP + 130, SAFE_RIGHT - 190, STAGE_BOTTOM - 210
        go = max(0.8, dur * 0.55)
        p = phase(t, 0.4, go)
        c.drawLine(sx, sy, px, py, paint(rgb("#ffffff", 0.2), stroke=4))
        x, y = lerp(sx, px, p), lerp(sy, py, p)
        c.drawLine(sx, sy, x, y, paint(rgb(ACCENT, 0.9), stroke=7))
        if 0 < p < 1:
            for k in range(3):
                c.drawCircle(x, y, 16 + 15 * k, paint(rgb(ACCENT, 0.9 - 0.27 * k), stroke=5))
        _satellite(c, sx, sy, 1.7)
        _phone(c, px, py, 1.3)
        label(c, "time sent", sx, sy - 62, 36, alpha=fade)
        label(c, "time received", px - 20, py + 130, 36, alpha=fade)
        label(c, spec["value"], CENTRE + 150, MID_Y - 120, 80, ACCENT, alpha=ease(phase(t, 0.4 + go, 0.3)))
    else:
        _streets(c)
        slack = lerp(spec.get("slack", 0.0), spec.get("slack_to", spec.get("slack", 0.0)),
                     ease(phase(t, dur * 0.35, dur * 0.3)))
        before, n = spec.get("before", 0), spec["count"]
        c.save()
        c.clipRect(skia.Rect(SAFE_LEFT, STAGE_TOP - 10, SAFE_RIGHT, STAGE_BOTTOM - 60))
        for k in range(n):
            a = 1.0 if k < before else ease(phase(t, 0.3 + 0.5 * (k - before), 0.6))
            x, y = _OVER[k]
            r = math.hypot(YOU[0] - x, YOU[1] - y) + slack
            c.drawCircle(x, y, r * a, paint(rgb(_LINES[k], 0.95 * a), stroke=8))
        c.restore()
        for k in range(n):
            _satellite(c, *_OVER[k], 1.0)
        there = ease(phase(t, 0.3 + 0.5 * (n - before), 0.5)) if before < n else 1.0
        # Where the circles put the phone: two places for two of them.
        if n == 2:
            for x, y in crossings(_OVER[0], _OVER[1], YOU):
                _pin(c, x, y, there, "?")
        elif n >= 3:
            _pin(c, *YOU, there * (1 - clamp(abs(slack) / 12)), "")
            if abs(slack) > 1:
                label(c, "?", YOU[0], YOU[1] + 22, 64, alpha=there * clamp(abs(slack) / 12))
    _caption(c, spec, t)


def crossings(a, b, p):
    """The two points where circles centred on a and b, both passing through
    p, meet: p itself and its mirror image in the line from a to b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    k = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    fx, fy = a[0] + k * dx, a[1] + k * dy
    return p, (2 * fx - p[0], 2 * fy - p[1])


def _streets(c):
    c.drawRect(skia.Rect(SAFE_LEFT, STAGE_TOP - 10, SAFE_RIGHT, STAGE_BOTTOM - 60), paint(rgb("#1c3a4f")))
    road = paint(rgb("#35586f"), stroke=16)
    for x in range(SAFE_LEFT + 80, SAFE_RIGHT, 170):
        c.drawLine(x, STAGE_TOP - 4, x, STAGE_BOTTOM - 66, road)
    for y in range(STAGE_TOP + 90, STAGE_BOTTOM - 70, 150):
        c.drawLine(SAFE_LEFT + 6, y, SAFE_RIGHT - 6, y, road)


def _pin(c, x, y, a, text):
    if a <= 0:
        return
    c.drawCircle(x, y, 34 * a, paint(rgb(ACCENT, 0.35 * a)))
    c.drawCircle(x, y, 19 * a, paint(rgb(RED, a)))
    c.drawCircle(x, y, 19 * a, paint(rgb("#ffffff", a), stroke=5))
    label(c, text, x + 52, y + 16, 56, alpha=a)


# Escalator -----------------------------------------------------------------------

# In step widths: the flat runs at each landing, the slope's length and angle,
# the bends between them and the wheels the chain turns round at the ends.
FLAT, SLOPE, ANGLE, BEND, TURN = 2.6, 6.2, math.radians(30), 1.6, 0.86
BACK_WHEEL = (-0.5, -0.64)     # from a step's front wheel, with the tread level


def _chain():
    """The chain's loop as [(x, y, step's own angle)], anticlockwise from the
    start of the lower landing, up the slope, round and back underneath. A
    step stays level all the way up, turns over round the top wheel and rides
    home upside down."""
    pts, x, y, a = [], 0.0, 0.0, 0.0

    def straight(length, tilt):
        nonlocal x, y
        for _ in range(int(length / 0.02)):
            x, y = x + 0.02 * math.cos(a), y + 0.02 * math.sin(a)
            pts.append((x, y, tilt))

    def bend(angle, radius, tilt0, tilt1):
        nonlocal x, y, a
        n = int(abs(angle) * radius / 0.02) + 1
        for k in range(n):
            a += angle / n
            x, y = x + abs(angle) * radius / n * math.cos(a), y + abs(angle) * radius / n * math.sin(a)
            pts.append((x, y, lerp(tilt0, tilt1, (k + 1) / n)))
    straight(FLAT, 0)
    bend(ANGLE, BEND, 0, 0)
    straight(SLOPE, 0)
    bend(-ANGLE, BEND, 0, 0)
    straight(FLAT, 0)
    # Clockwise round the top wheel, back under, and round the bottom one.
    bend(-math.pi, TURN, 0, -math.pi)
    straight(FLAT, -math.pi)
    bend(ANGLE, BEND, -math.pi, -math.pi)
    straight(SLOPE, -math.pi)
    bend(-ANGLE, BEND, -math.pi, -math.pi)
    straight(FLAT, -math.pi)
    bend(-math.pi, TURN, -math.pi, -math.tau)
    return pts


CHAIN = _chain()
_TOP_END = int(FLAT / 0.02) * 2 + int(SLOPE / 0.02) + 2 * (int(ANGLE * BEND / 0.02) + 1)
LENGTH = 0.02 * len(CHAIN)
STEPS = round(LENGTH)


def step_at(s):
    """(front wheel, back wheel, angle) of a step s step widths along the
    chain, in step widths with y up."""
    x, y, tilt = CHAIN[int((s % LENGTH) / 0.02) % len(CHAIN)]
    bx, by = BACK_WHEEL
    return ((x, y), (x + bx * math.cos(tilt) - by * math.sin(tilt),
                     y + bx * math.sin(tilt) + by * math.cos(tilt)), tilt)


_VIEWS = {"whole": (6.08, 1.9, 58), "step": (5.2, 1.0, 200), "top": (10.45, 3.3, 150)}
_STEP = ((-1.0, 0.14), (0.0, 0.14), (0.0, -0.1), (-0.4, -0.72), (-0.6, -0.72), (-0.8, -0.44), (-1.0, -0.36))


def escalator(c, t, dur, spec, ctx):
    """An escalator with its side taken off: steps on an endless chain, each
    with a front pair of wheels on the chain's track and a back pair on a
    track of their own.

    spec: view ("whole", "step" or "top") and view_from to move
    there from another, speed (steps a second), riders (true for two people),
    labels, highlight, caption."""
    p = ease(phase(t, 0.0, dur * 0.5))
    v1 = _VIEWS[spec.get("view", "whole")]
    v0 = _VIEWS[spec.get("view_from", spec.get("view", "whole"))]
    k = math.exp(lerp(math.log(v0[2]), math.log(v1[2]), p))
    ox, oy = lerp(v0[0], v1[0], p), lerp(v0[1], v1[1], p)
    mid = MID_Y - 10

    def at(x, y):
        return CENTRE + (x - ox) * k, mid - (y - oy) * k
    travel = t * spec.get("speed", 0.8)
    pitch = LENGTH / STEPS
    c.save()
    c.clipRect(skia.Rect(SAFE_LEFT, STAGE_TOP + 10, SAFE_RIGHT, STAGE_BOTTOM - 70))
    c.drawRect(skia.Rect(SAFE_LEFT, STAGE_TOP, SAFE_RIGHT, STAGE_BOTTOM), paint(rgb("#0d2033")))
    # Handrail over a glass side, moving with the steps.
    rail = skia.Path()
    side = skia.Path()
    top_run = CHAIN[20:_TOP_END - 20:10]
    for i, (x, y, _) in enumerate(top_run):
        q = at(x - 0.4, y + 2.1)
        rail.moveTo(*q) if i == 0 else rail.lineTo(*q)
        side.moveTo(*q) if i == 0 else side.lineTo(*q)
    for x, y, _ in reversed(top_run):
        side.lineTo(*at(x - 0.4, y + 0.1))
    side.close()
    c.drawPath(side, paint(rgb("#9fd0ff", 0.1)))
    c.drawPath(rail, paint(rgb(INK), stroke=0.3 * k))
    c.drawPath(rail, paint(rgb(_part("handrail", spec, "#3d4a57")), stroke=0.2 * k))
    for j in range(40):
        s = (j + travel) % 40 * 0.5
        i = int(s / 0.02)
        if 20 < i < _TOP_END - 20:
            x, y, _ = CHAIN[i]
            c.drawCircle(*at(x - 0.4, y + 2.1), 0.05 * k, paint(rgb("#ffffff", 0.6)))
    ends = ((0.0, -TURN), (CHAIN[_TOP_END][0], CHAIN[_TOP_END][1] - TURN))
    # Under the floor plates at the landings a turning step is out of sight.
    lx, ux, uy = 0.55, CHAIN[_TOP_END][0] - 1.1, CHAIN[_TOP_END][1]
    c.save()
    for x0, x1, y in ((-4, lx, 0.0), (ux, ux + 8, uy)):
        c.clipRect(skia.Rect(at(x0, 0)[0], at(0, y + 8)[1], at(x1, 0)[0], at(0, y + 0.17)[1]),
                   skia.ClipOp.kDifference)
    steps = [step_at(j * pitch + travel) for j in range(STEPS)]
    for a, b, tilt in steps:
        co, si = math.cos(tilt), math.sin(tilt)
        shape = [at(a[0] + x * co - y * si, a[1] + x * si + y * co) for x, y in _STEP]
        _fill(c, _poly(shape), _part("step", spec, STEEL))
        c.drawLine(*shape[0], *shape[1], paint(rgb("#ffd23f"), stroke=max(3, 0.045 * k)))
    # The two tracks.
    front, back = skia.Path(), skia.Path()
    for i in range(0, len(CHAIN) + 6, 6):
        a, b, _ = step_at(i * 0.02)
        for path, q in ((front, a), (back, b)):
            path.moveTo(*at(*q)) if i == 0 else path.lineTo(*at(*q))
    c.drawPath(back, paint(rgb(_part("back track", spec, "#7cc4ff")), stroke=max(3, 0.05 * k)))
    c.drawPath(front, paint(rgb(_part("front track", spec, BRASS)), stroke=max(3, 0.05 * k)))

    def rollers(which, color, part):
        for step in steps:
            q = at(*step[which])
            c.drawCircle(*q, 0.115 * k, paint(rgb(_part(part, spec, color))))
            c.drawCircle(*q, 0.115 * k, paint(rgb(INK), stroke=max(2, 0.02 * k)))
    rollers(1, "#7cc4ff", "back wheels")
    # The wheels the chain turns round; the motor drives the top one.
    for i, (x, y) in enumerate(ends):
        q = at(x, y)
        r = (TURN - 0.08) * k
        c.drawCircle(*q, r, paint(rgb(_part("motor wheel", spec, STEEL_DARK) if i else STEEL_DARK)))
        c.drawCircle(*q, r, paint(rgb(INK), stroke=LINE))
        for j in range(6):
            a = -travel / TURN + j * math.pi / 3
            c.drawLine(q[0] + r * 0.25 * math.cos(a), q[1] - r * 0.25 * math.sin(a),
                       q[0] + r * 0.85 * math.cos(a), q[1] - r * 0.85 * math.sin(a),
                       paint(rgb(STEEL), stroke=max(3, 0.07 * k)))
    rollers(0, BRASS, "front wheels")
    c.restore()
    for j, color in ((4, "#e2574c"), (7, "#4cd07d")) if spec.get("riders") else ():
        s = (j * pitch + travel) % LENGTH
        if 1.0 < s < _TOP_END * 0.02 - 0.6:
            x, y = steps[j][0]
            _rider(c, *at(x - 0.5, y + 0.14), k, color)
    # The floor plates, whose comb teeth the steps slide under.
    for pts in ([(-3, 0.3), (lx, 0.3), (lx + 0.35, 0.17), (lx, 0.17), (-3, 0.17)],
                [(ux + 6, uy + 0.3), (ux, uy + 0.3), (ux - 0.35, uy + 0.17), (ux, uy + 0.17), (ux + 6, uy + 0.17)]):
        _fill(c, _poly([at(*q) for q in pts]), _part("comb", spec, "#c9d2db"))
    c.restore()
    if p >= 0.999 or v0 == v1:
        mid_step = _nearest_step(travel, pitch, ox + 0.45)
        a, b, _ = step_at(mid_step)
        _tags(c, spec, t - (dur * 0.5 if v0 != v1 else 0), {
            "front wheels": (*at(*a), SAFE_LEFT + 190, STAGE_TOP + 170),
            "back wheels": (*at(*b), SAFE_LEFT + 180, MID_Y + 270),
            "comb": (*at(ux - 0.2, uy + 0.22), CENTRE + 10, STAGE_TOP + 180),
            "handrail": (*at(6.0, _rail_y(6.0)), SAFE_LEFT + 200, STAGE_TOP + 70),
            "motor wheel": (*at(ends[1][0], ends[1][1]), SAFE_RIGHT - 170, STAGE_BOTTOM - 84),
            "front track": (*at(4.8, _track_y(4.8)), SAFE_LEFT + 190, STAGE_TOP + 170),
            "back track": (*at(4.6, _track_y(4.6 - BACK_WHEEL[0]) + BACK_WHEEL[1]), SAFE_LEFT + 180, MID_Y + 270),
        })
    _caption(c, spec, t)


def _track_y(x):
    return next(p[1] for p in CHAIN if p[0] >= x)


def _rail_y(x):
    return _track_y(x + 0.4) + 2.1


def _nearest_step(travel, pitch, x):
    """How far along the chain the step nearest to x on the way up is."""
    going_up = [s for s in ((j * pitch + travel) % LENGTH for j in range(STEPS)) if s < _TOP_END * 0.02]
    return min(going_up, key=lambda s: abs(step_at(s)[0][0] - x))


def _rider(c, x, y, k, color):
    _rrect(c, x - 0.2 * k, y - 0.72 * k, x + 0.2 * k, y, "#24394d", 0.08 * k)
    _rrect(c, x - 0.26 * k, y - 1.42 * k, x + 0.26 * k, y - 0.62 * k, color, 0.16 * k)
    c.drawCircle(x, y - 1.68 * k, 0.24 * k, paint(rgb("#e0a98c")))
    c.drawCircle(x, y - 1.68 * k, 0.24 * k, paint(rgb(INK), stroke=max(2, 0.03 * k)))


# Impact wrench ------------------------------------------------------------------

TWIST = 15.0           # degrees each blow turns the anvil and the bolt
PUSH = 0.2             # share of each cycle the hammer pushes the anvil along
CLEAR = 52.0           # degrees past a blow at which the hammer is clear of the anvil
DOG, EAR = 18.0, 14.0  # half the width of the hammer's dogs and the anvil's ears, in degrees


def wrench_state(u):
    """One blow's cycle, u from 0 to 1. Returns (degrees the anvil has turned
    since the blow began, degrees the hammer has turned, how far the hammer is
    slid back, 0 to 1). The hammer lands, pushes the anvil round, slides back
    over it against its spring, and swings half a turn to the next blow."""
    if u < PUSH:
        a = TWIST * ease(u / PUSH)
        return a, a, 0.0
    v = (u - PUSH) / (1 - PUSH)
    past = 180.0 * v ** 1.6
    back = ease(v / 0.12) * (1 - ease((past - CLEAR) / 30))
    return TWIST, TWIST + past, back


def impact_wrench(c, t, dur, spec, ctx):
    """An impact wrench's hammer and anvil, slowed right down: from the front
    above, from the side below. Drawn as a loop: twelve blows turn the bolt
    half a turn, and every part ends looking as it began.

    spec: blows (a whole multiple of 12 over the beat), labels, highlight,
    caption."""
    blows = spec.get("blows", 12)
    n = blows * (t / dur if dur else 0)
    k, u = int(n), n % 1.0
    anvil, hammer, back = wrench_state(u)
    anvil += k * TWIST
    # The hammer's dogs trail the anvil's ears by half of each one's width.
    hammer += k * (TWIST + 180.0) - (DOG + EAR)
    cx, cy = CENTRE, STAGE_TOP + 230

    def sector(r0, r1, mid, half):
        path = skia.Path()
        for i in range(9):
            a = math.radians(mid - half + 2 * half * i / 8)
            q = (cx + r1 * math.sin(a), cy - r1 * math.cos(a))
            path.moveTo(*q) if i == 0 else path.lineTo(*q)
        for i in range(9):
            a = math.radians(mid + half - 2 * half * i / 8)
            path.lineTo(cx + r0 * math.sin(a), cy - r0 * math.cos(a))
        path.close()
        return path
    ham, anv = _part("hammer", spec, BRASS), _part("anvil", spec, STEEL)
    c.drawCircle(cx, cy, 212, paint(rgb("#20384e")))
    # Slid back, the hammer is behind the anvil, so it is drawn first and dim.
    ring = skia.Path()
    ring.addCircle(cx, cy, 200)
    ring.addCircle(cx, cy, 168)
    ring.setFillType(skia.PathFillType.kEvenOdd)
    parts = [ring] + [sector(88, 172, hammer + s, DOG) for s in (0, 180)]
    for path in parts:
        _fill(c, path, ham)
        if back > 0:
            c.drawPath(path, paint(rgb("#20384e", 0.55 * back)))
    for s in (0, 180):
        _fill(c, sector(36, 140, anvil + s, EAR), anv)
    c.drawCircle(cx, cy, 62, paint(rgb(anv)))
    c.drawCircle(cx, cy, 62, paint(rgb(INK), stroke=LINE))
    square = [(cx + 34 * math.sin(math.radians(anvil + 45 + 90 * i)),
               cy - 34 * math.cos(math.radians(anvil + 45 + 90 * i))) for i in range(4)]
    _fill(c, _poly(square), "#d8dde3")
    # From the side: spring, hammer, anvil, and the socket on the bolt.
    y, x0 = STAGE_BOTTOM - 190, SAFE_LEFT + 50
    face = x0 + 380
    hx = face - 58 * back
    _bar(c, x0, y, face + 40, y, STEEL_DARK, 26)
    _rrect(c, x0 - 16, y - 96, x0 + 10, y + 96, STEEL_DARK, 6)
    coil = skia.Path()
    left, right = x0 + 10, hx - 150
    for i in range(13):
        q = (lerp(left, right, i / 12), y + (62 if i % 2 else -62))
        coil.moveTo(*q) if i == 0 else coil.lineTo(*q)
    c.drawPath(coil, paint(rgb(INK), stroke=18))
    c.drawPath(coil, paint(rgb(_part("spring", spec, "#c9d2db")), stroke=11))
    _rrect(c, hx - 150, y - 104, hx - 24, y + 104, ham, 10)
    # A dog is seen edge on: it runs up and down the face as the hammer turns.
    for s in (0, 180):
        a = math.radians(hammer + s)
        if math.sin(a) > -0.05:
            yy = y - 76 * math.cos(a)
            _rrect(c, hx - 24, yy - 24, hx + 14, yy + 24, ham, 5)
    _rrect(c, face + 18, y - 40, face + 70, y + 40, anv, 6)
    for s in (0, 180):
        a = math.radians(anvil + s)
        if math.sin(a) > -0.05:
            yy = y - 76 * math.cos(a)
            _rrect(c, face - 20, yy - 20, face + 18, yy + 20, anv, 5)
    _rrect(c, face + 18, y - 98, face + 40, y + 98, anv, 5)
    _bar(c, face + 70, y, face + 150, y, "#d8dde3", 40)
    _rrect(c, face + 140, y - 62, face + 260, y + 62, _part("socket", spec, STEEL_DARK), 10)
    for i in range(3):
        # Marks on the socket creep round with the anvil, 60 degrees apart.
        a = math.radians((anvil + 60 * i) % 180 - 90)
        yy = y + 58 * math.sin(a)
        c.drawLine(face + 146, yy, face + 254, yy, paint(rgb(INK, 0.75), stroke=5))
    _rrect(c, face + 260, y - 44, face + 300, y + 44, BRASS, 6)
    _rrect(c, face + 300, y - 24, SAFE_RIGHT - 10, y + 24, STEEL, 4)
    hit = 1 - u / 0.22
    if hit > 0:
        for s in (0, 180):
            a = math.radians(anvil - EAR + s)
            q = (cx + 118 * math.sin(a), cy - 118 * math.cos(a))
            c.drawCircle(*q, 26 + 26 * (1 - hit), paint(rgb("#ffffff", 0.9 * hit), stroke=8))
            c.drawCircle(*q, 15, paint(rgb("#fff3c4", hit)))
        label(c, "BLOW", SAFE_RIGHT - 90, cy + 40, 46, ACCENT, alpha=hit)
    _tags(c, spec, 9.0, {
        "hammer": (cx - 184, cy - 20, SAFE_LEFT + 90, STAGE_TOP + 80),
        "anvil": (cx + 40, cy + 20, SAFE_RIGHT - 80, STAGE_TOP + 80),
        "spring": (x0 + 90, y - 62, SAFE_LEFT + 90, y - 150),
        "bolt": (SAFE_RIGHT - 60, y - 24, SAFE_RIGHT - 70, y - 120),
    })
    _caption(c, spec, 9.0)


SCENES = {f.__name__: f for f in (sprinkler, traffic_loop, gps, escalator, impact_wrench)}


# Sounds -------------------------------------------------------------------------

def _sprinkler_sounds(spec, dur):
    # The glass breaks, then the water runs.
    at = burst_time(spec, dur)
    if not at or spec.get("smoke"):
        return []
    return [(at, "clack"), (at + 0.1, "whoosh")]


def _loop_sounds(spec, dur):
    if spec.get("mode", "plan") != "plan":
        return []
    stopped, green = loop_events(spec, dur)
    return ([(stopped, "tick")] if stopped else []) + ([(green, "clack")] if green else [])


def _gps_sounds(spec, dur):
    if spec["mode"] == "delay":
        return [(0.4, "tick"), (0.4 + max(0.8, dur * 0.55), "chime")]
    if spec["mode"] == "circles":
        return [(0.3 + 0.5 * k, "pop") for k in range(spec["count"] - spec.get("before", 0))]
    return []


def _wrench_sounds(spec, dur):
    blows = spec.get("blows", 12)
    return [(0.0, "clack")] + count_events(lambda t: blows * t / dur, dur, "clack")


SOUNDS = {"sprinkler": _sprinkler_sounds, "traffic_loop": _loop_sounds, "gps": _gps_sounds,
          "impact_wrench": _wrench_sounds}
