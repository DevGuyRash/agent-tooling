"""A 3D file, and what several facts ask of it. Each is worked out once, when the first of them asks, and so is opening it in Blender. What can be read off the file
itself is known even where Blender can't open it."""
from copy import copy
import json
import math
from pathlib import Path
import time
from typing import NamedTuple

import numpy as np

import belongings
import measure
from . import limits, raw
from .eye import HANDFUL, Eye
from .fact import CLOSELY, MOVING, ROUGHLY, Nothing, Unsure


class Spots(NamedTuple):
    """Places spread evenly over a surface, each standing for as much of it as any other."""

    triangle: np.ndarray  # which one each lies on
    share: np.ndarray  # how much each corner of that counts there, (spots, 3)
    points: np.ndarray  # (spots, 3)
    facing: np.ndarray  # the way the surface faces there, (spots, 3)


def once(find):
    """A property that is worked out when somebody first asks, and gives everybody who asks later the same answer, a refusal too."""

    return property(lambda self: self.keep(find.__name__, lambda: find(self)), doc=find.__doc__)


def outermost(points, many=200):
    """Those of some points that stick out the farthest in one of many directions, spread evenly all around."""
    i = np.arange(many) + 0.5
    up, turn = 1 - 2 * i / many, np.pi * (1 + 5**0.5) * i
    ways, rough = np.stack([np.sqrt(1 - up**2) * np.cos(turn), np.sqrt(1 - up**2) * np.sin(turn), up]).astype(np.float32), points.astype(np.float32)
    return points[np.unique(np.concatenate([(rough @ ways[:, some]).argmax(0) for some in np.array_split(np.arange(many), 10)]))]


def _skin(points, size):
    """A skin stretched around some points: those of them that are on it, and the way each of its sides faces."""
    import bmesh

    mesh = bmesh.new()
    try:
        for point in points.tolist():
            mesh.verts.new(point)
        faces = [face for face in bmesh.ops.convex_hull(mesh, input=mesh.verts, use_existing_faces=False)["geom"] if isinstance(face, bmesh.types.BMFace)]
        corners = np.array([[vertex.co[:] for vertex in face.verts[:3]] for face in faces], float).reshape(-1, 3, 3)
    finally:
        mesh.free()
    way = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    good = np.linalg.norm(way, axis=1) > (size * 1e-6) ** 2
    if good.sum() < 4:
        raise Nothing("it's flat, and has no body")
    way, corners = way[good] / np.linalg.norm(way[good], axis=1)[:, None], corners[good]
    outer = np.unique(corners.reshape(-1, 3), axis=0)
    return outer, way * np.where(np.einsum("ij,ij->i", way, corners[:, 0] - outer.mean(0)) > 0, 1, -1)[:, None]


