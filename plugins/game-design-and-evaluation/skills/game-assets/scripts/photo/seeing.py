"""What a model shows from somewhere, worked out with numbers alone from what it's made of. It's a small picture without a camera, a lamp or any noise, so it comes out the same every time, whatever draws
the pictures of a page. What such a page goes by is seen this way: the colours it's dressed in, and the side of a model that a drawing shows. Runs inside Blender."""
from typing import NamedTuple

import numpy as np

from facts.colour import main_colours
from facts.eye import Eye
from facts.fact import CLOSELY, Unsure
from facts.paint import Corners
import rigs

from . import axes, standing
from .stages import known

LAMP = -0.45, 0.6, 0.66  # where a little light comes from, to the right, up and toward whoever looks, so that a model isn't as bright all round as its paint is
SHADE = 0.45  # and how bright its paint is where that doesn't reach
GLASS = 0.1  # how much of itself a clear pane shows. The rest is what's behind it, in its colour
DEEP, OPEN = 24, 0.01  # how many leaves or panes one behind the other are looked at, and the share of a picture that's too small to look further for


class View(NamedTuple):
    """What's seen of a model from one side, for each of as many rows of dots as there are dots in one, from the top down."""

    light: np.ndarray  # red, green and blue, as amounts of light, (dots, dots, 3)
    shown: np.ndarray  # how much of what one sees there is the model's own. The rest is whatever stands behind it
    there: np.ndarray  # how much of the dot it covers, be it with glass


def seen(opened, around, up, far, dots, most=CLOSELY):
    """The View of all of it that a camera has from there. far: how many metres off that stands. Raises Unsure where it has more triangles than most, and then places() have to do."""
    model = known(opened)
    model.at_most(most)
    right, over, back = (np.array(axis) for axis in axes(around, up))
    at = model.at - opened.foot
    deep = at @ back
    grow = far / np.maximum(far - deep, far * 0.02)
    flat = np.stack([at @ right * grow, at @ over * grow, deep], 2)
    low, high = flat.reshape(-1, 3).min(0), flat.reshape(-1, 3).max(0)
    eye = Eye(flat, 0, 90, [*(low + high)[:2] / 2, 0], max((high - low)[:2].max() / 2 * 1.02, 1e-9), dots)
    single = np.array([bool(material and material.use_backface_culling) for material in model.materials])[model.material]
    (ax, ay, _), (bx, by, _) = (flat[:, 1] - flat[:, 0]).T, (flat[:, 2] - flat[:, 0]).T
    away = ax * by - ay * bx < 0
    solid = ~(single & away) & ~model.ink  # neither the backs of what has only a front nor the ink round a cartoon
    light, shown, there, through, past = np.zeros((dots**2, 3)), np.zeros(dots**2), np.zeros(dots**2), np.ones((dots**2, 3)), None
    for _ in range(DEEP):  # from the front to the back, for as long as one can see through what's there
        who, near = eye.nearest(solid, past)
        dot = np.flatnonzero(who >= 0)
        if not len(dot):
            break
        paint, own = _lit(model, who[dot], eye.shares(who), (np.array(LAMP) @ [right, over, back]) / np.linalg.norm(LAMP), back)
        part = paint.there * (1 - (1 - GLASS) * paint.clear)
        light[dot] += through[dot] * own * part[:, None]
        shown[dot] += through[dot].mean(1) * part
        there[dot] += (1 - there[dot]) * paint.there
        through[dot] *= (1 - paint.there + (paint.there - part) * np.clip(paint.colour, 0, 1).T).T
        left = np.zeros(dots**2, bool)
        left[dot] = through[dot].max(1) > 0.02
        if left.sum() <= OPEN * max((there > 0).sum(), 1):
            break
        past = np.where(left, near, -np.inf)
    light /= np.maximum(shown, 1e-9)[:, None]
    light /= np.maximum(light.max(1), 1)[:, None]  # what glows brighter than paper keeps its hue
    return View(light.reshape(dots, dots, 3), shown.reshape(dots, dots), there.reshape(dots, dots))


def _lit(model, triangle, share, lamp, back):
    """What some places are painted with, and the light that comes from there: see facts.paint.Seen."""
    paint = model.paint.at(Corners(triangle, share))
    for i in np.unique(model.material[triangle[np.isnan(paint.colour).any(1)]]):  # nodes mix it in a way that only Blender can work out
        paint.colour[np.isnan(paint.colour).any(1) & (model.material[triangle] == i)] = rigs.colour_of(model.materials[i])
    facing = model.facing(triangle)
    facing = facing * np.where(facing @ back < 0, -1, 1)[:, None]
    lit = np.where(paint.drawn, 1, SHADE + (1 - SHADE) * np.maximum(facing @ lamp, 0))
    return paint, paint.colour * lit[:, None] + np.nan_to_num(paint.glow)


def places(opened):
    """What the rigs know of many places all over it, which is enough to go by where there are too many triangles to look at each."""
    if not hasattr(opened, "places"):
        opened.places = rigs.read(opened.showing())
    return opened.places


def colours(opened, many=9):
    """The colours of a model from a little to one side, as (colour, how much of it that is), the largest first."""
    around, up = -28, 10
    try:
        view = seen(opened, around, up, standing(opened.reach), 220)
        light, much = view.light.reshape(-1, 3), view.shown.ravel()
    except Unsure:
        some = places(opened)
        light, much = some.colours, some.area * np.maximum(some.normals @ np.array(axes(around, up)[2]), 0)
    solid = much > 1e-3 * much.max(initial=0)
    return main_colours(light[solid], much[solid], many) if solid.any() else [("#808080", 1.0)]
