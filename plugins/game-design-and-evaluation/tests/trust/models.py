"""Models as somebody else may hand them over: they name files outside their own folder, or differ only in what lies beside them. Every box is one metre wide and deep."""

import json
import os
from pathlib import Path
import re
import shutil
import sys

import bpy
import numpy as np

out = Path(sys.argv[-1])
HUES = dict(red=(0.8, 0.02, 0.02), blue=(0.02, 0.05, 0.9), green=(0.02, 0.6, 0.05), yellow=(0.9, 0.7, 0.02))
SECRET = "a word that nobody may ever read"  # 32 letters


def picture(path, hue):
    """Sixteen dots each way, all of one colour."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = bpy.data.images.new("dots", 16, 16)
    image.pixels.foreach_set(np.tile(np.float32([*HUES[hue], 1]), 256))
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    bpy.data.images.remove(image)
    return path


def wearing(path):
    """A material that shows a picture and nothing else."""
    made = bpy.data.materials.new(path.stem)
    made.use_nodes = True
    shown = made.node_tree.nodes.new("ShaderNodeTexImage")
    shown.image = bpy.data.images.load(str(path))
    made.node_tree.links.new(shown.outputs[0], made.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return made


def plain(hue):
    """A material of one colour, called the same whichever that is."""
    made = bpy.data.materials.new("plain" if hue in ("red", "blue") else hue)
    made.use_nodes = True
    made.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*HUES[hue], 1)
    return made


def box(tall, *worn):
    """Its front wears the first of these pictures or colours, and the rest of it the second."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, tall / 2))
    ob = bpy.context.object
    ob.name = ob.data.name = "Box"
    ob.scale.z = tall
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    for path in worn:
        ob.data.materials.append(wearing(path) if isinstance(path, Path) else plain(path))
    for face in ob.data.polygons:
        face.material_index = int(face.normal.y > -0.5) * (len(worn) - 1)
    return ob


