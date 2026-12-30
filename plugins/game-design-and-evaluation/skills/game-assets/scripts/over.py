"""A model beside the pictures it's made from, each from the very place where that picture was taken, and with its outline laid over it. sight.py finds those places."""

import math
from pathlib import Path

from mathutils import Matrix
import numpy as np

from facts.eye import Eye
import measure
from measure import Problem
import picture
from studio import Studio
import views
import wants

RIM, FOLD, LINE = (1, 0.1, 0.05), (0, 0.75, 1), (1, 0.85, 0.1)  # where the model ends, where one part of it stands in front of another, and the grid
WAYS = ("toward its left", "toward its right"), ("back", "forward"), ("up", "down")  # along X, Y and Z, for a thing that faces -Y
ANOTHER = 25  # degrees: a picture from farther round than that shows another side
ROUND = 50  # degrees: whatever nobody looked at from within that far round is a side that nothing shows
TINT, THROUGH = (1, 0.52, 0.12), 0.4  # the model over a picture, and how strong it is unless somebody says
TITLE = 22  # the pixels above each picture that say what it is
SURE = 3, 2.5  # an outline that's off by less than this many pixels of the picture, or dots of ours, can still be the same one


class Frame:
    """A stretch of one picture, in pixels of that picture, drawn so many dots wide."""

    def __init__(self, view, low, high, wide):
        self.view, self.low, self.wide = view, np.asarray(low, float), wide
        across, down = np.asarray(high, float) - self.low
        self.grow = wide / across  # dots for each pixel of the picture
        self.tall = max(1, round(down * self.grow))

    def dots(self, pixels):
        return (np.asarray(pixels) - self.low) * self.grow

    def art(self, roll=0.0):
        """What the picture shows there, on its own background where it ends, and which dots lie inside it. roll: how far to turn that stretch about its middle."""
        left, top, width, height = self.view.crop
        whole = picture.artwork(self.view.art)[top : top + height, left : left + width]
        at = np.stack(np.meshgrid(np.arange(self.wide), np.arange(self.tall)), 2)
        at = (at + 0.5) / self.grow
        if roll:
            middle, (s, c) = np.array([self.wide, self.tall]) / 2 / self.grow, (math.sin(roll), math.cos(roll))
            at = (at - middle) @ np.array([[c, -s], [s, c]], np.float32) + middle
        at = at + self.low - 0.5
        soft = picture.blur(whole, int(0.5 / self.grow)) if self.grow < 1 else whole
        inside = ((at >= -0.5) & (at <= np.array([width, height]) - 0.5)).all(2)
        return np.where(inside[..., None], picture.sample(soft, at), np.median(picture.rim(whole), 0)).astype(np.float32), inside

    def of(self, other, mask):
        """What a mask over another stretch of the same picture says here."""
        y, x = np.mgrid[: self.tall, : self.wide]
        dots = np.floor(other.dots((np.stack([x, y], 2) + 0.5) / self.grow + self.low)).astype(int)
        inside = ((dots >= 0) & (dots < [other.wide, other.tall])).all(2)
        dots = np.where(inside[..., None], dots, 0)
        return inside & mask[dots[..., 1], dots[..., 0]]

    def shoot(self, studio):
        """The model through that camera, only this stretch of what it sees."""
        eye, lens, view = studio.eye, studio.eye.data, self.view
        across = self.wide / self.grow
        middle = self.low + np.array([self.wide, self.tall]) / 2 / self.grow
        world = np.eye(4)
        world[:3, :3] = view.rotation.T @ np.diag([1, -1, -1])
        eye.rotation_euler = Matrix(world.tolist()).to_euler()
        eye.location = (view.place * studio.scale).tolist()
        lens.type, lens.sensor_fit, lens.angle = "PERSP", "HORIZONTAL", 2 * math.atan(across / 2 / view.focal)
        lens.shift_x, lens.shift_y = ((middle - view.center) / across * [1, -1]).tolist()
        far = float(np.linalg.norm(view.place)) + studio.reach
        lens.clip_start, lens.clip_end = far * 1e-3 * studio.scale, far * 10 * studio.scale
        shot = studio.expose("", eye.rotation_euler.z, [self.wide, self.tall])
        lens.shift_x = lens.shift_y = 0  # for whoever looks next
        return shot


