"""Animated mechanism diagrams for the mechanism account.

Each scene is a function (canvas, t, dur, spec, ctx) like the science ones:
t is seconds into the beat, dur the beat's length, spec its "visual" object.
Parts move by their real kinematics (slider-crank, Geneva pin and slot,
pendulum and anchor), simplified to flat drawings. Every spec may carry
"labels": the names of parts to label, and "highlight": one part to draw
in the accent colour."""
import math

import skia

from .config import SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W, H
from .cutaway3d import cutaway3d, sounds as _cutaway3d_sounds
from .sound import count_events
from .draw import (clamp, quiet, draw_block, ease, ease_out, font, gradient_rect, keep_inside, label,
                   lerp, lowest_baseline, paint, phase, rgb)

MID_Y = (STAGE_TOP + STAGE_BOTTOM) / 2
ACCENT = "#ff9f1c"
BRASS, BRASS_DARK = "#d9a441", "#8a6420"
STEEL, STEEL_DARK = "#aab8c6", "#5d6b78"
INK = "#0b1622"
LINE = 4


def background(c, t):
    """Blueprint paper: dark blue with a faint grid."""
    gradient_rect(c, skia.Rect(0, 0, W, H), [rgb("#10283f"), rgb("#0a1a2b")])
    p = paint(rgb("#ffffff", 0.05), stroke=2)
    for x in range(0, W + 1, 60):
        c.drawLine(x, 0, x, H, p)
    for y in range(0, H + 1, 60):
        c.drawLine(0, y, W, y, p)


def _part(name, spec, base):
    return ACCENT if spec.get("highlight") == name else base


def _show(name, spec):
    return name in spec.get("labels", [])


def _fill(c, path, color, outline=INK):
    c.drawPath(path, paint(rgb(color)))
    c.drawPath(path, paint(rgb(outline), stroke=LINE))


def _rot(x, y, cx, cy, a):
    s, co = math.sin(a), math.cos(a)
    return cx + (x - cx) * co - (y - cy) * s, cy + (x - cx) * s + (y - cy) * co


def _tag(c, text, x, y, tx, ty, alpha, size=38):
    """A label at (tx, ty) with a thin leader line to the point (x, y). The
    label never goes below lowest_baseline(), and its line follows it."""
    if alpha <= 0 or quiet():
        return
    tx = keep_inside(text, tx, size)
    ty = min(ty, lowest_baseline(size))
    c.drawLine(x, y, tx, ty + (14 if ty < y else -size * 0.9),
               paint(rgb("#ffffff", 0.7 * alpha), stroke=3))
    c.drawCircle(x, y, 6, paint(rgb("#ffffff", alpha)))
    label(c, text, tx, ty, size, alpha=alpha)


def _caption(c, spec, t):
    label(c, spec.get("caption", ""), W / 2, STAGE_BOTTOM - 20, 42,
          alpha=ease(phase(t, 0.3, 0.6)))


# Escapement ------------------------------------------------------------

def _escape_wheel_path(r, teeth):
    """Saw teeth slanted backward against the turn, as on a recoil anchor."""
    path = skia.Path()
    pitch = math.tau / teeth
    for k in range(teeth):
        a0 = k * pitch
        root = (r * 0.82 * math.sin(a0), -r * 0.82 * math.cos(a0))
        tip_a = a0 + pitch * 0.25
        tip = (r * math.sin(tip_a), -r * math.cos(tip_a))
        back_a = a0 + pitch * 0.35
        back = (r * 0.82 * math.sin(back_a), -r * 0.82 * math.cos(back_a))
        if k == 0:
            path.moveTo(*root)
        else:
            path.lineTo(*root)
        path.lineTo(*tip)
        path.lineTo(*back)
    path.close()
    hub = skia.Path.Circle(0, 0, r * 0.62)
    return skia.Op(path, hub, skia.PathOp.kDifference_PathOp) or path


