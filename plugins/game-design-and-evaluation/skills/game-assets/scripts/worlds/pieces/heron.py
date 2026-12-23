"""A heron as tall as a cathedral, that wades and fishes."""
import math
from types import SimpleNamespace

import numpy as np

from .craft import joints, noise, paint, plumage, sculpt
from .craft.moves import between, ramp, through, turned, two_bones
from .craft.piece import Piece, kept
from .craft.sculpt import Clay, ball, both, limb
from ..nodes import light
from ..shape import Shape, ball as globe, joined, smooth, turns

ABOUT = {
    "title": "A heron as tall as a cathedral",
    "says": "A heron 100 metres tall that stands on one leg while the other trails behind, with long folded wings, a crest, and loose strands on its breast and back.",
    "box": ((-14, -40.1, 0), (14, 44.7, 99.1)),
    "stands": "The soles of its feet are on the ground at z = 0, on either side of 0, 0, 0. It looks toward y minus.",
    "does": {
        "fish": {"says": "fish(start): in 24 seconds, once in the loop, it takes one slow step, looks down, strikes, lifts its head, swallows and steps back. start: when, as a share of the loop. "
                         "Gives back what else happens then, in seconds of the loop and metres of the place: .steps, two of its left foot, each with .leaves and .meets, when and where it leaves "
                         "and meets the ground. .strikes, when and where its beak goes into it, and .leaves, when it comes out. .swallows, from when to when", "with": {}, "box": ((-15, -81, -10.5), (15, 45, 116))},
        "stand": {"says": "stand(): breathes and looks about, while the wind moves its plumes. fish() does that too", "with": {}},
    },
    "joints": {"body": "all of it above its legs", "head": "", "jaw": "the lower half of its beak", "tip": "the tip of its beak, where what it catches hangs",
               "gullet": "where in its throat what it swallows is, from its head at the start down to its body. It goes back up in the last third of a second, so nothing should shine there by then"},
    "costs": {"triangles": 420000, "memory": 0.1, "build": 12},
}

# From its breast up its neck to the back of its head: y, z, and how thick it is from side to side and from front to back. It leans forward up to the kink that every heron has.
NECK = np.array([(-4.0, 52.0, 5.8, 7.4), (-11.5, 56.5, 5.0, 6.6), (-18.4, 62.5, 3.7, 4.8), (-22.8, 68.6, 2.75, 3.4), (-24.8, 74.0, 2.35, 2.75), (-23.4, 78.0, 2.1, 2.35), (-18.6, 80.6, 1.8, 2.05),
                 (-14.6, 84.0, 1.6, 1.85), (-13.2, 88.6, 1.5, 1.75), (-14.6, 92.8, 1.5, 1.75), (-18.8, 95.7, 1.6, 1.8)])
# Hip, knee, hock and the joint of its toes. It stands on its right leg, and the left one trails behind as in a step that it hasn't finished.
LEGS = {"left": np.array([(4.6, 6.0, 44.0), (5.0, .4, 37.6), (4.9, 9.0, 21.2), (5.0, 13.0, 1.2)]), "right": np.array([(-4.2, 6.0, 44.0), (-4.4, -2.4, 38.0), (-3.0, 3.4, 20.4), (-2.6, 1.6, 1.2)])}
# Its folded wing from its wrist to its tip: its upper and its lower edge as y and z, how far out from its middle it lies, and how thick it is.
WING = np.array([(-7.5, 59.5, -9.0, 49.0, 5.3, 1.3), (-2.0, 65.0, -6.0, 42.5, 7.2, 1.9), (6.5, 64.5, .5, 37.6, 8.0, 2.1), (15.0, 59.0, 10.0, 35.4, 7.2, 2.0), (23.0, 51.6, 20.0, 34.0, 5.6, 1.6), (31.0, 44.0, 30.0, 32.6, 3.6, 1.1),
                 (38.0, 37.4, 37.0, 31.0, 2.0, .7), (43.5, 31.6, 42.8, 29.4, 1.0, .35)])
LEAN = turns(0, math.radians(-35))[0]  # its body hangs between its shoulders and its tail like a boat, front end up
MIDDLE = np.array([0, 5.0, 50.5])
TOES = ((-26, 9.6), (3, 11.4), (31, 9.2), (183, 7.4))  # which way each points, and how long it is


def neck_line(steps=80):
    return smooth(np.column_stack([np.zeros(len(NECK)), NECK[:, :2]]), steps)


def on_wing(along, high):
    """Places on a wing, as y and z. along: from its wrist at 0 to its tip at 1. high: from its lower edge at 0 to its upper one at 1."""
    middle = (WING[:, :2] + WING[:, 2:4]) / 2
    share = np.concatenate([[0], np.cumsum(sculpt.long(np.diff(middle, axis=0)))])
    top, low = (np.stack([np.interp(along, share / share[-1], WING[:, i]) for i in pair], -1) for pair in ((0, 1), (2, 3)))
    return low + (top - low) * np.asarray(high)[..., None]


