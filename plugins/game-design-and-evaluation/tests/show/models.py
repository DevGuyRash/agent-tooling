"""Small models of a known size, colour and movement."""

import json
import math
from pathlib import Path
import struct
import sys

import bpy

out = Path(sys.argv[-1])
HUES = dict(red=(0.8, 0.02, 0.02), blue=(0.02, 0.05, 0.9), green=(0.02, 0.6, 0.05), yellow=(0.9, 0.7, 0.02), magenta=(0.85, 0.02, 0.8), cyan=(0.02, 0.7, 0.8))


def paint(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*HUES[name], 1)
    return m


def save(name, blend=False):
    if blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")


def box(name, size, front="blue", rest="red", **clips):
    """Twelve triangles standing on the ground, with a front of its own colour. clips: how high it hops in each."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2))
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    for hue in (rest, front):
        ob.data.materials.append(paint(hue))
    for face in ob.data.polygons:
        face.material_index = int(face.normal.y < -0.5)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for clip, height in clips.items():
        moves = ob.animation_data_create()
        moves.action = None
        for frame, share in (1, 0), (12, 1), (24, 0):
            ob.location.z = size[2] / 2 + height * share
            ob.keyframe_insert("location", frame=frame)
        moves.action.name = clip
        track = moves.nla_tracks.new()
        track.name = clip
        track.strips.new(clip, 1, moves.action)
        moves.action = None
    return ob


box("Crate", (0.8, 1.2, 1.5))
save("Crate", blend=True)
box("Other", (0.8, 1.2, 1.5), "green", "yellow")
save("Other")
box("Hopper", (0.8, 1.2, 1.5), Hop=0.5, Jump=0.1)
save("Hopper")

# A post with an arm that's bound pointing sideways. The file has it pointing up by itself, and the whole of it a metre higher, as when somebody saves a character in the middle of the work.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.armature_add(enter_editmode=True)
rig = bpy.context.object
post = rig.data.edit_bones[0]
post.name, post.tail = "Post", (0, 0, 1)
arm = rig.data.edit_bones.new("Arm")
arm.head, arm.tail, arm.parent = (0, 0, 1), (1, 0, 1), post
bpy.ops.object.mode_set(mode="OBJECT")
for bone, hue, size, at in ("Post", "blue", (0.3, 0.3, 1), (0, 0, 0.5)), ("Arm", "red", (1, 0.25, 0.25), (0.5, 0, 1)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    ob = bpy.context.object
    ob.name, ob.scale = f"{bone} skin", size
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    ob.data.materials.append(paint(hue))
    ob.vertex_groups.new(name=bone).add(range(8), 1, "REPLACE")
    ob.modifiers.new("Rig", "ARMATURE").object = rig
    ob.parent = rig
moves = rig.animation_data_create()
rig.pose.bones["Post"].rotation_mode = "XYZ"
for frame, turn in (1, 0), (12, 0.5), (24, 0):  # it only turns round, so that its arm has to stay as the file has it
    rig.pose.bones["Post"].rotation_euler.y = turn
    rig.pose.bones["Post"].keyframe_insert("rotation_euler", frame=frame)
moves.action.name = "Turn"
bpy.context.scene.frame_set(1)
save("Waving")
for frame, lean in (1, 0), (12, 1.2), (24, 0):  # and the same one bowing, as it was bound
    rig.pose.bones["Post"].rotation_euler = lean, 0, 0
    rig.pose.bones["Post"].keyframe_insert("rotation_euler", frame=frame)
moves.action.name = "Bow"
save("Bowing")
lever = bpy.data.objects.new("Lever", None)  # and bowing with a lever that turns beside it, without a movement of its own
bpy.context.collection.objects.link(lever)
for frame, lean in (1, 0), (12, 1.2), (24, 0):
    lever.rotation_euler.x = lean
    lever.keyframe_insert("rotation_euler", frame=frame)
lever.animation_data.action.name = "Bow"
rig.animation_data_clear()
rig.pose.bones["Post"].rotation_euler = 0, 0, 0
follows = rig.pose.bones["Post"].constraints.new("COPY_ROTATION")
follows.target, follows.owner_space = lever, "LOCAL"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Led.blend"), copy=True)
rig.pose.bones["Post"].constraints.remove(follows)
bpy.data.objects.remove(lever)
file = out / "Waving.glb"
data = file.read_bytes()
size = struct.unpack("<I", data[12:16])[0]
told, rest = json.loads(data[20 : 20 + size]), data[20 + size :]
for node in told["nodes"]:
    if node["name"] == "Arm":  # a quarter turn, from its parent's right to straight on
        node["rotation"] = [0, 0, 0, 1]
    elif node["name"] == "Post":
        node["translation"] = [0, 1, 0]
told["animations"][0]["channels"] = [one for one in told["animations"][0]["channels"] if told["nodes"][one["target"]["node"]]["name"] == "Post" and one["target"]["path"] == "rotation"]
head = json.dumps(told).encode()
head += b" " * (-len(head) % 4)
file.write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(head) + len(rest)) + struct.pack("<I4s", len(head), b"JSON") + head + rest)

# A tray, four metres either way, with a keel under its middle that's no deeper than a hand is long, and red at its lower half.
bpy.ops.wm.read_factory_settings(use_empty=True)
for hue, size, low in ("blue", (4, 4, 0.1), 0.2), ("blue", (1.2, 0.04, 0.1), 0.1), ("red", (1.2, 0.04, 0.1), 0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, low + size[2] / 2))
    bpy.context.object.scale = size
    bpy.context.object.data.materials.append(paint(hue))
save("Tray")

# A plain block on a ground forty metres wide and ten centimetres thick, in a file that holds both, with nine knobs close together high up on its back.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.05))
bpy.context.object.name, bpy.context.object.scale = "Ground", (40, 40, 0.1)
bpy.context.object.data.materials.append(paint("green"))
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
bpy.context.object.data.materials.append(paint("blue"))
for i in range(9):
    bpy.ops.mesh.primitive_cube_add(size=0.05, location=(0.2 + 0.08 * (i % 3), 0.5, 0.7 + 0.08 * (i // 3)))
    bpy.context.object.data.materials.append(paint("red"))
save("Grounded")

# A switch on a wall: the wall is far larger and as thin as a floor, but it stands.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1))
bpy.context.object.name, bpy.context.object.scale = "Wall", (4, 0.02, 2)
bpy.context.object.data.materials.append(paint("blue"))
bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0.3, -0.1, 1))
bpy.context.object.name = "Switch"
bpy.context.object.data.materials.append(paint("red"))
save("Switch")

# Two flat wings on a small body, which lie as high as its middle and not under it.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0, 0, 0.1))
bpy.context.object.data.materials.append(paint("red"))
for side in -1, 1:
    bpy.ops.mesh.primitive_plane_add(size=2, location=(1.1 * side, 0, 0.1))
    bpy.context.object.data.materials.append(paint("blue"))
save("Moth")

# A cube that hides only a quarter of what's behind it.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
bpy.context.object.data.materials.append(paint("blue"))
bpy.context.object.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.25
save("Veil")

# One in a kind of file that says nothing of what it's made of.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
bpy.ops.wm.stl_export(filepath=str(out / "Bare.stl"))

# A cube that wears another colour on each side, so that a picture tells where it was taken from.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(3, 5, 0.5))  # and stands away from the middle of its file
SIDES = {"blue": (0, -1, 0), "red": (0, 1, 0), "green": (1, 0, 0), "yellow": (-1, 0, 0), "cyan": (0, 0, 1), "magenta": (0, 0, -1)}
for hue in SIDES:
    bpy.context.object.data.materials.append(paint(hue))
for face in bpy.context.object.data.polygons:
    face.material_index = next(i for i, way in enumerate(SIDES.values()) if math.isclose(sum(a * b for a, b in zip(face.normal, way)), 1, abs_tol=0.01))
save("Dice")

# A single face that lies on the ground, the same all over.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_plane_add(size=1)
bpy.context.object.data.materials.append(paint("green"))
save("Rug")

# A bottle in a kind of file that doesn't say which way is up, written the other way round than Blender takes it, so that it comes out lying on its back.
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, hue, below, above, low, high in ("Body", "blue", 0.3, 0.2, 0, 0.5), ("Neck", "red", 0.2, 0.05, 0.5, 1.2):
    bpy.ops.mesh.primitive_cone_add(radius1=below, radius2=above, depth=high - low, location=(0, 0, (low + high) / 2))
    bpy.context.object.name = name
    bpy.context.object.data.materials.append(paint(hue))
bpy.ops.wm.obj_export(filepath=str(out / "Bottle.obj"), forward_axis="Y", up_axis="Z")

# One whose picture has gone missing.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
gone = bpy.data.images.new("Bark", 8, 8)
gone.filepath_raw, gone.file_format = str(out / "Bark.png"), "PNG"
gone.save()
material = paint("red")
picture = material.node_tree.nodes.new("ShaderNodeTexImage")
picture.image = bpy.data.images.load(str(out / "Bark.png"))
material.node_tree.links.new(picture.outputs[0], material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
bpy.context.object.data.materials.append(material)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Torn.blend"))
(out / "Bark.png").unlink()

# One that still stands in the studio it was photographed in, as game.py leaves it in the .blend that it writes. It has a note of its own that's called the same.
box("Staged", (1, 1, 1))
bpy.context.object["stage"] = 2
bpy.ops.mesh.primitive_cube_add(size=80, location=(0, 0, -40))
bpy.context.object["stage"] = True
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Staged.blend"))

# One as it stands in the middle of the work, with everything that a game file can't hold: half a body and a modifier that mirrors it, colours that nodes mix, a handle that's a
# mirrored copy, eight studs that each go by their own height, feet that are strewn there by nodes, and a lid that opens by a shape of its own and doesn't close again.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 25


def slab(name, low, high, *hues):
    """A box from one corner to the other."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(low, high)])
    ob = bpy.context.object
    ob.name, ob.scale = name, [b - a for a, b in zip(low, high)]
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    for hue in hues:
        ob.data.materials.append(hue)
    return ob