def escapement(c, t, dur, spec, ctx):
    """An anchor escapement on a seconds pendulum: one swing a second, the
    escape wheel stepping half a tooth each tick with a little recoil.

    spec: teeth (30), period (seconds for a full swing there and back, 2),
    second_hand (bool), zoom (1 = whole clock, 1.6 = close on the pallets)."""
    teeth = spec.get("teeth", 30)
    period = spec.get("period", 2.0)
    zoom = lerp(spec.get("zoom_from", spec.get("zoom", 1.0)), spec.get("zoom", 1.0),
                ease(phase(t, 0, dur * 0.6)))
    tt = t + spec.get("t0", 0.0)
    r = 210 * zoom
    cx, cy = W / 2, MID_Y + 80 * zoom - (zoom - 1) * 120
    px, py = cx, cy - math.sqrt(2) * r
    amp = math.radians(spec.get("amplitude_deg", 7))
    swing = amp * math.sin(math.tau * tt / period)
    half = period / 2
    n = math.floor(tt / half)
    u = tt / half - n
    step = math.tau / teeth / 2
    # Each tick the wheel drops half a tooth, then is pushed back (recoil)
    # while the pendulum finishes its swing, then creeps forward again.
    wheel = step * (n + ease(u / 0.06)) - math.radians(0.9) * math.sin(math.pi * u)

    # Pendulum behind the wheel.
    rod_len = spec.get("rod", 560) * zoom
    bx, by = px + rod_len * math.sin(swing), py + rod_len * math.cos(swing)
    c.drawLine(px, py, bx, by, paint(rgb(_part("pendulum", spec, STEEL), 0.85), stroke=10 * zoom))
    c.drawCircle(bx, by, 52 * zoom, paint(rgb(_part("pendulum", spec, BRASS))))
    c.drawCircle(bx, by, 52 * zoom, paint(rgb(INK), stroke=LINE))

    # Escape wheel.
    c.save()
    c.translate(cx, cy)
    c.rotate(math.degrees(wheel))
    wp = _escape_wheel_path(r, teeth)
    _fill(c, wp, _part("escape wheel", spec, BRASS))
    for k in range(5):
        c.rotate(72)
        c.drawLine(0, 0, 0, -r * 0.62, paint(rgb(BRASS_DARK), stroke=14 * zoom))
    c.restore()
    c.drawCircle(cx, cy, 16 * zoom, paint(rgb(INK)))

    # Anchor: two arms reaching the wheel 45 degrees either side of the top.
    c.save()
    c.translate(px, py)
    c.rotate(math.degrees(swing))
    arm = skia.Path()
    reach = r * 1.0
    for side in (-1, 1):
        ex, ey = side * reach * 0.72, reach * 0.72
        arm.moveTo(0, 0)
        arm.lineTo(ex, ey)
    col = _part("anchor", spec, STEEL)
    c.drawPath(arm, paint(rgb(INK), stroke=34 * zoom))
    c.drawPath(arm, paint(rgb(col), stroke=24 * zoom))
    for side in (-1, 1):
        ex, ey = side * reach * 0.72, reach * 0.72
        pal = skia.Path()
        pal.moveTo(ex - 16 * zoom, ey - 6 * zoom)
        pal.lineTo(ex + 16 * zoom, ey - 6 * zoom)
        pal.lineTo(ex + side * 6 * zoom, ey + 34 * zoom)
        pal.close()
        _fill(c, pal, _part("pallets", spec, STEEL_DARK if col != ACCENT else ACCENT))
    c.drawCircle(0, 0, 18 * zoom, paint(rgb(INK)))
    c.restore()

    if spec.get("second_hand"):
        a = wheel
        hx, hy = cx + r * 0.9 * math.sin(a), cy - r * 0.9 * math.cos(a)
        c.drawLine(cx, cy, hx, hy, paint(rgb(ACCENT), stroke=8))
        c.drawCircle(cx, cy, 12, paint(rgb(ACCENT)))

    fade = ease(phase(t, 0.3, 0.5))
    if _show("anchor", spec):
        _tag(c, "anchor", px, py + 30 * zoom, px - 260, py - 40, fade)
    if _show("escape wheel", spec):
        _tag(c, "escape wheel", cx + r * 0.7, cy + r * 0.5, cx + 230, cy + r + 40, fade)
    if _show("pallets", spec):
        _tag(c, "pallets", px + reach * 0.72, py + reach * 0.72, px + 300, py - 40, fade)
    if _show("pendulum", spec):
        _tag(c, "pendulum", bx - 40, by, bx - 260, by - 60, fade)
    if spec.get("count"):
        ticks = int(tt / half)
        label(c, f"tick {ticks}", W / 2, STAGE_TOP + 20, 56, ACCENT, alpha=fade)
    _caption(c, spec, t)


# Geneva drive -----------------------------------------------------------

def _angle_diff(a, b):
    return (a - b + math.pi) % math.tau - math.pi


def _geneva_wheel(rg, a, slots, slot_w, slot_inner, lock_r):
    """The Geneva wheel: slots for the pin, and concave cuts between them
    that the round locking disc sits in."""
    body = skia.Path.Circle(0, 0, rg)
    for k in range(slots):
        ang = math.tau * k / slots
        slot = skia.Path()
        slot.addRRect(skia.RRect.MakeRectXY(skia.Rect(-slot_w / 2, slot_inner, slot_w / 2, rg + 4),
                                            slot_w / 2, slot_w / 2))
        slot.transform(skia.Matrix.RotateRad(ang))
        body = skia.Op(body, slot, skia.PathOp.kDifference_PathOp)
        mid = ang + math.pi / slots
        cut = skia.Path.Circle(-a * math.sin(mid), a * math.cos(mid), lock_r + 6)
        body = skia.Op(body, cut, skia.PathOp.kDifference_PathOp)
    return body


