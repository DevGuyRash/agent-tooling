"""A plain ball, light enough for a game and as heavy as an original, one with a real normal map, one with a picture in its place and one whose picture is gone. A box with a colour for each side, and a design sheet. A beast with a head and a nose, the same one facing another way, and its three sides drawn with one mistake, in a row and in a column beside its head. Two figures with their faces in pieces. A box that a backdrop could hide. A leaf cut out of a picture."""

import math
from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])
for name, around, relief in ("Light", 32, None), ("Heavy", 320, None), ("Dented", 32, (0.5, 0.5, 1)), ("Bumped", 32, (0.5, 0.25, 0.13)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=around, ring_count=around // 2, radius=0.5, location=(0, 0, 0.5))
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_smooth()
    grey = bpy.data.materials.new("Grey")
    grey.use_nodes = True
    ob.data.materials.append(grey)
    if relief:
        picture, look, turn = bpy.data.images.new(name, 32, 32), grey.node_tree.nodes.new("ShaderNodeTexImage"), grey.node_tree.nodes.new("ShaderNodeNormalMap")
        picture.pixels = [*relief, 1] * 32 * 32
        look.image = picture
        grey.node_tree.links.new(look.outputs["Color"], turn.inputs["Color"])
        grey.node_tree.links.new(turn.outputs["Normal"], next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Normal"])
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")

lost = out / "lost.png"
picture = bpy.data.images.new("gone", 32, 32)
picture.filepath_raw, picture.file_format = str(lost), "PNG"
picture.save()
look = grey.node_tree.nodes.new("ShaderNodeTexImage")
look.image = bpy.data.images.load(str(lost))
grey.node_tree.links.new(look.outputs["Color"], next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Lost.blend"))
lost.unlink()

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
box = bpy.context.object
for name, color in ("Red", (0.8, 0, 0)), ("Blue", (0, 0, 0.8)), ("Green", (0, 0.8, 0)):
    side = bpy.data.materials.new(name)
    side.use_nodes = True
    next(n for n in side.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*color, 1)
    box.data.materials.append(side)
for face in box.data.polygons:
    face.material_index = 1 if face.normal.x > 0.5 else 2 if face.normal.y > 0.5 else 0  # red in front, blue at +X, green behind
bpy.ops.object.camera_add(location=(8, 0, 0.5), rotation=(math.pi / 2, 0, math.pi / 2))
bpy.context.scene.camera = bpy.context.object
bpy.ops.export_scene.gltf(filepath=str(out / "Sides.glb"))
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Sides.blend"))

sheet = bpy.data.images.new("Three views", 200, 100)  # a large yellow one, and two small purple ones beside it
large, small = (1, 0.9, 0, 1), (0.6, 0, 0.8, 1)
sheet.pixels = [v for y in range(100) for x in range(200) for v in (large if 10 < x < 90 and 10 < y < 90 else small if x % 50 > 25 and x > 100 and 40 < y < 60 else (1, 1, 1, 1))]
sheet.filepath_raw, sheet.file_format = str(out / "Three views.png"), "PNG"
sheet.save()


def part(name, size, at, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, scale=size)
    ob = bpy.context.object
    ob.name = name
    paint = bpy.data.materials.new(name + " paint")
    paint.use_nodes = True
    next(n for n in paint.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*color, 1)
    ob.data.materials.append(paint)
    return ob


for name, turn in ("Beast", 0), ("Turned", math.pi / 2):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    body = part("Trunk", (0.4, 1.2, 1), (0, 0, 0.5), (0.8, 0, 0))
    head = part("Head", (0.3, 0.3, 0.3), (0, -0.45, 1.15), (0, 0, 0.8))
    nose = part("Tip", (0.1, 0.2, 0.1), (0, -0.7, 1.15), (0, 0, 0.8))
    holder = bpy.data.objects.new("Holder", None)
    bpy.context.collection.objects.link(holder)
    for ob in body, head, nose:
        ob.parent = holder
    holder.rotation_euler.z = turn
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")

# Two figures with their faces in pieces.
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, size, at, colour in (("Face | Ear", 0.1, (0.3, 0, 1.2), (0.8, 0.8, 0)), ("Face | Cheek", 0.4, (0, 0, 1.2), (0, 0, 0.8)), ("Face | Cheek of the other", 0.4, (2, 0, 1.2), (0.8, 0, 0))):
    part(name, (size,) * 3, at, colour)
bpy.ops.export_scene.gltf(filepath=str(out / "Pieces.glb"), export_format="GLB")

# A box in one of the colours that a model can stand before, with a panel in another and a red lid.
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, size, at, colour in (("Box", (1, 1, 1), (0, 0, 0.5), (0.262, 0.332, 0.386)), ("Panel", (0.6, 0.02, 0.6), (0, -0.5, 0.5), (0.738, 0.791, 0.815)), ("Lid", (0.9, 0.9, 0.01), (0, 0, 1), (1, 0, 0))):
    part(name, size, at, colour)
bpy.ops.export_scene.gltf(filepath=str(out / "Hidden.glb"), export_format="GLB")

# A blue post with a flame on it that's nothing but yellow light.
bpy.ops.wm.read_factory_settings(use_empty=True)
part("Post", (0.4, 0.4, 1), (0, 0, 0.5), (0, 0, 0.8))
flame = part("Flame", (0.8, 0.8, 0.8), (0, 0, 1.5), (1, 1, 0)).active_material.node_tree
light, clear, both = (flame.nodes.new("ShaderNode" + kind) for kind in ("Emission", "BsdfTransparent", "AddShader"))
light.inputs["Color"].default_value = (1, 1, 0, 1)
for made, into in (light, both.inputs[0]), (clear, both.inputs[1]), (both, next(n for n in flame.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"]):
    flame.links.new(made.outputs[0], into)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Flame.blend"))

# The same, borrowed from that file.
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(out / "Flame.blend"), link=True) as (_, borrowed):
    borrowed.objects = ["Post", "Flame"]
for ob in borrowed.objects:
    bpy.context.scene.collection.objects.link(ob)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Borrowed.blend"))

# At 200 dots to the metre. From the front its lower half is drawn 20 cm wider on one side, and the side is drawn from its right.
front = [(0, 0, 80, 200), (10, 200, 60, 60), (80, 0, 40, 100)]
side = [(0, 0, 240, 200), (180, 200, 60, 60), (240, 220, 40, 20)]
back = [(40, 0, 80, 200), (50, 200, 60, 60), (0, 0, 40, 100)]
# Its head up close has a purple mark in front and a blue one on its side, and the side comes first.
profile, face = [(0, 0, 200, 200), (200, 60, 60, 60)], [(0, 0, 200, 200)]


def draw(name, wide, tall, figures):
    dots = [(0, 1, 0, 1)] * (wide * tall)
    for left, up, boxes, color in figures:
        for x, y, w, h in boxes:
            for row in range(up + y, up + y + h):
                dots[row * wide + left + x : row * wide + left + x + w] = [(*color, 1)] * w
    sheet = bpy.data.images.new(name, wide, tall)
    sheet.pixels = [v for dot in dots for v in dot]
    sheet.filepath_raw, sheet.file_format = str(out / name), "PNG"
    sheet.save()


grey, yellow = (0.3, 0.3, 0.3), (1, 1, 0)
draw("row.png", 700, 300, [(40, 20, front, grey), (240, 20, side, grey), (560, 20, back, grey)])
column = [(120, 600, front, yellow), (40, 310, side, yellow), (120, 20, back, yellow)]
draw("broad.png", 1100, 300, [(40, 20, front, grey), (240, 20, [(0, 0, 480, 200), (180, 200, 60, 60)], grey), (800, 20, back, grey)])  # from the side twice as long
draw("column.png", 1000, 880, [*column, (400, 300, profile, grey), (480, 330, [(0, 0, 40, 40)], (0, 0, 1)), (720, 300, face, grey), (800, 330, [(0, 0, 40, 40)], (1, 0, 1))])

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_plane_add(size=1)
bpy.ops.export_scene.gltf(filepath=str(out / "Rug.glb"))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0.5), rotation=(math.pi / 2, 0, 0))
leaf = bpy.data.materials.new("Leaf")
leaf.use_nodes = True
shape = bpy.data.images.new("leaf", 64, 64, alpha=True)
shape.pixels = [v for y in range(64) for x in range(64) for v in (0.1, 0.6, 0.1, float(x < 32))]
shape.pack()
look, shader = leaf.node_tree.nodes.new("ShaderNodeTexImage"), next(n for n in leaf.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
look.image = shape
leaf.node_tree.links.new(look.outputs["Color"], shader.inputs["Base Color"])
leaf.node_tree.links.new(look.outputs["Alpha"], shader.inputs["Alpha"])
bpy.context.object.data.materials.append(leaf)
bpy.ops.export_scene.gltf(filepath=str(out / "Leaf.glb"))
