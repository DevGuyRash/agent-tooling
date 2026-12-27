"""Sculpting with numbers: strokes of clay that melt into one another, cuts and swellings, and at the end one even skin over all of it.

A stroke is a solid that says how far any point is from its surface, less than 0 inside. Clay keeps strokes in the order they're laid on, so a cut only cuts what was
there before it. Nothing here opens Blender. Lengths are in metres.
"""
from concurrent.futures import ThreadPoolExecutor
import math
import os

import numpy as np

from ...shape import Shape, smooth

BLOCK = 8  # so many cells of clay along each side of a block, and one corner more
CORNERS = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)])
EDGES = [(a, b) for a in range(8) for b in range(a + 1, 8) if np.abs(CORNERS[a] - CORNERS[b]).sum() == 1]


def long(v):
    """How long each row is."""
    return np.sqrt(np.einsum("...i,...i->...", v, v))


class Stroke:
    """A solid. parts: rows of (far, low, high), solids that count as one. far(points) says how far each point is from the surface, and low and high are the corners of a box round it."""

    def __init__(self, *parts):
        self.parts = [(far, np.asarray(low, np.float32), np.asarray(high, np.float32)) for far, low, high in parts]
        self.low, self.high = np.min([low for _, low, _ in self.parts], 0), np.max([high for _, _, high in self.parts], 0)

    def measured(self, points, low, high, room):
        """How far points are from it, for those of their groups that come within `room` of it: which groups those are, and the numbers. low, high: a box round each group.
        What's farther off is said to be very far, whichever group it's in, so that a point always gets the same number."""
        to, hit = None, np.zeros(len(points), bool)
        for solid, a, b in self.parts:
            near = np.all((low <= b + room) & (high >= a - room), 1)
            if near.any():
                some = points[near]
                value = solid(some)
                partly = ~np.all((low[near] >= a - room) & (high[near] <= b + room), 1)
                if partly.any():
                    value[partly] = np.where(np.all((some[partly] >= a - room) & (some[partly] <= b + room), -1), value[partly], 1e6)
                to = np.full(points.shape[:2], 1e6, np.float32) if to is None else to
                to[near] = np.minimum(to[near], value)
                hit |= near
        rows = np.flatnonzero(hit)
        return rows, to[rows] if len(rows) else None

    def moved(self, by=(0, 0, 0), turn=None, size=1.0):
        """The same elsewhere, turned first."""
        by, turn = np.asarray(by, np.float32), np.eye(3, dtype=np.float32) if turn is None else np.asarray(turn, np.float32).reshape(3, 3)

        def there(far, low, high):
            corners = (np.stack(np.meshgrid(*zip(low, high), indexing="ij"), -1).reshape(-1, 3) * size) @ turn.T + by
            return (lambda p: far((p - by) @ turn / size) * size), corners.min(0), corners.max(0)

        return Stroke(*(there(*part) for part in self.parts))

    def mirrored(self):
        """The same on the other side, across x = 0."""
        flip = np.array([-1, 1, 1], np.float32)
        return Stroke(*((lambda p, far=far: far(p * flip), [-high[0], low[1], low[2]], [-low[0], high[1], high[2]]) for far, low, high in self.parts))