def geneva(c, t, dur, spec, ctx):
    """An external Geneva drive. The drive wheel turns steadily; its pin
    enters a slot and turns the Geneva wheel one step, then the round
    locking disc holds it still until the pin comes round again.

    spec: turns (drive-wheel turns over the beat), slots (4), counter (word
    for the step counter, e.g. "frame"), count0 (where the counter starts)."""
    slots = spec.get("slots", 4)
    r = 190                                   # pin's distance from the drive axle
    a = r / math.sin(math.pi / slots)         # distance between the two axles
    rg = math.sqrt(a * a - r * r)             # Geneva wheel radius
    lock_r = r * 0.72
    dx, dy = W / 2, MID_Y - 110
    kx, ky = dx, dy + a
    half = math.pi / 2 - math.pi / slots      # drive angle either side of centre while engaged
    phi = spec.get("phi0", math.pi) + math.tau * spec.get("turns", 2) * clamp(t / dur if dur else 1)
    pin_x, pin_y = kx + r * math.sin(phi), ky - r * math.cos(phi)

    # Engagements start each time the pin reaches -half from straight up.
    starts = math.floor((phi + half) / math.tau)
    engaged = (phi + half) - starts * math.tau < 2 * half
    done = starts - 1 if engaged else starts
    entry = (kx + r * math.sin(-half) - dx, ky - r * math.cos(-half) - dy)
    exit_ = (kx + r * math.sin(half) - dx, ky - r * math.cos(half) - dy)
    e0, e1 = math.atan2(entry[1], entry[0]), math.atan2(exit_[1], exit_[0])
    per_step = _angle_diff(e1, e0)
    turn = done * per_step
    if engaged:
        turn += _angle_diff(math.atan2(pin_y - dy, pin_x - dx), e0)
    # Slot 0 is drawn pointing down (+y); start with it on the entry line.
    rot = e0 - math.pi / 2 + turn

    # The drive sits behind the Geneva wheel; only its pin reaches into the
    # slots, so the pin is drawn last, on top of both.
    c.save()
    c.translate(kx, ky)
    c.rotate(math.degrees(phi))
    arm = skia.Path()
    arm.addRRect(skia.RRect.MakeRectXY(skia.Rect(-26, -r - 26, 26, 26), 26, 26))
    _fill(c, arm, _part("drive wheel", spec, STEEL_DARK))
    lock = skia.Op(skia.Path.Circle(0, 0, lock_r), skia.Path.Circle(0, -a, rg + 8),
                   skia.PathOp.kDifference_PathOp)
    _fill(c, lock, _part("locking disc", spec, STEEL))
    c.restore()

    body = _geneva_wheel(rg, a, slots, 50, a - r - 26, lock_r)
    c.save()
    c.translate(dx, dy)
    c.rotate(math.degrees(rot))
    _fill(c, body, _part("Geneva wheel", spec, BRASS))
    c.drawCircle(0, rg * 0.32, 13, paint(rgb(ACCENT if spec.get("marker") else BRASS_DARK)))
    c.restore()
    c.drawCircle(dx, dy, 14, paint(rgb(INK)))

    c.drawCircle(pin_x, pin_y, 19, paint(rgb(_part("pin", spec, ACCENT))))
    c.drawCircle(pin_x, pin_y, 19, paint(rgb(INK), stroke=LINE))
    c.drawCircle(kx, ky, 14, paint(rgb(INK)))

    fade = ease(phase(t, 0.3, 0.5))
    if _show("Geneva wheel", spec):
        _tag(c, "Geneva wheel", dx + rg * 0.55, dy - rg * 0.55, dx + 200, dy - rg - 50, fade)
    if _show("drive wheel", spec):
        _tag(c, "drive wheel", kx + 16, ky + 16, kx + 250, ky + lock_r + 70, fade)
    if _show("pin", spec):
        _tag(c, "pin", pin_x, pin_y, pin_x - 200, pin_y - 60, fade)
    if _show("locking disc", spec):
        _tag(c, "locking disc", kx - lock_r * 0.6, ky + lock_r * 0.3, kx - 250, ky + lock_r + 70, fade)
    if spec.get("counter"):
        label(c, f"{spec['counter']} {done + spec.get('count0', 0)}", W / 2, STAGE_TOP + 10, 56,
              ACCENT, alpha=fade)
    _caption(c, spec, t)


# Freewheel --------------------------------------------------------------

def freewheel(c, t, dur, spec, ctx):
    """A bicycle freewheel seen end-on: an outer ring with ratchet teeth on
    its inside edge, and a carrier with two pawls.

    spec: mode "drive" (pedalling: the pawls catch the steep faces and push
    the ring round), "coast" (the ring turns on, the pawls stay still and
    slide up each gentle slope, then snap down with a click) or "still";
    speed (turns per second); clicks (show a click counter)."""
    teeth = spec.get("teeth", 24)
    # Low enough that the labels over the ring clear a two-line hook title.
    cx, cy = W / 2, MID_Y - 10
    r_out, r_in, depth = 330, 272, 34
    r_hub = 180
    mode = spec.get("mode", "coast")
    run = spec.get("speed", 0.12) * math.tau * t * ease(phase(t, 0, 0.6)) if mode != "still" else 0.0
    ring_a = run
    hub_a = run if mode == "drive" else 0.0
    pitch = math.tau / teeth

    # Inner edge, in the turning direction: from a tooth's crest the radius
    # widens slowly to its root, then the steep face jumps back to a crest.
    edge = skia.Path()
    for k in range(teeth):
        for j in range(9):
            f = j / 8
            ang = ring_a + (k + f) * pitch
            rr = r_in - depth * (1 - f)
            x, y = cx + rr * math.sin(ang), cy - rr * math.cos(ang)
            edge.moveTo(x, y) if (k == 0 and j == 0) else edge.lineTo(x, y)
    edge.close()
    ring = skia.Op(skia.Path.Circle(cx, cy, r_out), edge, skia.PathOp.kDifference_PathOp)
    _fill(c, ring, _part("ratchet ring", spec, STEEL))
    for k in range(6):
        ang = ring_a + k * math.tau / 6
        c.drawCircle(cx + (r_out - 24) * math.sin(ang), cy - (r_out - 24) * math.cos(ang), 8,
                     paint(rgb(STEEL_DARK)))

    _fill(c, skia.Path.Circle(cx, cy, r_hub), _part("carrier", spec, BRASS))
    for k in range(3):
        ang = hub_a + k * math.tau / 3 + 0.5
        c.drawCircle(cx + 110 * math.sin(ang), cy - 110 * math.cos(ang), 14, paint(rgb(BRASS_DARK)))
    tips = []
    for side in (0, 1):
        base = hub_a + side * math.pi
        hinge = (cx + (r_hub - 22) * math.sin(base), cy - (r_hub - 22) * math.cos(base))
        tip_a = base + pitch * 0.9
        if mode == "coast":
            f = ((tip_a - ring_a) / pitch) % 1.0
        else:
            f = 0.97
        rr = r_in - depth * (1 - f) - 3
        tip = (cx + rr * math.sin(tip_a), cy - rr * math.cos(tip_a))
        nx, ny = math.cos(base), math.sin(base)
        pawl = skia.Path()
        pawl.moveTo(hinge[0] - nx * 16, hinge[1] - ny * 16)
        pawl.lineTo(tip[0], tip[1])
        pawl.lineTo(hinge[0] + nx * 16, hinge[1] + ny * 16)
        pawl.close()
        _fill(c, pawl, _part("pawls", spec, STEEL_DARK))
        c.drawCircle(hinge[0], hinge[1], 9, paint(rgb(INK)))
        tips.append(tip)
        if mode == "coast" and f > 0.85:
            flash = (f - 0.85) / 0.15
            c.drawCircle(tip[0], tip[1], 26 + 30 * (1 - flash), paint(rgb(ACCENT, flash), stroke=5))
    c.drawCircle(cx, cy, 40, paint(rgb(INK)))

    fade = ease(phase(t, 0.3, 0.5))
    if _show("ratchet ring", spec):
        _tag(c, "ratchet teeth", cx + r_in * 0.72, cy - r_in * 0.68, cx + 220, cy - r_out - 30, fade)
    if _show("pawls", spec):
        _tag(c, "pawl", tips[0][0], tips[0][1] + 10, cx - 230, cy - r_out - 30, fade)
    if _show("carrier", spec):
        _tag(c, spec.get("carrier_name", "pawl carrier (pedal side)"), cx + 40, cy - 120,
             cx, cy - r_out - 30, fade, 36)
    if spec.get("clicks") and mode == "coast":
        label(c, f"{int(2 * ring_a / pitch)} clicks", W / 2, STAGE_TOP + 10, 56, ACCENT, alpha=fade)
    default = {"drive": "pedalling: the pawls catch", "coast": "coasting: the pawls slip",
               "still": ""}[mode]
    label(c, spec.get("caption", default), W / 2, STAGE_BOTTOM - 20, 42, alpha=fade)