def form():
    """The bird without its feathers."""
    clay = Clay()
    clay.add(ball(MIDDLE, (6.4, 18.0, 8.8), LEAN), of="body")
    clay.add(ball((0, -5.0, 54.6), (6.2, 8.4, 9.4), LEAN), soft=4, of="body")
    clay.add(limb([(0, 15, 45), (0, 27, 38.5), (0, 37.5, 33)], [(4.6, 4.6), (2.8, 2.6), (1.7, .8)], side=(1, 0, 0)), soft=5, of="body")
    # A folded wing lies along each side like a shield, from its breast to past its tail, with an edge that stands off.
    middle, high = (WING[:, :2] + WING[:, 2:4]) / 2, sculpt.long(WING[:, :2] - WING[:, 2:4]) * .48
    clay.add(limb([(0, -3, 62.5), (0, 6, 62.6), (0, 15, 57.0), (0, 24, 49.0), (0, 33, 41.0)], [(4.6, 3.2), (5.4, 3.4), (4.6, 3.0), (3.2, 2.4), (1.8, 1.4)], side=(1, 0, 0)), soft=3.5, of="body")
    clay.add(*both(limb(np.column_stack([WING[:, 4], middle]), np.column_stack([WING[:, 5], high]), side=(.94, 0, .34), steps=30)), soft=1.0, of="body")
    clay.add(limb(np.column_stack([np.zeros(len(NECK)), NECK[:, :2]]), NECK[:, 2:], side=(1, 0, 0), steps=60), soft=4, of="neck")
    # A long flat head, with the beak of something that lives by one blow.
    clay.add(limb([(0, -18.4, 95.5), (0, -21.4, 96.6), (0, -24.4, 96.2), (0, -27.0, 95.6)], [(1.7, 1.9), (2.0, 2.15), (1.62, 1.6), (1.05, 1.0)], side=(1, 0, 0)), soft=1.2, of="head")
    clay.add(*both(ball((1.30, -23.7, 96.9), (.62, 1.5, .55))), soft=.8, of="head")
    clay.add(limb([(0, -25.4, 96.05), (0, -30, 95.72), (0, -36, 95.18), (0, -40.6, 94.62)], [(1.0, .82), (.70, .60), (.40, .36), (.06, .06)], side=(1, 0, 0)), soft=.45, of="head")
    clay.cut(*both(ball((1.82, -24.25, 96.35), (.5, .56, .52))), soft=.12)
    for side in LEGS:
        leg(clay, side)
    return clay


def leg(clay, side):
    hip, knee, hock, sole = LEGS[side]
    name = f"{side} leg"
    clay.add(limb([hip, (hip + knee) / 2 + [0, -1.0, .6], knee], [(2.2, 3.6), (2.1, 3.0), (1.6, 2.0)], side=(1, 0, 0)), soft=2.0, of=name)
    clay.add(limb([knee, knee * .72 + hock * .28, knee * .4 + hock * .6, hock], [(1.6, 2.0), (1.15, 1.4), (.80, .90), (.84, .92)], side=(1, 0, 0)), soft=1.0, of=name)
    clay.add(ball(hock, (1.02, 1.26, 1.5)), soft=.7, of=name)
    clay.add(limb([hock, hock * .5 + sole * .5, sole], [(.78, .90), (.62, .76), (.76, .88)], side=(1, 0, 0)), soft=.6, of=name)
    clay.add(ball(sole + [0, 0, .1], (1.10, 1.26, .95)), soft=.6, of=name)
    hand = np.sign(sole[0])
    for turn, long_ in TOES:
        out = np.array([math.sin(math.radians(turn)) * hand, -math.cos(math.radians(turn)), 0])
        path = [sole + out * far * long_ + [0, 0, high - sole[2]] for far, high in ((.03, max(1.15, sole[2] - .1)), (.28, 1.0), (.46, .62), (.64, .82), (.82, .52), (.93, .55), (1.0, .30))]
        clay.add(limb(path, [.80, .60, .60, .45, .44, .28, .05], steps=18), soft=.35, of=name)


def plain_skin(clay, grain):
    """Its skin, finer at its head and feet, with the plates of its shins and toes."""
    shape = clay.skin(grain, 1, 150)
    shape = sculpt.finer(shape, lambda p: (p[:, 2] < 21.5) | (p[:, 1] < -19.5) & (p[:, 2] > 90))
    shape = sculpt.finer(shape, lambda p: (np.abs(p[:, 1] + 24.3) < 1.6) & (p[:, 2] > 94))
    shape = clay.settled(shape, grain / 2, 2)
    p, by = shape.points, 0.0
    plate = np.abs((p[:, 2] / .78) % 1 - .5) * 2
    for hand, (_, _, hock, sole) in ((1, LEGS["left"]), (-1, LEGS["right"])):
        off = np.hypot(p[:, 0] - sole[0], p[:, 1] - sole[1])
        toe = np.abs((off / .62) % 1 - .5) * 2
        front = p[:, 1] < np.interp(p[:, 2], [sole[2], hock[2]], [sole[1], hock[1]]) + .35
        shin = -.085 * np.clip((plate - .62) / .38, 0, 1) * front * (p[:, 2] > sole[2] + .8) * (p[:, 2] < hock[2] - 1)
        by = by + (shin - .07 * np.clip((toe - .6) / .4, 0, 1) * (off > 1.6) * (p[:, 2] > .7) * (p[:, 2] < 1.9)) * (p[:, 0] * hand > 0)
    return sculpt.raised(shape, by)


def flows(points, clay):
    """Which way feathers point on its skin, and how much each point belongs to its body, its neck, its head and its legs."""
    names = ["body", "neck", "head", "left leg", "right leg"]
    shares = clay.shares(points, names, 1.7)
    apart = points[:, 2] < 33  # down there its two legs have nothing to do with each other, however near one foot is to the other
    both_, left = shares[3] + shares[4], shares[3] > shares[4]
    shares[3], shares[4] = np.where(apart, both_ * left, shares[3]), np.where(apart, both_ * ~left, shares[4])
    line = neck_line()
    far, along = sculpt.from_line(points, line)
    step = np.gradient(line, axis=0)
    down = -step[np.round(along * (len(line) - 1)).astype(int)]
    down /= np.maximum(sculpt.long(down), 1e-9)[:, None]
    way = shares[0][:, None] * [0, .72, -.69] + shares[1][:, None] * down + shares[2][:, None] * [0, .9, .1] + (shares[3] + shares[4])[:, None] * [0, .2, -.98]
    return way / np.maximum(sculpt.long(way), 1e-9)[:, None], dict(zip(names, shares)), along


