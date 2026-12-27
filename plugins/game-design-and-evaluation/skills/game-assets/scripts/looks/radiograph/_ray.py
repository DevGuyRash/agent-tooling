"""Takes a radiograph of a model. Runs inside Blender.

A ray goes straight through everything. Each surface takes some of it, the more the flatter it's crossed, so that edges come out bright, and a closed piece takes more the thicker it is.
What's left is worked out exactly and not drawn from chance, so there's no noise in it. The skeleton that moves a model lies in it as bones.
"""
import math

import bpy
from mathutils import Matrix, Vector
import numpy as np

from looks.drawing import bench as b
from looks.drawing import dots as d
import measure
from paper import type as letters

SKIN, SOLID, BONE, LEAD = 0.055, 1.5, 0.34, 0.9  # how much of a ray is taken by a surface, by each length of the model that it goes through in a closed piece, by a bone and by a letter
FILM = (0.0, "#04070b"), (0.10, "#0a1620"), (0.30, "#24415a"), (0.55, "#6f97b0"), (0.80, "#c4dae4"), (1.0, "#fcfefd")
SEEN = {"draft": 6, "good": 24, "best": 64}  # how many rays go through each dot


def film(opened, path, dots, quality, engine, around, up, frame, far, clip="", at=0.0, also=(), name="", size=0.0, spot=(0, 0), grain=1.0):
    """also: earlier moments of the same movement that lie on the same film, as (when, how strongly from 0 to 1). name: letters of lead that lie on the film, size metres high with
    their foot at spot, which is (across, up) on the plane that the frame lies in."""
    bench = b.Bench(opened, engine)
    bench.aim(around, up, frame, far)
    ray = _coat("ray", SOLID / opened.reach / opened.scale)
    bench.scene.world = b.world(bpy.data.worlds.new("light"), (1, 1, 1), 1.0)
    bench.scene.render.film_transparent = False
    rays = bench.scene.cycles
    rays.max_bounces, rays.transparent_max_bounces, rays.min_transparent_bounces = 0, 1024, 1024  # without the last, Blender gives up on some of them by chance
    dense = 0.0
    for when, much in *also, (at, 1.0):
        opened.pose(clip, when)
        there = _bodies(opened, bench, ray)
        if name and (when, much) == (at, 1.0):
            there.append(_lettered(bench, name, size, spot, ray))
        dense = dense + much * calm(_taken(bench, path, dots, SEEN[quality]))
        for ob in there:
            bpy.data.objects.remove(ob)
    d.save(path, developed(dense, dots[0] / 1400, grain))


def _bodies(opened, bench, ray):
    """Puts what a ray meets into the scene in place of the model: its surface as it is now, and its skeleton in it."""
    for ob in bench.objects:  # only what can be seen is collected
        ob.hide_render = False
    parts = measure.collect()
    for ob in bench.objects:
        ob.hide_render = True
    surface = measure.Surface(parts, opened.reach)
    body = b.mesh("body", surface.points * opened.scale, surface.corners)
    much = SKIN * _dense(surface, parts)
    much[surface.ink] = 0
    b.tell(body, "takes", much)
    b.tell(body, "closed", _closed(surface).astype(np.float32))
    body.materials.append(ray)
    out = [bench.add(bpy.data.objects.new("body", body))]
    for shape, place in _bones(opened):
        b.tell(shape, "takes", np.full(len(shape.polygons), BONE))
        b.tell(shape, "closed", np.zeros(len(shape.polygons)))
        shape.materials.append(ray)
        out.append(bench.add(bpy.data.objects.new("bone", shape)))
        out[-1].matrix_world = place
    return out


def _taken(bench, path, dots, many):
    """How much was taken out of the ray at each dot."""
    left = bench.exposed(dots, path, many, (), (".Combined.R", ".Combined.G"), "32")
    skin, solid = (-np.log(np.clip(left[f"Combined.{c}"], 1e-9, 1e3)) for c in "RG")
    return skin + np.maximum(solid, 0)


