"""The page of cuts.py --between: a map of where two parts touch, gape and run into each other, and a cut through the worst of it. In the colours of a survey: dark is where both are at one place, yellow where
something's missing and red where there's too much."""
from pathlib import Path

import numpy as np

from gde import fit
from gde.changes import Place
from gde.sections import Model, across, beside, frame, seen_from
from gde.sheets import Drawer, Sheet
import looks
from looks.drawing import dots as d
from looks.survey import WASHES, gauge
from looks.survey.gauge import EDGE, FINER, INNER, WIDE, Window, fitted, told
from looks.survey.model import dots_of
from paper import Page, paint
import ties


class Pair(Drawer):
    """Draws two parts of one model. Each keeps its colour from cut to cut, and a place is called by what's wrong there."""

    def __init__(self, folder, model, engine, says):
        super().__init__(folder, (model,), None, 0, engine)
        self.says = says

    def wash(self, part):
        return WASHES[1 + part]  # what stands beyond a cut is as grey as the first of them

    def clash(self, art, parts):
        whole = np.zeros((2, *art.shape[:2]), np.float32)
        for part, (where, much) in parts.items():
            whole[part][where] = much
        return d.over(art, d.tint(looks.named("survey").colours["new"]), whole.min(0))

    def named(self, place):
        return self.says[id(place)]


def model_of(joint):
    """The two parts as one model in mm, as sections.read makes one of a whole file."""
    first = len(joint.parts[0].points)
    points = np.concatenate([part.points for part in joint.parts]) * 1000
    faces = np.concatenate([joint.parts[0].corners, joint.parts[1].corners + first])
    return Model("", points, faces, np.repeat([0, 1], [len(part.corners) for part in joint.parts]), [part.name for part in joint.parts], points[faces])


def places(joint):
    """What's worth a cut of its own, each with what it is: the widest gap and the deepest place inside."""
    found, i = [], ties.highest(joint.gaps, 1e-6)
    if joint.gaps[i] > joint.limit:
        found.append((Place(float(joint.gaps[i]), joint.points[i], joint.ends[i], [], 0), "Widest gap"))
    if joint.deepest and joint.deepest[0] > joint.limit:
        found.append((Place(float(joint.deepest[0]), joint.deepest[1], joint.deepest[2], [], 0), "Deepest inside"))
    return found


def map_(joint, window, path):
    """Each line as a spot, and between them whatever most of it is. Gives how much of each dot is drawn on."""
    colours = {name: d.tint(colour) for name, colour in looks.named("survey").colours.items()}
    wide, tall = dots_of(window, FINER)
    grid = np.zeros((4, fit.COUNT, fit.COUNT), np.float32)  # touching, apart, one in the other, and how far that goes
    touching = fit.touches(joint)
    row, column = fit.COUNT - 1 - joint.lines % fit.COUNT, joint.lines // fit.COUNT
    for k, on in enumerate((touching, ~touching & ~joint.inside, joint.inside)):
        grid[k, row, column] = on
    gaps, shared = joint.gaps / max(joint.gaps.max(), 1e-9), joint.shared / max(joint.shared.max(), 1e-9)
    grid[3, row, column] = np.where(joint.inside, shared, gaps) ** 0.7
    low, high = window.dots([joint.low, joint.low + fit.COUNT * joint.spacing], FINER)
    left, foot, right, top = *low, *high
    y, x = ((np.arange(tall) + 0.5 - top) / (foot - top) * fit.COUNT - 0.5, (np.arange(wide) + 0.5 - left) / (right - left) * fit.COUNT - 0.5)

    def at(one):
        i, j = (np.clip(np.floor(v), -1, fit.COUNT - 1).astype(int) for v in (y, x))
        v, u = np.clip(y - i, 0, 1)[:, None], np.clip(x - j, 0, 1)[None]
        one = np.pad(one, 1)
        i, j = i[:, None] + 1, j[None] + 1
        return (one[i, j] * (1 - u) + one[i, j + 1] * u) * (1 - v) + (one[i + 1, j] * (1 - u) + one[i + 1, j + 1] * u) * v

    much = np.stack([at(one) for one in grid[:3]])
    kind, there = much.argmax(0), d.softened(much.sum(0), 1.2 * (right - left) / fit.COUNT) > 0.5
    far = np.clip(at(grid[3] * grid[1:3].max(0)) / np.maximum(much[1:].max(0), 1e-3), 0, 1)
    art = np.broadcast_to(colours["field"], (tall, wide, 3)).copy()
    for k, (name, strong) in enumerate((("kept", 1.0), ("gone", 0.22 + 0.78 * far), ("new", 0.3 + 0.7 * far))):
        on = d.softened((there & (kind == k)).astype(np.float32), 1)
        art = d.over(art, colours["paper"] + (colours[name] - colours["paper"]) * np.broadcast_to(strong, (tall, wide))[..., None], on)
    edge = np.clip(d.slope(d.softened(there.astype(np.float32), 1)) * 2.2, 0, 1)
    d.save(path, d.over(art, colours["ink"], edge))
    return there.astype(np.float32)