SLATE, PEARL, BUFF, WHITE, BLACK, RUST = (np.array(light(colour)) for colour in ("#767f87", "#a9b0b4", "#b3a99b", "#e9e5dc", "#15171b", "#8e5133"))


def colours(points, facing, shares, along):
    """A grey bird, paler and warmer up its neck, with a white throat that dark strokes run down, a white face with a black stripe over its eye, and black and white under its wings."""
    y, z = points[:, 1], points[:, 2]
    cloud = noise.clouds(points * [1, 1, .4], 2.6, 3)
    legs = shares["left leg"] + shares["right leg"]
    dye = shares["body"][:, None] * SLATE + shares["neck"][:, None] * BUFF + shares["head"][:, None] * WHITE + legs[:, None] * (BUFF * .8 + RUST * .35)
    blend = lambda dye, share, colour: dye + (np.asarray(colour) - dye) * share[:, None]
    front = ramp(-facing[:, 1], .35, .75) * shares["neck"]
    dye = blend(dye, front, WHITE)
    dye = blend(dye, front * ramp(np.abs(np.abs(points[:, 0]) - 1.0 - .5 * ramp(along, .6, .2)), .55, .25) * ramp(noise.clouds(points * [1, 1, .22], 1.1, 2, .5, 3), -.05, .30), BLACK * 2)
    breast = shares["body"] * ramp(y, 1, -5) * ramp(np.abs(points[:, 0]), 5.4, 3.4)
    dye = blend(dye, breast, WHITE)
    under = shares["body"] * ramp(facing[:, 2], -.15, -.5)
    dye = blend(dye, under, WHITE)
    dye = blend(dye, shares["body"] * ramp(np.abs(np.abs(points[:, 0]) - 5.0), 1.5, .8) * ramp(y, 4, 0) * ramp(z, 50, 46), BLACK)
    dye = blend(dye, shares["body"] * ramp(y + (z - 40) * .5, 27, 33), BLACK * 2.6)  # the tips of its wings
    dye = blend(dye, ramp(shares["head"], .25, .45) * ramp(z - .10 * (y + 24), 96.35, 96.75) * ramp(np.abs(points[:, 0]), .35, .65), BLACK)
    return np.clip(dye * (1 + .16 * cloud[:, None]), 0, 1)


def feathers(shape, clay, dice, coarse):
    """Everything it wears. coarse: how much larger and fewer its small feathers are. Gives back shapes, each with the corner of the skin that each of its own corners grows from."""
    points, facing = shape.points, sculpt.normals(shape)
    way, shares, along = flows(points, clay)
    made = []

    def put(kinds, host, lift, size, dye, way=way, sunk=.02, clings=.9, dives=.45, varies=.08):
        """clings: how much each follows the skin under it, so that none runs into a hollow. dives: by how many radians at most it may point down to do so. varies: how much lighter or
        darker one is than the next."""
        size, up = np.broadcast_to(np.asarray(size, float), len(host)), facing[host]
        way = np.broadcast_to(way[host] if len(way) == len(points) else way, (len(host), 3))
        flat = way - up * np.einsum("ij,ij->i", way, up)[:, None]
        steep = sculpt.long(flat) / sculpt.long(way)
        flat = flat / np.maximum(sculpt.long(flat), 1e-9)[:, None]
        under = clay.far(points[host] + flat * (size * .7)[:, None], 14.0) / (size * .7)
        lift = np.broadcast_to(lift, len(host)) - np.clip(under * clings, -.9, dives)
        turn = plumage.lying(up, way, lift)
        dye = np.broadcast_to(dye, (len(host), 3)) * (1 + varies * dice.uniform(-1, 1, (len(host), 1)))
        some = steep > .45  # where the skin faces the way it would point there's no telling how it lies
        host, size, turn, dye = host[some], size[some], turn[some], dye[some]
        made.append(plumage.laid(kinds, dice, points[host] - facing[host] * (size * sunk)[:, None], turn, size, dye, host))

    # A coat as fine as fur wherever no wing lies over it: shortest on its head, long and loose on its breast.
    side = np.interp(points[:, 1], WING[:, 0], WING[:, 4])
    wing = (shares["body"] > .5) & (points[:, 1] > -5) & (np.abs(points[:, 0]) > side - 1.5) & (facing[:, 2] < .75)
    legs = shares["left leg"] + shares["right leg"]
    long_ = shares["neck"] * np.interp(along, [.05, .30, .55, 1.0], [5.0, 4.0, 2.6, 1.7]) + shares["head"] * 1.2 + shares["body"] * 4.6 + legs * 2.4
    beak = (points[:, 1] < -25.9) & (points[:, 2] > 90)
    face = (points[:, 1] < -23.0) & (points[:, 2] > 90) & (points[:, 2] < 96.9)
    host = plumage.spots(shape, long_ * .19 * coarse, dice, ~((legs > .5) & (points[:, 2] < 31) | beak | face | wing))
    dye = colours(points[host], facing[host], {name: share[host] for name, share in shares.items()}, along[host])
    fur = [plumage.wisp(wide * coarse, droop, aside) for wide, droop, aside in ((.17, .15, .10), (.14, .30, -.12), (.20, .22, .05), (.13, .40, .16), (.16, .25, -.06))]
    stray = way[host] + dice.normal(0, .10, (len(host), 3))
    put(fur, host, dice.uniform(.07, .20, len(host)), long_[host] * dice.uniform(.8, 1.3, len(host)), dye, way=stray, sunk=-.01)
    wings(shape, put, dice)
    plumes(shape, facing, shares, along, dice, put, coarse)
    return made


