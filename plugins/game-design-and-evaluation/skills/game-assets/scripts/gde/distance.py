"""How far away everything in a picture is, as some other program guessed it, and where a model is nearer or farther than that. Inside Blender.

Such programs give a value for each dot that goes with its distance, or with one divided by it, and seldom in metres. So it has to be put to scale: by points that sight.py measured where there are
enough of them, and otherwise by the model itself."""
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

import numpy as np

from gde.matched import between, contour
import looks
from looks.drawing import dots as d
from looks.survey.model import TONES
import picture
import ties

FEWEST = 4  # points that have to agree before they say how large everything is
NEAR = 0.03  # how far off such a point may be, as a share of the model's size
UNSURE = 3  # how many times as far off one kind of scale has to be at those points before the other is surely the right one
DEEP = 0.1  # and how much farther away than the nearest one the farthest has to be. Points at one distance say nothing of how deep it is


class Scale(NamedTuple):
    """What makes metres of a value: its slope, where it begins, and whether that gives one divided by the distance."""

    slope: float
    start: float
    inverse: bool

    def metres(self, value):
        made = self.slope * value + self.start
        return 1 / np.where(made > 1e-9, made, np.nan) if self.inverse else made


class Parted(NamedTuple):
    half: float  # half of it lies within so many metres
    most: float  # and 95 % of it
    near: tuple  # where the model is too near over a whole area, as ((x, y) in dots, how many metres), or None
    far: tuple  # and where it's too far away
    deep: float  # how deep the model is from front to back, as a share of what the picture is


def read(path, whole, crop):
    """One value for each dot of a view. whole: how large its picture is, as (wide, tall). crop: which part of that the view is, as sight.py keeps it. The file may be of either, at any size. Where the
    two have one shape it's of the picture, unless it has the view's very size."""
    if Path(path).suffix.lower() == ".npy":
        value = np.load(path, allow_pickle=False).squeeze().astype(np.float32)
        if value.ndim != 2:
            raise ValueError(f"{path}: one value for each dot is needed, and this has the shape {value.shape}")
    else:
        art = picture.load(path)[..., :3]
        if (np.ptp(art, axis=-1) > 0.03).mean() > 0.01:
            raise ValueError(f"{path} is in colour, and a colour says nothing of how far. Save the distances themselves, in grey or as .npy")
        value = art[..., 0]
    left, top, wide, tall = crop
    shape = value.shape[1] / value.shape[0]
    of_all, of_view = (abs(shape * b / a - 1) for a, b in (whole, (wide, tall)))
    if min(of_all, of_view) > 0.02:
        raise ValueError(f"{path} is {value.shape[1]} x {value.shape[0]}, which is neither the shape of the picture ({whole[0]} x {whole[1]}) nor of the view ({wide} x {tall})")
    if value.shape == (tall, wide) or of_all > 0.02:
        return resized(value, wide, tall)
    return resized(value, *whole)[top : top + tall, left : left + wide]


def resized(value, wide, tall):
    """Nothing is made up between what has a distance and what has none."""
    known = np.isfinite(value)
    value = np.where(known, value, 0)
    for to, has in ((d.shrunk, True), (d.grown, False)):
        size = (min(value.shape[0], tall), min(value.shape[1], wide)) if has else (tall, wide)
        share = to(known.astype(np.float32), *size)
        value, known = to(value, *size) / np.maximum(share, 1e-6), share > 0.5
        value = np.where(known, value, 0)
    return np.where(known, value, np.nan).astype(np.float32)


def by_points(value, places, deep, size):
    """To scale by measured points, and how many of them agree on it, or ((), 0). places: where they lie in the dots of value. deep: how far away they are. Those that are hidden there, or were
    marked badly, don't agree with the rest. Gives two of them where the points can't tell a distance from one divided by it, as when they lie close together in depth."""
    if len(places) < FEWEST:
        return (), 0
    seen = between(value, places)
    seen, deep = seen[np.isfinite(seen)], deep[np.isfinite(seen)]
    found = []
    for inverse in False, True:
        goal, best = 1 / deep if inverse else deep, None
        for i, j in combinations(range(len(seen)), 2):
            if abs(seen[i] - seen[j]) < 1e-9:
                continue
            slope = (goal[i] - goal[j]) / (seen[i] - seen[j])
            good = _off(Scale(slope, goal[i] - slope * seen[i], inverse), seen, deep) < NEAR * size
            if good.sum() < FEWEST or np.ptp(deep[good]) < DEEP * size:
                continue
            slope, start = np.polyfit(seen[good], goal[good], 1)
            one = Scale(float(slope), float(start), inverse)
            far = _off(one, seen, deep)
            good = far < NEAR * size
            rank = int(good.sum()), -float(far[good].mean()) if good.any() else 0
            if best is None or rank > best[0]:
                best = rank, one
        if best and best[0][0] >= max(FEWEST, 0.5 * len(seen)):
            found.append(best)
    found.sort(key=lambda one: one[0], reverse=True)
    alike = [one for (many, miss), one in found if many == found[0][0][0] and -miss <= UNSURE * max(-found[0][0][1], 1e-6 * size)]
    return alike, found[0][0][0] if found else 0


