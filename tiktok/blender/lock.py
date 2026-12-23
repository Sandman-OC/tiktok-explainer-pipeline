"""Blender side of the 3D cutaway: builds a pin tumbler lock cut in half on
a dark studio floor, slides a key in, turns the plug, and renders each frame
with EEVEE.

Run by tiktok.cutaway3d, never by hand:

    blender -b --factory-startup -P lock.py -- params.json

params.json gives frames, fps, width, height, key ("none", "right" or
"wrong"), insert ([share of the way in at the start, at the end]), turn
(true to turn the plug once the key is in), push (camera distance at the
start and end), tilt_deg, highlight and out (the folder for
frame_0001.png... and anchors.json, where each labelled part sits on screen
in every frame).

The lock's axis runs along x with the key entering from +x; z is up. The
front half (y < 0) is cut away so the pins show.
"""
import json
import math
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

P = json.loads(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8").read())

PLUG_R = 1.0                      # the shear line is the plug's top, z = PLUG_R
PLUG_X = (-2.2, 2.0)              # back and front faces of the plug
PINS_X = [-1.6 + 0.8 * i for i in range(5)]
PIN_R = 0.17
KEY_PINS = [0.9, 0.55, 1.1, 0.7, 0.95]   # key pin lengths, so the right key's cuts sit at PLUG_R - length
DRIVER = 0.8                       # driver pin length
TOWER_TOP = 3.2                    # top of the pin holes, where the springs push from
REST = -0.35                       # where a key pin's bottom rests with no key under it
KEY_TIP = -2.1                     # the key tip's x when fully in
KEY_END = 2.5                      # where the blade meets the bow
KEY_BOTTOM = -0.55
KEY_T = 0.22                       # key thickness
OUT = 4.1                          # how far the key sits out of the lock before it slides in
WRONG = [0.4, 1.05, 0.5, 1.1, 0.45]  # pin lengths the wrong key was cut for


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, metallic, rough, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def dress(ob, mat):
    """Give the whole object one material. A boolean cut leaves an empty
    material slot behind, and faces on an empty slot render plain grey."""
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.material_index = 0


def cylinder(name, radius, depth, loc, axis="z", verts=96):
    rot = {"z": (0, 0, 0), "x": (0, math.pi / 2, 0), "y": (math.pi / 2, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    return ob


def box(name, x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    ob = bpy.context.active_object
    ob.scale = (x1 - x0, y1 - y0, z1 - z0)
    ob.name = name
    bpy.ops.object.transform_apply(scale=True)
    return ob


def cut(target, cutter, keep=False):
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if not keep:
        bpy.data.objects.remove(cutter, do_unlink=True)


def front_half():
    return box("front", -9, 9, -9, 0, -9, 9)


def smooth(ob, bevel=0.02):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    except RuntimeError:
        bpy.ops.object.shade_smooth()
    if bevel:
        bev = ob.modifiers.new("edge", "BEVEL")
        bev.width = bevel
        bev.segments = 3
        bev.limit_method = "ANGLE"
    ob.select_set(False)


def key_cuts():
    return {"right": KEY_PINS, "wrong": WRONG}.get(P.get("key", "none"))


def key_top(x, lengths):
    """Height of the key's top edge at x along a fully inserted key: a ramp
    up from the tip, then a V-shaped cut under each pin, deep enough to bring
    that pin's top to the shear line."""
    h = min(0.48, -0.35 + 1.2 * (x - KEY_TIP))
    for px, length in zip(PINS_X, lengths):
        h = min(h, PLUG_R - length + max(0.0, abs(x - px) - 0.08) * 1.4)
    return h


def build_key(lengths, mat):
    xs = [KEY_TIP + i * (KEY_END - KEY_TIP) / 160 for i in range(161)]
    outline = [(KEY_TIP, KEY_BOTTOM)] + [(x, key_top(x, lengths)) for x in xs] + [(KEY_END, KEY_BOTTOM)]
    n = len(outline)
    verts = [(x, -KEY_T / 2, z) for x, z in outline] + [(x, KEY_T / 2, z) for x, z in outline]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    mesh = bpy.data.meshes.new("key")
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    blade = bpy.data.objects.new("key", mesh)
    bpy.context.collection.objects.link(blade)
    bow = cylinder("bow", 1.05, KEY_T, (KEY_END + 0.95, 0, -0.05), axis="y")
    cut(bow, cylinder("bow hole", 0.3, 1, (KEY_END + 1.45, 0, -0.05), axis="y", verts=48))
    for ob in (blade, bow):
        dress(ob, mat)
        smooth(ob, 0.015)
    bow.parent = blade
    return blade


def helix(name, mat, turns=9, radius=0.15, wire=0.035):
    """A spring one unit long hanging down from its origin, scaled in z each
    frame to the gap between the driver pin and the top of its hole."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = wire
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    steps = turns * 24
    spline.points.add(steps)
    for i in range(steps + 1):
        a = math.tau * turns * i / steps
        spline.points[i].co = (radius * math.cos(a), radius * math.sin(a), -i / steps, 1)
    ob = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def build():
    hl = P.get("highlight")
    accent = material("accent", (1.0, 0.45, 0.05), 0.2, 0.3, emit=1.5)

    def pick(part, mat):
        return accent if hl == part else mat
    brass = material("brass", (0.83, 0.55, 0.2), 0.9, 0.3)
    copper = material("copper", (0.78, 0.4, 0.25), 0.9, 0.3)
    steel = material("steel", (0.66, 0.68, 0.72), 0.9, 0.25)
    dark = material("dark steel", (0.3, 0.32, 0.36), 1.0, 0.35)
    nickel = material("nickel", (0.8, 0.8, 0.78), 1.0, 0.2)

    # Housing: a round body with a tower on top for the pin holes, the plug's
    # hole bored through, and the front half cut away.
    x0, x1 = PLUG_X[0] - 0.1, PLUG_X[1]
    body = cylinder("housing", 1.5, x1 - x0, ((x0 + x1) / 2, 0, 0), axis="x")
    tower = box("tower", x0, x1 - 0.3, -0.6, 0.6, 0.5, TOWER_TOP + 0.35)
    for ob in (body, tower):
        cut(ob, cylinder("bore", PLUG_R + 0.02, 9, (0, 0, 0), axis="x"))
        for px in PINS_X:
            cut(ob, cylinder("hole", PIN_R + 0.03, TOWER_TOP, (px, 0, TOWER_TOP / 2), verts=48))
        cut(ob, front_half())
        dress(ob, pick("housing", dark))
        smooth(ob)

    # Plug and everything that turns with it, around the lock's axis.
    turner = bpy.data.objects.new("turner", None)
    bpy.context.collection.objects.link(turner)
    plug = cylinder("plug", PLUG_R, PLUG_X[1] - PLUG_X[0], ((PLUG_X[0] + PLUG_X[1]) / 2, 0, 0), axis="x")
    cut(plug, box("keyway", PLUG_X[0] + 0.15, 9, -0.14, 0.14, KEY_BOTTOM - 0.05, 0.55))
    for px in PINS_X:
        cut(plug, cylinder("hole", PIN_R + 0.03, 3, (px, 0, PLUG_R), verts=48))
    cut(plug, front_half())
    dress(plug, pick("plug", brass))
    smooth(plug)
    plug.parent = turner

    key_pins, drivers, springs = [], [], []
    for px, length in zip(PINS_X, KEY_PINS):
        kp = cylinder("key pin", PIN_R, length, (px, 0, 0), verts=48)
        dress(kp, pick("key pins", copper))
        smooth(kp, 0.01)
        kp.parent = turner
        key_pins.append(kp)
        dp = cylinder("driver pin", PIN_R, DRIVER, (px, 0, 0), verts=48)
        dress(dp, pick("driver pins", steel))
        smooth(dp, 0.01)
        drivers.append(dp)
        sp = helix("spring", pick("springs", steel))
        sp.location = (px, 0, TOWER_TOP)
        springs.append(sp)

    key = None
    lengths = key_cuts()
    if lengths:
        key = build_key(lengths, pick("key", nickel))
        key.parent = turner

    # The shear line, drawn on the cut face where the plug meets the housing.
    line = box("shear line", PLUG_X[0] - 0.1, PLUG_X[1], -0.08, -0.02, PLUG_R - 0.035, PLUG_R + 0.035)
    dress(line, material("line", (1.0, 0.45, 0.05), 0.0, 0.4, emit=6.0))
    line.hide_render = hl != "shear line"

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -1.6))
    dress(bpy.context.active_object, material("floor", (0.018, 0.02, 0.025), 0.0, 0.45))
    return turner, key, key_pins, drivers, springs, lengths


def lights(target):
    def area(name, loc, energy, size, color=(1, 1, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.active_object
        lt.name = name
        lt.data.energy = energy
        lt.data.size = size
        lt.data.color = color
        lt.rotation_euler = (target - lt.location).to_track_quat("-Z", "Y").to_euler()
    area("key", (5, -9, 8), 900, 6)
    area("rim", (-6, 6, 6), 600, 4, (1.0, 0.82, 0.6))
    area("fill", (-8, -6, 2), 250, 8, (0.7, 0.8, 1.0))
    area("softbox", (3, -6, 12), 700, 12, (1.0, 0.97, 0.92))
    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.022, 0.026, 1)
    bpy.context.scene.world = world


def smoothstep(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def motion(u):
    """(how far the key is in, 0 out to 1 home; plug turn in radians) at
    share u of the beat. With turn set and the key still to go in, the key
    slides in over the first 60% and the plug turns over the rest."""
    a, b = P.get("insert", [1, 1])
    turning = bool(P.get("turn")) and P.get("key") == "right"
    slide_end = 0.6 if (turning and a < b) else 1.0
    ins = a + (b - a) * smoothstep(u / slide_end)
    turn = 0.0
    if turning:
        start = slide_end if a < b else 0.15
        turn = math.radians(60) * smoothstep((u - start) / max(0.05, 0.85 - start))
    return ins, turn


def main():
    clear()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = P["width"], P["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = P["fps"]
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    turner, key, key_pins, drivers, springs, lengths = build()
    target = Vector((0.4, 0, 0.9))
    lights(target)
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.data.lens = 35
    scene.camera = cam
    tilt = math.radians(P.get("tilt_deg", 22))
    # Seen from the front and a little from the key's side, so the lock's
    # length foreshortens enough to fit a tall frame.
    side = Vector((0.5, -1.0, 0.0)).normalized()

    frames = P["frames"]
    anchors = []
    for f in range(frames):
        u = f / max(1, frames - 1)
        ins, turn = motion(u)
        offset = (1 - ins) * OUT
        turner.rotation_euler = (turn, 0, 0)
        if key:
            key.location = (offset, 0, 0)
        for px, kp, dp, sp, length in zip(PINS_X, key_pins, drivers, springs, KEY_PINS):
            bottom = REST
            xk = px - offset
            if lengths and KEY_TIP <= xk <= KEY_END:
                bottom = max(REST, key_top(xk, lengths))
            kp.location = (px, 0, bottom + length / 2)
            # A turned plug carries its key pins round; the driver stays in
            # the housing, resting on the plug's top at the shear line.
            dtop_base = PLUG_R if turn > 0.01 else bottom + length
            dp.location = (px, 0, dtop_base + DRIVER / 2)
            sp.scale = (1, 1, max(0.2, TOWER_TOP - (dtop_base + DRIVER)))
        ease = smoothstep(u)
        dist = P["push"][0] + (P["push"][1] - P["push"][0]) * ease
        cam.location = target + side * dist * math.cos(tilt) + Vector((0, 0, dist * math.sin(tilt)))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.view_layer.update()
        scene.render.filepath = f"{P['out']}/frame_{f + 1:04d}.png"
        bpy.ops.render.render(write_still=True)

        def screen(co):
            v = world_to_camera_view(scene, cam, co)
            return [round(v.x * P["width"], 1), round((1 - v.y) * P["height"], 1)]
        mid = 2
        anchors.append({
            "plug": screen(turner.matrix_world @ Vector((-1.2, 0, -0.75))),
            "housing": screen(Vector((-2.0, 0, 2.6))),
            "pins": screen(Vector((PINS_X[mid], 0, PLUG_R))),
            "key pins": screen(key_pins[mid].matrix_world @ Vector((0, 0, 0))),
            "driver pins": screen(drivers[mid].matrix_world @ Vector((0, 0, 0))),
            "springs": screen(springs[mid].matrix_world @ Vector((0, 0, -0.5))),
            "shear line": screen(Vector((PLUG_X[0], 0, PLUG_R))),
            "key": screen(key.matrix_world @ Vector((KEY_END + 0.95, 0, 0.9)) if key else Vector((OUT, 0, 0))),
        })
    with open(f"{P['out']}/anchors.json", "w", encoding="utf-8") as fh:
        json.dump(anchors, fh)


main()
