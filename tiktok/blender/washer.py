"""A front-loading washing machine on its spin, its front cut away: the
inner drum spins up and presses the wet clothes against its wall; water is
flung out of them through the drum's holes, hits the outer drum, runs down
to the bottom and is pumped away down the drain hose.

Washing machine (Wikipedia): front-loading "layout mounts the inner drum
and outer drum horizontally". "Higher spin speeds, along with the diameter
of the drum, determine the g-force, and a higher g-force removes more
residual water". The controller runs "pumps and valves to fill and empty
the drum with water". Centrifuge (Wikipedia): "Washing machines are
designed to act as centrifuges to get rid of excess water in laundry
loads."

A real drum spins at over a thousand turns a minute; the model's drum
reaches about one turn a second.

Settings (besides kit.py's common ones): spin (top speed as a share of the
model's, default 1.0; 0 leaves the drum still and the clothes wet).
Labels: inner drum, outer drum, clothes, water, drain pump.

The drum turns about y, the axis the camera looks along.
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
SPIN = max(0.0, float(P.get("spin", 1.0)))
C = Vector((0.0, 0.0, 2.3))     # the drum's centre
DRUM, TUB = 1.35, 1.75          # inner and outer drum radii
DROPS = 36
PUMP = Vector((0.9, 0.2, 0.35))
DRAIN = [Vector(p) for p in ((0.0, 0.0, C.z - TUB - 0.05), (0.0, 0.0, 0.35), (0.6, 0.0, 0.35),
                             (1.2, 0.2, 0.35), (1.9, 0.9, 0.35), (1.9, 1.3, 1.2), (1.9, 1.3, 4.1))]


def build():
    m = kit.MAT
    cab = kit.box("cabinet", -2.2, 2.2, -1.2, 1.6, 0.0, 4.6)
    kit.cut(cab, kit.box("cabinet inside", -2.1, 2.1, -1.3, 1.5, 0.1, 4.5))
    kit.finish(cab, m["plastic"], 0)

    tub = kit.cylinder("outer drum", TUB, 2.0, (C.x, 0.4, C.z), axis="y")
    kit.cut(tub, kit.cylinder("tub inside", TUB - 0.07, 2.0, (C.x, 0.31, C.z), axis="y"))
    kit.finish(tub, kit.pick("outer drum", "dark"), 0)

    drum = kit.empty("drum", C)
    shell = kit.cylinder("inner drum", DRUM, 1.6, (C.x, 0.3, C.z), axis="y")
    kit.cut(shell, kit.cylinder("drum inside", DRUM - 0.05, 1.6, (C.x, 0.22, C.z), axis="y"))
    kit.finish(shell, kit.pick("inner drum", "steel"), 0)
    parts = [shell]
    # The holes: dark dots on the drum's back and round its wall.
    hole = kit.MAT["black"]
    for ring in range(3):
        for k in range(10 + 4 * ring):
            a = math.tau * k / (10 + 4 * ring)
            r = 0.45 + 0.3 * ring
            dot = kit.cylinder("hole", 0.04, 0.02, (C.x + r * math.cos(a), 1.0, C.z + r * math.sin(a)),
                               axis="y", verts=8)
            kit.finish(dot, hole, 0)
            parts.append(dot)
    for k in range(3):
        a = math.tau * k / 3 + 0.5
        lifter = kit.box("lifter", -0.12, 0.12, -0.5, 0.9, -0.12, 0.12)
        lifter.location = (C.x + (DRUM - 0.16) * math.cos(a), 0.2, C.z + (DRUM - 0.16) * math.sin(a))
        lifter.rotation_euler = (0, -a, 0)   # about y, -a points its x side at angle a
        kit.finish(lifter, m["steel"], 0.02)
        parts.append(lifter)
    cloth = kit.looks.material("clothes", (0.85, 0.3, 0.35), 0.0, 0.8, role="hot")
    clothes = []
    for k, (a, w) in enumerate(((0.3, 0.5), (1.3, 0.45), (2.4, 0.55), (3.5, 0.45), (4.4, 0.5), (5.4, 0.4))):
        lump = kit.sphere(f"clothes {k}", 0.5, (0, 0, 0), 16)
        lump.scale = (w, 0.55, 0.22)
        lump.location = (C.x + (DRUM - 0.3) * math.cos(a), 0.3 + 0.25 * (k % 2), C.z + (DRUM - 0.3) * math.sin(a))
        lump.rotation_euler = (0, math.pi / 2 - a, 0)   # its thin side faces the axis
        kit.finish(lump, kit.ACCENT if P.get("highlight") == "clothes" else cloth, 0)
        clothes.append(lump)
    kit.parent(parts + clothes, drum)

    pump = kit.cylinder("drain pump", 0.28, 0.4, tuple(PUMP), axis="y", verts=32)
    kit.finish(pump, kit.pick("drain pump", "black"), 0.02)
    hose = kit.tube("drain hose", [tuple(p) for p in DRAIN], 0.1, m["dark"])
    kit.looks.finish(hose, 0)
    water = kit.looks.material("water", (0.25, 0.55, 1.0), 0.0, 0.1, emit=0.6, role="cold", alpha=0.85)
    drops = kit.swarm("water", DROPS, 0.06, water)
    out = kit.Flow("drain water", DRAIN, 10, 0.07, ("cold",), closed=False)
    rng = random.Random(7)
    starts = [(rng.random(), rng.uniform(-0.4, 0.6)) for _ in range(DROPS)]
    return dict(drum=drum, drops=drops, out=out, starts=starts)


S = build()


def spun(t):
    """The drum's turn (in turns) after t seconds: it speeds up for the
    first two seconds, then holds its top speed."""
    ramp = 2.0
    top = SPIN
    return top * (t * t / (2 * ramp) if t < ramp else t - ramp / 2)


def speed(t):
    return SPIN * min(1.0, t / 2.0)


def pose(u, t):
    turn = spun(t)
    S["turn"] = turn
    S["drum"].rotation_euler.y = -math.tau * turn
    # Water leaves once the drum spins fast enough. Each drop leaves the
    # drum's wall at its own place and flies off along the way the wall
    # moves (straight, the drum no longer holding it), then runs down the
    # outer drum to the bottom.
    flying = kit.clamp(speed(t) * 1.4 - 0.4)
    reach = math.sqrt(TUB * TUB - DRUM * DRUM)
    for i, ball in enumerate(S["drops"]):
        start, y = S["starts"][i]
        s = (t * 0.6 + start) % 1.0
        cycle = int(t * 0.6 + start)
        a = math.tau * ((start * 7.3 + cycle * 0.37) % 1.0)
        out = Vector((math.cos(a), 0, math.sin(a)))
        along = Vector((-math.sin(a), 0, math.cos(a)))   # the way the wall moves at a
        if s < 0.3:
            p = C + out * DRUM + along * reach * (s / 0.3)
        else:
            end = out * DRUM + along * reach
            hit = math.atan2(end.z, end.x)
            if hit > math.pi / 2:
                hit -= math.tau
            b = kit.lerp(hit, -math.pi / 2, kit.smoothstep((s - 0.3) / 0.7))
            p = C + Vector((math.cos(b), 0, math.sin(b))) * (TUB - 0.1)
        ball.location = (p.x, y + 0.2, p.z)
        kit.show(ball, (i + 0.5) / DROPS <= flying)
    S["out"].move(t, 0.5, lambda s: "cold", flying)
    return []


def anchors():
    # The drum's turn about y carries a part at angle a (in x and z) to a + turn.
    a = math.tau * S["turn"]
    return {
        "inner drum": C + Vector((-DRUM * 0.7, -0.5, DRUM * 0.7)),
        "outer drum": C + Vector((TUB * 0.72, -0.6, TUB * 0.69)),
        "clothes": C + Vector(((DRUM - 0.3) * math.cos(0.3 + a), 0.3, (DRUM - 0.3) * math.sin(0.3 + a))),
        "water": C + Vector((0.0, 0.2, -TUB + 0.15)),
        "drain pump": PUMP + Vector((0, -0.2, 0)),
    }


OFFSETS = {"inner drum": (-80, -260), "outer drum": (60, -260), "clothes": (200, 120),
           "water": (-220, 200), "drain pump": (120, 220)}

kit.run(pose, anchors, target=(0.0, 0, 2.2), floor_z=0.0, offsets=OFFSETS, zoom=0.85,
        side=(0.25, -1.0, 0.0))
