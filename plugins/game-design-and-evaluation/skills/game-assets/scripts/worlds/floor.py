"""What a place stands on, and everything that lies about on it."""
import math

import bpy
import numpy as np

from .shape import AROUND, Shape, disc, pointing, turns


def ground(place, height, *made_of, far=1500.0, spokes=1100, level=1.0, soft=0.0, told=None, name="ground"):
    """A floor out to the horizon, as fine as the model needs at its feet and coarser with every step away. height(t, at): how high it lies, written as for a material.
    It's level under the model, finds its own height within `level` model sizes of it, and stays out of every view. soft: how high it heaps up round a model's feet, as a share of
    that model's size. told(points): notes on it for its material. floor() then says how high it is anywhere."""

    def lies(t, at):
        off = t.vec(at.x - float(place.middle[0]), at.y - float(place.middle[1]))
        rise = max(level * place.size, min(1.4 * place.reach, 1.2))  # round something small it stays level for a while
        return (height(t, at) - height(t, t.vec(0, 0, 0))) * t.step(t.length(off), place.wide * 0.9, place.wide + rise)

    place.lies, place.soft, far, spokes = lies, soft, max(far * place.deep, 60 * place.size), round(spokes * place.detail**0.5)
    first = place.size * 0.02
    step = 1 + 1.7 * AROUND / spokes
    rings = first * step ** np.arange(math.ceil(math.log(far / first) / math.log(step)))
    # More than half of the spokes go to the third of the round that lies behind the model, which the picture is full of.
    back = math.radians(place.side + 90)
    seen, rest = np.linspace(-1.05, 1.05, round(spokes * 0.62)), np.linspace(1.05, AROUND - 1.05, spokes - round(spokes * 0.62) + 2)[1:-1]
    shape = disc(rings, np.concatenate([seen, rest]) + back)
    shape.points[:, :2] += place.middle[:2].astype(np.float32)
    shape.points[:, 2] = floor(place, shape.points)
    return place.thing(shape.noted(**told(shape.points)) if told else shape, *made_of, name=name)


def floor(place, points):
    """How high the ground is at each point."""
    points = np.asarray(points, np.float32).reshape(-1, np.shape(points)[-1])
    flat = np.column_stack([points[:, :2], np.zeros(len(points))])
    high = np.minimum(place.measure(place.lies, flat), place.sight(points)).astype(np.float32)
    if place.soft:
        for one in place.models:  # beside a train the sand still suits a lighter
            deep = place.soft * one.stands
            near = np.flatnonzero((far := footprints(one, points, 12 * deep)) < 12 * deep)
            if len(near):
                uneven = place.measure(lambda t, at: t.noise(at, 5 * deep, detail=3), flat[near])
                high[near] += (deep * np.exp(-(((far[near] / deep - 2.2) / 2.6) ** 2)) * (0.55 + 0.9 * uneven)).astype(np.float32)
    return high


def footprints(model, points, within):
    """How far each point of the floor is from the nearest spot where a model touches it, if that's less than `within`."""
    from mathutils.kdtree import KDTree

    far = np.full(len(points), within, float)
    if not len(model.touches):
        return far
    tree = KDTree(len(model.touches))
    for i, spot in enumerate(model.touches):
        tree.insert((*spot[:2], 0), i)
    tree.balance()
    for i in np.flatnonzero(np.linalg.norm(np.asarray(points)[:, :2] - model.middle[:2], axis=1) < model.wide + within):
        far[i] = min(tree.find((*points[i, :2], 0))[2], within)
    return far


def round_feet(place, points, within=1.0):
    """For each point of the floor, how far it is from where a model touches it and how large that model is, for whichever is nearest. How far counts in sizes of that model, up to
    `within`."""
    far = np.stack([footprints(one, points, within * one.size) / one.size for one in place.models])
    return far.min(0), np.array([one.size for one in place.models])[far.argmin(0)]


def on_floor(place, points, sunk=0.0):
    """Points moved up or down onto the ground, or `sunk` into it."""
    points = np.asarray(points, np.float32)
    return np.column_stack([points[:, :2], floor(place, points) - sunk])


def slope(place, points, over=0.1):
    """Which way is up from the ground at each point."""
    points = np.asarray(points, np.float32)[:, :2]
    here, right, back = np.split(floor(place, np.concatenate([points, points + [over, 0], points + [0, over]])), 3)
    up = np.stack([here - right, here - back, np.full(len(points), over)], -1)
    return up / np.linalg.norm(up, axis=1, keepdims=True)