# Zipper ------------------------------------------------------------------

def zipper(c, t, dur, spec, ctx):
    """Two rows of teeth and a slider, seen flat. Above the slider the rows
    are meshed, each tooth sitting between two on the other side; below it
    they are spread apart.

    spec: from, to (slider position over the beat, 0 = bottom, 1 = top),
    zoom (1 or more; above 1 the view follows the slider), cutaway (show
    the Y-shaped channel inside the slider)."""
    zoom = spec.get("zoom", 1.0)
    pos = lerp(spec.get("from", 0.0), spec.get("to", 1.0), ease(phase(t, 0.3, dur * 0.8)))
    top, bottom = STAGE_TOP + 60, STAGE_BOTTOM - 120
    sy = MID_Y + 40 if zoom > 1 else lerp(bottom, top, pos)
    scroll = (lerp(bottom, top, pos) - MID_Y) if zoom > 1 else 0.0
    pitch = 34 * zoom
    tw, th = 64 * zoom, 22 * zoom
    tape = paint(rgb("#2c4f6e"))
    col = _part("teeth", spec, BRASS)
    n = int(H / pitch) + 6
    phase0 = (scroll * zoom) % pitch
    # The zipper is cut off at the stage edges so the tapes never run under
    # the headline or the captions.
    c.save()
    c.clipRect(skia.Rect(0, STAGE_TOP - 30, W, STAGE_BOTTOM + 10))
    for side in (-1, 1):
        pts = []
        for k in range(-n, n):
            yy = sy + k * pitch + (pitch / 2 if side > 0 else 0) - phase0
            below = max(0.0, yy - sy)
            spread = min(below * 0.32 + min(below, 10 * zoom), W * 0.3)
            pts.append((W / 2 + side * (tw * 0.3 + spread), yy))
        inner = [(x + side * tw * 0.3, yy) for x, yy in pts]
        outer = [(x + side * (tw * 0.3 + 80 * zoom), yy) for x, yy in pts]
        band = skia.Path()
        band.moveTo(*inner[0])
        for q in inner[1:]:
            band.lineTo(*q)
        for q in reversed(outer):
            band.lineTo(*q)
        band.close()
        c.drawPath(band, tape)
        for x, yy in pts:
            if yy < STAGE_TOP - 60 or yy > STAGE_BOTTOM + 40:
                continue
            rr = skia.RRect.MakeRectXY(skia.Rect(x - tw / 2, yy - th / 2, x + tw / 2, yy + th / 2),
                                       th / 2, th / 2)
            c.drawRRect(rr, paint(rgb(col)))
            c.drawRRect(rr, paint(rgb(INK), stroke=3))
            # The cup on each tooth's head that nests in its neighbour's hollow.
            hx = x - side * tw * 0.34
            c.drawOval(skia.Rect(hx - th * 0.38, yy - th * 0.28, hx + th * 0.38, yy + th * 0.28),
                       paint(rgb(BRASS_DARK)))

    sw, sh = 210 * zoom, 190 * zoom
    body = skia.Path()
    body.moveTo(W / 2 - sw / 2, sy - sh * 0.35)
    body.lineTo(W / 2 + sw / 2, sy - sh * 0.35)
    body.lineTo(W / 2 + sw * 0.32, sy + sh * 0.65)
    body.lineTo(W / 2 - sw * 0.32, sy + sh * 0.65)
    body.close()
    cutaway = spec.get("cutaway", False)
    c.drawPath(body, paint(rgb(_part("slider", spec, STEEL), 0.45 if cutaway else 1.0)))
    c.drawPath(body, paint(rgb(INK), stroke=LINE))
    if cutaway:
        y_path = skia.Path()
        y_path.moveTo(W / 2 - sw * 0.28, sy + sh * 0.6)
        y_path.lineTo(W / 2, sy)
        y_path.lineTo(W / 2 + sw * 0.28, sy + sh * 0.6)
        y_path.moveTo(W / 2, sy)
        y_path.lineTo(W / 2, sy - sh * 0.33)
        c.drawPath(y_path, paint(rgb(ACCENT), stroke=12 * zoom))
    pull = skia.RRect.MakeRectXY(skia.Rect(W / 2 - 30 * zoom, sy + sh * 0.65, W / 2 + 30 * zoom,
                                           sy + sh * 1.2), 14, 14)
    c.drawRRect(pull, paint(rgb(STEEL_DARK)))
    c.drawRRect(pull, paint(rgb(INK), stroke=3))
    c.restore()
    fade = ease(phase(t, 0.3, 0.5))
    if _show("slider", spec):
        _tag(c, "slider", W / 2 + sw * 0.4, sy, W / 2 + 260, sy - 90, fade)
    if _show("teeth", spec):
        _tag(c, "teeth", W / 2 - tw * 0.7, sy - 4 * pitch, W / 2 - 260, sy - 6 * pitch, fade)
    if _show("Y channel", spec):
        _tag(c, "Y-shaped channel", W / 2 + sw * 0.14, sy + sh * 0.3, W / 2 + 160, sy + sh + 70, fade)
    _caption(c, spec, t)


