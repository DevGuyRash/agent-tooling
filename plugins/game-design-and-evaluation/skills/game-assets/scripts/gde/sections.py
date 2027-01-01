"""Sections in a single world frame, in mm. Nothing from Blender's scene survives opening the next file."""
import math
import sys
from typing import NamedTuple

import numpy as np

import cuts
from gde import door, sheets
from gde.changes import Step, numbers
from looks.radiograph import _ray
import measure
from measure import Problem
import scene
import ties


class Model(NamedTuple):
    name: str
    points: np.ndarray
    faces: np.ndarray
    part: np.ndarray  # which of the parts each face belongs to
    parts: list  # what they're called
    focus: np.ndarray  # the triangles somebody asked for, or all


def middle(points):
    return (points.min(0) + points.max(0)) / 2


def read(name, path, part, all_of_it=False):
    scene.load(path)
    if path.suffix.lower() == ".blend" and not all_of_it and (stage := door.stage()):
        for ob in stage:
            ob.hide_render = True
        print(f"{name}: left out {', '.join(sorted(ob.name for ob in stage))} as what it was photographed on. --all keeps it")
    parts = measure.collect()
    offsets = np.cumsum([0] + [len(p.points) for p in parts])
    points = np.concatenate([p.points for p in parts]) * 1000
    faces = np.concatenate([p.corners + k for p, k in zip(parts, offsets)])
    focus = points[faces]
    if part:
        selected = []
        for i, ids in measure.select(parts, part):
            p = parts[i]
            within = np.isin(p.corners, ids)
            whole = within.all(1)
            selected.append(p.points[p.corners[whole if whole.any() else within.any(1)]])
        focus = np.concatenate(selected) * 1000
    return Model(name, points, faces, np.repeat(np.arange(len(parts)), [len(p.corners) for p in parts]), [p.name for p in parts], focus)


def unit(vector):
    return vector / math.hypot(*vector)


def frame(normal):
    """What goes right on a cut, what goes up and what stands out of it. Z stays up on upright cuts and X goes right on level ones."""
    _, y, z = np.eye(3)
    right = unit(np.cross(normal, z)) if math.hypot(*normal[:2]) > 1e-8 else unit(np.cross(y, normal))
    if right[ties.highest(abs(right))] < 0:
        right = -right
    up = np.cross(normal, right)
    if up[2] < 0 or (up[2] == 0 and up[1] < 0):
        up = -up
    return np.array([right, up, np.cross(right, up)])


def seen_from(axes):
    """Which side somebody looks from who has such a cut in front of them, as far as there's a word for it."""
    k = ties.highest(abs(axes[2]))
    side = (("the left", "the right"), ("the front", "the back"), ("below", "above"))[k][int(axes[2][k] > 0)]
    return ("" if abs(axes[2][k]) > 0.999 else "near ") + side


def cut(triangles, axes, at):
    heights = triangles @ axes[2]
    level = at @ axes[2]
    triangles = triangles[(heights.min(1) <= level) & (heights.max(1) >= level)]
    a, b, _ = _ray._cut((triangles - at) @ axes.T, np.ones(len(triangles), bool), 0)
    return np.stack([a, b], 1)[np.any(a != b, axis=1)] + at @ axes[:2].T


def outlines(model, axes, height):
    """Every line that the plane leaves of each part, as (its corners on the plane, whether it closes, the number of the part)."""
    high = model.points @ axes[2] - height
    over = (high > 0)[model.faces]
    hit = over.any(1) & ~over.all(1)
    faces, over, part = model.faces[hit], over[hit], model.part[hit]
    found = []
    for i in np.unique(part):
        mine = part == i
        found += [(line, closes, int(i)) for line, closes in _outlines(model.points, faces[mine], over[mine], axes, height)]
    return found


def _outlines(points, faces, over, axes, height):
    used, back = np.unique(points[faces.ravel()], axis=0, return_inverse=True)  # one corner where a file has several
    faces, many = back.reshape(-1, 3), len(used)
    flat, high = used @ axes[:2].T, used @ axes[2] - height
    ends = np.zeros((2, len(faces)), np.int64)
    for k in range(3):
        a, b = faces[:, k], faces[:, (k + 1) % 3]
        edge = np.minimum(a, b) * many + np.maximum(a, b)
        for way in (0, 1):
            goes = over[:, (k + 1) % 3] if way == 0 else over[:, k]
            comes = over[:, k] if way == 0 else over[:, (k + 1) % 3]
            ends[way][goes & ~comes] = edge[goes & ~comes]
    edges, back = np.unique(ends, return_inverse=True)
    low, top = edges // many, edges % many
    share = high[low] / (high[low] - high[top])
    where = flat[low] + (flat[top] - flat[low]) * share[:, None]
    after = {}
    begins, lasts = back.reshape(2, -1).tolist()
    for a, b in zip(begins, lasts):
        after.setdefault(a, []).append(b)
    starts = [one for one in after if one not in set(lasts)]
    while after:
        first = starts.pop() if starts else next(iter(after))
        if first not in after:
            continue
        line = [first]
        while line[-1] in after:
            here = line[-1]
            line.append(after[here].pop())
            if not after[here]:
                del after[here]
            if line[-1] == first:
                break
        yield where[line], line[0] == line[-1]


