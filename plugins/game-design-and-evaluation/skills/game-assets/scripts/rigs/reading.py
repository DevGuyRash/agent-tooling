"""What a model is like, as far as looking at it goes: how large it is, where its surface lies, what that is made of, where its face is and
what else on it is worth a picture of its own.

read() runs in Blender and changes nothing there. What it finds is plain numbers in metres, so that what to do about them can be decided,
tested and kept without Blender.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field, fields, replace
from functools import cached_property
import math
import re
from typing import NamedTuple

import numpy as np

from ties import even, highest

from .colours import LUMA

MANY = 40_000  # points spread over a model's surface. More of them change no choice, only the time it takes
FEW = 15_000  # and as many of those are followed through its movements
SPOT = 0.115  # how far a part worth a picture of its own reaches, as a share of the model's size
SOLID = {"MESH", "CURVE", "SURFACE", "FONT", "META", "CURVES"}  # the last one is hair
FRONT = np.array([0.0, -1.0, 0.0])

# Words in the names of bones, objects and materials that tell where somebody's face is. Eyes tell best.
EYES = {"eye", "eyes", "eyeball", "eyeballs", "pupil", "pupils", "iris", "irises", "cornea"}
FACE = {"face", "mask", "visor", "snout", "muzzle", "beak", "nose", "mouth"}
HEAD = {"head", "skull", "helmet"}
# On a bone these belong to a head. On a thing they may be anything.
CROWN = {"crown", "brow", "forehead", "jaw", "chin", "cheek", "hair", "ear", "ears", "horn", "horns", "antlers"}
UNHELD = "neutral_bone"  # what glTF files hang everything on that no bone moves


class Spot(NamedTuple):
    """A part of a model worth a picture of its own."""

    name: str
    at: np.ndarray  # its middle
    reach: float  # how far it goes from there
    toward: np.ndarray  # the way it faces, one metre long


@dataclass
class Box:
    """As much of a model as light needs to know that is always the same: where it stands and how large it is."""

    low: np.ndarray
    high: np.ndarray
    objects: list = field(default_factory=list, repr=False)

    @property
    def middle(self):
        return (self.low + self.high) / 2

    @property
    def tall(self):
        return float(self.high[2] - self.low[2])

    @property
    def size(self):
        """From one corner to the other."""
        return float(np.linalg.norm(self.high - self.low))


@dataclass
class Closer:
    """What a closer look at a surface tells. One entry for each of a model's points, but for the lists of names."""

    apart: np.ndarray  # about how many metres there are from it to the next one
    piece: np.ndarray  # the number of the piece of surface it's on. What isn't joined to it is another
    thick: np.ndarray  # metres straight through to the other side, 0 for a sheet that has none
    stuff: np.ndarray  # what it's made of, as its place among stuffs
    thing: np.ndarray  # the object it belongs to, as its place among things
    bone: np.ndarray  # the bone that carries most of it, as its place among bones, or -1
    rims: np.ndarray  # spots along the edges it's open at, wherever those are
    seams: np.ndarray  # and along those where the picture on it starts anew
    stuffs: "list[str]"
    things: "list[str]"
    bones: "list[str]"


class Move(NamedTuple):
    """What one of a model's movements does to some of its points, at so many moments, evenly spread from its beginning to its end."""

    name: str
    seconds: float
    closes: bool  # whether it ends about where it began
    spots: np.ndarray  # where each point is at each moment
    facing: np.ndarray  # which way the surface faces there
    stretched: np.ndarray  # and how much that's stretched or squeezed: 0 where it's as it was, 1 where a side of its triangle is twice or half as long
    tips: "list[np.ndarray]"  # the outermost of all of it at each moment


class Grip(NamedTuple):
    """How to find points again on a surface that has moved."""

    item: np.ndarray  # which of all that shows each is on,
    corners: np.ndarray  # between which three of its corners,
    shares: np.ndarray  # how near to each,
    sides: np.ndarray  # and how long the three sides between those were


@dataclass
class Model:
    """What read() found. The first lists have one entry for each point spread over the surface."""

    name: str
    points: np.ndarray  # metres
    normals: np.ndarray  # the way the surface faces there, one metre long
    colours: np.ndarray  # amounts of light it gives back, as a renderer mixes them
    area: np.ndarray  # how much of the surface each point stands for, as a share of all of it
    metal: np.ndarray  # 0 to 1, like the four that follow
    rough: np.ndarray
    clear: np.ndarray  # how much shines through
    glow: np.ndarray  # light of its own, 1 is as bright as white paper in good light
    single: np.ndarray  # whether it shows only from the side it faces, as an ink outline does
    worth: np.ndarray  # how much there is to see around it: edges, colours, fine work, light
    tips: np.ndarray  # its outermost points, to frame it by. Where somebody stands in scenery of his own, only his
    scenery: bool = False  # whether there is more to it than what the tips hold, which then is the ground it stands on
    face: "Spot | None" = None
    spots: "list[Spot]" = field(default_factory=list)  # other parts with much to see
    drawn: float = 0.0  # share of it whose colours stay the same in any light, as in a cartoon
    boned: bool = False  # whether bones carry any of it
    several: bool = False  # whether it's more than one model
    objects: list = field(default_factory=list, repr=False)  # the Blender objects it is made of. They stay behind when it's kept in a file
    closer: "Closer | None" = None
    # What films need besides, where somebody asked for that.
    few: "np.ndarray | None" = None  # the numbers of the points that its movements tell of
    moves: "list[Move] | None" = None
    each: "list[Model]" = field(default_factory=list, repr=False)  # where several were put together, those

    @property
    def low(self):
        return self.tips.min(0)

    @property
    def high(self):
        return self.tips.max(0)

    @property
    def middle(self):
        return (self.low + self.high) / 2

    @property
    def tall(self):
        return float(self.high[2] - self.low[2])

    @property
    def size(self):
        """From one corner of the box around it to the other."""
        return max(float(np.linalg.norm(self.high - self.low)), 1e-6)

    def share(self, kind):
        """How much of the surface is metal, clear and so on, from 0 to 1."""
        return float(getattr(self, kind) @ self.area)

    @property
    def light(self):
        """How bright its colours are on the whole, from black at 0 to white at 1."""
        return float(np.clip(self.colours @ LUMA, 0, 1) @ self.area)

    @cached_property
    def flat(self):
        """Whether all that's round a point on the same piece is flat, as it is on a wall or a card."""
        cell, _ = _cells(self.points, self.size / 28)
        many, of = np.unique(cell * (self.closer.piece.max() + 1) + self.closer.piece, return_inverse=True)
        count = np.bincount(of, minlength=len(many))
        return bends(self.normals, lambda values: np.bincount(of, values, len(many)) / count)[of] < 1e-3

    def near(self, spot, points=slice(None)):
        """Which of its points belong to a spot."""
        return np.linalg.norm(self.points[points] - spot.at, axis=1) < spot.reach

    def some(self, points, alone=False):
        """The same model with only these of its points, by their numbers. alone: whether they are all there is to look at."""
        chosen, rest = np.asarray(points), ("tips", "rims", "seams", "few")
        only = lambda one: {told.name: value[chosen] for told in fields(one) if told.name not in rest and isinstance(value := getattr(one, told.name), np.ndarray)}
        area = self.area[chosen]
        more = dict(tips=outermost(self.points[chosen]), scenery=False) if alone else {}
        model = replace(self, **{**only(self), "area": area / area.sum(), "few": None, "moves": None, "each": [], **more})
        if self.closer:
            model.closer = replace(self.closer, **only(self.closer))
            if not alone:  # fewer points stand for more of the surface each
                many = np.bincount(self.closer.thing)
                model.closer.apart = model.closer.apart * np.sqrt(many / np.maximum(np.bincount(model.closer.thing, minlength=len(many)), 1))[model.closer.thing]
        return model

    def moved(self, by):
        """The same model that far from where it stood."""
        if np.abs(by).max() < 1e-9:
            return self
        spot = lambda one: one and one._replace(at=one.at + by)
        lines = self.closer and replace(self.closer, rims=self.closer.rims + by, seams=self.closer.seams + by)
        moves = self.moves and [move._replace(spots=move.spots + by.astype(np.float32), tips=[tips + by for tips in move.tips]) for move in self.moves]
        each = [one.moved(by) for one in self.each]
        return replace(self, points=self.points + by, tips=self.tips + by, face=spot(self.face), spots=[spot(one) for one in self.spots], closer=lines, moves=moves, each=each)

    @property
    def foot(self):
        """The middle of the floor it stands on."""
        return np.array([*self.middle[:2], self.low[2]])