class Limb(Stroke):
    """A chain of straight pieces, each thicker or thinner at its end than at its start, measured all at once. a: where each starts. way: where it goes from there. thick: the radii
    at its start and at its end, one or two of them. frame: for two, the way the first goes, the way the second goes and the way ahead, as columns."""

    def __init__(self, a, way, thick, frame=None):
        self.a, self.way, self.thick, self.frame = a, way, thick, frame
        self.long = np.maximum(np.einsum("ij,ij->i", way, way), 1e-12)
        r = thick.max((1, 2))[:, None]
        self.lows, self.highs = np.minimum(a, a + way) - r, np.maximum(a, a + way) + r
        self.low, self.high = self.lows.min(0), self.highs.max(0)

    def measured(self, points, low, high, room):
        group, piece = np.nonzero(np.all((low[:, None] <= self.highs + room) & (high[:, None] >= self.lows - room), 2))
        if not len(group):
            return group, None
        way, thick = self.way[piece][:, None], self.thick[piece]
        off = points[group] - self.a[piece][:, None]
        share = np.clip(np.einsum("pni,pi->pn", off, self.way[piece]) / self.long[piece][:, None], 0, 1)
        off -= way * share[..., None]
        if self.frame is None:
            far = long(off) - (thick[:, 0] + (thick[:, 1] - thick[:, 0]) * share)
        else:
            r = thick[:, 0][:, None] + (thick[:, 1] - thick[:, 0])[:, None] * share[..., None]
            far = oval(np.einsum("pni,pij->pnj", off, self.frame[piece]), np.concatenate([r, r.min(-1, keepdims=True)], -1))
        far[far > room] = 1e6
        first = np.flatnonzero(np.concatenate([[True], group[1:] != group[:-1]]))
        return group[first], np.minimum.reduceat(far, first, 0)

    def mirrored(self):
        flip = np.array([-1, 1, 1], np.float32)
        return Limb(self.a * flip, self.way * flip, self.thick, None if self.frame is None else self.frame * flip[None, :, None])


def both(*strokes):
    """Strokes and the same ones on the other side."""
    return [one for stroke in strokes for one in (stroke, stroke.mirrored())]


def ball(at, size, turn=None):
    """Round, or stretched if size is three numbers. turn: a 3 x 3 turn."""
    at, r = np.asarray(at, np.float32), np.broadcast_to(np.asarray(size, np.float32), 3)
    turn = None if turn is None else np.asarray(turn, np.float32).reshape(3, 3)
    wide = r if turn is None else np.sqrt((turn**2) @ r**2)

    def far(p):
        off = p - at
        if np.ptp(r) == 0:
            return long(off) - r[0]
        return oval(off if turn is None else off @ turn, r)

    return Stroke((far, at - wide, at + wide))


def oval(off, r):
    """How far points are from an oval with those three radii, which is exact along its axes and close elsewhere."""
    a, b = long(off / r), long(off / (r * r))
    return np.maximum(a * (a - 1) / np.maximum(b, 1e-9), -r.min(-1))


def limb(points, thick, side=None, steps=None):
    """An arm, a neck, a horn, a root or a muscle through a few points. thick: a radius for each, or two where it's flatter one way: the first along `side`, the second across it.
    steps: how many straight pieces it's made of."""
    points, thick = np.asarray(points, np.float32), np.asarray(thick, np.float32)
    steps = steps or 5 * (len(points) - 1)
    path = smooth(points, steps + 1) if len(points) > 2 else np.linspace(points[0], points[1], steps + 1)
    flat = thick.ndim == 2
    size = np.maximum(smooth(np.column_stack([thick, thick[:, :1]] if flat else [thick] * 3), steps + 1), 1e-4)[:, : 2 if flat else 1].astype(np.float32)
    path = path.astype(np.float32)
    way, frame = np.diff(path, axis=0), None
    if flat:
        ahead = way / np.maximum(long(way), 1e-9)[:, None]
        first = np.asarray(side, np.float32) - ahead * (ahead @ np.asarray(side, np.float32))[:, None]
        first /= np.maximum(long(first), 1e-9)[:, None]
        frame = np.stack([first, np.cross(ahead, first), ahead], -1).astype(np.float32)
    return Limb(path[:-1], way, np.stack([size[:-1], size[1:]], 1), frame)