def nearer(scales, value, deep, both):
    """Whichever of these fits the model better, and whether it matters which."""
    made = [scale.metres(value[both]) for scale in scales]
    far = [float(np.median(np.nan_to_num(abs(one - deep[both]), nan=np.inf))) for one in made]
    return scales[int(np.argmin(far))], len(made) > 1 and not np.nanmax(abs(made[0] - made[1])) < 0.01 * np.ptp(deep[both])


def _off(scale, seen, deep):
    return np.nan_to_num(abs(scale.metres(seen) - deep), nan=np.inf)


def by_model(value, deep, both):
    """To scale by what the model itself has there, letting go of what doesn't fit."""
    seen, goal = value[both], deep[both]
    step = max(1, len(seen) // 50000)
    seen, goal, found = seen[::step].astype(float), goal[::step].astype(float), []
    for inverse in False, True:
        wanted, good = 1 / goal if inverse else goal, np.ones(len(seen), bool)
        for _ in range(8):
            if np.ptp(seen[good]) < 1e-9:
                break
            one = Scale(*map(float, np.polyfit(seen[good], wanted[good], 1)), inverse)
            far = _off(one, seen, goal)
            good = far <= max(2.5 * np.median(far), 1e-9)
            found.append((float(np.median(far)), one))
    return min(found, key=lambda one: one[0])[1] if found else None


def parted(guess, deep, both, least):
    """Both in metres. both: where there's something of the two. least: what's too little to speak of. Gives by how much the model is farther at each dot, and that in numbers."""
    off = np.where(both, deep - guess, 0)
    wide = max(both.shape) / 50
    share = d.softened(both.astype(np.float32), wide)
    around = np.where(share > 0.4, d.softened(off.astype(np.float32), wide) / np.maximum(share, 1e-3), 0)
    far = abs(off[both])
    half, most = np.percentile(far, [50, 95])

    def most_of(way):
        y, x = np.unravel_index(ties.highest(way * around), around.shape)
        much = float(way * around[y, x])
        return ((x + 0.5, y + 0.5), much) if much > max(1.5 * half, least) else None

    spans = [np.ptp(np.percentile(one[both], [3, 97])) for one in (deep, guess)]
    return off, Parted(float(half), float(most), most_of(-1), most_of(1), float(spans[0] / max(spans[1], 1e-9)))


def levels(deep, solid, low, high, step):
    """Distance as the heights on a map, the nearest palest, with a line at every step."""
    colours = looks.named("survey").colours
    value = np.where(solid, deep, high)
    thick = max(1.1, max(deep.shape) / 900)
    art = d.ramp(1 - 0.85 * np.clip((value - low) / max(high - low, 1e-9), 0, 1), TONES)
    smooth = d.softened(d.spread(value.astype(np.float32), solid, 4), 1)
    art = d.over(art, d.tint(colours["ink"]), d.lines(smooth, step, thick) * 0.6 * solid)
    return d.over(np.broadcast_to(d.tint(colours["field"]), art.shape).copy(), art, d.softened(solid.astype(np.float32), 0.6))


def painted(off, deep, solid, both, low, high, step, full):
    """The model's own levels, red where it's nearer than the picture says and yellow where it's farther, fully so from that many metres on."""
    colours = looks.named("survey").colours
    art = levels(deep, solid, low, high, step) * 0.45 + 0.55 * np.where(solid[..., None], 1, d.tint(colours["field"]))
    share = d.softened(both.astype(np.float32), 1)
    much = np.clip((abs(d.softened(off.astype(np.float32), 1.2)) / np.maximum(share, 0.3) - 0.12 * full) / (0.88 * full), 0, 1) ** 0.8 * share
    for way, colour in (off < 0, "new"), (off >= 0, "gone"):
        art = art * (1 - (much * way)[..., None] * (1 - d.tint(colours[colour])))  # as ink on paper, so that the lines stay
    edge = np.clip(d.slope(d.softened(solid.astype(np.float32), 0.9)) * 2.6, 0, 1)
    return d.over(art, d.tint(colours["ink"]), edge)
