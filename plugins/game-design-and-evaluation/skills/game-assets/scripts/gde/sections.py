"""Sections in a single world frame. Nothing from Blender's scene survives opening the next file."""
import math
from pathlib import Path
import sys

import numpy as np

import cuts
from facts.eye import Eye
from gde.changes import Step, numbers
from looks.drawing import dots
import looks
from looks.radiograph import _ray
import measure
from measure import Problem
from paper import Page, paint, type as letters
import scene
import ties


def middle(points):
    return (points.min(0) + points.max(0)) / 2


def read(path, part):
    scene.load(path)
    parts = measure.collect()
    focus = None
    if part:
        selected = []
        for i, ids in measure.select(parts, part):
            p = parts[i]
            within = np.isin(p.corners, ids)
            whole = within.all(1)
            selected.append(p.points[p.corners[whole if whole.any() else within.any(1)]])
        focus = np.concatenate(selected) * 1000
    offsets = np.cumsum([0] + [len(p.points) for p in parts])
    return (np.concatenate([p.points for p in parts]) * 1000,
            np.concatenate([p.corners + k for p, k in zip(parts, offsets)])), focus


def unit(vector):
    return vector / math.hypot(*vector)


def frame(normal):
    """Keep Z up on upright cuts, X right on level ones."""
    _, y, z = np.eye(3)
    right = unit(np.cross(normal, z)) if math.hypot(*normal[:2]) > 1e-8 else unit(np.cross(y, normal))
    if right[ties.highest(abs(right))] < 0:
        right = -right
    up = np.cross(normal, right)
    if up[2] < 0 or (up[2] == 0 and up[1] < 0):
        up = -up
    return np.array([right, up, normal])


def cut(triangles, axes, at):
    heights = triangles @ axes[2]
    level = at @ axes[2]
    triangles = triangles[(heights.min(1) <= level) & (heights.max(1) >= level)]
    a, b, _ = _ray._cut((triangles - at) @ axes.T, np.ones(len(triangles), bool), 0)
    return np.stack([a, b], 1)[np.any(a != b, axis=1)]


def choose(args, focus, change):
    points = focus.reshape(-1, 3)
    centre = middle(points)
    normal, distance = args.plane or (None, None)
    if normal is not None:
        normal = unit(np.array(normal))
    if change and not (args.part or args.mark or args.plane):
        far, a, b, *_ = change
        span = np.ptp(points, axis=0).max()
        if far > span * 1e-6:
            # Through both ends of the gap and the middle of the model, to avoid grazing its edge.
            across = unit(b - a)
            direction = np.cross(across, centre - a)
            if direction.any() and np.ptp(points @ unit(direction)) < span * 1e-7:
                direction = np.cross(across, direction)
            if np.linalg.norm(direction) < span * 1e-6:
                direction = ties.best(frame(across)[:2], key=lambda n: np.ptp(points @ n))
            return frame(unit(direction)), (a + b) / 2, change
    if normal is not None and change and not (args.mark or args.part) and distance is None:
        # Keep the requested orientation. Prefer the changed place if the plane crosses it.
        _, start, end, *_ = change
        through = (start + end) / 2
        if len(cut(focus, frame(normal), through)):
            return frame(normal), through, None
    if args.mark:
        centre = np.array(args.mark)
    if distance is not None:
        centre += normal * (distance - centre @ normal)
    normals = [normal] if normal is not None else np.eye(3)[[1, 2, 0]]
    choices = []
    for n in normals:
        axes = frame(n)
        offsets = [0]
        if not args.mark and distance is None:
            extent = np.ptp(points @ n)
            offsets.extend(extent * np.array([-.2, .2, -.4, .4]))
        for offset in offsets:
            at = centre + n * offset
            lines = cut(focus, axes, at)
            choices.append((np.linalg.norm(lines[:, 1] - lines[:, 0], axis=1).sum(), axes, at))
    length, axes, at = ties.best(choices, key=lambda item: item[0])
    if not length and args.part:
        raise Problem(f"no section through {args.part!r} here. Try another plane or point")
    return axes, at, None