class Model:
    kind = "model"

    until = math.inf  # when to stop beginning anything that takes long, on time.monotonic()

    def __init__(self, path, target="pc", role="", imperial=False, subject=None, **given):
        """role: what it's for, where that isn't what it most likely is. subject: the scene.Subject of this file, where it's open already and stands as it was opened. given: what
        some facts need besides, under the name they take it by."""
        self.path, self.target, self.asked, self.imperial, self.given = Path(path), target, role, imperial, given
        self.gltf = self.path.suffix.lower() in belongings.GLTF
        self.native = self.path.suffix.lower() in belongings.SCENES
        self.kept = {"subject": (subject, None)} if subject else {}  # {what was asked: (the answer, or why there is none)}
        self.eyes, self.solids, self.outlines = {}, {}, {}
        self.aside = []  # what was left out of it, by name, once Blender has opened it. That lasts when it has to be opened again
        self.took = {}  # {a fact: how many seconds it took}

    def keep(self, name, find):
        """What find() gives, worked out for whoever asks first."""
        if name not in self.kept:
            try:
                self.kept[name] = find(), None
            except Exception as why:
                self.kept[name] = None, copy(why)  # a copy, because what was raised holds on to everything that was being worked on
        value, why = self.kept[name]
        if why:
            raise copy(why)
        return value

    def forget(self):
        """Leave go of everything, such as when Blender has opened another file since. Whoever asks next has this one opened again."""
        self.kept, self.eyes, self.solids, self.outlines = {}, {}, {}, {}

    @once
    def raw(self):
        whole, asked = self.stored, "subject" in self.kept
        try:
            aside = self.subject.aside
        except Exception:  # what stands in the file can be told even where Blender can't open it, and that's no error of a model unless something needs it open
            aside = ()
            if not asked:
                del self.kept["subject"]
        return raw.File(self.path, {ob.get(measure.NODE) for ob in aside}) if aside else whole

    @once
    def stored(self):
        """The game file with all that's in it, also what isn't part of the model."""
        if not self.gltf:
            raise Nothing("only a .glb or .gltf file says that")
        return raw.File(self.path)

    @once
    def subject(self):
        import scene

        opened = scene.Subject(self.path)
        self.aside = sorted(ob.name for ob in opened.aside)
        return opened

    @property
    def scene(self):
        """The scene Blender has it open in."""
        import bpy

        self.subject
        return bpy.context.scene

    clips = property(lambda self: self.subject.clips)
    size = property(lambda self: self.subject.size)
    low = property(lambda self: self.subject.low)
    high = property(lambda self: self.subject.high)

    @once
    def bones(self):
        return sum(len(rig.data.bones) for rig in self.clips.rigs)

    @once
    def role(self):
        return self.asked or limits.guess(self.high - self.low, self.bones)

    parts = property(lambda self: self.subject.parts)

    def at_most(self, many):
        """Stops here if it has more triangles than that."""
        if (count := measure.triangles(self.parts)) > many:
            raise Unsure(f"it has {count:,} triangles, and this looks at {many:,} at most. Ask it of a lighter copy")

    @once
    def surface(self):
        """Its triangles joined where they meet, a measure.Surface."""
        self.at_most(CLOSELY)
        return self.subject.surface

    @once
    def close(self):
        """Its parts at rest once more, with what lies on their corners."""
        self.at_most(CLOSELY)
        self.clips.reset()
        return measure.collect(close=True)

    @once
    def record(self):
        """What game.py wrote down beside a game file about how it was made, or nothing."""
        place = self.path.with_suffix(".json")
        try:
            told = json.loads(place.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return told if isinstance(told, dict) and "made_from" in told else {}

    def neighbours(self, many):
        """Many places all over it, and a tree to find those near a point."""
        from mathutils.kdtree import KDTree

        spots = self.spots(many)
        tree = KDTree(len(spots.points))
        for i, point in enumerate(spots.points.tolist()):
            tree.insert(point, i)
        tree.balance()
        return tree, spots

    @once
    def slots(self):
        """What every piece a game draws is made of. A game file is asked itself, because Blender joins pieces that are made of the same, and splits a material that is used with
        paint on the mesh and without."""
        return [piece.get("material") for piece in self.raw.placed()] if self.gltf else measure.surfaces(self.subject.parts)[0]

    @once
    def images(self):
        """The pictures its surface wears, as Blender has them, with those for its shade, which Blender itself has no use for."""
        from .paint import hollows_of

        shade = {image for material in self.materials if (into := hollows_of(material)) for image in measure.image_maps(material.node_tree, into)}
        return sorted(measure.surfaces(self.subject.parts)[1] | shade, key=lambda image: image.name)

    @once
    def materials(self):
        """Everything its surface is made of, as Blender has it, and None for whatever has no material."""
        return list(dict.fromkeys(material for part in self.parts for material in part.materials))

    @once
    def material(self):
        """Which of its materials each triangle is made of."""
        number = {material: i for i, material in enumerate(self.materials)}
        return np.concatenate([np.array([number[material] for material in part.materials])[part.paint] for part in self.parts])

    @once
    def of(self):
        """The part each triangle belongs to."""
        return np.repeat(np.arange(len(self.parts)), [len(part.corners) for part in self.parts])

    @once
    def at(self):
        """The corners of every triangle in metres, (triangles, 3, 3), one part after the other."""
        self.at_most(ROUGHLY)
        return np.concatenate([part.points[part.corners] for part in self.parts])

    @once
    def ink(self):
        """Which triangles are a cartoon's ink outline, by measure.Surface.ink. Nobody draws one around a sculpt of millions."""
        found = np.zeros(len(self.at), bool)
        if len(self.at) <= CLOSELY:
            found[self.surface.kept] = self.surface.ink
        return found

    @once
    def wide(self):
        """The area of every triangle, in square metres. An ink outline has none, since all one sees of it is a line around the rest."""
        area = np.concatenate([np.linalg.norm(np.cross(some[:, 1] - some[:, 0], some[:, 2] - some[:, 0]), axis=1) / 2 for some in np.array_split(self.at, len(self.at) // HANDFUL + 1)])
        return np.where(self.ink, 0, area)

    @once
    def solid_ones(self):
        """What light and eyes run into, as the three corners of each triangle in surface.points: all of it but for an ink outline."""
        return self.surface.corners[~self.surface.ink]

    @once
    def tree(self):
        """A search tree over solid_ones."""
        from mathutils.bvhtree import BVHTree

        s = self.surface
        return BVHTree.FromPolygons(s.points.tolist(), self.solid_ones.tolist(), all_triangles=True) if s.ink.any() else s.tree

    def facing(self, triangles):
        """The way some triangles face."""
        a, b, c = self.at[triangles].transpose(1, 0, 2)
        across = np.cross(b - a, c - a)
        return across / np.maximum(np.linalg.norm(across, axis=1), 1e-30)[:, None]

    @once
    def closed(self):
        """Which triangles belong to a shell without any way in."""
        found = np.zeros(len(self.at), bool)
        found[self.surface.kept] = ~self.surface.is_open[self.surface.shell]
        return found

    @once
    def subject_points(self):
        """Every point of all its parts at rest, one part after the other."""
        return np.concatenate([part.points for part in self.subject.parts])

    @once
    def subject_corners(self):
        """The three of those every triangle has."""
        start = np.cumsum([0] + [len(part.points) for part in self.subject.parts])
        return np.concatenate([part.corners + first for part, first in zip(self.subject.parts, start)])

    @once
    def lasts(self):
        """How long each of its clips is, in seconds."""
        return {name: float(np.subtract(*self.clips.span(name)[::-1])) / measure.fps() for name in self.clips.entries}

    def each_clip(self):
        """The name of every clip, one after the other, for as long as there is time. Whatever was played, it stands at rest again afterwards."""
        if not self.clips.entries:
            raise Nothing("it has no movements")
        self.at_most(MOVING)
        try:
            for name in self.clips.entries:
                if time.monotonic() > self.until:
                    raise Unsure(f"going through its {len(self.clips.entries)} movements takes longer than it was given. Give it more with --within")
                yield name
        finally:
            self.clips.reset()

    @once
    def motions(self):
        """What measure.Motion finds in each clip."""
        return {name: measure.Motion(self.subject, name) for name in self.each_clip()}

    @once
    def followed(self):
        """Many of its points through every clip, moment by moment."""
        from .movement import Followed

        return {name: Followed(self, name) for name in self.each_clip()}

    @once
    def footing(self):
        """What measure.footing finds in every clip in which something stands on the ground."""
        found = {}
        for name in self.each_clip():
            try:
                found[name] = measure.footing(self.subject, self.motions[name])
            except measure.Problem:  # nothing stays on the ground there, or faces come and go
                continue
        if not found:
            raise Nothing("nothing on it stays on the ground")
        return found

    def poses(self, name):
        """All its points at the moments measure.moments() picks from a clip, one after the other, as subject_points has them."""
        motion = self.motions[name]
        if motion.changed:
            raise Unsure(f"{name} gains or loses faces as it goes")
        self.clips.play(name)
        for frame in motion.moments:
            self.clips.seek(float(frame))
            yield np.concatenate([part.points for part in measure.collect()])

    def spots(self, many=4000, only=None):
        """The same places every time. only: which triangles to look at."""
        weight = self.wide if only is None else self.wide * only
        if not weight.sum() > 0:
            raise Nothing("no surface of that kind")
        rng = np.random.default_rng(0)
        # One place in each equal share of the surface, which leaves no part out and is far steadier than drawing lots.
        ends = np.cumsum(weight)
        triangle = np.searchsorted(ends, (np.arange(many) + rng.random(many)) / many * ends[-1]).clip(0, len(weight) - 1)
        a, b = rng.random((2, many))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        share = np.stack([1 - a - b, a, b], 1)
        return Spots(triangle, share, np.einsum("ij,ijk->ik", share, self.at[triangle]), self.facing(triangle))

    @once
    def paint(self):
        from .paint import Paint

        return Paint(self)

    @once
    def layout(self):
        """Where its triangles lie on their pictures, which picture each wears, and those pictures: see Paint.layout."""
        return self.paint.layout()

    def on_pictures(self):
        """Each picture with the triangles laid on it and where they lie."""
        lies, which, images = self.layout
        good = np.isfinite(lies).all((1, 2))
        for image, mine in measure.by_slot(images, which):
            mine = mine[good[mine]]
            if len(mine):
                yield image, mine, lies[mine]

    @once
    def sheets(self):
        """How it covers each of its colour pictures, but for those that are laid over it again and again."""
        from .paint import covered

        if not self.layout[2]:
            raise Nothing("it wears no pictures, only plain colours")
        found = []
        for image, mine, lies in self.on_pictures():
            if np.ptp(lies.reshape(-1, 2), axis=0).max() <= 1.001:
                found.append(covered(image, lies, self.patches[mine]))
        if not found:
            raise Nothing("its pictures repeat, so there's no sheet to fill")
        return found

    @once
    def all_over(self):
        """Many places all over it."""
        return self.spots(20000)

    @once
    def seen(self):
        """What it shows at all_over."""
        return self.paint.at(self.all_over)

    @once
    def whole(self):
        """Which of those places are really there, and not cut away as around a leaf on a card."""
        return self.seen.there > 0.02

    @once
    def colours_of_it(self):
        """The colour of many places on it, as amounts of light, each standing for as much of the surface as any other. What's cut away has none."""
        known = np.isfinite(self.seen.colour).all(1)
        if known.mean() < 0.5:
            raise Unsure("most of its colour is made by nodes in Blender, which can't be read")
        return self.seen.colour[known & self.whole]

    @once
    def meets(self):
        """Every edge two faces share, an everywhere.Meets."""
        from .everywhere import meets

        return meets(self)

    @once
    def pulls(self):
        """The bones that pull on every point of it, as subject_points has them: their names, and for each point which four pull the hardest and how hard, (points, 4) both, of
        one whole. 0 is none."""
        if not self.bones:
            raise Nothing("it has no skeleton")
        self.at_most(CLOSELY)
        names, which, weight = [], np.zeros((len(self.subject_points), 4), np.int32), np.zeros((len(self.subject_points), 4))
        start = 0
        for part in self.parts:
            ob = part.owner
            rig = next((mod.object for mod in ob.modifiers if mod.type == "ARMATURE" and mod.object), None) if ob.type == "MESH" else None
            if rig and len(ob.data.vertices) == len(part.points):
                bones = {group.index: group.name for group in ob.vertex_groups if group.name in rig.data.bones}
                number = {}
                for index, name in bones.items():
                    if name not in names:
                        names.append(name)
                    number[index] = names.index(name)
                for i, vertex in enumerate(ob.data.vertices, start):
                    held = sorted(((link.weight, number[link.group]) for link in vertex.groups if link.group in number and link.weight > 0), reverse=True)[:4]
                    whole = sum(pull for pull, _ in held)
                    for k, (pull, bone) in enumerate(held):
                        which[i, k], weight[i, k] = bone, pull / whole
            start += len(part.points)
        if not weight.any():
            raise Nothing("its parts are carried whole, and nothing bends")
        return names, which, weight

    def lit(self, spots):
        """The way light takes it to face at some of its places, normal maps included, (places, 3). spots: Spots or Corners."""
        t, unit = spots.triangle, lambda ways: ways / np.maximum(np.linalg.norm(ways, axis=1), 1e-30)[:, None]
        way = unit(np.einsum("ij,ijk->ik", spots.share, np.concatenate([part.shading for part in self.close])[t]))
        tips, lies = self.paint.relief(spots), self.paint.corners("sheets", "")[t]
        a, b, u, v = self.at[t, 1] - self.at[t, 0], self.at[t, 2] - self.at[t, 0], lies[:, 1] - lies[:, 0], lies[:, 2] - lies[:, 0]
        whole = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        worn = np.flatnonzero(np.isfinite(tips).all(1) & (np.abs(np.nan_to_num(whole)) > 1e-20))
        a, b, u, v, whole, up, tips = a[worn], b[worn], u[worn], v[worn], whole[worn, None], way[worn], tips[worn]
        along, upward = (a * v[:, 1:] - b * u[:, 1:]) / whole, (b * u[:, :1] - a * v[:, :1]) / whole  # where the picture runs on the surface
        x = unit(along - up * np.einsum("ij,ij->i", along, up)[:, None])
        y = np.cross(up, x)
        y *= np.sign(np.einsum("ij,ij->i", y, upward))[:, None]
        way[worn] = unit(x * tips[:, :1] + y * tips[:, 1:2] + up * tips[:, 2:])
        return way

    @once
    def open_sky(self):
        """Places all over it, and how much of what's around it each one sees, from 0 to 1: the share of rays that get away, more of them straight out than sideways, as light counts."""
        spots, tree, rng = self.spots(1500), self.tree, np.random.default_rng(0)
        turn, out = rng.uniform(0, 2 * np.pi, (len(spots.points), 48)), rng.random((len(spots.points), 48))
        x, y, z = np.sqrt(out) * np.cos(turn), np.sqrt(out) * np.sin(turn), np.sqrt(1 - out)
        side = np.cross(spots.facing, np.where(np.abs(spots.facing[:, :1]) < 0.6, [[1.0, 0, 0]], [[0, 1.0, 0]]))
        side /= np.linalg.norm(side, axis=1)[:, None]
        ways = side[:, None] * x[..., None] + np.cross(spots.facing, side)[:, None] * y[..., None] + spots.facing[:, None] * z[..., None]
        starts = (spots.points + spots.facing * self.size * 1e-5).tolist()
        return spots, np.array([np.mean([tree.ray_cast(start, way)[0] is None for way in some]) for start, some in zip(starts, ways.tolist())])

    @once
    def patches(self):
        """A number for the patch of its layout each triangle lies in: triangles that share a corner, in space and on the picture."""
        lies = np.round(np.nan_to_num(self.layout[0], nan=-9.0) * 1e5).astype(np.int64)
        spot = np.arange(len(self.at) * 3).reshape(-1, 3) + len(self.surface.points)
        spot[self.surface.kept] = self.surface.corners
        rows = np.concatenate([spot[..., None], lies], 2).reshape(-1, 3)
        order = np.lexsort(rows.T)
        new = np.r_[True, (rows[order][1:] != rows[order][:-1]).any(1)]
        number = np.empty(len(rows), np.int64)
        number[order] = np.cumsum(new) - 1
        number = number.reshape(-1, 3)
        return measure.connected(int(new.sum()), number[:, [0, 1]], number[:, [1, 2]])[number[:, 0]]

    def eye(self, round_, up, dots=512):
        """It seen from one side, filling the picture. Kept, since many facts look from the same few sides."""
        side = round_, up, dots
        if side not in self.eyes:
            self.eyes[side] = Eye(self.at, round_, up, (self.low + self.high) / 2, self.size / 2 * 1.02, dots)
        return self.eyes[side]

    def solid(self, round_, up):
        """How thick it is behind every dot from one side, in metres, and how near the eye the middle of that is."""
        if (round_, up) not in self.solids:
            self.solids[round_, up] = self.eye(round_, up, 256).solid()
        return self.solids[round_, up]

    def filled(self, round_, up):
        """The space it fills, going by the lines from one side."""
        return float(self.solid(round_, up)[0].sum()) * self.eye(round_, up, 256).step ** 2

    def outline(self, round_, up, dots=512):
        """What it covers from one side, as rows of dots from the top down."""
        side = round_, up, dots
        if side not in self.outlines:
            self.outlines[side] = self.eye(*side).covered()
        return self.outlines[side]

    def spread_out(self, round_, up=0, dots=256):
        """What it covers from the front, the left or above when it's pulled to fill the whole picture, as rows of dots from the top down. That way something thin is told as finely as
        something wide."""
        side = "spread out", round_, up, dots
        if side not in self.outlines:
            extent = np.maximum(self.high - self.low, 1e-6 * self.size)
            self.outlines[side] = Eye(self.at, round_, up, (self.low + self.high) / 2, 0.5, dots, 1 / extent).covered()
        return self.outlines[side]

    @once
    def hull(self):
        """A skin stretched around it: its points, and the way each of its sides faces."""
        points = self.surface.points[np.unique(self.surface.corners)]
        if len(points) > 5000:  # whatever lies inside a skin around the outermost few can't be on it
            outer, way = _skin(outermost(points), self.size)
            reach = (outer @ way.T).max(0)
            points = np.concatenate([some[(some @ way.T > reach - 1e-7 * self.size).any(1)] for some in np.array_split(points, len(points) // 50_000 + 1)])
        return _skin(points, self.size)

    def where(self, triangle):
        """Which part a triangle is on and where that is, to send a camera to."""
        return f"{self.parts[self.of[triangle]].name} near {measure.spot(self.at[triangle].mean(0))}"

    def graded(self, name, value):
        """How heavy one of its numbers is, and the word for that."""
        if name not in limits.JUDGED:
            return None, ""
        try:
            role = self.role
        except Exception:  # Blender can't open it, so nobody can tell what it's for. The number itself is as good as ever
            return None, ""
        return limits.grade(name, value, self.target, role)

    def length(self, metres):
        return measure.length(metres, self.imperial)
