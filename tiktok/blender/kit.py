"""Shared building blocks for the household model scripts: reading the
parameters, simple parts, a standard set of materials, and the render loop
that moves the camera, writes the frames and records where each labelled
part sits on screen.

A model script does

    import kit
    P = kit.P
    ...build its parts with kit.cylinder(), kit.box(), kit.tube()...
    kit.run(pose, anchors, target, floor_z, offsets=OFFSETS)

where pose(u, t) moves the parts to share u of the beat (t in seconds) and
returns the sound events that start in this frame, and anchors() gives each
labelled part's point in world space, or None while the part is not on show
(its label is then not drawn). Imported from inside Blender only.

Every model also honours the common settings: push (camera distance at the
start and end), tilt_deg (camera height), orbit_deg (turns the camera round
the model from its usual side), highlight (one part in the accent colour)
and look.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import looks  # noqa: E402

P = json.loads(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8").read())
looks.set_look(P)
bpy.ops.wm.read_factory_settings(use_empty=True)


# Motion helpers ----------------------------------------------------------

def clamp(u, lo=0.0, hi=1.0):
    return min(hi, max(lo, u))


def smoothstep(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def window(u, a, b):
    """Share of the way from a to b at u, eased, 0 before and 1 after."""
    return smoothstep((u - a) / max(1e-6, b - a))


def lerp(a, b, u):
    return a + (b - a) * u


def crossed(u, at):
    """True in the one frame where the beat passes share `at`, for a sound."""
    step = 1 / max(1, P["frames"] - 1)
    return u - step < at <= u


def _segments(points, closed):
    n = len(points) if closed else len(points) - 1
    return [(points[i], points[(i + 1) % len(points)]) for i in range(n)]


def along(points, s, closed=True):
    """The point at share s (0 to 1) of the way along a path of Vectors, by
    length; a closed path wraps round, an open one stops at its ends."""
    seg = _segments(points, closed)
    lengths = [(b - a).length for a, b in seg]
    s = s % 1.0 if closed else clamp(s)
    d = s * sum(lengths)
    for (a, b), n in zip(seg, lengths):
        if d <= n:
            return a.lerp(b, d / n if n else 0)
        d -= n
    return seg[-1][1].copy()


def shares(points, closed=True):
    """The share of the path's length at which each point is reached."""
    seg = _segments(points, closed)
    lengths = [(b - a).length for a, b in seg]
    total, out, run = sum(lengths), [0.0], 0.0
    for n in lengths[:-1]:
        run += n
        out.append(run / total)
    return out


# Materials ---------------------------------------------------------------

def materials():
    """The shared palette by part role. Studio keeps these colours and
    finishes; low-poly swaps in its pastel for the role (looks.PASTEL)."""
    m = looks.material
    return {
        "accent": m("accent", (1.0, 0.45, 0.05), 0.2, 0.3, emit=1.5, role="accent"),
        "brass": m("brass", (0.83, 0.55, 0.2), 0.9, 0.3, role="brass"),
        "copper": m("copper", (0.78, 0.4, 0.25), 0.9, 0.3, role="copper"),
        "steel": m("steel", (0.66, 0.68, 0.72), 0.9, 0.25, role="steel"),
        "dark": m("dark steel", (0.3, 0.32, 0.36), 1.0, 0.35, role="dark"),
        "nickel": m("nickel", (0.8, 0.8, 0.78), 1.0, 0.2, role="nickel"),
        "plastic": m("plastic", (0.86, 0.86, 0.84), 0.0, 0.4, role="plastic"),
        "black": m("black plastic", (0.05, 0.05, 0.06), 0.0, 0.45, role="black"),
        "glass": m("glass", (0.75, 0.85, 0.95), 0.0, 0.05, role="glass", alpha=0.22),
        "hot": m("hot", (1.0, 0.18, 0.08), 0.0, 0.4, emit=2.5, role="hot"),
        "cold": m("cold", (0.15, 0.5, 1.0), 0.0, 0.4, emit=2.5, role="cold"),
        "glow": m("glow", (1.0, 0.85, 0.45), 0.0, 0.4, emit=6.0, role="glow"),
        "signal": m("signal", (0.25, 1.0, 0.45), 0.0, 0.4, emit=4.0, role="signal"),
    }