def hull(rows, square=2.0, caps=(0.0, 0.0)):
    """A body that lies along y, as a fish, a boat or a bird, through stations of (y, its top, its widest height, its bottom, half its width there). square: 2 is round, and
    more fills out the corners. One for all, or a row of (above, below) for each station. caps: over how many metres its two ends are rounded off to nothing."""
    rows = np.asarray(rows, np.float32)
    square = np.broadcast_to(np.asarray(square, np.float32).reshape(-1, 2) if np.ndim(square) else np.float32(square), (len(rows), 2))
    fine = smooth(np.arange(len(rows), dtype=np.float32)[:, None].repeat(3, 1), 24 * (len(rows) - 1) + 1)[:, 0]
    table = np.stack([through(np.arange(len(rows)), column, fine) for column in np.column_stack([rows, square]).T], -1)
    ys = np.linspace(rows[0, 0], rows[-1, 0], 1200, dtype=np.float32)
    top, mid, low, half, over, under = (np.interp(ys, table[:, 0], table[:, i]).astype(np.float32) for i in range(1, 7))
    step, shut = ys[1] - ys[0], np.ones(len(ys), np.float32)
    for cap, inward in zip(caps, (ys - ys[0], ys[-1] - ys)):
        if cap:
            shut *= np.sqrt(np.maximum(1 - np.clip(1 - inward / cap, 0, 1) ** 2, 1e-6))
    up, down, half = (np.maximum(v * shut, 1e-3) for v in (top - mid, mid - low, half))
    said = np.stack([mid, up, down, half, over, under, *(np.gradient(v, step) for v in (mid, up, down, half))])

    def far(p):
        at = np.clip((p[..., 1] - ys[0]) / step, 0, len(ys) - 1.001)
        i = at.astype(np.int32)
        share = at - i
        mid_, up_, down_, half_, over_, under_, dmid, dup, ddown, dhalf = said[:, i] * (1 - share) + said[:, i + 1] * share
        x, z = np.abs(p[..., 0]), p[..., 2] - mid_
        above = z > 0
        high, dhigh, n = np.where(above, up_, down_), np.where(above, dup, ddown), np.where(above, over_, under_)
        a, b = (x / half_) ** n, (np.abs(z) / high) ** n
        total = np.maximum(a + b, 1e-9)
        size = total ** (1 / n)
        k = size / total
        gx, gz = k * a / np.maximum(x, 1e-6), k * b / np.maximum(np.abs(z), 1e-6)
        gy = -k * (a * dhalf / half_ + b * dhigh / high) - np.where(above, gz, -gz) * dmid
        flat = gx * gx + gz * gz
        out = np.maximum((size - 1) / np.sqrt(np.maximum(flat + np.minimum(gy * gy, 9 * flat), 1e-12)), -np.minimum(half_, high))
        past = np.maximum(np.maximum(ys[0] - p[..., 1], p[..., 1] - ys[-1]), 0)
        out = np.where(past > 0, np.hypot(np.maximum(out, 0), past), out)
        return np.where(np.abs(out) > 0.1 * half.max(), np.sign(out) * (0.1 * half.max() + (np.abs(out) - 0.1 * half.max()) * 0.6), out)  # careful far off, where it only guesses

    return Stroke((far, [-half.max(), ys[0], low.min()], [half.max(), ys[-1], top.max()]))


def wing(rows, blunt=0.02, full=0.32):
    """A flat thing that reaches out along x, as a fin, a flipper or an ear, through stations of (x, y of its front edge, y of its back edge, how thick it is, z of its middle).
    blunt: how thick its back edge is. full: how far back it's thickest."""
    rows = np.asarray(rows, np.float32)
    fine = np.linspace(0, len(rows) - 1, 24 * (len(rows) - 1) + 1)
    table = np.stack([through(np.arange(len(rows)), column, fine) for column in rows.T], -1)
    xs = np.linspace(rows[0, 0], rows[-1, 0], 900, dtype=np.float32)
    front, back, thick, lift = (np.interp(xs, table[:, 0], table[:, i]).astype(np.float32) for i in range(1, 5))
    step, half = xs[1] - xs[0], np.maximum(thick / 2, 1e-3)
    thin = np.minimum(blunt / 2, half)
    # Balls in a row from its front edge to its back edge, each as large as it's thick there.
    said = np.stack([front + 0.55 * half, np.maximum(back - thin, front + 0.56 * half), half, thin, lift, *(np.gradient(v, step) for v in (front, back, lift))])

    def far(p):
        at = np.clip((p[..., 0] - xs[0]) / step, 0, len(xs) - 1.001)
        i = at.astype(np.int32)
        share = at - i
        first, last, half_, thin_, lift_, dfront, dback, dlift = said[:, i] * (1 - share) + said[:, i + 1] * share
        y = p[..., 1]
        u = np.clip((y - first) / (last - first), 0, 1)
        thick_ = np.where(u < full, half_ * (0.55 + 0.45 * np.sin(np.pi / 2 * u / full)), thin_ + (half_ - thin_) * np.cos(np.pi / 2 * (u - full) / (1 - full)) ** 1.2)
        aside = np.maximum(first - y, 0) / np.sqrt(1 + dfront**2) + np.maximum(y - last, 0) / np.sqrt(1 + dback**2)
        past = np.maximum(np.maximum(xs[0] - p[..., 0], p[..., 0] - xs[-1]), 0)
        return np.sqrt(aside**2 + (p[..., 2] - lift_) ** 2 / (1 + dlift**2) + past**2) - thick_

    more = half.max()
    return Stroke((far, [xs[0] - more, front.min() - more, (lift - half).min()], [xs[-1] + more, back.max() + more, (lift + half).max()]))


