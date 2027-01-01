"""Finds the places on a model where there's most to see from close by: fine work, edges and colours that change. Runs inside Blender.

It goes by pictures of it and not by what's in the file, since a plain wall can have a million triangles and a fine pattern may only be painted on."""
import math
import tempfile
from typing import NamedTuple

import numpy as np

from compare._differ import Surface, eyes, picture, soft
from photo import landed
from photo.reading import Opened
from photo.taking import Set
import ties

SIDE = 560  # dots along the longer side of each picture that's looked at
LEAST = 0.35  # how much there has to be to see at a place, as a share of what's at the best one
SEEN = 0.1  # how much of a dot something covers that counts as there, since glass and a veil cover little
ALIKE = 0.02  # how much less there may be to see at a place that counts as equal, since two pictures of one thing differ by more than a last digit
HARD = 0.12  # how much one edge counts at most, however hard it is
RIM = 0.15  # how much of that is left where the model ends, since anything has an outline
SAME = 0.05  # how much two places differ on average at least, from 0 to 1, or else the second says nothing new
SMALL = 16  # cells along each side of a place that it's compared by
CLOSEST = 0.15  # how much closer than asked a small thing may be shown that stands alone, as a share of that


def finest(files, views, half, taken, many=2, engine="auto"):
    """The finest places on one model, the finest first, and fewer than many where there's nothing more to see. views: where to look from, as (degrees round, degrees up, (left, foot, right, top) in metres).
    half: how far a place goes to each side at most. taken: places that are shown already, as (x, y, z, how far they go). Gives for each the view, its middle in that as across and high, as a point in
    metres, and how far it goes."""
    opened = Opened(files[0])
    photos, surface = Set(opened, "good", engine), Surface(opened, (0, 0, 0))
    return picked(looked(files[0], photos, views, half), surface, taken, many)


class Look(NamedTuple):
    """What's to be seen from one side."""

    view: tuple  # degrees round and up
    left: float  # where it begins, in metres
    top: float
    scale: float  # dots for each metre
    reach: int  # how many dots a place goes to each side at most
    shown: np.ndarray  # what an eye sees there,
    fine: np.ndarray  # how much there is to see at each dot,
    worth: np.ndarray  # and at the place round it


def looked(file, photos, views, half):
    out = []
    with tempfile.TemporaryDirectory(prefix="finest-") as scratch:
        for around, up, (left, foot, right, top) in views:
            scale = SIDE / max(right - left, top - foot)
            dots = [max(8, round((right - left) * scale)), max(8, round((top - foot) * scale))]
            shown = picture(photos, file, (around, up, (left, foot, right, top)), (0, 0, 0), dots, scratch)
            fine, there = work(shown)
            reach = max(2, round(half * scale))
            out.append(Look((around, up), left, top, scale, reach, eyes(shown), fine, np.where(there > 0, soft(fine, reach) * np.sqrt(np.maximum(soft(there, reach), 0)), 0)))
    return out


def picked(seen, surface, taken, many):
    """What finest() gives, out of some Looks."""
    out, small, held, left = [], [], [(tuple(one[:3]), one[3]) for one in taken], [one.worth.copy() for one in seen]
    best = max((worth.max() for worth in left), default=0)
    while len(out) < many:
        k = ties.best(range(len(seen)), lambda k: left[k].max(), ALIKE)
        one, worth = seen[k], left[k]
        much = float(worth.max())
        if much <= 0 or much < LEAST * best:
            break
        spot = np.unravel_index(ties.highest(worth, ALIKE), worth.shape)
        (down, along), goes = settled(one.fine, spot, one.reach)
        for y, x in (spot, (down, along)):  # so that the next one is another
            worth[max(0, int(y - goes)) : int(y + goes) + 1, max(0, int(x - goes)) : int(x + goes) + 1] = 0
        cells = celled(one.shown, down, along, goes)
        across, high, goes = one.left + (along + 0.5) / one.scale, one.top - (down + 0.5) / one.scale, goes / one.scale
        # What lies right behind another place counts as the same, since the two sides of a thing are often alike.
        if all(math.dist((across, high), landed([other], *one.view)[0]) > goes + far for other, far in held) and not any(alike(cells, other) for other in small):
            at = tuple(round(value, 5) for value in surface.behind(one.view, across, high))
            out.append(dict(view=one.view, across=round(across, 5), high=round(high, 5), at=at, reach=round(goes, 5), worth=round(much, 5)))
            held.append((at, goes))
            small.append(cells)
    return out


def celled(shown, down, along, goes):
    """A place in a few large cells, by what an eye sees in the middle of each."""
    rows, columns = (np.clip((middle + goes * (2 * (np.arange(SMALL) + 0.5) / SMALL - 1)).astype(int), 0, size - 1) for middle, size in zip((down, along), shown.shape))
    return np.stack([soft(one, max(1, round(goes / SMALL)))[np.ix_(rows, columns)] for one in np.moveaxis(shown, 2, 0)], 2)


def alike(one, other):
    """Whether two places show the same, as a wheel does on both sides of a cart, be it turned over or not."""
    return min(float(np.abs(one - turned).mean()) for turned in (other, other[:, ::-1], other[::-1], other[::-1, ::-1])) < SAME


def work(shown):
    """How much there is to see at each dot, and how much of it is the model, where glass counts as much as stone."""
    there = np.where(shown[..., 3] > SEEN, 1, 0)
    steps = [np.gradient(soft(one, 1), axis=axis) for one in np.moveaxis(eyes(shown), 2, 0) for axis in (0, 1)]
    inside = np.where(soft(there, 3) > 0.99, 1.0, RIM)
    return np.minimum(np.sqrt(sum(one ** 2 for one in steps)), HARD) * inside * there, there


def settled(fine, spot, reach):
    """That place with what there is to see in its middle, and no larger than that is. Gives the middle, as down and along, and how far it goes."""
    (down, along), goes = spot, reach
    for _ in range(8):
        y, x = max(0, int(down - goes)), max(0, int(along - goes))
        part = fine[y : int(down + goes) + 1, x : int(along + goes) + 1]
        if not part.sum() > 0:
            break
        rows, columns = np.arange(part.shape[0]) + y, np.arange(part.shape[1]) + x
        down, along = (part.sum(1) * rows).sum() / part.sum(), (part.sum(0) * columns).sum() / part.sum()
        wide = max(np.sqrt((part.sum(1) * (rows - down) ** 2).sum() / part.sum()), np.sqrt((part.sum(0) * (columns - along) ** 2).sum() / part.sum()))
        goes = float(np.clip(2.3 * wide, CLOSEST * reach, reach))  # which is all of it where it's fine everywhere
    return (float(down), float(along)), goes
