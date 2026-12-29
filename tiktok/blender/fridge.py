"""A fridge cut in half from front to back, with its refrigerant loop: the
compressor squeezes the gas hot, the condenser coils on the back give that
heat to the room and the refrigerant turns liquid, the expansion valve
drops its pressure so it flashes cold, and in the evaporator inside it
boils, taking heat from the food, before returning to the compressor.

Vapor-compression refrigeration (Wikipedia): "All such systems have four
components: a compressor, a condenser, a thermal expansion valve (also
called a throttle valve), and an evaporator." In the condenser "heat is
transferred from the circulating refrigerant to an external medium";
after the valve's "abrupt reduction in pressure" the mixture is "colder
than the temperature of the enclosed space to be refrigerated"; in the
evaporator the warmer air heats it, "causing evaporation", and the vapour
"is routed back into the compressor".

Settings (besides kit.py's common ones): flow (true to run the
refrigerant, default true), heat (true to show heat leaving the food for
the evaporator and leaving the condenser for the room, default true).
Labels: compressor, condenser, expansion valve, evaporator, refrigerant.

x runs from the back (-x) to the door (+x), z is up, and the half nearer
the camera (y < 0) is cut away.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
BACK, FRONT = -1.2, 1.2
FLOOR, ROOF = 0.3, 6.0
WALL = 0.22
SHELF_Z = (1.9, 3.2)
FREEZER = 4.3          # the freezer floor

COND_X = (-1.95, -1.5)   # the condenser grid behind the back wall
EVAP_X = (-0.9, -0.45)   # the evaporator against the inside of the back wall


def serpentine(x0, x1, z0, z1, runs, y=0.12):
    """A pipe snaking from z0 to z1 in horizontal runs between x0 and x1."""
    pts = []
    for k in range(runs + 1):
        z = kit.lerp(z0, z1, k / runs)
        a, b = (x0, x1) if k % 2 == 0 else (x1, x0)
        pts += [Vector((a, y, z)), Vector((b, y, z))]
    return pts


COMP = Vector((-0.75, 0.12, 0.75))
CONDENSER = serpentine(*COND_X, 5.4, 1.3, 9)
EVAPORATOR = serpentine(*EVAP_X, 4.55, 5.6, 6)
VALVE = [Vector((-1.5, 0.12, 1.05)), Vector((-1.05, 0.12, 1.05))]
CAPILLARY = [Vector((-1.05, 0.12, 4.55))]
SUCTION = [Vector((-0.45, 0.12, 5.75)), Vector((-1.1, 0.12, 5.75)), Vector((-1.1, 0.12, 4.0)),
           Vector((-0.95, 0.12, 1.0))]
# One loop: compressor out, up to the condenser top, down through it, into
# the valve and the thin capillary, up to the evaporator, round it, and back
# down the suction line.
HOT_START = [COMP + Vector((-0.2, 0, 0.3)), Vector((-1.25, 0.12, 1.3)), Vector((-1.25, 0.12, 5.55)),
             Vector((COND_X[0], 0.12, 5.55))]
LOOP = HOT_START + CONDENSER + VALVE + CAPILLARY + EVAPORATOR + SUCTION + [COMP]
_SH = kit.shares(LOOP)
COND_END = _SH[len(HOT_START) + len(CONDENSER)]          # leaves the condenser
VALVE_END = _SH[len(HOT_START) + len(CONDENSER) + 1]      # through the valve
EVAP_END = _SH[len(HOT_START) + len(CONDENSER) + 3 + len(EVAPORATOR)]


def role(s):
    """Hot from the compressor to the valve, cold from the valve until the
    evaporator has boiled it, then cool gas back to the compressor."""
    if s < VALVE_END:
        return "hot"
    if s < EVAP_END:
        return "cold"
    return "steel"


def build():
    m = kit.MAT
    cab = kit.box("cabinet", BACK, FRONT, -0.9, 0.9, FLOOR, ROOF)
    kit.cut(cab, kit.box("inside", BACK + WALL, FRONT - WALL, -0.9 + WALL, 0.9 - WALL,
                         FLOOR + WALL + 0.8, ROOF - WALL))
    kit.cut_front(cab)
    kit.finish(cab, kit.pick("cabinet", "plastic"), 0.04)
    # The machine compartment under the back of the cabinet, where the
    # compressor sits.
    kit.cut(cab, kit.box("bay", BACK - 0.1, -0.2, -1, 1, FLOOR - 0.1, FLOOR + 1.0))
    for z in SHELF_Z:
        shelf = kit.box("shelf", BACK + WALL, FRONT - WALL, 0, 0.88, z, z + 0.05)
        kit.finish(shelf, m["glass"], 0)
    freezer = kit.box("freezer floor", BACK + WALL, FRONT - WALL, 0, 0.88, FREEZER, FREEZER + 0.12)
    kit.finish(freezer, m["plastic"], 0.01)
    food = [kit.box("food", 0.0, 0.7, 0.1, 0.6, SHELF_Z[0] + 0.05, SHELF_Z[0] + 0.6),
            kit.cylinder("bottle", 0.18, 0.9, (-0.3, 0.4, SHELF_Z[1] + 0.5)),
            kit.cylinder("jar", 0.28, 0.5, (0.45, 0.4, SHELF_Z[1] + 0.3))]
    for ob in food:
        kit.finish(ob, m["copper"], 0.02)

    comp = kit.sphere("compressor", 0.42, COMP, 48)
    comp.scale = (1.0, 1.0, 0.85)
    kit.finish(comp, kit.pick("compressor", "dark"), 0)
    pipe = m["copper"]
    pieces = [("condenser", HOT_START[-1:] + CONDENSER, 0.05),
              ("evaporator", EVAPORATOR, 0.05),
              ("expansion valve", VALVE + CAPILLARY + [EVAPORATOR[0]], 0.025),
              ("discharge", [COMP] + HOT_START, 0.05),
              ("suction", [EVAPORATOR[-1]] + SUCTION + [COMP], 0.05)]
    for name, pts, r in pieces:
        ob = kit.tube(name, pts, r, kit.ACCENT if P.get("highlight") == name else pipe)
        kit.looks.finish(ob, 0)
    valve = kit.cylinder("valve body", 0.09, 0.3, (VALVE[0] + VALVE[1]) / 2, axis="x", verts=24)
    kit.finish(valve, kit.pick("expansion valve", "brass"), 0.01)

    refrigerant = kit.Flow("refrigerant", LOOP, 70, 0.075, ("hot", "cold", "steel"))
    # Heat: from the food to the evaporator, and from the condenser to the room.
    heat_in = [kit.swarm("heat in", 1, 0.06, m["hot"])[0] for _ in range(10)]
    heat_out = [kit.swarm("heat out", 1, 0.06, m["hot"])[0] for _ in range(14)]
    return refrigerant, heat_in, heat_out


REFRIGERANT, HEAT_IN, HEAT_OUT = build()


def pose(u, t):
    flowing = P.get("flow", True)
    REFRIGERANT.move(t if flowing else 0.0, 0.05, role, 1.0)
    heat = P.get("heat", True) and flowing
    for i, h in enumerate(HEAT_IN):
        s = (t * 0.4 + i / len(HEAT_IN)) % 1.0
        start = Vector((0.3 + 0.08 * math.sin(i * 1.7), 0.35, SHELF_Z[1] + 0.3 + 0.12 * (i % 3)))
        end = Vector((EVAP_X[1] + 0.1, 0.35, 5.0 + 0.1 * (i % 4)))
        h.location = start.lerp(end, s)
        kit.show(h, heat)
    for i, h in enumerate(HEAT_OUT):
        s = (t * 0.45 + i / len(HEAT_OUT)) % 1.0
        z = 1.6 + 3.6 * ((i * 0.37) % 1.0)
        h.location = (COND_X[0] - 0.15 - 1.2 * s, 0.25, z + 0.6 * s)
        kit.show(h, heat)
    return ["tick"] if flowing and kit.crossed(u, 0.0) else []


def anchors():
    return {
        "compressor": COMP,
        "condenser": Vector((COND_X[0], 0.12, 3.6)),
        "expansion valve": (VALVE[0] + VALVE[1]) / 2,
        "evaporator": Vector((EVAP_X[1], 0.12, 5.1)),
        "refrigerant": CAPILLARY[0].lerp(VALVE[1], 0.5),
    }


OFFSETS = {"compressor": (240, 150), "condenser": (-140, -230), "expansion valve": (-230, 170),
           "evaporator": (230, -160), "refrigerant": (260, 0)}

kit.run(pose, anchors, target=(-0.35, 0, 3.0), floor_z=0.0, offsets=OFFSETS,
        side=(0.35, -1.0, 0.0), zoom=0.88)