class Seen:
    """What one frame shows of the model, dot by dot, worked out with numbers alone."""

    def __init__(self, frame, parts):
        self.frame, view = frame, frame.view
        corners = np.concatenate([part.points[part.corners] for part in parts]).astype(float)
        self.whose = np.repeat(np.arange(len(parts)), [len(part.corners) for part in parts])
        there = corners @ view.rotation.T + view.shift
        ahead = there[..., 2].min(1) > 1e-6 * np.abs(there).max()
        there, self.whose = there[ahead], self.whose[ahead]
        dots = frame.dots(view.center + view.focal * there[..., :2] / there[..., 2:])
        size = max(frame.wide, frame.tall)
        # Straightened out like this, a picture with perspective is one without. One over the distance runs evenly across a flat triangle in it, which the distance itself doesn't.
        flat = np.stack([dots[..., 0], -1 / there[..., 2], -dots[..., 1]], 2)
        who, near = Eye(flat, 0, 0, (size / 2, 0, -size / 2), size / 2, size).nearest()
        self.who = who.reshape(size, size)[: frame.tall, : frame.wide]
        self.solid = self.who >= 0
        self.far = np.where(self.solid, 1 / np.where(self.solid, near.reshape(size, size)[: frame.tall, : frame.wide], 1), np.inf)

    def places(self, down, across):
        """Where in the scene the model is at these dots."""
        pixels = (np.stack([across, down], -1) + 0.5) / self.frame.grow + self.frame.low
        return self.frame.view.place + self.frame.view.toward(pixels) * np.atleast_1d(self.far[down, across])[:, None]

    def folds(self, size):
        """Where the surface breaks off and something farther away goes on, inside the outline. A steep slope isn't one, because there the next steps are as large."""
        out = np.zeros(self.solid.shape, bool)
        for axis in (0, 1):
            far = np.moveaxis(np.where(self.solid, self.far, np.nan), axis, 0)
            step = np.abs(np.diff(far, axis=0))
            if len(step) < 3:
                continue
            with np.errstate(invalid="ignore"):
                breaks = step[1:-1] > np.maximum(3 * np.fmax(step[:-2], step[2:]), 0.004 * size)
            np.moveaxis(out, axis, 0)[1:-2] |= breaks
        return out


def beside(studio, subject, args):
    """The same for the ordinary look, where what sight.py measured lies with the model: up to two pictures, from different sides, that show what's looked at largest. The model is bare clay from then on."""
    seen, name = views.load(args.measured), Path(args.measured).name
    lost = [one for one, view in seen.items() if not Path(view.art).is_file()]
    gone = [f"{name} was measured in {seen.pop(one).art} too, which isn't there any more" for one in lost]
    if isinstance(args.near, list):
        points = np.array([args.near[:3]])
    else:
        points = measure.positions(subject.parts, measure.select(subject.parts, args.near)) if args.near else np.concatenate([part.points for part in subject.parts])
    found, chosen = [], []
    for one, view in seen.items():
        flat, ahead = view.project(points), points @ view.rotation[2] + view.shift[2]
        inside = ((flat >= 0) & (flat <= [view.width, view.height])).all(1) & (ahead > 0)
        if inside.mean() > 0.5 and (much := uncovered(view, subject, args.near)):
            found.append((much, one))
    ways = {one: seen[one].aim(points.mean(0))[2] for _, one in found}
    if found:
        chosen = [max(found)[1]]  # the largest, and beside it the one that comes nearest to a right angle with it, because that shows how deep things are
        across, other = min((abs(ways[one] @ ways[chosen[0]]), one) for _, one in found)
        chosen += [other] * int(across < math.cos(math.radians(ANOTHER)))
    if not chosen:
        return [], [f"{name} lies with the model, but none of its pictures shows {'that place' if args.near else 'most of the model'}", *gone], None
    args.over_name = name
    if args.style == "color":  # paint hides the forms that are to be compared
        studio = Studio(studio.scratch, subject.size, type(args)(**{**vars(args), "style": "clay"}))
    try:
        rows, lines, worst = lay(studio, subject, args, seen, chosen, light=args.style in ("color", "clay"))
    except Problem as problem:
        return [], [f"{name} lies with the model, but {problem}"], None
    lines[0] = f"from {name}, which lies with the model, {lines[0]}"
    if unseen := [side for side, way in views.SIDES.items() if all(way @ other < math.cos(math.radians(ROUND)) for other in ways.values())]:
        lines.append(f"no picture in {name} shows {'that place' if args.near else 'it'} from {', '.join(unseen)}")
    if len(seen) > len(chosen):
        lines.append(f"{name} has {len(seen) - len(chosen)} more: --over {args.measured} shows all of them")
    return rows, lines + gone, worst


