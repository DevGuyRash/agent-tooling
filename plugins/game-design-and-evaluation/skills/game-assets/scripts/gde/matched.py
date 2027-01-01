"""Lines out of a picture, traced by somebody or found in it, and how a model's own lines have to move to lie on them. Inside Blender. Places are (x, y) in dots, and a line is the starts and
ends of its straight pieces, shape (pieces, 2, 2)."""
import json
import math
from pathlib import Path
from typing import NamedTuple

from mathutils import kdtree
import numpy as np

import picture

KINDS = dict(circle=3, ellipse=5, line=2, area=3, inside=1)  # the fewest points each kind takes
CLOSED = {"circle", "ellipse", "area", "inside"}
ROUND = {"circle", "ellipse"}  # of which a few points say where all of it runs
FAINT = 0.015  # a change no stronger than that is grain, and no edge to draw a line to


class Trace(NamedTuple):
    view: str
    name: str
    kind: str
    points: np.ndarray  # as somebody gave them
    part: str  # what it is on the model, if they said
    line: np.ndarray  # where it runs


class Fit(NamedTuple):
    """How a model's line lies, beside the one in the picture."""

    right: float
    down: float
    larger: float  # 1 for as large
    turned: float  # degrees clockwise
    left: float  # half of it lies within that much of the other once it's been moved back
    most: float  # and all of it within that much
    another: bool  # whether that's so much that its shape must be another