def separate(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLTF_SEPARATE", export_keep_originals=False)
    return json.loads(path.read_text(encoding="utf-8"))


# What nobody has handed over, and what's in the same folder as a model and has nothing to do with it.
guest = out / "guest"
picture(out / "secret.png", "yellow")
(out / "secret.txt").write_text(SECRET, encoding="utf-8")
own = picture(guest / "textures" / "own.png", "green")
(guest / "diary.txt").write_text(SECRET[::-1], encoding="utf-8")
if hasattr(os, "symlink"):
    os.symlink(out / "secret.png", guest / "link.png")

# A game file whose front wears a picture of its own. The rest wears one from outside, by another way in each file, and it names two texts as pictures that none of it wears.
other = picture(guest / "other.png", "blue")
box(1, own, other)
told = separate(guest / "Letter.gltf")
at = next(i for i, image in enumerate(told["images"]) if image["name"] == "other")
own_uri = told["images"][1 - at]["uri"]
for name, uri in dict(Letter="../secret.png", Whole=str(out / "secret.png"), Coded="%2e%2e/secret.png", Linked="link.png", Dressed="data:/../../secret.png", Slashed="textures\\..\\..\\secret.png").items():
    some = json.loads(json.dumps(told))
    some["images"][at] = dict(name="other", uri=uri)
    some["images"] += [dict(name="a", uri="../secret.txt"), dict(name="b", uri="diary.txt")]
    some["buffers"][0]["uri"] = "Letter.bin"
    (guest / f"{name}.gltf").write_text(json.dumps(some), encoding="utf-8")
other.unlink()
some = json.loads(json.dumps(told))  # and one from Windows, all of whose files are its own
some["images"], some["buffers"][0]["uri"] = [dict(image, uri="textures\\own.png") for image in told["images"]], "Letter.bin"
(guest / "Windows.gltf").write_text(json.dumps(some), encoding="utf-8")
shutil.copy(guest / "Letter.bin", out / "far.bin")
some = json.loads(json.dumps(told))
some["buffers"][0]["uri"], some["images"][at]["uri"] = "../far.bin", own_uri
(guest / "Far.gltf").write_text(json.dumps(some), encoding="utf-8")

# The same model in the kinds of file that programs hand to each other.
for name in "Cup", "Mug":
    box(1, own, picture(out / "secret.png", "yellow"))
    bpy.ops.wm.obj_export(filepath=str(guest / f"{name}.obj"), path_mode="RELATIVE" if name == "Cup" else "ABSOLUTE")
if hasattr(bpy.ops.export_scene, "fbx"):
    bpy.ops.export_scene.fbx(filepath=str(guest / "Jar.fbx"), path_mode="ABSOLUTE")
keep = dict(export_textures_mode="KEEP") if "export_textures_mode" in bpy.ops.wm.usd_export.get_rna_type().properties else {}
bpy.ops.wm.usd_export(filepath=str(guest / "Urn.usda"), relative_paths=True, **keep)

# The same with a picture in several pieces, of which none is called what the file says.
shutil.copy(out / "secret.png", out / "scan.1001.png")
(guest / "Tiles.usda").write_text(re.sub(r"@[^@]*secret\.png@", "@../scan.<UDIM>.png@", (guest / "Urn.usda").read_text(encoding="utf-8")), encoding="utf-8")

# A .blend that wears one, as it may, another that wears it another way, and one that takes its shape from it.
bpy.data.images.load(str(picture(out / "sketch.png", "red"))).use_fake_user = True  # which nobody sees
bpy.ops.object.empty_add(type="IMAGE")
bpy.context.object.data = bpy.data.images["sketch.png"]  # and which hangs beside the model, to work by
bpy.ops.wm.save_as_mainfile(filepath=str(guest / "Vase.blend"), relative_remap=True)
box(1, own)
made = bpy.data.materials.new("around")
made.use_nodes = True
shown = made.node_tree.nodes.new("ShaderNodeTexEnvironment")
shown.image = bpy.data.images.load(str(out / "secret.png"))
made.node_tree.links.new(shown.outputs[0], made.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
bpy.context.object.data.materials[0] = made
bpy.ops.wm.save_as_mainfile(filepath=str(guest / "Globe.blend"))
ob = box(1, own)
pushed = bpy.data.textures.new("pushed", "IMAGE")
pushed.image = bpy.data.images.load(str(out / "secret.png"))
ob.modifiers.new("Pushed", "DISPLACE").texture = pushed
bpy.ops.wm.save_as_mainfile(filepath=str(guest / "Rock.blend"))

# And two with nodes that make a cube for every letter of a text: one outside, and one that lies beside the model.
ob = box(1, own)
tree = bpy.data.node_groups.new("Reads", "GeometryNodeTree")
for way in "INPUT", "OUTPUT":
    tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
kinds = "NodeGroupInput", "NodeGroupOutput", "GeometryNodeImportText", "FunctionNodeStringLength", "GeometryNodeMeshLine", "GeometryNodeInstanceOnPoints", "GeometryNodeMeshCube", "GeometryNodeRealizeInstances", "GeometryNodeJoinGeometry"
comes, goes, text, long, line, put, cube, real, both = map(tree.nodes.new, kinds)
text.inputs["Path"].default_value = str(guest / "diary.txt")
cube.inputs["Size"].default_value = (0.1, 0.1, 0.1)
line.inputs["Offset"].default_value = (0.2, 0, 0)
for source, sink in ((text.outputs[0], long.inputs[0]), (long.outputs[0], line.inputs["Count"]), (line.outputs[0], put.inputs["Points"]), (cube.outputs["Mesh"], put.inputs["Instance"]), (put.outputs[0], real.inputs[0]),
                     (comes.outputs[0], both.inputs[0]), (real.outputs[0], both.inputs[0]), (both.outputs[0], goes.inputs[0])):
    tree.links.new(source, sink)
ob.modifiers.new("Reads", "NODES").node_group = tree
bpy.ops.wm.save_as_mainfile(filepath=str(guest / "Diary.blend"))
text.inputs["Path"].default_value = str(out / "secret.txt")
bpy.ops.wm.save_as_mainfile(filepath=str(guest / "Reads.blend"))

# Four cubes with a colour for each side, every one turned a quarter further than the one before, so that only its colours tell which side of it is red.
AROUND = {(0, -1): 0, (1, 0): 1, (0, 1): 2, (-1, 0): 3}  # its front, its left, its back and its right
def die(turned):
    for face in box(1, "red", "blue", "green", "yellow").data.polygons:
        face.material_index = (AROUND.get((round(face.normal.x), round(face.normal.y)), 0) + turned) % 4


for turned in range(4):
    die(turned)
    bpy.ops.export_scene.gltf(filepath=str(out / f"Die{turned}.glb"))


# What stands behind something that one can see through: a die under a shell that's cut away all over, a red box with a card on each side that shows a round leaf and nothing else, and one in a case
# of glass.
def within(name, sheets, leaf=0.0, glass=False):
    """What was made last, with something around it. sheets: each as (what it is, how large, where, how it's turned). leaf: how much of each its leaf covers."""
    y, x = np.mgrid[:32, :32] - 15.5
    dots = np.zeros((32, 32, 4), np.float32)
    dots[..., :3], dots[..., 3] = HUES["green"], np.hypot(x, y) < 16 * leaf
    image = bpy.data.images.new(name, 32, 32, alpha=True)
    image.pixels.foreach_set(dots.ravel())
    image.filepath_raw, image.file_format = str(out / f"{name}.png"), "PNG"
    image.save()
    made = bpy.data.materials.new("around")
    made.use_nodes = True
    shader = made.node_tree.nodes["Principled BSDF"]
    if glass:
        shader.inputs["Transmission Weight"].default_value, shader.inputs["Roughness"].default_value = 1, 0
    else:
        shown = made.node_tree.nodes.new("ShaderNodeTexImage")
        shown.image = image
        made.node_tree.links.new(shown.outputs["Color"], shader.inputs["Base Color"])
        made.node_tree.links.new(shown.outputs["Alpha"], shader.inputs["Alpha"])
    for add, size, place, turned in sheets:
        getattr(bpy.ops.mesh, f"primitive_{add}_add")(size=size, location=place, rotation=turned)
        bpy.context.object.data.materials.append(made)
    told = separate(out / f"{name}.gltf")
    for material in told["materials"]:
        if "alphaMode" in material:  # it's there or it isn't, as with any leaf in a game
            material["alphaMode"] = "MASK"
    (out / f"{name}.gltf").write_text(json.dumps(told), encoding="utf-8")


shell = [("cube", 1.3, (0, 0, 0.5), (0, 0, 0))]
die(1)
within("Veil", shell)
box(1, "red")
within("Case", shell, glass=True)
box(1, "red")
within("Twig", [("plane", 1.6, (0.7 * np.sin(a), -0.7 * np.cos(a), 0.5), (np.pi / 2, 0, a)) for a in np.arange(4) * np.pi / 2], leaf=0.5)

# A box in a quilt of many colours, of which none stands out from the rest.
quilt = bpy.data.images.new("quilt", 32, 32)
quilt.pixels.foreach_set(np.concatenate([np.random.default_rng(5).uniform(0.15, 0.85, (32, 32, 3)), np.ones((32, 32, 1))], 2).astype(np.float32).ravel())
quilt.filepath_raw, quilt.file_format = str(out / "quilt.png"), "PNG"
quilt.save()
box(1, out / "quilt.png")
bpy.ops.export_scene.gltf(filepath=str(out / "Quilt.glb"))

# Two versions whose main file is the same, letter for letter. What differs lies beside it: its numbers and its picture, or its colours. One keeps its numbers in a folder inside its own.
for folder, tall, hue in ("before", 1, "red"), ("after", 3, "blue"):
    home = out / folder
    box(tall, picture(home / "skin.png", hue))
    kept = separate(home / "Fox.gltf")
    (home / "parts").mkdir()
    shutil.move(home / kept["buffers"][0]["uri"], home / "parts" / "Fox.bin")
    kept["buffers"][0]["uri"], kept["images"][0]["uri"] = "parts/Fox.bin", "skin.png"
    for one in kept["accessors"]:  # which say how far the corners reach
        one.pop("min", None), one.pop("max", None)
    (home / "Fox.gltf").write_text(json.dumps(kept, sort_keys=True), encoding="utf-8")
    box(1, hue)
    bpy.ops.wm.obj_export(filepath=str(home / "Hen.obj"))
shutil.copy(out / "before" / "Fox.gltf", out / "after" / "Fox.gltf")
assert (out / "before" / "Hen.obj").read_bytes() == (out / "after" / "Hen.obj").read_bytes()
assert len({(out / folder / "parts" / "Fox.bin").stat().st_size for folder in ("before", "after")}) == 1