def wings(shape, put, dice):
    """Rows of longer and longer feathers down each folded wing, which hang from its wrist and lie flat toward its tip. The last row makes its lower edge, and the dark ones of its hand reach
    out from under it."""
    reach = sculpt.long(np.diff((WING[:, :2] + WING[:, 2:4]) / 2, axis=0)).sum()
    falls = lambda along: np.radians(np.interp(along, [0, .18, .45, .75, 1], [82, 66, 46, 32, 27]))
    kinds = lambda wide, point=.36: [plumage.vane(wide * w, 6, .60, .03, droop, point) for w, droop in ((1.0, .06), (.92, .12), (1.08, .02))]
    rows = [(.985, 3.6, .56, 1.16), (.92, 3.8, .55, 1.12), (.85, 4.1, .54, 1.08), (.77, 4.5, .52, 1.04), (.68, 5.0, .50, 1.0), (.58, 5.8, .47, .96), (.46, 7.2, .42, .90), (.31, 11.0, .32, .74)]
    for hand in (1, -1):
        inward = np.array([-hand, 0, 0])

        def grow(kind, along, high, long_, dye, lift=.03, falls=falls, **more):
            """Feathers rooted on the wing. They're found from its outside."""
            starts, a = on_wing(along, high), falls(along)
            host = sculpt.met(shape, np.column_stack([np.full(len(along), hand * 30.0), starts]), inward, .55)
            put(kind, host, lift, long_, dye, way=np.column_stack([0 * a, np.cos(a), -np.sin(a)]), sunk=.004, **more)

        for i, (high, long_, wide, tone) in enumerate(rows):  # each row lies over the one below it, and the lowest lie flattest, so that they make one edge
            along = np.arange(.02, .53 + .20 * high, long_ * wide * .46 / reach)
            along = along + (.5 if i % 2 else 0) * (along[1] - along[0]) + dice.normal(0, .0035, len(along))
            flat = np.interp(high, [.31, .58], [.68, 1])
            grow(kinds(wide), along, high + dice.normal(0, .006, len(along)), long_ * np.interp(along, [0, .15, .7, 1], [.72, 1, 1, .8]) * dice.uniform(.96, 1.05, len(along)),
                 SLATE * tone * np.interp(along, [0, .5, .8], [1.08, 1, .72])[:, None], .030 + .004 * i, falls=lambda along: falls(along) * flat)
        # Its flight feathers: a row of broad blades that just look out from under those, and the long dark ones of its hand.
        along = np.linspace(.24, .74, 20)
        under = lambda along: np.radians(np.interp(along, [.24, .5, .74], [40, 27, 20]))
        grow(kinds(.19, .30), along, .26, 12.5, SLATE * .46, .012, falls=under, varies=.05)
        along = np.linspace(.56, .88, 13)
        grow(kinds(.15, .42), along, np.linspace(.16, .80, 13), np.linspace(16, 7, 13), BLACK * 2.6, .035, falls=lambda along: np.radians(np.interp(along, [.56, .88], [14, 38])), varies=.12)
        # The black patch on its shoulder, with rust and white down the edge below.
        along = dice.uniform(0, .05, 90)
        high = .84 + 1.8 * along + dice.normal(0, .07, 90)
        soft = [plumage.wisp(wide, droop, aside) for wide, droop, aside in ((.20, .2, .1), (.16, .3, -.1), (.24, .1, 0))]
        grow(soft, along, high, dice.uniform(3.6, 6.0, 90), BLACK * 1.4, dice.uniform(.05, .16, 90))
        along, high = dice.uniform(-.01, .02, 60), dice.uniform(.05, .60, 60)
        grow(soft, along, high, dice.uniform(2.6, 4.2, 60), np.where(dice.random((60, 1)) < .55, RUST, WHITE), dice.uniform(.05, .14, 60))
    tail = np.column_stack([np.linspace(-1.6, 1.6, 7), np.full(7, 29.0), np.full(7, 60.0)])
    fan = np.array([0, .80, -.60]) + np.linspace(-.12, .12, 7)[:, None] * [1, 0, 0]
    put(kinds(.24), sculpt.met(shape, tail, (0, 0, -1.0), .55), .02, 14.0, SLATE * .6, way=fan, sunk=.01, dives=.04)