def read(path):
    """What a file of traces holds, for each view, as plain values that have been looked through."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}: {error}") from None
    if not isinstance(data, dict) or not data or not all(isinstance(some, dict) and some for some in data.values()):
        raise ValueError(f'{path}: give {{"VIEW": {{"NAME": {{"circle": [[X, Y], ...]}}}}}}')
    for view, some in data.items():
        for name, one in some.items():
            kinds = [kind for kind in KINDS if isinstance(one, dict) and kind in one]
            if len(kinds) != 1 or (strange := set(one) - {*kinds, "part", "snap", "near"}):
                raise ValueError(f"{path}, {view}, {name}: give one of {', '.join(KINDS)}, and if you like part, snap and near" + (f", not {', '.join(sorted(strange))}" if len(kinds) == 1 else ""))
            kind = kinds[0]
            try:
                points = np.array([one[kind]] if kind == "inside" else one[kind], float)
                good = points.ndim == 2 and points.shape[1] == 2 and len(points) >= KINDS[kind] and np.isfinite(points).all()
                snap, near = float(one.get("snap", 0)), float(one.get("near", 0.07))
            except (TypeError, ValueError):
                good = False
            if not good or not 0 <= snap < math.inf or not 0 < near < 1 or not isinstance(one.get("part", ""), str):
                raise ValueError(f"{path}, {view}, {name}: {kind} takes {'one place, as [X, Y]' if kind == 'inside' else f'{KINDS[kind]} or more places, as [[X, Y], ...]'}. snap is in pixels, near from 0 to 1 and part a name")
            yield view, name, kind, points, one.get("part", ""), snap, near


def settled(view, name, kind, points, part, snap, near, art):
    """A trace with the line it stands for. art: the picture of its view, with how solid it is as one more colour."""
    tall, wide = art.shape[:2]
    if (points < 0).any() or (points > [wide, tall]).any():
        raise ValueError(f"{name}: outside {view}, which is {wide} x {tall}")
    if kind == "inside":
        patch = alike(art, points[0], near)
        line = contour(patch, 0.5)
        if not len(line):
            raise ValueError(f"{name}: nothing around that place has an edge. Try another near, which is {near:g}")
        return Trace(view, name, kind, points, part, widened(art, patch, line))
    drawn = points
    if snap:
        rough = corners(kind, points)
        drawn = snapped(art, rough, snap, kind in CLOSED)
        if drawn is None:
            raise ValueError(f"{name}: no edge within {snap:g} pixels of it to draw it to. Leave out snap, or make it larger")
    return Trace(view, name, kind, points, part, pieces(corners(kind, drawn) if kind in ROUND or not snap else drawn, kind in CLOSED))


def corners(kind, points):
    """A line through them, or the circle or ellipse that fits them best."""
    if kind not in ROUND:
        return points
    middle, axes = rounded(kind, points)
    turn = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    return middle + np.stack([np.cos(turn), np.sin(turn)], 1) @ axes


def rounded(kind, points):
    """The circle or ellipse that lies nearest to some points: its middle and its two half axes, one in each row."""
    centre, size = points.mean(0), np.ptp(points, axis=0).max() or 1
    x, y = ((points - centre) / size).T
    one = np.ones_like(x)
    try:
        if kind == "circle":
            a, b, c = np.linalg.lstsq(np.stack([2 * x, 2 * y, one], 1), x * x + y * y, rcond=None)[0]
            if np.linalg.matrix_rank(np.stack([x, y, one], 1), 1e-6) < 3:
                raise ValueError
            return centre + size * np.array([a, b]), np.eye(2) * size * math.sqrt(c + a * a + b * b)
        # A x² + B xy + (1 - A) y² + D x + E y + F = 0
        a, b, d, e, f = np.linalg.lstsq(np.stack([x * x - y * y, x * y, x, y, one], 1), -y * y, rcond=None)[0]
        form = np.array([[a, b / 2], [b / 2, 1 - a]])
        middle = np.linalg.solve(form, [-d / 2, -e / 2])
        long, ways = np.linalg.eigh(form / (middle @ form @ middle - f))
        if (long <= 0).any():
            raise ValueError
        return centre + size * middle, ways.T * size / np.sqrt(long)[:, None]
    except (ValueError, np.linalg.LinAlgError):
        raise ValueError(f"those places lie on no {kind}") from None


def pieces(points, closes):
    """The straight pieces of a line through some corners."""
    after = np.roll(points, -1, 0) if closes else points[1:]
    line = np.stack([points[:len(after)], after], 1)
    return line[np.any(line[:, 0] != line[:, 1], axis=1)]


def stepped(line, most):
    """Places all along it, none further than that from the next."""
    along = line[:, 1] - line[:, 0]
    many = np.maximum(np.ceil(np.hypot(*along.T) / most), 1).astype(int)
    which = np.repeat(np.arange(len(line)), many)
    share = (np.arange(len(which)) - np.repeat(np.cumsum(many) - many, many) + 0.5) / many[which]
    return line[which, 0] + along[which] * share[:, None]


def contour(field, level):
    """Where a picture of one value passes that level, between its dots and not along them."""
    f = np.asarray(field, np.float32) - level
    f = np.where(f == 0, 1e-7, f)
    a, b, c, e = f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]
    sides = (a, b), (b, c), (e, c), (a, e)
    hit = np.stack([(one > 0) != (other > 0) for one, other in sides])
    some = hit.any(0)
    y, x = np.nonzero(some)
    hit = hit[:, some]
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.stack([(one[some] / (one[some] - other[some])) for one, other in sides])
    zero = np.zeros(len(x))
    places = np.stack([np.stack([x + share[0], y + zero], 1), np.stack([x + 1, y + share[1]], 1), np.stack([x + share[2], y + 1], 1), np.stack([x + zero, y + share[3]], 1)], 1) + 0.5
    two, four = hit.sum(0) == 2, hit.all(0)
    which, side = np.nonzero(hit[:, two].T)
    found = [places[two][which, side].reshape(-1, 2, 2), places[four][:, [0, 3]], places[four][:, [1, 2]]]
    return np.concatenate(found)


def alike(art, place, near):
    """The patch around a place that looks like it does there, without its specks and pinholes."""
    tall, wide = art.shape[:2]
    x, y = np.minimum(place, [wide - 1, tall - 1]).astype(int)
    reach = max(1, round(max(tall, wide) / 400))
    smooth = picture.blur(art, max(1, reach // 2))
    own = np.median(smooth[max(y - reach, 0):y + reach + 1, max(x - reach, 0):x + reach + 1].reshape(-1, art.shape[2]), 0)
    like = np.abs(smooth - own).max(2) < near
    like[y, x] = True
    start = np.zeros_like(like)
    start[y, x] = True
    patch = picture.flood(start, like)
    full = ~picture.spread(~picture.spread(patch, 2 * reach), 2 * reach)  # closed over what's narrower than that
    return picture.blur(full.astype(np.float32), 1)


def steep(rgb, fine):
    """How much a picture changes at each dot, across and down, in whichever colour changes most there."""
    smooth = picture.blur(rgb, fine) * fine
    down, across = np.gradient(smooth, axis=(0, 1))
    most = np.hypot(down, across).argmax(2)[..., None]
    return np.take_along_axis(across, most, 2)[..., 0], np.take_along_axis(down, most, 2)[..., 0]


def crests(strength, along, least):
    """Where something changes most, one dot wide. along: for each axis, where it changes that way."""
    found = np.zeros(strength.shape, bool)
    for axis, here in enumerate(along):
        found |= here & (strength > np.roll(strength, 1, axis)) & (strength >= np.roll(strength, -1, axis))
    return found & (strength > least)


def own_lines(rgb, least=0.035):
    """The lines that a picture has in itself: edges, seams and borders of paint or shade. Weak ones count where they run on from a strong one."""
    across, down = steep(rgb, max(1, round(max(rgb.shape[:2]) / 512)))
    strength = np.hypot(across, down)
    weak = crests(strength, (abs(down) >= abs(across), abs(across) > abs(down)), least)
    weak[[0, 1, -2, -1]], weak[:, [0, 1, -2, -1]] = False, False
    near = picture.spread(weak, 1)
    return weak & picture.spread(weak & (strength > 2 * least), max(weak.shape), near)


def between(field, places):
    """What a picture of one value holds at places between its dots."""
    x, y = (np.clip(places[..., k] - 0.5, 0, field.shape[1 - k] - 1) for k in (0, 1))
    i, j = np.minimum(y.astype(int), field.shape[0] - 2), np.minimum(x.astype(int), field.shape[1] - 2)
    v, u = y - i, x - j
    return sum(field[i + a, j + b] * (v if a else 1 - v) * (u if b else 1 - u) for a in (0, 1) for b in (0, 1))


def strongest(art, places, side, offsets):
    """How far to the side of each place a picture changes most, and how much it does."""
    across, down = steep(art, 1)
    there = places[:, None] + side[:, None] * offsets[None, :, None]
    strength = abs(side[:, None, 0] * between(across, there) + side[:, None, 1] * between(down, there))
    strength = strength * (1 - 0.3 * (offsets / max(abs(offsets).max(), 1e-9)) ** 2)  # of two alike, the one that's nearer
    top = strength.max(1)
    best = offsets[strength.argmax(1)]
    near = np.where((strength >= 0.8 * top[:, None]) & (abs(offsets - best[:, None]) <= 2), strength, 0)  # a sharp edge changes as much on either side of it
    return np.where(top > 0, (near * offsets).sum(1) / np.maximum(near.sum(1), 1e-12), best), top


def widened(art, patch, line):
    """The line round a patch, moved out to where the picture changes most. The patch itself ends where it only begins to."""
    reach = max(3, round(max(art.shape[:2]) / 200))
    places, which = np.unique(line.reshape(-1, 2), axis=0, return_inverse=True)
    down, across = np.gradient(patch)
    side = -np.stack([between(across, places), between(down, places)], 1)
    side /= np.maximum(np.hypot(*side.T), 1e-9)[:, None]
    far, sure = strongest(art, places, side, np.arange(-1, reach + 0.25, 0.25))
    a, b = which.reshape(-1, 2).T
    total, weight = far * sure, sure + 1e-12
    for _ in range(2 * reach):  # each place goes about as far as its neighbours along the line do
        for field in total, weight:
            before = field.copy()
            np.add.at(field, a, before[b])
            np.add.at(field, b, before[a])
            field /= 3
    return (places + side * (total / weight)[:, None])[which].reshape(-1, 2, 2)


def snapped(art, points, reach, closes):
    """A rough line drawn to the strongest edge within reach of it, straight across from each place on it. Each place goes about as far as its neighbours do, and stays where there's no edge. None if
    that's so for most of them."""
    places = stepped(pieces(points, closes), 1.0)
    along = np.roll(places, -2, 0) - np.roll(places, 2, 0)
    if not closes:
        along[:2], along[-2:] = along[min(2, len(along) - 1)], along[max(-3, -len(along))]
    along /= np.maximum(np.hypot(*along.T), 1e-9)[:, None]
    side = along[:, ::-1] * [-1, 1]
    best, sure = strongest(art, places, side, np.arange(-reach, reach + 0.25, 0.5))
    best, sure = np.where(sure > FAINT, best, 0), np.where(sure > FAINT, sure, 0)
    if np.mean(sure > 0) < 0.5:
        return None
    half = max(2, round(reach))
    window = (np.arange(len(best))[:, None] + np.arange(-half, half + 1))
    window = window % len(best) if closes else window.clip(0, len(best) - 1)
    some, much = best[window], sure[window]
    order = np.argsort(some, 1)
    total = np.cumsum(np.take_along_axis(much, order, 1), 1)
    middle = (total >= total[:, -1:] / 2).argmax(1)
    best = np.take_along_axis(some, order, 1)[np.arange(len(some)), middle]
    best = best[window].mean(1)
    return places + side * best[:, None]