def clipped(lines, radius):
    """Intersect each segment with the square, without moving its visible length."""
    a, delta = lines[:, 0], lines[:, 1] - lines[:, 0]
    parallel = delta == 0
    lo, hi = [(side - a) / np.where(parallel, 1, delta) for side in (-radius, radius)]
    first = np.where(parallel, 0, np.minimum(lo, hi)).max(1).clip(min=0)
    last = np.where(parallel, 1, np.maximum(lo, hi)).min(1).clip(max=1)
    keep = (last > first) & ~(parallel & (abs(a) > radius)).any(1)
    return a[keep, None] + np.stack([first, last], 1)[keep, :, None] * delta[keep, None]


def crossings(lines, radius):
    for i, name in enumerate(("right", "up")):
        x, y = lines[:, :, i], lines[:, :, 1 - i]
        hit = (y.min(1) <= 0) & (y.max(1) >= 0) & (y[:, 0] != y[:, 1])
        a, b = x[hit].T
        c, d = y[hit].T
        places = np.sort(a + (b - a) * c / (c - d))
        places = places[np.diff(places, prepend=-np.inf) > radius * 1e-7]
        if len(places):
            print(f"  {name} from cross (mm): {numbers(places[:24])}" + (" ..." if len(places) > 24 else ""))
            if len(places) > 1:
                print(f"  intervals (mm): {numbers(np.diff(places[:24]))}")


VIEWS = (("Front", 0, 0), ("Right", 90, 0), ("Top", 0, 90))
SIZE = 376
HEAT = ["#487eff", "#29dace", "#b5eb55", "#ffb134", "#ff555d"]