# Four-stroke engine -------------------------------------------------------

STROKES = [("1 intake", "#4aa8ff"), ("2 compression", "#2f6fd6"),
           ("3 power", "#ff6a2a"), ("4 exhaust", "#8c8c8c")]


def engine(c, t, dur, spec, ctx):
    """One cylinder of a four-stroke engine in section: valves, spark plug,
    piston, connecting rod and crank. One cycle is two crank turns (720
    degrees), one stroke per half turn.

    spec: from_deg, to_deg (crank angle over the beat; 0 = piston at the top
    as intake begins), stroke_name (show the stroke's name, default true)."""
    deg = lerp(spec.get("from_deg", 0), spec.get("to_deg", 720), clamp(t / dur) if dur else 1)
    theta = math.radians(deg)
    cx, bore = W / 2, 300
    head_y = STAGE_TOP + 200
    crank_y = STAGE_BOTTOM - 150
    cr, rod = 110, 220
    # Slider-crank: distance from the crank axle up to the piston pin.
    pin_y = crank_y - (cr * math.cos(theta) + math.sqrt(rod ** 2 - (cr * math.sin(theta)) ** 2))
    piston_top = pin_y - 70
    stroke_i = int((deg % 720) // 180)
    name, gas = STROKES[stroke_i]
    within = (deg % 180) / 180

    wall = paint(rgb(STEEL_DARK))
    c.drawRect(skia.Rect(cx - bore / 2 - 40, head_y, cx - bore / 2, crank_y - cr - 30), wall)
    c.drawRect(skia.Rect(cx + bore / 2, head_y, cx + bore / 2 + 40, crank_y - cr - 30), wall)
    c.drawRect(skia.Rect(cx - bore / 2 - 40, head_y - 70, cx + bore / 2 + 40, head_y), wall)
    strength = {0: 0.25 + 0.5 * within, 1: 0.75 + 0.2 * within, 2: 0.95 - 0.4 * within,
                3: 0.55 * (1 - within) + 0.1}[stroke_i]
    c.drawRect(skia.Rect(cx - bore / 2, head_y, cx + bore / 2, piston_top), paint(rgb(gas, strength)))
    for side, stroke_open, col, part in ((-1, 0, "#4aa8ff", "intake valve"),
                                         (1, 3, "#b0b0b0", "exhaust valve")):
        opening = math.sin(math.pi * within) if stroke_i == stroke_open else 0.0
        vx, drop = cx + side * 80, 40 * opening
        c.drawRect(skia.Rect(vx - 50, head_y - 150, vx + 50, head_y - 70), paint(rgb(col, 0.3 + 0.6 * opening)))
        c.drawLine(vx, head_y - 110, vx, head_y + drop, paint(rgb(STEEL), stroke=12))
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(vx - 48, head_y - 8 + drop, vx + 48, head_y + 10 + drop),
                                          6, 6), paint(rgb(_part(part, spec, STEEL))))
    c.drawRect(skia.Rect(cx - 14, head_y - 160, cx + 14, head_y + 6), paint(rgb(_part("spark plug", spec, "#e8e8e8"))))
    if stroke_i == 2 and within < 0.18:
        f = 1 - within / 0.18
        c.drawCircle(cx, head_y + 24, 30 + 120 * (1 - f), paint(rgb("#fff3a0", 0.9 * f)))

    crank_x, crank_py = cx + cr * math.sin(theta), crank_y - cr * math.cos(theta)
    c.drawCircle(cx, crank_y, cr + 30, paint(rgb("#22364a")))
    c.drawLine(cx, crank_y, crank_x, crank_py, paint(rgb(_part("crankshaft", spec, BRASS)), stroke=46))
    piston = skia.RRect.MakeRectXY(skia.Rect(cx - bore / 2 + 6, piston_top, cx + bore / 2 - 6, pin_y + 36), 10, 10)
    c.drawRRect(piston, paint(rgb(_part("piston", spec, STEEL))))
    c.drawRRect(piston, paint(rgb(INK), stroke=LINE))
    for k in range(3):
        y = piston_top + 14 + k * 14
        c.drawLine(cx - bore / 2 + 6, y, cx + bore / 2 - 6, y, paint(rgb(STEEL_DARK), stroke=3))
    c.drawLine(cx, pin_y, crank_x, crank_py, paint(rgb(INK), stroke=40))
    c.drawLine(cx, pin_y, crank_x, crank_py, paint(rgb(_part("connecting rod", spec, STEEL)), stroke=30))
    for x, y, rr in ((cx, pin_y, 15), (crank_x, crank_py, 15), (cx, crank_y, 20)):
        c.drawCircle(x, y, rr, paint(rgb(INK)))

    fade = ease(phase(t, 0.3, 0.5))
    if spec.get("stroke_name", True):
        # Set like the other scenes' counters, low and small enough to sit
        # between a two-line hook title and the top of the spark plug.
        label(c, name, W / 2, STAGE_TOP + 20, 56, ACCENT)
    tags = {"spark plug": (cx, head_y - 130, cx + 270, head_y - 170),
            "intake valve": (cx - 80, head_y + 4, cx - 280, head_y + 60),
            "exhaust valve": (cx + 80, head_y + 4, cx + 280, head_y + 60),
            "piston": (cx + bore / 2 - 30, piston_top + 40, cx + 290, piston_top + 130),
            "connecting rod": ((cx + crank_x) / 2, (pin_y + crank_py) / 2, cx - 290,
                               (pin_y + crank_py) / 2 + 20),
            "crankshaft": (cx, crank_y, cx + 280, crank_y + 110)}
    for part, (px, py, tx, ty) in tags.items():
        if _show(part, spec):
            _tag(c, part, px, py, tx, ty, fade, 36)
    _caption(c, spec, t)


