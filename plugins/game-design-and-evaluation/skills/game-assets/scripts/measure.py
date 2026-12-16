"""Geometry and motion of the evaluated Blender import, in metres."""

from __future__ import annotations

import shlex
from functools import cached_property
from dataclasses import dataclass

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

import stats
from stats import length, quantity
import wants


class Problem(Exception):
    """A request that cannot be fulfilled on the supplied asset."""


def unit():
    settings = bpy.context.scene.unit_settings
    return settings.scale_length if settings.system != "NONE" else 1.0


SOLID = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


@dataclass
class Part:
    """One object's surface in world space."""

    key: tuple
    name: str
    owner: bpy.types.Object
    points: np.ndarray  # (vertices, 3)
    corners: np.ndarray  # (triangles, 3) into points
    paint: np.ndarray  # (triangles,) into materials
    materials: list  # materials, or None for an empty slot
    uv: bool


def collect():
    """Every surface the file would put on screen, including instances."""
    found = []
    scale = unit()
    for item in bpy.context.evaluated_depsgraph_get().object_instances:
        ob = item.object
        if ob.type not in SOLID or ob.original.hide_render or not item.show_self:
            continue
        if item.is_instance and item.parent and item.parent.original.hide_render:
            continue
        mesh = ob.to_mesh()
        if mesh is None:
            continue
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        if count:
            points = np.empty(len(mesh.vertices) * 3, np.float32)
            corners = np.empty(count * 3, np.int32)
            paint = np.empty(count, np.int32)
            mesh.vertices.foreach_get("co", points)
            mesh.loop_triangles.foreach_get("vertices", corners)
            mesh.loop_triangles.foreach_get("material_index", paint)
            matrix = np.array(item.matrix_world, dtype=float) * scale
            corners = corners.reshape(-1, 3)
            if np.linalg.det(matrix[:3, :3]) < 0:
                corners = corners[:, ::-1]  # A mirrored object turns its faces around.
            points = points.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
            # Evaluated materials expire on the next scene update. --near needs their names after rendering.
            materials = [slot.material.original if slot.material else None for slot in ob.material_slots] or [None]
            parent = item.parent.original.name if item.parent else ""
            key = (ob.original.name, parent, tuple(item.persistent_id))
            if not np.isfinite(points).all():
                raise Problem(f"non-finite vertex position on {key[0]}")
            found.append(
                Part(
                    key,
                    ob.original.name,
                    ob.original,
                    points,
                    corners,
                    np.clip(paint, 0, len(materials) - 1),
                    materials,
                    bool(mesh.uv_layers),
                )
            )
        ob.to_mesh_clear()
    if not found:
        raise Problem("nothing to see, check the active scene and visible mesh selection")
    return sorted(found, key=lambda part: part.key)


def bounds(parts):
    used = [part.points[np.unique(part.corners)] for part in parts]
    low = np.min([points.min(0) for points in used], axis=0)
    high = np.max([points.max(0) for points in used], axis=0)
    return low, high


