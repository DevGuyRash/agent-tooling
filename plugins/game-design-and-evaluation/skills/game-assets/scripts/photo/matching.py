"""Finds out from which side a picture shows a model, so that the two can stand beside each other the same way round. Runs inside Blender.

The outline narrows it down to a few sides. Many things have the same outline from the front and from behind, so a glance at each of those tells them apart by where their
colours lie. A sheet with several figures on it gets an answer for each of them.
"""
from functools import lru_cache

import bpy
import numpy as np

from facts.colour import on_screen
from facts.fact import Unsure
import picture
import ties

from . import axes, chance, seeing

GRID = 48  # outlines are compared on so many squares each way
FIGURES = 8  # how many figures of a sheet are looked at
MANY = 9  # how many sides are looked at in colour
SURE, HALF = 0.75, 0.55  # how much of two outlines has to be alike before anybody should believe the answer, and how much will do where the colours lie alike as well
DOTS, HEAVY = 3 * GRID, 500_000  # how many a glance at the model has each way, and triangles from which that would take longer than anybody wants to wait for so many of them
FAR = 2.7  # how far off it's looked at from, in lengths from corner to corner


def shown(model, path):
    """What a picture shows, from left to right and row by row: [{box: its place as shares of the picture, (left, top, right, foot), around, up, alike: how much of the outline
    is the same}]. Nothing where the picture has no plain ground to tell a figure from."""
    rgb, points, look = opened(path), spots(model), lru_cache(maxsize=None)(lambda way: glance(model, way))
    figures, three = picture.sides(rgb)
    if three:
        found = in_a_row(model, points, figures, three)
        if found:
            rest, order = [figure for i, figure in enumerate(figures[:FIGURES]) if i not in three], {id(figure): i for i, figure in enumerate(figures)}
            return told(rgb, sorted(found + looked_at(model, points, rest, look), key=lambda one: order[id(one[0])]))
    # The evener the ground, the less has to stand out from it, such as dark boots on black. And where a figure throws a shadow on it, more has to, or the shadow has to go.
    rim = picture.rim(rgb)
    uneven = min(max(5 * float(np.median(np.abs(rim - np.median(rim, 0)).max(1))), 0.018), 0.05)
    best = []
    for some, near in ((rgb, uneven), (rgb, 0.07), (rgb, 0.14), (unshaded(rgb, np.median(rim, 0)), 0.05)):
        found = looked_at(model, points, picture.apart(some, near)[:FIGURES], look)
        if sum(one[2] for one in found) > sum(one[2] for one in best) + 0.02:
            best = found
        if best and min(one[2] for one in best) > 0.88:
            break
    return told(rgb, best)


def unshaded(rgb, ground):
    """The picture with its ground lit evenly: what's only darker than it, and no other colour, is taken for a shadow on it."""
    lit = rgb / np.maximum(ground, 0.02)
    shade = (lit.mean(2) > 0.35) & (lit.mean(2) < 1.05) & (np.ptp(lit, 2) < 0.07)
    return np.where(shade[..., None], ground, rgb).astype(np.float32)


def told(rgb, found):
    tall, wide = rgb.shape[:2]
    return [dict(box=[round(float(value), 4) for value in (left / wide, top / tall, right / wide, foot / tall)], around=int(around), up=int(up), alike=round(much, 3))
            for ((left, top, right, foot), _, _), (around, up), much in found]


def in_a_row(model, points, figures, three):
    """Of three equally tall figures in a row the first is its front, then come a side and its back, and nobody draws those at an angle. Nothing where the first isn't its front."""
    out = []
    for i, ways in zip(three, (((0, 4),), ((90, 4), (270, 4)), ((180, 4),))):
        figure, _ = outlined(*figures[i][1:])
        much, way = max((alike(figure, stencil(*seen(points, *way, FAR * model.reach))), way) for way in ways)
        out.append((figures[i], way, much))
    return out if out[0][2] >= SURE else []


def looked_at(model, points, figures, look):
    """Each of these figures that surely shows the model, with the side it shows and how much of the outline is the same. look: gives a glance() at it from a side."""
    out = []
    for figure in figures:
        around, up, much, same = side(model, points, *figure[1:], look, alone=len(figures) == 1)
        if much >= SURE or much >= HALF and same >= 0.5:
            out.append((figure, (around, up), much))
    return out


def opened(path, most=900):
    """The picture as red, green and blue. What's see-through gets a colour that hardly anything has, and so counts as plain ground."""
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    wide, tall = image.size
    less = min(1.0, most / max(wide, tall, 1))
    if less < 1:
        image.scale(max(1, round(wide * less)), max(1, round(tall * less)))
    dots = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(dots)
    dots = dots.reshape(image.size[1], image.size[0], 4)[::-1]
    bpy.data.images.remove(image)
    return dots[..., :3] * dots[..., 3:] + np.float32([1, 0, 1]) * (1 - dots[..., 3:])


def spots(model, many=60000):
    """Points spread evenly over all of its surface, in metres from the middle of its floor."""
    corners = np.concatenate([part.points[part.corners] for part in model.subject.parts]) - model.foot
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    dice = chance.dice(7)
    pick = dice.choice(len(area), many, p=area / area.sum())
    u, v = dice.random((2, many, 1))
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    return a[pick] + u * (b[pick] - a[pick]) + v * (c[pick] - a[pick])


