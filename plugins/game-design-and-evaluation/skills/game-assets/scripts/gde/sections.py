"""Sections in a single world frame, in mm. Nothing from Blender's scene survives opening the next file."""
import math
import sys
from typing import NamedTuple

import numpy as np

import belongings
import cuts
from gde import door, sheets
from gde.changes import Step, numbers
from gde.nearest import Surface, exactly, level
from looks.radiograph import _ray
from looks.survey.gauge import told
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


def opened(name, path):
    scene.load(path)
    if stage := door.set_aside(path):
        print(belongings.left_out(name, sorted(ob.name for ob in stage)))
    return measure.collect()


def read(name, path, part):
    parts = opened(name, path)
    offsets = np.cumsum([0] + [len(p.points) for p in parts])
    points = np.concatenate([p.points for p in parts]) * 1000
    faces = np.concatenate([p.corners + k for p, k in zip(parts, offsets)])
    focus = points[faces]
    if part:
        focus = measure.surface(parts, part) * 1000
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


class Station(NamedTuple):
    """One of the cuts along a way."""

    gone: float  # how far along that is
    at: np.ndarray
    axes: np.ndarray
    far: float | None  # the most that the lines of the two versions are apart on it, from any place in its frame, or None where that can't be told
    start: np.ndarray  # and where, from one to the other
    end: np.ndarray
    says: str  # that, or why it can't be told
    met: bool  # whether any line of the model runs through its frame


def way_through(triangles):
    """The way a part goes: from end to end of its longest direction, through the middles of cuts across it."""
    area = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
    middles = triangles.mean(1)
    centre = (middles * area[:, None]).sum(0) / area.sum() if area.any() else middles.mean(0)
    off, out = triangles - centre, middles - centre
    spread = np.einsum("n,nki,nkj->ij", area, off, off) + 9 * np.einsum("n,ni,nj->ij", area, out, out)  # of its surface, however that's split into triangles
    long = np.linalg.eigh(spread)[1][:, -1]
    long *= 1 if long[ties.highest(abs(long))] > 0 else -1
    if abs(long).max() > 0.9998:  # a degree off is what an uneven mesh does to it
        long = np.round(long)
    far = (triangles.reshape(-1, 3) - centre) @ long
    low, high = far.min(), far.max()
    axes, known = frame(long), []
    for mark in low + (high - low) * (np.arange(10) + 0.5) / 10:
        lines = cut(triangles, axes, centre + mark * long)
        much = np.linalg.norm(lines[:, 1] - lines[:, 0], axis=1) if len(lines) else np.zeros(1)
        if much.any():
            known.append((mark, (lines.mean(1) * much[:, None]).sum(0) / much.sum() - centre @ axes[:2].T))
    marks = np.linspace(low, high, 11)
    if not known:
        return centre + marks[:, None] * long
    here, aside = [mark for mark, _ in known], np.array([one for _, one in known])
    return centre + marks[:, None] * long + np.stack([np.interp(marks, here, aside[:, k]) for k in (0, 1)], 1) @ axes[:2]


def beyond(points, way):
    """How far a part goes to the side of its way at most, which bends where the part does."""
    far = np.full(len(points), np.inf)
    for i, (a, b) in enumerate(zip(way, way[1:])):
        along = b - a
        share = (points - a) @ along / max(along @ along, 1e-300)
        off = points - a - np.clip(share, 0 if i else -np.inf, 1 if i < len(way) - 2 else np.inf)[:, None] * along  # what lies past its ends isn't beside it
        far = np.minimum(far, np.linalg.norm(off, axis=1))
    return far.max()


def stations(way, count, pair, half):
    """Cuts at even distances along a way, straight across it, and how long that is. Each looks up as the one before it does, turned by no more than the way turns."""
    way = np.asarray(way, float)
    gone = np.append(0, np.linalg.norm(np.diff(way, axis=0), axis=1).cumsum())

    def there(much):
        return np.array([np.interp(much, gone, way[:, k]) for k in range(3)])

    found, axes, back = [], None, 1
    for much in gone[-1] * (np.arange(count) + 0.5) / count:
        along = there(much + gone[-1] / count / 2) - there(much - gone[-1] / count / 2)  # over the stretch it stands for, so that a corner doesn't flip it
        if np.linalg.norm(along) > 1e-6 * gone[-1]:
            if axes is None:
                axes = frame(unit(along))
                back = 1 if axes[2] @ along > 0 else -1
            out = unit(along) * back
            right, up, other = frame(out)  # as upright as any other cut, unless that would turn it round
            right = right if other @ out > 0 else -right
            right = right if right @ axes[0] > -0.7 else -right
            if right @ axes[0] < 0.7:
                right = unit(axes[0] - (axes[0] @ out) * out) if abs(axes[0] @ out) < 0.999 else axes[1]
            axes = np.stack([right, np.cross(out, right), out])
        elif axes is None:
            axes = frame(unit(way[-1] - way[0]))
        at = beside(pair, axes, there(much))
        found.append(Station(much, at, axes, *apart(pair, axes, at, half)))
    return found, gone[-1]


