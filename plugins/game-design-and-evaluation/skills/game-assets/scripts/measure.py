"""Geometry and motion of the evaluated Blender import, in metres."""

from __future__ import annotations

import math
import shlex
from functools import cached_property
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import belongings
from facts import limits
from facts.say import length, listing, quantity
import revisions
import wants


class Problem(Exception):
    """A request that cannot be fulfilled on the supplied asset."""


def unit():
    settings = bpy.context.scene.unit_settings
    return settings.scale_length if settings.system != "NONE" else 1.0


SOLID = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
ASIDE = []  # what was left out of the model that's open, by name: see set_aside() in gde/door.py
NODE = "look node"  # which node of a game file an object with a surface was made of
OWN = "look name"  # what a file itself calls something, what Blender called it when it was opened, and which one of the file it is: see scene.Keep


def keep_name(block, own, which=""):
    """Notes what the file calls something that was just taken out of it. which: what's the same for everything that Blender made of one thing in the file."""
    if own:
        block[OWN] = f"{own}\n{block.name}\n{which or block.name}"


def called(block):
    """What the file calls a part or a material. Blender holds each name only once, so it calls the second one Head.001, also where the file has just one part Head and Blender itself needed two things for it.
    And it calls what a skin moves after its mesh, which can be anything."""
    own, then, *_ = f"{block.get(OWN) or ''}\n\n".split("\n")  # a file from outside can have a property of this name too
    return own if own and then == block.name else block.name  # unless somebody has given it another name since


def tell_apart(blocks):
    """Has every one of these go by a name that no other has. A file can call four wheels Wheel, and then all but one keep the number that Blender gave them."""
    while True:
        held = {}
        for block in blocks:
            held.setdefault(called(block), set()).add(str(block.get(OWN) or block.name).rpartition("\n")[2])
        twice = [block for block in blocks if called(block) != block.name and len(held[called(block)]) > 1]
        if not twice:
            return
        for block in twice:
            del block[OWN]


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
    placed: np.ndarray = None  # what puts it there, (3, 4): how it's turned and scaled, and where its own middle is
    # For who asks for a close look, a value for each corner of each triangle.
    sheets: dict = None  # where it lies on a picture, (triangles, 3, 2), for each layout by name
    sheet: str = ""  # the layout a game uses
    tints: dict = None  # painted straight onto the mesh, (triangles, 3, 4) in linear light, for each such coat by name
    shading: np.ndarray = None  # the way light takes it to face, (triangles, 3, 3)
    carried: np.ndarray = None  # the number that a mesh carries on each face under a name that was asked for, (triangles,), and 0 where it carries none


def shown(graph):
    """Every solid thing that a picture of the scene shows as it is now, those that are strewn or repeated too, one after the other, as Blender hands them out. It hands out a curve, a
    text, a surface or a metaball twice, as what it is and as the mesh that's made of it. Then only the mesh counts."""
    def place(item):
        return item.object.original.name, *(value for row in item.matrix_world for value in row)

    twice = set()
    if any(ob.type in SOLID - {"MESH"} for ob in bpy.data.objects):
        twice = {place(item) for item in graph.object_instances if item.object.type == "MESH" != item.object.original.type}
    for item in graph.object_instances:
        ob = item.object
        if ob.type not in SOLID or ob.original.hide_render or not item.show_self or item.is_instance and item.parent and item.parent.original.hide_render:
            continue
        if ob.type == "MESH" or place(item) not in twice:
            yield item


def collect(close=False, carried=""):
    """Every surface the file would put on screen, including instances. close: with what lies on each corner too, which takes longer. carried: the name of whole numbers that faces carry."""
    found = []
    scale = unit()
    for item in shown(bpy.context.evaluated_depsgraph_get()):
        ob = item.object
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
            mirrored = np.linalg.det(matrix[:3, :3]) < 0
            if mirrored:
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
                    called(ob.original),
                    ob.original,
                    points,
                    corners,
                    np.clip(paint, 0, len(materials) - 1),
                    materials,
                    bool(mesh.uv_layers),
                    matrix[:3],
                    carried=on_faces(mesh, carried) if carried else None,
                    **(on_corners(mesh, matrix[:3, :3], mirrored) if close else {}),
                )
            )
        ob.to_mesh_clear()
    if not found:
        raise Problem("nothing to see, check the active scene and visible mesh selection")
    return sorted(found, key=lambda part: part.key)


def on_faces(mesh, name):
    """The whole number that each triangle's face carries under that name, or 0."""
    layer = mesh.attributes.get(name)
    if layer is None or (layer.domain, layer.data_type) != ("FACE", "INT"):
        return np.zeros(len(mesh.loop_triangles), np.int32)
    face, value = np.empty(len(mesh.loop_triangles), np.int32), np.empty(len(mesh.polygons), np.int32)
    mesh.loop_triangles.foreach_get("polygon_index", face)
    layer.data.foreach_get("value", value)
    return value[face]


def on_corners(mesh, turn, mirrored):
    """What a mesh carries on the corners of its triangles, in the order collect() has them."""
    count = len(mesh.loop_triangles)
    loops, points = np.empty(count * 3, np.int32), np.empty(count * 3, np.int32)
    mesh.loop_triangles.foreach_get("loops", loops)
    mesh.loop_triangles.foreach_get("vertices", points)

    def read(data, what, width, at):
        values = np.empty(len(data) * width, np.float32)
        data.foreach_get(what, values)
        values = values.reshape(-1, width)[at].reshape(-1, 3, width)
        return values[:, ::-1] if mirrored else values

    shading = read(mesh.corner_normals, "vector", 3, loops) @ np.linalg.inv(turn if abs(np.linalg.det(turn)) > 1e-30 else np.eye(3))
    return dict(
        sheets={layer.name: read(layer.uv, "vector", 2, loops) for layer in mesh.uv_layers},
        sheet=next((layer.name for layer in mesh.uv_layers if layer.active_render), ""),
        tints={coat.name: read(coat.data, "color", 4, loops if coat.domain == "CORNER" else points) for coat in mesh.color_attributes},
        shading=shading / np.maximum(np.linalg.norm(shading, axis=2, keepdims=True), 1e-30),
    )