class Guide:
    """Three fixed projections. Keep the same frame even where a piece has disappeared."""

    def __init__(self, models, path, steps):
        self.folder = Path(path).parent
        low = np.min([points.min(0) for points, _ in models], 0)
        high = np.max([points.max(0) for points, _ in models], 0)
        self.centre = (low + high) / 2
        extent = high - low
        self.peak = max((step.peak[0] for step in steps), default=0)
        self.views = []
        points, faces = models[-1]
        triangles = points[faces]
        for axis, (name, around, up) in zip((1, 0, 2), VIEWS):
            half = max(np.delete(extent, axis).max(), extent.max() / 32) * .56
            eye = Eye(triangles, around, up, self.centre, half, SIZE)
            who, depth = eye.nearest()
            on = (who >= 0).reshape(SIZE, SIZE)
            height = depth.reshape(on.shape)
            down, right = np.gradient(np.where(on, height / eye.step, 0))
            tone = .38 + (.22 + .14 * down - .11 * right) / np.sqrt(1 + down**2 + right**2)
            rgb = np.where(on[..., None], tone[..., None] * [.78, .9, 1], dots.tint("#162639"))
            if not on.any():  # a sheet seen edge on
                for start in range(0, len(triangles), 4096):
                    ends = SIZE / 2 + (triangles[start:start+4096] - self.centre) @ eye.axes[:2].T * [1 / eye.step, -1 / eye.step]
                    rgb = dots.over(rgb, dots.tint("#778899"), dots.strokes(ends.reshape(-1, 2), np.roll(ends, 1, 1).reshape(-1, 2), 1, SIZE, SIZE))
            self.views.append((name, eye.axes[:2].T * [1 / eye.step, -1 / eye.step], rgb))

    def row(self, page, y, draw, places=(), axes=None):
        for i, (name, projection, rgb) in enumerate(self.views):
            x = 56 + 396 * i

            def project(points):
                return SIZE / 2 + (points - self.centre) @ projection

            tile = self.folder / f"{name}-{y}.png"
            dots.save(tile, draw(rgb.copy(), project))
            page.picture(tile, x, y, SIZE, SIZE)
            labels = []
            for k, (_, point, _) in enumerate(places):
                tip = project(point) + (x, y)
                for dx, dy in ((32, -32), (-32, 32), (32, 32), (-32, -32), (0, 58), (0, -58), (32, 78), (32, -78), (-32, 78), (-32, -78), (78, 32), (78, -32), (-78, 32), (-78, -32)):
                    pos = tip + (dx, dy)
                    if not (x + 18 < pos[0] < x + SIZE - 18 and y + 18 < pos[1] < y + SIZE - 18):
                        continue
                    if any(math.dist(pos, other) < 36 for other in labels):
                        continue
                    page.line([tip, pos], 3, "#111c2b", z=1.5)
                    page.line([tip, pos], 1.4, "#ffffff", z=1.5)
                    page.disc(*pos, 32, "#ffffff")
                    page.disc(*pos, 29, "#111c2b")
                    page.words(str(k+1), pos[0], pos[1]+7, "label", "#ffffff", 20, "middle")
                    labels.append(pos)
                    break
            if axes is None:
                page.words(name, x + SIZE / 2, y + SIZE + 30, "label", size=23, align="middle")
            else:
                page.words(name, x + 6, y + SIZE + 40, "label", size=24)
                for shift, title, axis, colour in ((128, "right", axes[0], "#ffcf68"), (266, "up", axes[1], "#76e5ff")):
                    centre = np.array([x + shift, y + SIZE + 32])
                    direction = axis @ projection
                    if np.linalg.norm(direction) < .05 * np.linalg.norm(projection[:, 0]):
                        page.disc(*centre, 9, colour)
                    else:
                        along = unit(direction)
                        tip = centre + 17 * along
                        side = along[::-1] * [6, -6]
                        page.line([centre - 17 * along, tip], 3, colour)
                        page.line([tip - 9 * along + side, tip, tip - 9 * along - side], 3, colour)
                    page.words(title, centre[0] + 28, centre[1] + 8, "label", colour, 22)
        return y + SIZE + (50 if axes is not None else 30)

    def locate(self, page, y, lines, axes, at, radius, change):
        page.words("Cut through all versions    /    white inside the frame    /    gold outside    /    ring at the focus", 56, y, "label", size=24)
        focus = (change[1] + change[2]) / 2 if change else at

        def trace(rgb, project):
            for segments, thick, colour in ((lines, 3, "#ffbc44"), (clipped(lines, radius), 2, "#ffffff")):
                a, b = project(at + segments @ axes[:2]).transpose(1, 0, 2)
                rgb = dots.over(rgb, dots.tint(colour), dots.strokes(a, b, thick, SIZE, SIZE))
            x, yy = project(focus)
            rows, cols = np.ogrid[:SIZE, :SIZE]
            r = np.hypot(cols - x, rows - yy)
            rgb[abs(r - 10) < 3] = dots.tint("#111c2b")
            rgb[abs(r - 10) < 1.5] = dots.tint("#ffbc44")
            return rgb

        return self.row(page, y + 20, trace, axes=axes)

    def changes(self, page, y, step):
        i, peak = step.first, step.peak[0]
        page.words(f"Surface gaps    {i+1} to {i+2}", 56, y, "title", size=38)
        page.words(f"Sampled peak   {peak:.5g} mm", 1224, y, "label", size=28, align="right")
        page.words(f"Est. area above {step.threshold:.4g} mm", 56, y + 46, size=23)
        for j, side in enumerate(step.sides):
            area = side.areas.sum()
            page.words(f"{i+j+1}    {area:.5g} mm²   ({area/side.total:.3%})", 488 + j * 375, y + 46, "label", cuts.COLOURS[i+j], size=21)
        if not step.places:
            return y + 46
        # All steps on one scale, with room for smaller changes near zero.
        limits = self.peak * np.array([.001, .02, .1, .5])
        limits = limits[limits > step.threshold]
        colours = HEAT[-len(limits)-1:]
        palette = np.array([dots.tint(c) for c in colours])
        for k, (colour, value) in enumerate(zip(colours, [step.threshold, *limits])):
            x = 56 + k * 233
            page.panel(x, y + 75, 27, 17, colour)
            page.words(f"> {value:.4g} mm", x + 37, y + 92, size=21)

        def through(rgb, project):
            x, yy = project(step.points).astype(int).T
            far = np.zeros((SIZE, SIZE))
            np.maximum.at(far, (yy, x), step.distances)
            # Keep even isolated hits visible. The areas are measured before projection.
            for axis in (0, 1):
                far = np.maximum.reduce([np.roll(far, d, axis) for d in range(-2, 3)])
            return np.where((far > 0)[..., None], palette[np.searchsorted(limits, far)], rgb)

        places = step.places if len(step.places) > 1 else []
        y = self.row(page, y + 117, through, places)
        page.words("Both surfaces over the last model. Colour shows the largest nearby gap, including hidden surfaces.", 56, y + 42, size=23, colour="soft")
        y += 42
        if places:
            if step.count > len(places):
                y += 40
                page.words(f"Showing the {len(places)} largest peaks of {step.count} places. --all-places lists them all.", 56, y, size=22)
            y += 46
            for x, title in zip((56, 175, 380, 820, 1020), ("Place", "Peak gap", "World position (mm)", f"Area on {i+1}", f"Area on {i+2}")):
                page.words(title, x, y, "label", size=22)
            for k, (far, point, areas) in enumerate(places):
                y += 35
                row = [str(k+1), f"{far:.5g} mm", ", ".join(f"{v:.5g}" for v in point), *(f"{v:.5g} mm²" for v in areas)]
                for x, text in zip((56, 175, 380, 820, 1020), row):
                    page.words(text, x, y, size=22)
        return y


