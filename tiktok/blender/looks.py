"""The two 3D looks a Blender model can be rendered in, shared by every
model script so a new model gets both without its own lighting code.

    studio   brushed metals under soft area lights on a dark floor (AgX)
    lowpoly  matte pastel parts with flat-shaded facets, few sides per
             round part, one warm sun on a violet floor (Standard view)

A model script calls set_look(params) first, then builds with sides(),
material(), finish() and stage(). Imported from inside Blender only.
"""
import math

import bpy

LOOK = "studio"
LOOKS = ("studio", "lowpoly")

# Low-poly colours by part role. A model names a role; the studio look keeps
# the metal colour the model gives instead.
PASTEL = {
    "brass": (1.0, 0.66, 0.42),
    "copper": (0.98, 0.5, 0.45),
    "steel": (0.62, 0.86, 0.8),
    "dark": (0.42, 0.5, 0.82),
    "nickel": (0.98, 0.95, 0.88),
    # Saturated orange, as in the studio look, so a highlighted part stands
    # apart from the coral key pins and the peach plug.
    "accent": (1.0, 0.42, 0.04),
    # Roles the household models add: white and black plastic housings,
    # see-through covers, and glowing state colours (heat, cold, light, signal).
    "plastic": (0.97, 0.93, 0.9),
    "black": (0.36, 0.36, 0.5),
    "glass": (0.8, 0.92, 1.0),
    "hot": (1.0, 0.36, 0.3),
    "cold": (0.36, 0.7, 1.0),
    "glow": (1.0, 0.93, 0.55),
    "signal": (0.5, 1.0, 0.62),
}


def set_look(params):
    global LOOK
    LOOK = params.get("look", "studio")
    if LOOK not in LOOKS:
        raise ValueError(f"unknown 3D look {LOOK!r}; expected one of {LOOKS}")


def low():
    return LOOK == "lowpoly"


def sides(n):
    """Sides for a round part: the studio look keeps n, low-poly cuts it to
    an eighth, never fewer than 6, so the facets read as a style."""
    return max(6, n // 8) if low() else n


def material(name, color, metallic, rough, emit=0.0, role=None, alpha=1.0):
    """alpha below 1 makes a see-through part, such as a glass cover, in
    either look; it is blended, so parts behind it still show."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    if low():
        color = PASTEL.get(role, color)
        metallic, rough = 0.0, 0.72
        # A pastel part glows a little in low-poly only for the highlight,
        # so it stands out without blowing out under the Standard view.
        emit = 0.35 if emit else 0.0
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    # Kept so a model can fade a part's glow up and down (kit.glow).
    m["emit"] = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def finish(ob, bevel=0.02):
    """Smooth shading and a small edge bevel for studio; flat facets and no
    bevel for low-poly."""
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if low():
        bpy.ops.object.shade_flat()
    else:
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


def _area(name, loc, target, energy, size, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.active_object
    lt.name = name
    lt.data.energy = energy
    lt.data.size = size
    lt.data.color = color
    lt.rotation_euler = (target - lt.location).to_track_quat("-Z", "Y").to_euler()


def stage(target, floor_z):
    """Lights, world colour, floor and colour management for the look,
    aimed at `target` (a mathutils Vector)."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new(LOOK)
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, floor_z))
    floor = bpy.context.active_object
    if low():
        floor_mat = material("floor", (0.3, 0.26, 0.52), 0.0, 0.9)
        bg.inputs["Color"].default_value = (0.34, 0.3, 0.58, 1)
        bg.inputs["Strength"].default_value = 0.9
        bpy.ops.object.light_add(type="SUN", location=(0, 0, 10))
        sun = bpy.context.active_object
        sun.data.energy = 3.4
        sun.data.angle = math.radians(8)
        sun.data.color = (1.0, 0.94, 0.86)
        sun.rotation_euler = (math.radians(40), math.radians(-25), math.radians(-30))
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    else:
        floor_mat = material("floor", (0.018, 0.02, 0.025), 0.0, 0.45)
        bg.inputs["Color"].default_value = (0.02, 0.022, 0.026, 1)
        _area("key", (5, -9, 8), target, 900, 6)
        _area("rim", (-6, 6, 6), target, 600, 4, (1.0, 0.82, 0.6))
        _area("fill", (-8, -6, 2), target, 250, 8, (0.7, 0.8, 1.0))
        _area("softbox", (3, -6, 12), target, 700, 12, (1.0, 0.97, 0.92))
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    floor.data.materials.append(floor_mat)
    return floor