def through(at, values, where):
    """Numbers at other places on the smooth curve through the ones that are known."""
    at, values = np.asarray(at, float), np.asarray(values, float)
    slope = np.gradient(values, at)
    i = np.clip(np.searchsorted(at, where, "right") - 1, 0, len(at) - 2)
    width = at[i + 1] - at[i]
    t = (where - at[i]) / width
    return (2 * t**3 - 3 * t**2 + 1) * values[i] + (t**3 - 2 * t**2 + t) * width * slope[i] + (3 * t**2 - 2 * t**3) * values[i + 1] + (t**3 - t**2) * width * slope[i + 1]


def beyond(at, way):
    """Everything on one side of a plane: `way` points out of it."""
    at, way = np.asarray(at, np.float32), np.asarray(way, np.float32)
    way = way / np.linalg.norm(way)
    return Stroke((lambda p: (p - at) @ way, [-np.inf] * 3, [np.inf] * 3))


class Clay:
    """What's being sculpted."""

    def __init__(self):
        self.laid, self.slack = [], 0.0

    def add(self, *strokes, soft=0.0, of=None):
        """Lays solids on. soft: over how many metres each melts into what's there. of: the name of the part it belongs to, for shares()."""
        self.laid += [("add", stroke, soft, of, None) for stroke in strokes]
        return self

    def cut(self, *strokes, soft=0.0):
        """Takes solids away. soft: how far the edge is rounded."""
        self.laid += [("cut", stroke, soft, None, None) for stroke in strokes]
        return self

    def keep(self, stroke, soft=0.0):
        """Takes away everything outside of a solid that is one part, as a ball or what beyond() gives."""
        self.laid.append(("keep", stroke, soft, None, None))
        return self

    def swell(self, *strokes, by, over):
        """Raises the surface by so many metres where it's inside a solid, less and less over `over` metres round it. A negative `by` presses it in."""
        self.laid += [("swell", stroke, over, None, by) for stroke in strokes]
        self.slack += abs(by)
        return self

    def box(self):
        """The corners of a box round all that was laid on."""
        added = [stroke for how, stroke, *_ in self.laid if how == "add"]
        soft = max((soft for how, _, soft, *_ in self.laid if how == "add"), default=0) / 4
        return np.min([one.low for one in added], 0) - soft - self.slack, np.max([one.high for one in added], 0) + soft + self.slack

    def _far(self, points, reach):
        """points: groups of points that lie close together. Right wherever the surface is no farther than `reach`, and at least that much elsewhere."""
        low, high = points.min(1), points.max(1)
        first, last = low.min(0), high.max(0)
        far = np.full(points.shape[:2], 1e6, np.float32)
        soft_ = np.array([soft for _, _, soft, _, _ in self.laid])
        most = reach + self.slack + 1.3 * soft_.max(initial=0)
        lows, highs = np.array([one.low for _, one, *_ in self.laid]), np.array([one.high for _, one, *_ in self.laid])
        near_by = np.array([how == "keep" for how, *_ in self.laid]) | np.all((first <= highs + most) & (last >= lows - most), 1)
        # A stroke has to be known as far off as any later one here still melts into it.
        softest = np.maximum.accumulate((soft_ * near_by)[::-1])[::-1]
        for i in np.flatnonzero(near_by):
            how, stroke, soft, _, more = self.laid[i]
            if how == "keep":
                far = -melted(-far, -stroke.parts[0][0](points), soft)
                continue
            rows, to = stroke.measured(points, low, high, reach + self.slack + 1.3 * softest[i])
            if not len(rows):
                continue
            if how == "add":
                far[rows] = melted(far[rows], to, soft)
            elif how == "cut":
                far[rows] = -melted(-far[rows], to, soft)
            else:
                far[rows] -= more * (1 - np.clip(to / soft, 0, 1) ** 2) ** 2
        return far

    def far(self, points, reach):
        """How far each point is from the surface, right to within `reach` of it."""
        points = np.asarray(points, np.float32)
        order, groups = bunched(points, 256 if len(points) > 4000 else 2)
        out = np.empty(len(points), np.float32)
        out[order] = np.concatenate(shared(lambda rows: self._far(rows, reach).ravel(), groups, 400))[: len(points)]
        return out

    def shares(self, points, names, soft):
        """How much of each point belongs to each named part, which adds up to 1. soft: over how many metres one part gives way to the next."""
        if forgotten := {of for how, _, _, of, _ in self.laid if how == "add"} - {None, *names}:
            raise ValueError(f"what lies on {', '.join(sorted(forgotten))} would go with every part alike. Name them too")
        points = np.asarray(points, np.float32)
        order, groups = bunched(points)
        strokes = [[stroke for _, stroke, _, of, _ in self.laid if of == name] for name in names]

        reach = max(8 * soft, 0.02 * float(np.ptp(points, axis=0).max()))  # what's farther off than that has no say

        def share(rows):
            far, low, high = np.full((len(names), *rows.shape[:2]), 1e6, np.float32), rows.min(1), rows.max(1)
            for i, some in enumerate(strokes):
                for stroke in some:
                    near, to = stroke.measured(rows, low, high, reach)
                    if len(near):
                        far[i, near] = np.minimum(far[i, near], to)
            amount = np.exp(-np.minimum((far - far.min(0)) / soft, 60.0))
            return (amount / amount.sum(0)).reshape(len(names), -1)

        out = np.empty((len(names), len(points)), np.float32)
        out[:, order] = np.concatenate(shared(share, groups, 100), 1)[:, : len(points)]
        return out

    def skin(self, grain, over=2, crumbs=0):
        """One even mesh over all of it, with cells of `grain` metres. over: how often its corners are spread out evenly on the surface. crumbs: loose bits of fewer corners than that are
        left out, which come off where something is thinner than a cell."""
        low, high = self.box()
        low, high = low - 2 * grain, high + 2 * grain
        side = BLOCK * grain
        levels = max(0, math.ceil(math.log2(max((high - low).max() / side / 6, 1))))
        width = side * 2**levels
        blocks = np.stack(np.meshgrid(*(np.arange(math.ceil((b - a) / width)) for a, b in zip(low, high)), indexing="ij"), -1).reshape(-1, 3)
        while True:  # the blocks that the surface goes through, found in larger ones first
            half = math.sqrt(3) / 2 * width
            middle = (low + (blocks + 0.5) * width).astype(np.float32)
            room = 1.25 * half + 2 * self.slack
            blocks = blocks[np.abs(np.concatenate(shared(lambda rows: self._far(rows, room)[:, 0], middle[:, None], 4000))) < room]
            if width <= side * 1.001:
                break
            blocks, width = (blocks[:, None] * 2 + CORNERS).reshape(-1, 3), width / 2
        steps = np.stack(np.meshgrid(*[np.arange(BLOCK + 1)] * 3, indexing="ij"), -1).reshape(-1, 3)
        found = shared(lambda some: self._cells(some, steps, low, grain), blocks, 96)
        keys, spots, signs = (np.concatenate([one[i] for one in found]) for i in range(3))
        order = np.argsort(keys)
        keys, spots, signs = keys[order], spots[order], signs[order]
        shape = Shape(low + spots * grain, np.concatenate([self._quads(keys, signs, axis) for axis in range(3)]))
        return self.settled(without(shape, crumbs) if crumbs else shape, grain, over)

    def settled(self, shape, grain, over=1):
        """A skin with its corners spread out evenly and laid back on the surface."""
        for _ in range(over):
            shape = Shape(even(shape), shape.faces, shape.notes)
            shape.points -= normals(shape) * np.clip(self.far(shape.points, 2 * grain), -grain, grain)[:, None]
        return shape

    def struck(self, start, way, reach):
        """Where lines from `start` first meet the surface when they go `way`. Those that never do end `reach` metres on."""
        way = np.broadcast_to(np.asarray(way, np.float32), np.shape(start))
        way, gone = way / long(way)[:, None], np.zeros(len(start), np.float32)
        for _ in range(24):
            gone = np.minimum(gone + np.clip(self.far(start + way * gone[:, None], reach), 0, None) * 0.9, reach)
        return start + way * gone[:, None]

    def _cells(self, blocks, steps, low, grain):
        """The cells of some blocks that the surface goes through: a number for each, where its corner of the mesh lies, and which of its own corners are inside."""
        n = BLOCK + 1
        far = self._far((low + (blocks[:, None] * BLOCK + steps) * grain).astype(np.float32), 3 * grain).reshape(-1, n, n, n)
        inside = far < 0
        many = sum(inside[:, x : x + BLOCK, y : y + BLOCK, z : z + BLOCK].astype(np.int8) for x, y, z in CORNERS)
        b, x, y, z = np.nonzero((many > 0) & (many < 8))
        at = np.stack([far[b, x + i, y + j, z + k] for i, j, k in CORNERS], 1)
        spot, count = np.zeros((len(b), 3), np.float32), np.zeros(len(b), np.float32)
        for i, j in EDGES:
            crossed = (at[:, i] < 0) != (at[:, j] < 0)
            share = np.where(crossed, at[:, i] / np.where(crossed, at[:, i] - at[:, j], 1), 0)
            spot += crossed[:, None] * (CORNERS[i] + share[:, None] * (CORNERS[j] - CORNERS[i]))
            count += crossed
        cell = blocks[b] * BLOCK + np.stack([x, y, z], -1)
        return number(cell), cell + spot / count[:, None], at < 0

    @staticmethod
    def _quads(keys, signs, axis):
        """A face for every edge along one axis that the surface crosses, between the four cells round it."""
        a, b = [i for i in range(3) if i != axis]
        step = np.eye(3, dtype=np.int64)
        crossed = np.flatnonzero(signs[:, 0] != signs[:, int(step[axis] @ [4, 2, 1])])
        ring = [keys[crossed] - number(step[a] * i + step[b] * j) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))]
        at = [np.minimum(np.searchsorted(keys, key), len(keys) - 1) for key in ring]
        whole = np.logical_and.reduce([keys[i] == key for i, key in zip(at, ring)])
        quads = np.stack(at, -1)[whole]
        back = signs[crossed, 0][whole] == (axis == 1)
        quads[back] = quads[back, ::-1]
        return quads


