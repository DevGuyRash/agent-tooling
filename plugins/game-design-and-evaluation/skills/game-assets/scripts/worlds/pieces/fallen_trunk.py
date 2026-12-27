"""A trunk that a storm tore out of the ground long ago, and that the wood is taking back."""
import math

import numpy as np

from .craft import noise, sculpt, wood
from .craft.moves import ramp
from .craft.piece import Piece, kept
from .craft.sculpt import Clay, ball, limb
from ..shape import AROUND, joined

ABOUT = {
    "title": "A fallen trunk",
    "says": "A trunk that fell long ago: 14 metres and as thick as a table is wide, with the plate of roots it tore out of the ground at one end and a hollow break at the other, half sunk, under a "
            "blanket of moss and ferns. Each seed is another one.",
    "box": ((-8.5, -3.2, -0.9), (6.8, 4.0, 5.5)),
    "stands": "The ground is at z = 0, and it lies along x with its middle at 0, 0, 0 and its roots toward x minus.",
    "does": {},
    "joints": {},
    "costs": {"triangles": 420000, "memory": 0.1, "build": 10},
}


def finish(detail, seed):
    dice, clay, twigs, dry = np.random.default_rng(seed * 11 + 2), Clay(), [], []
    along = np.array([-6.9, -5.2, -2.6, 0, 2.6, 5.0, 7.2])
    thick = np.array([.98, .84, .74, .69, .65, .61, .56]) * dice.uniform(.95, 1.05, len(along))
    line = np.column_stack([along, np.cumsum(dice.normal(0, .10, len(along))), [.95, .66, .44, .36, .34, .36, .40], thick, thick * .94])
    spot = lambda x: np.array([np.interp(x, line[:, 0], line[:, k]) for k in range(4)])
    clay.add(limb(line[:-1, :3], line[:-1, 3] * .84, steps=30), soft=.3, of="trunk")
    clay.add(*wood.cords(line, 8, dice.uniform(1.4, 2.2), dice, 1.05, .20, 44, .16), soft=.07, of="trunk")
    wood.burls(clay, line, 4, dice, "trunk", among=(.2, .8))
    # What it stood on, on its side now: roots all round, with the earth that they still hold.
    heart = line[0, :3]
    clay.add(ball(heart + [-.25, 0, .10], (.55, 1.35, 1.30)), soft=.5, of="earth")
    many = 13
    for i in range(many):
        turn, long_ = (i + dice.uniform(-.35, .35)) / many * AROUND, dice.uniform(1.5, 2.9)
        out, side = np.array([0, math.cos(turn), math.sin(turn)]), np.array([0, -math.sin(turn), math.cos(turn)]) * dice.normal(0, .5)
        path = [heart + [1.5, 0, 0] + out * .62, heart + [.35, 0, 0] + out * .80] + [heart + [-far * .30 + dice.normal(0, .12), 0, 0] + out * (.8 + far) + side * far * far * .3 for far in np.linspace(.3, 1, 4) * long_]
        clay.add(limb(path, dice.uniform(.20, .33) * np.array([.9, 1.1, .95, .70, .45, .16]), steps=18), soft=.22, of="roots")
        for far in dice.uniform(.35, .85, 2):
            start = path[2] * (1 - far) + path[4] * far
            wood.bough(clay, twigs, start, out + dice.normal(0, .7, 3), long_ * dice.uniform(.35, .6), .10, dice, "roots", last=3, lifts=-.05)
    clay.cut(limb([(3.4, *spot(3.4)[1:3]), (5.4, *spot(5.4)[1:3]), (7.6, *spot(7.4)[1:3])], [.10, .37, .46]), soft=.08)  # it's hollow
    for x, long_ in zip(np.sort(dice.uniform(-3.5, 4.6, 7)), (3.0, .5, 2.2, .7, 3.4, .5, 1.2)):  # what's left of its boughs
        turn = dice.uniform(.25, math.pi - .25)
        out = np.array([dice.uniform(.1, .9), math.cos(turn), math.sin(turn)])
        dry.append(wood.bough(clay, twigs, spot(x)[:3] + out * [0, 1, 1] * spot(x)[3] * .7, out, long_ * dice.uniform(.8, 1.2), .10 + .03 * long_, dice, "bough", last=1 if long_ < 1 else 4))
    clay.keep(sculpt.beyond((0, 0, -.9), (0, 0, -1)))
    grain = min(.075 / detail**.5, .13)  # cells any larger would lose its roots
    shape = clay.skin(grain, crumbs=150)
    if detail > .5:
        shape = clay.settled(sculpt.finer(shape, lambda p: p[:, 2] > -.15), grain / 2, 2)
    p, coarse = shape.points, max(1, .8 * detail**-.5)
    off = np.hypot(p[:, 1] - np.interp(p[:, 0], line[:, 0], line[:, 1]), p[:, 2] - np.interp(p[:, 0], line[:, 0], line[:, 2]))
    held = ramp(p[:, 0], -6.4, -7.0)
    dead = np.maximum.reduce([ramp(p[:, 0], 5.6, 7.0), ramp(noise.clouds(p * [.3, 1, 1], .9, 3, .5, 4), .30, .48), ramp(off, .95, 1.3) * (1 - held)])
    likes = lambda p, facing: .30 - dead * .22 - held * .25 + ramp(p[:, 2], .6, -.1) * .15
    shape = wood.barked(shape, [line, *dry], likes, dead * (1 - held), most=.15, cushion=.08)
    p, moss, made = shape.points, shape.notes["moss"], wood.Growth(shape, np.random.default_rng(seed + 60), coarse)
    up, above = made.facing[:, 2], p[:, 2] > .05
    made.moss((moss > .55) & above, .155, close=coarse < 1.6)
    made.ferns((moss > .6) & (up > .4) & (p[:, 2] > .3), .62, .8, (.55, 1.25))
    made.beards((up < -.2) & (p[:, 2] > 1.2), .30, lambda q: np.clip(q[:, 2] - .3, .2, .9))
    x, side = dice.uniform(-3, 1.5), dice.choice([-1, 1])  # shelves of fungus along one side
    row = np.array([[*(spot(x + step)[:3] + [0, side * 3, high])] for step, high in zip(np.sort(dice.uniform(0, 2.6, 13)), dice.uniform(-.10, .30, 13))])
    made.brackets(p[sculpt.met(shape, row, (0, -side, 0), grain)], np.tile([0.0, side, 0], (13, 1)))
    return joined(shape.made_of(0), *wood.bare([one for one in twigs if one.points[:, 2].max() > 0], coarse), *made.whole())


def build(place, name, root, detail, seed):
    piece = Piece(place, name, root)
    piece.thing(kept(place, (name, detail, seed), lambda: finish(detail, seed)), *wood.GROWN, name="skin")
    return piece