def plumes(shape, facing, shares, along, dice, put, coarse):
    """What it wears for looks: long strands that hang over its wings, a beard on its breast, and the two ribbons of its crest."""
    p = shape.points
    strand = [plumage.wisp(wide * coarse, droop, aside, 7 if coarse < 1.5 else 4).noted(loose=1.0) for wide, droop, aside in ((.017, .30, .22), (.013, .50, -.20), (.020, .20, .10), (.015, .38, -.08))]

    def locks(host, fall, long_):
        """Strands that grow beside each other run together to one tip. fall: which way they hang. Gives back those that have one, which way each points and how long it is."""
        first = np.arange(0, len(host), 8)
        tip = p[host[first]] + fall(p[host[first]]) * (long_[first] * dice.uniform(.7, 1.15, len(first)))[:, None]
        far = sculpt.long(p[host][:, None] - p[host[first]][None])
        mine, some = far.argmin(1), far.min(1) < 3.5
        way = (tip[mine] - p[host] + dice.normal(0, .45, (len(host), 3)))[some]
        return host[some], way, sculpt.long(way) * dice.uniform(.65, 1.08, len(way))

    # Those over its wings are pale and narrow.
    want = (shares["body"] > .5) & (p[:, 1] > -4) & (p[:, 1] < 21) & (facing[:, 2] > .30) & (np.abs(p[:, 0]) > .8)
    host = plumage.spots(shape, .58 * coarse, dice, want)
    host, way, size = locks(host, lambda at: np.stack([np.sign(at[:, 0]) * .40, 0 * at[:, 0] + .72, 0 * at[:, 0] - .57], -1) + dice.normal(0, .05, at.shape), np.full(len(host), 17.0))
    put(strand, host, dice.uniform(.03, .08, len(host)), size, PEARL * 1.15, way=way, sunk=-.02, varies=.15)
    # The beard hangs from the lower third of its neck.
    host = plumage.spots(shape, .50 * coarse, dice, (shares["neck"] > .4) & (along > .08) & (along < .42) & (facing[:, 1] < -.30))
    host, way, size = locks(host, lambda at: np.array([0, .12, -1.0]) + dice.normal(0, .06, at.shape), np.interp(along[host], [.08, .24, .42], [13, 17, 9]))
    put(strand, host, dice.uniform(.04, .24, len(host)), size, WHITE, way=way, sunk=-.01, clings=.3)
    # Two long black ribbons from its nape, and short ones that lie beside them.
    host = sculpt.met(shape, np.array([(x, -19.4, 120) for x in (-.5, .5)]), (0, 0, -1), .55)
    put([plumage.wisp(.030, droop, aside, 9).noted(loose=.6) for droop, aside in ((.75, .05), (.95, -.05))], host, [.10, .16], [19, 16], BLACK * 1.4, way=np.array([(-.10, 1, .05), (.12, 1, .02)]), sunk=.004, clings=0)
    host = plumage.spots(shape, .55, dice, (shares["head"] + shares["neck"] > .6) & (p[:, 2] > 96.2) & (p[:, 1] > -22.4))
    put(strand, host, dice.uniform(.08, .22, len(host)), dice.uniform(2.5, 6.0, len(host)), BLACK * 1.5, way=np.array([0, 1, .02]) + dice.normal(0, .06, (len(host), 3)), sunk=.01)


def dress(grain, seed, coarse):
    """The whole bird: its skin, and its feathers with the corner of the skin that each of theirs goes with."""
    dice, clay = np.random.default_rng(seed), form()
    shape = plain_skin(clay, grain)
    made = feathers(shape, clay, dice, coarse)
    return shape, joined(*(one for one, _ in made)), np.concatenate([host for _, host in made]), clay


NECKS = 12  # so many joints up its neck, before that of its head
CHAIN = [f"neck {i + 1}" for i in range(NECKS)] + ["head"]