def mixed(name, below, above, high, by):
    """A material whose nodes show one colour up to a height and another above it. by: whose heights those are, a node and what it gives."""
    material = paint(below).copy()
    material.name = name
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    where, apart, over, mix = nodes.new(by[0]), nodes.new("ShaderNodeSeparateXYZ"), nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMix")
    over.operation, over.inputs[1].default_value, mix.data_type = "GREATER_THAN", high, "RGBA"
    link(where.outputs[by[1]], apart.inputs[0])
    link(apart.outputs["Z"], over.inputs[0])
    link(over.outputs[0], mix.inputs[0])
    for socket, hue in zip([one for one in mix.inputs if one.type == "RGBA"], (below, above)):
        socket.default_value = (*HUES[hue], 1)
    link(next(one for one in mix.outputs if one.type == "RGBA"), nodes["Principled BSDF"].inputs["Base Color"])
    return material


two = mixed("green below and magenta above", "green", "magenta", 0.5, ("ShaderNodeNewGeometry", "Position"))
stud = mixed("red, as long as each goes by its own height", "red", "blue", 0.2, ("ShaderNodeTexCoord", "Object"))
for across in -0.36, -0.12, 0.12, 0.36:
    for high in 0.3, 0.75:
        bpy.ops.mesh.primitive_cube_add(size=0.12, location=(across, -0.44, high))
        bpy.context.object.name = "Stud"
        bpy.context.object.data.materials.append(stud)
