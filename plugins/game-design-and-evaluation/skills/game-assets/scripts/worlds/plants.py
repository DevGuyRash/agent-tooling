"""Things that grow by the thousand: leaves and ferns. Each maker gives back one plant as a Shape, another one every time."""
import math

import numpy as np

from .shape import AROUND, Shape, grid, joined, tube, turns


def leaf(long, wide, steps=4, fold=0.25, bend=0.5, curl=0.0, full=0.45, sharp=1.0):
    """One leaf that lies along x from its stalk, folded along its middle and bent to its tip. full: where it's widest. Notes: 'tip' along it, 'edge' from its middle to its rim."""
    at = np.linspace(0, 1, steps + 1)
    half = wide / 2 * np.sin(np.pi * at ** (math.log(0.5) / math.log(full))) ** sharp
    half[0], half[-1] = wide * 0.03, wide * 0.01
    angle = bend * at
    far = np.concatenate([[0], np.cumsum(np.cos(angle[:-1]))]) * long / steps
    low = -np.concatenate([[0], np.cumsum(np.sin(angle[:-1]))]) * long / steps
    rows = [np.stack([far, side * half, low + np.abs(side) * half * fold + curl * half**2 / max(wide, 1e-6)], -1) for side in (-1.0, 0.0, 1.0)]
    points = np.stack(rows, 1).reshape(-1, 3)
    return Shape(points, grid(3, steps + 1), dict(tip=np.repeat(at, 3), edge=np.tile([1.0, 0.0, 1.0], steps + 1)))


def fern(dice, fronds=11, long=0.75, pairs=26, rise=1.1):
    """A fern: fronds that rise from the middle and arch over, each with its leaflets in two rows."""
    leaflet, made = leaf(1.0, 0.26, 3, 0.2, 0.35, full=0.3), []
    for i in range(fronds):
        reach = long * dice.uniform(0.7, 1.15)
        at = np.linspace(0, 1, pairs + 4)
        angle = rise * dice.uniform(0.75, 1.15) - at**1.25 * dice.uniform(1.5, 2.1)  # from level
        step = reach / len(at)
        path = np.stack([np.cumsum(np.cos(angle)) * step, dice.normal(0, 0.05) * at**2 * reach, np.cumsum(np.sin(angle)) * step], -1)
        ahead = np.gradient(path, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        side = np.cross([0, 0, 1.0], ahead)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        up = np.cross(ahead, side)
        parts = [tube(path, 0.0032 * reach / 0.75 * (1 - at * 0.8), 4, ends=False).noted(tip=0.0, edge=0.0)]
        keep = slice(4, len(at))
        size = reach * 0.24 * np.sin(np.pi * np.clip(at[keep], 0.03, 1) ** 0.62) ** 0.8 + 0.004
        for hand in (-1, 1):
            out = side[keep] * hand * 0.93 + ahead[keep] * 0.36 - up[keep] * 0.10
            out /= np.linalg.norm(out, axis=1, keepdims=True)
            across = np.cross(up[keep], out)
            across /= np.linalg.norm(across, axis=1, keepdims=True)
            parts.append(leaflet.copies(path[keep], np.stack([out, across, np.cross(out, across)], -1), size * dice.uniform(0.9, 1.1, len(size))))
        made.append(joined(*parts).moved(turn=turns((i + dice.uniform(-0.3, 0.3)) / fronds * AROUND)).noted(which=dice.random()))
    return joined(*made)
