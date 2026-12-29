"""A car key fob opened up beside a car door. Pressing the button sends a
coded radio signal, shown as rings and a packet of lit blocks, to the
receiver in the door. The receiver works out the next code in the same
sequence; if the two match, the lock knob pops up. Every press sends a new
code, so a recorded old one is refused.

Remote keyless system (Wikipedia): "When a button is pushed, it sends a
coded signal by radio waves to a receiver unit in the car, which locks or
unlocks the door." "Modern systems since the mid-1990s implement
encryption as well as rotating entry codes to prevent car thieves from
intercepting and spoofing the signal." Rolling code: "Transmitter sends
'next' code in sequence Receiver compares 'next' to its calculated 'next'
code", which prevents "a simple form of replay attack, where an
eavesdropper records the transmission and replays it at a later time".

Settings (besides kit.py's common ones): press (a whole number, which
press this is: each one sends a different code pattern), replay (true:
an old code is sent again, the receiver's pattern differs, its lamp goes
red and the lock stays down).
Labels: button, battery, chip, antenna, radio signal, code, receiver, lock.
radio signal and code are named only while the signal is in the air (from
about an eighth to three fifths of the beat), so a scene lists them first.

x runs from the fob (-x) to the door (+x); z is up; the fob's front case
is cut away.
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
PRESS = int(P.get("press", 1))
REPLAY = bool(P.get("replay"))
FOB = Vector((-1.75, 0, 2.2))
RECEIVER = Vector((1.3, 0.1, 2.0))
BLOCKS = 6


def code(n):
    return random.Random(n * 7919).choices((0, 1), k=BLOCKS)


SENT = code(PRESS - 1 if REPLAY else PRESS)
EXPECTED = code(PRESS)
if REPLAY and SENT == EXPECTED:
    # Two codes in a row can share a pattern by chance; an old code shown
    # being refused must look different from the one expected.
    SENT[0] = 1 - SENT[0]
MATCH = SENT == EXPECTED


def build():
    m = kit.MAT
    fob = kit.box("fob", FOB.x - 0.55, FOB.x + 0.55, -0.25, 0.25, FOB.z - 1.0, FOB.z + 1.0)
    kit.cut(fob, kit.box("inside", FOB.x - 0.47, FOB.x + 0.47, -1, 0.17, FOB.z - 0.92, FOB.z + 0.92))
    kit.finish(fob, m["black"], 0.0)
    board = kit.box("board", FOB.x - 0.42, FOB.x + 0.42, 0.1, 0.16, FOB.z - 0.85, FOB.z + 0.85)
    kit.finish(board, kit.looks.material("board", (0.05, 0.35, 0.15), 0.0, 0.5, role="steel"), 0)
    chip = kit.box("chip", FOB.x - 0.2, FOB.x + 0.2, 0.0, 0.1, FOB.z - 0.15, FOB.z + 0.2)
    kit.finish(chip, kit.pick("chip", "dark"), 0.01)
    cell = kit.cylinder("battery", 0.3, 0.08, (FOB.x, 0.05, FOB.z - 0.55), axis="y")
    kit.finish(cell, kit.pick("battery", "nickel"), 0.01)
    trace = [Vector((FOB.x - 0.35, 0.06, FOB.z + 0.3)), Vector((FOB.x - 0.35, 0.06, FOB.z + 0.8)),
             Vector((FOB.x + 0.35, 0.06, FOB.z + 0.8)), Vector((FOB.x + 0.35, 0.06, FOB.z + 0.4))]
    kit.looks.finish(kit.tube("antenna", trace, 0.025, kit.pick("antenna", "copper")), 0)
    button = kit.cylinder("button", 0.2, 0.12, (FOB.x, -0.27, FOB.z + 0.45), axis="y", verts=32)
    kit.finish(button, kit.pick("button", "plastic"), 0.02)

    door = kit.box("door", 0.4, 3.0, -0.2, 0.4, 0.3, 4.2)
    kit.cut(door, kit.box("window", 0.6, 2.8, -1, 1, 3.0, 4.0))
    kit.cut(door, kit.box("inside", 0.55, 2.85, -1, 0.3, 0.5, 2.85))
    kit.finish(door, kit.pick("door", "steel"), 0.0)
    glass = kit.box("window glass", 0.6, 2.8, 0.05, 0.1, 3.0, 4.0)
    kit.finish(glass, m["glass"], 0)
    box = kit.box("receiver", RECEIVER.x - 0.5, RECEIVER.x + 0.5, 0.05, 0.3, RECEIVER.z - 0.35, RECEIVER.z + 0.35)
    kit.finish(box, kit.pick("receiver", "dark"), 0.02)
    status_mat = kit.own("signal", "status")
    lamp = kit.sphere("status", 0.09, (RECEIVER.x + 0.35, 0.02, RECEIVER.z + 0.22), 16)
    kit.finish(lamp, status_mat, 0)
    red = kit.own("hot", "refused")
    lamp_red = kit.sphere("refused", 0.09, (RECEIVER.x + 0.35, 0.02, RECEIVER.z + 0.22), 16)
    kit.finish(lamp_red, red, 0)
    # The code the receiver expects, on its face.
    for k, lit in enumerate(EXPECTED):
        b = kit.box("expected", RECEIVER.x - 0.42 + 0.12 * k, RECEIVER.x - 0.33 + 0.12 * k, 0.02, 0.05,
                    RECEIVER.z - 0.15, RECEIVER.z + 0.05)
        kit.finish(b, m["cold"] if lit else m["dark"], 0)
    knob = kit.cylinder("lock", 0.09, 0.5, (2.6, 0.15, 3.0), verts=24)
    kit.finish(knob, kit.pick("lock", "black"), 0.02)
    rod = kit.tube("lock rod", [(2.6, 0.15, 2.75), (2.6, 0.15, 2.0), (RECEIVER.x + 0.5, 0.15, 2.0)], 0.03,
                   m["steel"])
    kit.looks.finish(rod, 0)

    rings = []
    ring_mat = kit.looks.material("radio", (0.4, 1.0, 0.6), 0.0, 0.4, emit=2.5, role="signal", alpha=0.6)
    for k in range(4):
        r = kit.torus("radio signal", 1.0, 0.02, (0, 0, 0), axis="x")
        kit.finish(r, ring_mat, 0)
        rings.append(r)
    packet = kit.empty("code", (0, 0, 0))
    bits = []
    for k, lit in enumerate(SENT):
        b = kit.box("code", -0.33 + 0.12 * k, -0.24 + 0.12 * k, -0.03, 0.03, -0.1, 0.1)
        kit.finish(b, m["cold"] if lit else m["dark"], 0)
        bits.append(b)
    kit.parent(bits, packet)
    return dict(button=button, rings=rings, packet=packet, bits=bits, knob=knob, status=lamp,
                refused=lamp_red, status_mat=status_mat, red=red)


S = build()
START = FOB + Vector((0.6, -0.3, 0.6))
END = RECEIVER + Vector((-0.5, -0.1, 0.0))


def pose(u, t):
    pressed = kit.window(u, 0.08, 0.14) * (1 - kit.window(u, 0.3, 0.36))
    S["button"].location.y = -0.27 + 0.08 * pressed
    flight = kit.window(u, 0.15, 0.6)
    flying = 0.12 < u < 0.62
    for k, r in enumerate(S["rings"]):
        s = ((u - 0.15) / 0.12 + k / 4) % 1.0
        r.location = START.lerp(END, s * 0.9)
        r.scale = [kit.lerp(0.15, 0.6, s)] * 3
        r.rotation_euler = (0, 0, 0)
        kit.show(r, flying)
    S["packet"].location = START.lerp(END, flight) + Vector((0, -0.3, 0.55))
    for b in S["bits"]:
        kit.show(b, 0.12 < u < 0.7)
    checked = u >= 0.65
    kit.show(S["status"], checked and MATCH)
    kit.show(S["refused"], checked and not MATCH)
    up = kit.window(u, 0.66, 0.74) if MATCH else 0.0
    S["knob"].location.z = 3.0 + 0.3 * up
    events = []
    if kit.crossed(u, 0.1):
        events.append("tick")
    if kit.crossed(u, 0.66):
        events.append("clack" if MATCH else "thump")
    return events


def anchors():
    # The rings and the code packet exist only between the press and the
    # receiver's check, so their labels go with them rather than pointing at
    # empty air.
    flying = not S["rings"][0].hide_render
    sent = not S["bits"][0].hide_render
    return {
        "button": FOB + Vector((0, -0.33, 0.45)),
        "battery": FOB + Vector((-0.2, 0.0, -0.55)),
        "chip": FOB + Vector((0.15, 0, 0.0)),
        "antenna": FOB + Vector((0.35, 0.06, 0.8)),
        "radio signal": START.lerp(END, 0.5) if flying else None,
        "code": Vector(S["packet"].location) if sent else None,
        "receiver": RECEIVER + Vector((0.0, 0.05, -0.35)),
        "lock": Vector((2.6, 0.15, 3.3)),
    }


OFFSETS = {"button": (-200, -120), "battery": (-60, 240), "chip": (-200, 100),
           "antenna": (-40, -260), "radio signal": (40, 250), "code": (60, -200),
           "receiver": (40, 260), "lock": (-60, -220)}

kit.run(pose, anchors, target=(0.2, 0, 2.3), floor_z=0.0, offsets=OFFSETS, zoom=1.0,
        side=(0.1, -1.0, 0.0))