body = slab("Body", (0, -0.4, 0.1), (0.5, 0.4, 1.0), two)
body.modifiers.new("Mirror", "MIRROR")
for side in 1, -1:
    handle = slab("Handle", (0.5, -0.1, 0.4), (0.8, 0.1, 0.7), paint("cyan"))
    handle.scale.x = side
foot = slab("Foot", (-0.08, -0.08, -0.05), (0.08, 0.08, 0.05), paint("yellow"))
foot.hide_render = foot.hide_viewport = True
sole = slab("Sole", (-0.4, -0.3, 0.05), (0.4, 0.3, 0.06))
strew = bpy.data.node_groups.new("Strew", "GeometryNodeTree")
for way in "INPUT", "OUTPUT":
    strew.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
comes, goes, points, thing = (strew.nodes.new(kind) for kind in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeInstanceOnPoints", "GeometryNodeObjectInfo"))
thing.inputs[0].default_value = foot
strew.links.new(comes.outputs[0], points.inputs["Points"])
strew.links.new(thing.outputs["Geometry"], points.inputs["Instance"])
strew.links.new(points.outputs[0], goes.inputs[0])
sole.modifiers.new("Strew", "NODES").node_group = strew
lid = slab("Lid", (-0.5, -0.4, 1.0), (0.5, 0.4, 1.1), paint("blue"))
lid.shape_key_add(name="Basis")
opened = lid.shape_key_add(name="Open")
for i, corner in enumerate(lid.data.vertices):
    opened.data[i].co = corner.co.x, corner.co.y, corner.co.z + 0.6 * (corner.co.y < 0)  # its front edge goes up
for frame, share in (1, 0), (25, 1):
    opened.value = share
    opened.keyframe_insert("value", frame=frame)
scene = bpy.context.scene  # and it's set up for a picture of somebody's own: far too bright, and only a strip of it
scene.render.use_border, scene.render.use_crop_to_border, scene.render.border_max_x = True, True, 0.3
scene.render.resolution_percentage, scene.render.use_motion_blur, scene.view_settings.exposure = 10, True, 5
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Toy.blend"))