def nearest(points, others):
    """For each place the number of the nearest of some others, and how far that is."""
    tree = kdtree.KDTree(len(others))
    for i, (x, y) in enumerate(others):
        tree.insert((x, y, 0), i)
    tree.balance()
    found = [tree.find((x, y, 0)) for x, y in points]
    return np.array([one[1] for one in found], int), np.array([one[2] for one in found])


def fewer(points, most=3000):
    return points[np.linspace(0, len(points) - 1, most).round().astype(int)] if len(points) > most else points


class Lines(NamedTuple):
    """Places along a line in the picture and along the model's, and what of either there's something to hold it against for."""

    theirs: np.ndarray
    ours: np.ndarray
    free: np.ndarray  # whether the model has nothing else in front of it there
    seen: np.ndarray  # whether that part of the model's is in sight
    whole: bool  # whether ours is the same closed shape and nothing else, so that what one of them lacks counts as well


def lines(theirs, ours, whole, free=None, seen=None, most=3000):
    """Both with no more places than it takes."""
    free, seen = (np.ones(len(one), bool) if some is None else some for one, some in ((theirs, free), (ours, seen)))
    a, b = (fewer(np.arange(len(one)), most) for one in (theirs, ours))
    return Lines(theirs[a], ours[b], free[a], seen[b], whole)


