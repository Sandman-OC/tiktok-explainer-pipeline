"""Mechanism diagrams for Mechanism Explainer' everyday machines: the fuel nozzle,
noise-cancelling headphones, the microwave oven, the pop-up toaster, the
seatbelt reel, the dishwasher spray arm,
the wiper linkage, the lift safety brake and the toilet float valve, and the
two short-loop machines (the reciprocating saw's yoke and the hammer drill's
ratchet discs).

Scenes follow the same contract and drawing style as scenes_mechanism, and
each moves by its machine's own working: a four-bar linkage solved for its
angles, a float on a lever, a pendulum lifting a pawl."""
import math

import skia

from .config import SAFE_LEFT, SAFE_RIGHT, STAGE_BOTTOM, STAGE_TOP, W
from .draw import clamp, ease, ease_out, label, lerp, paint, phase, rgb
from .scenes_mechanism import (ACCENT, BRASS, BRASS_DARK, INK, LINE, MID_Y, STEEL, STEEL_DARK,
                               _caption, _part, _show, _tag)
from .sound import count_events

WATER = "#4aa8ff"
FUEL = "#f2c14e"


def _rrect(c, x0, y0, x1, y1, color, r=8, outline=True):
    rr = skia.RRect.MakeRectXY(skia.Rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), r, r)
    c.drawRRect(rr, paint(rgb(color)))
    if outline:
        c.drawRRect(rr, paint(rgb(INK), stroke=LINE))


def _bar(c, x0, y0, x1, y1, color, width=24):
    c.drawLine(x0, y0, x1, y1, paint(rgb(INK), stroke=width + 8))
    c.drawLine(x0, y0, x1, y1, paint(rgb(color), stroke=width))


def _pivot(c, x, y, r=12):
    c.drawCircle(x, y, r, paint(rgb(INK)))
    c.drawCircle(x, y, r * 0.45, paint(rgb(STEEL)))


def _tags(c, spec, t, tags, size=36):
    fade = ease(phase(t, 0.3, 0.5))
    for part, (px, py, tx, ty) in tags.items():
        if _show(part, spec):
            _tag(c, part, px, py, tx, ty, fade, size)


# Fuel nozzle ---------------------------------------------------------------

def nozzle_level(spec, t, dur):
    """Fuel level in the tank's neck, 0 (low) to 1 (over the sensing hole),
    over the beat."""
    return lerp(spec.get("level_from", 0.2), spec.get("level_to", 0.2), ease(phase(t, 0.3, dur * 0.7)))


SENSE_LEVEL = 0.8      # the level at which fuel covers the sensing hole


def nozzle_trip(spec, dur, step=1 / 240):
    """Seconds into the beat when fuel first covers the sensing hole, or
    None if it never does. Every frame works it out afresh, so frames can be
    drawn in any order."""
    t = 0.0
    while t < dur:
        if nozzle_level(spec, t, dur) >= SENSE_LEVEL:
            return t
        t += step
    return None


def nozzle(c, t, dur, spec, ctx):
    """A fuel nozzle in section, its spout down in a filler neck. Fuel flows
    down the spout and past a narrow throat; the fast flow there sucks air in
    through a small tube that opens near the spout's tip. When fuel covers
    that hole, the suction pulls a diaphragm, which trips the latch and the
    valve snaps shut.

    spec: level_from, level_to (fuel in the neck over the beat, 0 to 1; the
    hole is covered at 0.8), labels, highlight, caption."""
    level = nozzle_level(spec, t, dur)
    covered = level >= SENSE_LEVEL
    tripped_at = nozzle_trip(spec, dur)
    shut = ease(phase(t, tripped_at, 0.15)) if tripped_at is not None and t >= tripped_at else 0.0
    flowing = 1 - shut

    sx = W / 2 + 40
    top, tip = STAGE_TOP + 250, STAGE_BOTTOM - 90
    neck_l, neck_r = sx - 150, sx + 150
    # Filler neck and the fuel in it.
    c.drawRect(skia.Rect(neck_l - 30, top + 150, neck_l, STAGE_BOTTOM), paint(rgb(STEEL_DARK)))
    c.drawRect(skia.Rect(neck_r, top + 150, neck_r + 30, STAGE_BOTTOM), paint(rgb(STEEL_DARK)))
    fy = lerp(STAGE_BOTTOM, tip - 90, level)
    c.drawRect(skia.Rect(neck_l, fy, neck_r, STAGE_BOTTOM), paint(rgb(FUEL, 0.75)))
    # Handle body with the valve chamber and the diaphragm chamber.
    body = (sx - 230, STAGE_TOP + 40, sx + 120, top)
    _rrect(c, *body, "#3c4f62", 18)
    # Spout: an outer tube with the fuel channel inside it.
    _rrect(c, sx - 40, top - 10, sx + 40, tip, STEEL, 10)
    c.drawRect(skia.Rect(sx - 26, top, sx + 10, tip - 6),
               paint(rgb(FUEL, 0.25 + 0.65 * flowing)))
    # The sensing tube: a thin channel up the spout's side to the diaphragm.
    hole_y = tip - 60
    c.drawLine(sx + 24, hole_y, sx + 24, top - 30, paint(rgb(INK), stroke=12))
    c.drawLine(sx + 24, hole_y, sx + 24, top - 30, paint(rgb(_part("sensing tube", spec, "#cfe4ff")), stroke=6))
    c.drawCircle(sx + 40, hole_y, 7, paint(rgb(INK)))
    # Air bubbles running up the tube while the hole is open.
    if not covered:
        for k in range(5):
            y = hole_y - ((t * 260 + k * 70) % (hole_y - top + 30))
            c.drawCircle(sx + 24, y, 4, paint(rgb("#ffffff", 0.9)))
    # Fuel leaving the tip in a stream while the valve is open.
    if flowing > 0.02:
        for k in range(8):
            y = tip + ((t * 500 + k * 40) % 120)
            if y < fy:
                c.drawCircle(sx - 8 + 6 * math.sin(k * 2.1), y, 9 * flowing, paint(rgb(FUEL)))
    # Main valve: a plunger that drops onto its seat.
    vx, vy = sx - 80, STAGE_TOP + 190
    c.drawRect(skia.Rect(vx - 50, vy + 6, vx + 50, vy + 20), paint(rgb(INK)))
    gap = 34 * flowing
    _rrect(c, vx - 40, vy - 30 - gap, vx + 40, vy - gap + 4, _part("valve", spec, BRASS), 6)
    # Diaphragm: bows up under suction, pulling the latch pin.
    dx, dy = sx - 40, STAGE_TOP + 90
    bow = 26 * shut
    path = skia.Path()
    path.moveTo(dx - 90, dy)
    path.quadTo(dx, dy - bow * 2, dx + 90, dy)
    c.drawPath(path, paint(rgb(_part("diaphragm", spec, "#e05a47")), stroke=8))
    _bar(c, dx, dy - bow, dx, dy + 60 - bow, STEEL, 10)
    # Trigger lever under the handle.
    lever_a = math.radians(-8 + 20 * shut)
    lx, ly = sx - 210, top + 10
    _bar(c, lx, ly, lx + 260 * math.cos(lever_a), ly + 260 * math.sin(lever_a), _part("lever", spec, STEEL_DARK), 18)
    _pivot(c, lx, ly)
    _tags(c, spec, t, {
        "sensing tube": (sx + 24, (hole_y + top) / 2, sx + 300, (hole_y + top) / 2),
        "sensing hole": (sx + 40, hole_y, sx + 290, hole_y + 70),
        "venturi": (sx - 10, top + 20, sx + 300, top - 40),
        "diaphragm": (dx, dy - bow, dx + 330, dy - 40),
        "valve": (vx, vy - 20, vx - 230, vy + 110),
        "fuel": (sx, (fy + STAGE_BOTTOM) / 2, sx - 330, STAGE_BOTTOM - 30),
    })
    _caption(c, spec, t)