def glow(mat, amount):
    """Fade a glowing material between dark (0) and its full glow (1)."""
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = (
        mat["emit"] * clamp(amount))


def own(role, name):
    """A copy of a palette material that one part can fade on its own."""
    m = MAT[role].copy()
    m.name = name
    return m


MAT = materials()
ACCENT = MAT["accent"]


def pick(part, role):
    """The material for a part: the accent if it is the highlighted part."""
    return ACCENT if P.get("highlight") == part else MAT[role]


# Parts -------------------------------------------------------------------

def dress(ob, mat):
    """Give the whole object one material. A boolean cut leaves an empty
    material slot behind, and faces on an empty slot render plain grey."""
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.material_index = 0
    return ob


def finish(ob, mat, bevel=0.02):
    dress(ob, mat)
    looks.finish(ob, bevel)
    return ob


AXES = {"z": (0, 0, 0), "x": (0, math.pi / 2, 0), "y": (math.pi / 2, 0, 0)}


def cylinder(name, radius, depth, loc, axis="z", verts=96, radius2=None):
    """A cylinder, or a cone frustum when radius2 is given."""
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=looks.sides(verts), radius=radius,
                                            depth=depth, location=loc, rotation=AXES[axis])
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=looks.sides(verts), radius1=radius,
                                        radius2=radius2, depth=depth, location=loc,
                                        rotation=AXES[axis])
    ob = bpy.context.active_object
    ob.name = name
    return ob


def box(name, x0, x1, y0, y1, z0, z1):
    """A box between the given planes. Its origin is the world origin, so
    turning or scaling it pivots about (0, 0, 0), not its own centre."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    ob = bpy.context.active_object
    ob.scale = (x1 - x0, y1 - y0, z1 - z0)
    ob.name = name
    bpy.ops.object.transform_apply(scale=True)
    return ob


def sphere(name, radius, loc, segments=48):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=looks.sides(segments),
                                         ring_count=max(4, looks.sides(segments) // 2),
                                         radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    return ob


def torus(name, major, minor, loc, axis="z", segments=96):
    bpy.ops.mesh.primitive_torus_add(major_segments=looks.sides(segments),
                                     minor_segments=max(4, looks.sides(24)),
                                     major_radius=major, minor_radius=minor,
                                     location=loc, rotation=AXES[axis])
    ob = bpy.context.active_object
    ob.name = name
    return ob


def cut(target, cutter, op="DIFFERENCE"):
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target


def cut_front(target, y=0.0):
    """Cut away everything in front of the plane y, so the inside shows."""
    return cut(target, box("front", -50, 50, -50, y, -50, 50))


def tube(name, points, radius, mat, closed=False, smooth=True):
    """A pipe or wire through a list of points."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 0 if looks.low() else 3
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for i, p in enumerate(points):
        spline.points[i].co = (*p, 1)
    spline.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def coil(name, radius, turns, pitch, wire, mat, loc=(0, 0, 0), flat=False):
    """A wire coil round the z axis: a helix, or a flat spiral (flat=True)
    winding out from radius / 4 to radius, like a charging pad's coil."""
    steps = int(turns * (12 if looks.low() else 48))
    pts = []
    for i in range(steps + 1):
        s = i / steps
        a = math.tau * turns * s
        r = lerp(radius * 0.25, radius, s) if flat else radius
        z = 0.0 if flat else pitch * turns * s
        pts.append((loc[0] + r * math.cos(a), loc[1] + r * math.sin(a), loc[2] + z))
    return tube(name, pts, wire, mat)


def parent(children, to):
    """Hang parts on a pivot without moving them: they keep where they were
    built and then follow the pivot."""
    bpy.context.view_layer.update()
    for ob in children:
        ob.parent = to
        ob.matrix_parent_inverse = to.matrix_world.inverted()
    return to


