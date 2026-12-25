"""Small models whose differences are known, because they were made here."""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

out = Path(sys.argv[-1])
HUES = dict(red=(0.8, 0.02, 0.02), blue=(0.02, 0.05, 0.9), green=(0.02, 0.6, 0.05), yellow=(0.9, 0.7, 0.02), white=(0.8, 0.8, 0.8))


def paint(hue):
    """A plain material. hue: one of HUES, or red, green and blue as shares of the light."""
    m = bpy.data.materials.new(str(hue))
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*HUES.get(hue, hue), 1)
    return m


def box(size, place, hue, front=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=place)
    ob = bpy.context.object
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for one in filter(None, (hue, front)):
        ob.data.materials.append(paint(one))
    for face in ob.data.polygons:
        face.material_index = int(bool(front) and face.normal.y < -0.5)
    return ob


def save(name, *boxes):
    """One file with these boxes in it, each (size, place, hue, front)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for one in boxes:
        box(*one)
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")


whole = (1, 1, 1), (0, 0, 0.5), "red", "blue"
save("Plain", whole)
save("Knob", whole, ((0.16, 0.16, 0.16), (0.58, 0.1, 0.75), "green"))  # on its own left side, three quarters up
save("Painted", ((1, 1, 1), (0, 0, 0.5), "red", "yellow"))
save("Moved", ((1, 1, 1), (3, 2, 1.5), "red", "blue"))
save("Shrunk", ((0.3, 0.3, 0.3), (0, 0, 0.15), "red", "blue"), ((0.048, 0.048, 0.048), (0.174, 0.03, 0.225), "green"))  # the one with the knob, at a scale that went wrong

shop = ((3, 1, 2), (0, 0, 1), "red", None), ((0.8, 0.1, 1.4), (0.8, -0.5, 0.7), "blue", None), ((3.2, 1.2, 0.2), (0, 0, 2.1), "yellow", None)
save("Shop", *shop)
bpy.ops.wm.read_factory_settings(use_empty=True)
for one in shop:
    box(*one)
bpy.context.view_layer.update()
for one in bpy.context.scene.objects:  # by hand, since Blender 4.5 and 5 rotate the same request opposite ways
    one.matrix_world = Matrix.Rotation(math.radians(90), 4, "Z") @ one.matrix_world
bpy.ops.export_scene.gltf(filepath=str(out / "Shop turned.glb"), export_format="GLB")

save("Button", ((1, 1, 1), (0, 0, 0.5), "red", None), ((0.02, 0.02, 0.02), (0.2, -0.51, 0.6), "green", None))  # a tiny thing far in front of the middle

bpy.ops.wm.read_factory_settings(use_empty=True)  # one with the same small picture on every side: 64 dots to a metre
crate = box((1, 1, 1), (0, 0, 0.5), "white")
crate.name = "Crate"
picture = bpy.data.images.new("planks", 64, 64)
picture.pixels.foreach_set([value for k in range(64 * 64) for value in (0.6 * (k // 8 % 2) + 0.2, 0.3, 0.1, 1.0)])
picture.pack()
tree = crate.data.materials[0].node_tree
wears = tree.nodes.new("ShaderNodeTexImage")
wears.image = picture
tree.links.new(wears.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
for face in crate.data.polygons:
    for corner, at in zip(face.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
        crate.data.uv_layers.active.data[corner].uv = at
bpy.ops.export_scene.gltf(filepath=str(out / "Crate.glb"), export_format="GLB")

# A hand on a stick: a palm, a short finger of two pieces and a long ribbon of nine, each held by a bone of its own. The finger and the ribbon hang on the palm, piece by piece.
# The knuckle before the finger and the end after it hold nothing themselves, as in many skeletons
bpy.ops.wm.read_factory_settings(use_empty=True)
HAND = {"hand": ((0.4, 0.2, 0.4), (0, 0, 1.0), None), "knuckle": (None, (0, 0, 1.2), "hand"), "finger 1": ((0.1, 0.1, 0.1), (0, 0, 1.25), "knuckle"), "finger 2": ((0.1, 0.1, 0.08), (0, 0, 1.34), "finger 1"), "finger end": (None, (0, 0, 1.4), "finger 2")}
HAND |= {f"ribbon {k}": ((0.1, 0.1, 0.1), (0.25, 0, 1.05 - 0.1 * k), f"ribbon {k - 1}" if k > 1 else "hand") for k in range(1, 10)}
rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name, (size, place, on) in HAND.items():
    bone = rig.data.edit_bones.new(name)
    bone.head, bone.tail = place, (place[0], place[1], place[2] + 0.1)
    bone.parent = rig.data.edit_bones.get(on or "")
bpy.ops.object.mode_set(mode="OBJECT")
for name, (size, place, _) in HAND.items():
    if not size:
        continue
    piece = box(size, place, "red")
    piece.name = f"{name} piece"
    piece.vertex_groups.new(name=name).add(range(8), 1.0, "REPLACE")
    piece.modifiers.new("Rig", "ARMATURE").object, piece.parent = rig, rig
bpy.ops.export_scene.gltf(filepath=str(out / "Hand.glb"), export_format="GLB")

# Two whose head is called just like the bone that carries it, but for a capital, while a braid as long as the whole of them hangs on that bone too. The head's shape moves as well, so Blender needs two things for
# it and calls the one that's seen after its mesh, which is Cube.001
for name, hue in ("Doll", "red"), ("Doll after", "green"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bone = rig.data.edit_bones.new("head")
    bone.head, bone.tail = (0, 0, 1.6), (0, 0, 2)
    bpy.ops.object.mode_set(mode="OBJECT")
    for part, size, place, colour in ("Body", (0.6, 0.4, 1.6), (0, 0, 0.8), "white"), ("Head", (0.4, 0.4, 0.4), (0, 0, 1.8), hue), ("Braid", (0.1, 0.1, 2), (0, 0.4, 1), "yellow"):
        piece = box(size, place, colour)
        piece.name = part
        if part == "Body":
            continue
        piece.vertex_groups.new(name="head").add(range(8), 1.0, "REPLACE")
        piece.modifiers.new("Rig", "ARMATURE").object, piece.parent = rig, rig
        if part == "Head":
            piece.shape_key_add(name="Basis")
            piece.shape_key_add(name="Nod").data[0].co.z += 0.02
            for frame, much in (1, 0), (12, 1), (24, 0):
                piece.data.shape_keys.key_blocks["Nod"].value = much
                piece.data.shape_keys.key_blocks["Nod"].keyframe_insert("value", frame=frame)
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")

# A cart whose four bouncing wheels all have the same name in its file, and so have its two paints. Blender gives each a name of its own, so that's done in the file, where a space more changes nothing
bpy.ops.wm.read_factory_settings(use_empty=True)
for k in range(4):
    wheel = box((0.3, 0.3, 0.3), (k, 0, 0.15), ("red", "blue")[k % 2])
    wheel.name = "Wheel"
    for frame, up in (1, 0.15), (12, 0.6 + 0.1 * k), (24, 0.15):
        wheel.location.z = up
        wheel.keyframe_insert("location", frame=frame)
bpy.ops.export_scene.gltf(filepath=str(out / "Cart.glb"), export_format="GLB")
data = (out / "Cart.glb").read_bytes()
for name, same in *[(f"Wheel.{k:03}", "Wheel") for k in (1, 2, 3)], ("blue", "red"):
    assert f'"name":"{name}"'.encode() in data
    data = data.replace(f'"name":"{name}"'.encode(), f'"name":"{same}"'.encode() + b" " * (len(name) - len(same)))
(out / "Cart.glb").write_bytes(data)

(out / "many").mkdir()
for i in range(18):  # each of another size and colour, and with four times as many triangles as the one three before it
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = box((0.2 * 1.3**i, 0.3, 0.1 + 0.1 * (i % 5)), (0, 0, 0), tuple(0.5 + 0.45 * math.cos(i + k * 2.1) for k in range(3)))
    for _ in range(i // 3):
        more = ob.modifiers.new("more", "SUBSURF")
        more.subdivision_type = "SIMPLE"
    bpy.ops.export_scene.gltf(filepath=str(out / "many" / f"Thing {i:02}.glb"), export_format="GLB", export_apply=True)
