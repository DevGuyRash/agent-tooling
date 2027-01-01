"""Builds one background round boxes of awkward sizes and tells what somebody who stands a model in it relies on. Runs inside Blender."""
import math
from pathlib import Path
import tempfile

import bpy
from mathutils import Vector
import numpy as np

from photo import taking
import studio
import worlds
from worlds import draw, floor, view
from worlds.place import Place

KINDS = "actions", "cameras", "collections", "curves", "images", "lights", "materials", "meshes", "node_groups", "objects", "scenes", "worlds"
PERSON = (0.6, 0.4, 1.8)


def stood(_, name, size, detail):
    """What came of one build round a box of that size, as (metres wide, deep, tall). detail: how much of the small stuff there is."""
    (wide, deep, tall), scene, about = size, bpy.context.scene, worlds.about(name)
    box = solid((0, 0, tall / 2), size, "model")
    low, high = np.array([-wide / 2, -deep / 2, 0]), np.array([wide / 2, deep / 2, tall])
    before, had, told = there(), settings(), {}

    bare = worlds.build(name, low, high, hidden=False, detail=0.1, held=[box])
    told["bare"] = [one["name"] for one in bare.secrets()]
    bare.leave()

    asked = views(about, name, low, high)
    told["cut off"] = cut_off(name, low, high)
    place = worlds.build(name, low, high, list(asked.values()), loop=7.3, fps=25, detail=detail, held=[box])
    eye = view.camera(place, 1600, 900)
    told.update(loop=place.loop, best=place.best, took=sorted(place.took), hidden=sorted(one["name"] for one in place.secrets(eye)))
    told["unmarked"] = [ob.name for ob in scene.objects if not ob.get("stage") and ob.name not in before["objects"]]
    scene.frame_set(round(place.best * place.fps))
    for ob in place.collection.objects:
        ob.hide_viewport = bool(ob.get("air"))  # dust, mist and glass may be in front of it
    bpy.context.view_layer.update()
    spot = eye.matrix_world.translation
    told["seen from"] = float(np.degrees(np.arctan2(spot.x, -spot.y)))
    told["seen"] = dict(zip(asked, clear(place, box)))
    scene.frame_set(0)

    # The floor under the box, as a share of its size.
    if not place.model:
        box.hide_viewport = True
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        under = [scene.ray_cast(graph, (x * wide, y * deep, tall * 0.9), (0, 0, -1)) for x in (-0.3, 0, 0.3) for y in (-0.3, 0, 0.3)]
        told["floor"] = max(abs(where.z) if hit else 9.0 for hit, where, *_ in under) / max(size)
    for ob in (box, *place.collection.objects):
        ob.hide_viewport = False

    # A loop: the picture after the last is the first again, and in between something moves.
    first = standing()
    scene.frame_set(place.frames)
    told["jump"] = apart(first, standing()) / max(1, *size)
    scene.frame_set(place.frames // 3)
    told["moves"] = apart(first, standing()) / min(1, max(size))
    scene.frame_set(round(place.best * place.fps))
    with tempfile.TemporaryDirectory(prefix="standing-") as folder:
        engines = ["cpu"] if taking.ASKED == "cpu" else ["cycles"] + ["eevee"] * (studio.auto_engine(Path(folder)) == "eevee")
        told["light"] = {engine: brightness(place, box, engine, folder) for engine in engines}
    scene.frame_set(0)

    place.leave()
    told["left behind"] = left(before)
    told["put back"] = settings() == had
    return told


def chances(_, name):
    """Whether the same seed gives the same place, and another seed any at all, and whether other models make a difference where it says so. And what a build leaves behind that breaks off with
    the last thing it makes."""
    box, others = solid((0, 0, PERSON[2] / 2), PERSON, "model"), company() if worlds.about(name).get("others") else []
    low, high = np.array([-0.3, -0.2, 0]), np.array([0.3, 0.2, 1.8])
    before, seen, had = there(), [], unseen(others)
    for seed, some in (0, ()), (0, ()), (1, ()), *([(0, others)] if others else ()):
        place = worlds.build(name, low, high, hidden=False, detail=0.1, seed=seed, held=[box], others=some)
        bpy.context.scene.frame_set(place.frames // 3)
        seen.append(standing()[0])
        place.leave()
        bpy.context.scene.frame_set(0)
    made, whole = [], Place.stand

    def stand(self, *args, **more):
        made.append(whole(self, *args, **more))
        if len(made) == many:
            raise InterruptedError("just before the end")
        return made[-1]

    many, Place.stand = 1 << 30, stand
    try:
        worlds.build(name, low, high, hidden=False, detail=0.1, held=[box]).leave()
        many = len(made)
        made.clear()
        try:
            worlds.build(name, low, high, hidden=False, detail=0.1, held=[box])
        except InterruptedError:
            pass
    finally:
        Place.stand = whole
    same = lambda one, other: one.shape == other.shape and bool(np.allclose(one, other, atol=1e-5))
    return dict(same=same(seen[0], seen[1]), left=left(before), others=dict(ignored=same(seen[0], seen[3]), kept=unseen(others) == had) if others else None)


def company():
    """Two more models, as scene.beside() has them: something flat and something tall."""
    out = []
    for name, (wide, deep, tall) in ("a plate", (0.2, 0.2, 0.01)), ("a pole", (0.05, 0.05, 1.5)):
        whole, box = bpy.data.objects.new(name, None), solid((0, 0, tall / 2), (wide, deep, tall), f"{name} itself")
        bpy.context.scene.collection.objects.link(whole)
        box.parent = whole
        for ob in whole, box:
            ob.hide_render = ob.hide_viewport = True
        out.append((name, whole, np.array([-wide / 2, -deep / 2, 0]), np.array([wide / 2, deep / 2, tall])))
    return out


def unseen(others):
    """How each of these models stands there, and whether it's out of sight."""
    return [(ob.hide_render, ob.parent, tuple(map(tuple, ob.matrix_basis)), len(ob.data.vertices) if ob.data else 0) for _, whole, *_ in others for ob in (whole, *whole.children)]


def row(_, name):
    """A thing in one hand beside a person: how high the ground lies at the feet of each, as a share of its size."""
    small, large = (np.array([-1.2, -0.02, 0]), np.array([-1.12, 0.02, 0.06])), (np.array([-0.3, -0.2, 0]), np.array([0.3, 0.2, 1.8]))
    for low, high in (small, large):
        solid((low + high) / 2, high - low)
    place = worlds.build(name, small[0], large[1], models=[small, large], hidden=False, detail=0.1)
    if not hasattr(place, "lies"):
        return [0.0, 0.0]
    return [float(place.outside(np.array([[0, 0, max(floor.floor(place, place.inside(np.array([[x, y, 0] for x in (low[0] - 0.02, high[0] + 0.02) for y in (low[1] - 0.02, high[1] + 0.02)]))))]]))[0, 2]
                  / float((high - low).max())) for low, high in (small, large)]


def solid(middle, size, name="box"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=middle)
    box = bpy.context.object
    box.name, box.scale = name, size
    bpy.context.view_layer.update()
    return box


def there():
    blenders = "Render Result", "Viewer Node"  # pictures that Blender keeps for itself, the second where it has finished one before Blender 5
    return {kind: sorted(block.name for block in getattr(bpy.data, kind) if block.name not in blenders) for kind in KINDS}


def left(before):
    return [f"{kind}: {one}" for kind, blocks in there().items() for one in blocks if one not in before[kind]]


def settings():
    scene, look = bpy.context.scene, bpy.context.scene.view_settings
    finished = scene.compositing_node_group if hasattr(scene, "compositing_node_group") else scene.use_nodes  # the first since Blender 5
    return scene.world, scene.camera, look.view_transform, look.look, round(look.exposure, 4), finished, scene.render.use_compositing


def standing():
    """Where everything is at this moment, copies too, and how strong the lamps are."""
    graph = bpy.context.evaluated_depsgraph_get()
    spots = [tuple(np.array(one.matrix_world).ravel()[:12]) for one in graph.object_instances if one.object.get("stage") or one.object.name == "model" or one.is_instance]
    lamps = [ob.evaluated_get(graph).data.energy for ob in bpy.context.scene.objects if ob.type == "LIGHT"]
    return np.array(spots), np.array(lamps)


def apart(one, other):
    """The farthest that anything is from where it was, or how much a lamp has changed, as a share of how strong it is."""
    if one[0].shape != other[0].shape:
        return 9.0
    lamps = np.abs(one[1] - other[1]) / np.maximum(np.abs(one[1]), 1.0)
    return float(max(np.abs(one[0] - other[0]).max(initial=0), lamps.max(initial=0)))


def views(about, name, low, high):
    """The best one, with the model seen from its left, and others that a page about a model may show: from all round it or as far as the place is open, through long lenses, from far off and from above."""
    arc = about["view"].get("arc", 360)
    best = lambda round=0, **asked: worlds.best_view(name, low, high, round=90 + max(-arc / 2, min(round, arc / 2)), **asked)
    turns = [turn for turn in range(45, 360, 45)] if arc >= 360 else [-arc / 2, arc / 2]
    around = {f"{turn:g} degrees round": worlds.best_view(name, low, high, round=90 + turn) for turn in turns}
    return {"its best side": best(), **around, "85 mm": best(lens=85), "200 mm": best(-30, lens=200, fill=0.7), "far off": best(fill=0.25), "above": best(30, up=30)}


def cut_off(name, low, high):
    """The formats and sizes in which the best view would cut the model off, by how much of the picture it sticks out."""
    corners = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
    found = []
    for shape in 16 / 9, 21 / 9, 1, 9 / 16:
        for fill in None, 0.25, 0.6, 0.9:
            for lens in None, 200:
                eye = worlds.best_view(name, low, high, shape, fill=fill, lens=lens)
                off = (corners - eye.at) @ eye.turn
                spots = np.abs(off[:, :2] / -off[:, 2:] * eye.lens / view.FILM - eye.shift) / [min(1, shape) / 2, min(1, 1 / shape) / 2]
                found += [f"{shape:.2f} wide, fill {fill}, lens {lens}: {spots.max():.2f}"] * bool(spots.max() > 1)
    return found


def clear(place, box):
    """For each view, how many of the lines from the camera to spots all through the model reach it first, and what the others meet."""
    graph, low, high, moved = bpy.context.evaluated_depsgraph_get(), *place.box, shifted(place)
    spots = [Vector(low + (high - low) * [x, y, z]) for x in np.linspace(0.1, 0.9, 5) for y in np.linspace(0.1, 0.9, 5) for z in np.linspace(0.1, 0.95, 5)]
    told = []
    for eye in place.views:
        met = [bpy.context.scene.ray_cast(graph, Vector(eye.at), (moved @ spot - Vector(eye.at)).normalized())[4] for spot in spots]
        told.append((sum(ob == box for ob in met) / len(met), sorted({ob.name for ob in met if ob not in (None, box)})))
    return told


def shifted(place):
    """How the model has been moved from where it stood, by a place that carries it."""
    from mathutils import Matrix

    if not place.model:
        return Matrix()
    rest = place.root.matrix_world.copy()
    return place.model.matrix_world @ rest.inverted()


def brightness(place, box, engine, folder):
    """How bright a grey ball as large as the model is in the picture, from 0 to 1."""
    low, high = place.box
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=(low + high) / 2, scale=(high - low) / 2)
    ball, moved = bpy.context.object, shifted(place)
    ball.matrix_world = moved @ ball.matrix_world
    ball.data.materials.append(grey := bpy.data.materials.new("grey"))
    if grey.node_tree is None:  # before Blender 5
        grey.use_nodes = True
    grey.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.4, 0.4, 0.4, 1)
    box.hide_render = True
    draw.ready(place, 24, engine)
    file = str(Path(folder, "ball.png"))
    draw.picture(file, 128, 72)
    image = bpy.data.images.load(file)
    dots = np.array(image.pixels[:]).reshape(72, 128, 4)[..., :3]
    eye, seen = place.views[0], []
    for a in np.linspace(0, 2 * math.pi, 24):
        for b in np.linspace(0, 0.55, 5):  # the inner part of it, as the camera sees it
            spot = np.array(moved @ Vector((low + high) / 2)) + (high - low) / 2 * (eye.turn[:, 0] * math.cos(a) + eye.turn[:, 1] * math.sin(a)) * b
            off = (spot - eye.at) @ eye.turn
            x, y = (off[:2] / -off[2] * eye.lens / view.FILM - np.array(eye.shift)) * 128 + [64, 36]
            seen.append(dots[int(np.clip(y, 0, 71)), int(np.clip(x, 0, 127))])
    bpy.data.batch_remove([ball.data, ball, grey, image])
    box.hide_render = False
    return float(np.mean(seen))