def number(cell):
    """One number for each cell."""
    cell = np.asarray(cell, np.int64)
    return (cell[..., 0] << 42) + (cell[..., 1] << 21) + cell[..., 2]


def melted(a, b, soft):
    """The nearer of two surfaces, run together where they come within `soft` of each other."""
    if not soft:
        return np.minimum(a, b)
    h = np.maximum(soft - np.abs(a - b), 0) / soft
    return np.minimum(a, b) - h * h * soft / 4


def shared(work, rows, many):
    """work() on so many rows at a time, on all of the processor's cores. Numpy lets go of Python while it counts, so threads are enough."""
    pieces = [rows[i : i + many] for i in range(0, len(rows), many)] or [rows]
    if len(pieces) == 1:
        return [work(pieces[0])]
    with ThreadPoolExecutor(min(len(pieces), os.cpu_count() or 1, 16)) as pool:
        return list(pool.map(work, pieces))


def bunched(points, many=256):
    """Points in groups of those that lie close together: their order, and the groups. The last point fills up the last group."""
    low = points.min(0)
    cell = np.minimum(((points - low) / max(float(np.ptp(points, axis=0).max()), 1e-9) * 1023.99).astype(np.int64), 1023)
    code = np.zeros(len(points), np.int64)
    for bit in range(10):  # neighbours in space get numbers that are close together
        for axis in range(3):
            code |= ((cell[:, axis] >> bit) & 1) << (3 * bit + axis)
    order = np.argsort(code)
    full = np.concatenate([order, np.full(-len(order) % many, order[-1])])
    return order, points[full].reshape(-1, many, 3)


