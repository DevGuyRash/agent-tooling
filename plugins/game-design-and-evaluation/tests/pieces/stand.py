"""Builds one piece in an empty place and tells, as a line of JSON, what somebody who puts it in a background relies on.

Arguments: the piece's name."""

import json
import sys

import bpy
import numpy as np

from worlds import pieces
from worlds.place import empty

name = sys.argv[sys.argv.index("--") + 1]
about = pieces.about(name)
KINDS = "actions", "cameras", "collections", "curves", "hair_curves", "images", "lights", "materials", "meshes", "node_groups", "objects", "scenes", "worlds"
LOOP, FPS = 7.3, 25  # as long as nobody would guess


def there():
    return {kind: sorted(block.name for block in getattr(bpy.data, kind)) for kind in KINDS if hasattr(bpy.data, kind)}


def corners(place):
    """Every corner of everything as it is at this moment, in the scene."""
    graph, found = bpy.context.evaluated_depsgraph_get(), []
    for ob in place.collection.objects:
        if ob.type != "MESH":
            continue
        now = ob.evaluated_get(graph)
        mesh = now.to_mesh()
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        turn = np.array(now.matrix_world)
        found.append(points.reshape(-1, 3) @ turn[:3, :3].T + turn[:3, 3])
        now.to_mesh_clear()
    return np.concatenate(found)


def sides(place):
    """Every side of every face in it: between which two of its corners() it runs, and how long it was before anything bent it."""
    ends, before, many = [], [], 0
    for ob in place.collection.objects:
        if ob.type != "MESH":
            continue
        pairs, points = np.empty(len(ob.data.edges) * 2, np.int32), np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.edges.foreach_get("vertices", pairs), ob.data.vertices.foreach_get("co", points)
        ends.append(pairs.reshape(-1, 2) + many)
        before.append(np.linalg.norm(np.diff(points.reshape(-1, 3)[pairs.reshape(-1, 2)], axis=1)[:, 0], axis=1))
        many += len(points) // 3
    return np.concatenate(ends), np.concatenate(before)


def box(points):
    return [np.min(points, 0).round(3).tolist(), np.max(points, 0).round(3).tolist()]


def filmed(place):
    """jump: how far the frame after the last is from the first. moves: how far anything gets from where it began. sinks: how deep what it stands on runs into the ground. torn: how far the most
    stretched side of anything is longer than three times what it was, because what hangs on the wrong joint is drawn out like dough. All of these as shares of the piece. drawn: how large a share
    of all sides gets more than twice as long. box: what all of it stays in."""
    first, off, ends, sinks, torn, drawn = None, [], [], 0.0, 0.0, 0.0
    pairs, before = sides(place)
    for frame in np.linspace(0, place.frames, 33).round():
        bpy.context.scene.frame_set(int(frame))
        now = corners(place)
        first = now if first is None else first
        off.append(float(np.abs(now - first).max()) / size)
        if first[:, 2].min() > -0.05 * size:  # or it doesn't stand, but swims
            soles = np.abs(first[:, 2]) < 0.04 * size
            sinks = max(sinks, float((first[soles, 2] - now[soles, 2]).max()) / size)
        long = np.linalg.norm(now[pairs[:, 0]] - now[pairs[:, 1]], axis=1)
        torn, drawn = max(torn, float((long - 3 * before).max()) / size), max(drawn, float((long > 2 * before).mean()))
        ends += [now.min(0), now.max(0)]
    bpy.context.scene.frame_set(0)
    return dict(jump=off[-1], moves=max(off), sinks=sinks, torn=torn, drawn=drawn, box=box(np.array(ends)))


before, told = there(), dict(name=name)

