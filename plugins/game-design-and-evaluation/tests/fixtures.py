"""Build tiny original inputs inside Blender. The test runner itself uses only Python's stdlib."""

import json
from struct import pack
import sys
from pathlib import Path
import zlib

import bpy

root = Path(sys.argv[-1])
scene = bpy.context.scene


def clear():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start, scene.frame_end = 0, 30


def cube(x=0, z=1, name="Block", reverse=False):
    bpy.ops.mesh.primitive_cube_add(size=2, location=(x, 0, z))
    obj = bpy.context.object
    obj.name = name
    if reverse:
        obj.data.flip_normals()
    return obj


def steady(action):
    """Keep one speed between keys. Blender eases in and out of them."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"
    return action


def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(root / (name + ".blend")))


def export(name):
    assert bpy.ops.export_scene.gltf(
        filepath=str(root / (name + ".glb")), export_format="GLB", export_animation_mode="ACTIONS"
    ) == {"FINISHED"}


clear()
# An untextured round surface has a light side and a shadow side in clay.
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24)
bpy.ops.object.shade_smooth()
save("ball")

clear()
block = cube(name="Café + 青")
paint = bpy.data.materials.new("Verde")
if paint.node_tree is None:
    paint.use_nodes = True
paint.node_tree.nodes.get("Principled BSDF").inputs[0].default_value = (0.03, 0.6, 0.04, 1)
block.data.materials.append(paint)
save("block")
export("block")
for kind in ("obj", "stl", "ply", "usd", "fbx"):
    path = str(root / ("block." + kind))
    if kind == "fbx":
        bpy.ops.export_scene.fbx(filepath=path)
    elif kind == "usd":
        bpy.ops.wm.usd_export(filepath=path, export_animation=False)
    else:
        getattr(bpy.ops.wm, kind + "_export")(filepath=path)

clear()
save("empty")
bad = cube(3, name="Inside", reverse=True)
cube(-3)
save("inverted")
bad.data.flip_normals()
bad.scale.x = -1
save("pair")
bad.location.x = -3
save("duplicate")

clear()
cube()
inner = cube(name="Cavity", reverse=True)
inner.scale *= 0.5
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 3))
bpy.context.object.data.flip_normals()
save("hollow")

clear()
block = cube()
library = bpy.data.collections.new("Reusable")
library.objects.link(block)
scene.collection.objects.unlink(block)
for x in (-3, 3):
    item = bpy.data.objects.new("Tile", None)
    item.instance_type = "COLLECTION"
    item.instance_collection = library
    item.location.x = x
    scene.collection.objects.link(item)
save("kit")

clear()
block = cube()
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.01
scene.render.use_border = True
scene.render.resolution_percentage = 50
block.location.x = 0
block.keyframe_insert("location", frame=0)
block.location.x = 5
block.keyframe_insert("location", frame=30)
scene.frame_set(15)
save("centimetres")

clear()
block = cube()
bpy.ops.object.armature_add()
save("skeleton")
export("skeleton")
rig = bpy.context.object
block.modifiers.new("Bind", "ARMATURE").object = rig
group = block.vertex_groups.new(name=rig.data.bones[0].name)
group.add(list(range(7)), 1, "REPLACE")
block.vertex_groups.new(name="Paint mask").add([7], 1, "REPLACE")
save("unbound")
group.add([7], 1, "REPLACE")
save("bound")

clear()
block = cube()
block.shape_key_add(name="Basis")
tip = block.shape_key_add(name="Top")
for vertex in tip.data:
    if vertex.co.z > 0:
        vertex.co.z += 6
for frame, value in [(0, 0), (15, 1), (30, 0)]:
    tip.value = value
    tip.keyframe_insert("value", frame=frame)
block.data.shape_keys.animation_data.action.name = "Étire + 長"
export("morph")
scene.frame_set(15)
save("mid_stretch")

# Flat cap of a thick slab. One corner moves while the rest remain fixed.
clear()
bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=2)
cap = bpy.context.object
cap.name = "Cap"
cap.shape_key_add(name="Basis")
bend = cap.shape_key_add(name="Bend")
for v in bend.data:
    if v.co.x > 0.55 and v.co.y > 0.55:
        v.co.z += 0.15
for frame, value in [(0, 0), (15, 1), (30, 0)]:
    bend.value = value
    bend.keyframe_insert("value", frame=frame)
cap.data.shape_keys.animation_data.action.name = "Bend"
export("cap")

# The block slides backwards 30 cm in half a second, settling a little as it goes, then lifts.
# A beetle and a giant take the same step.
for name, scale in [("tiny_step", 0.005), ("giant_step", 50), ("step", 1)]:
    clear()
    shoe = cube(name="Boot")
    shoe.scale = (scale, scale, scale)
    for frame, y, z in [(0, 0, 1), (15, 0.3, 1.0005), (16, 0.3, 1.2), (30, 0, 1.2)]:
        shoe.location = (0, y * scale, z * scale)
        shoe.keyframe_insert("location", frame=frame)
    steady(shoe.animation_data.action).name = "Stride"
    export(name)

# Two independent tracks. The first explicitly moves one cube away from its
# default. Playing the second must restore that default before keying the other.
path = root / "two.gltf"
bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLTF_SEPARATE", export_animation_mode="ACTIONS")
doc = json.loads(path.read_text())
doc["nodes"] = [
    dict(mesh=0, name="First", translation=[-5, 1, 0]),
    dict(mesh=0, name="Second", translation=[5, 1, 0]),
]
doc["scenes"][0]["nodes"] = [0, 1]
sampler = doc["animations"][0]["samplers"][0]
doc["animations"] = [
    dict(name=name, samplers=[sampler], channels=[dict(sampler=0, target=dict(node=index, path="translation"))])
    for index, name in enumerate(["Move", "Other"])
]
path.write_text(json.dumps(doc))
doc["nodes"] = doc["nodes"][:1]
doc["scenes"][0]["nodes"] = [0]
doc["animations"] = [dict(doc["animations"][0], name="Take %02d" % i) for i in range(13)]
(root / "many.gltf").write_text(json.dumps(doc))

# Four feet on one skin, walking on the spot. Three hold at 0.6 m/s and the fourth goes back only a third as far.
clear()
legs = {"Front.L": (2, -3, 0, 0.3), "Front.R": (-2, -3, 15, 0.3), "Hind.L": (2, 3, 15, 0.1), "Hind.R": (-2, 3, 0, 0.3)}
bpy.ops.object.armature_add()
rig = bpy.context.object
bpy.ops.object.mode_set(mode="EDIT")
rig.data.edit_bones.remove(rig.data.edit_bones[0])
for label, (x, y, _, _) in legs.items():
    bone = rig.data.edit_bones.new(label)
    bone.head, bone.tail = (x, y, 0), (x, y, 1)
bpy.ops.object.mode_set(mode="OBJECT")
feet = []
for label, (x, y, _, _) in legs.items():
    feet.append(cube(x, name="Body"))
    feet[-1].location.y = y
    feet[-1].vertex_groups.new(name=label).add(range(8), 1, "REPLACE")
for item in feet:
    item.select_set(True)
bpy.ops.object.join()
bpy.context.object.parent = rig
bpy.context.object.modifiers.new("Bind", "ARMATURE").object = rig
for label, (_, _, lands, back) in legs.items():
    bone = rig.pose.bones[label]
    for after, y, z in [(0, 0, 0), (15, back, 0), (16, back, 0.5), (29, 0, 0.5)]:
        # A bone that points up has its own Z along the world's -Y.
        bone.location = (0, z, -y)
        for frame in {lands + after, (lands + after) % 30}:
            bone.keyframe_insert("location", frame=frame)
steady(rig.animation_data.action).name = "Walk"
export("walker")

clear()
block = cube()
material = bpy.data.materials.new("Varied")
if material.node_tree is None:
    material.use_nodes = True
block.data.materials.append(material)
tex = material.node_tree.nodes.new("ShaderNodeTexImage")
image = bpy.data.images.new("Absent", width=4, height=4)
image.source = "FILE"
image.filepath = "//missing-map.png"
tex.image = image
material.node_tree.links.new(
    tex.outputs["Color"], material.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]
)
save("missing")

# Authored viewport helpers should not enter render measurements.
clear()
obj = cube()
helper = cube(30)
hidden = bpy.data.collections.new("Construction")
scene.collection.children.link(hidden)
hidden.objects.link(helper)
scene.collection.objects.unlink(helper)
hidden.hide_render = True
array = obj.modifiers.new("Preview only", "ARRAY")
array.count = 5
array.show_render = False
obj.data.materials.append(bpy.data.materials.new("Surface"))
mat = obj.active_material
if mat.node_tree is None:
    mat.use_nodes = True
unused = mat.node_tree.nodes.new("ShaderNodeTexImage")
unused.image = bpy.data.images.new("Disconnected", 4, 4)
unused.image.source = "FILE"
unused.image.filepath = "//unused.png"
save("helpers")

clear()
block = cube(reverse=True, name="Isolated")
block.scale *= 0.1
bpy.ops.mesh.primitive_torus_add(major_radius=3, minor_radius=0.5, location=(0, 0, 1))
save("through_hole")

clear()
boot = cube(name="Sole")
for f, y, z in ((0, 0, 1), (15, 0.3, 1), (16, 0.3, 1.3), (30, 0, 1.3)):
    boot.location = (0, y, z)
    boot.keyframe_insert("location", frame=f)
scene.frame_set(30)
save("lifted")

# At the side angle the wrong camera sees the other block exactly over the target.
clear()
for x, name, colour in [(-2, "Target", (0.02, 0.45, 0.02, 1)), (2, "Other", (0.45, 0.02, 0.02, 1))]:
    item = cube(x, name=name)
    surface = bpy.data.materials.new(name + " colour")
    if surface.node_tree is None:
        surface.use_nodes = True
    surface.node_tree.nodes.get("Principled BSDF").inputs[0].default_value = colour
    item.data.materials.append(surface)
    item.keyframe_insert("location", frame=0)
    item.location.z += 0.1
    item.keyframe_insert("location", frame=30)
save("opposite")


def chunk(tag, data):
    return pack(">I", len(data)) + tag + data + pack(">I", zlib.crc32(tag + data))


# A 16-bit sRGB painting. Green on the left, red over blue on the right.
# The left panel's encoded red channel is 128/255, independent of Blender.
left = b"\x80\x80\xff\xff\0\0" * 40
rows = b"".join(b"\0" + left + c * 40 for c in [b"\xff\xff\0\0\0\0"] * 20 + [b"\0\0\0\0\xff\xff"] * 20)
(root / "two views.png").write_bytes(
    b"\x89PNG\r\n\x1a\n"
    + chunk(b"IHDR", pack(">2I5B", 80, 40, 16, 2, 0, 0, 0))
    + chunk(b"sRGB", b"\0")
    + chunk(b"IDAT", zlib.compress(rows))
    + chunk(b"IEND", b"")
)

clear()
floor = cube(z=-0.1)
floor.scale = (4, 4, 0.1)
ceiling = cube(z=4.1)
ceiling.scale = floor.scale
for sign in (-1, 1):
    cube(x=sign * 4, z=2).scale = (0.1, 4, 2)
    wall = cube(z=2)
    wall.location.y = sign * 4
    wall.scale = (4, 0.1, 2)
beacon = cube(z=1.6)
beacon.location.y = 3
beacon.scale = (0.5, 0.2, 0.5)
mat = bpy.data.materials.new("Red inside")
if mat.node_tree is None:
    mat.use_nodes = True
shader = mat.node_tree.nodes.new("ShaderNodeEmission")
shader.inputs["Color"].default_value = (1, 0, 0, 1)
mat.node_tree.links.new(shader.outputs[0], mat.node_tree.nodes.get("Material Output").inputs[0])
beacon.data.materials.append(mat)
save("room")

# An asymmetric paint target. The red cube hides a blue one from the front.
clear()
# This file has its own exposure correction for output images.
scene.render.image_settings.color_management = "OVERRIDE"
scene.render.image_settings.view_settings.exposure = 2
for name, x, y, z, rgb in [
    ("Red", -0.62, -0.3, 1.35, (1, 0, 0)),
    ("Blue", -0.62, 0.3, 1.35, (0, 0, 1)),
    ("Green", 0.7, 0.1, 0.85, (0, 0.25, 0)),
]:
    item = cube(x, z, name)
    item.location.y = y
    item.scale = (0.18,) * 3
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes = mat.node_tree.nodes
    swatch = nodes.new("ShaderNodeRGB")
    swatch.outputs[0].default_value = (*rgb, 1)
    mat.node_tree.links.new(swatch.outputs[0], nodes.get("Principled BSDF").inputs["Base Color"])
    # A file can have distinct surface outputs for each renderer.
    nodes.get("Material Output").target = "EEVEE"
    cycles = nodes.new("ShaderNodeOutputMaterial")
    cycles.target = "CYCLES"
    mat.node_tree.links.new(nodes.get("Principled BSDF").outputs[0], cycles.inputs["Surface"])
    item.data.materials.append(mat)
save("markers")
# Change the outline and depth, leaving the red landmark fixed.
item.scale = (0.28, 0.3, 0.38)
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.5
for obj in scene.objects:
    obj.location *= 2
    obj.scale *= 2
save("larger")