# Differential -------------------------------------------------------------

def corner(c, t, dur, spec, ctx):
    """A car seen from above going round a bend, leaving its inner and outer
    wheel tracks, so the outer track is visibly longer."""
    # The car bends left, as in the example the topics quote, so its outer
    # wheel is the right one: the wheel `differential` draws in the same
    # colour and the topics speed up. The bend's centre sits at the lower
    # left, far enough in to keep the car and road inside the safe area.
    cx, cy = SAFE_LEFT + 60, STAGE_BOTTOM - 40
    r_mid, half_track = 500, 85
    p = ease(phase(t, 0.3, dur * 0.75))
    sweep = math.radians(75) * p
    road = skia.Path()
    road.addArc(skia.Rect(cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid), 0, -90)
    c.drawPath(road, paint(rgb("#2a3d52"), stroke=300, cap=skia.Paint.kButt_Cap))
    for rr, col, nm in ((r_mid - half_track, "#4aa8ff", "inner wheel"),
                        (r_mid + half_track, ACCENT, "outer wheel")):
        arc = skia.Path()
        arc.addArc(skia.Rect(cx - rr, cy - rr, cx + rr, cy + rr), 0, -math.degrees(sweep))
        c.drawPath(arc, paint(rgb(col), stroke=10))
    ang = -sweep
    car_x, car_y = cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang)
    c.save()
    c.translate(car_x, car_y)
    c.rotate(math.degrees(ang))
    body = skia.Rect(-half_track + 10, -110, half_track - 10, 110)
    c.drawRRect(skia.RRect.MakeRectXY(body, 26, 26), paint(rgb("#dfe7ef")))
    c.drawRRect(skia.RRect.MakeRectXY(body, 26, 26), paint(rgb(INK), stroke=LINE))
    for sx in (-1, 1):
        c.drawRect(skia.Rect(sx * half_track - 14, -95, sx * half_track + 14, -45), paint(rgb(INK)))
        c.drawRect(skia.Rect(sx * half_track - 14, 45, sx * half_track + 14, 95), paint(rgb(INK)))
    c.restore()
    fade = ease(phase(t, dur * 0.5, 0.6))
    # Right of centre, where the road has curved down clear of the letters.
    label(c, "outer wheel: longer path", keep_inside("outer wheel: longer path", W / 2 + 60, 40),
          STAGE_TOP + 20, 40, ACCENT, alpha=fade)
    label(c, "inner wheel: shorter path", keep_inside("inner wheel: shorter path", W / 2 + 60, 40),
          STAGE_TOP + 80, 40, "#4aa8ff", alpha=fade)


def _rack(c, x, y0, y1, shift, col, side):
    """A toothed bar standing for one wheel; its teeth face the pinion."""
    c.save()
    c.clipRect(skia.Rect(0, y0, W, y1))
    top, bottom = y0 - 600 + shift, y1 + 600 + shift
    c.drawRect(skia.Rect(x - 24, top, x + 24, bottom), paint(rgb(col)))
    c.drawRect(skia.Rect(x - 24, top, x + 24, bottom), paint(rgb(INK), stroke=3))
    edge = x - side * 24
    tooth_p = paint(rgb(col))
    line_p = paint(rgb(INK), stroke=3)
    y = top
    while y < bottom:
        tooth = skia.Path()
        tooth.moveTo(edge, y)
        tooth.lineTo(edge - side * 14, y + 8)
        tooth.lineTo(edge - side * 14, y + 16)
        tooth.lineTo(edge, y + 24)
        tooth.close()
        c.drawPath(tooth, tooth_p)
        c.drawPath(tooth, line_p)
        y += 30
    c.restore()


def differential(c, t, dur, spec, ctx):
    """The differential drawn as two racks and a pinion. The carrier, turned
    by the engine, pushes the spider gear up; each rack is one wheel. When
    both wheels move alike the gear does not spin; when one is held back the
    gear spins and the other speeds up, so the two always average to the
    carrier's speed.

    spec: left, right (wheel speeds; the carrier's is their average)."""
    left, right = spec.get("left", 1.0), spec.get("right", 1.0)
    carrier = (left + right) / 2
    travel = 240 * clamp(t / dur if dur else 1)
    top, bottom = STAGE_TOP + 70, STAGE_BOTTOM - 140
    lx, rx = W / 2 - 108, W / 2 + 108
    _rack(c, lx, top, bottom, -left * travel, _part("left wheel", spec, "#4aa8ff"), -1)
    _rack(c, rx, top, bottom, -right * travel, _part("right wheel", spec, ACCENT), 1)
    py = bottom - 60 - carrier * travel
    gear_r = 66
    # Canvas angles grow clockwise, and a faster right rack rolls the gear
    # anticlockwise.
    spin = (left - right) * travel / 2 / gear_r
    c.drawRect(skia.Rect(W / 2 - 150, py - 16, W / 2 + 150, py + 16), paint(rgb(_part("carrier", spec, STEEL))))
    c.drawRect(skia.Rect(W / 2 - 150, py - 16, W / 2 + 150, py + 16), paint(rgb(INK), stroke=3))
    c.drawLine(W / 2, py, W / 2, bottom + 40, paint(rgb(STEEL), stroke=22))
    gear = skia.Path()
    for i in range(32):
        ang = spin + i * math.tau / 32
        rr = gear_r + 10 if i % 4 in (0, 1) else gear_r - 4
        x, y = W / 2 + rr * math.cos(ang), py + rr * math.sin(ang)
        gear.moveTo(x, y) if i == 0 else gear.lineTo(x, y)
    gear.close()
    _fill(c, gear, _part("spider gear", spec, BRASS))
    c.drawLine(W / 2, py, W / 2 + 44 * math.cos(spin), py + 44 * math.sin(spin), paint(rgb(INK), stroke=8))
    c.drawCircle(W / 2, py, 12, paint(rgb(INK)))

    fade = ease(phase(t, 0.3, 0.5))
    label(c, "left wheel", lx - 150, top + 40, 38, "#4aa8ff", alpha=fade)
    label(c, "right wheel", rx + 150, top + 40, 38, ACCENT, alpha=fade)
    # Speeds as bars, not numbers: they are illustrative, not measurements.
    for x, v, col in ((lx - 150, left, "#4aa8ff"), (rx + 150, right, ACCENT)):
        w = 110 * v
        c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x - w / 2, top + 75, x + w / 2, top + 101), 13, 13),
                    paint(rgb(col, fade)))
    w = 110 * carrier
    c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(W / 2 - w / 2, bottom + 60, W / 2 + w / 2, bottom + 86), 13, 13),
                paint(rgb("#ffffff", 0.85 * fade)))
    label(c, "average speed", W / 2, bottom + 130, 34, alpha=fade)
    if _show("spider gear", spec):
        _tag(c, "planet gear", W / 2 - 50, py - 40, lx - 160, py - 120, fade, 36)
    _caption(c, spec, t)


