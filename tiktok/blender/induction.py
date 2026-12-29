"""An induction hob cut in half: a flat copper coil under the glass top
carries an alternating current, its magnetic field loops up through the
pan's base, and the field stirs eddy currents in the metal that heat the
pan itself while the glass between stays cooler.

Induction cooking (Wikipedia): "Below each cooking position there is a coil
of copper wire with an alternating electric current passing through it.
The resulting oscillating magnetic field induces an electrical current in
the metal bottom of the cookware, which produces heat by flowing through
resistance." "The magnetic field passes through the bottom of the pot A,
inducing eddy currents within it." "Typically, cookware must contain a
ferromagnetic metal such as cast iron or some stainless steels."

The real field flips tens of thousands of times a second; the model flips
it about once a second so the reversal can be seen.

Settings (besides kit.py's common ones): on (current flowing, default
true), pan ("steel", the default, heats up; "none" shows the field alone).
Labels: coil, glass top, magnetic field, pan, eddy currents.

z is up; the front half (y < 0) is cut away, pan and field lines included.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ON = P.get("on", True)
PAN = P.get("pan", "steel")
COIL_Z = 0.75
GLASS = (0.95, 1.07)
PAN_Z = 1.08               # underside of the pan
PAN_R = 1.75
FLIP = 1.0                 # seconds per half cycle of the slowed field


def field_loop(cx, a, b, n=40, y=0.06):
    """A field line: an ellipse round the coil's turns on one side, up
    through the pan base and back down under the coil."""
    return [Vector((cx + a * math.cos(math.tau * k / n), y, COIL_Z + 0.15 + b * math.sin(math.tau * k / n)))
            for k in range(n)]


LOOPS = [field_loop(side * 0.85, a, b) for side in (-1, 1)
         for a, b in ((0.35, 0.5), (0.6, 0.72), (0.85, 0.95))]


def build():
    m = kit.MAT
    case = kit.box("hob", -2.3, 2.3, -1.5, 1.5, 0.0, GLASS[0])
    kit.cut(case, kit.box("inside", -2.2, 2.2, -1.4, 1.4, 0.1, GLASS[0] + 0.1))
    kit.cut_front(case)
    kit.finish(case, m["dark"], 0.02)
    glass_mat = kit.looks.material("glass top", (0.03, 0.03, 0.04), 0.0, 0.08, role="black", alpha=0.55)
    glass = kit.box("glass top", -2.3, 2.3, 0.0, 1.5, *GLASS)
    kit.finish(glass, kit.ACCENT if P.get("highlight") == "glass top" else glass_mat, 0.01)

    coil = kit.coil("coil", 1.45, 9, 0, 0.045, kit.pick("coil", "copper"), (0, 0, COIL_Z), flat=True)
    for k in range(6):
        a = math.tau * k / 6 + 0.3
        bar = kit.box("ferrite", 0.35, 1.5, -0.08, 0.08, COIL_Z - 0.16, COIL_Z - 0.07)
        bar.rotation_euler = (0, 0, a)
        kit.finish(bar, m["black"], 0.01)

    pan_mat = kit.own("steel", "pan")
    heat_mat = kit.own("hot", "pan heat")
    if PAN != "none":
        pan = kit.cylinder("pan", PAN_R, 0.9, (0, 0, PAN_Z + 0.45))
        kit.cut(pan, kit.cylinder("hollow", PAN_R - 0.07, 0.9, (0, 0, PAN_Z + 0.45 + 0.1)))
        kit.cut_front(pan)
        kit.finish(pan, kit.ACCENT if P.get("highlight") == "pan" else pan_mat, 0.02)
        # The base glows as the eddy currents heat it.
        base = kit.cylinder("pan base", PAN_R - 0.07, 0.1, (0, 0, PAN_Z + 0.05))
        kit.cut_front(base)
        kit.finish(base, heat_mat, 0)
        handle = kit.tube("handle", [(PAN_R, 0.2, PAN_Z + 0.7), (PAN_R + 1.2, 0.2, PAN_Z + 0.85)], 0.09,
                          m["black"])
        kit.looks.finish(handle, 0)

    field_mat = kit.looks.material("field", (0.35, 0.6, 1.0), 0.0, 0.4, emit=2.0, role="cold", alpha=0.5)
    field = [kit.tube("magnetic field", pts, 0.015, field_mat, closed=True) for pts in LOOPS]
    for ob in field:
        kit.looks.finish(ob, 0)
    arrows = [kit.Flow("field arrow", pts, 4, 0.05, ("cold",)) for pts in LOOPS]
    rings = [[Vector((r * math.cos(math.tau * k / 36), r * math.sin(math.tau * k / 36), PAN_Z + 0.1))
              for k in range(36)] for r in (0.5, 0.95, 1.35)]
    eddies = [kit.Flow("eddy currents", pts, 10, 0.045, ("glow",)) for pts in rings]
    return dict(field=field, field_mat=field_mat, arrows=arrows, eddies=eddies, heat_mat=heat_mat)


S = build()


def pose(u, t):
    # The current, and so the field, swings back and forth: direction is the
    # sign of the cycle, strength how far through it.
    phase = math.sin(math.pi * t / FLIP)
    strength = abs(phase) if ON else 0.0
    kit.glow(S["field_mat"], 0.25 + 0.75 * strength if ON else 0.0)
    for ob in S["field"]:
        kit.show(ob, ON)
    # Arrows ride the field lines, turning back each time the field flips.
    travel = (1 - math.cos(math.pi * t / FLIP)) / 2 * 0.25
    for f in S["arrows"]:
        f.move(travel, 1.0, lambda s: "cold", 1.0 if ON else 0.0)
    heating = ON and PAN == "steel"
    swirl = (1 - math.cos(math.pi * t / FLIP)) / 2 * 0.3
    for f in S["eddies"]:
        f.move(swirl, 1.0, lambda s: "glow", 1.0 if heating else 0.0)
    kit.glow(S["heat_mat"], kit.window(u, 0.05, 0.9) if heating else 0.0)
    return []


def anchors():
    return {
        "coil": Vector((1.1, 0, COIL_Z)),
        "glass top": Vector((-1.9, 0.0, GLASS[1])),
        "magnetic field": LOOPS[2][10],
        "pan": Vector((-PAN_R, 0, PAN_Z + 0.75)),
        "eddy currents": Vector((-0.95, 0, PAN_Z + 0.1)),
    }


OFFSETS = {"coil": (120, 230), "glass top": (-60, 220), "magnetic field": (-20, -300),
           "pan": (-140, -120), "eddy currents": (160, -300)}

kit.run(pose, anchors, target=(0.0, 0, 1.2), floor_z=-0.01, offsets=OFFSETS, zoom=0.8,
        side=(0.0, -1.0, 0.0))
