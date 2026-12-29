"""A see-through bank card tapped on a payment reader. The reader's coil
makes a field; the loop of wire round the card's edge picks up enough of
it to power the chip, which has no battery; and the chip answers with a
code made for this one payment, shown as a new pattern of lit blocks on
the reader's screen.

Contactless smart card (Wikipedia): "contactless cards do not have a
battery. Instead, they use a built-in inductor, using the principle of
resonant inductive coupling, to capture some of the incident
electromagnetic signal, rectify it, and use it to power the card's
electronics." Near-field communication: "the initiator actively generates
an RF field that can power a passive target". EMVCo, EMV Contact Chip:
"EMV Chip technology uses advanced cryptography to generate a one-time
security code (cryptogram) for each transaction"; "The security code is
unique to each transaction and cannot be reused".

Settings (besides kit.py's common ones): action ("tap", the default: the
card comes down to the reader, its chip lights, and its answer travels
back; "field": the reader's field alone, the card held away), payment (a
whole number naming which payment this is: each one lights a different
code pattern, so two beats can show that the code changes).
Labels: reader, reader coil, magnetic field, card antenna, chip, code.

z is up; the reader stands on the floor with its top facing up.
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
ACTION = P.get("action", "tap")
TOP = 1.2                     # the reader's top face
HOVER = TOP + 0.35            # the card's height over it when tapped
CARD = (-1.35, 1.35, -0.85, 0.85)
CHIP = Vector((-0.75, -0.2, 0.0))
BLOCKS = 8


def loop(cx, a, b, n=36):
    return [Vector((cx + a * math.cos(math.tau * k / n), 0.0, TOP - 0.15 + b * math.sin(math.tau * k / n)))
            for k in range(n)]


LOOPS = [loop(side * 0.6, a, b) for side in (-1, 1) for a, b in ((0.3, 0.5), (0.5, 0.78))]


def rectangle(x0, x1, y0, y1, z):
    return [Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))]


def build():
    m = kit.MAT
    reader = kit.box("reader", -1.5, 1.5, -1.2, 1.2, 0.0, TOP)
    kit.finish(reader, kit.looks.material("reader", (0.08, 0.08, 0.1), 0.0, 0.4, role="black",
                                          alpha=0.5) if P.get("highlight") != "reader" else kit.ACCENT, 0.08)
    screen = kit.box("screen", -1.2, 1.2, -1.21, -1.19, 0.25, 0.75)
    kit.finish(screen, m["black"], 0)
    lamp_mat = kit.own("signal", "lamp")
    lamp = kit.sphere("lamp", 0.09, (1.25, -1.0, TOP + 0.02), 16)
    kit.finish(lamp, lamp_mat, 0)
    kit.coil("reader coil", 1.0, 5, 0, 0.035, kit.pick("reader coil", "copper"), (0, 0, TOP - 0.15),
             flat=True)
    # The code blocks across the reader's screen.
    blocks = []
    for k in range(BLOCKS):
        b = kit.box("code", -1.05 + 0.27 * k, -0.85 + 0.27 * k, -1.24, -1.21, 0.38, 0.62)
        mat = kit.own("glow", f"code {k}")
        kit.finish(b, mat, 0)
        blocks.append(mat)

    card = kit.empty("card", (0, 0, 0))
    plate = kit.box("card body", CARD[0], CARD[1], CARD[2], CARD[3], -0.02, 0.02)
    kit.finish(plate, kit.looks.material("card", (0.2, 0.35, 0.8), 0.2, 0.3, role="glass", alpha=0.35), 0.01)
    turns = []
    for k in range(3):
        g = 0.08 + 0.07 * k
        pts = rectangle(CARD[0] + g, CARD[1] - g, CARD[2] + g, CARD[3] - g, 0.03)
        turns.append(kit.tube("card antenna", pts, 0.018, kit.pick("card antenna", "copper"), closed=True))
    chip = kit.box("chip", CHIP.x - 0.2, CHIP.x + 0.2, CHIP.y - 0.15, CHIP.y + 0.15, 0.02, 0.06)
    chip_mat = kit.own("glow", "chip")
    kit.finish(chip, kit.ACCENT if P.get("highlight") == "chip" else chip_mat, 0.005)
    gold = kit.box("chip pad", CHIP.x - 0.2, CHIP.x + 0.2, CHIP.y - 0.15, CHIP.y + 0.15, 0.0, 0.02)
    kit.finish(gold, m["brass"], 0.005)
    kit.parent([plate, chip, gold] + turns, card)

    field_mat = kit.looks.material("field", (0.35, 0.6, 1.0), 0.0, 0.4, emit=2.0, role="cold", alpha=0.5)
    field = [kit.tube("magnetic field", pts, 0.012, field_mat, closed=True) for pts in LOOPS]
    for ob in field:
        kit.looks.finish(ob, 0)
    # The card's answer: rings that grow from the card down to the reader.
    answer_mat = kit.own("signal", "answer")
    rings = []
    for k in range(3):
        r = kit.torus("answer", 1.0, 0.025, (0, 0, 0))
        kit.finish(r, answer_mat, 0)
        rings.append(r)
    return dict(card=card, chip_mat=chip_mat, field=field, field_mat=field_mat, rings=rings,
                answer_mat=answer_mat, blocks=blocks, lamp_mat=lamp_mat)


S = build()
CODE = random.Random(int(P.get("payment", 1))).choices((0, 1), k=BLOCKS)


def pose(u, t):
    tapping = ACTION == "tap"
    down = kit.window(u, 0.05, 0.35) if tapping else 0.0
    height = kit.lerp(HOVER + 1.5, HOVER, down)
    S["card"].location = (0.15 * (1 - down), 0, height)
    S["card"].rotation_euler = (math.radians(-25) * (1 - down), 0, 0)
    kit.glow(S["field_mat"], 0.5 + 0.5 * abs(math.sin(math.pi * t / 0.8)))
    powered = tapping and down > 0.97
    kit.glow(S["chip_mat"], 1.0 if powered else 0.0)
    # The answer leaves the card once the chip is powered.
    sending = tapping and 0.45 <= u <= 0.75
    for k, r in enumerate(S["rings"]):
        s = ((u - 0.45) / 0.1 + k / 3) % 1.0
        r.location = (CHIP.x, CHIP.y, kit.lerp(HOVER, TOP + 0.02, s))
        r.scale = [kit.lerp(0.3, 1.0, s)] * 3
        kit.show(r, sending)
    shown = tapping and u > 0.75
    for lit, mat in zip(CODE, S["blocks"]):
        kit.glow(mat, (1.0 if lit else 0.08) if shown else 0.0)
    kit.glow(S["lamp_mat"], 1.0 if shown else 0.0)
    events = []
    if tapping and kit.crossed(u, 0.35):
        events.append("tick")
    if tapping and kit.crossed(u, 0.76):
        events.append("chime")
    return events


def anchors():
    card = Vector(S["card"].location)
    return {
        "reader": Vector((1.5, -1.2, 0.6)),
        "reader coil": Vector((-0.95, 0, TOP - 0.15)),
        "magnetic field": LOOPS[3][8],
        "card antenna": card + Vector((CARD[1] - 0.1, CARD[2] + 0.1, 0.03)),
        "chip": card + CHIP + Vector((0, 0, 0.05)),
        "code": Vector((0.0, -1.22, 0.5)),
    }


OFFSETS = {"reader": (60, 200), "reader coil": (-220, 110), "magnetic field": (80, -240),
           "card antenna": (170, 40), "chip": (-200, -120), "code": (0, 240)}

kit.run(pose, anchors, target=(0.0, 0, 1.4), floor_z=0.0, offsets=OFFSETS, zoom=0.66, lift=14,
        side=(0.25, -1.0, 0.0))
