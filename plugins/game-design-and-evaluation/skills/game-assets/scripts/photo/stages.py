"""What the pictures of the stages have to know of a model before a page can be laid out: how far its pieces reach when they're pulled apart, which pictures it wears, where its bones are,
where to look from close by. Runs inside Blender, where a part of a page names one of these functions in its reads. Each gets the opened model and gives back plain values, with all places
in metres from the middle of the floor it stands on."""
from itertools import accumulate
import math

import bpy
from mathutils import Vector
import numpy as np

import belongings
import facts
from facts import everywhere, limits, say
from facts.colour import kelvin
from facts.fact import Nothing, Unsure
from facts.model import Model
from facts.paint import pictures_of
import measure
import rigs
import ties
from rigs.reading import SPOT, Spot

from . import coats, drawing, solids
from .reading import outermost, rounded

SPREAD = 1200  # places all over a surface
FEW = 24  # moments of a movement that a path goes through


def known(opened):
    """The same model as the statistics library knows it, so that a picture and a number can't disagree. One for each model that's open."""
    if not hasattr(opened, "known"):
        opened.known = Model(opened.path, subject=opened.subject)
    return opened.known


def body(opened):
    """Places all over its surface, each standing for as much of it as any other, for whoever has to know where in its outline there's anything."""
    return (known(opened).spots(SPREAD).points - opened.foot).round(5).tolist()


def space(opened, cells):
    """The space it fills, at rest, in so many cells along its longest side. Kept for as long as it's open."""
    opened.spaces = getattr(opened, "spaces", {})
    if cells not in opened.spaces:
        surface = opened.subject.surface
        opened.spaces[cells] = solids.filled(surface.points - opened.foot, surface.corners[~surface.ink], cells)
    return opened.spaces[cells]


def blocked(opened):
    """The rough blocks that it's laid down in again, as solids.blocks() gives them."""
    if not hasattr(opened, "blocks"):
        opened.blocks = solids.blocks(space(opened, 96))
    return opened.blocks


def blocks(opened):
    """How many blocks there are after each step of laying them down. One that has a twin on the other side comes together with it."""
    return list(accumulate(map(len, blocked(opened))))


def shells(body, m):
    """Which separate piece every point of a body belongs to, counted from 0, by the library's own count of them. m: its Model."""
    each = np.zeros(len(body.corners), int)
    each[m.surface.kept] = m.surface.shell
    out = np.zeros(len(body.points), int)
    out[body.corners] = each[:, None]
    return out


def pieces(opened, much=coats.SHAPES["apart"].usual):
    """How many separate pieces it has, and how far they reach when they're pulled apart."""
    from . import shapes

    body = shapes.Body()
    try:
        if opened.subject.surface.ink.any():
            body.vanish(opened.subject.surface.kept[opened.subject.surface.ink])
        foot = np.array(opened.foot) * opened.scale
        shell = shells(body, known(opened))
        points = shapes.apart(body, shell, foot, much)
        shown = np.unique(shell[body.corners[np.linalg.norm(np.ptp(body.points[body.corners], axis=1), axis=1) > 0]])
        return dict(many=len(shown), much=much, outline=rounded(outermost((points - foot) / opened.scale)))
    finally:
        body.remove()


def joints(opened, clip="", at=0.0):
    """Its bones at a moment of a movement, or at rest: where each begins, where it leads to, and which bone holds it. One that nothing hangs on leads to the far end of what it moves,
    since a game file says nowhere where the last bones end. One that hangs on nothing, leads nowhere and holds half of the model is only what an exporter hangs everything on that doesn't
    move, and leads to no end at all. Bones that only steer others and move nothing themselves are left out."""
    if not hasattr(opened, "reaches"):
        opened.pose()
        opened.reaches = _reaches(opened)
    opened.pose(clip, at)
    foot, out, number = np.array(opened.foot), [], {}
    for rig in opened.clips.rigs:
        held = [bone for bone in rig.pose.bones if bone.bone.use_deform or any(child.bone.use_deform for child in bone.children_recursive)]
        place = lambda point: (np.array(rig.matrix_world @ point) / opened.scale - foot).round(5).tolist()
        for bone in held:
            number[rig, bone.name] = len(out)
            kept = [child for child in bone.children if child in held]
            end = opened.reaches.get(bone.name)
            begins, last = place(bone.head), place(bone.tail if end is None else bone.matrix @ Vector(end))
            helper = not bone.parent and not kept and math.dist(begins, last) > 0.5 * opened.reach
            out.append(dict(name=bone.name, at=begins, to=[place(child.head) for child in kept] or ([] if helper else [last]), parent=number.get((rig, bone.parent.name), -1) if bone.parent else -1))
    return out


