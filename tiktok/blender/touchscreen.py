"""A phone touchscreen pulled apart into its layers: the cover glass, a
grid of fine see-through wires in two layers (drive lines one way, sense
lines the other) and the display underneath. The controller sends a signal
down each drive line in turn; where it crosses a sense line the two wires
form a tiny capacitor. A finger near a crossing draws away some of its
field, the signal the sense line picks up there drops, and that crossing
is the touch.

Touchscreen (Wikipedia): "In a mutual capacitive sensor array, the
"mutual" crossing of one electrical conductor with another electrical
conductor, but with no direct electrical contact, forms a capacitor".
"Any significant change in the strength of the signal sensed is used to
determine if a finger is present or not at an intersection. The
capacitance change at every intersection on the grid can be measured to
accurately determine one or more touch locations." "Each trace of an x/y
mutual capacitance array only has one function, it is either an input or
an output."

Settings (besides kit.py's common ones): action ("touch", the default: the
finger comes down on the glass while the drive lines are scanned, and the
crossing under it lights; "scan": the scan alone, no finger), explode
(true, the default, pulls the layers apart; false shows them stacked).
Labels: cover glass, drive lines, sense lines, display, finger, touch point.

z is up; drive lines run along x, sense lines along y.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ACTION = P.get("action", "touch")
GAP = 0.55 if P.get("explode", True) else 0.08
W, D = 3.0, 2.0                       # panel size in x and y
ROWS, COLS = 6, 9                     # drive lines, sense lines
Z_DISPLAY = 0.0
Z_SENSE = Z_DISPLAY + 0.15 + GAP
Z_DRIVE = Z_SENSE + GAP * 0.6
Z_GLASS = Z_DRIVE + GAP
ROW_Y = [kit.lerp(-D / 2 + 0.2, D / 2 - 0.2, k / (ROWS - 1)) for k in range(ROWS)]
COL_X = [kit.lerp(-W / 2 + 0.2, W / 2 - 0.2, k / (COLS - 1)) for k in range(COLS)]
TOUCH = (5, 2)                        # the sense line and drive line under the finger
DOWN = 0.35                           # share of the beat when the finger lands


def build():
    m = kit.MAT
    display = kit.box("display", -W / 2, W / 2, -D / 2, D / 2, Z_DISPLAY, Z_DISPLAY + 0.15)
    kit.finish(display, kit.pick("display", "dark"), 0.01)
    pixels = kit.box("pixels", -W / 2 + 0.08, W / 2 - 0.08, -D / 2 + 0.08, D / 2 - 0.08,
                     Z_DISPLAY + 0.15, Z_DISPLAY + 0.16)
    kit.finish(pixels, kit.looks.material("screen", (0.15, 0.4, 0.9), 0.0, 0.3, emit=1.2, role="cold"), 0)
    sense_mats, drive_mats = [], []
    for k, x in enumerate(COL_X):
        line = kit.box("sense lines", x - 0.03, x + 0.03, -D / 2, D / 2, Z_SENSE, Z_SENSE + 0.03)
        mat = kit.own("cold", f"sense {k}")
        kit.finish(line, kit.ACCENT if P.get("highlight") == "sense lines" else mat, 0)
        sense_mats.append(mat)
    for k, y in enumerate(ROW_Y):
        line = kit.box("drive lines", -W / 2, W / 2, y - 0.03, y + 0.03, Z_DRIVE, Z_DRIVE + 0.03)
        mat = kit.own("signal", f"drive {k}")
        kit.finish(line, kit.ACCENT if P.get("highlight") == "drive lines" else mat, 0)
        drive_mats.append(mat)
    glass = kit.box("cover glass", -W / 2, W / 2, -D / 2, D / 2, Z_GLASS, Z_GLASS + 0.08)
    kit.finish(glass, kit.ACCENT if P.get("highlight") == "cover glass" else m["glass"], 0.02)

    # The field at the touched crossing, arcing from the drive line to the sense line.
    cx, cy = COL_X[TOUCH[0]], ROW_Y[TOUCH[1]]
    arcs = []
    for k in range(5):
        a = (k - 2) * 0.05
        pts = [Vector((cx + a, cy, Z_DRIVE)), Vector((cx + a * 2, cy - 0.15, (Z_DRIVE + Z_SENSE) / 2)),
               Vector((cx + a, cy, Z_SENSE + 0.03))]
        arc = kit.tube("field", pts, 0.008, m["glow"])
        arcs.append((arc, pts))
    point_mat = kit.own("accent", "touch point")
    point = kit.sphere("touch point", 0.09, (cx, cy, Z_SENSE + 0.02), 24)
    kit.finish(point, point_mat, 0)

    finger = kit.empty("finger", (cx, cy, Z_GLASS + 0.08))
    skin = kit.looks.material("finger", (0.85, 0.62, 0.5), 0.0, 0.5, role="brass")
    shaft = kit.cylinder("finger", 0.32, 2.6, (cx + 0.55, cy - 0.9, Z_GLASS + 0.08 + 1.55))
    shaft.rotation_euler = (math.radians(-35), math.radians(20), 0)
    tip = kit.sphere("fingertip", 0.33, (cx, cy, Z_GLASS + 0.08 + 0.33), 32)
    tip.scale = (1, 1, 0.8)
    for ob in (shaft, tip):
        kit.finish(ob, skin, 0)
    kit.parent([shaft, tip], finger)
    return dict(sense=sense_mats, drive=drive_mats, arcs=arcs, point=point, point_mat=point_mat,
                finger=finger)


S = build()


def pose(u, t):
    touching = ACTION == "touch"
    land = kit.window(u, 0.05, DOWN) if touching else 0.0
    S["finger"].location.z = Z_GLASS + 0.08 + 2.2 * (1 - land)
    for ob in S["finger"].children:
        kit.show(ob, touching)
    # The controller drives one line at a time, round and round.
    active = int(t * 6) % ROWS
    for k, mat in enumerate(S["drive"]):
        kit.glow(mat, 1.0 if k == active else 0.12)
    on_touch = touching and land > 0.98
    for k, mat in enumerate(S["sense"]):
        # The touched sense line reads low while its drive line is active.
        low = on_touch and k == TOUCH[0] and active == TOUCH[1]
        kit.glow(mat, 0.15 if low else 0.6)
    for arc, pts in S["arcs"]:
        # Once the finger is there, the field bows up towards it.
        bow = Vector((0, 0, 0.35 * land))
        sp = arc.data.splines[0].points
        sp[1].co = (*(pts[1] + bow), 1)
        kit.show(arc, active == TOUCH[1] or not touching)
    found = on_touch and u > DOWN + 0.1
    kit.show(S["point"], found)
    kit.glow(S["point_mat"], 1.0)
    return ["tick"] if touching and kit.crossed(u, DOWN) else []


def anchors():
    cx, cy = COL_X[TOUCH[0]], ROW_Y[TOUCH[1]]
    return {
        "cover glass": Vector((-W / 2, -D / 2, Z_GLASS + 0.04)),
        "drive lines": Vector((-W / 2 + 0.1, ROW_Y[0], Z_DRIVE)),
        "sense lines": Vector((COL_X[1], -D / 2, Z_SENSE)),
        "display": Vector((-W / 2 + 0.3, -D / 2, Z_DISPLAY + 0.08)),
        "finger": Vector((cx + 0.8, cy - 1.0, Z_GLASS + 1.6)),
        "touch point": Vector((cx, cy, Z_SENSE)),
    }


OFFSETS = {"cover glass": (-60, -180), "drive lines": (-120, -170), "sense lines": (-160, 150),
           "display": (-40, 240), "finger": (60, -200), "touch point": (220, 200)}

kit.run(pose, anchors, target=(0.0, 0, Z_DRIVE * 0.8), floor_z=-0.6, offsets=OFFSETS, zoom=0.66,
        lift=16, side=(0.3, -1.0, 0.0))
