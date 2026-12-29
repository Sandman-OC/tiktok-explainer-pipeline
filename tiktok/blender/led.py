"""An LED and, beside it, its chip blown up: current pushes electrons up
through the chip's n-type layer and holes down through its p-type layer;
where the two layers meet, at the junction, each electron drops into a
hole and gives off its energy as a photon of light.

Light-emitting diode (Wikipedia): "Electrons in the semiconductor recombine
with electron holes, thereby releasing energy in the form of photons. The
color of the light (corresponding to the energy of the photons) is
determined by the energy required for electrons to cross the band gap of
the semiconductor." "No current flows and no light is emitted if voltage is
applied in the reverse direction." Light-emitting diode physics
(Wikipedia): "The p-n junction in any direct band gap material emits light
when electric current flows through it".

Settings (besides kit.py's common ones): on (current flows, default true),
reverse (the battery the wrong way round: nothing moves and no light),
colour ("red", the default, "green" or "blue": the light's colour, which
the chip's material sets).
Labels: LED, chip, p-type layer, n-type layer, junction, electrons, holes,
light.

z is up; the blown-up chip stands to the right of the LED.
"""
import math
import os
import random
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
LIT = P.get("on", True) and not P.get("reverse", False)
COLOURS = {"red": ((1.0, 0.12, 0.08), "hot"), "green": ((0.2, 1.0, 0.3), "signal"),
           "blue": ((0.15, 0.35, 1.0), "cold")}
RGB, ROLE = COLOURS.get(P.get("colour", "red"), COLOURS["red"])

LED_X = -2.5
DIE = Vector((LED_X, 0.0, 1.45))      # the real chip, in its cup
X0, X1, Y0, Y1 = 0.4, 3.2, -0.9, 0.9  # the blown-up chip's sides
N0, J, P1 = 0.5, 1.6, 2.7             # its bottom, junction and top
PAIRS = 14


def build():
    m = kit.MAT
    led = []
    lens_mat = kit.looks.material("epoxy", tuple(0.6 + 0.4 * c for c in RGB), 0.0, 0.05, role=ROLE, alpha=0.3)
    body = kit.cylinder("epoxy", 0.55, 1.2, (LED_X, 0, 1.6))
    dome = kit.sphere("dome", 0.55, (LED_X, 0, 2.2))
    rim = kit.cylinder("rim", 0.65, 0.12, (LED_X, 0, 1.06))
    for ob in (body, dome, rim):
        kit.finish(ob, kit.ACCENT if P.get("highlight") == "LED" else lens_mat, 0)
    anode = kit.tube("anode", [(LED_X + 0.22, 0, 0.0), (LED_X + 0.22, 0, 1.55)], 0.05, m["steel"])
    cathode = kit.tube("cathode", [(LED_X - 0.22, 0, 0.35), (LED_X - 0.22, 0, 1.3)], 0.05, m["steel"])
    cup = kit.cylinder("cup", 0.12, 0.18, (LED_X - 0.12, 0, 1.38), radius2=0.24)
    kit.finish(cup, m["steel"], 0)
    chip_mat = kit.own(ROLE, "chip")
    chip_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*RGB, 1)
    chip = kit.box("chip", LED_X - 0.2, LED_X - 0.04, -0.08, 0.08, 1.42, 1.5)
    kit.finish(chip, kit.ACCENT if P.get("highlight") == "chip" else chip_mat, 0)
    wire = kit.tube("bond wire", [(LED_X - 0.12, 0, 1.5), (LED_X + 0.05, 0, 1.75), (LED_X + 0.22, 0, 1.55)],
                    0.012, m["brass"])
    led += [anode, cathode, wire]
    for ob in led:
        kit.looks.finish(ob, 0)
    # Lines from the real chip to the blown-up one, to say it is the same part.
    zoom_mat = kit.looks.material("zoom lines", (0.7, 0.75, 0.8), 0.0, 0.5, role="glass", alpha=0.35)
    for x, z in ((X0, N0), (X0, P1)):
        kit.looks.finish(kit.tube("zoom line", [(LED_X - 0.04, 0, 1.46 + (z - J) * 0.05), (x, Y0, z)],
                                  0.01, zoom_mat), 0)

    n_mat = kit.looks.material("n-type", (0.35, 0.5, 0.85), 0.0, 0.35, role="cold", alpha=0.3)
    p_mat = kit.looks.material("p-type", (0.9, 0.55, 0.4), 0.0, 0.35, role="copper", alpha=0.3)
    n_layer = kit.box("n-type layer", X0, X1, Y0, Y1, N0, J - 0.06)
    p_layer = kit.box("p-type layer", X0, X1, Y0, Y1, J + 0.06, P1)
    kit.finish(n_layer, kit.ACCENT if P.get("highlight") == "n-type layer" else n_mat, 0.02)
    kit.finish(p_layer, kit.ACCENT if P.get("highlight") == "p-type layer" else p_mat, 0.02)
    junction_mat = kit.own(ROLE, "junction")
    junction_mat.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*RGB, 1)
    junction = kit.box("junction", X0, X1, Y0, Y1, J - 0.06, J + 0.06)
    kit.finish(junction, kit.ACCENT if P.get("highlight") == "junction" else junction_mat, 0)
    for z0, z1 in ((N0 - 0.12, N0), (P1, P1 + 0.12)):
        kit.finish(kit.box("contact", X0 + 0.2, X1 - 0.2, Y0 + 0.2, Y1 - 0.2, z0, z1), m["nickel"], 0.01)

    electrons = kit.swarm("electrons", PAIRS, 0.09, kit.pick("electrons", "cold"))
    holes = []
    hole_mat = kit.pick("holes", "plastic")
    for k in range(PAIRS):
        ring = kit.torus("holes", 0.08, 0.025, (0, 0, -100), axis="y", segments=16)
        kit.finish(ring, hole_mat, 0)
        holes.append(ring)
    photon_mat = kit.looks.material("light", RGB, 0.0, 0.3, emit=8.0, role=ROLE)
    photons = kit.swarm("light", PAIRS, 0.07, kit.ACCENT if P.get("highlight") == "light" else photon_mat)
    rng = random.Random(11)
    spots = []
    for _ in range(PAIRS):
        a = rng.uniform(0.25, math.pi - 0.25)
        spots.append((rng.uniform(X0 + 0.25, X1 - 0.25), rng.uniform(-0.4, 0.4), rng.random(),
                      Vector((math.cos(a) * 0.8, -0.6, math.sin(a))).normalized()))
    return dict(electrons=electrons, holes=holes, photons=photons, spots=spots,
                chip_mat=chip_mat, junction_mat=junction_mat)


