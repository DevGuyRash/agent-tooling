"""Shapes into dots: how much of each dot of a page a shape covers, worked out exactly, so that edges are smooth at any size. Needs numpy, which Blender brings.

A shape is a list of rings, and a ring is an array of corners (x, y) with y going down, as on a page. A ring that runs the other way round cuts a hole.
"""
from functools import lru_cache
import math

import numpy as np

from . import type as letters


def cover(rings, width, height):
    """How much of each dot is covered, from 0 to 1, for a sheet of that many dots."""
    out = np.zeros(height * (width + 2), np.float64)
    starts, ends = [], []
    for ring in rings:
        ring = np.asarray(ring, np.float64)
        if len(ring) > 2:
            starts.append(ring)
            ends.append(np.roll(ring, -1, 0))
    if not starts:
        return np.zeros((height, width), np.float32)
    a, b = np.concatenate(starts), np.concatenate(ends)
    for edge in (0, width):  # a line that leaves the sheet is cut where it does, so that it keeps its slant up to there
        over = (a[:, 0] < edge) != (b[:, 0] < edge)
        begins, stops = a[over], b[over]
        middle = begins + (stops - begins) * ((edge - begins[:, :1]) / (stops[:, :1] - begins[:, :1]))
        b[over] = middle
        a, b = np.concatenate([a, middle]), np.concatenate([b, stops])
    a[:, 0], b[:, 0] = np.clip(a[:, 0], 0, width), np.clip(b[:, 0], 0, width)  # what hangs over the left edge still counts for what's right of it
    down = np.where(b[:, 1] >= a[:, 1], 1.0, -1.0)
    swap = down < 0
    a[swap], b[swap] = b[swap], a[swap].copy()
    keep = (b[:, 1] > a[:, 1]) & (b[:, 1] > 0) & (a[:, 1] < height)
    a, b, down = a[keep], b[keep], down[keep]
    if not len(a):
        return np.zeros((height, width), np.float32)
    slope = (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    top, foot = np.maximum(a[:, 1], 0), np.minimum(b[:, 1], height)
    first = np.floor(top).astype(np.int64)
    rows = np.maximum(np.ceil(foot).astype(np.int64) - first, 0)
    # Each edge once for every row it crosses, and then once for every dot it crosses there.
    which = np.repeat(np.arange(len(a)), rows)
    row = first[which] + np.arange(len(which)) - np.repeat(np.cumsum(rows) - rows, rows)
    y0, y1 = np.maximum(row, top[which]), np.minimum(row + 1, foot[which])
    x0, x1 = (a[which, 0] + (y - a[which, 1]) * slope[which] for y in (y0, y1))
    tall = (y1 - y0) * down[which]
    left, right = np.minimum(x0, x1), np.maximum(x0, x1)
    cell = np.floor(left).astype(np.int64)
    cells = np.maximum(np.ceil(right).astype(np.int64) - cell, 1)
    which = np.repeat(np.arange(len(left)), cells)
    at = cell[which] + np.arange(len(which)) - np.repeat(np.cumsum(cells) - cells, cells)
    start, stop = np.maximum(left[which], at), np.minimum(right[which], at + 1)
    span = (right - left)[which]
    share = np.where(span > 1e-12, (stop - start) / np.maximum(span, 1e-12), 1.0)
    amount = tall[which] * share
    middle = np.clip((start + stop) / 2 - at, 0, 1)
    where = row[which] * (width + 2) + np.minimum(at, width)
    out += np.bincount(where, amount * (1 - middle), len(out)) + np.bincount(where + 1, amount * middle, len(out))
    return np.minimum(np.abs(np.cumsum(out.reshape(height, width + 2), 1)[:, :width]), 1).astype(np.float32)


def curve(ring, size, steps=None):
    """The corners of a ring of a letter, set at a size, with its curves broken into short straight pieces."""
    if not ring:
        return np.zeros((0, 2))
    if not ring[0][2]:  # begin on the line
        first = next((i for i, dot in enumerate(ring) if dot[2]), None)
        ring = ring[first:] + ring[:first] if first is not None else [((ring[0][0] + ring[-1][0]) / 2, (ring[0][1] + ring[-1][1]) / 2, True), *ring]
    steps = steps or max(2, min(24, int(2 + size / 40)))
    share = np.linspace(0, 1, steps + 1)[1:, None]
    out, here, bend = [np.array([ring[0][:2]])], np.array(ring[0][:2]), None
    for x, y, on in [*ring[1:], ring[0]]:
        dot = np.array((x, y))
        if bend is None:
            if on:
                out.append(dot[None])
                here = dot
            else:
                bend = dot
            continue
        goal = dot if on else (bend + dot) / 2
        out.append((1 - share) ** 2 * here + 2 * share * (1 - share) * bend + share**2 * goal)
        here, bend = goal, None if on else dot
    return np.concatenate(out) * (size, -size)


@lru_cache(maxsize=20000)
def letter(name, shape, size, shift):
    """One letter as dots, and where they begin from the point it stands on. shift: which quarter of a dot it begins at, so that letters keep their distances."""
    rings = [curve(ring, size) for ring in letters.face(name).shape(shape)]
    return stamp([ring + (shift / 4, 0) for ring in rings])


def stamp(rings):
    """A shape on a sheet that just holds it, with the place of that sheet's corner."""
    rings = [ring for ring in rings if len(ring) > 2]
    if not rings:
        return None, 0, 0
    every = np.concatenate(rings)
    left, top = np.floor(every.min(0)).astype(int) - 1
    right, foot = np.ceil(every.max(0)).astype(int) + 1
    return cover([ring - (left, top) for ring in rings], right - left, foot - top), int(left), int(top)


def one_way(ring):
    """The same ring, running the way that fills. So pieces that lie over each other add up to one shape."""
    ring = np.asarray(ring, np.float64)
    x, y = ring[:, 0], ring[:, 1]
    return ring if np.dot(x, np.roll(y, -1)) >= np.dot(np.roll(x, -1), y) else ring[::-1]


def circle(x, y, across, down=None):
    down = across if down is None else down
    turn = np.linspace(0, 2 * math.pi, max(12, int(4 * math.sqrt(max(across, down))) * 4), endpoint=False)
    return np.stack([x + across * np.cos(turn), y + down * np.sin(turn)], 1)


def box(x, y, width, height, corner=0.0):
    corner = min(corner, width / 2, height / 2)
    if corner <= 0:
        return np.array([(x, y), (x + width, y), (x + width, y + height), (x, y + height)], np.float64)
    turn = np.linspace(0, math.pi / 2, max(3, int(2 * math.sqrt(corner)) + 2))
    out = []
    for at, (cx, cy) in enumerate(((x + width - corner, y + height - corner), (x + corner, y + height - corner), (x + corner, y + corner), (x + width - corner, y + corner))):
        out.append(np.stack([cx + corner * np.cos(turn + at * math.pi / 2), cy + corner * np.sin(turn + at * math.pi / 2)], 1))
    return np.concatenate(out)


def stroke(points, wide, closed=False, dash=None):
    """A line through some points as rings: a bar for each stretch and a disc where two meet."""
    points = np.asarray(points, np.float64)
    if closed:
        points = np.concatenate([points, points[:1]])
    if dash:
        return [ring for piece in dashes(points, dash) for ring in stroke(piece, wide)]
    out = []
    for a, b in zip(points, points[1:]):
        along = b - a
        length = math.hypot(*along)
        if length < 1e-9:
            continue
        side = np.array((-along[1], along[0])) / length * wide / 2
        out.append(one_way([a + side, b + side, b - side, a - side]))
    inner = points[:-1] if closed else points[1:-1]
    if wide > 1.2:
        out += [one_way(circle(*point, wide / 2)) for point in inner]
    return out


def dashes(points, dash):
    """A line cut into pieces as long as the first number, with gaps as long as the second."""
    on, off = dash
    lengths = np.hypot(*np.diff(points, axis=0).T)
    ends = np.concatenate([[0], np.cumsum(lengths)])
    at = lambda far: np.array([np.interp(far, ends, points[:, 0]), np.interp(far, ends, points[:, 1])])
    start, out = 0.0, []
    while start < ends[-1]:
        stop = min(start + on, ends[-1])
        between = points[(ends > start) & (ends < stop)]
        out.append(np.concatenate([[at(start)], between, [at(stop)]]))
        start += on + off
    return out