def read(objects=None, name="", films=False):
    """What these objects are like together, as they stand now. Everything that shows in the scene, unless told which.
    films: whether to read what a film has to know as well: what there is to see from close by, and what their movements do to them. They're read then as
    their calmest movement begins, since that's how a film opens."""
    if not films:
        return _read(objects, name)[0]
    import bpy

    from . import playing
    from .repertoire import Turn, rank

    scene, some, rate = bpy.context.scene, objects, bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    if some is None:
        some = list({item.object.original.name: item.object.original for item in _showing(bpy.context.evaluated_depsgraph_get(), None)}.values())
    has, now = playing.movements(some), scene.frame_current
    if not has:
        model, _ = _read(objects, name)
        model.moves = []
        return model
    calm, moves, held = min(has, key=rank), [], {}
    try:
        with playing.Playing(some, [Turn(calm.name, calm.seconds, stays=1.0, end=0.0)], 1, 2):
            scene.frame_set(1)
            model, grip = _read(objects, name)
        grip, points, normals = Grip(*(value[model.few] for value in grip)), model.points[model.few], model.normals[model.few]
        for one in has:
            many, whole = 25 if one.seconds < 5 else 49, max(1, round(one.seconds * rate))
            with playing.Playing(some, [Turn(one.name, one.seconds)], 1, whole):
                told = []
                for share in np.linspace(0, 1, many):  # at whole frames, since what is keyed on each of them can be anything in between
                    scene.frame_set(1 + round(share * whole))
                    told.append(_followed(objects, grip, points, normals, held))
            spots, facing, stretched, tips = zip(*told)
            moves.append(Move(*one, np.array(spots, np.float32), np.array(facing, np.float16), np.array(stretched, np.float16), list(tips)))
    finally:
        scene.frame_set(now)
    model.moves = moves
    return model