def empty(name, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    return ob


def swarm(name, count, radius, mat, segments=16):
    """count small balls (refrigerant, electrons, droplets, photons) that a
    model moves each frame; one shared mesh keeps a long video fast."""
    base = sphere(name, radius, (0, 0, -100), segments)
    dress(base, mat)
    looks.finish(base, 0)
    obs = [base]
    for _ in range(count - 1):
        ob = base.copy()
        bpy.context.collection.objects.link(ob)
        obs.append(ob)
    return obs


def show(ob, visible):
    ob.hide_render = not visible


class Flow:
    """Balls running along a path, such as refrigerant round its loop or
    electrons along a wire. role(s) names the palette colour a ball wears at
    share s of the path, so one loop can run hot in one stretch and cold in
    the next."""

    def __init__(self, name, path, count, radius, roles, closed=True):
        self.path = [Vector(p) for p in path]
        self.closed, self.count = closed, count
        self.balls = {r: swarm(f"{name} {r}", count, radius, MAT[r]) for r in roles}

    def move(self, t, speed, role, amount=1.0):
        """speed in path lengths a second (negative runs backwards); amount
        is the share of the balls shown, so a flow can start and stop."""
        for i in range(self.count):
            s = (t * speed + i / self.count) % 1.0
            p = along(self.path, s, self.closed)
            want = role(s)
            on = (i + 0.5) / self.count <= amount
            for r, balls in self.balls.items():
                balls[i].location = p
                show(balls[i], on and r == want)


# The render loop -----------------------------------------------------------

def run(pose, anchors, target, floor_z, offsets=None, side=(0.5, -1.0, 0.0), lens=35,
        zoom=1.0, lift=0.0):
    """Render every frame of the beat into P['out'] and write
    anchors.json (each labelled part's screen point per frame),
    offsets.json (where each label sits from its part) and sounds.json.
    zoom scales the push distances, so a model of any size fills the stage
    at the push every topic gives; lift (degrees) raises the camera above
    the topic's tilt for a model best seen from above, such as a flat pad.""" 
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = P["width"], P["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = P["fps"]
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    target = Vector(target)
    looks.stage(target, floor_z)
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.data.lens = lens
    scene.camera = cam
    tilt = math.radians(P.get("tilt_deg", 22) + lift)
    turn = math.radians(P.get("orbit_deg", 0))
    side = Vector(side)
    side.z = 0
    side = side.normalized()
    side = Vector((side.x * math.cos(turn) - side.y * math.sin(turn),
                   side.x * math.sin(turn) + side.y * math.cos(turn), 0))

    frames = P["frames"]
    found, sounds = [], []
    for f in range(frames):
        u = f / max(1, frames - 1)
        t = f / P["fps"]
        for kind in pose(u, t) or ():
            sounds.append([round(t, 3), kind])
        dist = zoom * lerp(P["push"][0], P["push"][1], smoothstep(u))
        cam.location = target + side * dist * math.cos(tilt) + Vector((0, 0, dist * math.sin(tilt)))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        scene.render.filepath = f"{P['out']}/frame_{f + 1:04d}.png"
        bpy.ops.render.render(write_still=True)

        def screen(co):
            v = world_to_camera_view(scene, cam, Vector(co))
            return [round(v.x * P["width"], 1), round((1 - v.y) * P["height"], 1)]
        found.append({part: None if co is None else screen(co) for part, co in anchors().items()})
    out = P["out"]
    with open(f"{out}/offsets.json", "w", encoding="utf-8") as fh:
        json.dump(offsets or {}, fh)
    with open(f"{out}/sounds.json", "w", encoding="utf-8") as fh:
        json.dump(sounds, fh)
    # Written last: cutaway3d takes anchors.json as the sign of a whole render.
    with open(f"{out}/anchors.json", "w", encoding="utf-8") as fh:
        json.dump(found, fh)
