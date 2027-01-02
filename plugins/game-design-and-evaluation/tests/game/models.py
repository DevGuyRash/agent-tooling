"""Small models that each lose something easily: a lid that swings on a still hinge, glass with something inside it, a door far larger than its knob, a tube that bends, and a ball with a drawn outline."""

import math
import os
from pathlib import Path
import sys

import bmesh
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



def waits(ob, name):
    """Put the clip somebody just gave it on a track where it waits, and doesn't play."""
    moves = ob.animation_data
    action, moves.action = moves.action, None
    row = moves.nla_tracks.new()
    row.name, row.mute = name, True
    row.strips.new(name, 1, action)


# Two that are left standing the way none of their clips begins or ends: sails on a cap that turns too, with a flag that's gone when the wind has died down, and a face whose smile follows a number on its skeleton.
fresh()
stone, cloth = coat("Stone", (0.5, 0.5, 0.5)), coat("Cloth", (0.9, 0.8, 0.6))
box("Tower", (1, 1, 2), (0, 0, 1), stone)
cap, sails, flag = box("Cap", (1.2, 1.2, 0.4), (0, 0, 2.2), stone), box("Sails", (3, 0.1, 0.3), (0, 0, 0), cloth), box("Flag", (0.1, 0.5, 0.3), (0, 0, 3), cloth)
sails.parent, sails.location = cap, (0, -0.8, 0)
for name, turn, spin in ("Breeze", 0, 1.5), ("Storm", 1.4, 3):
    for part, axis, most in (cap, 2, turn), (sails, 1, spin), (flag, 2, turn):
        for frame, angle in (1, 0), (25, most):
            part.rotation_euler[axis], part.hide_viewport = angle, part == flag and frame > 1
            part.keyframe_insert("rotation_euler", frame=frame)
            part.keyframe_insert("hide_viewport", frame=frame)
        waits(part, name)
cap.rotation_euler.z, sails.rotation_euler.y, flag.rotation_euler.z, flag.hide_viewport = 0.4, 0.3, 0, False
bpy.context.scene.frame_end = 25
save("Mill")

fresh()
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 1), segments=32, ring_count=16)
face, rig = bpy.context.object, bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
face.name = "Face"
face.data.materials.append(coat("Skin", (0.8, 0.45, 0.3)))
face.shape_key_add(name="Basis")
for point in face.shape_key_add(name="Smile", from_mix=False).data:
    point.co.x *= 1.4 if point.co.x > 0.5 else 1
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
neck = rig.data.edit_bones.new("Neck")
neck.head, neck.tail = (0, 0, 0), (0, 0, 1)
bpy.ops.object.mode_set(mode="OBJECT")
face.vertex_groups.new(name="Neck").add(range(len(face.data.vertices)), 1, "REPLACE")
face.modifiers.new("Rig", "ARMATURE").object = face.parent = rig
rig["glad"] = 0.0
follows = face.data.shape_keys.driver_add('key_blocks["Smile"].value').driver
follows.type = "AVERAGE"
number = follows.variables.new().targets[0]
number.id, number.data_path = rig, '["glad"]'
neck = rig.pose.bones["Neck"]
neck.rotation_mode = "XYZ"
for name, most in ("Laugh", 1.0), ("Grin", 0.6):
    for frame, much in (1, 0.0), (25, most):
        rig["glad"] = neck.rotation_euler.z = much
        rig.keyframe_insert('["glad"]', frame=frame)
        neck.keyframe_insert("rotation_euler", frame=frame)
    waits(rig, name)
rig["glad"], neck.rotation_euler.z = 0.3, 0.2
rig.update_tag()
bpy.context.scene.frame_end = 25
save("Glad")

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
painting.save(filepath=str(out / "Strokes.png"))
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
shares = {v.index: {g.group: g.weight for g in v.groups} for v in worm.data.vertices}
for v in worm.data.vertices:  # no point shared, and yet it bends between them
    groups["High"].add([v.index], float(v.co.z > 0), "REPLACE")
    groups["Low"].add([v.index], float(v.co.z <= 0), "REPLACE")