S = build()


def pose(u, t):
    kit.glow(S["chip_mat"], 1.0 if LIT else 0.0)
    kit.glow(S["junction_mat"], 0.35 if LIT else 0.0)
    for i in range(PAIRS):
        x, y, start, out = S["spots"][i]
        s = (t * 0.45 + start) % 1.0 if LIT else 0.15 + 0.3 * start
        meet = kit.smoothstep(min(s, 0.5) / 0.5)
        e = S["electrons"][i]
        h = S["holes"][i]
        e.location = (x, y, kit.lerp(N0 + 0.15, J, meet))
        h.location = (x, y, kit.lerp(P1 - 0.15, J, meet))
        # They meet at the junction and are gone; a photon leaves from there.
        kit.show(e, s < 0.5)
        kit.show(h, s < 0.5)
        ph = S["photons"][i]
        ph.location = Vector((x, y, J)) + out * 3.2 * kit.clamp((s - 0.5) / 0.5)
        kit.show(ph, LIT and s >= 0.5)
    return []


def anchors():
    return {
        "LED": Vector((LED_X - 0.45, -0.3, 2.3)),
        "chip": DIE + Vector((-0.12, -0.1, 0.0)),
        "p-type layer": Vector((X1, Y0, P1 - 0.3)),
        "n-type layer": Vector((X1, Y0, N0 + 0.3)),
        "junction": Vector((X0, Y0, J)),
        "electrons": Vector((X0 + 0.7, Y0, (N0 + J) / 2)),
        "holes": Vector((X0 + 0.7, Y0, (J + P1) / 2)),
        "light": Vector((X0 + 1.2, Y0, P1 + 0.9)),
    }


OFFSETS = {"LED": (-40, -240), "chip": (-150, 220), "p-type layer": (160, -120), "n-type layer": (160, 150),
           "junction": (-200, 130), "electrons": (-60, 230), "holes": (-220, -40), "light": (0, -140)}

kit.run(pose, anchors, target=(0.3, 0, 1.6), floor_z=0.0, offsets=OFFSETS, zoom=1.0,
        side=(0.2, -1.0, 0.0))