# -- what can be known about a skin, and done to it -------------------------------------------------------------------------------------------


def normals(shape):
    """Which way the surface faces at each corner."""
    out = np.zeros((len(shape.points), 3))
    for rows, _ in shape.faces:
        p = shape.points[rows].astype(np.float64)
        face = np.cross(p[:, 2] - p[:, 0], p[:, 3 if rows.shape[1] > 3 else 1] - p[:, 1 if rows.shape[1] > 3 else 0])
        face = -face if rows.shape[1] == 3 else face
        for i in range(rows.shape[1]):
            for axis in range(3):
                out[:, axis] += np.bincount(rows[:, i], face[:, axis], len(out))
    return (out / np.maximum(long(out), 1e-20)[:, None]).astype(np.float32)


def beside(shape):
    """Every corner with each corner it shares an edge with. In a closed skin the two faces at an edge run along it in opposite ways, so each pair comes up once each way."""
    return np.concatenate([np.stack([rows[:, i], rows[:, (i + 1) % rows.shape[1]]], -1) for rows, _ in shape.faces for i in range(rows.shape[1])])


def without(shape, few):
    """The same skin without its loose bits of fewer corners than that."""
    pairs, first = beside(shape), np.arange(len(shape.points))
    while True:  # every corner takes the smallest number of all that hang together with it
        now = first.copy()
        np.minimum.at(now, pairs[:, 0], first[pairs[:, 1]])
        now = now[now]
        if (now == first).all():
            break
        first = now
    keep = np.bincount(first, minlength=len(first))[first] >= few
    number_ = np.cumsum(keep) - 1
    return Shape(shape.points[keep], [(number_[rows[keep[rows[:, 0]]]], made_of) for rows, made_of in shape.faces], {name: note[keep] for name, note in shape.notes.items()})