class Heron(Piece):
    def stand(self):
        """Every movement begins with this, so it happens once however many there are."""
        if "stand" not in self.did:
            self.did.add("stand")
            air, slow = self.cycles(self.place.times(5.5)), self.cycles(self.place.times(24))
            self.shift("body", .16 * np.sin(air), 2)
            self.turn("body", .004 * np.sin(air + .6))
            for i, name in enumerate(CHAIN):
                self.turn(name, .004 * np.sin(air + .9 + .12 * i) * math.sin(i * .9))
            self.glance(1.0)
            self.turn("head", .02 * np.sin(slow), 1)
        return self.play()

    def glance(self, much):
        """It looks to one side and the other, as birds do: at once, and then for a while not at all."""
        far = much * through(self.share, (0, 0), (.055, 0), (.07, .34), (.115, .34), (.13, .10), (.30, .10), (.32, -.12), (.36, -.12), (.38, 0), (.80, 0), (.82, -.26), (.88, -.26), (.90, 0), (1, 0))
        self.turn("head", far * .7, 2)
        self.turn(CHAIN[-2], far * .3, 2)

    def fish(self, start=0.0):
        self.stand()
        now, when = self.since(start, LONG)
        on = lambda keys: through(now, *keys)
        self.glance(-on([(5.5, 0), (7.5, 1), (19.8, 1), (21.0, 0)]))  # it has eyes for one thing only
        for axis in range(3):
            self.shift("body", on([(t, v[axis]) for t, v in BODY]), axis)
        self.turn("body", on([(t, v[3]) for t, v in BODY]))
        # Its neck goes from one bend to the next, each joint a little after the one below it, but not when it strikes.
        shapes = {name: bends(self.joints.rest, curve, look) for name, (curve, look) in POSES.items()}
        late, below = .05 * (1 - on([(0, 0), (STRIKE - 2.2, 0), (STRIKE - .4, 1), (STRIKE + 1.4, 1), (STRIKE + 3.2, 0)])), 0.0
        for i, name in enumerate(CHAIN):
            soon = -.26 * float(ramp(i, 2, 9))  # the top of its neck bends down before the rest has shot out, or its beak would sweep through the water
            bend = through(np.maximum(now - late * i, 0), *((t + soon * (t == STRIKE + .62), shapes[pose][i]) for t, pose in NECK_TIMES))
            self.turn(name, bend - below)
            below = bend
        self.turn("jaw", on(JAW))
        for axis, part in enumerate(("aside", "goes", "rises")):
            self.add("left foot", part, 0, on([(t, v[axis]) for t, v in FOOT]))
        self.add("left foot", "droops", 0, on([(t, v[3]) for t, v in FOOT]))
        self.add("gullet", "sinks", 0, on([(SWALLOW[0], 0), (SWALLOW[1], 1), (LONG - .3, 1), (LONG, 0)]))
        self.add("gulp", "scale", 0, 1.15 * on([(SWALLOW[0], 0), (SWALLOW[0] + .4, 1), (SWALLOW[1] - .7, 1), (SWALLOW[1], 0)]))
        self.play()
        head, tip = self.posed("head")[0], self.posed("tip")[0]
        under = np.flatnonzero((tip[:, 2] < 0) & (now < LONG))
        if not len(under):  # none of the few pictures of a short film shows it down there, so it's the one nearest to that moment
            under = np.abs(now - STRIKE - .9).argmin(keepdims=True)
        under = under[np.argsort(now[under])]
        deep = under[tip[under, 2].argmin()]
        falls = head[deep, 2] - tip[deep, 2]
        stands = head[deep] + (tip[deep] - head[deep]) * (head[deep, 2] / falls if falls > 1 else 1)  # where its beak meets the ground, or is above it where it points anywhere else just then
        foot = lambda y: self.spot(LEGS["left"][3] * [1, 1, 0] + [0, y, 0])
        steps = [SimpleNamespace(leaves=(when(leaves), foot(y)), meets=(when(meets), foot(z))) for (_, leaves, meets, _), y, z in ((STEPS[0], 0, STRIDE), (STEPS[1], STRIDE, 0))]
        return SimpleNamespace(steps=steps, strikes=(float(when(now[under[0]])), self.spot(stands)), leaves=float(when(now[under[-1]])), swallows=tuple(when(t) for t in SWALLOW))

    def settle(self):
        made, rest = {}, self.joints.rest
        bone = lambda a, b: (rest[b] - rest[a])[1:]
        body, lean = np.stack([self.total("body", "location", axis) for axis in range(3)]), self.total("body")
        for side in LEGS:  # its legs reach from its hips to where its feet are
            turn = lambda joint, angle, axis=0: made.update({(f"{side} {joint}", "rotation_euler", axis): angle})
            aside, goes, rises, droops = (self.total(f"{side} foot", part, 0) for part in ("aside", "goes", "rises", "droops"))
            hip = rest["body"][1:, None] + body[1:] + turned(bone("body", f"{side} hip"), lean)
            hang = np.maximum(droops, 0)  # it rolls off its toes and back onto them, so that none of them ever runs into the ground
            sole = rest[f"{side} foot"][1:, None] + np.stack([goes, np.maximum(rises, 3.4 * np.sin(hang) + 8.0 * np.sin(1.75 * hang))])
            shin = (np.arctan2(*-bone(f"{side} hip", f"{side} foot")) - np.arctan2(*(hip - sole))) * .42 - droops * .8  # it leans with the leg, and folds back while its foot is up
            thigh, calf = two_bones(hip, sole + turned(bone(f"{side} foot", f"{side} ankle"), shin), bone(f"{side} hip", f"{side} knee"), bone(f"{side} knee", f"{side} ankle"))
            spread = np.arcsin(np.clip((body[0] - aside) / -bone(f"{side} hip", f"{side} foot")[1], -.5, .5))  # and to the side, when its weight goes over one foot
            turn("hip", thigh - lean)
            turn("knee", calf - thigh)
            turn("ankle", shin - calf)
            turn("foot", droops - shin)
            turn("hip", spread, 1)
            turn("foot", -spread, 1)
            turn("toes", hang * .75)
            turn("hind toe", -hang * .9)
        # What it swallows goes down its throat, wherever that is just then.
        throat = np.stack([self.posed(name)[0] for name in ["body", *CHAIN]])
        down = (1 - np.clip(self.total("gullet", "sinks", 0), 0, 1)) * (len(throat) - 1)
        low, frames = np.minimum(down.astype(int), len(throat) - 2), np.arange(len(down))
        spot = throat[low, frames] + (throat[low + 1, frames] - throat[low, frames]) * (down - low)[:, None]
        for joint in "gullet", "gulp":  # the second only swells its throat, so that what hangs on the first keeps its size
            made |= {(joint, "location", axis): spot[:, axis] - self.joints.hangs(joint)[axis] for axis in range(3)}
        return made


def bends(rest, curve, look):
    """How far each joint of its neck is turned when the neck lies along a curve, without getting longer. curve: places of (y, z) that it runs through from the lowest joint on.
    look: how far its head is turned, in degrees, more for down."""
    if curve is None:
        return np.zeros(len(CHAIN))
    spots = np.array([rest[name][1:] for name in CHAIN])
    line = smooth(np.column_stack([np.zeros(len(curve) + 1), np.array([tuple(spots[0]), *curve])]), 400)[:, 1:]
    at, first, angles = spots[0], 0, []
    for bone in np.diff(spots, axis=0):
        far = np.hypot(*(line[first:] - at).T)
        beyond = np.flatnonzero(far >= np.hypot(*bone))
        first += beyond[0] if len(beyond) else len(far) - 1
        angles.append(float(between(bone, line[first] - at)))
        at = at + (line[first] - at) * np.hypot(*bone) / max(np.hypot(*(line[first] - at)), 1e-9)
    return np.array([*np.unwrap(angles), math.radians(look)])