def _reaches(opened):
    """Where what each bone moves ends, as a place in the bone's own space. Only for files that don't say where their bones end."""
    if opened.path.suffix.lower() in belongings.SCENES:
        return {}
    model, held = known(opened), {}  # {a bone: the points it moves, and how much of each}
    try:
        names, which, much = model.pulls
        for i, name in enumerate(names):
            share = np.where(which == i, much, 0).sum(1)
            held[name] = model.subject_points[share > 0.05], share[share > 0.05]
    except Nothing:  # its parts hang on their bones whole
        for name in {part.owner.parent_bone for part in opened.subject.parts if part.owner.parent_type == "BONE"}:
            points = np.concatenate([part.points for part in opened.subject.parts if part.owner.parent_bone == name])
            held[name] = points, np.ones(len(points))
    out = {}
    for rig in opened.clips.rigs:
        for bone in rig.pose.bones:
            points, share = held.get(bone.name, ((), ()))
            if len(points):
                place = rig.matrix_world @ bone.matrix
                out[bone.name] = (place.inverted() @ Vector((_tip(points, share, np.array(place.translation) / opened.scale) * opened.scale).tolist()))[:]
    return out


def _tip(points, share, begins):
    """The far end of what a bone moves: a point of the surface that it holds firmly, as far as can be from where the others begin to pull as well. begins: where the bone itself does,
    which may be anywhere along a leg."""
    mixed = (share > 0.2) & (share < 0.8)
    meets = np.average(points[mixed], axis=0, weights=1 - abs(2 * share[mixed] - 1)) if mixed.sum() > 2 else begins
    firm = points[share >= 0.5] if (share >= 0.5).any() else points
    far = np.linalg.norm(firm - meets, axis=1)
    middle = firm[far >= np.quantile(far, 0.97)].mean(0)  # of all that's about as far, such as five fingers
    return firm[ties.highest(-np.linalg.norm(firm - middle, axis=1))]


def skeleton(opened):
    """The same, with how much of its surface each bone moves, from 0 to 1. Names and colours in a picture of the skeleton go by this."""
    found = joints(opened)
    if found:
        model = known(opened)
        share = {}
        try:
            names, which, much = model.pulls
            on = np.zeros(len(names))
            for k in range(which.shape[1]):
                np.add.at(on, which[model.subject_corners, k], much[model.subject_corners, k] * model.wide[:, None] / 3)
            share = dict(zip(names, (on / model.wide.sum()).tolist()))
        except Nothing:  # its parts hang on their bones whole
            pass
        for one in found:
            one["moves"] = round(share.get(one["name"], 0.0), 4)
    return found


def closeup(opened):
    """The places on it worth seeing from close by, the most telling first: its face if it has one, and then others that are well apart from each other. There's always one. Each with how
    far round it that goes."""
    seen = rigs.read(opened.subject and [part.owner for part in opened.subject.parts])
    foot = np.array(opened.foot)
    spots = list(filter(None, [seen.face, *seen.spots])) or [_anywhere(seen)]
    return [dict(name=spot.name, at=(np.array(spot.at) - foot).round(5).tolist(), reach=round(float(spot.reach), 5), toward=np.round(spot.toward, 4).tolist(), front=_front(opened, spot)) for spot in spots]


