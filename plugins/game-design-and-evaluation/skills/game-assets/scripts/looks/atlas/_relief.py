"""Draws a model as an island on a map: how high a place lies is how far it comes toward whoever looks. Runs inside Blender."""
import base64
import math
from pathlib import Path

import numpy as np

from looks.drawing import dots as d
from looks.drawing.bench import Bench
from looks.drawing.fitting import fills
from paper import ink
from photo.reading import Opened, outermost

from . import BANDS

SUNNY, SHADY, DEEP = "#fff1bd", "#3d4274", "#2b2748"  # what the light on a slope adds, what the shade on the other side takes away, and what a fold does
CONTOUR, PALE, CLIFF = "#6d3f22", "#ffe9bd", "#46302c"  # a line on light ground and on dark, and where the ground breaks off
SHALLOW, WATERLINE, COAST = "#8cc7d2", "#2f7f98", "#1d5a70"
SUN = np.array((-0.58, 0.62, 0.53), np.float32) / np.linalg.norm((-0.58, 0.62, 0.53))  # from the upper left, as on every map that shades its hills


# --- what a page has to know before it can be laid out -----------------------------------------------------------------------------------


def survey(files, views, wide=520):
    """How the land lies in each of these models, seen from each of these places, which are (round, up) in degrees. Places on it are (across, up), and how high the land lies is counted
    from its farthest point toward whoever looks, all in metres."""
    out = []
    for file in files:
        opened = Opened(file)
        bench, points = Bench(opened), outermost(opened.points())
        out.append([_surveyed(opened, bench, points, around, up, wide) for around, up in views])
    return out