def apart(pair, axes, at, half):
    """How far the lines of two versions are apart on a cut, measured in it, as the rest of a Station. The nearest place in space may lie off the cut, and then an arrow to it would be as long as
    something else."""
    every = [[line @ axes[:2] + (at @ axes[2]) * axes[2] for line, _, _ in outlines(model, axes, at @ axes[2])] for model in pair]
    here = []
    for lines in every:
        places = np.concatenate([np.zeros((0, 3)), *(sheets.stepped(line, half / 60) for line in lines)])
        here.append(places[(abs((places - at) @ axes[:2].T) <= half).all(1)])
    met, (far, start, end) = any(map(len, here)), (None, at, at)
    if len(pair) < 2:
        return far, start, end, "" if met else "nothing here", met
    if not all(every):
        there = [one.name for one, lines in zip(pair, every) if lines]
        return far, start, end, f"only {there[0]}" if there else "neither is here", met
    if not met:
        return far, start, end, "no edge in this frame", met
    for places, lines in zip(here, every[::-1]):
        if not len(places):
            continue
        a, b = np.concatenate([line[:-1] for line in lines]), np.concatenate([line[1:] for line in lines])
        n = np.arange(len(a))
        to, away, _ = Surface(np.concatenate([a, b]), np.stack([n, n + len(a), n + len(a)], 1)).find(places)
        i = ties.highest(away)
        if far is None or away[i] > far * (1 + 1e-6):
            far, start, end = float(away[i]), places[i], to[i]
    far = far if far > half * 1e-5 else 0.0  # what rounding does to two that are the same
    return far, start, end, f"{told(far)} mm", met


def row(args, models, changed):
    """The cuts along a way, once for each step between two versions that changed anything. Gives what sheets.draw needs: for each its step, or None for a model alone, its versions and its cuts, then
    how long the way is and how far a cut goes to each side."""
    way = args.way or way_through(models[-1].focus)
    if args.way:
        half = args.radius or 1.5 * sum(math.dist(*two) for two in zip(way, way[1:])) / args.count
    else:
        half = args.radius or 1.15 * beyond(models[-1].focus.reshape(-1, 3), way)
    rows = []
    for step in changed or [None]:
        pair = models[step.first:step.first + 2] if step else models[-1:]
        found, long = stations(way, args.count, pair, half)
        rows.append((step, pair, found))
        cuts.say(args, "along", f"{len(found)} cuts along {numbers([long])} mm, each {numbers([2 * half])} mm across" + (f", {pair[0].name} to {pair[1].name}" if step else ""))
        for k, one in enumerate(found):
            says = f"{one.far:.5g} mm apart" + (f" at ({numbers(one.start)})" if one.far else "") if one.far is not None else one.says
            cuts.say(args, "along", f"  {k + 1}. {numbers([one.gone])} mm along, at ({numbers(one.at)})" + (f": {says}" if says else ""))
        if step and step.peak.far > 2 * max([one.far or 0 for one in found]):
            cuts.say(args, "along", f"  The largest change, {step.peak.far:.5g} mm at ({numbers(step.peak.start)}), lies on none of them. More cuts or another way may meet it")
    if not any(one.met for _, _, found in rows for one in found):
        raise Problem("no edge of the model runs through any of these cuts. Check the places, which are in mm, or try another --radius")
    return rows, long, half


def comparisons(args, models):
    """No sheet. Keep missing steps visible, even when a feature disappears and later returns."""
    probes = [None] * len(models)
    if args.within:  # a tiny sphere can fall entirely between samples on a broad face
        for i, model in enumerate(models):
            point, away, _ = Surface(model.points, model.faces).nearest(args.within[:3])
            if away <= args.within[3]:
                probes[i] = point
        if all(point is None for point in probes):
            raise Problem("no surface within the sphere. Check world mm or increase the radius")
    failed = False
    for j in range(1, len(models)):
        i = 0 if args.first else j - 1
        pair = models[i], models[j]
        if args.within and probes[i] is None and probes[j] is None:
            print(f"{pair[0].name} to {pair[1].name}: neither has a surface in the sphere")
            continue
        step = Step(pair, 0, args, args.within or args.only, outside=bool(args.only), probes=(probes[i], probes[j]))
        if args.only:
            print(f"{pair[0].name} to {pair[1].name} outside: {step.count} places above {step.threshold:.6g} mm")
            failed |= bool(step.count)
    if failed:
        sys.exit(1)


def main():
    path, *argv = sys.argv[sys.argv.index("--") + 1:]
    args = cuts.parse(argv)
    door.KEEPS = args.ground
    try:
        if args.between:
            from gde import fit, joints
            joint = fit.measured(opened(*args.models[0]), args.between, args.plane)
            fit.say(joint)
            for note in joints.draw(path, args, joint) if args.stats is None else ():
                print(note)
            return
        args.part = args.along if args.along and not args.way else args.part
        models = [read(name, file, args.part if i == len(args.models) - 1 else None) for i, (name, file) in enumerate(args.models)]
        if args.first or args.within or args.only:
            comparisons(args, models)
            return
        steps = [Step(models, i, args) for i in range(len(models) - 1)]
        changed = [step for step in steps if step.peak[0] > 0]
        if args.along:
            along = row(args, models, changed)
            step, pair, _ = along[0][0]
            if args.stats is None:
                for note in sheets.draw(path, args, pair, step, steps, models, along=along):
                    print(note)
            return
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