def seen(points, around, up, far):
    """Where they land for a camera on that side, right and up."""
    right, over, back = (np.array(axis) for axis in axes(around, up))
    grow = far / np.maximum(far - points @ back, far * 0.02)
    return points @ right * grow, points @ over * grow


def stencil(across, high, colours=None):
    """What points cover, on a grid that their longer side fills. colours: one for each point, which gives the mean of each square as well."""
    side = max(np.ptp(across), np.ptp(high), 1e-9)
    x, y = (np.clip(((one - (one.min() + one.max()) / 2) / side + 0.5) * GRID, 0, GRID - 1).astype(int) for one in (across, high))
    at = y * GRID + x
    many = np.bincount(at, minlength=GRID * GRID)
    if colours is None:
        return many.reshape(GRID, GRID) > 0
    mean = np.stack([np.bincount(at, one, GRID * GRID) for one in colours.T], 1) / np.maximum(many, 1)[:, None]
    return many.reshape(GRID, GRID) > 0, mean.reshape(GRID, GRID, 3)


def alike(one, other):
    return float((one & other).sum() / max((one | other).sum(), 1))


def coloured(dots):
    """Red, green and blue as an eye takes them: how light, and how far from grey in two directions."""
    r, g, b = dots[..., 0], dots[..., 1], dots[..., 2]
    return np.stack([0.3 * r + 0.59 * g + 0.11 * b, r - g, 0.5 * (r + g) - b], -1)


def painted(one, other, both):
    """How well the colours of two agree in the squares that both cover, up to 1. A picture may be lit or printed another way, so it goes by where each has its light and its dark, its
    red and its blue, as far as either has any. How light either is as a whole doesn't count, but another hue altogether does."""
    a, b = one[both], other[both]
    apart = float(np.linalg.norm((a.mean(0) - b.mean(0))[1:]))
    a, b = a - a.mean(0), b - b.mean(0)
    lively = min(1.0, float(np.sqrt(min((a * a).sum(1).mean(), (b * b).sum(1).mean()))) / 0.12)  # what's all one colour has nothing in it to agree on
    return lively * float((a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1e-9)) + 1 - lively - apart


def outlined(part, ink):
    """A figure of a picture on the grid: what it covers, and its colours."""
    y, x = np.nonzero(ink)
    return stencil(x.astype(float), -y.astype(float), coloured(part[y, x]))


def side(model, points, part, ink, look, alone=False):
    """The side from which the model looks most like one figure: degrees round, degrees up, how much of the outlines is the same, and how well the colours agree, from -1 to 1.
    alone: whether that figure is all there is, since a picture that something is made from hardly ever shows only its back."""
    far = FAR * model.reach
    figure, tints = outlined(part, ink)
    outline = lambda around, up: alike(figure, stencil(*seen(points, around, up, far))) - (0.0025 if alone else 0.001) * up  # and mostly from no great height
    ways = [(around, up) for up in (0, 10, 25) for around in range(-180, 180, 15)]
    scores = {way: outline(*way) for way in ways}
    best = max(scores.values())
    if best < HALF - 0.1:
        return 0, 4, best, 0.0
    likely = [way for way in ways if scores[way] > best - 0.07]
    likely = [likely[i] for i in ties.highest_first([scores[way] - 0.0001 * abs(way[0]) for way in likely])[: 3 * MANY]]
    few = []
    for way in likely:  # of neighbours one is enough to tell their colours by
        if all(abs((way[0] - other[0] + 180) % 360 - 180) >= 30 or abs(way[1] - other[1]) >= 25 for other in few) and len(few) < MANY:
            few.append(way)
    same = {}
    for way in few:
        other, mean = look(way)
        same[way] = painted(tints, mean, figure & other) if (figure & other).any() else -1.0
    around, up = best = ties.best(few, lambda way: outline(*way) + 0.6 * same[way] - (0.15 if alone else 0.02) * abs(way[0]) / 180)
    near = {(around + a, max(up + b, 0)): outline(around + a, max(up + b, 0)) - 0.0004 * (abs(a) + abs(b)) for a in range(-15, 16, 5) for b in (-10, -5, 0, 5, 10)}
    around, up = ties.best(near, near.get)
    return (around + 180) % 360 - 180, up, alike(figure, stencil(*seen(points, around, up, far))), same[best]


def glance(model, way):
    """The model from one side, as what it covers and its colours."""
    far = FAR * model.reach
    try:
        view = seeing.seen(model, *way, far, DOTS, most=HEAVY)
    except Unsure:
        some = seeing.places(model)
        front = some.normals @ np.array(axes(*way)[2]) > 0
        return stencil(*seen(some.points[front] / model.scale - model.foot, *way, far), coloured(on_screen(some.colours[front])))
    y, x = np.nonzero(view.there > 0.5)
    if not len(y):  # there's nothing of it that anybody could see
        return np.zeros((GRID, GRID), bool), np.zeros((GRID, GRID, 3))
    return stencil(x.astype(float), -y.astype(float), coloured(on_screen(view.light[y, x])))