def levels(opened, many=8):
    """Where to cut a model so that every cut shows something: with as much of it between one and the next as anywhere else, in metres above its floor."""
    surface = measure.Surface(measure.collect(), opened.reach)
    corners = (surface.points[surface.corners[~surface.ink]] - opened.foot).astype(np.float64)
    heights, there = np.linspace(0, corners[..., 2].max(), 98)[1:-1], []
    for high in heights:
        starts, ends, _ = _cut(corners, np.ones(len(corners), bool), high)
        there.append(np.linalg.norm(ends - starts, axis=1).sum())  # by how long its outlines are there, which counts for thin things and for open ones as well
    done = np.cumsum(there) / max(np.sum(there), 1e-12)
    return [float(np.interp(share, done, heights)) for share in np.linspace(0.05, 0.95, many)]


def calm(dense):
    """Without the single dots where a ray slipped through between two triangles that share an edge."""
    around = np.stack([d.shifted(dense, down, across) for down in (-1, 0, 1) for across in (-1, 0, 1)])
    middle = np.partition(around, 4, 0)[4]
    return np.where(np.abs(dense - middle) > 0.12 * middle + 0.05, middle, dense)


def slices(opened, path, dots, quality, engine, heights, columns, frame):
    """Cuts through a model, seen from above with its front toward the foot of the picture, side by side in rows. heights: where each lies, in metres above its floor. frame: what
    each shows, as (left, front, right, back) in metres from the middle of its floor. Closed pieces are filled, the brighter the more of them lie in each other."""
    opened.pose()
    surface = measure.Surface(measure.collect(), opened.reach)
    corners = (surface.points[surface.corners[~surface.ink]] - opened.foot).astype(np.float64)
    solid = _closed(surface)[~surface.ink]
    rows = math.ceil(len(heights) / columns)
    wide, tall = dots[0] // columns, dots[1] // rows
    dense, unit = np.zeros((dots[1], dots[0]), np.float32), wide / 230
    for i, high in enumerate(heights):
        starts, ends, whole = _cut(corners, solid, high)
        put = lambda at: (at - (frame[0], frame[3])) * (wide / (frame[2] - frame[0]), -tall / (frame[3] - frame[1]))
        starts, ends = put(starts), put(ends)
        row, column = divmod(i, columns)
        within = np.abs(d.wound(starts[whole], ends[whole], tall, wide))
        cell = 1.05 * np.minimum(within, 1) + 0.34 * np.maximum(within - 1, 0)
        cell = cell + 1.5 * d.strokes(starts, ends, 1.15 * unit, tall, wide)
        dense[row * tall : (row + 1) * tall, column * wide : (column + 1) * wide] = cell
    value = 1 - np.exp(-0.82 * dense)
    value = value + 0.22 * d.softened(value, 6 * unit) * (1 - value) + 0.12 * d.softened(value, 26 * unit) * (1 - value)
    speck = 0.6 * d.clouds(*dense.shape, 1.5 * unit, 5) + 0.4 * d.clouds(*dense.shape, 4 * unit, 6)
    d.save(path, d.ramp(np.clip(value + 0.018 * speck * (0.4 + value), 0, 1), FILM))


def _cut(corners, solid, high):
    """Where a level plane goes through triangles: where each stretch begins and ends, across and toward the back, and whether it belongs to a closed piece. Every stretch has the
    inside of its piece on the same hand."""
    over = corners[..., 2] > high
    crossed = over.any(1) & ~over.all(1)
    corners, over, solid = corners[crossed], over[crossed], solid[crossed]
    begins, ends = np.zeros((len(corners), 2)), np.zeros((len(corners), 2))
    for k in range(3):
        a, b_ = corners[:, k], corners[:, (k + 1) % 3]
        for into, which in (begins, ~over[:, k] & over[:, (k + 1) % 3]), (ends, over[:, k] & ~over[:, (k + 1) % 3]):
            share = (high - a[which, 2]) / (b_[which, 2] - a[which, 2])
            into[which] = a[which, :2] + (b_[which, :2] - a[which, :2]) * share[:, None]
    return begins, ends, solid


