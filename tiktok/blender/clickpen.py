"""A click pen cut open along its length: pressing the button pushes the
cam and the ink cartridge down against the spring and turns the cam on a
step; letting go, the spring pushes them back up, and the cam either comes
to rest against the ends of the ribs inside the barrel (the tip stays out)
or slides up between them (the tip goes back in). Each press swaps one
state for the other.

Retractable pen (Wikipedia): "A click pen comprises the frame, a thruster,
two cams, a guide pin, a spring, an ink cartridge". "The cams provide a
bistable system where in one position the ink cartridge is retracted and in
the other it is extended. When the button at the end of the pen is pressed,
the system moves from one position to the other." The model's button is the
thruster, and its toothed end and the turning part are the two cams; the
ribs inside the barrel guide them.

Settings (besides kit.py's common ones): clicks (presses in the beat,
default 2), start ("retracted", the default, or "extended").
Labels: button, cam, barrel ribs, spring, ink cartridge, tip.

The pen is built standing on its tip with z up, then laid along x.
"""
import math
import os
import sys

from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
CLICKS = max(1, int(P.get("clicks", 2)))
START_OUT = P.get("start", "retracted") == "extended"

# Where the ball tip sits (pen z) in each state; every moving part is placed
# from it. The cam's top is 5.1 above the tip, so it meets the rib ends
# (RIB_LOW) with the tip out and rises between the ribs with it in.
TIP_OUT, TIP_IN, TIP_PRESSED = -0.3, 0.35, -0.5
CAM_TOP = 5.1
RIB_LOW, RIB_HIGH = TIP_OUT + CAM_TOP, 5.8
THRUSTER = 1.4                  # the button's length
SPRING_SEAT, COLLAR = 0.5, 1.8  # the spring's ends: barrel shoulder, cartridge collar
SPRING_REST = TIP_IN + COLLAR - SPRING_SEAT
STEP = math.pi / 4              # the cam's turn per press
RIBS = (0.0, math.pi / 2, math.pi)  # the ribs left in the back half after the cut

ROOT = Matrix.Translation((-3.3, 0.0, 0.6)) @ Matrix.Rotation(math.pi / 2, 4, "Y")


def build():
    m = kit.MAT
    root = kit.empty("pen")
    barrel = kit.cylinder("barrel", 0.5, 5.1, (0, 0, 0.9 + 5.1 / 2))
    kit.cut(barrel, kit.cylinder("bore", 0.42, 6, (0, 0, 3.5)))
    nose = kit.cylinder("nose", 0.16, 0.9, (0, 0, 0.45), radius2=0.5)
    kit.cut(nose, kit.cylinder("nose bore", 0.08, 0.92, (0, 0, 0.45), radius2=0.42))
    shell = kit.looks.material("barrel", (0.12, 0.3, 0.75), 0.0, 0.35, role="plastic")
    for ob in (barrel, nose):
        kit.cut_front(ob)
        kit.finish(ob, shell, 0)
    ribs = []
    for k, a in enumerate(RIBS):
        rib = kit.box(f"rib {k}", 0.31, 0.43, -0.07, 0.07, RIB_LOW, RIB_HIGH)
        rib.rotation_euler.z = a
        kit.finish(rib, kit.pick("barrel ribs", "plastic"), 0.01)
        ribs.append(rib)

    cartridge = kit.empty("cartridge")
    ball = kit.sphere("ball", 0.06, (0, 0, 0.0))
    kit.finish(ball, kit.pick("tip", "steel"), 0)
    point = kit.cylinder("point", 0.05, 0.35, (0, 0, 0.175), radius2=0.1)
    kit.finish(point, kit.pick("tip", "brass"), 0)
    ink = kit.looks.material("ink", (0.1, 0.2, 0.75), 0.0, 0.35, role="cold")
    refill = kit.cylinder("refill", 0.1, CAM_TOP - 0.6 - 0.35, (0, 0, (0.35 + CAM_TOP - 0.6) / 2))
    kit.finish(refill, kit.ACCENT if P.get("highlight") == "ink cartridge" else ink, 0)
    collar = kit.cylinder("collar", 0.22, 0.08, (0, 0, COLLAR))
    kit.finish(collar, m["dark"], 0.01)
    kit.parent([ball, point, refill, collar], cartridge)

    cam = kit.empty("cam")
    hub = kit.cylinder("cam hub", 0.27, 0.6, (0, 0, CAM_TOP - 0.3), verts=32)
    kit.finish(hub, kit.pick("cam", "plastic"), 0.01)
    lugs = []
    for k in range(4):
        lug = kit.box(f"cam lug {k}", 0.2, 0.4, -0.07, 0.07, CAM_TOP - 0.6, CAM_TOP)
        lug.rotation_euler.z = k * math.pi / 2
        kit.finish(lug, kit.pick("cam", "brass"), 0.01)
        lugs.append(lug)
    kit.parent([hub] + lugs, cam)

    thruster = kit.empty("thruster")
    stem = kit.cylinder("button", 0.26, THRUSTER - 0.15, (0, 0, 0.15 + (THRUSTER - 0.15) / 2), verts=32)
    kit.finish(stem, kit.pick("button", "dark"), 0.02)
    teeth = []
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        tooth = kit.cylinder(f"tooth {k}", 0.0, 0.15, (0.18 * math.cos(a), 0.18 * math.sin(a), 0.075),
                             verts=12, radius2=0.08)
        kit.finish(tooth, kit.pick("button", "dark"), 0)
        teeth.append(tooth)
    kit.parent([stem] + teeth, thruster)

    spring = kit.coil("spring", 0.2, 9, SPRING_REST / 9, 0.025, kit.pick("spring", "steel"))
    kit.parent([barrel, nose, spring, cartridge, cam, thruster] + ribs, root)
    root.matrix_world = ROOT
    return dict(cartridge=cartridge, cam=cam, thruster=thruster, spring=spring)