class Surface:
    """All parts as one welded triangle soup, split into the separate shells it is made of."""

    def __init__(self, parts, size):
        self.parts, self.size = parts, size
        start = np.cumsum([0] + [len(part.points) for part in parts])
        points = np.concatenate([part.points for part in parts])
        corners = np.concatenate([part.corners + offset for part, offset in zip(parts, start)])
        origin = np.concatenate([np.full(len(part.corners), index) for index, part in enumerate(parts)])
        # Exporters split vertices at seams. Joining equal positions brings the real surface back.
        # Never let a coincident seam on a different object seal an open shell.
        _, positions = np.unique(points, axis=0, return_inverse=True)
        owners = np.repeat(np.arange(len(parts)), np.diff(start))
        _, first, joined = np.unique(
            owners * len(points) + positions.reshape(-1), return_index=True, return_inverse=True
        )
        self.locations = positions.reshape(-1)[first]
        corners = joined.reshape(-1)[corners]
        whole = (
            (corners[:, 0] != corners[:, 1]) & (corners[:, 1] != corners[:, 2]) & (corners[:, 2] != corners[:, 0])
        )
        self.points, self.corners, self.origin = points[first], corners[whole], origin[whole]
        self.vertices = first  # Where each point sits among all the parts' points, to follow it through a clip.
        a, b, c = (self.points[self.corners[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        length = np.linalg.norm(cross, axis=1)
        self.area = length / 2
        self.centers = (a + b + c) / 3
        self.shell = connected(len(self.points), self.corners[:, [0, 1]], self.corners[:, [1, 2]])[
            self.corners[:, 0]
        ]
        self.ids, self.shell = np.unique(self.shell, return_inverse=True)
        self.shell = self.shell.reshape(-1)
        self.volume = np.bincount(self.shell, np.einsum("ij,ij->i", a - self.points.mean(0), cross) / 6)

    @cached_property
    def tree(self):
        return BVHTree.FromPolygons(self.points.tolist(), self.corners.tolist(), all_triangles=True)

    def where(self, triangles):
        """Name and position of the largest of these triangles, to send a camera to."""
        pick = triangles[np.argmax(self.area[triangles])]
        return f"{self.parts[self.origin[pick]].name} near {spot(self.centers[pick])}"

    @cached_property
    def inside_out(self):
        """Closed shells whose faces point inward, leaving out hollows inside a larger shell."""
        if not len(self.corners) or not (self.volume < 0).any():
            return []
        a, b = self.corners.ravel(), np.roll(self.corners, -1, axis=1).ravel()
        pair = np.minimum(a, b) * len(self.points) + np.maximum(a, b)
        _, index, count = np.unique(pair, return_inverse=True, return_counts=True)
        balance = np.bincount(index, np.where(a < b, 1, -1))
        loose = ((count != 2) | (balance != 0))[index].reshape(-1, 3).any(1)
        is_open = np.bincount(self.shell, loose, len(self.ids)) > 0
        flipped = np.flatnonzero(~is_open & (self.volume < -((self.size * 1e-3) ** 3)))
        if not len(flipped):
            return []
        low, high = self.boxes()
        kept = []
        for shell in flipped:
            around = (self.volume > 0) & ~is_open & (low < low[shell]).all(1) & (high > high[shell]).all(1)
            mine = np.flatnonzero(self.shell == shell)
            # A bounding box can include empty space (e.g. the hole of a ring).
            point = self.centers[mine[self.area[mine].argmax()]]
            if not any(self.encloses(other, point) for other in np.flatnonzero(around)):
                kept.append(mine)
        return kept

    def encloses(self, shell, point):
        tree = BVHTree.FromPolygons(
            self.points.tolist(), self.corners[self.shell == shell].tolist(), all_triangles=True
        )
        direction = (0.565, 0.383, 0.053)
        _, normal, _, _ = tree.ray_cast(point, direction)
        # From an interior point the first crossing exits an outward-facing shell.
        return normal is not None and np.dot(normal, direction) > 0

    def boxes(self):
        low = np.full((len(self.ids), 3), np.inf)
        high = -low
        for i in range(3):
            np.minimum.at(low, self.shell, self.points[self.corners[:, i]])
            np.maximum.at(high, self.shell, self.points[self.corners[:, i]])
        return low, high

    def crossings(self, points):
        """A search tree over these positions and the pairs of triangles that cut each other. An ink outline has none."""
        tree = BVHTree.FromPolygons(points.tolist(), self.corners.tolist(), all_triangles=True)
        pairs = np.array(tree.overlap(tree), np.int64).reshape(-1, 2)
        pairs = pairs[pairs[:, 0] < pairs[:, 1]]
        return tree, pairs[~self.ink[pairs].any(1)]

    @cached_property
    def ink(self):
        drawn = np.zeros(len(self.corners), bool)
        for shell in self.inside_out:
            drawn[shell] = True
        return drawn

    def clusters(self, pairs):
        """Label shells that touch, directly or through others, with one number. Also the cluster with most surface."""
        places, shells = self.locations[self.corners].ravel(), np.repeat(self.shell, 3)
        order = np.argsort(places, kind="stable")
        places, shells = places[order], shells[order]
        shared = np.flatnonzero(places[1:] == places[:-1])
        links = np.concatenate([self.shell[pairs], np.stack([shells[shared], shells[shared + 1]], 1)])
        cluster = connected(len(self.ids), links)
        return cluster, np.bincount(cluster[self.shell], self.area).argmax()

    def gap(self, points, tree, cluster, label, limit):
        """How far one cluster is from everything else, with the nearest triangle on either side."""
        mine = np.flatnonzero(cluster[self.shell] == label)
        mine = mine[np.linspace(0, len(mine) - 1, min(len(mine), 150)).astype(int)]
        best, reach = (np.inf, None, None), self.size * 0.002
        while best[1] is None and reach < 3 * limit:
            for triangle in mine:
                corners = points[self.corners[triangle]]
                for point in (*corners, corners.mean(0)):
                    for _, _, other, away in tree.find_nearest_range(point.tolist(), min(reach, limit)):
                        if away < best[0] and cluster[self.shell[other]] != label and not self.ink[other]:
                            best = away, triangle, other
            reach *= 3
        return best

    def near_misses(self):
        """Pieces that stop just short of what they were meant to touch, widest gap first.

        Something well clear of the rest floats on purpose, and something standing on the ground needs no hold.
        """
        tree, pairs = self.crossings(self.points)
        cluster, main = self.clusters(pairs)
        area = np.bincount(cluster[self.shell], self.area, len(self.ids))
        floor = self.points[self.corners][..., 2].min()
        found = []
        for label in np.argsort(-area)[:60]:
            across = np.sqrt(area[label])
            if label == main or across < 0.004 * self.size:
                continue
            mine = cluster[self.shell] == label
            if self.ink[mine].all() or self.points[self.corners[mine]][..., 2].min() < floor + 0.001 * self.size:
                continue
            away, triangle, other = self.gap(self.points, tree, cluster, label, 0.03 * self.size)
            if triangle is not None and away > max(0.001 * self.size, 0.03 * across):
                found.append((away, triangle, other))
        return sorted(found, key=lambda item: -item[0])

    def title(self, triangle):
        """What to call the piece a triangle belongs to, in words --near understands."""
        part = self.parts[self.origin[triangle]]
        material = part.materials[0]
        if len(part.materials) > 1:
            corners = part.points[part.corners].mean(1)
            material = part.materials[part.paint[np.linalg.norm(corners - self.centers[triangle], axis=1).argmin()]]
            return material.name if material else part.name
        return part.name

    def coincident(self):
        """A common directed edge and equal normals put both faces on the same side.
        Unlike triangle equality this also catches stacked quads with opposite diagonals.
        """
        faces = self.locations[self.corners]
        directed = (faces * len(self.points) + np.roll(faces, -1, axis=1)).ravel()
        order = np.argsort(directed)
        match = np.flatnonzero(np.diff(directed[order]) == 0)
        if not len(match):
            return []
        i, j = order[match] // 3, order[match + 1] // 3

        def normals(indices):
            a, b, c = self.points[self.corners[indices]].transpose(1, 0, 2)
            cross = np.cross(b - a, c - a)
            return cross / np.maximum(2 * self.area[indices, None], 1e-30)

        # A nearly collinear sliver can have an arbitrary normal from rounding.
        same = np.linalg.norm(normals(i) - normals(j), axis=1) < 1e-6
        same &= np.minimum(self.area[i], self.area[j]) > (self.size * 1e-5) ** 2
        return np.union1d(i[same], j[same])


def connected(count, *edges):
    """Label each of count nodes with the smallest node it is connected to."""
    edges = np.concatenate(edges)
    parent = np.arange(count)
    while True:
        a, b = parent[edges[:, 0]], parent[edges[:, 1]]
        low = np.minimum(a, b)
        if (a == b).all():
            return parent
        np.minimum.at(parent, a, low)
        np.minimum.at(parent, b, low)
        while True:
            jumped = parent[parent]
            if (jumped == parent).all():
                break
            parent = jumped


def spot(point):
    return ",".join("0" if abs(value) < 1e-8 else f"{value:.6g}" for value in point)


def sides(points, corners):
    """The three side lengths of each triangle."""
    return np.stack(
        [np.linalg.norm(points[corners[:, i]] - points[corners[:, i - 1]], axis=1) for i in range(3)], axis=1
    )


def fps():
    render = bpy.context.scene.render
    return render.fps / render.fps_base


def select(parts, target):
    """Return stable (part index, vertex indices) pairs for an unambiguous region."""
    choices = {}
    for i, part in enumerate(parts):
        choices.setdefault(part.name, []).append((i, np.unique(part.corners)))
        for j, material in enumerate(part.materials):
            faces = part.corners[part.paint == j]
            if material and faces.size and material.name != part.name:
                choices.setdefault(material.name, []).append((i, np.unique(faces)))
        obj = part.owner
        if obj.type != "MESH" or not obj.vertex_groups or len(obj.data.vertices) != len(part.points):
            continue
        groups = [group.name for group in obj.vertex_groups]
        held = {}
        for vertex in obj.data.vertices:
            for link in vertex.groups:
                if link.weight >= 0.5 and link.group < len(groups):
                    held.setdefault(groups[link.group], []).append(vertex.index)
        for name, indices in held.items():
            choices.setdefault(name, []).append((i, indices))
    return choices[match(target, choices, "part, material or weighted group")]


def match(target, names, kind):
    if target in names:
        return target
    folded = target.casefold()
    hits = [n for n in names if n.casefold() == folded] or [n for n in names if folded in n.casefold()]
    if len(hits) != 1:
        options = sorted(hits or names)
        raise Problem(
            f"{'ambiguous' if hits else 'no'} {kind} {target!r}. Choices: {listing(options, 30) or 'none'}"
        )
    return hits[0]


def positions(parts, selection):
    return np.concatenate([parts[i].points[indices] for i, indices in selection])


def same_topology(before, after):
    return len(before) == len(after) and all(
        a.key == b.key and a.points.shape == b.points.shape and np.array_equal(a.corners, b.corners)
        for a, b in zip(before, after)
    )


def stretched(part, lengths, size):
    """Measure deformed triangle area with at least one severely extended edge."""
    now = sides(part.points, part.corners)
    over = ((now > 2.5 * lengths) & (now > size * 0.002)).any(axis=1)
    a, b, c = (part.points[part.corners[:, i]] for i in range(3))
    areas = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    return areas.sum(), np.where(over, areas, 0)


def ends(part, size):
    """Broad, flat ends with enough points to distinguish a local pull from a moving limb."""
    p = part.points
    for axis, label in enumerate("XYZ"):
        for sign in ((-1,) if np.ptp(p[:, axis]) <= 0.008 * size else (-1, 1)):
            v = sign * p[:, axis]
            ids = np.flatnonzero(v >= v.max() - 0.008 * size)
            if len(ids) >= max(32, 0.02 * len(p)) and np.count_nonzero(np.ptp(p[ids], axis=0) > 0.1 * size) >= 2:
                yield ("-" if sign < 0 else "+") + label, ids


@dataclass
class Finding:
    text: str
    time: float
    point: np.ndarray
    radius: float
    reference: np.ndarray

    def line(self, clip):
        return (
            f"{self.text} at {self.time:.2f} s. "
            f"--clip={shlex.quote(clip)} --time {self.time:.6g} --near={spot(self.point)},{self.radius:.5g}"
        )


class Motion:
    """Follow the same evaluated geometry through a clip. Lose correspondence, lose the claim."""

    def __init__(self, subject, name):
        self.name = name
        clips, rest, size = subject.clips, subject.parts, subject.size
        self.start, self.end = clips.span(name)
        self.seconds = (self.end - self.start) / fps()
        self.low, self.high = np.full(3, np.inf), np.full(3, -np.inf)
        self.findings = []
        self.gap = None
        self.dip = 0
        self.changed = False
        self.frames = np.linspace(self.start, self.end, 8)
        samples = np.unique(np.concatenate([self.frames, np.linspace(self.start, self.end, 17)]))
        lengths = [sides(p.points, p.corners) for p in rest]
        caps = [
            (i, label, ids, np.zeros(len(ids))) for i, part in enumerate(rest) for label, ids in ends(part, size)
        ]
        strain = 0
        times = {}
        joints = Joints(subject)
        clips.play(name)
        first = None
        for frame in samples:
            clips.seek(float(frame))
            parts = collect()
            low, high = bounds(parts)
            self.low, self.high = np.minimum(self.low, low), np.maximum(self.high, high)
            when = (frame - self.start) / fps()
            if subject.low[2] - low[2] > self.dip:
                self.dip = subject.low[2] - low[2]
                self.dip_time = when
            if first is None:
                first = parts
            if self.changed or not same_topology(rest, parts):
                self.changed = True
                continue
            if frame in self.frames:
                joints.follow(parts, when)
            total = torn = largest = 0
            for part, before, edge in zip(parts, rest, lengths):
                area, over = stretched(part, edge, size)
                total += area
                torn += over.sum()
                if over.max() > largest:
                    largest = over.max()
                    triangle = part.corners[over.argmax()]
                    label = bone_at(part.owner, int(triangle[0]))
                    point = part.points[triangle].mean(0)
                    reference = before.points[triangle].mean(0)
            if total > 0 and torn > strain * total and largest > 0:
                strain = torn / total
                stretch = Finding(
                    f"an edge stretches past 2.5x on {strain:.2%} of posed area, check near {label}",
                    when,
                    point,
                    0.11 * size,
                    reference,
                )
            for i, label, ids, peak in caps:
                delta = np.linalg.norm(parts[i].points[ids] - rest[i].points[ids], axis=1)
                if delta.max() > peak.max():
                    times[i, label] = when
                np.maximum(peak, delta, out=peak)
        if self.changed:
            return
        self.gap = max(float(np.linalg.norm(a.points - b.points, axis=1).max()) for a, b in zip(first, parts))
        if strain > 0.003:
            self.findings.append(stretch)
        self.findings.extend(joints.findings())
        for i, label, ids, peak in caps:
            if (
                np.mean(peak < 0.001 * size) >= 0.75
                and np.mean(peak > 0.02 * size) >= 0.02
                and peak.max() > 0.03 * size
            ):
                pick = ids[peak.argmax()]
                target = rest[i].points[pick]
                self.findings.append(
                    Finding(
                        f"{length(peak.max())} motion on otherwise still {label} end of {rest[i].name}",
                        times[i, label],
                        target,
                        size * 0.13,
                        target,
                    )
                )

    def line(self, size):
        late = (
            f", first key {self.start / fps():.3g} s"
            if self.start / fps() > 0.02 and self.name != "Timeline"
            else ""
        )
        away = (
            f", points finish up to {length(self.gap)} from where they started"
            if self.gap is not None and self.gap > 0.01 * size
            else ""
        )
        return f"{self.name} {self.seconds:.2f} s" + away + late


class Joints:
    """Whether pieces that touch at rest come apart in a clip, and whether limbs run through each other."""

    def __init__(self, subject):
        self.surface, self.size = subject.surface, subject.size
        self.moving = {owner for entries in subject.clips.entries.values() for owner, *_ in entries}
        _, pairs = self.surface.crossings(self.surface.points)
        self.rest, _ = self.surface.clusters(pairs)
        self.through, self.apart = {}, {}

    def follow(self, parts, when):
        surface = self.surface
        points = np.concatenate([part.points for part in parts])[surface.vertices]
        tree, pairs = surface.crossings(points)
        centers = points[surface.corners].mean(1)
        # A crease folds onto its own neighbourhood. Only what started far away has run into something.
        far = np.linalg.norm(surface.centers[pairs[:, 0]] - surface.centers[pairs[:, 1]], axis=1) > 0.06 * self.size
        met = {}
        for a, b in pairs[far][:: max(1, np.count_nonzero(far) // 400)]:
            chains = self.chain(a), self.chain(b)
            if steps(*chains) > 2:
                met.setdefault(tuple(sorted(chain[0][1] for chain in chains)), []).append((a, b))
        for names, touching in met.items():
            touching = np.array(touching)
            spots = centers[touching[:, 0]]
            extent = float(np.linalg.norm(np.ptp(spots, axis=0)))
            if extent > max(0.015 * self.size, self.through.get(names, (0,))[0]):
                rest = surface.centers[touching[:, 0]].mean(0)
                self.through[names] = extent, when, spots.mean(0), rest
        cluster, main = surface.clusters(pairs)
        for label in np.unique(cluster):
            if label == main or self.rest[label] != self.rest[main]:
                continue
            away, triangle, other = surface.gap(points, tree, cluster, label, self.size)
            if triangle is not None and away > max(0.002 * self.size, self.apart.get(label, (0,))[0]):
                self.apart[label] = away, when, triangle, other, centers[triangle]

    def chain(self, triangle):
        """The joints that carry a triangle, nearest first."""
        surface = self.surface
        corner = surface.corners[triangle, 0]
        index = surface.origin[triangle]
        before = sum(len(part.points) for part in surface.parts[:index])
        ob = surface.parts[index].owner
        name = bone_at(ob, int(surface.vertices[corner] - before))
        rig = next((mod.object for mod in ob.modifiers if mod.type == "ARMATURE" and mod.object), None)
        bone = rig.data.bones.get(name) if rig else None
        links = []
        while ob and not bone:
            if ob in self.moving or not ob.parent:
                links.append((ob, ob.name))
            if ob.parent_type == "BONE":
                rig, bone = ob.parent, ob.parent.data.bones.get(ob.parent_bone)
            ob = ob.parent
        while bone:
            links.append((rig, bone.name))
            bone = bone.parent
        return links

    def findings(self):
        worst = lambda found: max(found.items(), key=lambda item: item[1][0], default=None)
        if through := worst(self.through):
            (a, b), (extent, when, point, rest) = through
            yield Finding(f"{a} goes through {b}", when, point, max(0.08 * self.size, extent), rest)
        if apart := worst(self.apart):
            _, (away, when, triangle, other, point) = apart
            surface = self.surface
            text = f"{surface.title(triangle)} comes {length(away)} away from {surface.title(other)}"
            yield Finding(text, when, point, 0.1 * self.size, surface.centers[triangle])


def steps(a, b):
    """Joints between two chains, through the nearest one they share. Unrelated ones count as far apart."""
    return next((i + b.index(link) for i, link in enumerate(a) if link in b), len(a) + len(b) + 2)


def footwork(subject, motion, name, travel):
    """How each part that stands on the ground moves while it's down, or only the one named.

    A foot holds when it goes back exactly as fast as the game carries the model forward. Points touching in two
    samples running are followed from one to the next, so a foot can roll from heel to toe.
    """
    parts, clips, slack = subject.parts, subject.clips, subject.size / 1000
    chosen = select(parts, name) if name else [(i, np.unique(part.corners)) for i, part in enumerate(parts)]
    if name and len(chosen) != 1:
        raise Problem(f"{name!r} spans several parts. Choose one foot or weighted group")
    count = min(121, max(3, round(motion.seconds * 30) + 1))
    times = np.linspace(0, motion.seconds, count)
    floor, frames = motion.low[2], []
    clips.play(motion.name)
    for t in times:
        clips.seek(motion.start + t * fps())
        now = collect()
        if not same_topology(parts, now):
            raise Problem("foot tracking needs unchanged topology through the clip")
        points = positions(now, chosen)
        floor = min(floor, points[:, 2].min())
        near = np.flatnonzero(points[:, 2] <= floor + slack)
        frames.append((near, points[near]))
    frames = [(near[on], points[on, :2]) for near, points in frames for on in [points[:, 2] <= floor + slack]]

    owners = [(parts[i].owner, vertex) for i, vertices in chosen for vertex in vertices]
    labels, foot = [], np.zeros(len(owners), int)
    for index in np.unique(np.concatenate([near for near, _ in frames])):
        label = name or bone_at(owners[index][0], int(owners[index][1]))
        if label not in labels:
            labels.append(label)
        foot[index] = labels.index(label)
    moved, down = np.zeros((len(labels), count - 1, 2)), np.zeros((len(labels), count - 1), bool)
    for k, ((a, before), (b, after)) in enumerate(zip(frames, frames[1:])):
        both, i, j = np.intersect1d(a, b, assume_unique=True, return_indices=True)
        np.add.at(moved[:, k], foot[both], after[j] - before[i])
        touching = np.bincount(foot[both], minlength=len(labels))
        down[:, k] = touching > 0
        moved[:, k] /= np.maximum(touching, 1)[:, None]

    stands = []
    for label, steps, flags in zip(labels, moved, down):
        edges = np.flatnonzero(np.diff(np.concatenate([[False], flags, [False]])))
        a, b = max(edges.reshape(-1, 2), key=lambda run: run[1] - run[0], default=(0, 0))
        if b - a > 1:
            stands.append((label, times[a], times[b], steps[a:b], -steps[a:b].sum(0) / (times[b] - times[a])))
    if not stands:
        raise Problem(f"{name or 'nothing'} stays within {length(slack)} of the ground during {motion.name}")
    speed = np.median([pace for *_, pace in stands], axis=0) if travel is None else np.asarray(travel, float)
    rows = []
    for label, a, b, steps, pace in stands:
        slide = np.linalg.norm(np.cumsum(steps + speed * times[1], axis=0), axis=1).max()
        rows.append((slide, f"- {label} is down {a:.2f}–{b:.2f} s, slides {length(slide)}, would hold at {going(pace)}"))
    rows.sort(key=lambda row: -row[0])
    more = [f"- {len(rows) - 12} more slide less"] if len(rows) > 12 else []
    if not name:
        # A slipped or sunken part can move the measured floor, hiding a foot
        # from the report. Compare the standing set against the rest surface.
        rest = positions(parts, chosen)
        expected = {bone_at(owners[i][0], int(owners[i][1])) for i in np.flatnonzero(rest[:,2] <= rest[:,2].min() + slack)
                    if owners[i][0].vertex_groups}
        missing = expected - {label for label, *_ in stands}
        if missing:
            more.append("Near the floor at rest but no sustained contact measured: " + listing(sorted(missing), 8)
                        + ". Check for a raised foot or another part below it")
    return [f"feet: {motion.name} travelling at {going(speed)}"] + [text for _, text in rows[:12]] + more


def going(velocity):
    pace = np.linalg.norm(velocity)
    return f"XY {','.join(f'{0 if abs(v) < pace / 200 else v:.3g}' for v in velocity)} m/s"


def bone_at(owner, vertex):
    if owner.type == "MESH" and vertex < len(owner.data.vertices):
        groups = sorted(owner.data.vertices[vertex].groups, key=lambda g: -g.weight)
        if groups and groups[0].group < len(owner.vertex_groups):
            return owner.vertex_groups[groups[0].group].name
    return owner.name


def skin_notes(parts):
    for obj in {p.owner for p in parts if p.owner.type == "MESH"}:
        rigs = [m for m in obj.modifiers if m.type == "ARMATURE" and m.object and m.show_viewport]
        if len(rigs) != 1:
            continue
        rig = rigs[0]
        if not rig.use_vertex_groups or rig.use_bone_envelopes or rig.vertex_group:
            continue
        bones = {bone.name for bone in rig.object.data.bones if bone.use_deform}
        groups = {g.index for g in obj.vertex_groups if g.name in bones}
        count = sum(not any(g.group in groups and g.weight > 0 for g in v.groups) for v in obj.data.vertices)
        if count:
            subject = "1 vertex has" if count == 1 else f"{count} vertices have"
            yield f"{obj.name}: {subject} no positive weight for a deforming bone"


def false_relief(parts):
    """Materials whose normal map isn't one. Its dots are directions of length one that point out of the surface, which colours aren't."""
    seen = {}

    def points_out(image):
        dots = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(dots)
        dots = dots.reshape(-1, image.channels)[:: max(1, len(dots) // 400_000), :3]
        ways = dots[dots.max(1) > 0] * 2 - 1  # black is the empty part of a sheet
        long = np.linalg.norm(ways, axis=1)
        return not len(ways) or ((ways[:, 2] > 0.1) & (abs(long - 1) < 0.3)).mean() > 0.75

    for material in dict.fromkeys(m for p in parts for m in p.materials if m and m.node_tree):
        for node in material.node_tree.nodes:
            if node.type == "NORMAL_MAP" and node.outputs[0].is_linked:
                for image in image_maps(material.node_tree, node.inputs["Color"]):
                    if image not in seen:
                        seen[image] = image.channels < 3 or points_out(image)
                    if not seen[image]:
                        yield material.name


def image_maps(tree, into=None):
    """Follow connected nodes upstream from active outputs, or from one input. Ignore unused choices in the editor."""
    if tree is None:
        return
    if into is None:
        pending = [n for n in tree.nodes if n.type in ("OUTPUT_MATERIAL", "GROUP_OUTPUT") and n.is_active_output]
    else:
        pending = [link.from_node for link in into.links if not link.is_muted]
    seen = set()
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.type == "TEX_IMAGE" and node.image:
            yield node.image
        if node.type == "GROUP":
            yield from image_maps(node.node_tree)
        pending.extend(link.from_node for socket in node.inputs for link in socket.links if not link.is_muted)


def brightest_lamp():
    """The strongest lamp in the file's own numbers, which the import turned into watts."""
    lamps = [ob.data for ob in bpy.context.scene.objects if ob.type == "LIGHT"]
    return max((lamp.energy / (1 if lamp.type == "SUN" else 4 * np.pi) for lamp in lamps), default=0)


def crowded(parts):
    """Every part that more lamps reach than many engines light it with, and how many, most first."""
    lamps = [ob for ob in bpy.context.scene.objects if ob.type == "LIGHT" and ob.data.type != "SUN"]
    places = np.array([ob.matrix_world.translation for ob in lamps]).reshape(-1, 3)
    reach = np.array([ob.data.cutoff_distance if ob.data.use_custom_distance else np.inf for ob in lamps])
    counts = []
    for part in parts:
        gaps = places - np.clip(places, part.points.min(0), part.points.max(0))
        counts.append(np.count_nonzero(np.linalg.norm(gaps, axis=1) < reach))
    return [f"{part.name} {count}" for count, part in sorted(zip(counts, parts), key=lambda p: -p[0]) if count > 8]


def coverings(parts):
    """The share of the surface that wears an image, and each part's share that should and doesn't, largest first.

    Plain colour that ignores light is left out. It's a style, or a sky bigger than everything under it.
    """

    def kind(material):
        tree = material.node_tree if material else None
        if any(True for _ in image_maps(tree)):
            return "worn"
        return "bare" if tree is None or any(node.type == "BSDF_PRINCIPLED" for node in tree.nodes) else "flat"

    kinds = {material: kind(material) for part in parts for material in part.materials}
    total, worn, bare = 1e-30, 0, {}
    for part in parts:
        a, b, c = (part.points[part.corners[:, i]] for i in range(3))
        areas = np.bincount(part.paint, np.linalg.norm(np.cross(b - a, c - a), axis=1), len(part.materials))
        total += areas.sum()
        for material, area in zip(part.materials, areas):
            if kinds[material] == "worn":
                worn += area
            elif kinds[material] == "bare":
                bare[part.name] = bare.get(part.name, 0) + area
            else:
                total -= area
    return worn / total, {name: area / total for name, area in sorted(bare.items(), key=lambda item: -item[1])}


def undercoat(parts, side=4):
    """Share of the surface whose picture is even around there, as it is when plain colours were only joined onto a sheet."""
    flat, total, seen = 0.0, 1e-30, {}

    def even(image):
        width, height = image.size
        if min(width, height) < side * 4:
            return None
        dots = np.empty(width * height * image.channels, np.float32)
        image.pixels.foreach_get(dots)
        dots = dots.reshape(height, width, -1)[: height // side * side, : width // side * side, :3]
        blocks = dots.reshape(height // side, side, width // side, side, -1).transpose(0, 2, 1, 3, 4)
        # A slow change from dark to light is still an undercoat. What paint adds is that it bends, dot by dot.
        bends = [np.abs(np.diff(blocks, 2, axis)).mean((2, 3)).max(-1) for axis in (2, 3)]
        return np.maximum(*bends) < 1.2 / 255

    for part in parts:
        mesh = part.owner.data if part.owner.type == "MESH" else None
        if mesh is None or not mesh.uv_layers.active:
            continue
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        loops, slots, areas = np.empty(count * 3, np.int32), np.empty(count, np.int32), np.empty(count, np.float32)
        mesh.loop_triangles.foreach_get("loops", loops)
        mesh.loop_triangles.foreach_get("material_index", slots)
        mesh.loop_triangles.foreach_get("area", areas)
        layout = np.empty(len(mesh.loops) * 2, np.float32)
        mesh.uv_layers.active.uv.foreach_get("vector", layout)
        areas *= abs(part.owner.matrix_world.determinant()) ** (2 / 3)
        middles = layout.reshape(-1, 2)[loops].reshape(-1, 3, 2).mean(1) % 1
        for slot, material in enumerate(part.materials):
            mine = slots == slot
            total += areas[mine].sum()
            tree = material.node_tree if material else None
            coat = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if tree else None
            image = next(image_maps(tree, coat.inputs["Base Color"]), None) if coat else None
            if image is None:
                continue
            if image not in seen:
                seen[image] = even(image)
            if seen[image] is not None:
                rows, columns = seen[image].shape
                at = middles[mine]
                down, along = (at[:, 1] * rows).astype(int), (at[:, 0] * columns).astype(int)
                here = seen[image][down.clip(0, rows - 1), along.clip(0, columns - 1)]
                flat += areas[mine][here].sum()
    return flat / total


def faceted(parts):
    """Share of the gentle bends, by length, whose shading breaks as if each were a crease."""
    gentle = broken = 0
    for mesh in {part.owner.data for part in parts if part.owner.type == "MESH"}:
        mesh.calc_loop_triangles()
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        shading = np.empty(len(mesh.loops) * 3, np.float32)
        corners, loops = (np.empty(len(mesh.loop_triangles) * 3, np.int32) for _ in range(2))
        mesh.vertices.foreach_get("co", points)
        mesh.corner_normals.foreach_get("vector", shading)
        mesh.loop_triangles.foreach_get("vertices", corners)
        mesh.loop_triangles.foreach_get("loops", loops)
        points = points.reshape(-1, 3)
        # Exporters split a vertex wherever its shading breaks, so follow places.
        _, place = np.unique(points, axis=0, return_inverse=True)
        place = place.reshape(-1)[corners].reshape(-1, 3).astype(np.int64)
        a, b, c = points[corners].reshape(-1, 3, 3).transpose(1, 0, 2)
        facing = np.cross(b - a, c - a)
        facing /= np.maximum(np.linalg.norm(facing, axis=1), 1e-30)[:, None]
        # Both ends of each triangle's three sides, in the same order for the two triangles that share one.
        ends = np.stack([place, np.roll(place, -1, axis=1)], axis=-1).reshape(-1, 2)
        shading = shading.reshape(-1, 3)[loops].reshape(-1, 3, 3)
        shading = np.stack([shading, np.roll(shading, -1, axis=1)], axis=2).reshape(-1, 2, 3)
        turned = ends[:, 0] > ends[:, 1]
        ends[turned], shading[turned] = ends[turned, ::-1], shading[turned, ::-1]
        side = ends[:, 0] * len(points) + ends[:, 1]
        order = np.argsort(side, kind="stable")
        _, first, count = np.unique(side[order], return_index=True, return_counts=True)
        i, j = order[first[count == 2]], order[first[count == 2] + 1]
        bend = np.einsum("ij,ij->i", facing[i // 3], facing[j // 3])
        bend = (bend < np.cos(np.radians(2))) & (bend > np.cos(np.radians(30)))
        apart = (np.einsum("ijk,ijk->ij", shading[i], shading[j]) < np.cos(np.radians(1))).any(1)
        long = np.linalg.norm(np.roll(points[corners].reshape(-1, 3, 3), -1, axis=1) - points[corners].reshape(-1, 3, 3), axis=2)
        long = long.ravel()[i]
        gentle += long[bend].sum()
        broken += long[bend & apart].sum()
    return broken / gentle if gentle else 0


def fewest_draws(parts, moving):
    """Draws as delivered, and once everything that moves together and can share a texture is one part.

    A mesh used many times counts once, because engines draw its copies together.
    """

    def carrier(ob):
        rig = next((mod.object for mod in ob.modifiers if mod.type == "ARMATURE" and mod.object), None)
        if rig:
            return rig
        while ob and ob not in moving:
            if ob.parent_type == "BONE":
                return ob.parent, ob.parent_bone
            ob = ob.parent
        return ob

    now, least = set(), {}
    for part in parts:
        ob = part.owner
        alone = ob.data if ob.data.users > 1 or getattr(ob.data, "shape_keys", None) else None
        for index in np.unique(part.paint):
            material = part.materials[index]
            now.add((ob.data, index))
            look = frozenset(image_maps(material.node_tree)) if material else frozenset()
            method = material and (material.surface_render_method, material.use_backface_culling)
            least.setdefault((alone, None if alone else carrier(ob), method), set()).add(look)
    # A plain colour needs no draw of its own. It can be a spot in a texture that is there already.
    return len(now), sum(max(1, len(looks - {frozenset()})) for looks in least.values())


def waste(subject, images):
    """What costs a game time or memory and adds nothing anyone can see."""
    share = faceted(subject.parts)
    if share > 0.4:
        yield (
            f"{share:.0%} of its gentle curves are shaded as hard edges, so round things look cut from flat pieces "
            "and the mesh takes up to twice the memory. Unless that's the style, shade it smooth and keep an edge "
            "hard only where it really creases"
        )
    odd = sorted(im.name for im in images if min(im.size) > 128 and (im.size[0] % 4 or im.size[1] % 4))
    if odd:
        yield (
            f"most games can't compress {listing(odd, 3)}, because four doesn't divide the sides, so that takes "
            "four times the memory. Save pictures at 512, 1024 or 2048"
        )


def missing(subject, motions, args, bare):
    """Whole layers it lacks, for wants.left(). What its maker says is meant isn't missing."""
    if false := list(dict.fromkeys(false_relief(subject.parts))):
        yield wants.RELIEF.format(names=listing(false, 3), wear="wears" if len(false) == 1 else "wear", file=wants.typed(wants.scene(subject.path)))
    if lost := sorted({image.name for image in surfaces(subject.parts)[1] if not image.size[0]}):
        yield wants.LOST.format(names=listing(lost, 3))
    if not motions and args.time is None and "still" not in args.meant:
        yield wants.STILL
    if "plain" not in args.meant:
        share, names = sum(bare.values()), "one flat colour each, most of all " + listing(list(bare), 3)
        if share <= 0.3 and (even := undercoat(subject.parts)) > 0.6:
            share, names = share + even, "flat or fading colour without a mark on it"
        if share > 0.3:
            yield wants.PLAIN.format(share=share, names=names, file=wants.typed(subject.path))
    triangles, bones = sum(len(p.corners) for p in subject.parts), sum(len(rig.data.bones) for rig in subject.clips.rigs)
    role = stats.guess(dict(extent=subject.high - subject.low, bones=bones))
    heavy = stats.LIMITS["pc"][role][0]["triangles"][1]
    if subject.clips.gltf and triangles > heavy:
        yield wants.HEAVY.format(triangles=triangles, heavy=heavy, role=stats.ROLES[role], file=wants.typed(subject.path))
    elif subject.clips.gltf and "pieces" not in args.meant:
        moving = {owner for entries in subject.clips.entries.values() for owner, *_ in entries}
        now, least = fewest_draws(subject.parts, moving)
        if now - least > max(4, least / 2):
            yield wants.PIECES.format(now=now, least=least, file=wants.typed(subject.path))


def surfaces(parts):
    """The material of every piece a game draws, and the images they wear."""
    slots = [p.materials[index] for p in parts for index in np.unique(p.paint)]
    return slots, {image for material in set(slots) if material for image in image_maps(material.node_tree)}


def megabytes(images):
    """What these take up in a game: a byte for each pixel, or four where it can't compress, and a third more for smaller copies."""
    return sum(w * h * (4 if w % 4 or h % 4 else 1) * 4 / 3 for w, h in (image.size for image in images)) / 1e6


def describe(subject, motions, args):
    parts, size = subject.parts, subject.size
    width, depth, height = (length(v) for v in subject.high - subject.low)
    slots, images = surfaces(parts)
    materials = {m for m in slots if m}
    texture = quantity(len(images), "image texture")
    worn, bare = coverings(parts)
    present = [im for im in images if im.size[0] and im.size[1]]
    if present:
        biggest = max(present, key=lambda im: im.size[0] * im.size[1])
        texture += (
            f", largest {biggest.size[0]} x {biggest.size[1]}, about {megabytes(present):.3g} MB in a game, "
            f"on {worn:.0%} of its surface"
        )
    triangles = quantity(sum(len(p.corners) for p in parts), "triangle")
    stored = {p.owner.data: len(p.corners) for p in parts}
    if subject.clips.gltf and len(stored) < len(parts):
        triangles += f" placed, {sum(stored.values()):,} stored"
    pieces = len({(p.owner.data, index) for p in parts for index in np.unique(p.paint)})
    drawn = quantity(len(slots), "piece") + (f" ({pieces:,} different)" if pieces < len(slots) else "")
    bones = sum(len(rig.data.bones) for rig in subject.clips.rigs)
    x, y, _ = (subject.low + subject.high) / 2
    z = subject.low[2]
    base = "at ground level" if abs(z) < 1e-6 else f"{length(abs(z))} {'above' if z > 0 else 'below'} ground"
    lines = [
        f"{subject.path.name} ({subject.path.stat().st_size / 1e6:.2f} MB) · Blender {bpy.app.version_string}",
        f"size: {width} wide, {depth} deep, {height} tall, lowest point {base}, centred at X {x:.3g} m, Y {y:.3g} m",
        f"mesh: {triangles}, {quantity(len(parts), 'part')} drawn in {drawn}, "
        f"{quantity(len(materials), 'material')}, {texture}, {quantity(bones, 'bone')}",
    ]
    if args.style == "checker" and any(not p.uv for p in parts):
        names = sorted({p.name for p in parts if not p.uv})
        lines.append(f"checker: no UVs on {listing(names, 5)}, so the grid samples a single colour there")
    if motions:
        lines.append("clips: " + " · ".join(m.line(size) for m in motions))
        if not subject.clips.named:
            lines.append("reference: first frame of the active timeline, separate unassigned actions excluded")
    elif args.time is None:
        lines.append("clips: none active")
    else:
        lines.append(f"pose: {args.clip} at {args.time:g} s")
    notes = []
    if subject.clips.gltf:
        notes.extend(waste(subject, present))
    if subject.clips.gltf and brightest_lamp() > 100:
        notes.append(
            f"lamps up to {brightest_lamp():,.0f} strong turn everything white in engines that take the number as it is, "
            "such as Godot. Export with export_import_convert_lighting_mode='COMPAT' and look with --as night"
        )
    crowds = crowded(parts) if subject.clips.gltf else []
    if crowds:
        notes.append(
            f"many engines light a part with only 8 lamps, and more reach {listing(crowds, 3)}. "
            "Use fewer, give each a reach with use_custom_distance, and cut long parts up"
        )
    notes.extend(skin_notes(parts))
    surface = subject.surface
    flipped = surface.inside_out
    if flipped:
        notes.append(
            f"{quantity(len(flipped), 'closed shell')} inside out, as only an ink outline should be: "
            f"{surface.where(np.concatenate(flipped))}. Try --as facing"
        )
    misses = surface.near_misses()
    if misses:
        away, triangle, other = misses[0]
        count = "a piece stops" if len(misses) == 1 else f"{len(misses)} pieces stop"
        notes.append(
            f"{count} just short of touching anything, most of all {surface.title(triangle)}, {length(away)} from "
            f"{surface.title(other)} near {spot(surface.centers[triangle])}"
        )
    doubled = surface.coincident()
    if len(doubled):
        owners, counts = np.unique(surface.origin[doubled], return_counts=True)
        names = [f"{parts[i].name} {n}" for i, n in sorted(zip(owners, counts), key=lambda item: -item[1])]
        notes.append(
            f"{len(doubled):,} triangles overlap on the same plane ({listing(names, 4)}). Largest at {surface.where(doubled)}"
        )
    told = set()
    for motion in motions:
        if motion.changed:
            notes.append(f"{motion.name}: topology changed, no vertex comparison")
        for finding in motion.findings:
            again = [m.name for m in motions if m is not motion and any(f.text == finding.text for f in m.findings)]
            if finding.text not in told:
                notes.append(finding.line(motion.name) + (f" Also in {listing(again, 4)}" if again else ""))
            told.add(finding.text)
        if subject.clips.gltf and motion.dip > 0.015 * size:
            notes.append(
                f"{motion.name} at {motion.dip_time:.3g} s reaches {length(motion.dip)} below the lowest point at rest"
            )
    if notes:
        lines += ["worth a look:"] + ["- " + note for note in notes[:8]]
        if len(notes) > 8:
            lines.append(f"- {len(notes)-8} more. Select one clip with --clip")
    todo = list(missing(subject, motions, args, bare))
    if not todo and subject.clips.gltf:
        lines.append("nothing that can be measured is missing. The rest is for your eyes: open the picture beside the design")
    return wants.left(todo) + lines + wants.on_purpose(args.meant)


def listing(names, most):
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")
