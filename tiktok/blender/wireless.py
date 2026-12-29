"""A phone on a wireless charging pad, both see-through: the pad's coil
carries an alternating current, its changing magnetic field passes through
the coil in the back of the phone, and that field drives a current round
the phone's coil, which charges the battery.

Inductive charging (Wikipedia): "The primary coil in the charger induces a
current in the secondary coil in the device being charged." "alternating
current passes through an induction coil, generating a fluctuating
magnetic field, which creates an induced alternating electric current in a
nearby secondary coil." "The alternating current can be rectified to a
direct current which charges a battery". Qi pads use flat coils;
"Misalignment of more than 3 cm (1.2 in) can severely lower power
transfer", which the off-centre setting shows.

The real field flips over a hundred thousand times a second; the model
flips it about once a second.

Settings (besides kit.py's common ones): on (pad powered, default true),
place ("on", the default: the phone lies centred; "drop": it is lowered
onto the pad during the beat and starts charging as it lands; "off-centre":
it lies shifted, and only a little of the field reaches its coil).
Labels: pad coil, phone coil, magnetic field, battery.

z is up; the phone's length runs along x.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ON = P.get("on", True)
PLACE = P.get("place", "on")
FLIP = 1.0
PAD_TOP = 0.35
PHONE_Z = PAD_TOP + 0.02        # the phone's underside when it lies on the pad
SHIFT = 1.4 if PLACE == "off-centre" else 0.0
DROP = 1.2                      # how high the phone starts when it is lowered


def loop(cx, a, b, n=36):
    return [Vector((cx + a * math.cos(math.tau * k / n), 0.0, PAD_TOP - 0.12 + b * math.sin(math.tau * k / n)))
            for k in range(n)]


LOOPS = [loop(side * 0.55, a, b) for side in (-1, 1) for a, b in ((0.3, 0.42), (0.5, 0.62))]


def build():
    m = kit.MAT
    pad = kit.cylinder("pad", 1.6, PAD_TOP, (0, 0, PAD_TOP / 2), radius2=1.45)
    kit.finish(pad, kit.looks.material("pad", (0.08, 0.08, 0.09), 0.0, 0.4, role="black", alpha=0.45), 0.03)
    pad_coil = kit.coil("pad coil", 1.0, 8, 0, 0.035, kit.pick("pad coil", "copper"),
                        (0, 0, PAD_TOP - 0.12), flat=True)
    ferrite = kit.cylinder("ferrite", 1.1, 0.05, (0, 0, PAD_TOP - 0.2))
    kit.finish(ferrite, m["dark"], 0)

    phone = kit.empty("phone", (SHIFT, 0, 0))
    body = kit.box("phone body", -1.9, 1.9, -0.9, 0.9, 0.0, 0.2)
    body_mat = kit.looks.material("phone body", (0.2, 0.22, 0.26), 0.3, 0.3, role="glass", alpha=0.3)
    kit.finish(body, body_mat, 0.06)
    phone_coil = kit.coil("phone coil", 0.85, 7, 0, 0.03, kit.pick("phone coil", "copper"), (0, 0, 0.05),
                          flat=True)
    battery = kit.box("battery", 0.55, 1.75, -0.65, 0.65, 0.07, 0.17)
    kit.finish(battery, kit.pick("battery", "dark"), 0.01)
    fill_mat = kit.own("signal", "charge")
    fill = kit.box("charge", 0.6, 1.7, -0.6, 0.6, 0.075, 0.18)
    kit.finish(fill, fill_mat, 0)
    wire = kit.tube("lead", [(0.85, 0, 0.05), (0.85, 0.5, 0.1), (0.6, 0.5, 0.12)], 0.02, m["copper"])
    kit.parent([body, phone_coil, battery, fill, wire], phone)

    field_mat = kit.looks.material("field", (0.35, 0.6, 1.0), 0.0, 0.4, emit=2.0, role="cold", alpha=0.5)
    field = [kit.tube("magnetic field", pts, 0.012, field_mat, closed=True) for pts in LOOPS]
    for ob in field:
        kit.looks.finish(ob, 0)
    arrows = [kit.Flow("field arrow", pts, 4, 0.045, ("cold",)) for pts in LOOPS]
    ring = [Vector((0.6 * math.cos(math.tau * k / 30), 0.6 * math.sin(math.tau * k / 30), 0.05))
            for k in range(30)]
    current = kit.Flow("current", ring, 10, 0.04, ("glow",))
    return dict(phone=phone, fill=fill, field=field, field_mat=field_mat, arrows=arrows,
                current=current, ring=ring)


S = build()


def pose(u, t):
    lowered = 1.0
    if PLACE == "drop":
        lowered = kit.window(u, 0.05, 0.45)
    S["phone"].location = (SHIFT, 0, PHONE_Z + DROP * (1 - lowered))
    coupled = ON and lowered > 0.98
    # How much of the pad's field links the phone's coil: all of it centred,
    # little when the coils are far apart.
    share = 0.0 if not coupled else (0.2 if PLACE == "off-centre" else 1.0)

    swing = (1 - math.cos(math.pi * t / FLIP)) / 2
    strength = abs(math.sin(math.pi * t / FLIP))
    kit.glow(S["field_mat"], 0.25 + 0.75 * strength if ON else 0.0)
    for ob in S["field"]:
        kit.show(ob, ON)
    for f in S["arrows"]:
        f.move(swing * 0.25, 1.0, lambda s: "cold", 1.0 if ON else 0.0)
    # The induced current runs round the phone's coil, back and forth with the field.
    origin = Vector(S["phone"].location)
    S["current"].path = [origin + p for p in S["ring"]]
    S["current"].move(swing * 0.35, 1.0, lambda s: "glow", share)
    # The battery fills while energy arrives.
    start = 0.5 if PLACE == "drop" else 0.05
    level = 0.15 + 0.8 * share * kit.window(u, start, 1.0)
    # The charge bar grows from the battery's -x end (x = 0.6); a box scales
    # about the origin, so it moves back by the share it shrinks.
    S["fill"].scale = (level, 1, 1)
    S["fill"].location.x = 0.6 * (1 - level)
    return ["clack"] if PLACE == "drop" and kit.crossed(u, 0.45) else []


def anchors():
    ph = Vector(S["phone"].location)
    return {
        "pad coil": Vector((-0.95, 0, PAD_TOP - 0.12)),
        "phone coil": ph + Vector((-0.8, 0, 0.05)),
        "magnetic field": LOOPS[1][9],
        "battery": ph + Vector((1.2, -0.6, 0.17)),
    }


OFFSETS = {"pad coil": (-60, 250), "phone coil": (-200, -100), "magnetic field": (-260, 100),
           "battery": (60, -240)}

kit.run(pose, anchors, target=(0.0, 0, 0.6), floor_z=0.0, offsets=OFFSETS, zoom=0.62, lift=18,
        side=(0.2, -1.0, 0.0))