def draw(path, names, lines, axes, at, radius, change, part, guide, trace, steps):
    page = Page(1280, looks.plain("#111c2b", "bold"))

    heading = letters.lines(part or "Section", "black", 44, 490, most=1)[0]
    page.words(heading, 65, 60, "title", size=44)
    title = f"Gap   {change[3]+1} to {change[4]+1}     /     {change[0]:.5g} mm sampled" if change else "World coordinates    /    mm"
    page.words(title, 1215, 58, "label", size=30, align="right")
    y = 110
    for i, (name, segments) in enumerate(zip(names, lines)):
        x = 65 + 575 * (i % 2)
        colour = cuts.COLOURS[i]
        page.line([(x, y - 9), (x + 45, y - 9)], 6, colour)
        label = f"{i+1}   {name}" + ("" if len(segments) else "  (outside)")
        page.words(letters.lines(label, "text", 27, 490, most=1)[0], x + 65, y, colour=colour, size=27)
        if i % 2 or i == len(names) - 1:
            y += 42
    y = guide.locate(page, y, trace, axes, at, radius, change) + 58
    shown = np.where(abs(at) < radius * 1e-7, 0, at)
    page.words(f"Cross    ({numbers(shown)}) mm", 65, y, size=24)
    y += 36

    def direction(axis):
        return ", ".join(f"{v:.3g}" if abs(v) > 1e-6 else "0" for v in axis)

    page.words(f"Right    ({direction(axes[0])})        Up    ({direction(axes[1])})", 65, y, size=24, colour="soft")
    centre, scale = np.array([690, y + 572]), np.array([535, -535]) / radius

    def put(point):
        return centre + point * scale

    step = 10 ** math.floor(math.log10(radius / 4))
    step *= next(m for m in (1, 2, 5, 10) if m * step >= radius / 5)
    page.panel(155, y + 37, 1070, 1070, "#162639")
    for k in range(-math.floor(radius / step), math.floor(radius / step)+1):
        v = step * k
        for a, b in (((v, -radius), (v, radius)), ((-radius, v), (radius, v))):
            page.line([put(a), put(b)], 1.5, "#385167" if k else "#87a2ba")
        page.words(f"{v:.4g}", put(v)[0], y + 1146, size=23, align="middle")
        page.words(f"{v:.4g}", 136, put(v)[1]+8, size=23, align="right")
    page.words("mm", 85, y + 1146, "label", size=24, align="right")
    for i, segments in enumerate(lines):
        thick = 3.5 + 2 * (len(lines) - 1 - i)
        for a, b in put(segments):
            if math.dist(a, b) > 1e-7:
                cap = unit(b - a) * thick / 2
                page.line([a - cap, b + cap], thick, cuts.COLOURS[i])
    if change:
        _, a, b, first, last = change
        ends = put((np.array([a, b]) - at) @ axes[:2].T)
        page.line(ends, 2, "#ffffff")
        for point, index in zip(ends, (first, last)):
            page.disc(*point, 17, "#ffffff")
            page.disc(*point, 11, cuts.COLOURS[index])
    if not change or np.linalg.norm(ends - centre, axis=1).min() > 18:
        page.disc(*centre, 12, "#ffffff")
        page.disc(*centre, 6, "#111c2b")
    y += 1146
    for step in steps:
        y = guide.changes(page, y + 85, step)
    page.panel(0, 0, page.wide, y + 48, "#111c2b", z=-1)
    paint.paint(page.marks, page.wide, y + 48, 1, path)