# Pin tumbler lock ----------------------------------------------------------

KEY_PINS = [130, 90, 150, 110, 70]     # key-pin lengths in pixels
PIN_STEP = 130


def lock(c, t, dur, spec, ctx):
    """A pin tumbler lock in section. Five stacks of key pin, driver pin and
    spring cross the shear line between the fixed housing and the plug that
    turns. The right key lifts each key pin until its top meets that line.

    spec: key ("right", "wrong" or "none"), insert ([from, to]: how far the
    key is pushed in over the beat), turn (the plug turns once the pins line
    up; drawn as the plug dropping, since this is a side view)."""
    # Low enough that the labels over the housing clear a two-line hook title.
    shear = MID_Y
    floor_y = shear + 210                  # bottom of each pin hole, at the keyway
    house_top = shear - 330
    left, right = SAFE_LEFT, SAFE_RIGHT
    xs = [left + 140 + i * PIN_STEP for i in range(len(KEY_PINS))]
    kind = spec.get("key", "right")
    ins = spec.get("insert", [1, 1])
    depth = lerp(ins[0], ins[1], ease(phase(t, 0.2, dur * 0.6)))
    cuts = None
    if kind == "right":
        cuts = [floor_y - (shear + kp) for kp in KEY_PINS]
    elif kind == "wrong":
        cuts = [floor_y - (shear + kp) for kp in KEY_PINS]
        cuts[1] += 45
        cuts[3] -= 40
    shift = -(1 - depth) * (xs[-1] - left + 120)

    def blade_top(x):
        """Height the key lifts a pin at x; the blade slopes down at its tip."""
        if cuts is None:
            return 0.0
        tip = xs[-1] + 70 + shift
        if x > tip:
            return 0.0
        best = 0.0
        for i, h in enumerate(cuts):
            cxk = xs[i] + shift
            d = abs(x - cxk)
            if d <= 26:
                best = max(best, h)
            elif d <= PIN_STEP / 2:
                best = max(best, h - (d - 26) * 1.2)
        if x > xs[-1] + shift:
            best = max(0.0, cuts[-1] - (x - xs[-1] - shift) * 1.6)
        return max(0.0, best)

    line_up = cuts is not None and depth > 0.99 and kind == "right"
    turn = ease(phase(t, dur * 0.7, dur * 0.2)) if (spec.get("turn") and line_up) else 0.0
    drop = 36 * turn

    c.drawRect(skia.Rect(left, house_top, right, shear), paint(rgb(_part("housing", spec, STEEL_DARK))))
    c.drawRect(skia.Rect(left, shear + drop, right, floor_y + 70 + drop),
               paint(rgb(_part("plug", spec, BRASS))))
    # Pin holes go under the key blade, so the blade's cuts show where each
    # key pin rests on it.
    for px in xs:
        c.drawRect(skia.Rect(px - 32, house_top + 20, px + 32, shear), paint(rgb("#0a1a2b")))
        c.drawRect(skia.Rect(px - 32, shear + drop, px + 32, floor_y + drop), paint(rgb("#6b5020")))
    if cuts is not None:
        blade = skia.Path()
        x = left - 60
        blade.moveTo(x, floor_y + 60 + drop)
        while x <= right + 20:
            blade.lineTo(x, floor_y - blade_top(x) + drop if x <= xs[-1] + 70 + shift else floor_y + 60 + drop)
            x += 6
        blade.lineTo(right + 20, floor_y + 60 + drop)
        blade.close()
        c.save()
        c.clipRect(skia.Rect(left, shear, right, H))
        c.drawPath(blade, paint(rgb("#c9d3dc")))
        c.drawPath(blade, paint(rgb(INK), stroke=3))
        c.restore()

    for i, kp in enumerate(KEY_PINS):
        px = xs[i]
        kp_bottom = floor_y - blade_top(px)
        kp_top = kp_bottom - kp
        on_line = abs(kp_top - shear) < 3
        dr_top = kp_top - 120
        spring = skia.Path()
        for j in range(9):
            yy = lerp(house_top + 30, dr_top, j / 8)
            xx = px + (18 if j % 2 else -18)
            spring.moveTo(xx, yy) if j == 0 else spring.lineTo(xx, yy)
        c.drawPath(spring, paint(rgb("#c9d3dc"), stroke=5))
        driver = skia.RRect.MakeRectXY(skia.Rect(px - 26, dr_top, px + 26, kp_top), 10, 10)
        c.drawRRect(driver, paint(rgb(_part("driver pins", spec, STEEL))))
        c.drawRRect(driver, paint(rgb(INK), stroke=3))
        key_pin = skia.RRect.MakeRectXY(skia.Rect(px - 26, kp_top + drop, px + 26, kp_bottom + drop), 10, 10)
        wrong = kind == "wrong" and depth > 0.99 and not on_line
        c.drawRRect(key_pin, paint(rgb("#ff4d4d" if wrong else _part("key pins", spec, BRASS_DARK))))
        c.drawRRect(key_pin, paint(rgb(INK), stroke=3))
    line_col = ACCENT if line_up else "#ffffff"
    c.drawLine(left, shear, right, shear, paint(rgb(line_col, 0.9), stroke=6))

    fade = ease(phase(t, 0.3, 0.5))
    label(c, "shear line", keep_inside("shear line", right - 110, 34), shear - 14, 34, line_col, alpha=fade)
    if _show("housing", spec):
        label(c, "housing: stays still", W / 2, house_top - 24, 38, alpha=fade)
    if _show("plug", spec):
        label(c, "plug: turns to open", W / 2, floor_y + 130, 38, alpha=fade)
    if _show("pins", spec):
        _tag(c, "driver pin", xs[2] + 26, shear - 60, xs[2] + 230, house_top - 24, fade, 34)
        _tag(c, "key pin", xs[0] + 26, floor_y - 40, xs[0] + 200, floor_y + 130, fade, 34)
    _caption(c, spec, t)