def about(place, count, inner=0.0, outer=10.0, gap=0.0, even=False, within=None):
    """Random points of the floor from `inner` to `outer` metres from the middle, as thick to the eye far off as close by, or by the square metre if even.
    gap: how far apart they stay. within(points): a chance from 0 to 1 for each of being kept."""
    count = max(1, round(count * place.detail))
    share = place.dice.random(count)
    far = np.sqrt(inner**2 + share * (outer**2 - inner**2)) if even else max(inner, 1e-3) * (outer / max(inner, 1e-3)) ** share
    turn = place.dice.random(count) * AROUND
    points = np.stack([far * np.cos(turn), far * np.sin(turn), np.zeros(count)], -1)
    if within is not None:
        points = points[place.dice.random(len(points)) < within(points)]
    return apart(points, gap) if np.any(gap) else points


def apart(points, gap):
    """Points without those that come closer than `gap` to one before them. gap: one for all or one for each."""
    gap = np.broadcast_to(np.asarray(gap, float), len(points))
    cell, kept, grid = float(gap.max()), [], {}
    for i, (x, y) in enumerate(points[:, :2].tolist()):
        a, b = int(x // cell), int(y // cell)
        near = (j for da in (-1, 0, 1) for db in (-1, 0, 1) for j in grid.get((a + da, b + db), ()))
        if all((points[j, 0] - x) ** 2 + (points[j, 1] - y) ** 2 >= ((gap[i] + gap[j]) / 2) ** 2 for j in near):
            grid.setdefault((a, b), []).append(i)
            kept.append(i)
    return points[kept]


def kinds(place, shapes, *made_of, name="kind", **shaded):
    """Shapes to make many copies of. They aren't seen themselves."""
    place.kinds += 1
    group = place.keep(bpy.data.collections.new(f"{place.name} {name}"))
    for i, shape in enumerate(shapes):
        ob = shape if isinstance(shape, bpy.types.Object) else place.thing(shape, *made_of, name=f"{name} {place.kinds}.{i:03}", **shaded)
        if ob.name in place.collection.objects:
            place.collection.objects.unlink(ob)
        ob.parent = None
        group.objects.link(ob)
    return group


def strew(place, group, at, turn=None, size=1.0, which=None, name="strewn", airy=False, **notes):
    """A copy of one of the kinds at every point. turn: a 3 x 3 turn for each, or an angle round z for each, or any way round unless you say. size: a number or three for each.
    which: the number of the kind for each, any unless you say. notes: more numbers for each, for a material to read with t.note(name)."""
    at = np.asarray(at, np.float32).reshape(-1, 3)
    n = len(at)
    if turn is None:
        turn = place.dice.random(n) * AROUND
    turn = np.asarray(turn, np.float32)
    turn = turns(turn) if turn.ndim == 1 else turn
    size = np.asarray(size, np.float32)
    size = np.broadcast_to(size[:, None] if size.ndim == 1 and len(size) == n else size, (n, 3))
    which = place.dice.integers(0, len(group.objects), n) if which is None else np.asarray(which)
    return copied(place, group, name, at, dict(turn=angles(turn), size=size, which=which, **notes), lambda t, points: (points, t.note("turn", three=True), None), airy)


def copied(place, group, name, at, said, write, airy):
    """The object that strew() and swarm() put their copies on: a corner for each copy, what is said of it, and a tree that puts one of the kinds there."""
    ob = place.thing(Shape(at, [], said), name=name, airy=airy)

    def tree(t, points):
        points, turn, grown = write(t, points)
        whole = t.node("GeometryNodeCollectionInfo", {"Collection": group, "Separate Children": True, "Reset Children": True})["Instances"]
        given = {"Points": points, "Instance": whole, "Pick Instance": True, "Instance Index": t.note("which"), "Scale": t.note("size", three=True) * (1 if grown is None else grown)}
        if turn.socket.type != "ROTATION":
            turn = t.node("FunctionNodeEulerToRotation", {"Euler": turn})["Rotation"]
        made = t.node("GeometryNodeInstanceOnPoints", {**given, "Rotation": turn})[0]
        return made

    return place.shaped(ob, name, tree)


def angles(turn):
    """3 x 3 turns as the three angles Blender counts in."""
    turn = np.asarray(turn, np.float32)
    y = -np.arcsin(np.clip(turn[:, 2, 0], -1, 1))
    return np.stack([np.arctan2(turn[:, 2, 1], turn[:, 2, 2]), y, np.arctan2(turn[:, 1, 0], turn[:, 0, 0])], -1)


def lying(place, points, tilt=0.0, follow=1.0):
    """Turns for things that lie on the ground any way round, leaning with it, and out of true by up to `tilt` radians. follow: how much of the ground's slope they take on."""
    up = slope(place, points) * [follow, follow, 1] + (place.dice.random((len(points), 3)) - 0.5) * [2 * tilt, 2 * tilt, 0]
    return pointing(up, place.dice.random(len(points)) * AROUND)
