"""An electric kettle cut in half: the element heats the water, steam from
the boil runs down a pipe to a bimetallic strip, the strip flexes and
knocks the switch off, and the element goes dark.

As Wikipedia's Kettle article puts it, "A bimetallic strip, heated through
a pipe by the steam produced as the water comes to the boil, flexes, and
cuts off the current." Its two metals "expand at different rates as they
are heated", so the strip bends (Bimetallic strip).

Settings (besides kit.py's common ones): action, one of
    heat   the element glows and bubbles rise; no steam yet, the switch on
    boil   steam rises, runs down the pipe, the strip bends and trips the
           switch at 70% of the beat, and the element fades (the default)
    off    after the trip: switch off, element dark, strip cooled flat
Labels: element, water, steam, steam tube, bimetal strip, switch.

z is up; the handle is on -x; the front half (y < 0) is cut away.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ACTION = P.get("action", "boil")
TRIP = 0.7
LIFT = 0.22                  # how far the strip's free end rises when it snaps

R0, R1 = 1.55, 1.35          # body radius at the base and the top
BASE, TOP = 0.35, 3.8        # the body's floor and rim
WALL = 0.1
WATER = 2.6                  # water level
INLET = Vector((-1.05, 0.12, 3.45))
PIPE = [INLET, Vector((-1.6, 0.12, 3.3)), Vector((-1.8, 0.12, 2.6)),
        Vector((-1.8, 0.12, 1.05))]
STRIP = (-2.4, -1.65, 0.8)   # x of its free end, x of its fixed end, height
PIVOT = Vector((-2.05, 0.25, 1.32))   # the switch rocker's pivot


def radius(z):
    return kit.lerp(R0, R1, (z - BASE) / (TOP - BASE))


def subdivide(ob, cuts):
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=cuts)
    bpy.ops.object.mode_set(mode="OBJECT")


def build():
    m = kit.MAT
    body = kit.cylinder("body", R0, TOP - BASE, (0, 0, (BASE + TOP) / 2), radius2=R1)
    kit.cut(body, kit.cylinder("hollow", R0 - WALL, TOP - BASE, (0, 0, (BASE + TOP) / 2 + WALL),
                               radius2=R1 - WALL))
    kit.cut_front(body)
    kit.finish(body, kit.pick("body", "steel"))

    # The base is hollow so the element under the floor shows.
    plinth = kit.cylinder("plinth", R0 + 0.05, BASE, (0, 0, BASE / 2))
    kit.cut(plinth, kit.cylinder("plinth hollow", R0 - 0.05, BASE, (0, 0, BASE / 2 + 0.06)))
    kit.cut_front(plinth)
    kit.finish(plinth, m["black"])

    lid = kit.cylinder("lid", R1 + 0.02, 0.14, (0, 0, TOP + 0.07))
    kit.cut_front(lid)
    kit.finish(lid, m["black"])

    spout = kit.cylinder("spout", 0.42, 1.2, (R1 + 0.35, 0, TOP - 0.55), radius2=0.25)
    spout.rotation_euler = (0, math.radians(55), 0)
    kit.cut_front(spout)
    kit.finish(spout, kit.pick("body", "steel"))

    handle = kit.tube("handle", [(-1.4, 0.25, 3.5), (-2.6, 0.25, 3.3), (-2.75, 0.25, 1.75),
                                 (-2.45, 0.25, 1.45)], 0.2, m["black"])
    kit.looks.finish(handle, 0)

    water_mat = kit.looks.material("water", (0.2, 0.45, 0.85), 0.0, 0.1, role="glass", alpha=0.4)
    water = kit.cylinder("water", R0 - WALL - 0.01, WATER - BASE - WALL,
                         (0, 0, (BASE + WALL + WATER) / 2), radius2=radius(WATER) - WALL - 0.01)
    kit.cut_front(water)
    kit.finish(water, kit.ACCENT if P.get("highlight") == "water" else water_mat, 0)

    element_mat = kit.own("hot", "element")
    element = kit.torus("element", 0.85, 0.09, (0, 0.0, BASE - 0.12))
    kit.cut_front(element)
    kit.finish(element, kit.ACCENT if P.get("highlight") == "element" else element_mat, 0)

    pipe = kit.tube("steam tube", PIPE, 0.09, kit.pick("steam tube", "plastic"))
    kit.looks.finish(pipe, 0)

    box = kit.box("control", -2.6, -1.45, 0.0, 0.55, 0.35, 1.3)
    kit.cut(box, kit.box("inside", -2.52, -1.53, -1, 0.47, 0.43, 1.22))
    kit.finish(box, m["black"], 0.01)

    # The strip is two metals bonded together: copper above, steel below.
    strips = []
    for z0, z1, role in ((0.0, 0.06, "copper"), (-0.06, 0.0, "steel")):
        ob = kit.box("bimetal strip", STRIP[0], STRIP[1], 0.08, 0.42, STRIP[2] + z0, STRIP[2] + z1)
        subdivide(ob, 24)
        kit.finish(ob, kit.pick("bimetal strip", role), 0.004)
        strips.append((ob, [v.co.copy() for v in ob.data.vertices]))

    rod = kit.cylinder("rod", 0.045, 0.42, (STRIP[0] + 0.1, 0.25, STRIP[2] + 0.27), verts=16)
    kit.finish(rod, m["steel"], 0)
    switch = kit.empty("switch pivot", PIVOT)
    rocker = kit.box("switch", PIVOT.x - 0.4, PIVOT.x + 0.4, 0.05, 0.45, PIVOT.z, PIVOT.z + 0.16)
    kit.finish(rocker, kit.pick("switch", "plastic"), 0.02)
    lamp_mat = kit.own("glow", "lamp")
    lamp = kit.sphere("lamp", 0.08, (PIVOT.x + 0.2, 0.2, PIVOT.z + 0.17), 16)
    kit.finish(lamp, lamp_mat, 0)
    kit.parent([rocker, lamp], switch)

    steam_mat = kit.looks.material("steam", (0.95, 0.96, 1.0), 0.0, 0.5, role="plastic", alpha=0.6)
    steam = kit.swarm("steam", 26, 0.07, steam_mat)
    bubbles = kit.swarm("bubble", 18, 0.05, steam_mat)
    return dict(element_mat=element_mat, strips=strips, rod=rod, switch=switch,
                lamp_mat=lamp_mat, steam=steam, bubbles=bubbles)


S = build()
# From the water's surface up under the lid, into the pipe and down to the strip.
STEAM_PATH = [Vector((0.2, 0.1, WATER)), Vector((-0.3, 0.12, 3.3))] + PIPE + \
    [Vector((-1.8, 0.12, STRIP[2] + 0.12))]


def bend(amount):
    """Flex the strip: its free end (-x) lifts as the copper side heats."""
    length = STRIP[1] - STRIP[0]
    for ob, base in S["strips"]:
        for v, co in zip(ob.data.vertices, base):
            s = (STRIP[1] - co.x) / length
            v.co = Vector((co.x, co.y, co.z + LIFT * amount * s * s))
        ob.data.update()


def pose(u, t):
    steaming = ACTION == "boil"
    tripped = ACTION == "off" or (steaming and u >= TRIP)
    if ACTION == "heat":
        heat = kit.window(u, 0.0, 0.3)
    elif steaming:
        heat = 1.0 - kit.window(u, TRIP, TRIP + 0.15)
    else:
        heat = 0.0
    kit.glow(S["element_mat"], heat)

    # Bubbles rise from the element while it is hot.
    for i, b in enumerate(S["bubbles"]):
        s = (t * 0.6 + i / len(S["bubbles"])) % 1.0
        b.location = (math.cos(i * 2.4) * 0.8, 0.15 + 0.3 * math.sin(i),
                      kit.lerp(BASE + 0.2, WATER - 0.05, s))
        kit.show(b, heat > 0.3)

    # Steam leaves the surface and runs down the pipe to the strip.
    flow = 0.0
    if steaming:
        flow = kit.window(u, 0.05, 0.3) * (1.0 - kit.window(u, TRIP + 0.05, TRIP + 0.25))
    for i, puff in enumerate(S["steam"]):
        s = (t * 0.35 + i / len(S["steam"])) % 1.0
        puff.location = kit.along(STEAM_PATH, s, closed=False)
        kit.show(puff, flow > 0.05 and i / len(S["steam"]) < flow + 0.05)

    # The strip warms and starts to bend, then snaps over at the trip.
    bent = 0.0
    if steaming:
        bent = 0.35 * kit.window(u, 0.25, TRIP) + 0.65 * kit.window(u, TRIP, TRIP + 0.04)
    bend(bent)
    S["rod"].location.z = STRIP[2] + 0.27 + LIFT * bent * 0.8
    flip = 1.0 if ACTION == "off" else kit.window(u, TRIP, TRIP + 0.04) if steaming else 0.0
    S["switch"].rotation_euler = (0, math.radians(16) * flip, 0)
    kit.glow(S["lamp_mat"], 0.0 if tripped else 1.0)
    return ["clack"] if steaming and kit.crossed(u, TRIP) else []


def anchors():
    return {
        "element": Vector((0.6, 0, BASE - 0.12)),
        "water": Vector((0.5, 0.3, 1.6)),
        "steam": Vector((-0.3, 0.12, 3.3)),
        "steam tube": PIPE[2],
        "bimetal strip": Vector((-1.9, 0.08, STRIP[2])),
        "switch": PIVOT + Vector((-0.3, -0.2, 0.1)),
    }


OFFSETS = {"element": (170, 200), "water": (200, -60), "steam": (140, -260),
           "steam tube": (-150, -260), "bimetal strip": (40, 260), "switch": (-120, -200)}

kit.run(pose, anchors, target=(-0.5, 0, 1.75), floor_z=0.0, offsets=OFFSETS, zoom=0.74)