def spread(values, pairs, rounds=1):
    """Numbers at the corners of a skin, each evened out with its neighbours' so many times."""
    many = np.maximum(np.bincount(pairs[:, 0], minlength=len(values)), 1)
    for _ in range(rounds):
        if values.ndim == 1:
            values = 0.5 * values + 0.5 * np.bincount(pairs[:, 0], values[pairs[:, 1]], len(values)) / many
        else:
            values = 0.5 * values + 0.5 * np.stack([np.bincount(pairs[:, 0], v[pairs[:, 1]], len(values)) / many for v in values.T], -1)
    return values.astype(np.float32)


def even(shape):
    """Its corners, each half way to the middle of its neighbours."""
    return spread(shape.points, beside(shape))


def finer(shape, where):
    """The same skin with some of its faces of four cut into four each, for a spot that people look at closely. where(points): which places those are."""
    n, cut = len(shape.points), []
    for rows, _ in shape.faces:
        cut.append(where(shape.points[rows].mean(1)) if rows.shape[1] == 4 else np.zeros(len(rows), bool))
    ends = [np.sort(np.stack([rows, np.roll(rows, -1, 1)], -1), -1).astype(np.int64) for rows, _ in shape.faces]
    edges = [pair[..., 0] * n + pair[..., 1] for pair in ends]
    new = np.unique(np.concatenate([keys[some].ravel() for keys, some in zip(edges, cut)]))
    if not len(new):
        return shape
    halves, first = np.stack(np.divmod(new, n), -1), n + len(new)
    fours = np.concatenate([rows[some] for (rows, _), some in zip(shape.faces, cut) if some.any()])
    faces = []
    for (rows, made_of), keys, some in zip(shape.faces, edges, cut):
        at = np.minimum(np.searchsorted(new, keys), len(new) - 1)
        split, at = new[at] == keys, at + n
        if some.any():
            middle = first + np.arange(int(some.sum()))
            first += len(middle)
            faces += [(np.stack([rows[some][:, i], at[some][:, i], middle, at[some][:, i - 1]], -1), made_of) for i in range(4)]
        rows, at, split = rows[~some], at[~some], split[~some]
        pattern = split @ (1 << np.arange(rows.shape[1]))
        for one in np.unique(pattern):  # a face beside one that was cut takes the new corner in, so that no gap opens
            like = pattern == one
            ring = [column for i in range(rows.shape[1]) for column in ([rows[like][:, i], at[like][:, i]] if one >> i & 1 else [rows[like][:, i]])]
            faces.append((np.stack(ring, -1), made_of))
    alike = {}
    for rows, made_of in faces:
        alike.setdefault((rows.shape[1], made_of), []).append(rows)
    more = lambda v: np.concatenate([v, v[halves].mean(1), v[fours].mean(1)])
    return Shape(more(shape.points), [(np.concatenate(rows), made_of) for (_, made_of), rows in alike.items()], {name: more(v) for name, v in shape.notes.items()})


