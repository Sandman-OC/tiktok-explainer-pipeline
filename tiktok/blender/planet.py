"""Blender side of the 3D planets: one body wearing its real surface map,
lit by a distant sun from the upper left so it shows a day side, a soft
terminator and a night side, turned through one whole spin.

Run by tiktok.planets3d, never by hand:

    blender -b --factory-startup -P planet.py -- params.json

params.json gives body, texture (the map's path), steps (frames in one
turn), size (pixels across), emissive (true for the Sun, which lights
itself), atmosphere (an RGB rim colour, or null) and out (the folder for
spin_0000.png...). Frame k shows the body turned k/steps of a turn, with
the map's centre longitude facing the camera at k = 0, as the flat drawing
does (imagery.sphere).

The camera is orthographic and frames the ball exactly, so the picture
stretches onto the 2D body's circle; the background is transparent.
"""
import json
import math
import sys

import bpy

P = json.loads(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8").read())


def principled(nt):
    return nt.nodes["Principled BSDF"]


def surface(body):
    m = bpy.data.materials.new(body)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(P["texture"])
    tex.interpolation = "Cubic"
    out = nt.nodes["Material Output"]
    if P.get("emissive"):
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.6
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return m
    b = principled(nt)
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55 if body == "earth" else 0.85
    # A faint relief from the map's own brightness, so craters and canyons
    # catch the low light along the terminator.
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25 if body in ("moon", "mercury", "mars") else 0.06
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    atmo = P.get("atmosphere")
    if atmo:
        # The air glows at the limb: a Fresnel-weighted emission added on top.
        # Cubing the facing term keeps the glow to a thin band at the edge.
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*atmo, 1)
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 3.0
        nt.links.new(lw.outputs["Facing"], pw.inputs[0])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 0.9
        nt.links.new(pw.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], em.inputs["Strength"])
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(b.outputs["BSDF"], add.inputs[0])
        nt.links.new(em.outputs["Emission"], add.inputs[1])
        nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    return m


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    try:
        scene.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    size = P["size"]
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("space")
    world.use_nodes = True
    # A trace of light on the night side so the ball still reads against the sky.
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.025, 0.04, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.15
    scene.world = world

    bpy.ops.mesh.primitive_uv_sphere_add(segments=192, ring_count=96, radius=1.0)
    ball = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    ball.data.materials.append(surface(P["body"]))

    # The camera looks along +y.
    bpy.ops.object.camera_add(location=(0, -10, 0), rotation=(math.pi / 2, 0, 0))
    cam = bpy.context.active_object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.0
    scene.camera = cam

    # From the upper left and a little in front of the camera, so about two
    # thirds of the disc is in daylight, like the flat drawing's shading.
    bpy.ops.object.light_add(type="SUN", location=(-7.0, -4.0, 5.0))
    sun = bpy.context.active_object
    sun.data.energy = 4.5
    sun.data.angle = math.radians(0.5)
    sun.rotation_euler = (-sun.location).to_track_quat("-Z", "Y").to_euler()

    steps = P["steps"]
    for k in range(steps):
        # Measured against imagery.sphere: with no turn the ball shows the
        # map's longitude -90 to the camera, so a quarter turn back puts the
        # map's centre there, and turning further back moves the visible
        # centre east, as a growing spin does in the flat drawing.
        ball.rotation_euler = (0, 0, -math.pi / 2 - math.tau * k / steps)
        scene.render.filepath = f"{P['out']}/spin_{k:04d}.png"
        bpy.ops.render.render(write_still=True)
    with open(f"{P['out']}/done.json", "w", encoding="utf-8") as fh:
        json.dump({"steps": steps}, fh)


main()