def named(opened):
    """Every place on it that has a name, its parts first, then what its bones and other groups of points hold and what each material covers: each with what kind it is, the box it fills, in metres from the middle of its floor, and
    how many dots of paint lie along a metre of it, or None where most of it wears no picture. Small things that hang on a bone belong to it, as the fingers do to a hand."""
    parts, foot, out, worn = measure.collect(), np.array(opened.foot), {}, {}
    paint = _painted(opened, parts)
    for name, kind, i, corners in measure.regions(parts):
        points = parts[i].points[corners] - foot
        out.setdefault((kind, name), []).append((points.min(0), points.max(0)))
        if paint:
            held = np.zeros(len(parts[i].points), bool)
            held[corners] = True
            worn.setdefault((kind, name), []).append(paint[i][:, held[parts[i].corners].all(1)])
    out = {place: (np.min([low for low, _ in boxes], 0), np.max([high for _, high in boxes], 0)) for place, boxes in out.items()}
    hangs = {bone.name: [child.name for child in bone.children] for rig in opened.clips.rigs for bone in rig.data.bones}
    long = lambda box: float((box[1] - box[0]).max())

    def carried(name):
        """The boxes of a bone and of all that hangs on it. One that holds nothing itself may still carry some that do."""
        found, left = [], [name]
        while left:
            one = left.pop()
            left += hangs.get(one, ())
            if ("bones", one) in out:
                found.append(out["bones", one])
        return found

    def whole(name):
        """A bone's own box with the small things on it: each piece is less than half as long as itself, and all in a row are hardly longer than it, as a finger is. A braid or a tail is a thing of its own."""
        own = out["bones", name]
        boxes = [own]
        for one in hangs.get(name, ()):
            some = carried(one)
            if some and max(map(long, some)) < 0.5 * long(own) and long((np.min([low for low, _ in some], 0), np.max([high for _, high in some], 0))) < 1.25 * long(own):
                boxes += some
        return np.min([low for low, _ in boxes], 0), np.max([high for _, high in boxes], 0)

    out = {(kind, name): whole(name) if kind == "bones" else box for (kind, name), box in out.items()}
    order = ("parts", "bones", "groups", "materials")
    return [dict(name=name, kind=kind, low=low.round(5).tolist(), high=high.round(5).tolist(), fine=_middle(np.concatenate(worn[kind, name], 1)) if worn else None)
            for (kind, name), (low, high) in sorted(out.items(), key=lambda one: (order.index(one[0][0]), one[0][1].casefold(), one[0][1]))]


def painted(opened):
    """How finely the middle of its surface is painted, in dots to a metre, or None: see named()."""
    paint = _painted(opened, measure.collect())
    return _middle(np.concatenate(paint, 1)) if paint else None


def _painted(opened, parts):
    """How finely each triangle of these parts is painted, in dots to a metre, or nan where it wears no picture, and how large it is, as (2, triangles) for each part. Nothing where the model wears none or
    nobody can tell."""
    model = known(opened)
    try:
        each = np.vstack([everywhere.fineness(model), model.wide])
    except (Nothing, Unsure):  # or it's so large that nobody measures that
        return None
    ends = np.cumsum([len(part.corners) for part in parts])
    return np.split(each, ends[:-1], 1) if ends[-1] == each.shape[1] else None


def _middle(each):
    """How finely the middle one of so many triangles is painted, by their size, or None where most of what they cover isn't. One that has a single dot for all of it doesn't count, such as the far side of a ball
    whose picture was laid on it from the front."""
    fine, wide = each
    good = fine > 0
    if not good.any() or wide[np.isfinite(fine)].sum() < 0.5 * wide.sum():
        return None
    fine, wide = fine[good], wide[good]
    order = np.argsort(fine)
    return round(float(fine[order][np.searchsorted(np.cumsum(wide[order]), 0.5 * wide.sum()).clip(0, len(order) - 1)]), 1)


def _anywhere(seen):
    """A place on something that looks the same all over, where none tells more than another: the middle of what shows from the front and from a little above."""
    shows = seen.area * np.clip(seen.normals @ [0.4, -0.8, 0.45], 0, None) ** 2
    shows = shows if shows.sum() > 0 else seen.area
    there = np.flatnonzero(shows)
    best = there[ties.highest(-np.linalg.norm(seen.points[there] - shows @ seen.points / shows.sum(), axis=1))]  # which lies on it, as its middle may not
    return Spot("", seen.points[best], SPOT * seen.size, seen.normals[best])


def _front(opened, spot):
    """How far the surface stands out before the middle of a place, where a face has its eyes. A lens that's wide open is set to that."""
    off, toward = opened.subject.surface.points - np.array(spot.at), np.array(spot.toward) / max(np.linalg.norm(spot.toward), 1e-9)
    ahead = off @ toward
    near = ahead[np.linalg.norm(off - ahead[:, None] * toward, axis=1) < 0.35 * spot.reach]
    near = near[(near < spot.reach) & (near > -spot.reach)]
    return round(float(np.median(near[near > near.max() - 0.35 * spot.reach])), 5) if len(near) else 0.0


# What a picture can tell about a surface, as {the name of the coat that shows it: which inputs of a material that comes from}.
TELLS = {"flat": ("Base Color",), "relief": ("Normal",), "rough": ("Roughness",), "metal": ("Metallic",), "glow": ("Emission Color",), "solid": ("Alpha",)}