def raised(shape, by):
    """The same skin with each corner moved outward by so many metres."""
    return Shape(shape.points + normals(shape) * np.asarray(by, np.float32)[:, None], shape.faces, shape.notes)


def from_line(points, line):
    """How far each point is from a line through many places, and how far along that line it lies, from 0 to 1."""
    points, line = np.asarray(points, np.float32), np.asarray(line, np.float32)
    best, where = np.full(len(points), np.inf, np.float32), np.zeros(len(points), np.float32)
    for i, (a, b) in enumerate(zip(line[:-1], line[1:])):
        way, off = b - a, points - a
        share = np.clip(off @ way / max(float(way @ way), 1e-12), 0, 1)
        far = long(off - way * share[:, None])
        nearer = far < best
        best[nearer], where[nearer] = far[nearer], (i + share[nearer]) / (len(line) - 1)
    return best, where


def laid(shape, paths):
    """Paths moved onto a skin, each of their places to the corner nearest to it."""
    points = shape.points
    return [points[[int(np.argmin(np.einsum("ij,ij->i", points - spot, points - spot))) for spot in np.asarray(path, np.float32)]] for path in paths]


def one_side(points):
    """The same points with those on the right folded over onto the left."""
    return np.column_stack([np.abs(points[:, 0]), points[:, 1:]])


def met(shape, start, way, wide):
    """Which corners of a skin lines from `start` meet first when they go `way`, or come within `wide` metres of. way: one for all, or one for each."""
    start, found = np.asarray(start, np.float32), []
    for spot, ahead in zip(start, np.broadcast_to(np.asarray(way, np.float32), start.shape)):
        off, ahead = shape.points - spot, ahead / np.linalg.norm(ahead)
        far = off @ ahead
        beside_ = np.einsum("ij,ij->i", off, off) - far**2
        some = np.flatnonzero(beside_ < wide * wide)
        found.append(some[far[some].argmin()] if len(some) else beside_.argmin())
    return np.array(found)


def lines(shape, drawn, by, wide):
    """How much a skin is raised or pressed in along many lines at once, as wrinkles, veins or seams. by, wide: metres for each line, or one for all."""
    by, wide = np.broadcast_to(by, len(drawn)), np.broadcast_to(wide, len(drawn))
    out, points = np.zeros(len(shape.points), np.float32), shape.points
    first = np.argsort(points[:, 0])
    x = points[first, 0]
    for line, deep, across in zip(drawn, by, wide):
        line = np.asarray(line, np.float32)
        low, high = line.min(0) - across, line.max(0) + across
        some = first[np.searchsorted(x, low[0]) : np.searchsorted(x, high[0])]
        some = some[np.all((points[some, 1:] >= low[1:]) & (points[some, 1:] <= high[1:]), 1)]
        if len(some):
            far, along = from_line(points[some], line)
            out[some] += deep * (1 - np.clip(far / across, 0, 1) ** 2) ** 2 * np.minimum(np.minimum(along, 1 - along) * 6, 1)
    return out