def uncovered(view, subject, where):
    """How much of a picture shows the thing or, where it's looked at closely, that part or place of it and not something in front of it. 0 where most of that is hidden."""
    if not where:
        flat = view.project(np.concatenate([part.points for part in subject.parts]))
        return float(np.ptp(flat, 0).prod())
    frame, middle = near("", view, subject, where, 160)
    whole = Seen(frame, subject.parts)
    if isinstance(where, list):
        ys, xs = np.nonzero(whole.solid)
        there = np.linalg.norm(whole.places(ys, xs) - middle, axis=1) < span(where, subject) if len(ys) else np.zeros(1)
        return float(there.sum() / frame.grow**2) if there.mean() > 0.05 else 0.0
    chosen = [i for i, _ in measure.select(subject.parts, where)]
    alone = Seen(frame, [subject.parts[i] for i in chosen]).solid.sum()
    there = np.isin(whole.whose[np.where(whole.solid, whole.who, 0)], chosen) & whole.solid
    return float(there.sum() / frame.grow**2) if there.sum() > 0.3 * alone else 0.0


def through(art, shot, solid, strength):
    """The model over the picture, in a colour of its own, as strong as that. 0 leaves only the picture."""
    tinted = np.clip(shot.mean(2, keepdims=True) * 1.5 * np.array(TINT), 0, 1)
    return np.where(solid[..., None], art + (tinted - art) * strength, art).astype(np.float32)


def lay(studio, subject, args, seen=None, names=None, light=False):
    """Rows of the picture, the model from the same place and both over each other, what the outlines say, and the part on which they lie farthest apart. light: the model once more, in a light that
    grazes it."""
    seen = seen or views.load(args.over)
    names = names or ([args.only_view] if args.only_view else list(seen))
    if args.only_view and args.only_view not in seen:
        raise Problem(f"no picture there is called {args.only_view}, only {', '.join(seen)}")
    marks = np.array(list(seen.points.values()) or [subject.low])
    if (marks.min(0) > subject.high).any() or (marks.max(0) < subject.low).any():
        raise Problem(f"the model stands somewhere else than the points in {args.over_name}. It has to stand where they do, in metres")
    wide, rows, worst = args.width // (3 + light) - 4, [], (0, None)
    second = ", the same in a light that grazes it, which shows ridges that the first one hides" * light
    lines = [f"each row: the picture, the model from where that was taken{second}, and the model in orange over the picture, with its outline (red) and inner edges (blue). --opacity 0 to 1 says how strong"]
    for name in names:
        view = seen[name]
        try:
            frame, focus = near(name, view, subject, args.near, wide) if args.near else (None, (subject.low + subject.high) / 2)
            frame, art, model, said, off = told(name, around(view, subject, wide), frame, subject)
        except Problem as problem:
            if name == names[-1] and not rows:
                raise
            lines.append(str(problem))
            continue
        lines, worst = lines + said, max(worst, off, key=lambda one: one[0])
        shot = frame.shoot(studio)[..., :3]
        laid = through(art, shot, model.solid, THROUGH if args.through is None else args.through)
        laid[model.folds(subject.size)] = FOLD
        laid[picture.spread(picture.spread(model.solid, 1) & ~model.solid, 1)] = RIM
        tiles = [(f"picture: {name}", art), ("the model from there", shot), ("the model over the picture", laid)]
        if light:
            studio.grazing = True
            tiles.insert(2, ("light grazing it", frame.shoot(studio)[..., :3]))
            studio.grazing = False
        if args.grid:
            step = args.grid * view.focal / float((view.rotation @ focus + view.shift)[2]) * frame.grow
            if not 8 <= step <= max(wide, frame.tall):
                raise Problem(f"squares of {measure.length(args.grid)} come out {step:.0f} dots wide in {name}. Take {'larger' if step < 8 else 'smaller'} ones")
            for _, tile in tiles[:2]:
                squares(tile, step)
        row = np.full((TITLE + frame.tall + 4, args.width, 4), (0.05, 0.05, 0.05, 1), np.float32)
        for i, (words, tile) in enumerate(tiles):
            row[:TITLE, i * (wide + 4) :][:, :wide] = picture.caption(words, wide, TITLE)
            row[TITLE:, i * (wide + 4) :][: frame.tall, :wide, :3] = tile
        rows.append([row])
    if args.grid:
        lines.append(f"squares: {measure.length(args.grid)} wide where the thing {'you came close to' if args.near else ''} is, counted across and down. They show where something is. Look without them to judge its form".replace("  ", " "))
    return rows, [*lines, wants.INSIDE], worst[1]


