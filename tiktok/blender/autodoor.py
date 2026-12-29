"""A pair of automatic sliding doors with the cover off the box above them.
A radar sensor over the doorway sends out waves; a person walking up
reflects them back, the sensor triggers the operator, and its motor turns
a pulley that drives a belt. One door is clamped to the belt's top run and
one to its bottom run, so they slide apart together.

Sliding door operator (Wikipedia): "Approach Sensor (such as a radar
sensor) - the door opens when a user approaches it." "The operator is
placed in the space above the sliding door. An electric motor, geared down
to get a lower speed and a higher torque, drives a pulley at one end of a
belt. The door is clamped to the belt. To open the door, the motor turns
the pulley, which in turn turns the belt, which in turn drags the door."
Automatic door: "A person can be detected by microwave pulses, infrared
sensors, or pressure-sensing pads."

Settings (besides kit.py's common ones): action ("open", the default: a
person walks up, the sensor sees them and the doors open; "wait": nobody
there, the sensor watching and the doors shut).
Labels: sensor, radar waves, motor, pulley, belt, doors, person.

x runs along the doorway; the person walks in from -y; z is up.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ACTION = P.get("action", "open")
HALF = 1.1                    # each door's width
HEAD = 3.2                    # the doors' top edge and the header's bottom
BELT = (-1.8, 1.8)            # x of the two pulleys
BELT_Z = (HEAD + 0.35, HEAD + 0.7)
SEEN = 0.35                   # share of the beat when the sensor sees the person
SENSOR = Vector((0.0, -0.32, HEAD + 0.15))


def build():
    m = kit.MAT
    frame = []
    for x in (-2.45, 2.25):
        frame.append(kit.box("frame", x, x + 0.2, -0.15, 0.15, 0.0, HEAD))
    header = kit.box("header", -2.45, 2.45, -0.25, 0.3, HEAD, HEAD + 1.1)
    kit.cut(header, kit.box("open front", -2.35, 2.35, -1, 0.2, HEAD + 0.1, HEAD + 1.0))
    frame.append(header)
    for ob in frame:
        kit.finish(ob, m["steel"], 0.0)
    doors = []
    for side in (-1, 1):
        door = kit.empty("door", (0, 0, 0))
        glass = kit.box("doors", min(0, side * HALF), max(0, side * HALF), -0.04, 0.04, 0.05,
                        HEAD - 0.05)
        rail = kit.box("door frame", min(0, side * HALF), max(0, side * HALF), -0.06, 0.06,
                       HEAD - 0.15, HEAD - 0.02)
        kit.finish(glass, kit.ACCENT if P.get("highlight") == "doors" else m["glass"], 0.0)
        kit.finish(rail, m["dark"], 0.0)
        # Each door hangs from a clamp on its own run of the belt.
        clamp_z = BELT_Z[0] if side < 0 else BELT_Z[1]
        clamp = kit.box("clamp", side * 0.5 - 0.08, side * 0.5 + 0.08, 0.0, 0.08, HEAD - 0.02, clamp_z)
        kit.finish(clamp, m["dark"], 0.0)
        kit.parent([glass, rail, clamp], door)
        doors.append((door, side))
    motor = kit.cylinder("motor", 0.22, 0.6, (BELT[1] + 0.05, 0.05, BELT_Z[1] + 0.3), axis="y", verts=32)
    kit.finish(motor, kit.pick("motor", "dark"), 0.02)
    pulleys = []
    for x in BELT:
        p = kit.cylinder("pulley", (BELT_Z[1] - BELT_Z[0]) / 2, 0.1, (x, 0.05, sum(BELT_Z) / 2), axis="y",
                         verts=32)
        kit.finish(p, kit.pick("pulley", "nickel"), 0.01)
        spoke = kit.box("spoke", x - 0.03, x + 0.03, -0.01, 0.0, BELT_Z[0], BELT_Z[1])
        kit.finish(spoke, m["dark"], 0)
        pivot = kit.empty("pulley pivot", (x, 0.05, sum(BELT_Z) / 2))
        kit.parent([p, spoke], pivot)
        pulleys.append(pivot)
    r = (BELT_Z[1] - BELT_Z[0]) / 2
    zc = sum(BELT_Z) / 2
    loop = [Vector((BELT[0], 0.0, BELT_Z[1])), Vector((BELT[1], 0.0, BELT_Z[1]))]
    loop += [Vector((BELT[1] + r * math.sin(a), 0.0, zc + r * math.cos(a)))
             for a in [math.pi * k / 8 for k in range(1, 8)]]
    loop += [Vector((BELT[1], 0.0, BELT_Z[0])), Vector((BELT[0], 0.0, BELT_Z[0]))]
    loop += [Vector((BELT[0] - r * math.sin(a), 0.0, zc - r * math.cos(a)))
             for a in [math.pi * k / 8 for k in range(1, 8)]]
    kit.looks.finish(kit.tube("belt", loop, 0.03, kit.pick("belt", "black"), closed=True), 0)
    teeth = kit.Flow("belt teeth", loop, 24, 0.035, ("nickel",))

    sensor = kit.box("sensor", -0.3, 0.3, -0.45, -0.25, HEAD - 0.05, HEAD + 0.3)
    kit.finish(sensor, kit.pick("sensor", "black"), 0.02)
    eye_mat = kit.own("signal", "sensor eye")
    eye = kit.sphere("eye", 0.07, (0, -0.46, HEAD + 0.12), 16)
    kit.finish(eye, eye_mat, 0)
    wave_mat = kit.looks.material("radar", (0.4, 1.0, 0.6), 0.0, 0.4, emit=2.5, role="signal", alpha=0.5)
    waves = []
    for k in range(4):
        w = kit.torus("radar waves", 1.0, 0.018, (0, 0, 0), axis="x")
        w.scale = (1, 1, 0.6)
        kit.finish(w, wave_mat, 0)
        waves.append(w)

    person = kit.empty("person", (0, -5, 0))
    coat = kit.looks.material("coat", (0.2, 0.3, 0.55), 0.0, 0.6, role="dark")
    skin = kit.looks.material("skin", (0.85, 0.62, 0.5), 0.0, 0.5, role="brass")
    body = kit.cylinder("person", 0.32, 1.6, (0, -5, 1.0), radius2=0.26)
    head = kit.sphere("head", 0.24, (0, -5, 2.05), 32)
    legs = [kit.cylinder("leg", 0.11, 0.9, (x, -5, 0.45)) for x in (-0.14, 0.14)]
    kit.finish(body, coat, 0.02)
    kit.finish(head, skin, 0)
    for leg in legs:
        kit.finish(leg, m["black"], 0.01)
    kit.parent([body, head] + legs, person)
    return dict(doors=doors, pulleys=pulleys, teeth=teeth, eye_mat=eye_mat, waves=waves,
                person=person, legs=legs)


S = build()


def pose(u, t):
    coming = ACTION == "open"
    walk = kit.lerp(-6.0, -0.9, kit.window(u, 0.0, 0.85)) if coming else -9.0
    S["person"].location = (0, walk, 0)
    kit.show(S["person"], coming)
    for ob in S["person"].children:
        kit.show(ob, coming)
    for k, leg in enumerate(S["legs"]):
        leg.rotation_euler = (0.35 * math.sin(t * 7 + k * math.pi) if coming and u < 0.85 else 0, 0, 0)
    # The radar sends waves out and down in front of the doorway.
    for k, w in enumerate(S["waves"]):
        s = (t * 0.8 + k / 4) % 1.0
        w.location = SENSOR + Vector((0, -2.6 * s, -1.8 * s))
        w.scale = Vector((1, 1, 0.6)) * kit.lerp(0.15, 1.3, s)
        w.rotation_euler = (math.radians(55), 0, 0)
    open_ = kit.window(u, SEEN + 0.03, SEEN + 0.35) if coming else 0.0
    kit.glow(S["eye_mat"], 1.0 if coming and u >= SEEN else 0.3)
    travel = HALF * 0.95 * open_
    for door, side in S["doors"]:
        door.location.x = side * travel
    # The belt and its pulleys turn as far as the doors move.
    r = (BELT_Z[1] - BELT_Z[0]) / 2
    for p in S["pulleys"]:
        p.rotation_euler = (0, travel / r, 0)
    S["teeth"].move(travel, 1 / 9.0, lambda s: "nickel")
    events = []
    if coming and kit.crossed(u, SEEN):
        events.append("tick")
    if coming and kit.crossed(u, SEEN + 0.35):
        events.append("thump")
    return events


def anchors():
    return {
        "sensor": SENSOR + Vector((0.3, 0, 0.1)),
        "radar waves": SENSOR + Vector((0.6, -1.3, -0.9)),
        "motor": Vector((BELT[1] + 0.05, -0.25, BELT_Z[1] + 0.3)),
        "pulley": Vector((BELT[0], 0.0, sum(BELT_Z) / 2)),
        "belt": Vector((-0.9, 0.0, BELT_Z[1])),
        "doors": Vector((-HALF * 0.6 + S["doors"][0][0].location.x, -0.05, 1.6)),
        "person": Vector(S["person"].location) + Vector((0.3, 0, 2.0)),
    }


OFFSETS = {"sensor": (200, -180), "radar waves": (210, 60), "motor": (-40, -170),
           "pulley": (-60, -170), "belt": (60, -200), "doors": (-180, 200), "person": (200, 240)}

kit.run(pose, anchors, target=(0.0, 0, 2.6), floor_z=0.0, offsets=OFFSETS, zoom=0.92,
        side=(0.35, -1.0, 0.0))