def developed(dense, unit, grain=1.0):
    """The film, from how much was taken out of the ray at each dot. What's thick and what's thin is brought closer together and small differences are kept, as is done with every
    radiograph that a doctor gets to see."""
    there = dense > 1e-3
    if not there.any():
        return np.broadcast_to(d.tint(FILM[0][1]), (*dense.shape, 3))
    usual = float(np.percentile(dense[there], 60))
    around = d.softened(np.minimum(dense, 12 * usual), 34 * unit)
    fine = dense / (around * 0.62 + usual * 0.55)
    value = 1 - np.exp(-0.92 * fine)
    value = value + 0.16 * d.softened(value, 10 * unit) * (1 - value) + 0.13 * d.softened(value, 48 * unit) * (1 - value)
    value = d.smooth(value, -0.06, 1.02) * 0.55 + np.clip(value, 0, 1) * 0.45
    speck = 0.55 * d.clouds(*dense.shape, 1.5 * unit, 3) + 0.45 * d.clouds(*dense.shape, 3.5 * unit, 4)
    return d.ramp(np.clip(value + 0.017 * grain * speck * (0.35 + value), 0, 1), FILM)


# --- what the ray meets ------------------------------------------------------------------------------------------------------------------


def _coat(name, solid):
    """A surface that lets a ray through and takes its share: as much as its faces are told, divided by how steeply it's crossed. What a ray enters through counts one way for its
    distance and what it leaves through the other, so for a closed piece the two add up to how far it went inside."""
    def build(nodes, link):
        def work(how, *values):
            node = nodes.new("ShaderNodeMath")
            node.operation = how
            for slot, value in zip(node.inputs, values):
                if isinstance(value, (int, float)):
                    slot.default_value = value
                else:
                    link(value, slot)
            return node.outputs[0]

        where, facing = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeVectorMath")
        facing.operation = "DOT_PRODUCT"
        link(where.outputs["True Normal"], facing.inputs[0])
        link(where.outputs["Incoming"], facing.inputs[1])
        shell = work("DIVIDE", b.told(nodes, "takes"), work("MAXIMUM", work("ABSOLUTE", facing.outputs["Value"]), 0.05))
        way = work("SUBTRACT", work("MULTIPLY", where.outputs["Backfacing"], 2.0), 1.0)
        inside = work("MULTIPLY", work("MULTIPLY", nodes.new("ShaderNodeCameraData").outputs["View Distance"], way), work("MULTIPLY", b.told(nodes, "closed"), solid))
        through, apart = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeCombineXYZ")
        for slot, much in (0, shell), (1, inside):  # the two are counted apart, in red and in green, because what goes in and never comes out would cancel the rest
            link(work("EXPONENT", work("MULTIPLY", much, -1.0)), apart.inputs[slot])
        link(apart.outputs[0], through.inputs[0])
        return through.outputs[0]

    return b.material(name, build)


def _closed(surface):
    """Which triangles belong to a piece without a hole in it. Only that has an inside, and a thickness."""
    a, b_ = surface.corners.ravel(), np.roll(surface.corners, -1, axis=1).ravel()
    pair = np.minimum(a, b_).astype(np.int64) * len(surface.points) + np.maximum(a, b_)
    _, which, many = np.unique(pair, return_inverse=True, return_counts=True)
    level = np.bincount(which, np.where(a < b_, 1, -1))
    open_ = ((many % 2 != 0) | (level != 0))[which].reshape(-1, 3).any(1)
    return ((np.bincount(surface.shell, open_, len(surface.ids)) == 0) & (surface.volume > 0))[surface.shell]


def _dense(surface, parts):
    """How much more a surface takes than usual, by what it's made of: metal more, glass less."""
    out = np.ones(len(surface.corners), np.float32)
    for i, part in enumerate(parts):
        shares = np.ones(len(part.materials), np.float32)
        for k, material in enumerate(part.materials):
            coat = material and material.node_tree and next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
            if coat:
                value = lambda slot: 0.0 if coat.inputs[slot].is_linked else coat.inputs[slot].default_value
                shares[k] = 1 + 0.8 * value("Metallic") - 0.6 * max(value("Transmission Weight"), 0 if coat.inputs["Alpha"].is_linked else 1 - coat.inputs["Alpha"].default_value)
        mine = surface.origin == i
        if len(set(shares)) == 1:
            out[mine] = shares[0]
        elif mine.sum() == len(part.corners):  # where no triangle was dropped, they're still in the order of the file
            out[mine] = shares[part.paint]
    return out