def around(view, subject, wide):
    """All of the thing, in the picture and as the model has it, with a little room."""
    whole = Frame(view, (0, 0), (view.width, view.height), math.ceil(wide * min(1, 3 * view.width / view.height)))
    flat = view.project(np.concatenate([part.points for part in subject.parts]))
    size = np.array([view.width, view.height], float)
    low, high = np.clip(flat.min(0), -size / 2, size), np.clip(flat.max(0), 0, size * 1.5)
    empty = picture.paper(whole.art()[0])
    if plain(empty):
        ys, xs = np.nonzero(~empty)
        first, last = np.array([xs.min(), ys.min()]) / whole.grow, np.array([xs.max() + 1, ys.max() + 1]) / whole.grow
        if (last - first).prod() < 4 * (high - low).prod():  # or else more is in the picture than this thing
            low, high = np.minimum(low, first), np.maximum(high, last)
    middle, half = (low + high) / 2, (high - low) / 2 + 0.05 * (high - low).max()
    half[0] = max(half[0], half[1] / 1.5)
    return Frame(view, middle - half, middle + half, wide)


def plain(empty):
    return 0.03 < empty.mean() < 0.98


def near(name, view, subject, where, wide):
    """The square around one part or place in this picture, and the middle of it in the scene."""
    if isinstance(where, list):
        middle = np.array(where[:3])
        centre, half = view.project(middle)[0], 1.05 * span(where, subject) * view.focal / float((view.rotation @ middle + view.shift)[2])
    else:
        points = measure.positions(subject.parts, measure.select(subject.parts, where))
        middle, flat = (points.min(0) + points.max(0)) / 2, view.project(points)
        centre, half = (flat.min(0) + flat.max(0)) / 2, max(np.ptp(flat, 0)) * 0.575
    if (centre + half < 0).any() or (centre - half > [view.width, view.height]).any():
        raise Problem(f"that place lies outside {name}, so there's nothing to compare in it")
    return Frame(view, centre - half, centre + half, wide), middle


def span(where, subject):
    """How far around a place to look, in metres."""
    return where[3] if len(where) == 4 else subject.size * 0.06


def squares(tile, step):
    """A grid over a picture, counted across and down from 1."""
    for axis in (0, 1):
        for k in range(int(tile.shape[axis] / step) + 1):
            at = int(k * step)
            if k and at < tile.shape[axis]:
                line = tile[at] if axis == 0 else tile[:, at]
                line[:] = line * 0.35 + np.array(LINE) * 0.65
            if at + min(step, 26) < tile.shape[axis] and step > 24:
                picture.number(tile, *((at + 3, 2) if axis else (2, at + 3 + 20 * (k == 0))), k + 1)