# Seatbelt reel ---------------------------------------------------------------

def seatbelt(c, t, dur, spec, ctx):
    """A seatbelt retractor from the side: the webbing wound on a spring
    spool with a ratchet wheel, and a pendulum under a pawl. Pulling gently
    lets the spool turn; when the car brakes hard the pendulum swings, tips
    the pawl into the ratchet and the spool locks.

    spec: mode "pull" (webbing pays out, pendulum hangs), "brake" (the car
    slows sharply: the pendulum swings and the spool locks) or "jerk" (a
    sharp tug: the spool's own catch flies out and locks it), labels,
    highlight, caption."""
    mode = spec.get("mode", "pull")
    # The reel sits high enough that the pendulum hanging under it, and its
    # label, stay inside the stage, above the captions.
    sx, sy = W / 2 - 60, MID_Y - 80
    r_spool, r_ratchet = 150, 190
    teeth = 18
    lock_t = dur * 0.45
    if mode == "pull":
        turn = 0.6 * t
        swing = 0.0
        lock = 0.0
    else:
        lock = ease(phase(t, lock_t, 0.12))
        run = min(t, lock_t) + max(0.0, t - lock_t) * 0.0
        turn = 0.6 * run if mode == "brake" else 1.8 * run
        swing = ease(phase(t, lock_t - 0.35, 0.35)) if mode == "brake" else 0.0
    ang = -turn
    # Ratchet wheel behind the spool.
    path = skia.Path()
    pitch = math.tau / teeth
    for k in range(teeth):
        a0 = ang + k * pitch
        for frac, r in ((0, r_ratchet - 30), (0.7, r_ratchet), (0.72, r_ratchet - 30)):
            x, y = sx + r * math.cos(a0 + frac * pitch), sy + r * math.sin(a0 + frac * pitch)
            (path.moveTo if (k == 0 and frac == 0) else path.lineTo)(x, y)
    path.close()
    c.drawPath(path, paint(rgb(_part("ratchet", spec, STEEL))))
    c.drawPath(path, paint(rgb(INK), stroke=LINE))
    # Webbing on the spool, running up and out of the frame.
    c.drawCircle(sx, sy, r_spool, paint(rgb("#3a4a5c")))
    c.drawCircle(sx, sy, r_spool, paint(rgb(INK), stroke=LINE))
    for k in range(6):
        a = ang + k * math.tau / 6
        c.drawLine(sx, sy, sx + (r_spool - 10) * math.cos(a), sy + (r_spool - 10) * math.sin(a),
                   paint(rgb("#ffffff", 0.12), stroke=4))
    web = _part("webbing", spec, "#59636e")
    c.drawRect(skia.Rect(sx + r_spool - 18, STAGE_TOP + 40, sx + r_spool + 18, sy), paint(rgb(web)))
    for k in range(10):
        y = STAGE_TOP + 40 + ((k / 10 + turn * 0.35) % 1.0) * (sy - STAGE_TOP - 40)
        c.drawLine(sx + r_spool - 18, y, sx + r_spool + 18, y, paint(rgb("#ffffff", 0.18), stroke=3))
    _pivot(c, sx, sy, 22)
    # Pendulum: a weight hanging on a pivot, its cap pushing the pawl up.
    px, py = sx - 40, sy + r_ratchet + 120
    sw = math.radians(28) * swing
    bx, by = px + 90 * math.sin(sw), py + 90 * math.cos(sw)
    _bar(c, px, py, bx, by, STEEL_DARK, 12)
    c.drawCircle(bx, by, 30, paint(rgb(_part("pendulum", spec, BRASS))))
    c.drawCircle(bx, by, 30, paint(rgb(INK), stroke=LINE))
    _pivot(c, px, py, 10)
    # Pawl: pivoted beside the ratchet, its tip lifted into the teeth.
    pvx, pvy = sx - 130, sy + r_ratchet + 40
    lift = max(swing, lock if mode == "brake" else 0.0)
    pa = math.radians(-20 - 32 * lift)
    tipx, tipy = pvx + 110 * math.cos(pa), pvy + 110 * math.sin(pa)
    _bar(c, pvx, pvy, tipx, tipy, _part("pawl", spec, ACCENT), 16)
    _pivot(c, pvx, pvy, 10)
    if mode == "jerk":
        # The catch inside the spool swings out under the sudden spin.
        out = lock
        ca = ang + 0.6
        c.drawCircle(sx + (60 + 70 * out) * math.cos(ca), sy + (60 + 70 * out) * math.sin(ca), 20,
                     paint(rgb(_part("flyweight", spec, ACCENT))))
    if mode == "brake":
        a = ease(phase(t, lock_t - 0.6, 0.3))
        label(c, "car brakes hard", W / 2 - 160, STAGE_TOP + 20, 48, ACCENT, alpha=a)
    if lock > 0.9:
        label(c, "LOCKED", sx + 20, sy + 15, 56, "#ffffff")
    _tags(c, spec, t, {
        "webbing": (sx + r_spool, STAGE_TOP + 150, sx + r_spool + 220, STAGE_TOP + 120),
        "spool": (sx + r_spool * 0.6, sy - r_spool * 0.6, sx + 330, sy - 80),
        "ratchet": (sx + r_ratchet - 10, sy + 40, sx + 330, sy + 120),
        "pendulum": (bx, by, bx + 230, by - 22),
        "pawl": (tipx, tipy, pvx - 70, pvy + 120),
        "flyweight": (sx, sy - 90, sx - 260, sy - 230),
    })
    _caption(c, spec, t)


# Dishwasher spray arm --------------------------------------------------------

def spray_arm(c, t, dur, spec, ctx):
    """A dishwasher spray arm from above. Water pumped into the hub leaves
    through nozzles angled backward along the arm; the jets push the arm the
    other way, so it spins with no motor of its own.

    spec: speed (turns a second), spin_up (true to start from rest),
    labels, highlight, caption."""
    cx, cy = W / 2, MID_Y
    L = 330
    speed = spec.get("speed", 0.35)
    if spec.get("spin_up"):
        ang = math.tau * speed * (t - 1.2 * (1 - math.exp(-t / 1.2)))
    else:
        ang = math.tau * speed * t
    jet_tilt = math.radians(38)
    # Droplets: each left a nozzle at an earlier moment, moving straight with
    # the jet's speed plus the arm's own speed at that moment.
    for side in (1, -1):
        for k in range(28):
            age = (k / 28) * 0.9
            t0 = t - age
            if t0 < 0:
                continue
            if spec.get("spin_up"):
                a0 = math.tau * speed * (t0 - 1.2 * (1 - math.exp(-t0 / 1.2)))
            else:
                a0 = math.tau * speed * t0
            a0 += 0 if side > 0 else math.pi
            r = L * 0.92
            nx, ny = cx + r * math.cos(a0), cy + r * math.sin(a0)
            # Jet points back against the turn (clockwise on screen) and
            # outward a little.
            d = a0 - math.pi / 2 + jet_tilt
            v = 520
            x, y = nx + v * age * math.cos(d), ny + v * age * math.sin(d)
            c.drawCircle(x, y, 7 * (1 - age * 0.7), paint(rgb(WATER, 0.85 * (1 - age))))
    for side in (0, math.pi):
        a = ang + side
        ex, ey = cx + L * math.cos(a), cy + L * math.sin(a)
        _bar(c, cx, cy, ex, ey, _part("spray arm", spec, "#c7ccd2"), 46)
        for frac in (0.5, 0.72, 0.92):
            nx, ny = cx + L * frac * math.cos(a), cy + L * frac * math.sin(a)
            c.drawCircle(nx, ny, 8, paint(rgb(_part("nozzle", spec, INK))))
    c.drawCircle(cx, cy, 52, paint(rgb(_part("hub", spec, STEEL_DARK))))
    c.drawCircle(cx, cy, 52, paint(rgb(INK), stroke=LINE))
    # Turning arrow.
    arc = skia.Path()
    arc.addArc(skia.Rect(cx - 120, cy - 120, cx + 120, cy + 120), math.degrees(ang) + 200, 70)
    c.drawPath(arc, paint(rgb(ACCENT), stroke=8))
    _tags(c, spec, t, {
        "hub": (cx, cy, cx - 250, cy + 300),
        "nozzle": (cx + L * 0.92 * math.cos(ang), cy + L * 0.92 * math.sin(ang), cx + 250, STAGE_TOP + 40),
        "water jet": (*_droplet(ang, L, 0.25, jet_tilt, cx, cy), SAFE_LEFT + 150, STAGE_TOP + 40),
    })
    _caption(c, spec, t)