# What it does in the 24 seconds of its fishing. Angles go round x: less than 0 lifts what lies in front.
LONG, STRIKE, SWALLOW, STRIDE = 24.0, 13.0, (16.9, 19.6), -25.0
STEPS = (3.4, 4.5, 7.4, 8.3), (19.6, 20.5, 22.6, 23.2)  # one forward and one back: when its heel lifts, its toes leave the ground and touch it again, and its foot lies flat
POSES = {  # the bend of its neck, and how its head is held
    "rest": (None, 0),
    "aims": (((-17, 58), (-25, 62), (-30, 68), (-29, 74.5), (-22, 77), (-17.5, 81), (-19, 87), (-26, 88)), 38),
    "coils": (((-15, 59), (-21.5, 63), (-24, 69), (-20.5, 74), (-13.5, 75), (-10, 79.5), (-13.5, 85.5), (-21, 86)), 44),
    "strikes": (((-16.3, 59.6), (-22.6, 62.0), (-30, 61.4), (-37.4, 57.2), (-44, 50.2), (-49.6, 41.0), (-54.0, 30.4), (-57.4, 19)), 64),
    "lifts": (((-16, 59), (-23.5, 65), (-27.5, 71.5), (-26, 78), (-21, 83.5), (-19, 90), (-23.5, 96)), 2),
    "tosses": (((-15, 61), (-21, 68), (-23, 76), (-21, 85), (-19.5, 94), (-20.5, 102)), -46),
    "gulps": (((-15, 61), (-22, 67.5), (-24.5, 75), (-21, 82), (-17.5, 89.5), (-19, 97)), -24),
}
NECK_TIMES = [(0, "rest"), (3.0, "rest"), (8.6, "aims"), (11.6, "coils"), (STRIKE, "coils"), (STRIKE + .62, "strikes"), (STRIKE + 1.15, "strikes"), (16.2, "lifts"), (17.3, "tosses"), (18.4, "tosses"), (20.0, "gulps"),
              (LONG - .5, "rest"), (LONG, "rest")]
# Its body: to its left, back, up, and how far it leans forward. It moves over its right foot before it lifts the left one, and between them once that stands again.
BODY = [(0, (0, 0, 0, 0)), (3.2, (-.9, -1.6, .2, .0)), (6.0, (-1.2, -4.6, -.5, .05)), (8.8, (1.0, -8.5, -1.8, .10)), (11.6, (1.2, -8.0, -4.0, .16)), (STRIKE, (1.2, -7.4, -4.2, .15)), (STRIKE + .62, (.8, -10.6, -7.6, .385)),
        (STRIKE + 1.15, (.8, -10.6, -7.6, .385)), (16.2, (.8, -8.4, -2.2, .06)), (18.9, (-.5, -7.0, -1.6, .0)), (21.4, (-1.1, -3.4, -.6, 0)), (23.6, (0, 0, 0, 0)), (LONG, (0, 0, 0, 0))]
FOOT = [  # its left foot: to its left, back, up, and how far its toes hang down
    (0, (0, 0, 0, 0)), (STEPS[0][0], (0, 0, 0, 0)), (STEPS[0][1], (-.1, -4.6, 8.9, .60)), (5.8, (-.5, -13.0, 15.5, 1.0)), (STEPS[0][2], (0, STRIDE - 1.2, 5.1, .30)), (STEPS[0][3], (0, STRIDE, 0, 0)),
    (STEPS[1][0], (0, STRIDE, 0, 0)), (STEPS[1][1], (-.1, STRIDE - 1.5, 7.8, .5)), (21.3, (-.4, -13.0, 13.5, .85)), (STEPS[1][2], (0, -.8, 4.3, .25)), (STEPS[1][3], (0, 0, 0, 0)), (LONG, (0, 0, 0, 0)),
]
JAW = [(0, 0), (STRIKE + .30, 0), (STRIKE + .55, .24), (STRIKE + .85, .055), (17.0, .055), (17.25, .22), (17.7, .02), (18.1, .13), (18.5, 0), (LONG, 0)]


STOPS = np.linspace(.17, .955, NECKS + 1)  # how far along its neck each joint is, the last being that of its head


def skeleton():
    """Its joints: the name of each, where it is and which it hangs on."""
    line, bones = neck_line(400), [("body", LEGS["left"][0] * [0, 1, 1], None)]
    for i, stop in enumerate(STOPS):
        bones.append((f"neck {i + 1}" if i < NECKS else "head", line[round(stop * 399)], bones[-1][0]))
    bones += [("jaw", (0, -23.4, 95.25), "head"), ("tip", (0, -39.6, 94.55), "head"), ("gullet", line[0], None), ("gulp", line[0], None)]
    for side, (hip, knee, hock, sole) in LEGS.items():
        on = "body"
        for joint, at in ("hip", hip), ("knee", knee), ("ankle", hock), ("foot", sole), ("toes", [sole[0], sole[1] - 3.4, .7]), ("hind toe", [sole[0], sole[1] + 1.5, .9]):
            bones.append((f"{side} {joint}", at, on))
            on = f"{side} foot" if joint in ("foot", "toes") else f"{side} {joint}"
    return bones


