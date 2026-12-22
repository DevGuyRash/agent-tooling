"""What some facts know of every single triangle or every edge, for whoever wants to show it in colours or lines. A number and its picture then come from one place and can't
disagree. Inside Blender only.

Each takes an open Model. Triangles come in the order measure.collect() has them: one part after the other, each with its own in its own order. nan is where there's nothing to say."""
from typing import NamedTuple

import numpy as np

from .fact import Nothing
from .paint import flat_area
from .say import PLAIN


class Meets(NamedTuple):
    """Every edge two faces share, but for those where they disagree about which way is out."""

    one: np.ndarray  # a triangle on each
    other: np.ndarray  # and the one beside it
    side: np.ndarray  # which of its three sides that is, for the one. Side 0 runs from corner 0 to corner 1
    back: np.ndarray  # and for the other, which runs along it the other way
    ends: np.ndarray  # where each begins and ends, (edges, 2, 3)
    long: np.ndarray  # in metres
    turn: np.ndarray  # how far the surface turns there, in degrees
    soft: np.ndarray  # whether light goes over it as if it were round


def meets(m):
    """Asked through m.meets, which keeps it."""
    s, shading = m.surface, np.concatenate([part.shading for part in m.close])
    a, b, edge = s.beside
    one, other, side, back = s.kept[a // 3], s.kept[b // 3], a % 3, b % 3
    ends = s.points[s.corners[a // 3][np.arange(len(a))[:, None], np.stack([side, (side + 1) % 3], 1)]]
    turn = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", m.facing(one), m.facing(other)), -1, 1)))
    alike = [np.einsum("ij,ij->i", shading[one, p % 3], shading[other, q % 3]) for p, q in ((side, back + 1), (side + 1, back))]
    return Meets(one, other, side, back, ends, np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1), turn, np.minimum(*alike) > np.cos(np.radians(1)))


def cut(m):
    """Whether its layout is cut along each edge of m.meets, so that the two sides lie in different places on the picture. False where one of them has no layout."""
    lies, (one, other, side, back, *_) = m.layout[0], m.meets
    here, there = (lies[one, side], lies[one, (side + 1) % 3]), (lies[other, (back + 1) % 3], lies[other, back])
    return np.maximum(*(np.abs(p - q).max(1) for p, q in zip(here, there))) > 1e-5  # nan is never larger


def stretch(m):
    """How many times farther the picture is pulled one way than the other on every triangle. 1 is not at all."""
    lies, which, images = m.layout
    size = np.array([[1.0, 1.0], *(image.size[:] for image in images)])[which + 1]
    flat, three = lies * size[:, None], m.at
    e, f = three[:, 1] - three[:, 0], three[:, 2] - three[:, 0]
    along = np.maximum(np.linalg.norm(e, axis=1), 1e-30)
    x, y = np.einsum("ij,ij->i", f, e) / along, np.maximum(2 * m.wide / along, 1e-30)
    a, b = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
    across = a / along[:, None]
    up = (b - across * x[:, None]) / y[:, None]
    p, q, r = (across**2).sum(1), (across * up).sum(1), (up**2).sum(1)
    root = np.sqrt(np.maximum((p - r) ** 2 + 4 * q * q, 0))
    long, short = np.sqrt((p + r + root) / 2), np.sqrt(np.maximum((p + r - root) / 2, 0))
    good = np.isfinite(long) & (m.wide > (m.size * 1e-6) ** 2)
    return np.where(good, long / np.maximum(short, 1e-30), np.nan)


def fineness(m):
    """How many dots of its picture lie along a metre of every triangle, nan where it wears none."""
    lies, which, images = m.layout
    if not images:
        raise Nothing(PLAIN)
    size = np.array([image.size[:] for image in images], float)[which.clip(0)]
    good = (which >= 0) & (m.wide > 0)
    return np.where(good, np.sqrt(flat_area(lies * size[:, None]) / np.where(good, m.wide, 1)), np.nan)


def patch(m):
    """The number of the patch of its layout every triangle lies in, nan where it has no layout. Neighbouring numbers mean nothing."""
    return np.where(np.isfinite(m.layout[0]).all((1, 2)), m.patches, np.nan)


def bone(m):
    """The bone that pulls the most on every triangle, as a number into a list of names, and how hard, from 0 to 1. Gives (names, numbers, how hard), with nan where none does."""
    names, which, weight = m.pulls
    which, weight = which[m.subject_corners].reshape(len(m.at), -1), weight[m.subject_corners].reshape(len(m.at), -1)
    top = np.full(len(which), np.nan)
    hard = np.zeros(len(which))
    for i in range(which.shape[1]):  # what all three corners together give the bone of each of their pulls
        here = np.where(which == which[:, i : i + 1], weight, 0).sum(1) / 3
        better = (here > hard) & (weight[:, i] > 0)
        top[better], hard[better] = which[better, i], here[better]
    return names, top, np.where(np.isfinite(top), hard, np.nan)


# ---- edges, as lines from (edges, 0) to (edges, 1) in metres
def open_edges(m):
    """Those with a face on one side only."""
    _, ends, count, _ = m.surface.edges
    return m.surface.points[ends[count == 1]]


def hard_edges(m):
    """Those that light doesn't go around, because they're shaded as an edge."""
    return m.meets.ends[~m.meets.soft & (m.meets.turn > 1)]


def seams(m):
    """Those its layout is cut along."""
    return m.meets.ends[cut(m)]