place = empty(loop=LOOP, fps=FPS)
piece = pieces.build(place, name)
bpy.context.view_layer.update()
rest = corners(place)
meshes = [ob for ob in place.collection.objects if ob.type == "MESH"]
size = float(np.ptp(rest, axis=0).max())
told["box"], told["triangles"] = box(rest), sum(len(face.vertices) - 2 for ob in meshes for face in ob.data.polygons)
told["loose"] = [ob.name for ob in meshes if not ob.data.materials]
told["missing"] = [joint for joint in about["joints"] if joint not in piece.joints.all] + ([] if "skin" in piece.parts else ["the part called skin"])

# Elsewhere, turned round and at half the size, it's the same thing, and it says itself where its spots are. It's in the same skin, so that isn't worked out twice.
other = pieces.build(place, name, at=(3, 4, 5), turn=np.pi, size=0.5)
bpy.context.view_layer.update()
moved = corners(place)[len(rest) :]
told["moved"] = float(np.abs(moved - other.spot(rest)).max()) if moved.shape == rest.shape else 9e9
told["turned"] = float(np.abs((other.spot(rest) - [3, 4, 5]) * [-2, -2, 2] - rest).max())
told["worked out"] = len(place.finished)
place.leave()
told["left behind"] = [f"{kind}: {one}" for kind, blocks in there().items() for one in blocks if one not in before[kind]]

# What it does: after one loop all of it is back where it was, and in between it wasn't.
told["does"], sums = {}, {}
for what, says in about["does"].items():
    place = empty(loop=LOOP, fps=FPS)
    piece = pieces.build(place, name)
    getattr(piece, what)(**says["with"])
    told["does"][what], sums[what] = filmed(place), dict(piece.sums)
    place.leave()

# All of it at once: nothing that one movement does is lost when another one comes.
place = empty(loop=LOOP, fps=FPS)
piece = pieces.build(place, name)
common = sums.get("stand", {})
for what, says in about["does"].items():
    getattr(piece, what)(**says["with"])
zero, lost = np.zeros(place.frames), 0.0
for key, amount in piece.sums.items():
    each = [one.get(key, zero) - common.get(key, zero) for one in sums.values()]
    lost = max(lost, float(np.abs(common.get(key, zero) + sum(each) - amount).max()))
told["together"] = dict(lost=lost, **filmed(place))
place.leave()

# Who can be told what to look at turns both eyes to it, wherever it stands, and they light up only while they look.
for what, says in about["does"].items():
    if "sees)" in says["says"]:
        place = empty(loop=LOOP, fps=FPS)
        piece = pieces.build(place, name, at=(3, 4, 5), turn=0.7, size=0.5)
        spot = piece.spot([14, -40, 3])
        looks = getattr(piece, what)(**says["with"], sees=spot).looks
        off, glows = [], []
        for second in (0, *np.linspace(*looks, 9)):
            bpy.context.scene.frame_set(round(second * FPS))
            graph = bpy.context.evaluated_depsgraph_get()
            for side in "left", "right":
                eye = np.array(place.root.matrix_world.inverted() @ piece.joints[f"{side} eye"].evaluated_get(graph).matrix_world)
                way = spot - eye[:3, 3]
                off.append(float(np.degrees(np.arccos(eye[:3, 1] @ way / np.linalg.norm(eye[:3, 1]) / np.linalg.norm(way)))))
                glows.append(piece.joints[f"{side} glow"].evaluated_get(graph).data.energy)
        told["looks"] = dict(off=max(off[2:]), glows=[max(glows[:2]), max(glows[2:])])
        place.leave()

# What keeps still can be asked for as several that aren't alike, each one object, and coarser for where it's far away.
if not about["does"]:
    place = empty(loop=LOOP, fps=FPS)
    fine, coarse = ([len(ob.data.polygons) and dict(triangles=sum(len(face.vertices) - 2 for face in ob.data.polygons), size=list(ob.dimensions), at=list(ob.matrix_world.translation))
                     for ob in pieces.kinds(place, name, 4, detail)] for detail in (1.0, 0.1))
    told["kinds"] = dict(fine=fine, coarse=coarse)
    place.leave()

print("TOLD " + json.dumps(told))