def _droplet(arm_angle, L, age, tilt, cx, cy, v=520):
    """Where a droplet is `age` seconds after leaving the outer nozzle, for
    the tag's leader line (the arm's own turn during that time is ignored)."""
    a0 = arm_angle - math.tau * 0.35 * age
    nx, ny = cx + L * 0.92 * math.cos(a0), cy + L * 0.92 * math.sin(a0)
    d = a0 - math.pi / 2 + tilt
    return nx + v * age * math.cos(d), ny + v * age * math.sin(d)


# Wiper linkage -------------------------------------------------------------

O2 = (W / 2 - 240, MID_Y + 230)      # motor crank pivot
O4 = (W / 2 + 60, MID_Y + 230)       # wiper spindle
CRANK, COUPLER, ROCKER = 60, 300, 80


def four_bar(theta):
    """Rocker angle (radians, screen coordinates) of the wiper's crank-rocker
    linkage for crank angle theta: the coupler's two ends must stay COUPLER
    apart, so the rocker end lies where two circles cross."""
    ax, ay = O2[0] + CRANK * math.cos(theta), O2[1] + CRANK * math.sin(theta)
    dx, dy = O4[0] - ax, O4[1] - ay
    d = math.hypot(dx, dy)
    # Circle around A (radius COUPLER) meets circle around O4 (radius ROCKER).
    a = (COUPLER ** 2 - ROCKER ** 2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, COUPLER ** 2 - a * a))
    mx, my = ax + a * dx / d, ay + a * dy / d
    bx, by = mx + h * dy / d, my - h * dx / d          # the branch above the pivots
    return math.atan2(by - O4[1], bx - O4[0]), (ax, ay), (bx, by)


def wiper(c, t, dur, spec, ctx):
    """A windscreen wiper's linkage: a motor turns a short crank all the
    way round, a long coupler rod drags a rocker back and forth, and the
    wiper arm fixed to the rocker sweeps the glass.

    spec: speed (crank turns a second), labels, highlight, caption."""
    theta = math.tau * spec.get("speed", 0.5) * t
    rock, A, B = four_bar(theta)
    # Windscreen.
    glass = skia.Path()
    glass.moveTo(SAFE_LEFT + 20, MID_Y + 120)
    glass.lineTo(SAFE_RIGHT - 20, MID_Y + 120)
    glass.lineTo(SAFE_RIGHT - 110, STAGE_TOP + 40)
    glass.lineTo(SAFE_LEFT + 110, STAGE_TOP + 40)
    glass.close()
    c.drawPath(glass, paint(rgb("#7fb7e6", 0.22)))
    c.drawPath(glass, paint(rgb("#ffffff", 0.5), stroke=4))
    # The arm is fixed to the rocker, set so the middle of its swing is upright.
    lo, _, _ = four_bar(_extreme(-1))
    hi, _, _ = four_bar(_extreme(1))
    mid = (lo + hi) / 2
    arm_a = -math.pi / 2 + (rock - mid)
    L = 380
    ex, ey = O4[0] + L * math.cos(arm_a), O4[1] + L * math.sin(arm_a)
    _bar(c, O4[0], O4[1], ex, ey, _part("wiper arm", spec, "#22272c"), 14)
    # The blade lies along the arm's outer part, just beside it.
    ux, uy = math.cos(arm_a), math.sin(arm_a)
    nx, ny = -uy * 16, ux * 16
    _bar(c, O4[0] + ux * L * 0.35 + nx, O4[1] + uy * L * 0.35 + ny, ex + ux * 20 + nx, ey + uy * 20 + ny,
         _part("blade", spec, "#111417"), 10)
    # Under-bonnet linkage.
    c.drawRect(skia.Rect(SAFE_LEFT, MID_Y + 140, SAFE_RIGHT, STAGE_BOTTOM - 70), paint(rgb("#0b1622", 0.55)))
    _bar(c, A[0], A[1], B[0], B[1], _part("coupler", spec, STEEL), 18)
    _bar(c, O4[0], O4[1], B[0], B[1], _part("rocker", spec, BRASS), 20)
    _bar(c, O2[0], O2[1], A[0], A[1], _part("crank", spec, ACCENT), 22)
    c.drawCircle(O2[0], O2[1], 50, paint(rgb(_part("motor", spec, "#3c4f62"))))
    _bar(c, O2[0], O2[1], A[0], A[1], _part("crank", spec, ACCENT), 22)
    for p in (O2, O4, A, B):
        _pivot(c, *p)
    _tags(c, spec, t, {
        "motor": (O2[0], O2[1] + 40, O2[0] - 60, STAGE_BOTTOM - 80),
        "crank": (A[0], A[1], SAFE_LEFT + 60, MID_Y + 190),
        "coupler": ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2, W / 2 - 60, STAGE_BOTTOM - 80),
        "rocker": ((O4[0] + B[0]) / 2, (O4[1] + B[1]) / 2, SAFE_RIGHT - 80, STAGE_BOTTOM - 80),
        "wiper arm": ((O4[0] + ex) / 2, (O4[1] + ey) / 2, SAFE_RIGHT - 120, STAGE_TOP + 20),
    })
    _caption(c, spec, t)


def _extreme(sign, n=720):
    """Crank angle at which the rocker reaches its furthest swing one way."""
    best = max(range(n), key=lambda i: sign * four_bar(math.tau * i / n)[0])
    return math.tau * best / n


def rocker_swing_deg():
    """How far the wiper arm sweeps, in degrees, for this linkage."""
    return math.degrees(four_bar(_extreme(1))[0] - four_bar(_extreme(-1))[0])


# Lift safety brake ---------------------------------------------------------

