"""A split air conditioner with its covers off: the indoor unit high on the
wall, the outdoor unit on the ground outside, and the refrigerant pipes
through the wall between them. The refrigerant takes the room's heat in
the indoor evaporator and gives it up outside in the condenser, so the air
the fan blows back into the room is cooler.

Air conditioning (Wikipedia): "Most air conditioners use vapor-compression
refrigeration, in which a refrigerant changes between gas and liquid to
carry heat out of a space." Split systems "consist of two heat exchangers,
an outside unit (the condenser) from which heat is rejected to the
environment and an internal heat exchanger (the evaporator, or Fan Coil
Unit, FCU) with the piped refrigerant being circulated between the two."
The loop itself is the one in fridge.py: compressor, condenser, expansion
valve, evaporator (Vapor-compression refrigeration).

Settings (besides kit.py's common ones): flow (run the refrigerant,
default true), air (show warm room air going in and cool air coming out
indoors, and hot air blown out outdoors, default true).
Labels: indoor unit, outdoor unit, evaporator, condenser, compressor,
expansion valve, fan, refrigerant.

x runs from the room (-x) through the wall (x = 0) to outdoors (+x); z is
up; the units' front covers (y < 0) are cut away.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
WALL = (-0.15, 0.15)
IN_X, IN_Z = (-2.7, -0.35), (4.0, 5.0)       # indoor unit box
OUT_X, OUT_Z = (0.35, 2.75), (0.3, 2.3)       # outdoor unit box
Y = 0.2                                       # depth the pipes run at


def serpentine(x0, x1, z0, z1, runs):
    pts = []
    for k in range(runs + 1):
        z = kit.lerp(z0, z1, k / runs)
        a, b = (x0, x1) if k % 2 == 0 else (x1, x0)
        pts += [Vector((a, Y, z)), Vector((b, Y, z))]
    return pts


COMP = Vector((2.2, Y, 0.85))
CONDENSER = serpentine(0.6, 1.45, 2.05, 0.75, 7)            # outdoor, top to bottom
VALVE = [Vector((0.6, Y, 0.55)), Vector((0.25, Y, 0.55))]
LIQUID = [Vector((0.0, Y, 0.55)), Vector((0.0, Y, 3.7)), Vector((-0.5, Y, 3.7))]
EVAPORATOR = serpentine(-0.55, -2.5, 4.4, 4.85, 3)          # indoor
SUCTION = [Vector((-0.4, Y + 0.15, 4.85)), Vector((0.1, Y + 0.15, 4.85)),
           Vector((0.1, Y + 0.15, 0.45)), Vector((1.82, Y + 0.15, 0.45)), Vector((1.82, Y, 0.65))]
DISCHARGE = [COMP + Vector((0, 0, 0.45)), Vector((2.2, Y, 2.2)), Vector((0.6, Y, 2.2))]
LOOP = [COMP] + DISCHARGE + CONDENSER + VALVE + LIQUID + EVAPORATOR + SUCTION
_SH = kit.shares(LOOP)
VALVE_END = _SH[1 + len(DISCHARGE) + len(CONDENSER) + 1]
EVAP_END = _SH[1 + len(DISCHARGE) + len(CONDENSER) + 2 + len(LIQUID) + len(EVAPORATOR) - 1]
FAN_IN = Vector((-1.5, Y + 0.1, 4.17))
# The outdoor fan sits in front of the coil and compressor, blowing at the camera.
FAN_OUT = Vector((1.75, -0.3, 1.55))


def role(s):
    if s < VALVE_END:
        return "hot"
    if s < EVAP_END:
        return "cold"
    return "steel"


def unit(name, x, z, mat):
    ob = kit.box(name, x[0], x[1], -0.5, 0.6, z[0], z[1])
    kit.cut(ob, kit.box("inside", x[0] + 0.08, x[1] - 0.08, -1, 0.52, z[0] + 0.08, z[1] - 0.08))
    # No bevel: on these thin walls it fills the open front back in.
    return kit.finish(ob, mat, 0.0)


def build():
    m = kit.MAT
    wall = kit.box("wall", WALL[0], WALL[1], -1.2, 1.5, 0.0, 6.0)
    kit.cut(wall, kit.cylinder("pipe hole", 0.25, 1, (0, Y, 3.7), axis="x", verts=32))
    kit.finish(wall, m["plastic"], 0.01)
    unit("indoor unit", IN_X, IN_Z, kit.pick("indoor unit", "plastic"))
    unit("outdoor unit", OUT_X, OUT_Z, kit.pick("outdoor unit", "steel"))

    pipe = m["copper"]
    for name, pts, r in (("evaporator", EVAPORATOR, 0.045), ("condenser", CONDENSER, 0.045),
                         ("liquid line", VALVE[1:] + LIQUID + [EVAPORATOR[0]], 0.03),
                         ("suction line", [EVAPORATOR[-1]] + SUCTION + [COMP], 0.05),
                         ("discharge", [COMP] + DISCHARGE + [CONDENSER[0]], 0.045),
                         ("valve pipe", [CONDENSER[-1]] + VALVE, 0.03)):
        ob = kit.tube(name, pts, r, kit.ACCENT if P.get("highlight") == name else pipe)
        kit.looks.finish(ob, 0)
    valve = kit.cylinder("valve", 0.08, 0.28, (VALVE[0] + VALVE[1]) / 2, axis="x", verts=24)
    kit.finish(valve, kit.pick("expansion valve", "brass"), 0.01)
    comp = kit.cylinder("compressor", 0.38, 0.9, COMP + Vector((0, 0, 0.0)), verts=48)
    kit.finish(comp, kit.pick("compressor", "dark"), 0.06)

    # The indoor cross-flow fan: a long drum of blades under the coil.
    drum = kit.empty("indoor fan", FAN_IN)
    for k in range(12):
        a = math.tau * k / 12
        blade = kit.box("blade", -0.9, 0.9, -0.015, 0.015, -0.12, 0.12)
        blade.location = (FAN_IN.x + 0.16 * math.cos(a) * 0, FAN_IN.y + 0.16 * math.cos(a),
                          FAN_IN.z + 0.16 * math.sin(a))
        blade.rotation_euler = (a + 0.5, 0, 0)
        kit.finish(blade, kit.pick("fan", "dark"), 0)
        blade.parent = drum
        blade.matrix_parent_inverse = drum.matrix_world.inverted()
    # The outdoor propeller, facing the camera.
    prop = kit.empty("outdoor fan", FAN_OUT)
    arms = []
    for k in range(3):
        arm = kit.empty("arm", FAN_OUT)
        blade = kit.box("blade", FAN_OUT.x + 0.05, FAN_OUT.x + 0.55, FAN_OUT.y - 0.02,
                        FAN_OUT.y + 0.02, FAN_OUT.z - 0.14, FAN_OUT.z + 0.14)
        blade.rotation_euler = (0.35, 0, 0)    # the blade's pitch
        kit.finish(blade, kit.pick("fan", "dark"), 0)
        kit.parent([blade], arm)
        arm.rotation_euler = (0, -math.tau * k / 3, 0)
        arms.append(arm)
    hub = kit.cylinder("hub", 0.1, 0.12, FAN_OUT, axis="y", verts=24)
    kit.finish(hub, m["dark"], 0)
    kit.parent(arms + [hub], prop)

    refrigerant = kit.Flow("refrigerant", LOOP, 64, 0.07, ("hot", "cold", "steel"))
    warm_in = [kit.swarm("warm air", 1, 0.07, m["hot"])[0] for _ in range(10)]
    cool_out = [kit.swarm("cool air", 1, 0.07, m["cold"])[0] for _ in range(14)]
    hot_out = [kit.swarm("hot air", 1, 0.07, m["hot"])[0] for _ in range(12)]
    return refrigerant, drum, prop, warm_in, cool_out, hot_out


REFRIGERANT, DRUM, PROP, WARM_IN, COOL_OUT, HOT_OUT = build()


def pose(u, t):
    flowing = P.get("flow", True)
    REFRIGERANT.move(t if flowing else 0.0, 0.05, role)
    DRUM.rotation_euler = (t * 9.0 if flowing else 0.0, 0, 0)
    PROP.rotation_euler = (0, t * 8.0 if flowing else 0.0, 0)
    air = P.get("air", True) and flowing
    for i, b in enumerate(WARM_IN):
        s = (t * 0.45 + i / len(WARM_IN)) % 1.0
        b.location = (kit.lerp(-2.4, -1.0, (i * 0.31) % 1.0), -0.2, kit.lerp(5.7, 5.0, s))
        kit.show(b, air)
    for i, b in enumerate(COOL_OUT):
        s = (t * 0.4 + i / len(COOL_OUT)) % 1.0
        x0 = kit.lerp(-2.3, -0.8, (i * 0.37) % 1.0)
        b.location = (x0 - 0.9 * s, -0.2, 3.95 - 1.4 * s)
        kit.show(b, air)
    for i, b in enumerate(HOT_OUT):
        s = (t * 0.45 + i / len(HOT_OUT)) % 1.0
        b.location = (FAN_OUT.x + 0.4 * math.cos(i * 2.1), FAN_OUT.y - 0.2 - 1.3 * s,
                      FAN_OUT.z + 0.4 * math.sin(i * 2.1))
        kit.show(b, air)
    return []


def anchors():
    return {
        "indoor unit": Vector((-2.2, -0.5, 5.0)),
        "outdoor unit": Vector((2.6, -0.5, 2.3)),
        "evaporator": EVAPORATOR[3],
        "condenser": CONDENSER[6],
        "compressor": COMP + Vector((0, 0, 0.3)),
        "expansion valve": (VALVE[0] + VALVE[1]) / 2,
        "fan": FAN_OUT,
        "refrigerant": LIQUID[1].lerp(LIQUID[0], 0.4),
    }


OFFSETS = {"indoor unit": (-40, -150), "outdoor unit": (160, -150), "evaporator": (60, -200),
           "condenser": (-230, -200), "compressor": (40, 230), "expansion valve": (-170, 220),
           "fan": (220, 60), "refrigerant": (-230, 0)}

kit.run(pose, anchors, target=(0.0, 0, 3.1), floor_z=0.0, offsets=OFFSETS,
        side=(0.15, -1.0, 0.0), zoom=0.85)