S = build()


def state(u):
    """Tip height and cam turn at share u: each press runs over its share of
    the beat, down while the cam turns, then back up to the other state."""
    n = min(CLICKS - 1, int(u * CLICKS))
    p = u * CLICKS - n
    out = START_OUT != (n % 2 == 1)  # the state this press starts from
    rest = TIP_OUT if out else TIP_IN
    after = TIP_IN if out else TIP_OUT
    down = kit.window(p, 0.1, 0.4)
    up = kit.window(p, 0.5, 0.85)
    tip = kit.lerp(kit.lerp(rest, TIP_PRESSED, down), after, up)
    turned = n + kit.window(p, 0.28, 0.4)
    return tip, turned, kit.lerp(rest + CAM_TOP, TIP_PRESSED + CAM_TOP, down) * (1 - up) + (after + CAM_TOP) * up


def pose(u, t):
    tip, turned, cam_top = state(u)
    # A cam that starts out under the ribs sits with its lugs at 0; in the
    # channels between them, a step round.
    angle = (0 if START_OUT else STEP) + STEP * turned
    S["cartridge"].location.z = tip
    S["cam"].location.z = tip
    S["cam"].rotation_euler.z = angle
    S["thruster"].location.z = cam_top
    S["spring"].location.z = SPRING_SEAT
    S["spring"].scale.z = (tip + COLLAR - SPRING_SEAT) / SPRING_REST
    S["now"] = (tip, angle, cam_top)
    return ["clack"] if any(kit.crossed(u, (k + 0.4) / CLICKS) for k in range(CLICKS)) else []


def world(x, y, z):
    return ROOT @ Vector((x, y, z))


def anchors():
    tip, a, cam_top = S["now"]
    return {
        "button": world(0, -0.26, cam_top + THRUSTER - 0.3),
        "cam": world(0.4 * math.cos(a), 0.4 * math.sin(a) - 0.1, tip + CAM_TOP - 0.3),
        "barrel ribs": world(0.0, 0.37, RIB_HIGH - 0.3),
        "spring": world(0, -0.2, SPRING_SEAT + (tip + COLLAR - SPRING_SEAT) / 2),
        "ink cartridge": world(0, -0.1, tip + 3.0),
        "tip": world(0, 0, tip),
    }


OFFSETS = {"button": (60, -230), "cam": (-60, 230), "barrel ribs": (-80, -260), "spring": (120, 230),
           "ink cartridge": (-120, -230), "tip": (-20, 220)}

kit.run(pose, anchors, target=(0.3, 0, 1.0), floor_z=0.0, offsets=OFFSETS, zoom=1.2,
        side=(0.15, -1.0, 0.0))