def lift_brake(c, t, dur, spec, ctx):
    """A lift car between its guide rails, with a governor wheel at the top
    of the shaft driven by a rope tied to the car. If the car goes too
    fast, weights in the governor fly out and catch; the rope stops, pulls
    the car's safety arms, and wedges clamp the rails.

    spec: mode "normal" (the car runs down at a steady speed) or "fall" (it
    speeds up until the governor trips and the wedges stop it), labels,
    highlight, caption."""
    mode = spec.get("mode", "normal")
    rail_l, rail_r = W / 2 - 230, W / 2 + 170
    gx, gy, gr = rail_r + 110, STAGE_TOP + 70, 60
    trip_t = dur * 0.5
    if mode == "normal":
        drop = 60 * t
        trip = 0.0
        speed = 60
    else:
        tt = min(t, trip_t)
        drop = 40 * tt + 0.5 * 160 * tt * tt
        speed = 40 + 160 * tt
        trip = ease(phase(t, trip_t, 0.12))
        if t > trip_t:
            # The wedges bring it to rest over a short distance.
            u = min(1.0, (t - trip_t) / 0.4)
            drop += speed * 0.4 * (u - u * u / 2)
    top_of_car = STAGE_TOP + 170 + (drop % 1) * 0 + min(drop, 520) * 0.4
    # Rails, drawn as moving stripes so the car's speed reads.
    for x in (rail_l, rail_r):
        c.drawRect(skia.Rect(x - 14, STAGE_TOP, x + 14, STAGE_BOTTOM), paint(rgb(_part("guide rail", spec, STEEL_DARK))))
        for k in range(14):
            y = STAGE_TOP + ((k / 14 - drop / 760) % 1.0) * (STAGE_BOTTOM - STAGE_TOP)
            c.drawLine(x - 14, y, x + 14, y, paint(rgb("#ffffff", 0.15), stroke=3))
    # Car.
    car = (rail_l + 24, top_of_car, rail_r - 24, top_of_car + 330)
    _rrect(c, *car, _part("car", spec, "#3c4f62"), 10)
    # Hoist ropes (cut in a fall).
    if mode == "normal":
        for x in (W / 2 - 50, W / 2 - 20):
            c.drawLine(x, STAGE_TOP, x, top_of_car, paint(rgb("#c9c2b0"), stroke=6))
    # Governor wheel at the top and its rope down to the car's safety arm.
    spin = drop / gr * (1 - trip) + (drop / gr if mode == "normal" else 0)
    over = clamp((speed - 60) / 100) if mode == "fall" else 0.0
    c.drawCircle(gx, gy, gr, paint(rgb(_part("governor", spec, BRASS))))
    c.drawCircle(gx, gy, gr, paint(rgb(INK), stroke=LINE))
    for k in (0, 1):
        a = spin + k * math.pi
        rr = 18 + 26 * over
        c.drawCircle(gx + rr * math.cos(a), gy + rr * math.sin(a), 12, paint(rgb(_part("flyweights", spec, ACCENT))))
    _pivot(c, gx, gy, 8)
    rope_x = gx + gr
    arm_y = top_of_car + 30
    c.drawLine(rope_x, gy, rope_x, STAGE_BOTTOM, paint(rgb(_part("governor rope", spec, "#e6dcc2")), stroke=5))
    c.drawLine(rope_x, arm_y, rail_r - 24, arm_y, paint(rgb(STEEL), stroke=8))
    # Wedges at the car's foot, drawn up against the rails on a trip.
    lift = 22 * trip
    for x, s in ((rail_l, 1), (rail_r, -1)):
        w = skia.Path()
        y0 = top_of_car + 300 - lift
        w.moveTo(x + s * 16, y0 - 30)
        w.lineTo(x + s * 16, y0 + 50)
        w.lineTo(x + s * 50, y0 + 50)
        w.close()
        c.drawPath(w, paint(rgb(_part("safety wedges", spec, "#e05a47"))))
    if trip > 0.5:
        label(c, "GRIPPED", W / 2 - 30, top_of_car + 190, 54, "#ffffff")
    if mode == "fall":
        label(c, "falling faster" if t < trip_t else "stopped", W / 2 - 30, STAGE_TOP + 10, 48, ACCENT)
    _tags(c, spec, t, {
        "governor": (gx, gy + gr, gx + 30, gy + 220),
        "flyweights": (gx + 18, gy, gx - 300, gy + 140),
        "governor rope": (rope_x, MID_Y + 200, rope_x - 40, STAGE_BOTTOM - 40),
        "guide rail": (rail_l, MID_Y - 150, SAFE_LEFT + 100, MID_Y - 250),
        "safety wedges": (rail_l + 30, top_of_car + 330 - lift, SAFE_LEFT + 120, top_of_car + 180),
        "car": (W / 2, top_of_car + 330, W / 2 - 30, top_of_car + 420),
    })
    _caption(c, spec, t)


# Toilet float valve --------------------------------------------------------

def float_level(spec, t, dur):
    return lerp(spec.get("level_from", 0.2), spec.get("level_to", 1.0), ease(phase(t, 0.3, dur * 0.75)))


def float_valve(c, t, dur, spec, ctx):
    """A toilet cistern in section: a float on a lever arm rides the water.
    As the water rises the float lifts the arm, and the arm's short end
    presses a washer onto the inlet, shutting the water off as the tank
    fills.

    spec: level_from, level_to (water over the beat, 0 empty to 1 full),
    labels, highlight, caption."""
    level = float_level(spec, t, dur)
    tank = (SAFE_LEFT + 40, STAGE_TOP + 120, SAFE_RIGHT - 40, STAGE_BOTTOM - 40)
    c.drawRect(skia.Rect(*tank), paint(rgb("#e9eef3", 0.12)))
    wy = lerp(tank[3] - 20, tank[1] + 170, level)
    c.drawRect(skia.Rect(tank[0], wy, tank[2], tank[3]), paint(rgb(WATER, 0.55)))
    c.drawRect(skia.Rect(*tank), paint(rgb("#ffffff", 0.6), stroke=6))
    # Valve on its riser at the left, arm pivoted beside it.
    vx, vy = tank[0] + 140, tank[1] + 90
    c.drawRect(skia.Rect(vx - 20, vy, vx + 20, tank[3]), paint(rgb(_part("inlet pipe", spec, STEEL_DARK))))
    piv = (vx + 60, vy - 20)
    L = 420
    # The arm angle that puts the float on the water's surface.
    fr = 60

    def arm_angle(y):
        # The float rides with its centre a little below the surface.
        return math.asin(clamp((y + fr * 0.3 - piv[1]) / L, -0.95, 0.95))
    full_y = tank[1] + 170
    a_shut = arm_angle(full_y)
    a = arm_angle(wy)
    fx, fy = piv[0] + L * math.cos(a), piv[1] + L * math.sin(a)
    # The washer seats as the arm reaches the full-tank angle; 30 degrees
    # below that the inlet is fully open.
    open_frac = clamp((a - a_shut) / math.radians(30))
    # Washer on the inlet: the arm's short end lifts it off the seat as the
    # arm drops.
    gap = 26 * open_frac
    _rrect(c, vx - 40, vy - 40 - gap, vx + 40, vy - 26 - gap, _part("washer", spec, "#222222"), 4)
    _rrect(c, vx - 34, vy - 26, vx + 34, vy + 2, STEEL, 4)
    if open_frac > 0.02:
        for k in range(10):
            yy = vy + ((t * 420 + k * 50) % max(1, (wy - vy)))
            c.drawCircle(vx + 52 + 4 * math.sin(k), yy, 8 * open_frac + 2, paint(rgb(WATER)))
    _bar(c, vx, vy - 40 - gap, piv[0], piv[1], STEEL, 10)
    _bar(c, piv[0], piv[1], fx, fy, _part("float arm", spec, BRASS), 14)
    _pivot(c, *piv)
    c.drawCircle(fx, fy, fr, paint(rgb(_part("float", spec, "#e05a47"))))
    c.drawCircle(fx, fy, fr, paint(rgb(INK), stroke=LINE))
    label(c, "valve open" if open_frac > 0.05 else "valve shut", W / 2, STAGE_TOP + 20, 50, ACCENT)
    _tags(c, spec, t, {
        "float": (fx, fy + fr, fx - 60, fy + 190),
        "float arm": ((piv[0] + fx) / 2, (piv[1] + fy) / 2, W / 2 + 80, tank[1] - 20),
        "washer": (vx, vy - 34 - gap, vx + 30, tank[1] - 30),
        "inlet pipe": (vx, tank[3] - 100, vx + 230, tank[3] - 60),
    })
    _caption(c, spec, t)