def across(gap, triangles):
    """The plane that shows a gap in its full length, as close to straight from the front, a side or above as that allows, and of those the one that shows most of the model."""
    far, start, end = gap[:3]
    along = unit(end - start)
    choices = []
    for axis in np.eye(3)[[1, 0, 2]]:
        lean = abs(axis @ along)
        if lean < 0.9:
            axes = frame(unit(axis - (axis @ along) * along))
            lines = cut(triangles, axes, (start + end) / 2)
            if len(lines):
                choices.append((np.ptp(lines.reshape(-1, 2), axis=0).max() * (1 - lean), axes))
    return ties.best(choices, key=lambda one: one[0], alike=1e-3)[1] if choices else frame(unit(np.cross(along, [0.3, 0.5, 0.8])))


def choose(args, focus, change):
    """Where to cut: the axes of the plane, a place on it, and the gap it runs through if it does."""
    points = focus.reshape(-1, 3)
    centre = middle(points)
    normal, distance = args.plane or (None, None)
    if normal is not None:
        normal = unit(np.array(normal))
    if change and not (args.part or args.mark or args.plane):
        return across(change, focus), (change[1] + change[2]) / 2, change
    if normal is not None and change and not (args.mark or args.part) and distance is None:
        # Keep the plane that was asked for, and prefer the changed place where it crosses that.
        through = (change[1] + change[2]) / 2
        if len(cut(focus, frame(normal), through)):
            return frame(normal), through, None
    if args.mark:
        centre = np.array(args.mark)
    if distance is not None:
        centre += normal * (distance - centre @ normal)
    choices = []
    for n in [normal] if normal is not None else np.eye(3)[[1, 2, 0]]:
        axes = frame(n)
        offsets = [0]
        if not args.mark and distance is None:
            offsets.extend(np.ptp(points @ n) * np.array([-.2, .2, -.4, .4]))
        for offset in offsets:
            at = centre + n * offset
            lines = cut(focus, axes, at)
            choices.append((np.linalg.norm(lines[:, 1] - lines[:, 0], axis=1).sum(), axes, at))
    length, axes, at = ties.best(choices, key=lambda item: item[0])
    if not length and args.part:
        raise Problem(f"no section through {args.part!r} here. Try another plane or point")
    return axes, at, None


def crossings(args, lines, at, low, high):
    """Where the two rulers through a place meet the model."""
    for i, name in enumerate(("right", "up")):
        x, y = lines[:, :, i], lines[:, :, 1 - i] - at[1 - i]
        hit = (y.min(1) <= 0) & (y.max(1) >= 0) & (y[:, 0] != y[:, 1])
        a, b = x[hit].T
        c, d = y[hit].T
        places = np.sort(a + (b - a) * c / (c - d))
        places = places[(places >= low[i]) & (places <= high[i])]
        places = places[np.diff(places, prepend=-np.inf) > (high - low)[i] * 1e-7]
        if len(places):
            cuts.say(args, "crossings", f"  {name} through the cross (mm): {numbers(places[:24])}" + (" ..." if len(places) > 24 else ""))
            if len(places) > 1:
                cuts.say(args, "crossings", f"  between them (mm): {numbers(np.diff(places[:24]))}")


def main():
    path, *argv = sys.argv[sys.argv.index("--") + 1:]
    args = cuts.parse(argv)
    try:
        models = [read(name, file, args.part if i == len(args.models) - 1 else None, args.all) for i, (name, file) in enumerate(args.models)]
        steps = [Step(models, i, args) for i in range(len(models) - 1)]
        changed = [step for step in steps if step.peak[0] > 0]
        step = ties.best(changed, key=lambda one: one.peak[0]) if changed else None
        focus = models[-1].focus
        axes, at, marked = choose(args, focus, step and step.peak)
        pair = models[step.first:step.first + 2] if step else models[-2:]
        flat = at @ axes[:2].T
        every = [cut(one.points[one.faces], axes, at) for one in models]
        lines = every[step.first:step.first + 2] if step else every[-2:]
        if not any(map(len, lines)):
            raise Problem("the plane misses every surface. Try another offset or omit --plane")
        if args.radius:
            low, high = flat - args.radius, flat + args.radius
        elif args.part:
            half = 0.65 * np.ptp(focus.reshape(-1, 3), axis=0).max()
            low, high = flat - half, flat + half
        elif args.mark:
            half = 1.08 * max(abs(one - flat).max(initial=0) for one in lines)
            low, high = flat - half, flat + half
        else:
            all_ = np.concatenate(lines).reshape(-1, 2)
            more = np.ptp(all_, axis=0).max() * 0.05
            low, high = all_.min(0) - more, all_.max(0) + more
        if not any(((one.max(1) >= low) & (one.min(1) <= high)).all(1).any() for one in lines if len(one)):
            raise Problem("nothing crosses inside the frame. Try a larger --radius")
        cuts.say(args, "cut", f"cut seen from {seen_from(axes)}: cross ({numbers(at)}) mm, right ({numbers(axes[0])}), up ({numbers(axes[1])})")
        cuts.say(args, "cut", f"  the rulers count along right and up from the world's zero, so the cross is at {numbers(flat)}")
        for model, one in zip(models, every):
            cuts.say(args, "spans", f"{model.name}: " + (f"spans {numbers(np.ptp(one.reshape(-1, 2), axis=0))} mm on this cut" if len(one) else "outside this cut"))
            crossings(args, one, flat, low, high)
        if args.stats is None:
            sheets.draw(path, args, pair, step, steps, models, axes, at, low, high)
    except (Problem, OSError) as error:
        sys.exit(f"error: {error}")