def main():
    path, *argv = sys.argv[sys.argv.index("--")+1:]
    args = cuts.parse(argv)
    try:
        print("CPU: triangle sections, nearest surfaces and ruler in mm (no scene rendering)")
        models, names = [], []
        for i, (name, file) in enumerate(args.models):
            model, focus = read(file, args.part if i == len(args.models) - 1 else None)
            models.append(model)
            names.append(f"{i+1} {name}")
        steps = [Step(models, names, i, args) for i in range(len(models) - 1)]
        gaps = [step.peak for step in steps if step.peak[0] > 0]
        change = ties.best(gaps, key=lambda item: item[0]) if gaps else None
        if focus is None:
            points, faces = models[-1]
            focus = points[faces]
        axes, at, marked = choose(args, focus, change)
        lines = [cut(points[faces], axes, at) for points, faces in models]
        if not any(map(len, lines)):
            raise Problem("the plane misses every surface. Try another offset or omit --plane")
        radius = args.radius
        if marked and not radius and np.ptp(np.concatenate(lines).reshape(-1, 2), axis=0).max() > 40 * marked[0]:
            radius = 8 * marked[0]  # otherwise the marks cover the gap
            print(f"close up, {2 * radius:.6g} mm across")
        if not (args.mark or args.part or radius):
            visible = np.concatenate(lines).reshape(-1, 2)
            if marked:
                visible = np.vstack([visible, (np.array(marked[1:3]) - at) @ axes[:2].T])
            shift = middle(visible)
            at = at + shift @ axes[:2]
            lines = [one - shift for one in lines]
        if not radius:
            radius = 0.65 * np.ptp(focus.reshape(-1, 3), axis=0).max() if args.part else 1.08 * max(abs(one).max(initial=0) for one in lines)
        if marked:
            reach = abs((np.array(marked[1:3]) - at) @ axes[:2].T).max()
            if args.radius and reach > radius:
                raise Problem(f"the gap extends outside this frame. Use --radius {reach * 1.1:.5g} or larger")
            if not args.radius:
                radius = max(radius, reach * 1.08)
        trace = np.concatenate(lines)
        lines = [clipped(one, radius) for one in lines]
        if not any(map(len, lines)):
            raise Problem("nothing crosses inside the frame. Try a larger --radius")
        print(f"cross ({numbers(at)}) mm, normal ({numbers(axes[2])}), right ({numbers(axes[0])}), up ({numbers(axes[1])})")
        for name, one in zip(names, lines):
            print(f"{name}: " + (f"visible span {numbers(np.ptp(one.reshape(-1, 2), axis=0))} mm" if len(one) else "outside this cut"))
            crossings(one, radius)
        draw(path, [name for name, _ in args.models], lines, axes, at, radius, marked, args.part, Guide(models, path, steps), trace, steps)
    except (Problem, OSError) as error:
        sys.exit(f"error: {error}")