# Reciprocating saw: Scotch yoke -----------------------------------------

def scotch_yoke(c, t, dur, spec, ctx):
    """A reciprocating saw's drive: a pin on a spinning disc runs up and
    down in a slot cut across a slider, so the slider and the blade fixed to
    it go back and forth while the disc goes round. Drawn as a loop: the
    disc makes whole turns over the beat.

    spec: turns (whole turns over the beat), labels, highlight, caption."""
    turns = spec.get("turns", 4)
    a = math.tau * turns * (t / dur if dur else 0) - math.pi / 2
    cx, cy, r = W / 2 - 170, MID_Y - 40, 120
    px, py = cx + r * math.cos(a), cy + r * math.sin(a)
    c.drawCircle(cx, cy, r + 40, paint(rgb(_part("disc", spec, BRASS))))
    c.drawCircle(cx, cy, r + 40, paint(rgb(INK), stroke=LINE))
    _pivot(c, cx, cy, 16)
    # Yoke: a frame with a vertical slot, sliding left and right in guides.
    yx = px
    _rrect(c, yx - 40, cy - r - 70, yx + 40, cy + r + 70, _part("yoke", spec, STEEL), 8)
    c.drawRect(skia.Rect(yx - 16, cy - r - 30, yx + 16, cy + r + 30), paint(rgb(INK)))
    _bar(c, yx + 40, cy, yx + 300, cy, STEEL, 28)
    # Blade.
    blade = skia.Path()
    bx = yx + 300
    blade.moveTo(bx, cy - 26)
    blade.lineTo(bx + 330, cy - 18)
    for k in range(16):
        x = bx + 330 - k * 20
        blade.lineTo(x - 10, cy + 26)
        blade.lineTo(x - 20, cy + 14)
    blade.lineTo(bx, cy + 14)
    blade.close()
    c.drawPath(blade, paint(rgb(_part("blade", spec, "#d8dde3"))))
    c.drawPath(blade, paint(rgb(INK), stroke=3))
    for gy in (cy - 50, cy + 50):
        c.drawRect(skia.Rect(cx + r + 80, gy - 8, cx + r + 380, gy + 8), paint(rgb(STEEL_DARK, 0.8)))
    c.drawCircle(px, py, 18, paint(rgb(_part("pin", spec, ACCENT))))
    c.drawCircle(px, py, 18, paint(rgb(INK), stroke=3))
    _tags(c, spec, t, {
        "disc": (cx - r, cy + 60, cx - 60, cy + 300),
        "pin": (px, py, cx - 170, STAGE_TOP + 80),
        "yoke": (yx, cy - r - 70, W / 2 + 150, STAGE_TOP + 80),
        "blade": (bx + 200, cy + 20, bx + 120, cy + 230),
    })
    _caption(c, spec, t)


# Hammer drill: ratchet discs -----------------------------------------------

RIBS = 12


def ratchet_lift(a):
    """How far the turning disc's ribs push it out from the fixed disc at
    angle a, 0 to 1: each rib's slope lifts it, then it drops off the edge."""
    return (a / (math.tau / RIBS)) % 1.0


def hammer_drill(c, t, dur, spec, ctx):
    """A hammer drill's two ribbed discs, unrolled flat: the upper one turns
    with the chuck, the lower one is fixed to the body. As the ribs slide
    over each other the upper disc is pushed up each slope and drops off
    its edge, a dozen blows a turn, while the bit keeps turning. Drawn as a
    loop.

    spec: turns (whole turns over the beat), labels, highlight, caption."""
    turns = spec.get("turns", 1)
    a = math.tau * turns * (t / dur if dur else 0)
    u = ratchet_lift(a)
    x0, x1 = SAFE_LEFT + 40, SAFE_RIGHT - 40
    fixed_y = MID_Y + 140
    rib_w = (x1 - x0) / 6
    amp = 60
    # The two edges are the same saw-tooth, the upper one slid along by u of
    # a rib. Resting on the lower one, it must sit u * amp higher, the most
    # the two profiles differ anywhere, until u wraps and it drops.
    shift = u * rib_w
    lift = u * amp

    def edge(x, slide):
        return amp * (((x - x0 - slide) / rib_w) % 1.0)
    xs = [x0 + i * 2.0 for i in range(int((x1 - x0) / 2) + 1)]
    low = skia.Path()
    low.moveTo(x0, fixed_y + 130)
    for x in xs:
        low.lineTo(x, fixed_y - edge(x, 0))
    low.lineTo(x1, fixed_y + 130)
    low.close()
    c.drawPath(low, paint(rgb(_part("fixed disc", spec, STEEL_DARK))))
    c.drawPath(low, paint(rgb(INK), stroke=LINE))
    top = fixed_y - amp - lift - 130
    up = skia.Path()
    up.moveTo(x0, top)
    for x in xs:
        up.lineTo(x, fixed_y - lift - edge(x, shift))
    up.lineTo(x1, top)
    up.close()
    c.drawPath(up, paint(rgb(_part("turning disc", spec, BRASS))))
    c.drawPath(up, paint(rgb(INK), stroke=LINE))
    # The bit rides with the upper disc.
    _bar(c, W / 2, top - 260, W / 2, top, _part("bit", spec, "#d8dde3"), 30)
    if u < 0.15:
        label(c, "BLOW", W / 2 + 170, top - 120, 56, ACCENT, alpha=1 - u / 0.15)
    _tags(c, spec, t, {
        "turning disc": (x0 + 80, top + 60, x0 + 140, top - 70),
        "fixed disc": (x1 - 60, fixed_y + 40, x1 - 170, fixed_y + 100),
        "bit": (W / 2, top - 150, W / 2 - 250, top - 200),
    })
    _caption(c, spec, t)


# Noise-cancelling headphones -------------------------------------------------

NOISE_GREY = "#9aa3ad"
SKIN = "#e0a98c"


def _noise(x, t, kind):
    """Air pressure at x across the stage at time t, travelling right: a
    steady low hum, plus, for kind "mixed", short sharp bursts that do not
    repeat."""
    low = math.sin(x / 70 - t * 5.0)
    if kind != "mixed":
        return low, 0.0
    burst = 0.0
    for centre, at in ((260, 0.8), (640, 2.1), (420, 3.4)):
        age = (t - at) % 4.2
        pos = centre + 300 * age - 150
        burst += math.exp(-((x - pos) / 26) ** 2) * math.sin(x / 9) * math.exp(-age * 1.2)
    return low, 1.6 * burst


def _wave(c, x0, x1, cy, amp, fn, color, width=7, alpha=1.0):
    path = skia.Path()
    for i, x in enumerate(range(int(x0), int(x1) + 1, 4)):
        y = cy - amp * fn(x)
        path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
    c.drawPath(path, paint(rgb(color, alpha), stroke=width))


def anc_cancel(spec, t, dur):
    return lerp(spec.get("cancel_from", 0.0), spec.get("cancel_to", 0.0),
                ease(phase(t, 0.3, max(0.3, dur * 0.5))))