moves = rig.animation_data
bend, slot, moves.action = moves.action, moves.action_slot, None
twice = moves.nla_tracks.new().strips.new("Bend", 1, bend)
twice.scale, twice.repeat, bpy.context.scene.frame_end = 2, 2, 97  # half as fast, and then once more
save("Jointed worm")
moves.nla_tracks.remove(moves.nla_tracks[0])
moves.action, moves.action_slot, bpy.context.scene.frame_end = bend, slot, 25
for index, held in shares.items():
    for group, share in held.items():
        worm.vertex_groups[group].add([index], share, "REPLACE")
bpy.ops.mesh.primitive_plane_add(size=40)
floor = bpy.context.object
save("Worm on a floor")
bpy.data.objects.remove(floor)
worm.shape_key_add(name="Basis")
puff = worm.shape_key_add(name="Puff")
for point in puff.data:
    if point.co.z > 0.4:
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
    for track, angle in ("Play", 1), ("Fold", -1.4):
        for frame, share in (1, 0), (25, 1):
            wing.rotation_euler.y = side * angle * share
            wing.keyframe_insert("rotation_euler", frame=frame)
            wing.keyframe_insert("location", frame=frame)
        moves = wing.animation_data
        action, moves.action = moves.action, None  # named by Blender, after the object
        row = moves.nla_tracks.new()
        row.name, row.mute = track, track == "Fold"
        strip = row.strips.new(track, 1, action)
        strip.scale, strip.extrapolation = 2, "NOTHING"  # half as fast, and nowhere before it starts
bpy.context.scene.frame_end = 49
save("Wings")

fresh()
lid = box("Lid", (1, 0.6, 0.1), (0, 0, 0.5), coat("Wood", (0.4, 0.2, 0.1)))
steps = box("Steps", (0.3, 0.3, 0.1), (0, -1, 0), coat("Stone", (0.5, 0.5, 0.5)))
more = steps.modifiers.new("Array", "ARRAY")
for frame, angle, count in (1, 0, 1), (25, 1.5, 5):
    lid.rotation_euler.x, more.count = angle, count
    lid.keyframe_insert("rotation_euler", frame=frame)
    more.keyframe_insert("count", frame=frame)
lid.animation_data.action.name, steps.animation_data.action.name = "Open", "Grow"
drawer = box("Drawer", (0.8, 0.5, 0.2), (0, 0, 0.2), lid.data.materials[0])
for frame, y in (1, 0), (25, -0.4):
    drawer.location.y = y
    drawer.keyframe_insert("location", frame=frame)
drawer.animation_data.action.name = "Slide"
bpy.context.scene.frame_end = 25
save("Growing")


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
for ball in [o for o in bpy.data.objects if not o.name.startswith("Outline")]:
    bpy.data.objects.remove(ball)
save("Outline")

fresh()
box("Post", (0.2, 0.2, 2), (0, 0, 1), coat("Iron", (0.1, 0.1, 0.1)))
box("Arm", (0.8, 0.1, 0.1), (0.3, 0, 1.9), coat("Brass", (0.6, 0.4, 0.1)))
box("Lamp", (0.3, 0.3, 0.3), (0.6, 0, 1.6), drawn("Lit", (1, 0.6, 0.2)))
save("Lamp")

# A little more than a box has, and too little to take much away from.
fresh()
bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.1, depth=0.1)
bpy.context.object.name = "Knob"
bpy.context.object.data.materials.append(coat("Brass", (0.8, 0.6, 0.2)))
save("Knob")

fresh()
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 1), segments=48, ring_count=32)
head = bpy.context.object
head.name = "Head"
head.data.materials.append(coat("Skin", (0.8, 0.45, 0.3)))
cut = min((v.co.z for v in head.data.vertices), key=lambda z: abs(z + 0.35))
mesh = bmesh.new()
mesh.from_mesh(head.data)
bmesh.ops.split_edges(mesh, edges=[e for e in mesh.edges if all(abs(v.co.z - cut) < 1e-4 and v.co.y < 0 and abs(v.co.x) < 0.42 for v in e.verts)])
mesh.to_mesh(head.data)
mesh.free()
chin = {i for face in head.data.polygons if face.center.z < cut for i in face.vertices}
head.shape_key_add(name="Basis")
for i, point in enumerate(head.shape_key_add(name="Open").data):
    if i in chin and point.co.y < 0:
        point.co.z -= 0.28 * max(0, 1 - (point.co.x / 0.45) ** 2) * max(0, 1 - abs(point.co.z - cut) / 0.15)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, -0.3, 0.62), segments=24, ring_count=16)  # well behind whatever moves
