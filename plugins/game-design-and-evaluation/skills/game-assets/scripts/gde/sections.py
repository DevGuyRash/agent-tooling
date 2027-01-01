"""Sections in a single world frame, in mm. Nothing from Blender's scene survives opening the next file."""
import math
import sys
from typing import NamedTuple

import numpy as np

import cuts
from gde import door, sheets
from gde.changes import Step, numbers
from gde.nearest import exactly, level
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
    if not all_of_it and (stage := door.set_aside(path)):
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


def beside(pair, axes, at):
    """The same place, or one a little to the side of it if some flat face lies in the plane. There a cut would show nothing of it, or only what rounding leaves."""
    size = max(np.ptp(one.points, axis=0).max() for one in pair)
    if not any((level(one.points, axes, at @ axes[2])[one.faces] == 0).all(1).any() for one in pair):
        return at
    sides = [at + axes[2] * size * by for by in (-1e-3, 1e-3)]
    return ties.best(sides, key=lambda one: sum(np.linalg.norm(np.diff(cut(model.points[model.faces], axes, one), axis=1)).sum() for model in pair))


def outlines(model, axes, height):
    """Every line that the plane leaves of each part, as (its corners on the plane, whether it closes, the number of the part)."""
    high = level(model.points, axes, height)
    over = (high > 0)[model.faces]
    hit = over.any(1) & ~over.all(1)
    faces, over, part = model.faces[hit], over[hit], model.part[hit]
    found = []
    for i in np.unique(part):
        mine = part == i
        found += [(line, closes, int(i)) for line, closes in _outlines(model.points, high, faces[mine], over[mine], axes)]
    return found


def _outlines(points, high, faces, over, axes):
    used, first, back = np.unique(points[faces.ravel()], axis=0, return_index=True, return_inverse=True)  # one corner where a file has several
    high = high[faces.ravel()[first]]
    faces, many = back.reshape(-1, 3), len(used)
    flat = used @ axes[:2].T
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
    ended = set(lasts)
    starts = [one for one in after if one not in ended]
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


def bridged(lines):
    """Open lines of one part, each joined to the next by the shortest way until it closes. Gives the closed ones with how long the gaps are that had to be bridged. A box without one side is a third open.
    Half a shell is more than that, and isn't closed by it."""
    left = [line for line in lines if len(line) > 1]
    while left:
        made, gaps = [left.pop()], []
        while True:
            ends = np.array([made[0][0], *(line[0] for line in left)])
            away = np.linalg.norm(ends - made[-1][-1], axis=1)
            i = int(ties.best(range(len(ends)), key=lambda j: -away[j]))
            gaps.append(away[i])
            if not i:
                break
            made.append(left.pop(i - 1))
        line = np.concatenate([*made, made[0][:1]])
        if sum(gaps) < 0.4 * np.linalg.norm(np.diff(line, axis=0), axis=1).sum():
            yield line, sum(gaps)


def across(gap, triangles):
    """The plane that shows a gap in its full length, as close to straight from the front, a side or above as that allows, and of those the one that shows most of the model and stands
    across the surface that the gap begins on. A plane that lies along that would show nothing of it."""
    far, start, end = gap[:3]
    along = unit(end - start)
    near = 1e-5 * np.ptp(triangles.reshape(-1, 3), axis=0).max()
    there = triangles[((triangles.min(1) <= start + near) & (triangles.max(1) >= start - near)).all(1)]
    there = there[exactly(np.broadcast_to(start, (len(there), 3)), there)[1] <= near]
    normals = np.cross(there[:, 1] - there[:, 0], there[:, 2] - there[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-300)[:, None]
    choices = []
    for axis in np.eye(3)[[1, 0, 2]]:
        lean = abs(axis @ along)
        if lean < 0.9:
            axes = frame(unit(axis - (axis @ along) * along))
            lines = cut(triangles, axes, (start + end) / 2)
            if len(lines):
                flat = abs(normals @ axes[2]).mean() if len(normals) else 0
                choices.append((np.ptp(lines.reshape(-1, 2), axis=0).max() * (1 - lean) * (1 - 0.9 * flat), axes))
    return ties.best(choices, key=lambda one: one[0], alike=1e-3)[1] if choices else frame(unit(np.cross(along, [0.3, 0.5, 0.8])))


def choose(args, focus, change, pair):
    """Where to cut: the axes of the plane, a place on it, and the gap it runs through if it does."""
    points = focus.reshape(-1, 3)
    centre = middle(points)
    normal, distance = args.plane or (None, None)
    if normal is not None:
        normal = unit(np.array(normal))
    if change and not (args.part or args.mark or args.plane):
        axes, at = across(change, pair[change.side].points[pair[change.side].faces]), (change[1] + change[2]) / 2
        return axes, beside(pair, axes, at), change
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


def crossings(args, lines, at, low, high, name):
    """Where the two rulers through a place meet the model. name: what each line of numbers begins with, where there are several models."""
    for i, way in enumerate(("right", "up")):
        x, y = lines[:, :, i], lines[:, :, 1 - i] - at[1 - i]
        hit = (y.min(1) <= 0) & (y.max(1) >= 0) & (y[:, 0] != y[:, 1])
        a, b = x[hit].T
        c, d = y[hit].T
        places = np.sort(a + (b - a) * c / (c - d))
        places = places[(places >= low[i]) & (places <= high[i])]
        places = places[np.diff(places, prepend=-np.inf) > (high - low)[i] * 1e-7]
        if len(places):
            cuts.say(args, "crossings", f"  {name}{way} through the cross (mm): {numbers(places[:24])}" + (" ..." if len(places) > 24 else ""))
            if len(places) > 1:
                cuts.say(args, "crossings", f"  {name}between them (mm): {numbers(np.diff(places[:24]))}")


def main():
    path, *argv = sys.argv[sys.argv.index("--") + 1:]
    args = cuts.parse(argv)
    try:
        models = [read(name, file, args.part if i == len(args.models) - 1 else None, args.all) for i, (name, file) in enumerate(args.models)]
        steps = [Step(models, i, args) for i in range(len(models) - 1)]
        changed = [step for step in steps if step.peak[0] > 0]
        if args.part:  # which is looked for in the last model, so the cut is of that
            changed = [step for step in changed if step is steps[-1]]
        step = ties.best(changed, key=lambda one: one.peak[0]) if changed else None
        focus = models[-1].focus
        axes, at, marked = choose(args, focus, step and step.peak, models[step.first:step.first + 2] if step else models[-1:])
        flat = at @ axes[:2].T
        every = [cut(one.points[one.faces], axes, at) for one in models]
        if not any(map(len, every)):
            raise Problem("the plane misses every surface. Try another offset or omit --plane")
        through = [one for one in changed if any(map(len, every[one.first:one.first + 2]))]  # of those that a plane somebody asked for goes through, the one with the largest change
        step = ties.best(through, key=lambda one: one.peak[0]) if through else None
        first = step.first if step else next(i for i in reversed(range(max(1, len(models) - 1))) if any(map(len, every[i:i + 2])))
        pair, lines = models[first:first + 2], every[first:first + 2]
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
            crossings(args, one, flat, low, high, f"{model.name}, " if len(models) > 1 else "")
        if args.stats is None:
            for note in sheets.draw(path, args, pair, step, steps, models, axes, at, low, high):
                print(note)
    except (Problem, OSError) as error:
        sys.exit(f"error: {error}")