def paired(two, flat=None):
    """For each place the number of the nearest on the other line, as theirs, ours and how far apart they are, from both sides where that means anything. What's covered pairs with nothing.
    flat: theirs moved somewhere else."""
    flat = two.theirs if flat is None else flat
    which, far = nearest(flat, two.ours)
    keep = two.free & two.seen[which]
    a, b, far = np.flatnonzero(keep), which[keep], far[keep]
    if two.whole:
        mine = np.flatnonzero(two.seen)
        back, more = nearest(two.ours[mine], flat)
        a, b, far = np.append(a, back), np.append(b, mine), np.append(far, more)
    return a, b, far


def compared(two, kind):
    """How our line lies beside theirs, or None where that can't be told."""
    size = np.ptp(two.theirs, axis=0).max()
    if kind in ROUND:
        other = two.ours[two.seen] if two.whole else two.ours[np.unique(nearest(two.theirs, two.ours)[0])]
        if len(other) < KINDS[kind]:
            return None
        try:
            (at, axes), (to, bigger) = rounded(kind, two.theirs), rounded(kind, other)
        except ValueError:
            return None
        larger, turned = math.sqrt(abs(np.linalg.det(bigger) / np.linalg.det(axes))), 0.0
        long = [(np.hypot(*one.T).max() / np.hypot(*one.T).min(), complex(*one[np.hypot(*one.T).argmax()])) for one in (axes, bigger)]
        if kind == "ellipse" and min(share for share, _ in long) > 1.05:  # one that's nearly round lies no way in particular
            turned = (math.degrees(np.angle(long[1][1] / long[0][1])) + 90) % 180 - 90
        turn = larger * np.exp(1j * math.radians(turned))
        centre = complex(*at)
        move = complex(*to) - turn * centre
    else:
        two = lines(*two[:2], two.whole, two.free, two.seen, 1200)
        starts, centre = [(1 + 0j, 0j)], complex(*two.theirs.mean(0))
        if two.whole:  # from where it lies, and from the other's place and size: a shape far off can settle with one side on the wrong line
            to = complex(*two.ours.mean(0))
            larger = np.hypot(*(two.ours - two.ours.mean(0)).T).mean() / max(np.hypot(*(two.theirs - two.theirs.mean(0)).T).mean(), 1e-9)
            starts += [(by + 0j, to - by * centre) for by in (1, larger)]
        turn, move = min((settle(two, kind, *start) for start in starts), key=lambda one: one[0])[1:]
    # What's left is measured once it's moved back by what's reported and by nothing else, or a wrong shape would look as if it fitted.
    back = ((two.ours @ [1, 1j]) - move) / turn
    far = paired(two._replace(ours=np.stack([back.real, back.imag], 1)))[2]
    if not len(far):
        return None
    way = turn * centre + move - centre
    return Fit(way.real, way.imag, abs(turn), math.degrees(np.angle(turn)), float(np.median(far)), float(far.max()), bool(np.percentile(far, 95) > 0.04 * size or far.max() > 0.15 * size))  # a corner that's only rounder is no other shape