def maps(opened):
    """What it's painted with. materials: each with its name, how much of the surface wears it and which pictures it has for what, as {coat: [the picture's name, how wide, how tall]}.
    has: which coats show anything at all, and more than one plain value."""
    model = known(opened)
    seen, worn = model.seen, np.bincount(model.material, model.wide, len(model.materials)) / model.wide.sum()
    out = []
    for material, share in zip(model.materials, worn):
        found = {}
        for coat, inputs in TELLS.items():
            if node := next((node for node in pictures_of(material, *inputs) if node.image.size[0]), None):
                found[coat] = [node.image.name, *node.image.size[:]]
        for coat, image in ("occlusion", _shut_in(material)), ("height", _lifted(material)):
            if image:
                found[coat] = [image.name, *image.size[:]]
        out.append(dict(name=measure.called(material) if material else "", share=round(float(share), 4), pictures=found))
    differs = lambda values: bool(np.isnan(values).any() or np.nanmax(values, initial=0) - np.nanmin(values, initial=1) > 0.02)
    covers = lambda where: float(np.mean(where)) > 0.0005  # stray dots, which any squeezed picture has, are nothing to show
    has = dict(rough=differs(seen.rough[~seen.drawn]) if (~seen.drawn).any() else False, metal=covers(np.nan_to_num(seen.metal) > 0.25),
               glow=covers(np.nan_to_num(seen.glow).max(1) > 0.02), solid=covers((seen.there < 0.9) | (seen.clear > 0.02)), relief=any("relief" in one["pictures"] for one in out) or _bumped(model),
               occlusion=any("occlusion" in one["pictures"] for one in out), height=any(map(_moved, model.materials)),
               sheets=float(model.wide[~model.closed].sum() / model.wide.sum()) > 0.001, drawn=bool(seen.drawn.mean() > 0.5))
    laid = np.isfinite(model.layout[0]).all((1, 2))  # what has no layout is no patch either
    return dict(materials=out, has=has, seams=int(len(np.unique(model.patches[laid]))))


def _shut_in(material):
    """The picture that says how shut in each spot is, which a game file keeps where Blender has no use for it."""
    group = next((node for node in material.node_tree.nodes if node.type == "GROUP" and "Occlusion" in node.inputs), None) if material and material.node_tree else None
    return next((node.image for node in measure.nodes_behind(material.node_tree, group.inputs["Occlusion"]) if node.type == "TEX_IMAGE" and node.image and node.image.size[0]), None) if group else None


def _bumped(model):
    return any(node.type in ("BUMP", "NORMAL_MAP") for material in model.materials if material and material.node_tree for node in measure.nodes_behind(material.node_tree))


def _moved(material):
    """Whether a picture or a pattern really moves the surface."""
    end = next((node for node in material.node_tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output), None) if material and material.node_tree else None
    return end.inputs["Displacement"] if end and end.inputs["Displacement"].is_linked else None


def _lifted(material):
    """The picture that does that, if one does."""
    into = _moved(material)
    return next((node.image for node in measure.nodes_behind(material.node_tree, into) if node.type == "TEX_IMAGE" and node.image and node.image.size[0]), None) if into else None


SHINES = dict(POINT="all round", SPOT="a spotlight", SUN="a sun", AREA="a soft panel")


def lamps(opened):
    """The lamps it brings, each with its name and what kind it is, in the order that drawing's "own" counts them."""
    warm = lambda lamp: kelvin(lamp.color[:])
    return [dict(name=ob.name, says=SHINES[ob.data.type] + (f", {warm(ob.data):,.0f} K" if warm(ob.data) else "")) for ob in measure.lamps()]


def screens(opened):
    """Which of drawing.SCREENS this Blender knows. Some came with a later one."""
    settings, found = bpy.context.scene.view_settings, []
    before = settings.view_transform
    for name in drawing.SCREENS:
        try:
            settings.view_transform = name
            found.append(name)
        except TypeError:
            pass
    settings.view_transform = before
    return found


def nearby(opened):
    """The files of a game that belong to it and lie next to it: lighter copies for far away, the nearest first, and the shape to bump into. Each with how many triangles it has, and a
    copy with how far off it can take over and how many dots of a screen a metre of it gets there."""
    copies, begin, solid = facts.known(known(opened), ["far_copies", "lighter_copies_from", "shape_to_bump_into"]).values()
    begins = begin.each or {}
    return dict(lighter=[dict(file=str(opened.path.with_name(name)), triangles=many, off=begins.get(name), dots=limits.SHARP / max(begins[name], 1e-9) if name in begins else None) for name, many in (copies.each or {}).items()],
                collision=dict(file=str(belongings.bumper(opened.path)), triangles=solid.value) if solid.state == "known" else None)