def _surveyed(opened, bench, points, around, up, wide):
    frame = fills(points.tolist(), around, up)
    bench.aim(around, up, frame)
    back = np.array(bench.axes[2])
    low, high = float((points @ back).min()), float((points @ back).max())
    each = max(frame[2] - frame[0], frame[3] - frame[1]) / wide
    dots = max(8, round((frame[2] - frame[0]) / each)), max(8, round((frame[3] - frame[1]) / each))
    seen = bench.measured(dots, Path(_scratch(), "survey.png"), paint=False, relief=False, samples=1)
    land, level = seen.on, seen.high - low
    known = np.sort(level[land]) if land.any() else np.zeros(1)
    few = max(1, max(dots) // 170)  # of every so many-th dot, for a browser to look heights up in: 0 for the sea, and from 1 for the lowest place to 65535 for the highest
    rough = np.where(land, 1 + np.clip(level / max(high - low, 1e-9), 0, 1) * 65534, 0)[few // 2 :: few, few // 2 :: few].astype(">u2")
    return dict(low=low, top=high - low, frame=[float(v) for v in frame], shares=[float(known[int(share * (len(known) - 1))]) for share in np.linspace(0, 1, 41)],
                places=_places(opened, bench), grid=dict(across=rough.shape[1], down=rough.shape[0], heights=base64.b64encode(rough.tobytes()).decode()))


def _places(opened, bench):
    """Everything in it that has a name and a place of its own: the joints of a skeleton and what each hangs on, or else its separate things."""
    right, over, _ = bench.axes
    put = lambda at: (float(np.dot(at, right)), float(np.dot(at, over)))
    out = []
    for rig in opened.clips.rigs:
        rows = {bone.name: len(out) + i for i, bone in enumerate(rig.pose.bones)}
        for bone in rig.pose.bones:
            at = np.array(rig.matrix_world @ bone.head) / opened.scale - opened.foot
            out.append(dict(name=bone.name, at=put(at), on=rows[bone.parent.name] if bone.parent else None, joint=True))
    if not out and len(opened.subject.parts) > 1:
        for part in opened.subject.parts:
            used = part.points[np.unique(part.corners)]
            out.append(dict(name=part.name, at=put((used.min(0) + used.max(0)) / 2 - opened.foot), on=None, joint=False))
    return out


def _scratch():
    import bpy

    return bpy.app.tempdir


# --- the picture -------------------------------------------------------------------------------------------------------------------------


def island(opened, path, dots, quality, engine, around, up, frame, low, step, bands=()):
    """low: how far its farthest point lies from the middle of its floor, which counts as the level of the sea. step: from one contour to the next. bands: the heights where the
    ground changes its colour, one for each of BANDS, for a map in the colours of height. Without them it's in the model's own. All in metres. The sea around it is see-through but for
    the surf, its shadow and the lines that follow its shore."""
    bench = Bench(opened, engine)
    bench.aim(around, up, frame)
    wide, tall = bench.finer(dots, quality)
    seen = bench.measured((wide, tall), path, paint=not bands, relief=not bands)
    if not seen.on.any():
        raise ValueError(f"{opened.path.name}: nothing of it is in the picture")
    unit = max(wide / 1400, 0.6)  # how many dots a line gets that's one thick on a page
    land, high = seen.on, np.where(seen.on, seen.high - low, 0)
    deepest = float(high[land].max() - high[land].min()) or 1.0
    colour = shaded(seen, land, high, bands, unit) if bands else painted(seen, land, unit)
    colour = contoured(colour, land, high, step, unit)
    colour = cliffs(colour, land, high, deepest, unit)
    colour, cover = shored(colour, land, unit)
    d.save(path, colour, cover, dots)


def shaded(seen, land, high, bands, unit):
    """The ground in the colours of its height."""
    return lit(seen, land, d.ramp(high, list(zip(bands, BANDS))), unit)


def painted(seen, land, unit):
    """The ground in the model's own colours, as if somebody had been there and painted what they saw: late in the day, with the shadows that everything throws."""
    own = np.stack([d.softened(d.spread(seen.paint[..., c], land, 2 * unit), 0.4 * unit) for c in range(3)], -1)
    sun = d.softened(d.spread(seen.light, land, 3 * unit), 0.9 * unit)[..., None]
    own = own ** (0.80 - 0.7 * max(0.0, 0.34 - float(np.median((own @ np.array((0.3, 0.59, 0.11), np.float32))[land]))))  # what's dark all over would hide every line
    colour = lit(seen, land, np.clip(own * (d.tint("#8d8fb4") * 0.98 * (1 - sun) + d.tint("#fff3d6") * 1.10 * sun), 0, 1), unit, 0.8)
    return d.over(colour, *d.shining(seen.glow, 0.5 * unit)) if seen.glow is not None else colour  # no shade falls on what shines by itself


def lit(seen, land, colour, unit, strong=1.0):
    """With the light and shade that make a map look solid. Small forms count, and the large ones they lie on count as well."""
    out = 0.0
    for part, wide in (0.46, 1.1 * unit), (0.32, 6 * unit), (0.22, 24 * unit):
        facing = np.stack([d.softened(axis, wide) for axis in np.moveaxis(d.spread(seen.normal, land, 3 * wide + 4), -1, 0)], -1)
        out = out + part * (facing @ SUN) / np.maximum(np.linalg.norm(facing, axis=-1), 1e-4)
    level = SUN[2]
    dark, bright = np.clip((level - out) / (level + 0.7), 0, 1) ** 1.1, np.clip((out - level) / (1 - level), 0, 1)
    folds = 1 - d.softened(np.where(land, seen.open, 1), 2.2 * unit)
    colour = d.over(colour, d.tint(SUNNY), 0.55 * strong * bright)
    colour = colour * (1 - (1 - d.tint(SHADY)) * (0.95 * strong * dark)[..., None])
    return colour * (1 - (1 - d.tint(DEEP)) * (0.6 * np.clip(folds * 1.25 - 0.08, 0, 1))[..., None])


def contoured(colour, land, high, step, unit):
    """A line at every step of height, and a stronger one at every fifth. Where a slope is too steep for them they run together, so there they fade, and what's level has none, even where
    it lies at exactly the height of one. Nor has anything that's all nooks and corners, where they'd be a scribble."""
    level = d.softened(d.spread(high, land, 5 * unit), 1.6 * unit)
    calm = 1 - d.smooth(d.softened(np.abs(high - level) * land, 4 * unit) / np.maximum(d.softened(land.astype(np.float32), 4 * unit), 0.05), 0.12 * step, 0.5 * step)
    steep, dark = d.slope(level), 1 - d.smooth(d.softened(colour.max(-1), 3 * unit), 0.40, 0.62)
    line = d.over(np.broadcast_to(d.tint(CONTOUR), colour.shape), d.tint(PALE), dark)
    for each, thick, strong, least in (step, 0.95 * unit, 0.55, 2.1 * unit), (5 * step, 1.9 * unit, 0.8, 4.5 * unit):
        apart = each / np.maximum(steep, 1e-9)  # how many dots from one to the next
        colour = d.over(colour, line, d.lines(level, each, thick, steep) * d.smooth(apart, least, 2.2 * least) * (1 - d.smooth(apart, 250 * unit, 500 * unit)) * strong * calm * land)
    return colour


def cliffs(colour, land, high, deepest, unit):
    """Where the ground breaks off: a dark edge, a shade under it, and short even strokes that run down from it, as maps mark a steep place."""
    fall, way = np.zeros_like(high), np.zeros((*high.shape, 2), np.float32)
    reach = max(1, round(0.8 * unit))
    for down, across in ((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)):
        there, solid = d.shifted(high, -down * reach, -across * reach), d.shifted(land, -down * reach, -across * reach, False)
        much = np.maximum(np.where(land & solid, high - there, 0), 0)
        way += much[..., None] * np.array((across, down), np.float32) / math.hypot(down, across)
        fall = np.maximum(fall, much)
    least = 0.02 * deepest
    edge = d.smooth(fall, least, 2.2 * least)
    way = np.stack([d.softened(way[..., k], 3 * unit) for k in range(2)], -1)
    way /= np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
    strokes = _strokes(edge > 0.5, way, fall / deepest, unit)
    if len(strokes):
        colour = d.over(colour, d.tint(CLIFF), 0.42 * ink.cover(list(strokes), high.shape[1], high.shape[0]) * land)
    line = np.clip(d.softened(edge, 0.5 * unit) * 1.6, 0, 1)
    return d.over(colour, d.tint(CLIFF), 0.85 * line * land)


def _strokes(edge, way, fall, unit):
    """One stroke every few dots along an edge, each a narrow triangle that ends where the slope would."""
    rows, columns = np.nonzero(edge)
    each, taken = 3.3 * unit, {}
    for i in np.random.default_rng(3).permutation(len(rows)):
        taken.setdefault((int(rows[i] / each), int(columns[i] / each)), i)
    chosen = np.fromiter(taken.values(), int, len(taken))
    if not len(chosen):
        return np.zeros((0, 3, 2))
    at, along = np.stack([columns[chosen], rows[chosen]], 1) + 0.5, way[rows[chosen], columns[chosen]]
    long = (3.5 + 13 * np.sqrt(np.clip(fall[rows[chosen], columns[chosen]], 0, 0.4))) * unit
    half = along[:, ::-1] * (-1, 1) * 0.6 * unit
    strokes = np.stack([at + half, at + along * long[:, None], at - half], 1)
    (ax, ay), (bx, by) = ((strokes[:, k] - strokes[:, 0]).T for k in (1, 2))
    turned = ax * by - ay * bx < 0
    strokes[turned] = strokes[turned][:, ::-1]
    return strokes


def shored(colour, land, unit):
    """The coast, and the lines that engravers drew around it in the water, each farther from the last and finer. Gives back the picture and how much of each dot it fills."""
    away = d.away(land, max(1, round(1.5 * unit)))
    shallow = 0.55 * (1 - d.smooth(away, 0, 95 * unit)) ** 1.6
    water, at = np.zeros_like(away), 5.0 * unit
    for k in range(11):
        water = np.maximum(water, np.clip(max(0.6, 1.3 - 0.05 * k) * unit / 2 + 0.5 - np.abs(away - at), 0, 1) * 0.82 * (1 - k / 11) ** 1.1)
        at += (4.4 + 0.95 * k) * unit
    cover = 1 - (1 - shallow) * (1 - water)
    sea = (d.tint(SHALLOW) * (shallow * (1 - water))[..., None] + d.tint(WATERLINE) * water[..., None]) / np.maximum(cover, 1e-4)[..., None]
    # The sun stands low, so the island throws a shadow on the water, and where that's shallow the sea breaks.
    shade = 0.42 * d.softened(d.shifted(land, round(13 * unit), round(12 * unit), False).astype(np.float32), 5 * unit)
    sea, cover = _on(sea, cover, d.tint(COAST), shade)
    rough = d.clouds(*land.shape, 15 * unit, 5, 3)
    surf = d.smooth(rough + 1.5 - np.abs(away - 4.6 * unit) / (2.4 * unit), 0.55, 0.95) + 0.75 * d.smooth(rough + 1.0 - np.abs(away - 13 * unit) / (1.7 * unit), 0.75, 1.1)
    sea, cover = _on(sea, cover, d.tint("#ffffff"), np.clip(surf, 0, 1) * 0.92)
    solid = d.softened(land.astype(np.float32), 0.55 * unit)
    coast = np.clip(d.softened((d.slope(land.astype(np.float32)) > 0).astype(np.float32), 0.8 * unit) * 1.9, 0, 1)
    both = d.over(np.where(land[..., None], colour, sea), d.tint(COAST), coast)
    return both, np.maximum(np.where(land, 1, cover * (1 - solid) + solid), coast)


def _on(under, cover, colour, much):
    """Colour laid on something that's partly see-through itself, and how much of each dot the two fill together."""
    both = 1 - (1 - cover) * (1 - much)
    return (under * (cover * (1 - much))[..., None] + colour * much[..., None]) / np.maximum(both, 1e-4)[..., None], both
