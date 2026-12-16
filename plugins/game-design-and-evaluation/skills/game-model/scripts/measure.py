"""Geometry and motion of the evaluated Blender import, in metres."""

from __future__ import annotations

import shlex
from functools import cached_property
from dataclasses import dataclass

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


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


def length(metres):
    """A length in the unit a person would use."""
    if metres < 1e-6:
        return "<0.001 mm" if metres else "0 m"
    if metres >= 1:
        return f"{metres:.2f} m"
    return f"{metres * 100:.1f} cm" if metres >= 0.01 else f"{metres * 1000:.2g} mm"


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


def quantity(count, noun):
    return f"{count:,} {noun}" + ("" if count == 1 else "s")


def image_maps(tree):
    """Follow connected nodes upstream from active outputs. Ignore unused choices in the editor."""
    if tree is None:
        return
    pending = [n for n in tree.nodes if n.type in ("OUTPUT_MATERIAL", "GROUP_OUTPUT") and n.is_active_output]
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


def describe(subject, motions, args):
    parts, size = subject.parts, subject.size
    width, depth, height = (length(v) for v in subject.high - subject.low)
    slots = [p.materials[index] for p in parts for index in np.unique(p.paint)]
    materials = {m for m in slots if m}
    images = {image for material in materials for image in image_maps(material.node_tree)}
    texture = quantity(len(images), "image texture")
    present = [im for im in images if im.size[0] and im.size[1]]
    if present:
        biggest = max(present, key=lambda im: im.size[0] * im.size[1])
        texture += f", largest {biggest.size[0]} x {biggest.size[1]}"
    bones = sum(len(rig.data.bones) for rig in subject.clips.rigs)
    x, y, _ = (subject.low + subject.high) / 2
    z = subject.low[2]
    base = "at ground level" if abs(z) < 1e-6 else f"{length(abs(z))} {'above' if z > 0 else 'below'} ground"
    lines = [
        f"{subject.path.name} ({subject.path.stat().st_size / 1e6:.2f} MB) · Blender {bpy.app.version_string}",
        f"size: {width} wide, {depth} deep, {height} tall, lowest point {base}, centred at X {x:.3g} m, Y {y:.3g} m",
        f"mesh: {quantity(sum(len(p.corners) for p in parts), 'triangle')}, {quantity(len(parts), 'part')}, "
        f"up to {quantity(len(slots), 'draw call')}, {quantity(len(materials), 'material')}, {texture}, {quantity(bones, 'bone')}",
    ]
    if args.style == "checker" and any(not p.uv for p in parts):
        names = sorted({p.name for p in parts if not p.uv})
        lines.append(f"checker: no UVs on {listing(names, 5)}, so the grid samples a single colour there")
    if motions:
        lines.append("clips: " + " · ".join(m.line(size) for m in motions))
        if not subject.clips.gltf:
            lines.append("reference: first frame of the active timeline, separate unassigned actions excluded")
    elif args.time is None:
        lines.append("clips: none active")
    else:
        lines.append(f"pose: {args.clip} at {args.time:g} s")
    notes = sorted(f"missing texture: {image.name}" for image in images if not image.size[0])
    notes.extend(skin_notes(parts))
    for motion in motions:
        if motion.changed:
            notes.append(f"{motion.name}: topology changed, no vertex comparison")
        notes.extend(f.line(motion.name) for f in motion.findings)
        if subject.clips.gltf and motion.dip > 0.015 * size:
            notes.append(
                f"{motion.name} at {motion.dip_time:.3g} s reaches {length(motion.dip)} below the lowest point at rest"
            )
    surface = subject.surface
    flipped = surface.inside_out()
    if flipped:
        notes.append(
            f"{quantity(len(flipped), 'closed shell')} apparently inside out: {surface.where(np.concatenate(flipped))}. Try --as facing"
        )
    doubled = surface.coincident()
    if len(doubled):
        owners, counts = np.unique(surface.origin[doubled], return_counts=True)
        names = [f"{parts[i].name} {n}" for i, n in sorted(zip(owners, counts), key=lambda item: -item[1])]
        notes.append(
            f"{len(doubled):,} triangles overlap on the same plane ({listing(names, 4)}). Largest at {surface.where(doubled)}"
        )
    if notes:
        lines += ["worth a look:"] + ["- " + note for note in notes[:8]]
        if len(notes) > 8:
            lines.append(f"- {len(notes)-8} more. Select one clip with --clip")
    return lines


def listing(names, most):
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")