def _bones(opened):
    """The skeleton as bones, each a shape and its place. One runs from a joint to every joint that hangs on it. A game file doesn't say where the last ones of a limb end, so there's a
    knuckle and no more."""
    known = opened.path.suffix.lower() not in (".glb", ".gltf")
    thick = 0.0125 * opened.reach * opened.scale
    for rig in opened.clips.rigs:
        for bone in rig.pose.bones:
            if not bone.bone.use_deform:
                continue
            head = rig.matrix_world @ bone.head
            ends = [rig.matrix_world @ child.head for child in bone.children if child.bone.use_deform]
            if not ends and known:
                ends = [rig.matrix_world @ bone.tail]
            ends = [end for end in ends if (end - head).length > 0.012 * opened.reach * opened.scale]
            for end in ends:
                along = end - head
                yield _femur(along.length, min(0.10 * along.length, thick)), Matrix.Translation(head) @ along.to_track_quat("Z", "Y").to_matrix().to_4x4()
            if not ends:
                yield _knuckle(0.75 * thick), Matrix.Translation(head)


def _femur(long, thick):
    """A bone as anybody would draw one: a shaft, and two knobs at each end."""
    known = np.array([(0, 0), (0.006, 0.75), (0.028, 1.28), (0.072, 1.5), (0.125, 1.2), (0.2, 0.76), (0.32, 0.56), (0.5, 0.5)])
    along = np.concatenate([0.075 * (1 - np.cos(np.linspace(0, math.pi / 2, 9))), np.linspace(0.075, 0.5, 26)[1:]])
    wide = np.interp(along, *known.T)
    for _ in range(3):
        wide[1:-1] = (wide[:-2] + 2 * wide[1:-1] + wide[2:]) / 4
    along, wide = np.concatenate([along, 1 - along[-2::-1]]), np.concatenate([wide, wide[-2::-1]])
    return _turned(list(zip(along * long, wide * thick)), lambda share: 0.42 * max(0.0, 1 - min(share, 1 - share) / 0.2), long)


def _knuckle(thick):
    return _turned([(-math.cos(turn) * thick, math.sin(turn) * thick) for turn in np.linspace(0, math.pi, 13)], lambda share: 0.0, 2 * thick)


def _turned(rings, knob, long, many=40):
    turn = np.linspace(0, 2 * math.pi, many, endpoint=False)
    points = []
    for at, wide in rings:
        two = 1 + knob(at / long) * np.cos(2 * turn)
        points.append(np.stack([np.cos(turn) * wide * two, np.sin(turn) * wide * (1 + 0.15 * knob(at / long)), np.full(many, at)], 1))
    i, k = np.meshgrid(np.arange(len(rings) - 1), np.arange(many), indexing="ij")
    a, b_ = (i * many + k).ravel(), (i * many + (k + 1) % many).ravel()
    return b.mesh("bone", np.concatenate(points), np.concatenate([np.stack([a, b_, b_ + many], 1), np.stack([a, b_ + many, a + many], 1)]))


def _lettered(bench, name, size, spot, ray):
    """Letters that lie on the film, solid ones of lead."""
    points, triangles, _ = b.lettering(name, "lead", -0.02)
    right, over, back = (Vector(axis) for axis in bench.axes)
    shape = b.mesh("name", points, triangles)
    b.tell(shape, "takes", np.full(len(triangles), LEAD))
    b.tell(shape, "closed", np.zeros(len(triangles)))
    shape.materials.append(ray)
    place = (right * spot[0] + over * spot[1]) * bench.scale
    ob = bench.add(bpy.data.objects.new("name", shape))
    ob.matrix_world = Matrix.Translation(bench.foot + place) @ Matrix((right, over, back)).transposed().to_4x4() @ Matrix.Scale(size / letters.face("lead").capital * bench.scale, 4)
    return ob