def anc(c, t, dur, spec, ctx):
    """Active noise cancelling. mode "waves": the noise, the flipped wave the
    headphones play, and their sum at the ear, stacked so a squeeze lines up
    with a stretch. mode "cup": an earcup from the side, with the outside
    microphone, the speaker and the ear.

    spec: mode, show (waves: any of "noise", "anti", "sum"), cancel_from,
    cancel_to (0 none, 1 the whole steady hum), kind ("low", or "mixed" to
    add sudden sounds the headphones cannot predict), labels, highlight,
    caption."""
    kind = spec.get("kind", "low")
    cancel = anc_cancel(spec, t, dur)
    fade = ease(phase(t, 0.2, 0.5))
    if spec.get("mode", "waves") == "waves":
        show = spec.get("show", ["noise", "anti", "sum"])
        rows = {"noise": (MID_Y - 260, "noise", NOISE_GREY),
                "anti": (MID_Y, "flipped wave", ACCENT),
                "sum": (MID_Y + 260, "what you hear", "#ffffff")}
        x0, x1 = SAFE_LEFT + 60, SAFE_RIGHT - 20
        for j, key in enumerate(("noise", "anti", "sum")):
            if key not in show:
                continue
            cy, name, color = rows[key]
            a = ease(phase(t, 0.2 + 0.5 * j * (len(show) > 1), 0.5))
            c.drawLine(x0, cy, x1, cy, paint(rgb("#ffffff", 0.18 * a), stroke=2))
            if key == "noise":
                fn = lambda x: sum(_noise(x, t, kind))
            elif key == "anti":
                fn = lambda x: -cancel * _noise(x, t, kind)[0]
            else:
                fn = lambda x: sum(_noise(x, t, kind)) - cancel * _noise(x, t, kind)[0]
            _wave(c, x0, x1, cy, 80, fn, _part(key, spec, color), alpha=a)
            label(c, name, x0, cy - 120, 38, alpha=a, align="left")
        if "anti" in show and "noise" in show:
            # A squeeze in the noise sits over a stretch in the flipped wave.
            period = math.tau * 70
            xs = (70 * (math.pi / 2 + 5.0 * t)) % period
            while xs < x0:
                xs += period
            while xs < x1:
                c.drawLine(xs, MID_Y - 260 - 80, xs, MID_Y + 80,
                           paint(rgb(ACCENT, 0.35 * fade * cancel), stroke=3))
                xs += period
    else:
        shell_x, top, bot = 560, MID_Y - 250, MID_Y + 250
        # Noise arriving from the left, up to the cup's outer wall.
        _wave(c, SAFE_LEFT, shell_x - 10, MID_Y, 70, lambda x: sum(_noise(x, t, kind)),
              _part("noise", spec, NOISE_GREY))
        # Earcup: shell, cushion and the speaker inside.
        _rrect(c, shell_x, top, shell_x + 70, bot, _part("earcup", spec, STEEL_DARK), r=30)
        _rrect(c, shell_x + 70, top + 20, shell_x + 110, top + 90, "#3b4250", r=14)
        _rrect(c, shell_x + 70, bot - 90, shell_x + 110, bot - 20, "#3b4250", r=14)
        spk = _part("speaker", spec, STEEL)
        cone = skia.Path()
        cone.moveTo(shell_x + 75, MID_Y - 40)
        cone.lineTo(shell_x + 135, MID_Y - 110)
        cone.lineTo(shell_x + 135, MID_Y + 110)
        cone.lineTo(shell_x + 75, MID_Y + 40)
        cone.close()
        c.drawPath(cone, paint(rgb(spk)))
        c.drawPath(cone, paint(rgb(INK), stroke=LINE))
        # The ear, open to the cup on its right.
        ear = skia.Path()
        ear.addOval(skia.Rect(shell_x + 230, MID_Y - 150, shell_x + 360, MID_Y + 150))
        c.drawPath(ear, paint(rgb(SKIN)))
        c.drawPath(ear, paint(rgb(INK), stroke=LINE))
        c.drawCircle(shell_x + 265, MID_Y, 22, paint(rgb("#8a5a46")))
        # Inside: what is left of the noise once the speaker's flipped wave
        # meets it.
        _wave(c, shell_x + 140, shell_x + 245, MID_Y, 70,
              lambda x: (1 - cancel) * _noise(x, t, kind)[0] + _noise(x, t, kind)[1],
              "#ffffff", alpha=0.9)
        mic = (shell_x, top + 150)
        c.drawCircle(*mic, 20, paint(rgb(_part("microphone", spec, ACCENT))))
        c.drawCircle(*mic, 20, paint(rgb(INK), stroke=LINE))
        _tags(c, spec, t, {
            "microphone": (mic[0], mic[1], SAFE_LEFT + 220, STAGE_TOP + 40),
            "speaker": (shell_x + 120, MID_Y + 90, shell_x - 60, STAGE_BOTTOM - 110),
            "noise": (SAFE_LEFT + 160, MID_Y + 70, SAFE_LEFT + 150, MID_Y + 220),
            "earcup": (shell_x + 35, bot - 10, SAFE_RIGHT - 60, STAGE_BOTTOM - 110),
        })
    _caption(c, spec, t)


# Microwave oven --------------------------------------------------------------

FOOD = "#d9a066"
HOT = "#ff6a1a"
COPPER = "#c8743a"


def _mix(a, b, u):
    """Blend two #rrggbb colours."""
    u = clamp(u, 0.0, 1.0)
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * u):02x}" for x, y in zip(pa, pb))


def heat_at(spec, t, dur):
    return lerp(spec.get("heat_from", 0.0), spec.get("heat_to", spec.get("heat_from", 0.0)),
                ease(phase(t, 0.2, max(0.3, dur * 0.8))))


def _water(c, x, y, ang, glow=0.0):
    """A water molecule: one oxygen and two hydrogens 104.5 degrees apart,
    its hydrogens pointing along ang."""
    if glow > 0:
        c.drawCircle(x, y, 62, paint(rgb(HOT, 0.55 * glow)))
    for side in (-1, 1):
        a = ang + side * math.radians(52)
        hx, hy = x + 46 * math.cos(a), y + 46 * math.sin(a)
        c.drawLine(x, y, hx, hy, paint(rgb("#ffffff", 0.7), stroke=8))
        c.drawCircle(hx, hy, 17, paint(rgb("#f4f4f4")))
        c.drawCircle(hx, hy, 17, paint(rgb(INK), stroke=3))
    c.drawCircle(x, y, 30, paint(rgb("#e2483d")))
    c.drawCircle(x, y, 30, paint(rgb(INK), stroke=3))