def bounds(parts):
    used = []
    for part in parts:  # a point no face stands on takes no room
        stands = np.zeros(len(part.points), bool)
        stands[part.corners] = True
        used.append(part.points[stands])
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
        # Exporters split vertices at seams, and rounding can set the two halves a hair apart. Joining them brings the real surface back.
        # Never let a coincident seam on a different object seal an open shell.
        owners = np.repeat(np.arange(len(parts)), np.diff(start))
        _, first, joined = np.unique(welded(points, owners), return_index=True, return_inverse=True)
        self.locations = np.unique(points[first], axis=0, return_inverse=True)[1].reshape(-1)  # a number for each place, whichever parts have a corner there
        corners = joined.reshape(-1)[corners]
        whole = (
            (corners[:, 0] != corners[:, 1]) & (corners[:, 1] != corners[:, 2]) & (corners[:, 2] != corners[:, 0])
        )
        self.points, self.corners, self.origin = points[first], corners[whole], origin[whole]
        self.kept = np.flatnonzero(whole)  # Which of all the parts' triangles these are.
        self.vertices = first  # Where each point sits among all the parts' points, to follow it through a clip.
        a, b, c = (self.points[self.corners[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        length = np.linalg.norm(cross, axis=1)
        self.area = length / 2
        self.centers = (a + b + c) / 3
        self.ids, self.shell = np.unique(connected(len(self.corners), self._joined()), return_inverse=True)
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
    def edges(self):
        """The edge each side of each triangle runs along, (triangles, 3), and for every edge: its two ends, how many
        triangles meet there, and how many more of them run along it one way than the other."""
        a, b = self.corners.ravel().astype(np.int64), np.roll(self.corners, -1, axis=1).ravel().astype(np.int64)
        pair, along, count = np.unique(np.minimum(a, b) * len(self.points) + np.maximum(a, b), return_inverse=True, return_counts=True)
        along = along.reshape(-1)
        ends = np.stack([pair // len(self.points), pair % len(self.points)], 1)
        return along.reshape(-1, 3), ends, count, np.bincount(along, np.where(a < b, 1, -1), len(pair))

    @cached_property
    def _sides(self):
        """The sides of all triangles, counted three to a triangle, edge by edge, and where those of each edge begin."""
        along, _, count, _ = self.edges
        return np.argsort(along.ravel(), kind="stable"), np.cumsum(count) - count

    @cached_property
    def beside(self):
        """Where exactly two faces meet and agree about which way is out: the side of one and the side of the other, counted
        three to a triangle, and the edge they share. The two run along it in opposite directions."""
        _, _, count, balance = self.edges
        (order, first), two = self._sides, np.flatnonzero((count == 2) & (balance == 0))
        return order[first[two]], order[first[two] + 1], two

    def _joined(self):
        """Pairs of triangles that hang together, which is what makes a shell. Two bricks that share an edge stay two: where more than two faces meet, those belong together that have
        something solid between them, or nothing but air."""
        along, ends, count, _ = self.edges
        (order, first), two = self._sides, np.flatnonzero(count == 2)
        links = np.stack([order[first[two]], order[first[two] + 1]], 1) // 3
        crowded = order[np.repeat(count > 2, count)]
        if not len(crowded):
            return links
        edge, triangle = along.ravel()[crowded], crowded // 3
        begins = np.r_[True, edge[1:] != edge[:-1]]
        group, start = np.cumsum(begins) - 1, np.flatnonzero(begins)
        # Around an edge the faces stand like the pages of an open book. How far is each from the first?
        low, high = self.points[ends[edge, 0]], self.points[ends[edge, 1]]
        axis = (high - low) / np.maximum(np.linalg.norm(high - low, axis=1), 1e-30)[:, None]
        page = self.points[self.corners[triangle, (crowded + 2) % 3]] - low
        page -= np.einsum("ij,ij->i", page, axis)[:, None] * axis
        other = np.cross(axis, page[start[group]])
        turn = np.arctan2(np.einsum("ij,ij->i", page, other), np.einsum("ij,ij->i", page, np.cross(other, axis))) % math.tau
        # Going round, something solid begins behind a face of one kind and ends at one of the other. Where one lies on another, as between two bricks, it ends before it begins.
        opens = self.corners[triangle, crowded % 3] != ends[edge, 0]
        turn += math.tau * (~opens & (turn < 1e-3)) - math.tau * (opens & (turn > math.tau - 1e-3))
        way = np.lexsort((turn, group))
        place = np.cumsum(np.r_[True, begins[1:] | (np.diff(turn[way]) > 1e-3)])
        way = way[np.lexsort((opens[way], place))]
        # They nest like brackets, and at every depth one that opens is followed by the one that closes it, if need be past the first page.
        deep = np.cumsum(np.where(opens[way], 1, -1)) + ~opens[way]
        nest = np.lexsort((deep, group))
        way, deep = way[nest], deep[nest]
        starts = np.flatnonzero(begins | np.r_[True, np.diff(deep) != 0])
        after = np.arange(1, len(way) + 1)
        after[np.r_[starts[1:], len(way)] - 1] = starts
        even = (2 * np.bincount(group, opens) == np.bincount(group))[group]
        pick, odd = np.flatnonzero(even & opens[way]), np.flatnonzero(~even & ~np.r_[begins[1:], True])  # one that is left over hangs on all the others
        return np.concatenate([links, np.stack([triangle[way[pick]], triangle[way[after[pick]]]], 1), np.stack([triangle[odd], triangle[odd + 1]], 1)])

    @cached_property
    def is_open(self):
        """Which shells one could get into: with a rim, or with neighbours that face opposite ways, so that one of them isn't
        there from outside. An edge where more than two faces meet lets nobody in, and neither does a rim too short to see."""
        along, ends, count, balance = self.edges
        gap = np.where((count == 1) | (count == 2) & (balance != 0), np.linalg.norm(np.subtract(*self.points[ends].transpose(1, 0, 2)), axis=1), 0)
        low, high = self.boxes()
        return np.bincount(self.shell, gap[along].sum(1), len(self.ids)) > 1e-3 * np.linalg.norm(high - low, axis=1)

    @cached_property
    def lying(self):
        """Every two triangles that lie over each other in one plane, to within a fifty-thousandth of the whole, whether both
        face the same way, and a place they share: (pairs, same, places). Two that face the same way flicker, and two that face
        each other are what makes a crate stand on a floor."""
        reach, way = 2e-5 * self.size, np.cross(*(self.points[self.corners[:, i]] - self.points[self.corners[:, 0]] for i in (1, 2)))
        way /= np.maximum(2 * self.area, 1e-30)[:, None]
        # Asked at the middle of each, or of the 300,000 largest, and at three more places in the 20,000 largest. A sliver's middle is as good as on its rim.
        order = np.argsort(-self.area, kind="stable")[:300_000]
        order = order[4 * self.area[order] / np.maximum(sides(self.points, self.corners[order]).sum(1), 1e-30) > 20 * reach]
        found = {}
        for share, pick in ((1 / 3, 1 / 3, 1 / 3), order), ((0.8, 0.1, 0.1), order[:20_000]), ((0.1, 0.8, 0.1), order[:20_000]), ((0.1, 0.1, 0.8), order[:20_000]):
            places = np.einsum("j,ijk->ik", share, self.points[self.corners[pick]])
            for one, place in zip(pick.tolist(), places.tolist()):
                for _, _, other, _ in self.tree.find_nearest_range(place, reach):
                    if other != one and (alike := way[one] @ way[other]) ** 2 > 0.99999:
                        found[min(one, other), max(one, other)] = (alike > 0, *place)
        pairs, rest = np.array(list(found), np.int64).reshape(-1, 2), np.array(list(found.values()), float).reshape(-1, 4)
        drawn = ~self.ink[pairs].any(1)
        return pairs[drawn], rest[drawn, 0] > 0, rest[drawn, 1:]

    @cached_property
    def inside_out(self):
        """Closed shells whose faces point inward, leaving out hollows inside a larger shell."""
        if not len(self.corners) or not (self.volume < 0).any():
            return []
        is_open = self.is_open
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

    @cached_property
    def at_rest(self):
        """crossings() of the surface as it stands."""
        return self.tree, self._crossing(self.tree)

    @cached_property
    def cuts(self):
        """The pairs of triangles that really go through each other as the surface stands, and the middle of the line each pair shares. What only touches, such as a crate on a floor, doesn't."""
        pairs = self.at_rest[1]
        three = self.points[self.corners]
        ends = meeting(three[pairs[:, 0]], three[pairs[:, 1]], 1e-5 * self.size)
        good = np.isfinite(ends).all((1, 2))
        return pairs[good], ends[good].mean(1)

    def crossings(self, points):
        """A search tree over these positions and the pairs of triangles that cut or touch each other. An ink outline has none."""
        tree = BVHTree.FromPolygons(points.tolist(), self.corners.tolist(), all_triangles=True)
        return tree, self._crossing(tree)

    def _crossing(self, tree):
        pairs = np.array(tree.overlap(tree), np.int64).reshape(-1, 2)
        pairs = pairs[pairs[:, 0] < pairs[:, 1]]
        return pairs[~self.ink[pairs].any(1)]

    @cached_property
    def ink(self):
        """Which triangles are a cartoon's ink outline: a closed shell that faces inward and wraps around something that faces it, so that all one sees of it is its far side, past the
        rim. A part that is only inside out wraps around nothing. What such lines are made of makes a line of every other shell that faces inward too, since a game copy leaves out
        whatever one of them went around where nobody sees it."""
        inward, drawn, lines = np.zeros(len(self.corners), bool), np.zeros(len(self.corners), bool), set()
        begin = np.cumsum([0] + [len(part.corners) for part in self.parts])

        def made_of(shell):
            part = self.parts[self.origin[shell[0]]]
            return part.materials[part.paint[self.kept[shell[0]] - begin[self.origin[shell[0]]]]]

        for shell in self.inside_out:
            inward[shell] = True
        for shell in self.inside_out:
            some = shell[np.linspace(0, len(shell) - 1, min(len(shell), 40)).astype(int)]
            a, b, c = self.points[self.corners[some]].transpose(1, 0, 2)
            ways = np.cross(b - a, c - a) / (2 * np.maximum(self.area[some], 1e-30))[:, None]
            faced = 0
            for start, way in zip(self.centers[some] + ways * self.size * 1e-5, ways):
                for _ in range(8):  # past the outlines of whatever is close by, which overlap this one
                    place, normal, other, _ = self.tree.ray_cast(start.tolist(), way.tolist(), 0.1 * self.size)
                    if place is None or not inward[other] or self.shell[other] == self.shell[shell[0]]:
                        break
                    start = np.array(place) + way * self.size * 1e-5
                faced += place is not None and not inward[other] and np.dot(normal, way) < 0
            if faced > len(some) / 2:
                drawn[shell] = True
                lines.add(made_of(shell))
        for shell in self.inside_out:
            if made_of(shell) in lines - {None}:
                drawn[shell] = True
        return drawn

    @cached_property
    def contacts(self):
        """Where different shells touch without cutting each other: two triangles each, and a place on both. (pairs, places). Closer than a thousandth of the whole counts, because
        nobody can see that much air."""
        spots = self.corners.ravel()
        order = np.argsort(self.locations[spots], kind="stable")
        same = np.flatnonzero(np.diff(self.locations[spots][order]) == 0)
        two = np.stack([order[same], order[same + 1]], 1)  # corners in the same spot, counted three to a triangle
        two = two[self.shell[two[:, 0] // 3] != self.shell[two[:, 1] // 3]]
        pairs, places = np.concatenate([two // 3, self.lying[0]]), np.concatenate([self.points[spots[two[:, 0]]], self.lying[2]])
        # Whatever is still by itself after that may hover a hair over the rest, as a rivet does over its plate.
        cluster = connected(len(self.ids), self.shell[self.at_rest[1]], self.shell[pairs])[self.shell]
        alone = np.flatnonzero(cluster != np.bincount(cluster, self.area).argmax())
        corner, first = np.unique(self.corners[alone], return_index=True)
        alone = alone[first // 3]
        order = np.argsort(cluster[alone], kind="stable")
        _, begin, many = np.unique(cluster[alone][order], return_index=True, return_counts=True)
        order = order[(np.arange(len(order)) - np.repeat(begin, many)) % np.repeat(many // 1000 + 1, many) == 0]  # no more than a thousand of each such piece
        more = []
        for mine, place in zip(alone[order].tolist(), self.points[corner[order]].tolist()):
            for near in 2e-5, 1e-4, 1e-3:  # farther only if nothing is nearer, for in something dense a thousandth holds a lot
                others = [(away, other) for _, _, other, away in self.tree.find_nearest_range(place, near * self.size) if cluster[other] != cluster[mine]]
                if others:
                    more.append((mine, min(others)[1], *place))
                    break
        more = np.array(more, float).reshape(-1, 5)
        return np.concatenate([pairs, more[:, :2].astype(int)]), np.concatenate([places, more[:, 2:]])

    def clusters(self, pairs, points=None):
        """Label shells that touch, directly or through others, with one number. Also the cluster with most surface. pairs: the triangles that cut each other. points: where all
        points are now, if they have moved, because what only touched at rest may have come apart since."""
        touching, places = self.contacts
        if points is not None:
            one, other = (carried(places, self.points[self.corners[touching[:, i]]], points[self.corners[touching[:, i]]]) for i in (0, 1))
            touching = touching[np.linalg.norm(one - other, axis=1) < 0.002 * self.size]
        cluster = connected(len(self.ids), self.shell[pairs], self.shell[touching])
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
                    for _, _, other, away in tree.find_nearest_range(point.tolist(), min(reach, limit, best[0])):
                        if away < best[0] and cluster[self.shell[other]] != label and not self.ink[other]:
                            best = away, triangle, other
            reach *= 3
        return best

    def near_misses(self):
        """Pieces that stop just short of what they were meant to touch, widest gap first: (how far, a triangle on it, the nearest one)."""
        return sorted((one for one in self._loose if one[0] is not None), key=lambda one: -one[0])

    def floating(self):
        """A triangle on each piece that is well clear of the rest, by more than three hundredths of the whole. Such a thing floats on purpose."""
        return [triangle for away, triangle, _ in self._loose if away is None]

    @cached_property
    def _loose(self):
        """Every piece that touches nothing and doesn't stand on the ground, but for the tiniest: how far it is from the rest and a triangle on either side, or None for how far where
        that's a long way."""
        tree, pairs = self.at_rest
        cluster, main = self.clusters(pairs)
        area = np.bincount(cluster[self.shell], self.area, len(self.ids))
        floor = self.points[self.corners][..., 2].min()
        found = []
        for label in np.argsort(-area)[:60]:
            if label == main or np.sqrt(area[label]) < 0.004 * self.size:
                continue
            mine = cluster[self.shell] == label
            if self.ink[mine].all() or self.points[self.corners[mine]][..., 2].min() < floor + 0.001 * self.size:
                continue
            away, triangle, other = self.gap(self.points, tree, cluster, label, 0.03 * self.size)
            found.append((away, triangle, other) if triangle is not None else (None, int(np.flatnonzero(mine)[self.area[mine].argmax()]), None))
        return found

    def title(self, triangle):
        """What to call the piece a triangle belongs to, in words --near understands."""
        part = self.parts[self.origin[triangle]]
        material = part.materials[0]
        if len(part.materials) > 1:
            corners = part.points[part.corners].mean(1)
            material = part.materials[part.paint[np.linalg.norm(corners - self.centers[triangle], axis=1).argmin()]]
            return called(material) if material else part.name
        return part.name

    def coincident(self):
        """Triangles that lie in one plane with another one and face the same way, so that the two flicker. Those with a common edge
        are found by that, stacked quads with opposite diagonals too, and all others by what lies over their middle."""
        pairs, same, _ = self.lying
        return np.union1d(self._stacked(), pairs[same].ravel()).astype(int)

    def _stacked(self):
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


def welded(points, owners):
    """A number for every point, the same for all of one owner's that lie within half a millionth of its size of each other. owners: in order, all of one before those of the next."""
    many = int(owners.max()) + 1
    low, high = np.full((many, 3), np.inf), np.full((many, 3), -np.inf)
    np.minimum.at(low, owners, points)
    np.maximum.at(high, owners, points)
    cell = np.maximum(np.linalg.norm(high - low, axis=1) * 1e-6, 1e-12)
    grid, links = (points - low[owners]) / cell[owners, None], []
    # Two points that near share a cell in at least one of eight grids that are shifted by half a cell against each other.
    for shift in product((0, 0.5), repeat=3):
        key = np.floor(grid + shift).astype(np.int64) @ (1, 1 << 21, 1 << 42)
        order = np.argsort(key, kind="stable")  # which leaves those of one owner together
        same = np.flatnonzero((np.diff(key[order]) == 0) & (np.diff(owners[order]) == 0))
        links.append(np.stack([order[same], order[same + 1]], 1))
    return connected(len(points), *links)


def meeting(one, other, least=0.0):
    """Where triangles cut each other, pair by pair: both ends of the line they share, (pairs, 2, 3), and nan for a pair that doesn't cut or only touches. least: how far each has to
    reach past the other's plane to count."""
    ends, both = np.full((2, len(one), 3), np.nan), np.ones(len(one), bool)
    for a, b in (one, other), (other, one):
        p = b[:, 0]
        way = np.cross(b[:, 1] - p, b[:, 2] - p)
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-30)[:, None]
        far = np.einsum("ijk,ik->ij", a - p[:, None], way)
        both &= (far.max(1) > least) & (far.min(1) < -least)
        for i, j in (0, 1), (1, 2), (2, 0):
            through = (far[:, i] * far[:, j] <= 0) & (far[:, i] != far[:, j])
            share = np.divide(far[:, i], far[:, i] - far[:, j], out=np.zeros(len(a)), where=through)
            at = a[:, i] + share[:, None] * (a[:, j] - a[:, i])
            for k in range(3):
                edge = b[:, (k + 1) % 3] - b[:, k]
                through &= np.einsum("ij,ij->i", np.cross(edge, at - b[:, k]), way) >= -1e-12 * np.abs(edge).max(1)
            first = through & np.isnan(ends[0, :, 0])
            ends[0, first] = at[first]
            # Of all the places found the farthest from the first is the other end.
            later = through & ~first
            farther = later & ~(np.linalg.norm(ends[1] - ends[0], axis=1) >= np.linalg.norm(at - ends[0], axis=1))
            ends[1, farther] = at[farther]
    ends[:, ~both | ~(np.linalg.norm(ends[1] - ends[0], axis=1) > least)] = np.nan
    return ends.transpose(1, 0, 2)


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


def by_slot(items, slots):
    """Triangle indices for each material or picture, in face order so that sums come out the same."""
    if len(items) <= 3:  # A few direct scans cost less than sorting a dense mesh.
        for i, item in enumerate(items):
            yield item, np.flatnonzero(slots == i)
        return
    order = np.argsort(slots, kind="stable")
    start = np.searchsorted(slots[order], np.arange(len(items) + 1))
    for item, a, b in zip(items, start, start[1:]):
        yield item, order[a:b]


def regions(parts, faint=False):
    """Every region with a name of its own, as (name, what it is, part index, vertex indices). One name can have several.
    faint: include groups that hold no point by as much as half its weight, for a close look at those too."""
    bones = {bone.name for ob in bpy.data.objects if ob.type == "ARMATURE" for bone in ob.data.bones}
    for i, part in enumerate(parts):
        yield part.name, "parts", i, np.unique(part.corners)
        for material, mine in by_slot(part.materials, part.paint):
            faces = part.corners[mine]
            if material and faces.size and called(material) != part.name:
                yield called(material), "materials", i, np.unique(faces)
        obj = part.owner
        if obj.parent_type == "BONE" and obj.parent_bone:
            yield obj.parent_bone, "bones", i, np.unique(part.corners)
        if obj.type != "MESH" or not obj.vertex_groups:
            continue
        mesh = obj.data
        if len(mesh.vertices) != len(part.points):  # a modifier has made more of them, which carry their weights along
            mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        if len(mesh.vertices) != len(part.points):
            continue
        groups = [group.name for group in obj.vertex_groups]
        held, touched = {}, {}
        for vertex in mesh.vertices:
            for link in vertex.groups:
                if link.weight >= 0.5 and link.group < len(groups):
                    held.setdefault(groups[link.group], []).append(vertex.index)
                elif faint and link.weight > 0 and link.group < len(groups):
                    touched.setdefault(groups[link.group], []).append(vertex.index)
        for name, indices in touched.items():
            held.setdefault(name, indices)
        for name, indices in held.items():
            yield name, "bones" if name in bones else "groups", i, np.array(indices)


def select(parts, target):
    """Return stable (part index, vertex indices) pairs for an unambiguous region."""
    return [(i, indices) for _, _, i, indices in chosen(parts, target)]


def chosen(parts, target):
    """What `regions` gives of the one that's meant."""
    choices = {}
    for one in regions(parts):
        choices.setdefault(one[0], []).append(one)
    try:
        return choices[match(target, choices, "part, material or weighted group")]
    except Problem as lacks:
        if gone := [name for name in ASIDE if target.casefold() in name.casefold()]:
            raise Problem(f"{lacks}. {belongings.left_out('The model', gone)}") from None
        raise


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


def within(parts, target):
    """The triangles of a region, for each part that has some: those that wear a material, or those that lie on the corners of anything else."""
    found = {}
    for name, what, i, indices in chosen(parts, target):
        part = parts[i]
        if what == "materials":  # by its corners alone it would take in whatever it surrounds
            mine = np.concatenate([some for material, some in by_slot(part.materials, part.paint) if material and called(material) == name])
        else:
            on = np.isin(part.corners, indices)
            mine = np.flatnonzero(on.all(1) if on.all(1).any() else on.any(1))
        found[i] = np.union1d(found.get(i, []), mine).astype(int)
    return found


def surface(parts, target):
    """The same triangles as the places of their corners."""
    return np.concatenate([parts[i].points[parts[i].corners[mine]] for i, mine in within(parts, target).items()])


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


def moments(clips, name, many, quick):
    """The frames of a clip to look at. Where it has no more than so many, that's every one of them and every key it was set by. Of a longer one it's so many evenly spread, with both
    ends of the so many short stretches in which most happens: a strike is over in a tenth of a second, and anybody who only looks at even steps misses it."""
    start, end = clips.span(name)
    even, moved = np.linspace(start, end, many), list(curves(clips, name))
    whole, keys = np.concatenate([np.arange(np.ceil(start), np.floor(end) + 1), [start, end]]), [np.array([start, end], float)]
    for curve, off, pace in moved:
        points = np.empty(len(curve.keyframe_points) * 2, np.float32)
        curve.keyframe_points.foreach_get("co", points)
        keys.append(points[::2] * pace + off)
    keys = np.unique(np.round(np.concatenate(keys).astype(float), 3))
    keys = keys[(keys >= start) & (keys <= end)]
    # What was written down picture by picture, at whatever pace, is best looked at right there.
    whole = np.unique(keys if len(keys) > 0.75 * (end - start) else np.concatenate([whole, keys]))
    if len(whole) <= many:
        return whole
    shares = []
    for curve, off, pace in moved:
        height = np.fromiter((curve.evaluate(frame) for frame in (whole - off) / pace), float, len(whole))
        reach = np.ptp(height)
        if reach > 1e-4:
            shares.append(np.abs(np.diff(height)) / reach / np.diff(whole) * (end - start))
    if not shares:
        return even
    # What counts is that something does much of all it ever does at once, however little that is beside the rest of the body. At an even pace every stretch has 1.
    busiest = np.sort(np.array(shares), 0)[-3:].mean(0)
    top = [i for i in np.argsort(-busiest, kind="stable")[:quick] if busiest[i] > 2]
    top = np.array(top, int)
    return np.unique(np.concatenate([even, whole[top], whole[top + 1]]))


def curves(clips, name):
    """Every curve that moves something in a clip, and how to get from a frame of the curve to one of the clip: times the pace, plus the offset. (curve, offset, pace) each."""
    entries = clips.entries[name]
    actions = [(source, slot, 0, 1) for _, source, slot in entries if isinstance(source, bpy.types.Action)]
    tracks = [source for _, source, _ in entries if isinstance(source, bpy.types.NlaTrack)]
    for owner in (*bpy.context.scene.objects, *bpy.data.shape_keys) if not entries else ():  # a whole timeline, and everything in it
        if moves := owner.animation_data:
            actions += [(moves.action, moves.action_slot, 0, 1)] if moves.action else []
            tracks += [track for track in moves.nla_tracks if not track.mute]
    for strip in [strip for track in tracks for strip in track.strips if strip.action]:  # one may play its action later, slower or backwards
        pace, first = (-strip.scale, strip.action_frame_end) if strip.use_reverse else (strip.scale, strip.action_frame_start)
        actions.append((strip.action, strip.action_slot, strip.frame_start - first * pace, pace))
    for action, slot, off, pace in actions:
        for layer in action.layers:
            for part in layer.strips:
                if slot and (bag := part.channelbag(slot)):
                    yield from ((curve, off, pace) for curve in bag.fcurves)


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
        self.frames = np.linspace(self.start, self.end, 8)  # to draw it by
        self.moments = moments(clips, name, 8, 4)  # and to look for faults at
        samples = np.unique(np.concatenate([self.moments, np.linspace(self.start, self.end, 17)]))
        lengths = [sides(p.points, p.corners) for p in rest]
        caps = [
            (i, label, ids, np.zeros(len(ids))) for i, part in enumerate(rest) for label, ids in ends(part, size)
        ]
        self.strain = 0  # the share of its posed area that is pulled out of shape, at its worst
        times = {}
        joints = self.joints = Joints(subject)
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
            if frame in self.moments:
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
            if total > 0 and torn > self.strain * total and largest > 0:
                self.strain = torn / total
                stretch = Finding(
                    f"an edge stretches past 2.5x on {self.strain:.2%} of posed area, check near {label}",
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
        if self.strain > 0.003:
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
        self.rest, _ = self.surface.clusters(self.surface.at_rest[1])
        self.through, self.apart, self.steps = {}, {}, {}
        # Where two parts cut each other from the start, such as a wheel and its axle, they are joined. A tree of such places for every two of them.
        self.joined = {}
        for two, places, _ in self.met(self.surface.points):
            places = places.reshape(-1, 3)
            tree = self.joined[two] = KDTree(len(places))
            for i, place in enumerate(places.tolist()):
                tree.insert(place, i)
            tree.balance()

    @cached_property
    def carrier(self):
        """What carries each triangle, as a number into a list of triangles that stand for all of theirs: a part of its own, or the bone that pulls the most on its first corner."""
        surface, names, label = self.surface, {}, np.empty(len(self.surface.corners), int)
        first = self.surface.vertices[self.surface.corners[:, 0]]
        start = 0
        for i, part in enumerate(surface.parts):
            mine = np.flatnonzero(surface.origin == i)
            if part.owner.type == "MESH" and part.owner.vertex_groups:
                corners, of = np.unique(first[mine] - start, return_inverse=True)
                label[mine] = np.array([names.setdefault((i, bone_at(part.owner, int(corner))), len(names)) for corner in corners])[of.reshape(-1)]
            else:
                label[mine] = names.setdefault((i, ""), len(names))
            start += len(part.points)
        return label, np.unique(label, return_index=True)[1]

    def met(self, points, pairs=None):
        """Where parts that nothing but a long way along the skeleton joins cut each other: for every two of them their numbers, both ends of each line they share, (lines, 2, 3), and
        the triangles that share it."""
        surface = self.surface
        pairs = surface.at_rest[1] if pairs is None else pairs
        label, stands = self.carrier
        one, other = label[pairs].T
        apart = one != other
        pairs, one, other, three = pairs[apart], one[apart], other[apart], points[surface.corners]
        kinds, of = np.unique(np.minimum(one, other) * len(stands) + np.maximum(one, other), return_inverse=True)
        for i, kind in enumerate(kinds.tolist()):
            a, b = divmod(kind, len(stands))
            if (a, b) not in self.steps:
                self.steps[a, b] = steps(self.chain(stands[a]), self.chain(stands[b]))
            if self.steps[a, b] < 3:
                continue
            mine = pairs[of == i]
            mine = mine[np.linspace(0, len(mine) - 1, min(len(mine), 3000)).astype(int)]
            # The part with the lower number comes first in every pair.
            mine = np.where((label[mine[:, 0]] == a)[:, None], mine, mine[:, ::-1])
            ends = meeting(three[mine[:, 0]], three[mine[:, 1]], 1e-5 * self.size)
            cut = np.isfinite(ends).all((1, 2))
            if cut.any():
                yield (a, b), ends[cut], mine[cut]

    def follow(self, parts, when):
        surface = self.surface
        points = np.concatenate([part.points for part in parts])[surface.vertices]
        tree, pairs = surface.crossings(points)
        centers = points[surface.corners].mean(1)
        for two, ends, mine in self.met(points, pairs):
            # Where both ends of each line lay at rest on the one part, and where on the other.
            home = [[carried(ends[:, end], points[surface.corners[mine[:, side]]], surface.points[surface.corners[mine[:, side]]]) for end in (0, 1)] for side in (0, 1)]
            # A crease folds onto its own neighbourhood. Only what started far away has run into something.
            away = np.min([np.linalg.norm(home[0][end] - home[1][end], axis=1) for end in (0, 1)], 0) > 0.06 * self.size
            if joint := self.joined.get(two):
                # And whatever is still near the place where the two were joined from the start, on either of them, hasn't run into anything.
                away &= np.min([[joint.find(place)[2] for place in some.tolist()] for part in home for some in part], 0) > 0.03 * self.size
            ends, mine = ends[away], mine[away]
            if not len(ends):
                continue
            extent = float(np.linalg.norm(np.ptp(ends.reshape(-1, 3), axis=0)))
            names = tuple(sorted(self.chain(self.carrier[1][one])[0][1] for one in two))
            if extent > max(0.015 * self.size, self.through.get(names, (0,))[0]):
                rest = surface.centers[mine[:, 0]].mean(0)
                self.through[names] = extent, when, ends.mean((0, 1)), rest
        cluster, main = surface.clusters(pairs, points)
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

    def worst(self):
        """How far something runs into something else at most, and how far something comes away at most: each as (metres, what happens), or None."""
        largest = lambda found: max(found.items(), key=lambda item: item[1][0], default=None)
        through, apart = largest(self.through), largest(self.apart)
        if through:
            (a, b), (extent, when, point, rest) = through
            through = extent, Finding(f"{a} goes through {b}", when, point, max(0.08 * self.size, extent), rest)
        if apart:
            _, (away, when, triangle, other, point) = apart
            surface = self.surface
            text = f"{surface.title(triangle)} comes {length(away)} away from {surface.title(other)}"
            apart = away, Finding(text, when, point, 0.1 * self.size, surface.centers[triangle])
        return through, apart

    def findings(self):
        return [found[1] for found in self.worst() if found]


def carried(places, here, there):
    """Where some places on triangles are when those stand elsewhere. here, there: the corners of the triangle each lies on, (places, 3, 3)."""
    e, f, g = here[:, 1] - here[:, 0], here[:, 2] - here[:, 0], places - here[:, 0]
    ee, ff, ef, ge, gf = (np.einsum("ij,ij->i", a, b) for a, b in ((e, e), (f, f), (e, f), (g, e), (g, f)))
    whole = np.maximum(ee * ff - ef * ef, 1e-30)
    b, c = (ff * ge - ef * gf) / whole, (ee * gf - ef * ge) / whole
    return np.einsum("ij,ijk->ik", np.stack([1 - b - c, b, c], 1), there)


def steps(a, b):
    """Joints between two chains, through the nearest one they share. Unrelated ones count as far apart."""
    return next((i + b.index(link) for i, link in enumerate(a) if link in b), len(a) + len(b) + 2)


def footing(subject, motion, name=None, travel=None):
    """How each part that stands on the ground moves while it's down, or only the one named: how fast the game has to carry
    the model for the feet to hold, then (metres it slides, what, from when, till when, the speed it would hold at) for each,
    the worst first, and what stands near the ground at rest and never stays there.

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
        rows.append((float(slide), label, a, b, pace))
    rows.sort(key=lambda row: -row[0])
    missing = set()
    if not name:
        # A slipped or sunken part can move the measured floor, hiding a foot
        # from the report. Compare the standing set against the rest surface.
        rest = positions(parts, chosen)
        expected = {bone_at(owners[i][0], int(owners[i][1])) for i in np.flatnonzero(rest[:,2] <= rest[:,2].min() + slack)
                    if owners[i][0].vertex_groups}
        missing = expected - {label for label, *_ in stands}
    return speed, rows, sorted(missing)


def footwork(subject, motion, name, travel):
    """What footing() finds, for somebody to read."""
    speed, rows, missing = footing(subject, motion, name, travel)
    lines = [f"- {label} is down {a:.2f}–{b:.2f} s, slides {length(slide)}, would hold at {going(pace)}" for slide, label, a, b, pace in rows[:12]]
    more = [f"- {len(rows) - 12} more slide less"] if len(rows) > 12 else []
    if missing:
        more.append("Near the floor at rest but no sustained contact measured: " + listing(missing, 8)
                    + ". Check for a raised foot or another part below it")
    return [f"feet: {motion.name} travelling at {going(speed)}"] + lines + more


def going(velocity):
    pace = np.linalg.norm(velocity)
    return f"XY {','.join(f'{0 if abs(v) < pace / 200 else v:.3g}' for v in velocity)} m/s"


def bone_at(owner, vertex):
    if owner.type == "MESH" and vertex < len(owner.data.vertices):
        groups = sorted(owner.data.vertices[vertex].groups, key=lambda g: -g.weight)
        if groups and groups[0].group < len(owner.vertex_groups):
            return owner.vertex_groups[groups[0].group].name
    return owner.name


def loose_skin(parts):
    """Every mesh that hangs on a skeleton and has points no bone holds, and how many."""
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
            yield obj.name, count


def skin_notes(parts):
    for name, count in loose_skin(parts):
        subject = "1 vertex has" if count == 1 else f"{count} vertices have"
        yield f"{name}: {subject} no positive weight for a deforming bone"


def points_out(ways):
    """Whether nearly all of these are directions of length one that point out of a surface, as the dots of a normal map are and colours aren't."""
    return ((ways[:, 2] > 0.1) & (abs(np.linalg.norm(ways, axis=1) - 1) < 0.3)).mean() > 0.75


def false_relief(parts):
    """Materials whose normal map, taken as a whole, doesn't look like one. facts.maps.not_a_relief() then looks at what of it lies on the model."""
    seen = {}

    def relief(image):
        dots = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(dots)
        dots = dots.reshape(-1, image.channels)[:: max(1, len(dots) // 400_000), :3]
        ways = dots[dots.max(1) > 0] * 2 - 1  # black is the empty part of a sheet
        return not len(ways) or points_out(ways)

    for material in dict.fromkeys(m for p in parts for m in p.materials if m and m.node_tree):
        for node in material.node_tree.nodes:
            if node.type == "NORMAL_MAP" and node.outputs[0].is_linked:
                for image in image_maps(material.node_tree, node.inputs["Color"]):
                    if image not in seen:
                        seen[image] = image.channels < 3 or relief(image)
                    if not seen[image]:
                        yield material


def image_maps(tree, into=None):
    """The pictures image_nodes() finds."""
    return (node.image for node in image_nodes(tree, into))


def image_nodes(tree, into=None):
    """Those that show a picture, of all that nodes_behind() finds."""
    return (node for node in nodes_behind(tree, into) if node.type == "TEX_IMAGE" and node.image)


def nodes_behind(tree, into=None):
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
        yield node
        if node.type == "GROUP":
            yield from nodes_behind(node.node_tree)
        pending.extend(link.from_node for socket in node.inputs for link in socket.links if not link.is_muted)


def lamps():
    """The lamps that shine in the file, without those in a collection that's switched off."""
    return [ob for ob in bpy.context.scene.objects if ob.type == "LIGHT" and not ob.hide_render and ob.visible_get()]


def strength(lamp):
    """How strong a lamp is in the file's own numbers, which the import turned into watts."""
    return lamp.energy * 2.0**lamp.exposure / (1 if lamp.type == "SUN" else 4 * np.pi)


def brightest_lamp():
    """The strongest lamp in the file's own numbers."""
    return max((strength(ob.data) for ob in lamps()), default=0)


def lamps_on(parts):
    """How many lamps reach each part, a sun not counted."""
    near = [ob for ob in lamps() if ob.data.type != "SUN"]
    places = np.array([ob.matrix_world.translation for ob in near]).reshape(-1, 3) * unit()
    reach = np.array([ob.data.cutoff_distance if ob.data.use_custom_distance else np.inf for ob in near]) * unit()
    counts = []
    for part in parts:
        gaps = places - np.clip(places, part.points.min(0), part.points.max(0))
        counts.append(np.count_nonzero(np.linalg.norm(gaps, axis=1) < reach))
    return counts


def crowded(parts):
    """Every part that more lamps reach than many engines light it with, and how many, most first."""
    return [f"{part.name} {count}" for count, part in sorted(zip(lamps_on(parts), parts), key=lambda p: -p[0]) if count > 8]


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
        for material, mine in by_slot(part.materials, slots):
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
    if odd := sorted(im.name for im in images if min(im.size) > 128 and loose_blocks(im.size)):
        yield (
            f"most games can't compress {listing(odd, 3)}, because four doesn't divide the sides, so that takes "
            "four times the memory. Save pictures at 512, 1024 or 2048"
        )


def missing(subject, motions, args, bare):
    """Whole layers it lacks, for wants.left(). What its maker says is meant isn't missing."""
    false = list(dict.fromkeys(map(called, false_relief(subject.parts))))
    if false and args.time is None:  # a closer look puts it at rest, and then it would lose its pose
        from facts.maps import not_a_relief
        from facts.model import Model

        false = not_a_relief(Model(subject.path, subject=subject))
    if false:
        yield wants.RELIEF.format(names=listing(false, 3), wear="wears" if len(false) == 1 else "wear", file=wants.typed(wants.scene(subject.path)))
    if strangers := list(belongings.strangers):
        yield wants.STRANGERS.format(names=listing(strangers, 3))
    if lost := sorted({image.name for image in surfaces(subject.parts)[1] if not image.size[0] and belongings.NOWHERE not in Path(image.filepath).parts}):
        yield wants.LOST.format(names=listing(lost, 3))
    if not motions and args.time is None and "still" not in args.meant:
        yield wants.STILL
    if "plain" not in args.meant:
        share, names = sum(bare.values()), "one flat colour each, most of all " + listing(list(bare), 3)
        if share <= 0.3 and (even := undercoat(subject.parts)) > 0.6:
            share, names = share + even, "flat or fading colour without a mark on it"
        if share > 0.3:
            yield wants.PLAIN.format(share=share, names=names, file=wants.typed(subject.path))
    count, bones = triangles(subject.parts), sum(len(rig.data.bones) for rig in subject.clips.rigs)
    role = limits.guess(subject.high - subject.low, bones)
    heavy = limits.LIMITS["pc"][role][0]["triangles"][1]
    if subject.clips.gltf and count > heavy:
        yield wants.HEAVY.format(triangles=count, heavy=heavy, role=limits.ROLES[role], file=wants.typed(subject.path))
    elif subject.clips.gltf and "pieces" not in args.meant:
        moving = {owner for entries in subject.clips.entries.values() for owner, *_ in entries}
        now, least = fewest_draws(subject.parts, moving)
        if now - least > max(4, least / 2):
            yield wants.PIECES.format(now=now, least=least, file=wants.typed(subject.path))


def triangles(parts):
    """How many triangles all of this puts on the screen."""
    return sum(len(part.corners) for part in parts)


def stored(parts):
    """How many of them a file has to hold, since a mesh that is placed many times is stored once."""
    return sum({part.owner.data: len(part.corners) for part in parts}.values())


def surfaces(parts):
    """The material of every piece a game draws, and the images they wear."""
    slots = [p.materials[index] for p in parts for index in np.unique(p.paint)]
    return slots, {image for material in set(slots) if material for image in image_maps(material.node_tree)}


def loose_blocks(size):
    """Whether a picture of this size can't be compressed for a graphics card, which works in blocks of four by four."""
    return bool(size[0] % 4 or size[1] % 4)


def megabytes(images):
    """What these take up in a game: a byte for each pixel, or four where it can't compress, and a third more for smaller copies."""
    return sum(image.size[0] * image.size[1] * (4 if loose_blocks(image.size) else 1) * 4 / 3 for image in images) / 1e6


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
    many = quantity(triangles(parts), "triangle")
    if subject.clips.gltf and len({p.owner.data for p in parts}) < len(parts):
        many += f" placed, {stored(parts):,} stored"
    pieces = len({(p.owner.data, index) for p in parts for index in np.unique(p.paint)})
    drawn = quantity(len(slots), "piece") + (f" ({pieces:,} different)" if pieces < len(slots) else "")
    bones = sum(len(rig.data.bones) for rig in subject.clips.rigs)
    x, y, _ = (subject.low + subject.high) / 2
    z = subject.low[2]
    base = "at ground level" if abs(z) < 1e-6 else f"{length(abs(z))} {'above' if z > 0 else 'below'} ground"
    lines = [
        f"{revisions.name(subject.path)} ({subject.path.stat().st_size / 1e6:.2f} MB) · Blender {bpy.app.version_string}",
        f"size: {width} wide, {depth} deep, {height} tall, lowest point {base}, centred at X {x:.3g} m, Y {y:.3g} m",
        f"mesh: {many}, {quantity(len(parts), 'part')} drawn in {drawn}, "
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


if __name__ == "__main__":  # look.run_blender starts a worker that lies in this folder, and this is its way to the one in facts
    from facts.worker import main

    main(Path(sys.argv[-1]))