def _read(objects, name):
    """A Model without its movements, and a Grip on its points."""
    import bpy

    depsgraph = bpy.context.evaluated_depsgraph_get()
    # Evenly would leave a small part, such as an eye, without a point. So small parts get more than their share and each point counts for less.
    # How large each part is gets guessed from its box, because then one part after another can be read and let go. A master has thousands.
    whole = sum(_boxed(item) ** 0.6 for item in _showing(depsgraph, objects)) or 1.0
    own, taken, pictures, rng = {}, [], {}, np.random.default_rng(0)  # the same points every time
    names, pieces, lines, strands = {"stuffs": {}, "things": {}, "bones": {}}, 0, [], []
    for number, item in enumerate(_showing(depsgraph, objects)):
        if len(hair := _strands(item)):
            own[item.object.original.name] = item.object.original
            strands.append(outermost(hair))
        with _mesh(item) as (mesh, world):
            if mesh is not None:
                own[item.object.original.name] = item.object.original
                count = int(np.clip(MANY * _boxed(item) ** 0.6 / whole, 24, MANY))
                piece = _piece(item.object, mesh, world, pictures)
                taken.append(_spread(piece, count, rng))
                more, pieces, along = _closer(item, piece, taken[-1], world, number, names, pieces)
                taken[-1] |= more
                lines.append(along)
    if not taken:
        raise ValueError("there is no surface to look at in " + (name or "this scene"))
    tips = outermost(np.concatenate([part.pop("tips") for part in taken] + strands))
    whole = {key: np.concatenate([part[key] for part in taken]) for key in taken[0]}
    kept = whole.pop("solid") > 0.5  # what a leaf's picture cuts away is not there
    if kept.any():
        whole = {key: value[kept] for key, value in whole.items()}
    fine, named, held, drawn = (whole.pop(key) for key in ("fine", "named", "held", "drawn"))
    whole.pop("pick")
    grip = Grip(*(whole.pop(key) for key in Grip._fields))
    told = {key: whole.pop(key) for key in ("apart", "piece", "thick", "stuff", "thing", "bone")}
    rims, seams = (np.concatenate(some) for some in zip(*lines))
    closer = Closer(**told, rims=rims, seams=seams, **{key: list(name) for key, name in names.items()})
    whole["area"] /= whole["area"].sum()
    model = Model(name=name, worth=np.zeros(len(fine)), tips=tips, drawn=float(drawn @ whole["area"]), objects=list(own.values()), closer=closer, boned=bool(held.any()), **whole)
    model.few = np.arange(0, len(fine), max(1, -(-len(fine) // FEW)))
    model.worth = _worth(model, fine)
    if 0.002 < model.area[held].sum() < 0.8:
        actor = outermost(model.points[held])
        if np.linalg.norm(np.ptp(actor, axis=0)) < 0.6 * model.size:
            model.tips, model.scenery = actor, True
            model.worth = np.where(held, model.worth, 0.15 * model.worth)  # whoever stands there is what the picture is about
    model.face = _face(model, named)
    model.spots = _spots(model)
    return model, grip


def together(models, alike=False):
    """Several models as one, for a picture that shows them all. Each counts for as much as its size. alike: whether they're versions of one model instead, for
    a choice that suits all of them. Those are laid over each other, where the first one stands."""
    if len(models) == 1:
        return models[0]
    if alike:
        models = [model.moved(models[0].foot - model.foot) for model in models]
    share = np.array([model.size**2 for model in models]) / sum(model.size**2 for model in models)
    all_of = lambda name, of=models: np.concatenate([getattr(one, name) for one in of])
    begins = np.cumsum([0, *(len(model.points) for model in models)])
    closer = moves = None
    if all(model.closer for model in models):
        closer = _closers([model.closer for model in models])
    if all(model.moves is not None for model in models):
        moves = [_as_one(name, models) for name in dict.fromkeys(move.name for model in models for move in model.moves)]
    return Model(
        name=", ".join(filter(None, (model.name for model in models))),
        area=np.concatenate([model.area * part for model, part in zip(models, share)]),
        scenery=any(model.scenery for model in models),
        boned=any(model.boned for model in models),
        several=not alike,
        face=next((model.face for model in models if model.face), None) if alike else None,
        spots=models[0].spots if alike else [],
        drawn=float(sum(model.drawn * part for model, part in zip(models, share))),
        objects=[ob for model in models for ob in model.objects],
        closer=closer,
        few=np.concatenate([model.few + begin for model, begin in zip(models, begins)]),
        moves=moves,
        each=list(models),
        **{name: all_of(name) for name in ("points", "normals", "colours", "metal", "rough", "clear", "glow", "single", "worth", "tips")},
    )


def _closers(closers):
    """What a closer look told of several models, as one."""
    whole = {told.name: np.concatenate([getattr(one, told.name) for one in closers]) for told in fields(Closer) if isinstance(getattr(closers[0], told.name), np.ndarray)}
    many = [len(one.apart) for one in closers]
    whole["piece"] = whole["piece"] + np.repeat(np.cumsum([0, *(int(one.piece.max()) + 1 for one in closers[:-1])]), many)
    for name, names in (("stuff", "stuffs"), ("thing", "things"), ("bone", "bones")):
        begins = np.repeat(np.cumsum([0, *(len(getattr(one, names)) for one in closers[:-1])]), many)
        whole[name] = np.where(whole[name] < 0, -1, whole[name] + begins)
    return Closer(**whole, **{names: [name for one in closers for name in getattr(one, names)] for names in ("stuffs", "things", "bones")})


def _as_one(name, models):
    """One movement of several models. Whoever hasn't got it stands still meanwhile, and one that takes longer goes a little faster."""
    own = [next((move for move in model.moves if move.name == name), None) for model in models]
    first = next(move for move in own if move)
    many = max(len(move.spots) for move in own if move)

    def rows(move, model):
        if move is None:
            points = model.points[model.few]
            return np.repeat(points[None], many, 0), np.repeat(model.normals[model.few][None], many, 0), np.zeros((many, len(points))), [model.tips] * many
        if len(move.spots) == many:
            return move.spots, move.facing, move.stretched, move.tips
        at = np.linspace(0, len(move.spots) - 1, many)
        low, share = np.floor(at).astype(int), at % 1
        after = np.minimum(low + 1, len(move.spots) - 1)
        mix = lambda values: values[low] * (1 - share.reshape(-1, *[1] * (values.ndim - 1))) + values[after] * share.reshape(-1, *[1] * (values.ndim - 1))
        return mix(move.spots), mix(move.facing), mix(move.stretched), [move.tips[int(round(i))] for i in at]

    spots, facing, stretched, tips = zip(*(rows(move, model) for move, model in zip(own, models)))
    whole = [np.concatenate(some, 1) for some in (spots, facing, stretched)]
    return Move(name, first.seconds, all(move.closes for move in own if move), *whole, [np.concatenate(some) for some in zip(*tips)])


def _followed(objects, grip, points, normals, held):
    """Where points of a surface are at this moment, which way it faces there, how much it's stretched, and the outermost of all of it. What can't be found any
    more stays where it was. held: which corners of each thing tell how far it reaches, found once: those that stood out at first, and some of all the others."""
    import bpy

    points, facing, stretched, tips = points.copy(), normals.copy(), np.zeros(len(points)), []
    for number, item in enumerate(_showing(bpy.context.evaluated_depsgraph_get(), objects)):
        with _mesh(item) as (mesh, world):
            if mesh is None:
                continue
            corners, mine = _points(mesh, world), np.flatnonzero(grip.item == number)
            if number not in held:
                held[number] = np.unique(np.append(farthest(corners, 240), np.arange(0, len(corners), max(1, len(corners) // 4000))))
            tips.append(corners[held[number][held[number] < len(corners)]])
            if len(mine) and grip.corners[mine].max() < len(corners):
                corners = corners[grip.corners[mine]]
                points[mine] = np.einsum("ij,ijk->ik", grip.shares[mine], corners)
                cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
                long = np.linalg.norm(cross, axis=1)
                facing[mine] = np.where(long[:, None] > 0, cross / np.maximum(long, 1e-30)[:, None], facing[mine])
                was, now = np.maximum(grip.sides[mine], 1e-9), np.maximum(_sides(corners), 1e-9)
                stretched[mine] = np.abs(np.log2(now / was)).max(1)
    return points, facing, stretched, outermost(np.concatenate(tips)) if tips else points[:1]


def corners(objects):
    """The lowest and the highest corner of these objects as they stand now."""
    import bpy

    found = []
    for item in _showing(bpy.context.evaluated_depsgraph_get(), objects):
        with _mesh(item) as (mesh, world):
            if mesh is not None:
                points = _points(mesh, world)
                found += [points.min(0), points.max(0)]
    return np.min(found, 0), np.max(found, 0)


def inside_out(objects):
    """The one-sided materials among those of these objects that lie on a shell whose surface faces inward, as an ink outline does."""
    import bpy

    found = {}
    for item in _showing(bpy.context.evaluated_depsgraph_get(), objects):
        slots = [slot.material.original if slot.material else None for slot in item.object.material_slots]
        if any(material and material.use_backface_culling for material in slots):
            with _mesh(item) as (mesh, world):
                if mesh is not None:
                    points = _points(mesh, world)
                    a, b, c = (points[corners] - points.mean(0) for corners in _array(mesh.loop_triangles, "vertices", 3, np.int32).T)
                    holds = np.einsum("ij,ij->i", a, np.cross(b, c)) * np.sign(np.linalg.det(world[:3, :3]))  # six times the room under each triangle
                    slot = np.clip(_array(mesh.loop_triangles, "material_index", 1, np.int32), 0, len(slots) - 1)
                    for i, much in enumerate(np.bincount(slot, holds, len(slots))):
                        found[slots[i]] = found.get(slots[i], 0) + much
    return {material for material, much in found.items() if material and material.use_backface_culling and much < 0}


def outermost(points, ways=240):
    """The points that stick out farthest in so many directions. A frame that holds these holds them all."""
    return np.asarray(points if len(points) <= ways else points[np.unique(farthest(points, ways))], float)


def farthest(points, ways, strip=8192):
    """Which point sticks out farthest in each of so many directions, by its number. A strip of them at a time, since a master can have millions, and of a size that stays close to the processor, which is
    several times as fast."""
    toward, each, large = around(ways), np.arange(ways), float(np.abs(points).max(initial=0)) * 2
    best, far = np.zeros(ways, int), np.full(ways, -np.inf)
    for start in range(0, len(points), strip):
        reach = even(toward @ points[start : start + strip].T, large)
        at = reach.argmax(1)
        reach = reach[each, at]
        best, far = np.where(reach > far, at + start, best), np.maximum(far, reach)
    return best


def around(ways):
    """So many directions, spread evenly over all there are."""
    i = np.arange(ways) + 0.5
    up, round_ = 1 - 2 * i / ways, np.pi * (1 + 5**0.5) * i
    flat = np.sqrt(1 - up * up)
    return np.stack([flat * np.cos(round_), flat * np.sin(round_), up], 1)


# --- the surface ------------------------------------------------------------------------------------------------------------------------


def _showing(depsgraph, objects):
    """Everything with a surface that would show, and copies of it too. What says that it's part of a stage only counts where it's asked for."""
    chosen = None if objects is None else {ob.name for ob in objects}
    for item in depsgraph.object_instances:
        ob = item.object
        owner = item.parent.original if item.is_instance and item.parent else ob.original
        if ob.type not in SOLID or not item.show_self or ob.original.hide_render or owner.hide_render:
            continue
        if not owner.get("stage") if chosen is None else chosen & {owner.name, ob.original.name}:
            yield item


def _boxed(item):
    """About how much surface something has, from the box around it."""
    corners = np.array(item.object.bound_box) @ np.array(item.matrix_world)[:3, :3].T
    x, y, z = np.ptp(corners, axis=0)
    return x * y + y * z + z * x


@contextmanager
def _mesh(item):
    """The triangles of something that shows and where it stands, for as long as they're needed, or nothing where it has none."""
    try:
        mesh = item.object.to_mesh()
    except RuntimeError:  # hair has no surface to read. It's lit, and its picture leaves room for it
        mesh = None
    try:
        if mesh is not None:
            mesh.calc_loop_triangles()
        yield (mesh, np.array(item.matrix_world, dtype=float)) if mesh is not None and len(mesh.loop_triangles) else (None, None)
    finally:
        item.object.to_mesh_clear()


def _strands(item):
    """Where the points of hair are, or none for anything else."""
    data = item.object.data
    if item.object.type != "CURVES" or not len(data.points):
        return np.zeros((0, 3))
    world = np.array(item.matrix_world, dtype=float)
    return _array(data.position_data, "vector", 3).astype(float) @ world[:3, :3].T + world[:3, 3]


def _array(collection, name, wide, kind=np.float32):
    flat = np.empty(len(collection) * wide, kind)
    collection.foreach_get(name, flat)
    return flat.reshape(-1, wide) if wide > 1 else flat


def _points(mesh, world):
    return _array(mesh.vertices, "co", 3).astype(float) @ world[:3, :3].T + world[:3, 3]


def _piece(ob, mesh, world, pictures):
    """The triangles of one object in world space, what they're made of, and which of them belong to a head or hang on a bone."""
    points = _points(mesh, world)
    corners, loops = (_array(mesh.loop_triangles, name, 3, np.int32) for name in ("vertices", "loops"))
    if np.linalg.det(world[:3, :3]) < 0:
        corners, loops = corners[:, ::-1], loops[:, ::-1]  # a mirrored object turns its faces around
    slots = [slot.material.original if slot.material else None for slot in ob.material_slots] or [None]
    slot = np.clip(_array(mesh.loop_triangles, "material_index", 1, np.int32), 0, len(slots) - 1)
    layer = mesh.uv_layers.active
    a, b, c = (points[corners[:, i]] for i in range(3))
    cross = np.cross(b - a, c - a)
    named, held, bone, bones = _told_by_names(ob.original, mesh, slots, slot, corners)
    return dict(
        points=points,
        corners=corners,
        cross=cross,
        areas=np.linalg.norm(cross, axis=1) / 2 + 1e-15,
        slot=slot,
        coats=[_coat(material, pictures) for material in slots],
        uv=_array(layer.uv, "vector", 2)[loops] if layer else None,
        paint={colour.name: _array(colour.data, "color", 4)[corners if colour.domain == "POINT" else loops] for colour in mesh.color_attributes},
        first=mesh.color_attributes.active_color_name if len(mesh.color_attributes) else "",
        named=named,
        held=held,
        bone=bone,
        bones=bones,
        stuffs=[material.name if material else "" for material in slots],
        tips=outermost(points[np.unique(corners)]),
    )


def _tells(name, bone=False):
    """3 for an eye, 2 for a face, 1 for a head, 0 for anything else. 'LeftEye_01.R' is read as left, eye and r, and a headlight is no head."""
    words = {word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", name)}
    return 3 if words & EYES else 2 if words & FACE else 1 if words & (HEAD | CROWN if bone else HEAD) else 0


def _told_by_names(own, mesh, slots, slot, corners):
    """For every triangle, what the names of its object, its material and the bone that carries it tell, whether a bone carries it at all and which,
    as its place in the list of names that comes last."""
    named = np.maximum(max(_tells(own.name), _tells(own.data.name)), np.array([_tells(material.name) if material else 0 for material in slots])[slot])
    held, bone, groups = np.full(len(corners), own.parent_type == "BONE" and own.parent is not None), np.full(len(corners), -1), []
    if held.any():
        named, bone, groups = np.maximum(named, _tells(own.parent_bone, True)), np.zeros(len(corners), int), [own.parent_bone]
    if own.type == "MESH" and own.vertex_groups and any(mod.type == "ARMATURE" and mod.object for mod in own.modifiers):
        most = np.full(len(mesh.vertices), -1)  # the bone that carries most of each point
        for vertex in mesh.vertices:
            heaviest = 0.0
            for link in vertex.groups:
                if link.weight > heaviest:
                    heaviest, most[vertex.index] = link.weight, link.group
        groups = [group.name for group in own.vertex_groups]
        tells = np.array([*(_tells(group, True) for group in groups), 0])  # the last one is for points that no bone carries
        moves = np.array([*(name != UNHELD for name in groups), False])
        named, held, bone = np.maximum(named, tells[most][corners].min(1)), held | moves[most][corners].all(1), most[corners[:, 0]]
    return named, held, bone, groups


def _spread(piece, count, rng):
    """That many points over a surface, as many on each part as it's large, and all there is to know about it there."""
    areas = piece["areas"]
    steps = (np.arange(count) + rng.random(count)) / count  # one in each equal share, so that no part goes bare
    pick = np.minimum(np.searchsorted(np.cumsum(areas) / areas.sum(), steps), len(areas) - 1)
    u, v = rng.random((2, count))
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    share = np.stack([1 - u - v, u, v], 1)
    between = lambda corners: np.einsum("ij,ijk->ik", share, corners)
    out = dict(
        points=between(piece["points"][piece["corners"][pick]]),
        normals=piece["cross"][pick] / (2 * areas[pick, None]),
        area=np.full(count, areas.sum() / count),
        fine=np.sqrt(areas[pick]),
        named=piece["named"][pick],
        held=piece["held"][pick],
        tips=piece["tips"],
        pick=pick,
        shares=share.astype(np.float32),
    )
    uv = between(piece["uv"][pick]) if piece["uv"] is not None else np.zeros((count, 2))
    paint = {name: between(values[pick]) for name, values in piece["paint"].items()}
    paint[""] = paint.get(piece["first"], np.ones((count, 4)))
    slot = piece["slot"][pick]
    made = dict(colours=np.zeros((count, 3)), **{key: np.zeros(count) for key in ("metal", "rough", "clear", "glow", "single", "drawn", "solid")})
    # Group the samples once, in their original order within each material.
    order = np.argsort(slot, kind="stable")
    for here in np.split(order, np.flatnonzero(np.diff(slot[order])) + 1):
        i = slot[here[0]]
        for key, value in piece["coats"][i](uv[here], {name: values[here] for name, values in paint.items()}).items():
            made[key][here] = value
    made["single"] = made["single"] > 0.5
    return out | made


def _closer(item, piece, taken, world, number, names, pieces):
    """What Closer tells of the points taken from one object, how many pieces of surface there are by now, and its open edges and its seams. names: for
    each kind of name, the place it has among all of them, which grows as more come."""
    pick, corners = taken["pick"], piece["corners"]
    place = lambda kind, name: names[kind].setdefault(name, len(names[kind]))
    where = _places(piece["points"])
    whole = joined(int(where.max()) + 1, where[corners[:, [0, 1]]].T.reshape(-1), where[corners[:, [1, 2]]].T.reshape(-1))
    numbers = np.unique(whole[where[corners[:, 0]]], return_inverse=True)[1].reshape(-1)
    stuffs, bones = (np.array([*(place(kind, name) for name in piece[kind]), -1]) for kind in ("stuffs", "bones"))
    more = dict(
        apart=np.full(len(pick), math.sqrt(piece["areas"].sum() / len(pick))),
        piece=pieces + numbers[pick],
        thick=_through(item.object, world, taken["points"], taken["normals"]),
        stuff=stuffs[piece["slot"][pick]],
        thing=np.full(len(pick), place("things", item.object.original.name)),
        bone=bones[piece["bone"][pick]],
        item=np.full(len(pick), number),
        corners=corners[pick],
        sides=_sides(piece["points"][corners[pick]]),
    )
    return more, pieces + int(numbers.max()) + 1, _lines(piece["points"], corners, where, piece["uv"])


def _sides(corners):
    """How long the three sides of triangles are."""
    return np.linalg.norm(corners - np.roll(corners, 1, 1), axis=2).astype(np.float32)


def joined(many, a, b):
    """A number for each of so many things, the same for all that hang together. a, b: every two that do."""
    label = np.arange(many)
    while True:
        one, other = label[a], label[b]
        apart = one != other
        if not apart.any():
            return label
        a, b, one, other = a[apart], b[apart], one[apart], other[apart]
        np.minimum.at(label, np.maximum(one, other), np.minimum(one, other))
        while (label[label] != label).any():
            label = label[label]


def _places(points):
    """The number of the place each corner is in. A file for a game splits corners where the paint or the light changes, and those are still one place."""
    side = max(float(np.ptp(points, axis=0).max()), 1e-9) * 2e-6
    whole = np.round(points / side).astype(np.int64) @ np.array([73856093, 19349663, 83492791], np.int64)
    return np.unique(whole, return_inverse=True)[1].reshape(-1)


def _lines(points, corners, place, uv, many=1200):
    """So many spots along the open edges of a surface, which have a triangle on one side only, and along its seams, where the picture on it starts anew."""
    ways = [(0, 1), (1, 2), (2, 0)]
    a, b = (corners[:, [way[k] for way in ways]].T.reshape(-1) for k in (0, 1))
    turned = place[a] > place[b]
    low, high = np.where(turned, b, a), np.where(turned, a, b)
    key = place[low].astype(np.int64) * (int(place.max()) + 1) + place[high]
    order = np.argsort(key, kind="stable")
    key = key[order]
    begins = np.flatnonzero(np.append(True, key[1:] != key[:-1]))
    much = np.diff(np.append(begins, len(key)))
    lone = order[begins[much == 1]]
    pairs = begins[much == 2]
    one, other = order[pairs], order[pairs + 1]
    seams = one[:0]
    if uv is not None:
        ends = np.stack([uv[:, [way[k] for way in ways]].transpose(1, 0, 2).reshape(-1, 2) for k in (0, 1)], 1)  # of every edge, as (its beginning, its end)
        ends[turned] = ends[turned][:, ::-1]
        seams = one[np.abs(ends[one] - ends[other]).max((1, 2)) > 1e-4]

    def along(edges):
        long = np.cumsum(np.linalg.norm(points[high[edges]] - points[low[edges]], axis=1))
        if not len(edges) or long[-1] <= 0:
            return np.zeros((0, 3))
        at = (np.arange(many) + 0.5) / many * long[-1]
        pick = np.minimum(np.searchsorted(long, at), len(edges) - 1)
        share = np.clip((long[pick] - at) / np.maximum(np.diff(long, prepend=0)[pick], 1e-30), 0, 1)[:, None]
        return points[low[edges[pick]]] * share + points[high[edges[pick]]] * (1 - share)

    return along(lone), along(seams)


def _through(ob, world, points, normals):
    """How far it is from each point straight through to the other side. A sheet has no other side, and gives 0."""
    out, home = np.zeros(len(points)), np.linalg.inv(world)
    size = max(float(np.linalg.norm(np.ptp(points, axis=0))), 1e-9)
    start, way = (points - normals * size * 1e-5) @ home[:3, :3].T + home[:3, 3], -normals @ home[:3, :3].T
    long = np.maximum(np.linalg.norm(way, axis=1), 1e-12)  # of what is a metre outside
    for i, (at, ahead) in enumerate(zip(start.tolist(), (way / long[:, None]).tolist())):
        try:
            hit, there, facing, _ = ob.ray_cast(at, ahead)
        except RuntimeError:  # text and curves have no triangles of their own to look through
            return np.full(len(points), np.inf)
        if hit and facing.x * ahead[0] + facing.y * ahead[1] + facing.z * ahead[2] > 0:  # it goes out there, where a sheet would be met from outside
            out[i] = (there.x - at[0]) * ahead[0] + (there.y - at[1]) * ahead[1] + (there.z - at[2]) * ahead[2]
    return out / long


# --- what it's made of -------------------------------------------------------------------------------------------------------------------


def _picture(image, pictures, side=256):
    """A small copy of a picture as rows from the bottom up, in amounts of light, or None where the file isn't there."""
    if image.name_full not in pictures:
        small = None
        if image.size[0] and image.size[1]:
            import bpy

            copy = image.copy()
            copy.scale(min(side, copy.size[0]), min(side, copy.size[1]))
            small = np.empty(copy.size[0] * copy.size[1] * 4, np.float32)
            copy.pixels.foreach_get(small)
            small = small.reshape(copy.size[1], copy.size[0], 4)
            if image.colorspace_settings.name == "sRGB" and not image.is_float:
                small[..., :3] = np.where(small[..., :3] <= 0.04045, small[..., :3] / 12.92, ((small[..., :3] + 0.055) / 1.055) ** 2.4)
            bpy.data.images.remove(copy)
        pictures[image.name_full] = small
    return pictures[image.name_full]


MATHS = {"MULTIPLY": np.multiply, "ADD": np.add, "SUBTRACT": np.subtract, "GREATER_THAN": np.greater, "LESS_THAN": np.less, "MINIMUM": np.minimum, "MAXIMUM": np.maximum}


def _value(socket, uv, paint, pictures, depth=0):
    """What a socket of a material gives at these points, as four numbers each. Exact for the kinds of node that files for games are made of.
    What else there is, such as noise, counts as the middle of what it can give, which is near enough to light a model by."""
    n = len(uv)
    if not socket.is_linked or depth > 12:
        value = np.atleast_1d(np.array(getattr(socket, "default_value", 0.5), float))
        return np.broadcast_to(np.append(value[:3], 1.0) if len(value) >= 3 else np.repeat(value[0], 4), (n, 4))
    node, out = socket.links[0].from_node, socket.links[0].from_socket
    follow = lambda socket: _value(socket, uv, paint, pictures, depth + 1)
    alone = lambda values: np.repeat(np.asarray(values, float).reshape(-1, 1), 4, 1)
    if node.type == "TEX_IMAGE" and node.image and (picture := _picture(node.image, pictures)) is not None:
        high, wide = picture.shape[:2]
        at = picture[np.floor(uv[:, 1] % 1 * high).astype(int) % high, np.floor(uv[:, 0] % 1 * wide).astype(int) % wide]
        return alone(at[:, 3]) if out.name == "Alpha" else at
    if node.type in ("VERTEX_COLOR", "ATTRIBUTE"):
        colours = paint.get(node.layer_name if node.type == "VERTEX_COLOR" else node.attribute_name, paint[""])
        return alone(colours[:, 3]) if out.name == "Alpha" else colours
    if node.type in ("SEPARATE_COLOR", "SEPRGB"):
        return alone(follow(node.inputs[0])[:, "RGB".index(out.name[0])])
    if node.type == "MATH" and node.operation in MATHS:
        return MATHS[node.operation](follow(node.inputs[0]), follow(node.inputs[1])).astype(float)
    if node.type in ("MIX", "MIX_RGB"):
        t, a, b = map(follow, [socket for socket in node.inputs if socket.enabled][:3])
        return a * (1 - t[:, :1]) + (a * b if node.blend_type == "MULTIPLY" else b) * t[:, :1]
    if node.type == "VALTORGB":
        return np.broadcast_to(np.mean([node.color_ramp.evaluate(at) for at in (0.3, 0.4, 0.5, 0.6, 0.7)], 0), (n, 4))
    if node.type in ("RGB", "VALUE"):
        value = np.atleast_1d(np.array(out.default_value, float))
        return np.broadcast_to(value if len(value) == 4 else np.repeat(value[0], 4), (n, 4))
    colour = next((socket for socket in node.inputs if socket.type == "RGBA" and socket.enabled), None)  # something that only shifts a colour, for the most part
    return follow(colour) if colour is not None else np.full((n, 4), 0.5)


def shader_of(material):
    """The node that says what a surface is made of. Half of a mix may only be there to let something through."""
    out = material.node_tree and next((node for node in material.node_tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output), None)
    socket = out and out.inputs["Surface"]
    while socket and socket.is_linked:
        node = socket.links[0].from_node
        if node.type not in ("MIX_SHADER", "ADD_SHADER"):
            return node
        socket = next((half for half in node.inputs if half.type == "SHADER" and half.is_linked and half.links[0].from_node.type != "BSDF_TRANSPARENT"), None)
    return None


def _coat(material, pictures):
    """A function that tells what a material is like at some points."""
    shader = shader_of(material) if material else None
    kind = shader.type if shader else ""
    plain = dict(colours=material.diffuse_color[:3] if material else (0.8, 0.8, 0.8), metal=0.0, rough=0.6, clear=0.0, glow=0.0, drawn=0.0, solid=1.0, single=float(bool(material and material.use_backface_culling)))

    def told(uv, paint):
        at = lambda name: _value(shader.inputs[name], uv, paint, pictures)
        one = lambda name: at(name)[:, 0]
        if kind == "EMISSION":  # drawn, unless it's brighter than any paper, which makes it a lamp
            strong = one("Strength")
            return plain | dict(colours=np.clip(at("Color")[:, :3], 0, 1), drawn=1.0, glow=np.where(strong > 1.2, strong * (at("Color")[:, :3] @ LUMA), 0))
        if kind == "BSDF_PRINCIPLED":
            alpha, through = one("Alpha"), one("Transmission Weight")
            cut = shader.inputs["Alpha"].is_linked and shader.inputs["Alpha"].links[0].from_node.type == "MATH"  # a cut-out is there or it isn't
            return plain | dict(
                colours=np.clip(at("Base Color")[:, :3], 0, 1),
                metal=one("Metallic"),
                rough=one("Roughness"),
                clear=np.maximum(through, 0 if cut else np.where(alpha > 0.5, 1 - alpha, 0)),
                glow=at("Emission Color")[:, :3] @ LUMA * one("Emission Strength"),
                solid=np.where(through < 0.5, alpha, 1),
            )
        if kind in ("BSDF_GLASS", "BSDF_REFRACTION", "BSDF_TRANSPARENT"):
            return plain | dict(colours=np.clip(at("Color")[:, :3], 0, 1), clear=1.0, rough=0.0)
        if kind in ("BSDF_GLOSSY", "BSDF_METALLIC", "BSDF_ANISOTROPIC"):
            return plain | dict(colours=np.clip(at("Base Color" if kind == "BSDF_METALLIC" else "Color")[:, :3], 0, 1), metal=1.0, rough=one("Roughness"))
        if kind == "BSDF_DIFFUSE":
            return plain | dict(colours=np.clip(at("Color")[:, :3], 0, 1), rough=1.0)
        return plain

    return told


def colour_of(material, many=256):
    """The colour of a material on the whole, as amounts of light. Where nodes mix it, it's the middle of what they give."""
    uv = np.random.default_rng(0).random((many, 2))
    return np.broadcast_to(_coat(material, {})(uv, {"": np.ones((many, 4))})["colours"], (many, 3)).mean(0)


# --- what's worth looking at -------------------------------------------------------------------------------------------------------------


def _cells(points, side):
    """Which cube of a grid each point lies in: the number of the cube for every point, and where the cubes stand."""
    places = np.floor((points - points.min(0)) / side).astype(np.int64)
    span = places.max(0) + 3
    _, first, cell = np.unique((places[:, 0] * span[1] + places[:, 1]) * span[2] + places[:, 2], return_index=True, return_inverse=True)
    return cell.reshape(-1), places[first]


def _with_neighbours(places):
    """A function that averages values of cubes with those of the cubes next to them, so that what lies around a place counts and not only what's in it."""
    number = {tuple(place): i for i, place in enumerate(places.tolist())}
    steps = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)]
    a, b = np.array([(i, near) for (x, y, z), i in number.items() for dx, dy, dz in steps if (near := number.get((x + dx, y + dy, z + dz))) is not None]).T
    count = np.bincount(a, minlength=len(places))
    return lambda values: np.bincount(a, values[b], len(places)) / count


def ranked(values, area):
    """Values as the share of the surface that has less, so that one wild spot can't drown the rest. What's equal has equal ranks, in the middle of what they share."""
    _, group = np.unique(even(values), return_inverse=True)
    much = np.bincount(group.reshape(-1), area)
    return (np.cumsum(much) - much / 2)[group.reshape(-1)]


def bends(normals, mean):
    """How far the surface turns within each cube, 0 where it's flat. mean: averages values over the cubes. A wall has two faces that look opposite ways
    and is still flat, so this asks how well one line fits all of them, whichever way they point."""
    lines = np.stack([np.stack([mean(normals[:, i] * normals[:, j]) for i in range(3)], 1) for j in range(3)], 1)
    return 1 - np.linalg.eigvalsh(lines)[:, 2]


def _worth(model, fine):
    """How much there is to see around every point, from 0 to 1. Where the surface turns, where its colours change, where its maker spent
    small triangles and where it glows."""
    cell, places = _cells(model.points, model.size / 44)
    count, area = np.bincount(cell), np.bincount(cell, model.area)
    mean = lambda values: np.bincount(cell, values) / count
    turns = bends(model.normals, mean)
    seen = np.cbrt(model.colours)  # about as far apart as the eye sees them
    differs = np.sqrt(sum(np.maximum(mean(seen[:, i] ** 2) - mean(seen[:, i]) ** 2, 0) for i in range(3)))
    small = -np.log(np.maximum(mean(fine), model.size * 1e-6))
    smooth = _with_neighbours(places)
    turns, differs, small = (ranked(smooth(values), area) for values in (turns, differs, small))
    if np.ptp(np.log(fine)) < 0.05:  # every triangle the same size tells nothing about where its maker took care
        small = turns
    return np.clip(0.42 * turns + 0.33 * differs + 0.25 * small + 0.35 * np.clip(mean(model.glow), 0, 1), 0, 1)[cell]


def facing(normals, weight):
    """The way most of these face, or to the front where they face every way at once."""
    way = weight @ normals
    length = np.linalg.norm(way)
    return way / length if length > 1e-6 * weight.sum() else FRONT


def _level(toward):
    """A direction without its way up or down, or nothing where it has no other."""
    flat = toward * [1, 1, 0]
    length = np.linalg.norm(flat)
    return flat / length if length > 1e-9 else None


def _face(model, named):
    """Where somebody would look it in the eye. Its maker's names tell, or else a shape that stands on a neck."""
    head, eyes = named >= 1, named == 3
    if head.sum() <= 20 or model.area[head].sum() >= 0.6:
        return _on_a_neck(model)
    low, high = np.quantile(model.points[head], (0.02, 0.98), 0)
    middle, reach = (low + high) / 2, float(np.linalg.norm(high - low)) / 2
    ahead = (middle - model.middle) * [1, 1, 0]
    toward = _level(ahead) if np.linalg.norm(ahead) > 0.22 * model.size else FRONT  # an animal carries its head before it, a person above
    if eyes.sum() > 5 and model.area[eyes].sum() < 0.2:
        seen = model.points[eyes]
        gaze = _level(seen.mean(0) - middle)
        if gaze is not None and np.linalg.norm((seen.mean(0) - middle)[:2]) > 0.15 * reach:
            toward = gaze
        if not (head & ~eyes).any():  # only the eyes have a name, so the rest of the face lies around them
            middle, reach = seen.mean(0), max(float(np.linalg.norm(np.ptp(seen, axis=0))) * 1.5, 0.04 * model.size)
    return Spot("face", middle, reach, toward)


def _on_a_neck(model):
    """The head of an upright figure: what lies above the narrowest place in it, where that is as round as a head and has a face at its front."""
    p, tall = model.points, model.tall
    if tall < 0.9 * np.ptp(model.tips[:, :2], axis=0).max():
        return None
    level = (p[:, 2] - model.low[2]) / tall
    edges = np.linspace(0.15, 1, 86)  # slices, from the knees up
    across = np.zeros(85)
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        here = p[(level >= a) & (level < b), :2]
        if len(here) > 5:
            across[i] = np.sqrt(np.prod(np.ptp(np.quantile(here, (0.05, 0.95), 0), axis=0)))
    neck, narrowest = None, 0.12  # by how much narrower than both what's above it and what's below it
    for i in range(3, 79):
        above, below, left = across[i + 1 :].max(), across[max(0, i - 20) : i].max(), (1 - edges[i]) * tall
        narrow = 1 - across[i] / max(min(above, below), 1e-9)
        if across[i] > 0 and narrow > narrowest and 0.45 < above / left < 2.2 and left > 0.07 * tall:
            neck, narrowest = edges[i], narrow
    if neck is None or not _has_face(model, level >= neck):
        return None
    low, high = np.quantile(p[level >= neck], (0.02, 0.98), 0)
    return Spot("what looks like a face", (low + high) / 2, float((high - low).max()) * 0.55, FRONT)


def _has_face(model, head):
    """Whether this end of a figure is a head. A clock and a stove have sides that look straight ahead or aside, and a head is round. A handle and a finial
    look the same from the front and from the back. A head doesn't, and has more to see in front."""
    points, normals, area, worth, seen = (values[head] for values in (model.points, model.normals, model.area, model.worth, np.cbrt(model.colours)))
    if area[np.abs(normals).max(1) > 0.97].sum() > 0.24 * area.sum():
        return False

    def rich(way):
        weight = area * np.maximum(normals @ way, 0)
        weight = weight / max(weight.sum(), 1e-12)
        return np.array([weight @ worth, np.sqrt(np.maximum(weight @ seen**2 - (weight @ seen) ** 2, 0)).sum()])

    some = points[np.random.default_rng(1).choice(len(points), min(400, len(points)), replace=False)]
    turned = some * [1, -1, 1] + [0, 2 * np.median(points[:, 1]), 0]  # its back where its front is
    unlike = np.median([np.linalg.norm(points - point, axis=1).min() for point in turned]) / model.size
    ahead, back, side = rich(FRONT), rich(-FRONT), rich(np.array([1.0, 0, 0])) + rich(np.array([-1.0, 0, 0]))
    richer = ((ahead - back) / np.maximum(ahead + back, 1e-9)).sum()
    return unlike > 0.0075 and richer > 0.05 and ahead.sum() > 0.85 * side.sum() / 2


def _spots(model, most=8):
    """The places with the most to see besides its face, well apart from each other and no two alike, the richest first."""
    p, reach = model.points, SPOT * model.size
    cell, _ = _cells(p, reach / 2)
    area = np.bincount(cell, model.area)
    centers = np.stack([np.bincount(cell, p[:, i]) for i in range(3)], 1) / np.bincount(cell)[:, None]
    left, found = model.worth.copy(), []
    if model.face:
        left[np.linalg.norm(p - model.face.at, axis=1) < model.face.reach * 1.2] = 0
    for _ in range(most):
        total = np.bincount(cell, left * model.area)
        score = total / area * np.minimum(1, total / max(np.quantile(total, 0.9), 1e-12)) ** 0.5  # rich, and enough of it to fill a picture
        best = highest(score)
        near = np.linalg.norm(p - centers[best], axis=1) < reach
        if score[best] <= 0.25 or near.sum() < 12:
            break
        weight = model.area[near] * (0.2 + left[near])
        at = weight @ p[near] / weight.sum()
        found.append(Spot("", at, reach, facing(model.normals[near], weight)))
        left[np.linalg.norm(p - at, axis=1) < 2.1 * reach] = 0
        twin = at * [-1, 1, 1] + [2 * model.middle[0], 0, 0]  # the same on the other side of a model that's alike on both
        left[np.linalg.norm(p - twin, axis=1) < 1.5 * reach] *= 0.3
    return found
