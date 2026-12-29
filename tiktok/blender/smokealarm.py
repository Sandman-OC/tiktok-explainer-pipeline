"""A smoke alarm with its cover off, seen from above, in one of its two
kinds.

photo (the default): an optical chamber. The light source shines across
the chamber, away from the light sensor, so in clean air the sensor sees
nothing. Smoke drifting in through the baffles scatters some of the light
onto the sensor, and the alarm sounds.

ion: an ionisation chamber. A tiny radioactive source ionises the air
between two electrodes, so a small current flows. Smoke sticks to the
ions, fewer of them reach the electrodes, the current drops, and the alarm
sounds.

Smoke detector (Wikipedia): "In other types, typically chamber types, the
light source is directed away from the detector, and detects no reflected
light in the absence of particles. However, once the air in the chamber
contains particles (smoke or dust), the light is scattered with some of it
reflected back to the detector, triggering the alarm." "An ionization
smoke detector uses a radioisotope, typically americium-241, to ionize
air; a difference in current due to the presence of smoke is detected and
an alarm is generated." "There is a potential difference (voltage) between
pairs of electrodes in the chambers; the electrical charge on the ions
allows an electric current to flow."

Settings (besides kit.py's common ones): kind ("photo" or "ion"), smoke
(true, the default: smoke drifts in from a third of the way through the
beat and sets the alarm off; false: clean air, no alarm).
Labels, photo: light source, light sensor, light beam, chamber, smoke,
alarm. Labels, ion: radioactive source, electrodes, ions, current, smoke,
alarm.

z is up; the alarm lies face up with its cover (z above the chamber) cut
away.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402

P = kit.P
KIND = P.get("kind", "photo")
SMOKE = P.get("smoke", True)
Z = 0.45                       # the height light and ions travel at
CH = 0.95                      # chamber radius
ALARM = 0.62                   # share of the beat when the alarm goes off
LED = Vector((-0.72, 0.0, Z))
SENSOR = Vector((0.3, 0.68, Z))


def build():
    m = kit.MAT
    body = kit.cylinder("body", 2.2, 0.75, (0, 0, 0.375), radius2=2.0)
    kit.cut(body, kit.cylinder("tray", 2.05, 0.7, (0, 0, 0.5 + 0.12)))
    kit.finish(body, kit.pick("body", "plastic"), 0.04)
    board = kit.cylinder("board", 2.0, 0.06, (0, 0, 0.18))
    kit.finish(board, kit.looks.material("board", (0.05, 0.35, 0.15), 0.0, 0.5, role="steel"), 0)
    horn = kit.cylinder("alarm", 0.45, 0.12, (1.25, -0.85, 0.27), verts=48)
    horn_mat = kit.own("hot", "alarm")
    kit.finish(horn, kit.ACCENT if P.get("highlight") == "alarm" else horn_mat, 0.02)
    battery = kit.box("battery", -1.6, -0.6, -1.5, -1.0, 0.21, 0.55)
    kit.finish(battery, m["dark"], 0.03)
    out = dict(horn=horn, horn_mat=horn_mat)

    if KIND == "photo":
        # The chamber: a black ring of baffles that lets smoke in but not room light.
        for k in range(14):
            a = math.tau * k / 14
            b = kit.box("chamber", -0.05, 0.05, -0.22, 0.22, 0.21, 0.72)
            b.location = (CH * math.cos(a), CH * math.sin(a), 0)
            b.rotation_euler = (0, 0, a + 0.6)
            kit.finish(b, kit.pick("chamber", "black"), 0.01)
        led = kit.cylinder("light source", 0.09, 0.22, LED, axis="x", verts=24)
        kit.finish(led, kit.pick("light source", "nickel"), 0.01)
        sensor = kit.box("light sensor", -0.12, 0.12, -0.06, 0.06, -0.12, 0.12)
        sensor.location = SENSOR
        sensor.rotation_euler = (0, 0, math.atan2(-SENSOR.y, -SENSOR.x) + math.pi / 2)
        sensor_mat = kit.own("signal", "sensor")
        kit.finish(sensor, kit.ACCENT if P.get("highlight") == "light sensor" else sensor_mat, 0.01)
        beam_mat = kit.looks.material("beam", (1.0, 0.3, 0.3), 0.0, 0.4, emit=3.0, role="hot", alpha=0.55)
        beam = kit.cylinder("light beam", 0.06, 1.4, (LED.x + 0.81, 0, Z), axis="x", verts=16)
        kit.finish(beam, beam_mat, 0)
        trap = kit.box("light trap", 0.8, 0.92, -0.15, 0.15, 0.21, 0.72)
        kit.finish(trap, m["black"], 0.01)
        rays = [kit.tube("scatter", [(0, 0, Z), SENSOR], 0.012, beam_mat) for _ in range(8)]
        out.update(sensor_mat=sensor_mat, rays=rays)
    else:
        can = kit.cylinder("chamber", CH, 0.55, (0, 0, 0.48))
        kit.cut(can, kit.cylinder("hollow", CH - 0.05, 0.6, (0, 0, 0.55)))
        kit.finish(can, kit.pick("chamber", "steel"), 0.01)
        for x in (-0.6, 0.6):
            plate = kit.box("electrodes", x - 0.04, x + 0.04, -0.55, 0.55, 0.25, 0.72)
            kit.finish(plate, kit.pick("electrodes", "copper"), 0.01)
        source = kit.cylinder("radioactive source", 0.12, 0.08, (0, 0, 0.26), verts=24)
        kit.finish(source, kit.pick("radioactive source", "nickel"), 0.01)
        ions = [kit.Flow("ions", [Vector((-0.55, y, Z)), Vector((0.55, y, Z))], 3, 0.045,
                         ("cold", "hot"), closed=False) for y in (-0.4, -0.2, 0.0, 0.2, 0.4)]
        meter = kit.box("current", -1.6, 0.0, 1.05, 1.2, 0.25, 0.3)
        meter_mat = kit.own("signal", "current")
        kit.finish(meter, meter_mat, 0)
        out.update(ions=ions, meter=meter, meter_mat=meter_mat)

    smoke_mat = kit.looks.material("smoke", (0.55, 0.55, 0.58), 0.0, 0.8, role="black", alpha=0.6)
    out["smoke"] = kit.swarm("smoke", 30, 0.06, smoke_mat)
    return out


S = build()


def smoke_point(i, t):
    """Smoke drifts in from the -y side through the baffles and swirls
    round the chamber."""
    a = i * 2.39996
    r = CH * 0.85 * math.sqrt(((i * 0.618) % 1.0))
    swirl = t * 0.5
    inside = Vector((r * math.cos(a + swirl), r * math.sin(a + swirl), Z + 0.12 * math.sin(i)))
    return inside


def pose(u, t):
    density = kit.window(u, 0.3, 0.6) if SMOKE else 0.0
    count = len(S["smoke"])
    for i, puff in enumerate(S["smoke"]):
        start = Vector((0.4 * math.sin(i), -2.6, Z + 0.1))
        enter = kit.window(u, 0.3 + 0.25 * i / count, 0.45 + 0.25 * i / count)
        puff.location = start.lerp(smoke_point(i, t), enter)
        kit.show(puff, SMOKE and enter > 0.0)
    alarm = SMOKE and u >= ALARM
    if KIND == "photo":
        # A ray to the sensor from each smoke particle crossing the beam.
        lit = 0
        rays = iter(S["rays"])
        for puff in S["smoke"]:
            p = Vector(puff.location)
            if not puff.hide_render and abs(p.y) < 0.12 and LED.x < p.x < 0.8:
                ray = next(rays, None)
                if ray:
                    sp = ray.data.splines[0].points
                    sp[0].co = (*p, 1)
                    kit.show(ray, True)
                    lit += 1
        for ray in rays:
            kit.show(ray, False)
        kit.glow(S["sensor_mat"], min(1.0, lit / 3) if SMOKE else 0.0)
    else:
        # Clean air: ions cross freely. Smoke: most of them are caught.
        flowing = 1.0 - 0.8 * density
        for f in S["ions"]:
            f.move(t, 0.8, lambda s: "cold", flowing)
        # The bar keeps its left end at x = -1.6; a box scales about the origin.
        S["meter"].scale = (max(0.05, flowing), 1, 1)
        S["meter"].location.x = -1.6 * (1 - max(0.05, flowing))
    flash = alarm and (t * 3) % 1.0 < 0.5
    kit.glow(S["horn_mat"], 1.0 if flash else 0.0)
    return ["chime"] if SMOKE and kit.crossed(u, ALARM) else []


def anchors():
    out = {"alarm": Vector((1.25, -0.85, 0.35)), "smoke": Vector((-0.3, -0.55, Z)),
           "chamber": Vector((CH * math.cos(2.4), CH * math.sin(2.4), 0.72))}
    if KIND == "photo":
        out.update({"light source": LED, "light sensor": SENSOR, "light beam": Vector((0.3, 0, Z))})
    else:
        out.update({"radioactive source": Vector((0, 0, 0.3)), "electrodes": Vector((0.6, 0.5, 0.72)),
                    "ions": Vector((0.2, 0.2, Z)), "current": Vector((-1.0, 1.1, 0.3))})
    return out


OFFSETS = {"alarm": (120, 220), "smoke": (-160, 300), "chamber": (-160, -220),
           "light source": (-200, 140), "light sensor": (120, -240), "light beam": (200, -120),
           "radioactive source": (-60, 250), "electrodes": (160, -220), "ions": (220, 40),
           "current": (-80, -220)}

kit.run(pose, anchors, target=(0.0, 0, 0.3), floor_z=0.0, offsets=OFFSETS, zoom=0.62, lift=30,
        side=(0.1, -1.0, 0.0))