bpy.context.object.name = "Teeth"
bpy.context.object.data.materials.append(coat("Enamel", (0.95, 0.95, 0.9)))
keys = head.data.shape_keys
for frame, value in (1, 0), (12, 1), (25, 0):
    keys.key_blocks["Open"].value = value
    keys.key_blocks["Open"].keyframe_insert("value", frame=frame)
action, keys.animation_data.action = keys.animation_data.action, None
row = keys.animation_data.nla_tracks.new()
row.name, row.mute = "Talk", True
row.strips.new("Talk", 1, action)
keys.key_blocks["Open"].value = 0
bpy.context.scene.frame_end = 25
save("Talker")

fresh()
weave = coat("Cloth", (0.02, 0.3, 0.3)), coat("Thread", (0.9, 0.8, 0.6)), coat("Dye", (0.8, 0.2, 0.02))
bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60, size=2, location=(0, 0, 2), rotation=(math.pi / 2, 0, 0))
blanket = bpy.context.object
blanket.name = "Blanket"
for material in weave:
    blanket.data.materials.append(material)
for face in blanket.data.polygons:
    far = abs(face.center.x) + abs(face.center.y)
    face.material_index = 2 if far < 0.25 else 1 if far < 0.55 else 0
box("Crate", (1, 1, 1), (-2, 0, 0.5), coat("Pine", (0.6, 0.4, 0.2)))
for x in -2, 2:  # two of a kind, and only the second can be seen
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(x, 0, 0.5), segments=24, ring_count=16)
    bpy.context.object.name = f"Ball {x}"
    bpy.context.object.data.materials.append(weave[2])
