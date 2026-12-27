"""Feathers, and how they lie on a bird: spots on its skin that keep their distance, the way each feather points there, and the feathers themselves.

A feather lies along x from its root, with its back up. Its notes are 'tip', from 0 at the root to 1, 'edge', from its shaft at 0 to its rim at 1, and 'loose' if the wind moves it: from 0 to 1,
and once it's laid by its length in metres, because the wind swings each by a share of its own length.
"""
import math

import numpy as np

from ...shape import Shape, grid, joined
from . import sculpt


def vane(wide, steps=5, full=0.55, cup=0.12, droop=0.25, point=0.55):
    """One feather with a closed vane, a metre long here. full: where it's widest. cup: how much its rims hang down. droop: how far it bends down to its tip, in radians. point: how blunt its tip is,
    from 0.3 for round to 1 for a lance."""
    at = np.linspace(0, 1, steps + 1)
    half = wide / 2 * np.clip(np.sin(np.pi * np.clip(at, 0.02, 0.985) ** (math.log(0.5) / math.log(full))), 0, 1) ** point
    half[0] = wide * 0.06
    bend = droop * at**1.4
    far = np.concatenate([[0], np.cumsum(np.cos(bend[:-1]))]) / steps
    low = -np.concatenate([[0], np.cumsum(np.sin(bend[:-1]))]) / steps
    across = np.array([-1.0, -0.45, 0, 0.45, 1.0])
    points = np.stack([np.repeat(far, 5) - np.tile(np.abs(across) ** 1.5, steps + 1) * np.repeat(half, 5) * 0.35, np.outer(half, across).ravel(),
                       np.repeat(low, 5) - np.outer(half, np.abs(across) ** 1.6).ravel() * cup * 2], -1)
    return Shape(points, grid(5, steps + 1)[:, ::-1], dict(tip=np.repeat(at, 5), edge=np.tile(np.abs(across), steps + 1)))


def wisp(wide, droop=0.3, aside=0.0, steps=3):
    """The smallest feather, a metre long here: a strip that tapers at both ends, so fine that many of them look like fur. aside: how far it curves to its left, in radians."""
    at = np.linspace(0, 1, steps + 1)
    down, turn = droop * at[:-1], aside * at[:-1]
    ahead = np.stack([np.cos(down) * np.cos(turn), np.cos(down) * np.sin(turn), -np.sin(down)], -1) / steps
    return ribbon(np.concatenate([np.zeros((1, 3)), np.cumsum(ahead, 0)]), wide * np.array([0.35, *np.interp(at[1:], [0, 0.45, 1], [0.8, 1.0, 0.06])]), at)


def lock(dice, wide, strands=8, thin=0.02, steps=6):
    """Strands that start beside each other, wander and run together toward one tip, as hair and lichen hang, a metre long here. Each tapers at both ends."""
    t, made = np.linspace(0, 1, steps + 1), []
    for _ in range(strands):
        long_, start = dice.uniform(0.45, 1.0), wide * 0.5 * dice.normal(0, 0.55, 2)
        sway = [wide * dice.uniform(0.10, 0.30) * np.sin(t * dice.uniform(3, 8) + dice.random() * 6) * t for _ in range(2)]
        path = np.stack([t * long_, *(at * (1 - 0.85 * t**1.3) + by for at, by in zip(start, sway))], -1)
        made.append(ribbon(path, thin * dice.uniform(0.7, 1.3) * np.interp(t, [0, 0.12, 0.5, 1], [0.15, 0.9, 1.0, 0.08]), t))
    return joined(*made).noted(loose=1.0)


def ribbon(path, wide, tip):
    """A strip so narrow that it's seen from both sides, with a keel so that it's never edge on."""
    path, half = np.asarray(path, np.float32), np.broadcast_to(np.asarray(wide, np.float32) / 2, len(path))
    points = np.stack([path + [0, -1, 0] * half[:, None], path + [0, 0, 0.8] * half[:, None], path + [0, 1, 0] * half[:, None]], 1).reshape(-1, 3)
    return Shape(points, grid(3, len(path))[:, ::-1], dict(tip=np.repeat(np.asarray(tip, np.float32), 3), edge=np.tile([1.0, 0, 1.0], len(path))))


def spots(shape, gap, dice, among=None):
    """Corners of a skin that keep so many metres apart, as evenly as they come. gap: one for all, or one for each corner of the skin, which has to be finer than that. among: which
    corners there are to choose from."""
    index = np.arange(len(shape.points)) if among is None else np.flatnonzero(among)
    if not len(index):
        return index
    index = index[dice.permutation(len(index))]
    points = shape.points[index].astype(float)
    near = np.broadcast_to(np.asarray(gap, float), len(shape.points))[index]
    cell = float(near.max())
    taken, kept, keys = {}, [], np.floor(points / cell).astype(int)
    order = sorted(range(len(points)), key=lambda i: round(-near[i] / near.max() * 3))  # the large ones first, and the small ones in between
    for i in order:
        x, y, z = keys[i]
        spot, room = points[i], near[i]
        for j in (j for a in (x - 1, x, x + 1) for b in (y - 1, y, y + 1) for c in (z - 1, z, z + 1) for j in taken.get((a, b, c), ())):
            off = points[j] - spot
            if off @ off < ((near[j] + room) / 2) ** 2:
                break
        else:
            taken.setdefault((x, y, z), []).append(i)
            kept.append(i)
    return index[kept]


def lying(facing, way, lift, spin=0.0):
    """A turn for each feather: it points `way`, as far as the skin that faces `facing` allows, and rises from it by `lift` radians. spin: turned round its own shaft."""
    up = facing / sculpt.long(facing)[:, None]
    way = way - up * np.einsum("ij,ij->i", way, up)[:, None]
    way = way / np.maximum(sculpt.long(way), 1e-9)[:, None]
    lift, spin = np.broadcast_to(lift, len(up))[:, None], np.broadcast_to(spin, len(up))[:, None]
    ahead = way * np.cos(lift) + up * np.sin(lift)
    up = up * np.cos(lift) - way * np.sin(lift)
    side = np.cross(up, ahead)
    return np.stack([ahead, side * np.cos(spin) + up * np.sin(spin), up * np.cos(spin) - side * np.sin(spin)], -1)


def laid(kinds, dice, at, turn, size, dye, host):
    """Feathers of a few kinds put in many places as one shape. size: a number for each. dye: a colour for each, as amounts of light. host: the corner of the skin each grows from.
    Gives back the shape and the host of each of its corners."""
    which, made, from_ = dice.integers(0, len(kinds), len(at)), [], []
    size = np.broadcast_to(size, len(at))
    for i, kind in enumerate(kinds):
        some = which == i
        if some.any():
            these = kind.copies(at[some], turn[some], np.repeat(size[some][:, None], 3, 1), which=dice.random(int(some.sum())), dye=dye[some])
            made.append(these.noted(loose=these.notes["loose"] * np.repeat(size[some], len(kind.points))) if "loose" in these.notes else these)
            from_.append(np.repeat(host[some], len(kind.points)))
    return joined(*made), np.concatenate(from_)