def settle(two, kind, turn, move):
    """Their line turned, sized and moved onto ours in small steps, from a first guess. Gives how far apart they then are on average, the turn and the move."""
    a_, b_ = two.theirs @ [1, 1j], two.ours @ [1, 1j]
    for _ in range(40):
        now = turn * a_ + move
        which, other, far = paired(two, np.stack([now.real, now.imag], 1))
        if not len(far):
            return math.inf, turn, move
        good = far <= max(3 * np.median(far), 1e-6)
        a, b = a_[which[good]], b_[other[good]]
        from_, to = a.mean(), b.mean()
        new = (np.conj(a - from_) * (b - to)).sum() / max((abs(a - from_) ** 2).sum(), 1e-12)
        if kind not in CLOSED or not 0.5 < abs(new) < 2:  # how long a line is that goes on says nothing
            new /= abs(new) or 1
        shift = to - new * from_
        done = abs(new - turn) * np.ptp(two.theirs, axis=0).max() + abs(shift + new * from_ - move - turn * from_) < 1e-3
        turn, move = new, shift
        if done:
            break
    return far.mean(), turn, move


def put(fit, each, unit):
    """In words: where the model's line lies, as seen in the picture, and what's left of the gap once that's put right. each: how long a dot is."""
    from looks.survey.gauge import told

    said = []
    for much, more, less in (fit.right, "further right", "further left"), (fit.down, "lower", "higher"):
        if abs(much) >= 0.25:
            said.append(f"{told(abs(much) * each)} {unit} {more if much > 0 else less}")
    if abs(fit.larger - 1) >= 0.005:
        said.append(f"{told(abs(fit.larger - 1) * 100)} % {'larger' if fit.larger > 1 else 'smaller'}")
    if abs(fit.turned) >= 0.5:
        said.append(f"turned {told(abs(fit.turned))}° {'clockwise' if fit.turned > 0 else 'anticlockwise'}")
    left = f"alf within {told(fit.left * each)} {unit}, all within {told(fit.most * each)}"
    if said:
        return f"{', '.join(said)}{', and another shape' if fit.another else ''}. H{left} once that's put right"
    return f"another shape, which no move or size puts right, h{left}" if fit.another else f"in place and as large, h{left}"