def told(name, frame, closer, subject):
    """The stretch to show, the picture and the model there, and what the two outlines say, where the picture has a plain background to tell one by, and how far off the worst place is, on which part. closer: only the gaps in there."""
    (art, inside), model = frame.art(), Seen(frame, subject.parts)
    said = f"{name}, from {', '.join(f'{v:.2f}' for v in frame.view.place)}: "
    if not (model.solid & inside).any():
        raise Problem(f"the model isn't in {name} at all. It has to stand where the measured points do, in metres")
    empty, shown = picture.paper(art), (frame, art, model)
    if closer:
        shown = closer, closer.art()[0], Seen(closer, subject.parts)
        if not shown[2].solid.any():
            raise Problem(f"nothing of the model is at that place in {name}")
    if not plain(empty):
        return *shown, [said + "its background isn't plain, so only your eyes can compare the outlines"], (0, None)
    drawn = picture.spread(~picture.spread(empty, max(1, round(frame.grow / 2))), 1) & inside  # without crumbs, and without the dots that are half background
    solid = model.solid & inside
    same, (away, better) = share(drawn, solid), slid(drawn, solid)
    if better < 0.5:
        return *shown, [said + "its outline can't be told, because more than this thing stands out from the background there, or else the model stands somewhere else or is still far from it. So compare them by eye"], (0, None)
    off = np.hypot(*away) * float(np.median(model.far[solid])) / frame.view.focal / frame.grow
    said += f"outline {same:.0%} the same"
    if off > 0.01 * subject.size and 1 - better < (1 - same) / 2:  # what a mere move would mend isn't a fault of its form
        return *shown, [said + f", and {better:.0%} if all of it went {measure.length(off)} {way(frame.view, away)}. So see to its place, its size or the camera before its form"], (0, None)
    if closer:
        drawn, inside = closer.of(frame, drawn), closer.of(frame, inside)
        solid = shown[2].solid & inside
    least = max(SURE[0], SURE[1] / frame.grow) * shown[0].grow
    found = gaps(drawn, solid, shown[2], subject, shown[0], least)
    return *shown, [said, *(f"- {text}" for _, text, _ in found)], (found[0][0] / shown[0].grow, found[0][2]) if found else (0, None)


def share(a, b):
    return (a & b).sum() / max((a | b).sum(), 1)


def slid(drawn, solid):
    """How many dots right and down the model would have to go to cover most of what's drawn, and how much would be the same then."""
    h, w = drawn.shape
    both = np.fft.irfft2(np.fft.rfft2(drawn, (2 * h, 2 * w)) * np.conj(np.fft.rfft2(solid, (2 * h, 2 * w))), (2 * h, 2 * w))
    y, x = np.unravel_index(int(both.argmax()), both.shape)
    most = both[y, x]
    return np.array([x - 2 * w * (x > w), y - 2 * h * (y > h)]), most / max(drawn.sum() + solid.sum() - most, 1)


def gaps(drawn, solid, model, subject, frame, least):
    """The places where the two outlines lie farthest apart, the worst first: how many dots that is, in words how far, where and which way the model has to go there, and on which part."""
    found = []
    if not solid.any() or solid.all():
        return []
    edge = np.argwhere(picture.spread(solid, 1) & picture.spread(~solid, 1))  # where the model ends
    for much, only in ((True, solid & ~drawn), (False, drawn & ~solid)):
        deep, left = np.zeros(only.shape), only
        while left.any():  # every round takes a dot off all round, so the middle of the widest place stays longest
            deep += left
            left = ~picture.spread(~left, 1)
        for _ in range(3):
            y, x = np.unravel_index(int(deep.argmax()), deep.shape)
            if 2 * deep[y, x] < least:
                break
            ends = edge[np.hypot(*(edge - [y, x]).T).argmin()]
            at = np.array([y, x])
            if not much:  # the dot that shows the model nearest to there
                dots = np.argwhere(solid)
                at = dots[np.hypot(*(dots - at).T).argmin()]
            size = 2 * deep[y, x] * float(model.far[tuple(at)]) / frame.view.focal / frame.grow
            place = model.places(at[:1], at[1:])[0]
            part = subject.parts[model.whose[model.who[tuple(at)]]].name
            found.append((2 * deep[y, x], f"{measure.length(size)} too {'much' if much else 'little'} at {', '.join(f'{v:.3g}' for v in place)} on {part}, seen from there: the outline would have to go {way(frame.view, ([y, x] - ends)[::-1])}", part))
            ys, xs = np.ogrid[: deep.shape[0], : deep.shape[1]]
            deep[np.hypot(ys - y, xs - x) < max(0.12 * max(deep.shape), 3 * deep[y, x])] = 0
    return sorted(found, reverse=True)[:4]


def way(view, dots):
    """A direction in a picture, right and down, as one or two directions of the scene."""
    along = dots[0] * view.rotation[0] + dots[1] * view.rotation[1]
    along = along / max(np.linalg.norm(along), 1e-9)
    strong = [i for i in np.argsort(-np.abs(along)) if abs(along[i]) > 0.38]
    return " and ".join(WAYS[i][int(along[i] < 0)] for i in strong)
