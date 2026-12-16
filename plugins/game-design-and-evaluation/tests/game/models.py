"""Small models that each lose something easily: a lid that swings on a still hinge, glass with something inside it, and a door far larger than its knob."""

import math
from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def coat(name, color, alpha=1.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value, shader.inputs["Alpha"].default_value = (*color, 1), alpha
    return material


def box(name, size, at, *materials):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for material in materials:
        ob.data.materials.append(material)
    return ob


def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))


fresh()
wood = coat("Wood", (0.4, 0.2, 0.1))
box("Body", (1, 0.6, 0.5), (0, 0, 0.25), wood)
hinge = bpy.data.objects.new("Hinge", None)
bpy.context.scene.collection.objects.link(hinge)
hinge.location, hinge.rotation_euler.z = (0, 0.3, 0.5), math.pi / 2
lid = box("Lid", (0.6, 1, 0.1), (-0.3, 0, 0.05), wood)
lid.parent = hinge
for frame, angle in (1, 0), (25, 1.5):
    lid.rotation_euler.y = angle
    lid.keyframe_insert("rotation_euler", frame=frame)
lid.animation_data.action.name = "Open"
bpy.context.scene.frame_end = 25
save("Chest")
bpy.context.scene.frame_set(25)
save("Ajar")
bpy.context.scene.frame_set(1)
data = lid.animation_data
opens, data.action = data.action, None
closes = opens.copy()
closes.name = "Close"
for action in opens, closes:
    track = data.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, 1, action)
lid.rotation_euler.y = 0
save("Playing")
for track in data.nla_tracks:
    track.mute = True
save("Waiting")

fresh()
glass, iron, gem = coat("Glass", (0.6, 0.9, 1), 0.2), coat("Iron", (0.1, 0.1, 0.1)), coat("Gem", (1, 0, 0.2))
case = box("Case", (1, 1, 1), (0, 0, 0.5), glass, iron)
for face in case.data.polygons:
    face.material_index = int(face.normal.z < -0.5)  # it stands on iron, in one mesh with the glass
bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.2, location=(0, 0, 0.5))
bpy.context.object.name = "Gem"
bpy.context.object.data.materials.append(gem)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 1.4), rotation=(math.pi / 2, 0, 0))
card, smoke, picture = bpy.context.object, coat("Smoke", (1, 1, 1)), bpy.data.images.new("Puff", 32, 16, alpha=True)
card.name = "Smoke"
picture.pixels = [v for i in range(32 * 16) for v in (1, 1, 1, (i % 32) / 31)]
picture.pack()
look = smoke.node_tree.nodes.new("ShaderNodeTexImage")
look.image = picture
shader = next(n for n in smoke.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
smoke.node_tree.links.new(look.outputs["Color"], shader.inputs["Base Color"])
smoke.node_tree.links.new(look.outputs["Alpha"], shader.inputs["Alpha"])
card.data.materials.append(smoke)
save("Case")

fresh()
box("Door", (1, 0.05, 2), (0, 0, 1), coat("Oak", (0.5, 0.3, 0.1)))
box("Knob", (0.1, 0.1, 0.1), (0.4, -0.07, 1), coat("Brass", (0.8, 0.6, 0.2)))
save("Door")
bpy.ops.mesh.primitive_plane_add(size=40)
bpy.context.object.name = "Studio floor"
save("Photographed")

fresh()
box("Crate", (1, 1, 1), (0, 0, 0.5), coat("Painted", (1, 1, 1)))
painting = bpy.data.images.new("Strokes", 1024, 1024)
painting.pixels = [v for y in range(1024) for x in range(1024) for v in ((0.5, 0.2, 0.1, 1) if (x // 3 + y // 5) % 2 else (0.6, 0.3, 0.15, 1))]
painting.pack()
tree = bpy.data.materials["Painted"].node_tree
strokes = tree.nodes.new("ShaderNodeTexImage")
strokes.image = painting
tree.links.new(strokes.outputs["Color"], next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
save("Painted")
