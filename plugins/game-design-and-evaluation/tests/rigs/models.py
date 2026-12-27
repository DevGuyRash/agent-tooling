"""Small models that a set-up has to deal with, made in the open scene, and a way to tell whether a scene is still what it was."""

import math
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np


def fresh(fps=24):
    """An empty scene that draws with the processor, as on a server."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", "CPU", 4, False
    scene.render.fps = fps
    scene.view_settings.view_transform = "Standard"
    return scene


def paint(name, colour=(0.5, 0.5, 0.5), metal=0.0, glow=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    look = material.node_tree.nodes["Principled BSDF"].inputs
    look["Base Color"].default_value, look["Metallic"].default_value, look["Roughness"].default_value = (*colour, 1), metal, 1.0
    look["Emission Color"].default_value, look["Emission Strength"].default_value = (*colour, 1), glow
    return material


def box(name, size, at=(0, 0, 0), material=None):
    """at: the middle of its foot."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(at[0], at[1], at[2] + size[2] / 2))
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    ob.data.materials.append(material or paint(name))
    bpy.context.view_layer.update()
    return ob


def figure(facing=0.0):
    """Somebody 1.8 m tall whose bones move him. facing: degrees round from the front that his nose points to."""
    skin, dark = paint("skin", (0.6, 0.4, 0.3)), paint("dark", (0.02, 0.02, 0.02))
    body = box("Body", (0.5, 0.3, 1.45), material=paint("cloth", (0.1, 0.2, 0.5)))
    head = box("Head", (0.24, 0.24, 0.3), (0, 0, 1.5), skin)
    turn = math.radians(facing)
    way = Vector((math.sin(turn), -math.cos(turn), 0))
    aside = Vector((math.cos(turn), math.sin(turn), 0))
    eyes = [box(f"Eye.{side}", (0.04, 0.04, 0.04), way * 0.13 + aside * 0.05 * sign + Vector((0, 0, 1.66)), dark) for side, sign in (("L", 1), ("R", -1))]
    return [body, head, *eyes]


def sheet(name, points, faces, material=None):
    """A surface told point by point."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, point)) for point in points], [], faces)
    mesh.materials.append(material or paint(name))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    return ob


def cartoon():
    """A white block in an ink outline as games draw it: a black shell round it, turned inside out, whose far side is all one sees of it."""
    block, ink = box("Block", (1, 1, 1), material=paint("white", (0.8, 0.8, 0.8))), paint("ink", (0, 0, 0))
    ink.use_backface_culling = True
    shell = box("Outline", (1.06, 1.06, 1.06), (0, 0, -0.03), ink)
    shell.data.flip_normals()
    return [block, shell]


def nod(ob, name, frames, by, back=True):
    """Give something a movement of its own, up by so much and, unless told otherwise, back."""
    act(ob, name, {0: (0, 0, 0), frames / 2: (0, 0, by), frames: (0, 0, 0 if back else by)})


def act(ob, name, keys):
    """Give something a movement of its own on a track, as a game file has it. keys: how far from where it stands it is, for some of the frames."""
    start = ob.location.copy()
    ob.animation_data_create()
    ob.animation_data.action = None
    for frame, off in keys.items():
        ob.location = start + Vector(off)
        ob.keyframe_insert("location", frame=frame)
    action, slot = ob.animation_data.action, ob.animation_data.action_slot
    action.name = name
    ob.animation_data.action = None
    track = ob.animation_data.nla_tracks.new()
    track.name, track.mute = name, True
    strip = track.strips.new(name, 0, action)
    strip.action_slot = slot
    ob.location = start
    bpy.context.view_layer.update()


def picture():
    """What a person would get, as amounts of light from the top down."""
    return covered()[:, :, :3]


def covered():
    """The same with how much of each dot is covered as a fourth number, and the rest see-through."""
    scene = bpy.context.scene
    path = str(Path(bpy.app.tempdir, "seen.exr"))
    scene.render.filepath, scene.render.image_settings.file_format, scene.render.image_settings.color_mode = path, "OPEN_EXR", "RGBA"
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path, check_existing=False)
    dots = np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)[::-1]
    bpy.data.images.remove(image)
    return dots


def state():
    """Everything a set-up could have changed and has to put back."""
    scene = bpy.context.scene
    render = scene.render
    things = {}
    for kind in ("objects", "meshes", "lights", "cameras", "materials", "worlds", "images", "collections", "actions", "node_groups"):
        things[kind] = sorted(block.name for block in getattr(bpy.data, kind) if block.name != "Render Result")
    things["scene"] = [scene.camera and scene.camera.name, scene.world and scene.world.name, scene.frame_start, scene.frame_end, scene.frame_current, render.resolution_x, render.resolution_y,
                       render.resolution_percentage, render.fps, render.fps_base, render.filepath, render.image_settings.file_format, render.film_transparent]
    things["colours"] = [scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure]
    things["coats"] = {material.name: sorted(node.name for node in material.node_tree.nodes) for material in bpy.data.materials if material.node_tree}
    for ob in scene.objects:
        data = ob.animation_data
        things[ob.name] = [ob.hide_render, ob.parent and ob.parent.name, [round(v, 5) for row in ob.matrix_world for v in row], [(slot.link, slot.material and slot.material.name) for slot in ob.material_slots],
                           data and [data.use_nla, data.action and data.action.name, [(track.name, track.mute, track.is_solo) for track in data.nla_tracks]]]
    return things