def shapes_of_face(objects):
    """The shapes a surface can take on by itself, such as a blink or a smile, as {the name: the shape keys of that name}, since a face, its lashes and its teeth each have one."""
    out = {}
    for ob in objects:
        for key in list(ob.data.shape_keys.key_blocks)[1:] if getattr(ob.data, "shape_keys", None) else ():
            out.setdefault(key.name, []).append(key)
    return out


def faces(opened):
    """The same for a page: every one of them by name, and at and reach, which hold whatever any of them moves."""
    out, moved = [], []
    objects = list(dict.fromkeys(part.owner for part in opened.subject.parts if part.owner.type == "MESH"))
    for name, keys in shapes_of_face(objects).items():
        for key in keys:
            ob = next(ob for ob in objects if ob.data.shape_keys == key.id_data)
            here, there = (np.empty(len(one.data) * 3, np.float32) for one in (key.relative_key, key))
            key.relative_key.data.foreach_get("co", here), key.data.foreach_get("co", there)
            here, there = here.reshape(-1, 3), there.reshape(-1, 3)
            spots = here[np.linalg.norm(there - here, axis=1) > 1e-4 * np.linalg.norm(np.ptp(here, axis=0))]
            if len(spots):
                place = np.array(ob.matrix_world)
                moved.append(spots @ place[:3, :3].T + place[:3, 3])
        out.append(name)
    if not moved:
        return dict(names=[], at=[0, 0, 0], reach=1.0)
    moved = np.concatenate(moved) / opened.scale - np.array(opened.foot)
    low, high = moved.min(0), moved.max(0)
    return dict(names=out, at=((low + high) / 2).round(5).tolist(), reach=round(float((high - low).max()) * 0.75, 5))


MADE_UP = {"time_in_each_stage": ("time_in_each_stage", "seconds"), "what_fills_it": ("file", "megabytes")}  # {what the shares of are shown: (what all of it comes to, counted in what)}


def shares(opened):
    """What some of its numbers are made up of, as {the number: {said, each}}: all of it in words, and each share as [its name, how much it is, that in words]."""
    out, there = {}, {name: told for name, told in MADE_UP.items() if name in facts.FACTS}
    found = facts.known(known(opened), list(dict.fromkeys([*there, *(whole for whole, _ in there.values())])))
    for name, (whole, unit) in there.items():
        each, whole = found[name].each, found[whole]
        if each and whole.value:
            much = {part: value / sum(each.values()) * whole.value for part, value in each.items()}
            out[name] = dict(said=whole.said, each=[[part, value, say.UNITS[unit](value, False)] for part, value in much.items() if value > 0])
    return out


def paths(opened, most=6):
    """The way the ends of a model go in each of its movements: {movement: [{name, points}]}, with a point for each of so many moments, evenly along the clock. The ends are the joints that
    move the most among those nothing hangs on, and on a model without bones the parts that move."""
    out = {}
    for clip in opened.clips.entries:
        ways = {}
        for share in np.linspace(0, 1, FEW + 1):
            opened.pose(clip, float(share))
            for name, at in _ends(opened, clip, float(share)):
                ways.setdefault(name, []).append(at)
        moved = sorted(((float(np.linalg.norm(np.diff(way, axis=0), axis=1).sum()), name) for name, way in ways.items() if len(way) == FEW + 1), reverse=True)
        out[clip] = [dict(name=name, points=np.round(ways[name], 4).tolist()) for far, name in moved[:most] if far > 0.02 * opened.reach]
    opened.pose()
    return out


def _ends(opened, clip, share):
    foot = np.array(opened.foot)
    if opened.clips.rigs:
        held = joints(opened, clip, share)
        parents = {one["parent"] for one in held}
        return [(one["name"], one["to"][0]) for i, one in enumerate(held) if i not in parents and one["to"]]
    moving = {owner for entries in opened.clips.entries.values() for owner, *_ in entries if isinstance(owner, bpy.types.Object)}
    parts = [part for part in measure.collect() if part.owner in moving or part.owner.parent in moving]
    return [(part.name, (part.points.mean(0) - foot).tolist()) for part in parts]
