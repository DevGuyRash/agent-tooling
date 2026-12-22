"""Clouds in numbers, for relief that is really there in a skin and not only drawn on it."""
import numpy as np

from .sculpt import shared


def clouds(points, size=1.0, detail=1, rough=0.5, seed=0):
    """Smooth noise from about -1 to 1 whose bumps are `size` metres across, with `detail` sizes in it, each half as large as the one before and `rough` times as strong."""
    points = np.asarray(points, np.float32) / size
    out, most, share = np.zeros(len(points), np.float32), 0.0, 1.0
    for i in range(detail):
        out += _waves(points * 2.0**i + 17.31 * i, seed + i) * share
        most, share = most + share, share * rough
    return out * (1.6 / most)


def ridges(points, size=1.0, detail=1, rough=0.5, seed=0):
    """The same with sharp valleys: 0 at the bottom of a furrow, up to 1 between them."""
    points = np.asarray(points, np.float32) / size
    out, most, share = np.zeros(len(points), np.float32), 0.0, 1.0
    for i in range(detail):
        out += np.minimum(np.abs(_waves(points * 2.0**i + 17.31 * i, seed + i)) * 2.6, 1) * share
        most, share = most + share, share * rough
    return out / most


SLOPES = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if abs(x) + abs(y) + abs(z) == 2], np.float32)


def _waves(points, seed):
    """Perlin's noise: a random slope at every whole number, and smooth ways between them."""
    return np.concatenate(shared(lambda some: _wave(some, seed), points, 30000))


def _wave(points, seed):
    cell = np.floor(points)
    off = points - cell
    cell = cell.astype(np.int64)
    ease = off * off * off * (off * (off * 6 - 15) + 10)
    out = np.zeros(len(points), np.float32)
    for x in (0, 1):
        for y in (0, 1):
            for z in (0, 1):
                key = ((cell[:, 0] + x) * 73856093) ^ ((cell[:, 1] + y) * 19349663) ^ ((cell[:, 2] + z) * 83492791) ^ (seed * 2654435761)
                key = (key ^ (key >> 13)) * 1274126177
                slope = SLOPES[((key ^ (key >> 16)) & 0x7FFFFFFF) % 12]
                lift = slope[:, 0] * (off[:, 0] - x) + slope[:, 1] * (off[:, 1] - y) + slope[:, 2] * (off[:, 2] - z)
                share = np.where(x, ease[:, 0], 1 - ease[:, 0]) * np.where(y, ease[:, 1], 1 - ease[:, 1]) * np.where(z, ease[:, 2], 1 - ease[:, 2])
                out += lift * share
    return out