def _oven(c, t, spec, heat):
    _rrect(c, 110, 580, 900, 1150, _part("metal box", spec, "#5b6470"), r=26)
    _rrect(c, 150, 620, 690, 1110, "#141a22", r=10)
    _rrect(c, 710, 620, 870, 1110, "#2a313b", r=10, outline=False)
    _rrect(c, 735, 650, 845, 770, _part("magnetron", spec, COPPER), r=10)
    for k in range(5):
        c.drawLine(735, 670 + 20 * k, 845, 670 + 20 * k, paint(rgb(INK, 0.6), stroke=4))
    _rrect(c, 560, 640, 735, 672, "#7c8693", r=4)
    c.drawCircle(790, 960, 40, paint(rgb("#9aa3ad")))
    c.drawCircle(790, 960, 40, paint(rgb(INK), stroke=LINE))
    if spec.get("on", True):
        # Waves fill the box from the waveguide's mouth, drawn as wavy lines
        # sweeping down; the real ones bounce off every wall.
        for k in range(4):
            y0 = 690 + ((t * 160 + k * 95) % 380)
            path = skia.Path()
            for i, x in enumerate(range(170, 671, 6)):
                y = y0 + 14 * math.sin(x / 18 - t * 8)
                path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
            c.drawPath(path, paint(rgb(ACCENT, 0.45), stroke=4))
    cx, ty = 420, 1065
    plate = skia.Rect(cx - 210, ty - 26, cx + 210, ty + 26)
    c.drawOval(plate, paint(rgb(_part("turntable", spec, "#cfd6dd"), 0.9)))
    c.drawOval(plate, paint(rgb(INK), stroke=3))
    spin = t * 0.9 if spec.get("on", True) else 0.0
    c.drawCircle(cx + 180 * math.cos(spin), ty + 20 * math.sin(spin), 9, paint(rgb(INK)))
    bowl = skia.Path()
    bowl.moveTo(cx - 140, ty - 120)
    bowl.lineTo(cx + 140, ty - 120)
    bowl.lineTo(cx + 95, ty - 18)
    bowl.lineTo(cx - 95, ty - 18)
    bowl.close()
    c.drawPath(bowl, paint(rgb("#e9edf1")))
    c.drawPath(bowl, paint(rgb(INK), stroke=LINE))
    food = skia.Rect(cx - 132, ty - 150, cx + 132, ty - 112)
    c.drawOval(food, paint(rgb(_part("food", spec, _mix(FOOD, HOT, heat * 0.7)))))
    c.drawOval(food, paint(rgb(INK), stroke=3))
    if heat > 0.5:
        for k in range(3):
            age = (t * 0.7 + k / 3) % 1
            x = cx - 70 + 70 * k + 14 * math.sin(age * 9 + k)
            y = ty - 170 - 160 * age
            c.drawCircle(x, y, 16 + 14 * age,
                         paint(rgb("#ffffff", 0.35 * (1 - age) * (heat - 0.5) * 2)))
    _tags(c, spec, t, {
        "magnetron": (790, 650, 760, STAGE_TOP + 40),
        "food": (cx, ty - 135, SAFE_LEFT + 200, STAGE_TOP + 40),
        "turntable": (cx - 200, ty, SAFE_LEFT + 180, STAGE_BOTTOM - 20),
        "metal box": (900, 900, SAFE_RIGHT - 60, STAGE_BOTTOM - 20),
    })


def _molecules(c, t, spec, heat):
    field = spec.get("field", True)
    swing = math.sin(math.tau * 0.9 * t) if field else 0.0
    # The field arrow flips up and down; the real field flips billions of
    # times a second, far too fast to draw.
    ax = SAFE_LEFT + 60
    if field:
        tip = MID_Y - 200 * swing
        c.drawLine(ax, MID_Y, ax, tip, paint(rgb(ACCENT), stroke=12))
        d = -1 if swing > 0 else 1
        head = skia.Path()
        head.moveTo(ax - 26, tip - 30 * d)
        head.lineTo(ax + 26, tip - 30 * d)
        head.lineTo(ax, tip + 10 * d)
        head.close()
        c.drawPath(head, paint(rgb(ACCENT)))
    for i in range(3):
        for j in range(4):
            x, y = 290 + 220 * i, MID_Y - 270 + 180 * j
            lag = 0.05 * ((i * 7 + j * 3) % 5)
            turn = math.radians(70) * math.sin(math.tau * 0.9 * (t - lag)) if field else 0.0
            ang = -math.pi / 2 + turn + math.radians(((i * 37 + j * 23) % 40) - 20)
            _water(c, x, y, ang, heat)
    if _show("water molecule", spec):
        _tag(c, "water molecule", 290, MID_Y - 270, 470, STAGE_TOP + 20, ease(phase(t, 0.3, 0.5)))


def _depth(c, t, spec, heat):
    x0, y0, x1, y1 = 180, 640, 880, 1080
    cm = 70                      # one centimetre on this drawing's scale
    # The outer centimetre heats first; the heat then creeps in by conduction.
    reach = cm * (1 + 2.5 * clamp(heat, 0, 1))
    steps = 30
    depth = min(x1 - x0, y1 - y0) / 2
    for k in range(steps):
        d = depth * k / steps
        if d < cm:
            hot = 1.0
        else:
            hot = clamp(1 - (d - cm) / max(1.0, reach - cm + 1), 0, 1) * clamp(heat * 1.5, 0, 1)
        colour = _mix(FOOD, HOT, hot * clamp(heat * 2, 0, 1))
        _rrect(c, x0 + d, y0 + d, x1 - d, y1 - d, colour, r=max(6, 60 - d * 0.3), outline=k == 0)
    fade = ease(phase(t, 0.3, 0.5))
    if _show("outer 1 cm", spec):
        _tag(c, "outer 1 cm", x1 - cm / 2, y0 + 140, x1 - 140, STAGE_TOP + 40, fade)
    if _show("middle", spec):
        _tag(c, "middle", (x0 + x1) / 2, (y0 + y1) / 2, (x0 + x1) / 2 - 150, STAGE_BOTTOM - 40, fade)


def microwave(c, t, dur, spec, ctx):
    """A microwave oven. mode "oven": cut open from the front, the magnetron
    beside the cooking box sending waves in, food on a turntable. mode
    "molecules": water molecules twisting to follow the flipping field and
    warming. mode "depth": a slice through the food, heated in the outer
    centimetre first, the heat then spreading inward.

    spec: mode, heat_from, heat_to (0 cold to 1 steaming), on (oven: waves
    and turntable running), field (molecules: false for the oven off),
    labels, highlight, caption."""
    heat = heat_at(spec, t, dur)
    {"oven": _oven, "molecules": _molecules, "depth": _depth}[spec.get("mode", "oven")](c, t, spec, heat)
    _caption(c, spec, t)


# Pop-up toaster ----------------------------------------------------------------

BREAD = "#f1d9a6"
TOAST = "#7a4a1e"


def toast_state(spec, t, dur):
    """(how far the bread is down, 0 up to 1 down; how brown; element glow;
    strip bend) at time t of the beat."""
    stage = spec.get("stage", "toast")
    b0 = spec.get("brown_from", 0.0)
    b1 = spec.get("brown_to", b0)
    if stage == "load":
        down = ease(phase(t, 0.4, max(0.4, dur * 0.4)))
        return down, b0, down, 0.0
    if stage == "toast":
        u = ease(phase(t, 0.2, max(0.3, dur * 0.85)))
        return 1.0, lerp(b0, b1, u), 1.0, lerp(spec.get("bend_from", 0.0), spec.get("bend_to", 0.0), u)
    if stage == "pop":
        trip = toast_pop_time(spec, dur)
        if t < trip:
            return 1.0, b1, 1.0, lerp(0.85, 1.0, t / trip)
        u = ease_out(phase(t, trip, 0.35))
        cool = clamp((t - trip) / 2, 0, 1)
        return 1.0 - u, b1, max(0.0, 1.0 - (t - trip) * 2), 1.0 - 0.6 * cool
    return 0.0, b0, 0.0, 0.0


def toast_pop_time(spec, dur):
    return dur * 0.35 if spec.get("stage") == "pop" else None


def _zigzag(c, x, y0, y1, glow, width=30, turns=14):
    path = skia.Path()
    for k in range(turns * 2 + 1):
        y = y0 + (y1 - y0) * k / (turns * 2)
        xx = x + (width / 2 if k % 2 else -width / 2)
        path.moveTo(xx, y) if k == 0 else path.lineTo(xx, y)
    if glow > 0:
        c.drawPath(path, paint(rgb(HOT, 0.3 * glow), stroke=26))
    c.drawPath(path, paint(rgb(_mix("#55585e", "#ff8a2a", glow)), stroke=6))