# Big numbers -------------------------------------------------------------

def stat(c, t, dur, spec, ctx):
    """One big figure and a line under it."""
    a = ease_out(phase(t, 0.1, 0.6))
    label(c, spec["value"], W / 2, MID_Y + 40, spec.get("size", 130), ACCENT, alpha=a)
    words = spec.get("label", "")
    draw_block(c, words, W / 2, MID_Y + 140, font("bold", 48), rgb("#ffffff", ease(phase(t, 0.4, 0.6))),
               800, line_h=58, outline=7, outline_color=rgb("#000000", 0.8))


SCENES = {"escapement": escapement, "geneva": geneva, "freewheel": freewheel, "zipper": zipper,
          "engine": engine, "corner": corner, "differential": differential, "lock": lock,
          "stat": stat, "cutaway3d": cutaway3d}


# Sounds -------------------------------------------------------------------
# Each function gives the effects one scene makes, as [(seconds into the
# beat, kind)], worked out from the same motion the scene draws, so a click
# lands on the frame where the part moves.

def _escapement_sounds(spec, dur):
    half = spec.get("period", 2.0) / 2
    t0 = spec.get("t0", 0.0)
    return count_events(lambda t: (t + t0) / half, dur, "tick")


def _geneva_sounds(spec, dur):
    slots = spec.get("slots", 4)
    half = math.pi / 2 - math.pi / slots
    phi0, turns = spec.get("phi0", math.pi), spec.get("turns", 2)

    def done(t):
        # The wheel stops (and the locking disc takes it) as each engagement ends.
        phi = phi0 + math.tau * turns * clamp(t / dur if dur else 1)
        return (phi - half) / math.tau
    return count_events(done, dur, "clack")


def _freewheel_sounds(spec, dur):
    if spec.get("mode", "coast") != "coast":
        return []
    pitch = math.tau / spec.get("teeth", 24)
    speed = spec.get("speed", 0.12)
    return count_events(lambda t: 2 * speed * math.tau * t * ease(phase(t, 0, 0.6)) / pitch,
                        dur, "tick")


def _zipper_sounds(spec, dur):
    zoom = spec.get("zoom", 1.0)
    top, bottom = STAGE_TOP + 60, STAGE_BOTTOM - 120
    a, b = spec.get("from", 0.0), spec.get("to", 1.0)
    pitch = 34 * zoom
    return count_events(lambda t: lerp(bottom, top, lerp(a, b, ease(phase(t, 0.3, dur * 0.8))))
                        * (1 if b < a else -1) / pitch * 2, dur, "zip")


def _engine_sounds(spec, dur):
    d0, d1 = spec.get("from_deg", 0), spec.get("to_deg", 720)

    def deg(t):
        return lerp(d0, d1, clamp(t / dur) if dur else 1)
    # The power stroke starts at 360 degrees of each 720-degree cycle.
    return (count_events(lambda t: (deg(t) - 360) / 720, dur, "thump")
            + count_events(lambda t: deg(t) / 180, dur, "tick"))


def _lock_sounds(spec, dur):
    if spec.get("key", "right") == "none":
        return []
    ins = spec.get("insert", [1, 1])
    xs = [SAFE_LEFT + 140 + i * PIN_STEP for i in range(len(KEY_PINS))]

    def pins_passed(t):
        depth = lerp(ins[0], ins[1], ease(phase(t, 0.2, dur * 0.6)))
        tip = xs[-1] + 70 - (1 - depth) * (xs[-1] - SAFE_LEFT + 120)
        return sum(x < tip for x in xs)
    out = count_events(pins_passed, dur, "tick")
    if spec.get("turn") and spec.get("key", "right") == "right":
        out.append((dur * 0.7, "clack"))
    return out


def _stat_sounds(spec, dur):
    return [(0.1, "chime")]


SOUNDS = {"escapement": _escapement_sounds, "geneva": _geneva_sounds,
          "freewheel": _freewheel_sounds, "zipper": _zipper_sounds, "engine": _engine_sounds,
          "lock": _lock_sounds, "stat": _stat_sounds,
          "cutaway3d": _cutaway3d_sounds}
