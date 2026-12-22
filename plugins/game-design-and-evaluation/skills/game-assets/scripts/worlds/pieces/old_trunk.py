"""The trunk of a tree so old that nobody remembers it with a crown."""
import math

import numpy as np

from .craft import noise, sculpt, wood
from .craft.moves import ramp
from .craft.piece import Piece, kept
from .craft.sculpt import Clay, ball, limb
from ..shape import AROUND, joined

ABOUT = {
    "title": "An old trunk",
    "says": "The trunk of a very old tree, 36 metres up to where it broke off, made of cords that wind round each other, on spread roots, with moss, shelves of fungus and dead boughs that beards "
            "hang from. Each seed is another tree. Four after one another are four kinds: wrung like a rope, two that have grown together, one that leans with a great burl, and one with a "
            "hollow at its foot to stand in.",
    "box": ((-8.8, -12.0, -1.1), (8.7, 5.7, 36.7)),
    "stands": "The ground is at z = 0 at its foot, and its roots run on under it.",
    "does": {},
    "joints": {},
    "costs": {"triangles": 575000, "memory": 0.1, "build": 10},
}
HEIGHTS = np.array([-1.2, .9, 3.4, 6.5, 10, 14, 18.5, 23.5, 29.5, 38])


def course(dice, lean, thick, apart=0.0):
    """The line of a trunk, crooked and a little out of true, with its thickness. apart: how far to one side it stands of another that it has grown together with, up to where they part."""
    turn, away = dice.random() * AROUND, abs(apart) + ramp(HEIGHTS, 9, 34) * 3.4 * (apart != 0)
    bends = np.cumsum(dice.normal(0, .30, (len(HEIGHTS), 2)), 0) * ramp(HEIGHTS, .5, 9)[:, None]
    middle = np.outer(HEIGHTS * lean * ramp(HEIGHTS, 0, 12), [math.cos(turn), math.sin(turn)]) + bends + np.outer(away * np.sign(apart), [1, .15])
    size = thick * np.interp(HEIGHTS, [-1.2, .9, 3.4, 8, 20, 36], [1.16, 1.12, .96, .88, .76, .55]) * dice.uniform(.90, 1.10, len(HEIGHTS))
    return np.column_stack([middle, HEIGHTS, size, size * dice.uniform(.90, 1.12, len(HEIGHTS))])