def _bimetal(c, x0, y0, length, bend, thick, horizontal=False):
    """A strip of copper bonded to steel, fixed at (x0, y0). Copper expands
    more when heated, so it ends up on the outside of the curve: the strip
    bends toward the steel. bend is how far the free end moves."""
    k = 2 * bend / (length * length)       # curvature for that tip movement
    lines = {COPPER: [], "#aab3bd": []}
    n = 40
    for i in range(n + 1):
        s = length * i / n
        a = k * s
        px, py = ((1 - math.cos(a)) / k, math.sin(a) / k) if k > 1e-9 else (0.0, s)
        nx, ny = -math.cos(a), math.sin(a)       # toward the copper side
        if horizontal:
            px, py, nx, ny = py, px, ny, nx
        lines[COPPER].append((x0 + px + nx * thick / 4, y0 + py + ny * thick / 4))
        lines["#aab3bd"].append((x0 + px - nx * thick / 4, y0 + py - ny * thick / 4))
    for colour, pts in lines.items():
        path = skia.Path()
        for i, (x, y) in enumerate(pts):
            path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
        c.drawPath(path, paint(rgb(INK), stroke=thick / 2 + 6))
        c.drawPath(path, paint(rgb(colour), stroke=thick / 2))


def _strip_closeup(c, t, dur, spec):
    u = ease(phase(t, 0.3, max(0.3, dur * 0.7)))
    bend = lerp(spec.get("bend_from", 0.0), spec.get("bend_to", 1.0), u)
    x0, y0, length = 220, MID_Y - 120, 560
    _rrect(c, x0 - 70, y0 - 60, x0 + 10, y0 + 60, "#3b4250", r=8)
    _bimetal(c, x0, y0, length, bend * 300, 48, horizontal=True)
    for k in range(6):
        c.drawCircle(x0 + 60 + 90 * k, STAGE_BOTTOM - 90, 26, paint(rgb(HOT, 0.25 + 0.5 * bend)))
    _tags(c, spec, t, {
        "copper": (x0 + 120, y0 - 10, x0 + 40, STAGE_TOP + 40),
        "steel": (x0 + 160, y0 + 10, x0 + 380, STAGE_TOP + 40),
        "heat": (x0 + 330, STAGE_BOTTOM - 110, x0 + 520, STAGE_BOTTOM - 20),
    })


def toaster(c, t, dur, spec, ctx):
    """A pop-up toaster cut open from the side. mode "toaster": the lever
    lowers the bread between glowing nichrome elements, a bimetal strip by
    the toast bends as it heats, and at the end the toast pops up. mode
    "bimetal": the strip alone, close up, bending as it warms.

    spec: mode, stage ("load", "toast", "pop" or "idle"), brown_from,
    brown_to (0 bread to 1 dark toast), bend_from, bend_to (strip, 0 to 1),
    labels, highlight, caption."""
    if spec.get("mode", "toaster") == "bimetal":
        _strip_closeup(c, t, dur, spec)
        _caption(c, spec, t)
        return
    down, brown, glow, bend = toast_state(spec, t, dur)
    _rrect(c, 200, 720, 780, 1180, "#3c434c", r=40)
    _rrect(c, 230, 750, 750, 1150, "#1a2028", r=24, outline=False)
    _rrect(c, 425, 712, 555, 760, "#1a2028", r=6, outline=False)
    left, right = 395, 585
    for x in (left, right):
        _zigzag(c, x, 790, 1120, glow)
    top = lerp(560, 790, down)
    rect = skia.Rect(440, top, 540, top + 330)
    rr = skia.RRect.MakeRectXY(rect, 18, 18)
    c.drawRRect(rr, paint(rgb(_part("bread", spec, _mix(BREAD, TOAST, brown)))))
    c.drawRRect(rr, paint(rgb(_mix("#c9925a", "#4a2a10", brown)), stroke=10))
    c.drawRRect(rr, paint(rgb(INK), stroke=3))
    carriage_y = top + 300
    c.drawLine(470, carriage_y, 800, carriage_y, paint(rgb("#7c8693"), stroke=12))
    _rrect(c, 790, carriage_y - 28, 880, carriage_y + 28, _part("lever", spec, "#e9edf1"), r=14)
    # The spring runs from the carriage to the top of the case, stretched
    # while the bread is down.
    sx, turns = 690, 12
    sp = skia.Path()
    for k in range(turns * 2 + 1):
        y = 780 + (carriage_y - 12 - 780) * k / (turns * 2)
        x = sx + (16 if k % 2 else -16)
        sp.moveTo(x, y) if k == 0 else sp.lineTo(x, y)
    c.drawPath(sp, paint(rgb(_part("spring", spec, "#c7ccd2")), stroke=5))
    _bimetal(c, 630, 860, 200, bend * 50, 20)
    _tags(c, spec, t, {
        "lever": (835, carriage_y, SAFE_RIGHT - 60, carriage_y - 200 if carriage_y > 900 else carriage_y + 180),
        "heating element": (left, 900, SAFE_LEFT + 170, STAGE_TOP + 40),
        "bimetal strip": (640, 980, SAFE_RIGHT - 80, STAGE_TOP + 40),
        "spring": (sx, 820, sx + 120, 690),
        "bread": (490, top + 60, SAFE_LEFT + 150, top - 40),
    })
    _caption(c, spec, t)


SCENES = {f.__name__: f for f in (nozzle, seatbelt, spray_arm, wiper, lift_brake,
                                   float_valve, scotch_yoke, hammer_drill, anc,
                                   microwave, toaster)}


# Sounds -------------------------------------------------------------------

def _nozzle_sounds(spec, dur):
    # The valve snaps shut when fuel covers the sensing hole.
    at = nozzle_trip(spec, dur)
    return [(at, "clack")] if at else []


def _seatbelt_sounds(spec, dur):
    if spec.get("mode", "pull") == "pull":
        pitch = 1 / 18
        return count_events(lambda t: 0.6 * t / math.tau / pitch, dur, "tick")
    return [(dur * 0.45, "clack")]


def _wiper_sounds(spec, dur):
    # A soft whoosh as the blade passes the middle of each sweep.
    speed = spec.get("speed", 0.5)
    return count_events(lambda t: 2 * speed * t + 0.25, dur, "whoosh")


def _lift_sounds(spec, dur):
    return [(dur * 0.5, "thump")] if spec.get("mode") == "fall" else []


def _float_sounds(spec, dur):
    shut = count_events(lambda t: float_level(spec, t, dur) >= 0.97, dur, "clack")
    return shut[:1]


def _yoke_sounds(spec, dur):
    turns = spec.get("turns", 4)
    return count_events(lambda t: 2 * turns * t / dur, dur, "tick")


def _hammer_sounds(spec, dur):
    turns = spec.get("turns", 1)
    return count_events(lambda t: RIBS * turns * t / dur, dur, "thump")



def _toaster_sounds(spec, dur):
    # A clack as the lever latches down, and a clack and pop as the toast
    # jumps up.
    if spec.get("mode", "toaster") != "toaster":
        return []
    if spec.get("stage") == "load":
        return [(0.4 + max(0.4, dur * 0.4), "clack")]
    at = toast_pop_time(spec, dur)
    return [(at, "clack"), (at + 0.05, "pop")] if at else []

SOUNDS = {"nozzle": _nozzle_sounds, "seatbelt": _seatbelt_sounds,
          "wiper": _wiper_sounds, "lift_brake": _lift_sounds, "float_valve": _float_sounds,
          "scotch_yoke": _yoke_sounds, "hammer_drill": _hammer_sounds,
          "toaster": _toaster_sounds}