sign, letters = box("Sign", (0.6, 0.1, 0.6), (2, 0, 1.6), drawn("Neon", (1, 1, 1))), bpy.data.images.new("Letters", 16, 16)
letters.pixels = [v for i in range(256) for v in ((1, 0.4, 0.1, 1) if i // 64 % 2 else (0.1, 0.6, 1, 1))]
letters.pack()
tree = bpy.data.materials["Neon"].node_tree
text = tree.nodes.new("ShaderNodeTexImage")
text.image = letters
tree.links.new(text.outputs["Color"], next(n for n in tree.nodes if n.type == "EMISSION").inputs["Color"])
save("Stall")

fresh()
box("Crate", (1, 1, 1), (0, 0, 0.5), coat("Painted", (1, 1, 1)))
own = out / "Linked" / "textures" / "Linked_color.png"  # just where the game file would keep its own
own.parent.mkdir(parents=True)
picture = bpy.data.images.new("Planks", 64, 64)
picture.filepath_raw, picture.file_format = str(own), "PNG"
picture.save()
tree = bpy.data.materials["Painted"].node_tree
planks = tree.nodes.new("ShaderNodeTexImage")
planks.image = bpy.data.images.load(str(own))
tree.links.new(planks.outputs["Color"], next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
save("Linked")
twin = out / "Twin" / "textures" / "Twin_color.png"  # the same file under another name
fetched = out / "Fetched" / "textures" / "Fetched_color.png"  # Blender packs what it fetches from a .gltf
for place in twin, fetched:
    place.parent.mkdir(parents=True)
(out / "shared.png").write_bytes(own.read_bytes())
os.link(out / "shared.png", twin)
planks.image = bpy.data.images.load(str(out / "shared.png"))
save("Twin")
(out / "Fetched_color.png").write_bytes(own.read_bytes())  # the exporter names its copy after this
planks.image = bpy.data.images.load(str(out / "Fetched_color.png"))
bpy.ops.export_scene.gltf(filepath=str(out / "Fetched" / "Fetched.gltf"), export_format="GLTF_SEPARATE", export_texture_dir="textures")


def slides(ob, **keys):
    """Give it an action that moves it along x, steadily from key to key."""
    for frame, x in keys.items():
        ob.location.x = x
        ob.keyframe_insert("location", frame=int(frame[1:]))
    moves = ob.animation_data
    action, moves.action = moves.action, None
    for curve in action.layers[0].strips[0].channelbags[0].fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    return action


fresh()
slider = box("Slider", (0.5, 0.5, 0.5), (0, 0, 0.25), coat("Red", (0.8, 0.1, 0.1)))
along = slides(slider, f1=0, f25=2.4)
ranged = along.copy()
ranged.use_frame_range, ranged.frame_start, ranged.frame_end = True, 1, 25
for name, action, how in (
    ("Half", along, dict(scale=2)),
    ("Middle", along, dict(action_frame_start=7, action_frame_end=19, scale=2)),
    ("Back", along, dict(use_reverse=True)),
    ("Twice", along, dict(repeat=2)),
    ("Ranged", ranged, dict(scale=2)),
):
    track = slider.animation_data.nla_tracks.new()
    track.name, track.mute = name, True
    strip = track.strips.new(name, 1, action)
    for what, value in how.items():
        setattr(strip, what, value)
save("Slider")

# As most libraries of movements are, 0.7 and 1 second long. And one put together from two of them, made at 30 and at 24 to the second.
for file, rate, clips in ("Quick", 30, (("Run", "f22"), ("Wait", "f31"))), ("Mixed", 120, (("Run", "f85"), ("Wait", "f126"))):
    fresh()
    bpy.context.scene.render.fps = rate
    slider = box("Slider", (0.5, 0.5, 0.5), (0, 0, 0.25), coat("Red", (0.8, 0.1, 0.1)))
    for name, last in clips:
        action = slides(slider, f1=0, **{last: 2.4})
        track = slider.animation_data.nla_tracks.new()
        track.name = action.name = name
        track.strips.new(name, 1, action)
    bpy.ops.export_scene.gltf(filepath=str(out / f"{file}.glb"), export_anim_slide_to_zero=True)
    if file == "Quick":
        bpy.ops.export_scene.gltf(filepath=str(out / "Beacon.gltf"), export_format="GLTF_SEPARATE", export_anim_slide_to_zero=True)

fresh()
late = box("Late", (0.5, 0.5, 0.5), (0, 0, 0.25), coat("Red", (0.8, 0.1, 0.1)))
run = slides(late, f1=0, f17=2.4)
run.name = "Run"
for curve in run.layers[0].strips[0].channelbags[0].fcurves:
    curve.keyframe_points[-1].co.x = 17.5
track = late.animation_data.nla_tracks.new()
track.name, track.mute = "Run", True
track.strips.new("Run", 1, run).action_frame_end = 17.5
save("Late")

fresh()
beads = []  # one thing to draw, however often a part of it comes back
for k in range(8):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=5, location=(k % 2 * 10, k // 2 % 2 * 10, 5 + k // 4 * 10))
    beads.append(bpy.context.object)
beads.append(box("Post", (1, 1, 3), (-15, 0, 1.5)))
for bead in beads:
    bead.data.materials.clear()
    bead.data.materials.append(bpy.data.materials.get("Red") or coat("Red", (0.8, 0.1, 0.1)))
with bpy.context.temp_override(active_object=beads[0], object=beads[0], selected_editable_objects=beads, selected_objects=beads):
    bpy.ops.object.join()
save("Beads")

fresh()
held = box("Held", (0.5, 0.5, 0.5), (0, 0, 0.25), coat("Red", (0.8, 0.1, 0.1)))
held.animation_data_create().action = slides(held, f1=0, f25=2.4)
bpy.context.scene.frame_end = 97  # and there it stays
save("Held")

fresh()
for k in range(3):
    part = box(f"Part {k}", (0.5, 0.5, 0.5), (0, k, 0.25), coat(f"Coat {k}", (0.8, 0.1 * k, 0.1)))
    action = slides(part, f1=0, f25=1)
    if k:
        part.animation_data.action = action
    else:  # the name that movements without one get
        track = part.animation_data.nla_tracks.new()
        track.name = "Play"
        track.strips.new("Play", 1, action)
bpy.context.scene.frame_end = 25
save("Trio")

fresh()
pot, bud = box("Pot", (0.5, 0.5, 0.5), (0, 0, 0.25), coat("Clay", (0.6, 0.3, 0.2))), box("Bud", (0.2, 0.2, 0.6), (0, 0, 0.8), coat("Green", (0.1, 0.6, 0.1)))
pot.animation_data_create().action = slides(pot, f1=0, f25=0.1)
for frame, size in (1, 0), (25, 1):
    bud.scale = (size,) * 3
    bud.keyframe_insert("scale", frame=frame)
bpy.context.scene.frame_end = 25
bpy.context.scene.frame_set(1)
save("Sprout")
bpy.data.objects.remove(bud)
bpy.ops.export_scene.gltf(filepath=str(out / "Budless.glb"))

fresh()
bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=20, size=2)
drum = bpy.context.object
drum.name = "Drum"
drum.data.materials.append(coat("Hide", (0.8, 0.7, 0.5)))
drum.shape_key_add(name="Basis")
for name, way in ("In", -0.4), ("Out", 0.4):  # added up, they cancel
    shape = drum.shape_key_add(name=name, from_mix=False)
    for point in shape.data:
        point.co.z += way * max(0, 1 - point.co.length)
    for frame, value in (1, 0), (13 if way < 0 else 25, 1):
        shape.value = value
        shape.keyframe_insert("value", frame=frame)
bpy.context.scene.frame_end = 25
bpy.context.scene.frame_set(1)
save("Drum")

fresh()
timed = box("Timed", (1, 1, 1), (0, 0, 0.5), coat("Red", (0.8, 0.1, 0.1)))
timed.shape_key_add(name="Basis")
for point in timed.shape_key_add(name="Far").data:
    point.co.x += 1
keys = timed.data.shape_keys
keys.use_relative = False
keys.eval_time = sum(key.frame for key in keys.key_blocks) / 2
save("Timed")

fresh()
bpy.ops.mesh.primitive_plane_add(size=2, rotation=(math.pi / 2, 0, 0))
bars, slats = coat("Bars", (1, 1, 1)), bpy.data.images.new("Slats", 256, 256, alpha=True)
bpy.context.object.data.materials.append(bars)
slats.pixels = [v for y in range(256) for x in range(256) for v in ((1, 0, 0, 1) if y % 2 else (0, 1, 0, 0))]  # red bars, and green nobody can see
slats.pack()
tree = bars.node_tree
look = tree.nodes.new("ShaderNodeTexImage")
look.image, look.interpolation = slats, "Closest"
shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
tree.links.new(look.outputs["Color"], shader.inputs["Base Color"])
tree.links.new(look.outputs["Alpha"], shader.inputs["Alpha"])
save("Fence")

fresh()
# A ball whose grey is the one pictures are often taken on, which hides it there.
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
bpy.context.object.data.materials.append(drawn("Slate", [((channel / 255 + 0.055) / 1.055) ** 2.4 for channel in (107, 111, 120)]))
save("Slate")

for name, sides in ("Snow", (-1, 1)), ("Cap", (0,)):  # a cover in two halves that meet along the ridge, and one in one piece
    fresh()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    bpy.context.object.data.materials.append(coat("Body", (0.01, 0.01, 0.01)))
    white = coat("White", (1, 1, 1))
    for side in sides:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.01)  # just above the dark ball
        half = bpy.context.object
        half.data.materials.append(white)
        bm = bmesh.new()
        bm.from_mesh(half.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.001 or side * v.co.x < -0.001], context="VERTS")
        for v in bm.verts:
            if abs(v.co.x) < 0.001:
                v.co.x = 0
        bm.to_mesh(half.data)
        bm.free()
        solid = half.modifiers.new("Thickness", "SOLIDIFY")
        solid.thickness = 0.003
    for part in bpy.context.scene.objects:
        part.scale = (5, 5, 5)
    save(name)
