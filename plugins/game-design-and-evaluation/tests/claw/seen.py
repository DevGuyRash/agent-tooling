"""Has the claw go for models that are awkward to look at, in the whole place, and tells what came of it. Runs inside Blender."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "game-assets" / "scripts"))

import worlds  # noqa: E402
from worlds import rounds, toys  # noqa: E402
from worlds.places import claw_machine  # noqa: E402

LOW, HIGH = np.array([-0.5, -0.5, 0]), np.array([0.5, 0.5, 1])
BOX = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (0, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def model(points, faces=(), edges=(), picture=False):
    mesh = bpy.data.meshes.new("model")
    mesh.from_pydata(points, edges, faces)
    ob = bpy.data.objects.new("model", mesh)
    bpy.context.scene.collection.objects.link(ob)
    if picture:
        material, image = bpy.data.materials.new("painted"), bpy.data.images.new("paint", 64, 64)
        if material.node_tree is None:  # before Blender 5
            material.use_nodes = True
        node = material.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        material.node_tree.links.new(node.outputs[0], material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
        mesh.materials.append(material)
    bpy.context.view_layer.update()
    return ob


def there():
    return {kind: len(getattr(bpy.data, kind)) for kind in ("objects", "meshes", "images", "materials", "actions", "collections", "node_groups", "lights")}


def told(name="claw-machine-that-wins", **asked):
    """Where the middle of the model is in every picture, in metres of the machine, and how high its lowest corner."""
    ob = model(**asked)
    place = worlds.build(name, LOW, HIGH, hidden=False, detail=0.1, held=[ob])
    machine, scene = next(one for one in place.collection.objects if one.name.startswith("machine") and not one.name[7:].strip(".0123456789")), bpy.context.scene
    seen = []
    for frame in range(place.frames):
        scene.frame_set(frame)
        way = machine.matrix_world.inverted() @ ob.matrix_world
        corners = np.array([way @ Vector(corner) for corner in BOX[0]])
        seen.append([*corners.mean(0), corners[:, 2].min()])
    place.leave()
    parent = ob.parent
    bpy.data.meshes.remove(ob.data)
    return np.array(seen), place, parent


plain, place, _ = told(points=BOX[0], faces=BOX[1])
loose, *_ = told(points=[*BOX[0], (100, 0, 0)], faces=BOX[1])
right, back, rim = claw_machine.CX, claw_machine.CY, claw_machine.RIM
inside = (plain[:, 0] < right) & (plain[:, 1] < back) & (plain[:, 3] < 0.06) & (plain[:, 3] > -0.06)
frames = np.flatnonzero(inside)
print("WINS " + json.dumps(dict(seconds=len(frames) / place.fps, still=float(np.abs(np.diff(plain[frames[len(frames) // 2 : -4], :3], axis=0)).max()) if len(frames) > 12 else 9.0, loose=float(np.abs(plain - loose).max()))), flush=True)

# A card has no thickness. How far the camera then is from where it stands for one that's all but flat.
off = []
for axis in np.eye(3):
    low, high = LOW + axis * (HIGH - LOW) / 2, HIGH - axis * (HIGH - LOW) / 2
    off.append(float(np.abs(np.subtract(worlds.best_view("claw-machine", low, high).at, worlds.best_view("claw-machine", low, high + axis * 1e-6).at)).max()))
print("FLAT " + json.dumps(off), flush=True)

# Something in the same file that isn't in the picture, and a box that's drawn round more than this model.
notes, whole, aside, left_out = [], model(*BOX), model(*BOX), bpy.data.collections.new("an older one")
aside.name, aside.parent = "aside", whole
bpy.context.scene.collection.objects.unlink(aside)
bpy.context.scene.collection.children.link(left_out)
left_out.objects.link(aside)
bpy.context.view_layer.layer_collection.children[left_out.name].exclude = True
for low, high in (LOW, HIGH), (LOW * 1.3, HIGH * 1.3):
    place = worlds.build("claw-machine", low, high, hidden=False, detail=0.1, held=[whole])
    notes.append(place.note)
    if len(notes) == 1:
        seen = [one.object.original.name for one in bpy.context.evaluated_depsgraph_get().object_instances if one.show_self]
    place.leave()
print("SHOWN " + json.dumps(dict(model=seen.count(whole.name), aside=seen.count("aside"), notes=notes)), flush=True)
bpy.data.batch_remove([aside.data, whole.data, left_out])

# How deep everybody in the heap is in its floor at most, while the model lies on them and while it's carried. Among them is somebody tall with a large head on thin legs, and one is named of whom
# there's nothing to see.
thin = [(x * wide, y * deep, low + z * (high - low)) for wide, deep, low, high in ((0.06, 0.06, 0, 0.6), (0.6, 0.5, 0.6, 1)) for x, y, z in BOX[0]]
whole, tall, prize, nobody = bpy.data.objects.new("somebody", None), model(thin, [[i + first for i in face] for first in (0, 8) for face in BOX[1]]), model(*BOX), bpy.data.objects.new("nobody", None)
bpy.context.scene.collection.objects.link(whole)
tall.parent = whole
place = worlds.build("claw-machine", LOW, HIGH, hidden=False, detail=0.1, held=[prize], others=[("somebody", whole, np.array([-0.3, -0.25, 0]), np.array([0.3, 0.25, 1])), ("nobody", nobody, LOW, HIGH)])
machine, floor = next(one for one in place.collection.objects if one.name.startswith("machine") and not one.name[7:].strip(".0123456789")), dict(toys={}, others={})
for second in 0, (rounds.CARRIES + rounds.SLIPS) / 2:
    bpy.context.scene.frame_set(round(second * place.fps))
    for one in bpy.context.evaluated_depsgraph_get().object_instances:
        ob = one.object
        if ob.original == tall:
            continue  # stands beside the machine
        whose = "others" if ob.original.data == tall.data else "toys" if ob.name.split(".")[0] in {*toys.ANIMALS, *toys.FRIENDS} else None
        if whose and one.show_self:
            way = machine.matrix_world.inverted() @ one.matrix_world
            name = ob.name if whose == "toys" else str(one.parent.original.name if one.is_instance else ob.name)
            floor[whose][name] = max(floor[whose].get(name, -9.0), -min((way @ spot.co).z for spot in ob.data.vertices))
print("FLOOR " + json.dumps(dict(floor, note=place.note)), flush=True)
place.leave()
bpy.data.batch_remove([tall.data, prize.data, whole, nobody])

before, ob = there(), model([(0, 0, 0), (0, 0, 1)], edges=[(0, 1)])
try:
    worlds.build("claw-machine", LOW, HIGH, hidden=False, detail=0.1, held=[ob])
    said = ""
except ValueError as why:
    said = str(why)
print("EDGES " + json.dumps(dict(said=said, parent=ob.parent is None)), flush=True)
bpy.data.meshes.remove(ob.data)

# A build that breaks off while a picture is being looked at.
ob = model(*BOX, picture=True)
before, real = there(), claw_machine.np.empty


def broken(size, *more, **named):
    if isinstance(size, int) and size == 256:  # the picture made small
        raise MemoryError("no room for it")
    return real(size, *more, **named)


claw_machine.np.empty = broken
try:
    worlds.build("claw-machine", LOW, HIGH, hidden=False, detail=0.1, held=[ob])
    broke = False
except MemoryError:
    broke = True
finally:
    claw_machine.np.empty = real
print("BROKE " + json.dumps(dict(broke=broke, left={kind: many - before[kind] for kind, many in there().items() if many != before[kind]})), flush=True)