def finish(detail, seed):
    """Everything about it that takes long to work out: its skin and its feathers, and how much each of their corners goes with each joint."""
    shape, worn, order, clay = dress(min(.32 / detail**.5, .7), seed + 3, max(1, detail**-.5))  # cells any larger would lose its toes
    points = shape.points
    way, shares, along = flows(points, clay)
    chain = joints.chain(along, [-1, *STOPS], .8) * (shares["neck"] + shares["head"])
    goes = dict(zip(["body", *CHAIN], chain))
    goes["body"] = goes["body"] + shares["body"]
    for side, line in LEGS.items():
        _, down = sculpt.from_line(points, line)
        down = np.maximum(down, 1.2 * ramp(points[:, 2], line[3, 2] + 1.4, line[3, 2] + .3))  # its toes lie on the ground, however far its shin leans over them, and go with nothing but its foot
        thigh, calf, shin, foot = joints.chain(down, [0, 1 / 3, 2 / 3, .985], (1, .8, .3, .3)) * shares[f"{side} leg"]
        ahead, behind = (np.clip((v + .8) / 1.6, 0, 1) for v in (line[3, 1] - 3.4 - points[:, 1], points[:, 1] - line[3, 1] - 1.5))
        goes |= {f"{side} hip": thigh, f"{side} knee": calf, f"{side} ankle": shin, f"{side} toes": foot * ahead, f"{side} hind toe": foot * behind, f"{side} foot": foot * (1 - ahead - behind)}
    goes = joints.evened(shape, goes, 10)
    dye = colours(points, sculpt.normals(shape), shares, along) * .8
    legs = np.clip((31.5 - points[:, 2]) / 2.5, 0, 1)[:, None] * (shares["left leg"] + shares["right leg"] > .5)[:, None]
    dye = dye * (1 - legs) + np.array(light("#7d7a4e")) * legs
    beak = np.clip((-25.0 - points[:, 1]) / 1.2, 0, 1)[:, None] * (points[:, 2:] > 90)
    dark = np.clip((points[:, 2:] - 95.3) / 1.0, 0, 1)
    dye = dye * (1 - beak) + (np.array(light("#c98f35")) * (1 - dark) + np.array(light("#3a3226")) * dark) * beak
    shape.notes = dict(rest=points.copy(), dye=dye.astype(np.float32), scaly=legs[:, 0], horn=beak[:, 0])
    lower = Clay().add(limb([(0, -23.2, 95.15), (0, -26, 95.05), (0, -32, 94.75), (0, -40.1, 94.4)], [(1.0, .55), (.92, .50), (.56, .36), (.05, .05)], side=(1, 0, 0))).skin(.16)
    lower.notes = dict(rest=lower.points.copy(), dye=np.tile(np.array(light("#c08a3a"), np.float32), (len(lower.points), 1)), horn=np.ones(len(lower.points), np.float32))
    return shape, goes, worn, {joint: share[order] for joint, share in goes.items()}, lower


def build(place, name, root, detail, seed):
    piece = Heron(place, name, root)
    shape, goes, worn, go, lower = kept(place, (name, detail, seed), lambda: finish(detail, seed))
    for joint, at, on in skeleton():
        piece.joints.add(joint, at, on)
    piece.skin(shape, goes, bare, swell=("gulp", 4.2))
    piece.skin(worn, go, barbs, name="feathers", wind=(.055, 6.0), swell=("gulp", 4.6))
    piece.thing(lower, bare, name="lower beak", on="jaw")
    for side, hand in ("left", 1), ("right", -1):
        eye = globe(.55, 28, 18)
        out = np.array([[0, 0, hand], [-hand, 0, 0], [0, 1.0, 0]])  # its z goes out of the head
        piece.thing(Shape(eye.points, eye.faces, dict(ball=eye.points)).moved((hand * 1.36, -24.25, 96.42), out), stare, name=f"{side} eye", on="head")
    return piece


def bare(t):
    """Its skin: plates on its legs, horn on its beak, and the down that shows between its feathers."""
    rest, dye, scaly, horn = t.note("rest", three=True), t.note("dye", three=True), t.note("scaly"), t.note("horn")
    cloud, fine = t.noise(rest, 1.6, detail=5, rough=.62), t.noise(rest, .22, detail=4, rough=.6)
    crack = t.step(t.cells(rest * (1, 1, .8), .55, feature="DISTANCE_TO_EDGE"), 0, .13)
    down, grain = t.noise(rest * (1, 1, .22), .16, detail=4, rough=.7), t.noise(rest * (1, .06, 1), .10, detail=3)
    tone = dye * (cloud * .7 + .62) * t.mix(scaly * (1 - crack), 1.0, .5) * t.mix(horn, 1.0, .72 + grain * .56)
    height = t.mix(scaly, down * .10 * (1 - horn) + grain * .012 * horn, crack * .05 + fine * .03)
    return paint.surface(t, tone, t.mix(t.max(scaly, horn), .92, t.mix(cloud, .30, .55)), height=height)


def barbs(t):
    """A feather: fine lines that run from its shaft to its rim, darker toward its root, with the light coming through."""
    tip, edge, dye = t.note("tip"), t.note("edge"), t.note("dye", three=True)
    line = t.sin((tip * 34 - edge * 5 + t.note("which") * 9) * 6.283) * .5 + .5
    split = t.step(t.noise(t.vec(tip * 6 - edge * 1.6, t.note("which") * 40, 0), .35, detail=3), .60, .72)
    tone = dye * (.72 + tip * .42) * (.84 + line * .30) * (1 - split * .35)
    tone = t.mix(t.step(edge, .10, .02) * .55, tone, dye * 1.7)  # its shaft
    return t.leaf(tone, dye * 1.5 + (.05, .035, .015), share=.34, rough=.55, Sheen_Weight=.25)


def stare(t):
    at = t.note("ball", three=True)
    far = t.length(t.vec(at.x, at.y, 0))
    ring = t.mix(t.noise(at, .06, detail=4), "#c98a10", "#f3cf4a")
    tone = t.mix(t.step(far, .40, .44), ring, "#15120e")
    return t.surface(t.mix(t.step(far, .20, .18), tone, "#020202"), .08, Coat_Weight=1)
