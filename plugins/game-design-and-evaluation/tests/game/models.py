"""Small models that each lose something easily: a lid that swings on a still hinge, glass with something inside it, a door far larger than its knob, a tube that bends, and a ball with a drawn outline."""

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

fresh()
skin = coat("Skin", (0.2, 0.6, 0.3))
bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=2, location=(0, 0, 1), vertices=24)
worm = bpy.context.object
worm.name = "Worm"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.subdivide(number_cuts=6)
bpy.ops.object.mode_set(mode="OBJECT")
worm.data.materials.append(skin)
rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
low, high = rig.data.edit_bones.new("Low"), rig.data.edit_bones.new("High")
low.head, low.tail, high.head, high.tail, high.parent = (0, 0, 0), (0, 0, 1), (0, 0, 1), (0, 0, 2), low
bpy.ops.object.mode_set(mode="OBJECT")
groups = {name: worm.vertex_groups.new(name=name) for name in ("Low", "High")}
for v in worm.data.vertices:
    share = min(max((v.co.z + 0.3) / 0.6, 0), 1)
    groups["High"].add([v.index], share, "REPLACE")
    groups["Low"].add([v.index], 1 - share, "REPLACE")
worm.modifiers.new("Rig", "ARMATURE").object = rig
worm.parent = rig
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, location=(0.12, -0.3, 1.8), segments=16, ring_count=8)
eye = bpy.context.object
eye.name = "Eye"
eye.data.materials.append(coat("Eye", (0.9, 0.1, 0.1)))
stands = eye.matrix_world.copy()
eye.parent, eye.parent_type, eye.parent_bone = rig, "BONE", "High"
bpy.context.view_layer.update()
eye.matrix_world = stands
bone = rig.pose.bones["High"]
bone.rotation_mode = "XYZ"
for frame, angle in (1, 0), (25, 1.2):
    bone.rotation_euler.x = angle
    bone.keyframe_insert("rotation_euler", frame=frame)
rig.animation_data.action.name = "Bend"
bpy.context.scene.frame_end = 25
bpy.context.scene.frame_set(1)
save("Worm")
worm.shape_key_add(name="Basis")
puff = worm.shape_key_add(name="Puff")
for point in puff.data:
    if point.co.z > 1.4:
        point.co.x *= 1.8
for frame, value in (1, 0), (12, 1), (25, 0):
    puff.value = value
    puff.keyframe_insert("value", frame=frame)
bpy.context.scene.frame_set(1)
save("Puffing")
worm.shape_key_clear()
eye.parent = None
eye.matrix_world = stands
bpy.ops.export_scene.gltf(filepath=str(out / "Stuck.glb"))

fresh()
for name, side in ("Left", -1), ("Right", 1):
    wing = box(name, (1, 0.6, 0.1), (side, 0, 0), coat(name, (0.5, 0.5, 0.5 + side / 4)))
    for track, angle in ("Flap", 1), ("Fold", -1.4):
        for frame, share in (1, 0), (25, 1):
            wing.rotation_euler.y = side * angle * share
            wing.keyframe_insert("rotation_euler", frame=frame)
        moves = wing.animation_data
        action, moves.action = moves.action, None  # named by Blender, after the object
        row = moves.nla_tracks.new()
        row.name, row.mute = track, track == "Fold"
        row.strips.new(track, 1, action)
bpy.context.scene.frame_end = 25
save("Wings")


def drawn(name, color, shows_only=None):
    """A colour with no light on it. shows_only: which side of a face can be seen at all."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    end, ink = tree.nodes.new("ShaderNodeOutputMaterial"), tree.nodes.new("ShaderNodeEmission")
    ink.inputs["Color"].default_value = (*color, 1)
    if not shows_only:
        tree.links.new(ink.outputs[0], end.inputs[0])
        return material
    mix, clear, side = (tree.nodes.new(f"ShaderNode{kind}") for kind in ("MixShader", "BsdfTransparent", "NewGeometry"))
    tree.links.new(side.outputs["Backfacing"], mix.inputs[0])
    for shader, socket in zip((clear, ink) if shows_only == "back" else (ink, clear), mix.inputs[1:]):
        tree.links.new(shader.outputs[0], socket)
    tree.links.new(mix.outputs[0], end.inputs[0])
    return material


fresh()
for x, shows in (-0.7, "front"), (0.7, "back"):  # its shell turned inside out, and a shell of which only the back shows
    for radius, coats in (0.5, drawn("Green", (0.1, 0.6, 0.05))), (0.54, drawn(f"Outline {shows}", (0.01, 0.01, 0.01), shows)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=(x, 0, 0.5), segments=32, ring_count=16)
        ball = bpy.context.object
        ball.name = f"{coats.name} {shows}"
        ball.data.materials.append(coats)
        if radius > 0.5 and shows == "front":
            ball.data.flip_normals()
save("Drawn")

fresh()
box("Post", (0.2, 0.2, 2), (0, 0, 1), coat("Iron", (0.1, 0.1, 0.1)))
box("Arm", (0.8, 0.1, 0.1), (0.3, 0, 1.9), coat("Brass", (0.6, 0.4, 0.1)))
box("Lamp", (0.3, 0.3, 0.3), (0.6, 0, 1.6), drawn("Lit", (1, 0.6, 0.2)))
save("Lamp")