def told_of(joint):
    """What it comes to, in a sentence or two."""
    share, inside = 100 * fit.touches(joint).mean(), 100 * joint.inside.mean()
    says = ["They touch all over where they face each other." if share > 99.95 else f"They touch on {told(share)} % of where they face each other." if share else
            f"They run into each other on {told(inside)} % of where they face each other." if inside else "They touch nowhere."]
    for place, name in places(joint):
        says.append(f"The {name.lower()} is {told(place.far)} mm.")
    return " ".join(says)


def draw(path, args, joint):
    """Gives what there is to say about how it was drawn."""
    wears, model = looks.named("survey"), model_of(joint)
    some = places(joint)
    drawer = Pair(Path(path).parent, model, args.engine, {id(place): name for place, name in some})
    page = Page(WIDE, wears)
    sheet = Sheet(drawer, page, 40, 90, 40) if args.bare else Sheet(drawer, page, 100)
    if not args.bare:
        a, b = (part.name for part in joint.parts)
        lines, foot = [f"{a} and {b}"], 196
        if gauge.letters.width(lines[0], "serif", 90) > INNER:  # then each has a line of its own
            lines = [f"{a} and", b]
        size = min(fitted(line, "serif", 150 if len(lines) == 1 else 110, INNER)[1] for line in lines)
        for line in lines:
            page.words(gauge.letters.lines(line, "serif", size, INNER, most=1)[0], EDGE - size * 0.04, foot, "name", size=size)
            foot += size * 1.08
        foot += 74 - size * 1.08
        says, small = fitted(told_of(joint), "text", 32, INNER)
        page.words(says, EDGE + 2, foot, "body", "soft", small)
        sheet.y = foot + 62

    def heading(text, says=""):
        if not args.bare:
            page.words(text, EDGE, sheet.y + 46, "title", size=54)
            page.words(says, WIDE - EDGE, sheet.y + 46, "body", "soft", 30, "right")
            sheet.y += 92

    # The map, seen along the lines.
    axes = frame(joint.direction)
    heading("Where they meet", f"seen from {seen_from(axes)}, along the joint's own direction")
    low, high = joint.low, joint.low + fit.COUNT * joint.spacing
    size = (high - low) * 1.12
    window = Window((low + high - size) / 2, (low + high + size) / 2, sheet.edge, sheet.y, sheet.inner, float(np.clip(sheet.inner * size[1] / size[0], sheet.inner * 0.36, sheet.inner * 0.66)))
    where = str(Path(path).parent / "joint.png")
    full = map_(joint, window, where)
    gauge.frame(page, window)
    page.picture(where, window.x, window.y, window.wide, window.tall, z=2)
    taken = []
    for k, (place, _) in enumerate(some):
        tip = window.put(place.start @ axes[:2].T)
        taken.append(gauge.free(tip, taken, gauge.busy(full, window), (window.x, window.y), (window.x + window.wide, window.y + window.tall)))
        for tone, thick in ("paper", 5), ("ink", 2.2):
            page.line([tip, taken[-1]], thick, tone, z=3)
        page.disc(*tip, 9, "ink", z=3)
        gauge.number(page, taken[-1], k + 1)
    sheet.y = window.y + window.tall + (92 if args.bare else 56)

    # Both parts cut open where it's worst, or through the middle of the joint.
    sheet.y += 72 * (not args.bare)
    if some:
        place = max((one for one, _ in some), key=lambda one: one.far)
        axes, at = across(place, model.focus), (place.start + place.end) / 2
    else:
        axes, at = frame(np.cross(joint.direction, frame(joint.direction)[0])), joint.points.mean(0)
    at = beside(drawer.pair, axes, at)
    heading("Cut open", f"seen from {seen_from(axes)}")
    flat = [model.points @ axes[:2].T]
    low, high = flat[0].min(0), flat[0].max(0)
    more = (high - low).max() * 0.05
    sheet.main(axes, at @ axes[2], low - more, high + more, [(k, place) for k, (place, _) in enumerate(some)])
    sheet.y += 30 if args.bare else 82
    sheet.plates([(k, place) for k, (place, _) in enumerate(some)])

    def paler(colour):
        def draw(x, y):
            page.panel(x, y, 66, 66, "ink")
            page.panel(x + 2.4, y + 2.4, 61.2, 61.2, colour, blend=[(0, "paper"), (1, colour)])
        return draw

    if not args.bare:
        touching, inside = fit.touches(joint), joint.inside
        entries = [("kept", "Touching", f"within {told(joint.limit)} mm", None)] if touching.any() else []
        if (~touching & ~inside).any():
            entries.append((None, f"{told(joint.gaps.max())} mm apart", "stronger is further, up to that", paler("gone")))
        if inside.any():
            most = joint.shared.max()
            entries.append((None, "One in the other", f"stronger is more, up to {told(most)} mm" if most else "a sheet inside a solid", paler("new")))
        entries += [(drawer.wash(k), part.name, "on the cuts", None) for k, part in enumerate(joint.parts)]
        sheet.key(entries)
        sheet.y += 90
    page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, sheet.y, 1 if args.bare else FINER, path)
    return [*dict.fromkeys(drawer.room.notes), *(f"{joint.unresolved} lines only graze an edge and aren't on the map" for _ in range(joint.unresolved > 0)),
            *(f"{joint.hidden} lines aren't on the map, since the nearest way to the other part leads through solid there" for _ in range(joint.hidden > 0))]