def finish(detail, seed):
    dice, kind, coarse = np.random.default_rng(seed * 7 + 3), seed % 4, max(1, .8 * detail**-.5)
    near, grain = coarse < 1.6, min(.13 / detail**.5, .40)  # cells any larger would lose its roots
    clay, boughs, twigs, dry, flat = Clay(), [], [], [], np.array([1, 1, 0])
    if kind == 1:
        lines = [course(dice, .02, dice.uniform(.74, .84), side) for side in (-.62, .62)]
    else:
        lines = [course(dice, (.03, 0, .12, .05)[kind], dice.uniform(1.10, 1.25) if kind < 3 else 1.42)]
    spot = lambda line, high: np.array([np.interp(high, line[:, 2], line[:, k]) for k in range(4)])
    for line in lines:
        clay.add(limb(line[:-1, :3], line[:-1, 3:].mean(1) * .80, steps=36), soft=.4, of="trunk")
        many, twist = (int(dice.integers(7, 10)), dice.uniform(1.2, 2.6)) if kind else (6, 5.2)
        clay.add(*wood.cords(line, many if len(lines) == 1 else 6, dice.choice([-1, 1]) * twist, dice, 1.02, .20, 56, .16, .62 * grain), soft=.16, of="trunk")
        wood.burls(clay, line, int(dice.integers(3, 7)), dice, "trunk", among=(.15, .75))
    if kind == 2:  # a burl as large as a cart, made of smaller ones
        x, y, z, thick = spot(lines[0], 5.2)
        for _ in range(9):
            way = dice.normal(0, 1, 3) + [1.4, -.8, 0]
            clay.add(ball(np.array([x, y, z]) + [thick * .75, -thick * .4, 0] + way / np.linalg.norm(way) * dice.uniform(.3, .75), dice.uniform(.42, .80) * np.array([1, 1, 1.1])), soft=.22, of="trunk")
    foot = np.mean([line[1, :3] for line in lines], 0) * flat
    wood.roots(clay, foot, dice, "roots", int(dice.integers(8, 11)), 1.05 if len(lines) > 1 else lines[0][1, 3] / 1.32)
    for high in np.sort(dice.uniform(7, 28, 7 + 4 * len(lines))):  # dead boughs, and the stumps of others
        x, y, z, thick = spot(lines[int(dice.integers(len(lines)))], high)
        turn, long_, stump = dice.random() * AROUND, dice.uniform(3.2, 7.5) * np.interp(high, [7, 36], [1, .7]), dice.random() < .35
        way = np.array([math.cos(turn), math.sin(turn), dice.uniform(-.25, .5)])
        start, wide = np.array([x, y, z]) + way * flat * thick * .75, dice.uniform(.17, .32)
        dry.append(wood.bough(clay if near else boughs, twigs, start, way, .9 if stump else long_, wide, dice, "bough", last=1 if stump else 4, lifts=-.02))
    if kind == 3:  # its heart has rotted away, and between two roots there's a way in
        x, y, _, thick = spot(lines[0], 1.0)
        out = np.array([math.cos(-1.2), math.sin(-1.2), 0])
        clay.cut(limb([(x, y, -.6), (x, y, 1.2), (x, y, 2.6), (x + .1, y, 4.4)], [.95, .98, .72, .12]), soft=.15)
        door = [np.array([x, y, 0]) + out * far + [0, 0, high] for far, high in ((.4, 1.0), (thick * 1.1, .85), (thick * 2.2, .5))]
        clay.cut(limb(door, [(.40, 1.05), (.44, 1.25), (.62, 1.5)], side=(-out[1], out[0], 0)), soft=.25)
    clay.keep(sculpt.beyond((0, 0, -1.0), (0, 0, -1)))
    shape = clay.skin(grain, 1 if near else 2, 150)
    fine = 0.0
    if near:  # people stand beside its foot, and nowhere else
        ragged = lambda p: p[:, 2] + 1.8 * noise.clouds(p, 1.5, 2)  # or a line would show where it begins
        shape = sculpt.finer(shape, lambda p: (ragged(p) < 9) & (p[:, 2] > -.4))
        shape = sculpt.finer(shape, lambda p: (ragged(p) < 5) & (p[:, 2] > -.3) & (np.hypot(p[:, 0], p[:, 1]) < 2.6))
        shape = clay.settled(shape, grain / 4, 2)
        fine = ramp(ragged(shape.points), 5, 2.8)
    off = lambda p: np.min([np.hypot(*(p[:, k] - np.interp(p[:, 2], line[:, 2], line[:, k]) for k in (0, 1))) for line in lines], 0)
    dead = np.maximum(ramp(off(shape.points), 1.7, 2.6) * (shape.points[:, 2] > 6), ramp(shape.points[:, 2], 29.5, 33))
    wet = np.array([math.cos(seed * 2.4), math.sin(seed * 2.4)])  # one side never dries
    likes = lambda p, facing: ramp(p[:, 2], 3.2, .2) * .30 + facing[:, :2] @ wet * ramp(p[:, 2], 16, 2) * .36 - dead * .10
    shape = joined(wood.barked(shape, lines + dry, likes, dead, fine).made_of(0), *wood.bare(boughs))
    p, moss, made = shape.points, shape.notes["moss"], wood.Growth(shape, np.random.default_rng(seed + 40), coarse)
    down, bough = made.facing[:, 2], off(p) > 2.0
    low = p[:, 2] < 5.5
    made.moss((moss > .60) & ~(near & low) & ((p[:, 2] < 9) | bough), .17)
    made.moss((moss > .55) & (near & low) & (p[:, 2] > -.3), .155, close=True)
    made.ferns((moss > .6) & (down > .55) & (p[:, 2] < 3) & (p[:, 2] > .15), .9, .35, (.5, 1.1))
    made.beards(bough & (down < -.3) & (p[:, 2] > 6), .34, lambda q: np.full(len(q), 2.4))
    made.beards(~bough & (np.abs(down) < .5) & (p[:, 2] > 5) & (moss < .3), 1.5, lambda q: np.full(len(q), 1.6), .5)
    tier, row = dice.integers(0, 3, 14), dice.random() * AROUND + dice.uniform(-.9, .9, 3)  # and shelves of fungus, one tier over the other
    away = row[tier] + dice.normal(0, .14, 14)
    away = np.stack([np.cos(away), np.sin(away), 0 * away], -1)
    axis = np.array([spot(lines[0], high)[:3] for high in dice.uniform(.7, 4.0, 3)[tier] + dice.uniform(0, 1.2, 14)])
    made.brackets(p[sculpt.met(shape, axis + away * 4, -away, grain)], away)
    return joined(shape, *wood.bare(twigs, coarse), *made.whole())


def build(place, name, root, detail, seed):
    piece = Piece(place, name, root)
    piece.thing(kept(place, (name, detail, seed), lambda: finish(detail, seed)), *wood.GROWN, name="skin")
    return piece
