"""A humpback whale as long as a bus and a half, that swims and leaps."""
import math
from types import SimpleNamespace

import numpy as np

from .craft import joints, paint, sculpt
from .craft.moves import ramp, through
from .craft.piece import Piece, kept
from .craft.sculpt import Clay, ball, both, hull, limb, wing
from ..shape import AROUND, Shape, ball as globe, grid, joined, pointing, smooth, turns

ABOUT = {
    "title": "A humpback whale",
    "says": "A grown humpback, 16 metres from its snout to the notch of its tail, with long white-edged flippers and a folded throat.",
    "box": ((-4.76, -8.06, -3.6), (4.76, 8.99, 1.86)),
    "stands": "It swims, so the middle of its body is at 0, 0, 0. Its head is toward y minus.",
    "does": {
        "swim": {"says": "swim(strokes, start, reach): beats its tail that many whole times in the loop, with its flippers and its whole body going along. start: another share of a beat for "
                         "each of several", "with": {"strokes": 2}, "box": ((-5.8, -8.1, -4.7), (5.6, 9.0, 2.3))},
        "breach": {"says": "breach(start, seconds, high, far, side): once in the loop it breaks through the ground or the water at 0, 0, 0, arches, spreads its flippers, rolls onto its side and "
                           "falls back. start: when, as a share of the loop. high, far: how high its middle goes and how far it travels, in lengths of the whale. side: 1 or -1. Before and after it "
                           "waits deep below. Gives back .through, .highest and .hits, in seconds of the loop, and .at(second), which says where its middle is then and which way its head points",
                   "with": {"start": 0.1, "seconds": 5}, "box": ((-6.0, -20.0, -26.0), (6.0, 11.6, 9.8))},
    },
    "asks": {"dusted": "the colour of the sand it's covered with, if it has come out of any"},
    "joints": {"flight": "all of it, on its way through a leap", "body": "all of it, to roll it round its own length", "neck": "its head, a little", "flukes": "where its tail fin begins",
               "left fluke": "that half of its tail fin", "right fluke": "", "left flipper": "its shoulder", "right flipper": "", "left flipper tip": "the outer half", "right flipper tip": "",
               "left eye": "the ball, to look about", "right eye": ""},
    "costs": {"triangles": 640000, "memory": 0.1, "build": 10},
}

LONG = 16.0  # from the tip of its snout to the notch in its tail

# Where along it: its top, its widest height, its bottom and half its width there.
BODY = np.array([  # everything but the upper jaw
    (.000, .06, -.06, -.22, .34), (.015, .12, -.10, -.36, .50), (.05, .25, -.12, -.56, .80), (.09, .34, -.14, -.78, 1.02), (.13, .40, -.17, -.98, 1.19), (.17, .55, -.20, -1.18, 1.32),
    (.21, .92, -.20, -1.34, 1.43), (.25, 1.24, -.18, -1.47, 1.53), (.32, 1.47, -.14, -1.62, 1.66), (.40, 1.58, -.08, -1.71, 1.70), (.48, 1.58, -.02, -1.69, 1.60), (.56, 1.48, .02, -1.53, 1.36),
    (.64, 1.25, .04, -1.22, 1.03), (.72, .96, .05, -.87, .71), (.80, .68, .05, -.56, .44), (.88, .45, .04, -.36, .28), (.94, .33, .02, -.28, .20), (.985, .24, .02, -.20, .13)])
SNOUT = np.array([  # the upper jaw, which lies on the lower one like a lid that's too small
    (.004, .15, .06, -.10, .24), (.02, .27, .10, -.15, .43), (.05, .46, .18, -.2, .64), (.09, .67, .27, -.2, .80), (.13, .86, .33, -.2, .92), (.17, 1.03, .36, -.2, 1.04), (.21, 1.16, .30, -.2, 1.16),
    (.26, 1.24, .2, -.2, 1.20), (.32, 1.30, .1, -.2, 1.1)])
MOUTH = np.array([(.002, .05), (.02, .135), (.05, .25), (.09, .34), (.13, .39), (.165, .37), (.192, .27), (.213, .10), (.228, -.11), (.237, -.33), (.241, -.52)])  # the line of its lips from the side


FLIPPER = np.array([  # out from the shoulder: its front edge, its back edge, how thick it is and how it curves
    (-.55, -.46, .52, .60, 0), (0, -.52, .48, .56, 0), (.55, -.58, .46, .50, .05), (1.2, -.62, .50, .42, .11), (2.0, -.55, .60, .34, .16), (2.8, -.38, .68, .27, .15), (3.6, -.08, .78, .20, .06),
    (4.3, .30, .90, .14, -.10), (4.75, .62, .99, .09, -.25), (4.95, .84, 1.02, .06, -.33)])
EYE = ((.2505 - .5) * LONG, -.36)  # how far along it its eye is, and how high
KNOBS = np.array([(.62, .10), (1.18, .15), (1.62, .10), (2.02, .11), (2.42, .15), (2.80, .10), (3.15, .10), (3.48, .10), (3.80, .085), (4.10, .08), (4.38, .07), (4.62, .06)])  # along its front edge
FLUKE = np.array([  # half of the tail, out from the middle
    (-.02, 6.40, 7.80, .46, .01), (.12, 6.50, 8.04, .42, .01), (.36, 6.72, 8.21, .35, .02), (.80, 6.99, 8.35, .28, .05), (1.25, 7.27, 8.46, .22, .08), (1.70, 7.61, 8.58, .17, .09), (2.10, 8.00, 8.71, .125, .05),
    (2.40, 8.39, 8.86, .09, -.03), (2.58, 8.74, 8.98, .06, -.10)])
FIN = np.array([(-.25, 1.05, 3.16, .56, 0), (0, 1.62, 3.10, .44, 0), (.13, 2.02, 3.05, .35, 0), (.24, 2.38, 3.04, .26, 0), (.33, 2.68, 3.07, .18, 0), (.38, 2.88, 3.10, .12, 0)])  # up from its back
SHOULDER = dict(by=(1.40, (.352 - .5) * LONG, -.72), turn=turns(math.radians(27), 0, math.radians(31))[0])


def at(along):
    """Metres along y for shares of its length."""
    return (np.asarray(along) - .5) * LONG


def rows(table):
    return np.column_stack([at(table[:, 0]), table[:, 1:]])


def form():
    """The whole animal in clay, before its skin is folded."""
    clay = Clay()
    clay.add(hull(rows(BODY), [(2.0, 2.25)] * 7 + [(2.05, 2.2)] * 4 + [(1.9, 2.0)] * 7, caps=(.35, 1.3)), of="body")
    clay.add(hull(rows(SNOUT), [(2.5, 2.2)] * 7 + [(2.2, 2.2)] * 2, caps=(.30, 0)), soft=.06, of="body")
    lips = clay.lips = lip_line(clay)
    right = np.concatenate([lips[::-1] * [-1, 1, 1], lips[1:]])
    share = np.abs(np.linspace(-1, 1, len(right)))
    clay.cut(limb(right, .002 + np.interp(share, [0, .10, .30, .70, .86, 1], [.012, .016, .026, .026, .012, 0]), steps=78), soft=.07)
    # The blowholes sit on a mound behind a guard that keeps the water off them.
    clay.add(ball((0, at(.205), .98), (.52, .95, .30)), soft=.45, of="body")
    clay.swell(limb([(-.32, at(.214), 1.15), (-.20, at(.188), 1.20), (0, at(.177), 1.19), (.20, at(.188), 1.20), (.32, at(.214), 1.15)], [.05] * 5), by=.06, over=.17)
    clay.cut(*both(limb([(.045, at(.188), 1.33), (.075, at(.198), 1.33), (.15, at(.210), 1.30)], [.022, .034, .012])), soft=.05)
    clay.swell(limb([(0, at(.01), .2), (0, at(.05), .46), (0, at(.10), .72), (0, at(.17), 1.04)], [.03] * 4), by=.045, over=.17)
    # Its back runs into a hump with a hooked fin, and from there to its tail along a keel.
    clay.add(ball((0, at(.632), 1.10), (.42, 1.35, .36)), soft=.5, of="body")
    upright = np.array([[0, 0, 1.0], [0, 1, 0], [1, 0, 0]])
    clay.add(wing(FIN, .05).moved((0, 0, 1.40), upright), soft=.16, of="body")
    keel = np.array([(0, at(a), z) for a, z in ((.70, 1.02), (.76, .83), (.82, .63), (.88, .47), (.94, .33))])
    clay.add(limb(keel, [(.10, .13), (.10, .12), (.09, .11), (.08, .10), (.06, .08)], side=(1, 0, 0)), soft=.22, of="body")
    clay.add(limb([(0, at(a), z) for a, z in ((.70, -.76), (.76, -.62), (.82, -.50), (.88, -.38), (.94, -.27))], [(.06, .05), (.10, .12), (.10, .14), (.08, .11), (.06, .08)], side=(1, 0, 0)), soft=.25, of="body")
    clay.add(*both(wing(FLUKE, .045, .30)), soft=.20, of="tail")
    flipper = wing(FLIPPER, .05, .30).moved(**SHOULDER)
    clay.add(*both(ball((-.05, .02, 0), (.55, .70, .34)).moved(**SHOULDER)), soft=.7, of="body")
    front = np.stack([KNOBS[:, 0], np.interp(KNOBS[:, 0], FLIPPER[:, 0], FLIPPER[:, 1]) + KNOBS[:, 1] * .35, np.interp(KNOBS[:, 0], FLIPPER[:, 0], FLIPPER[:, 4])], -1)
    clay.add(flipper, soft=.36, of="left flipper").add(flipper.mirrored(), soft=.36, of="right flipper")
    for spot, size in zip(front, KNOBS[:, 1]):
        knob = ball(spot, (size * .95, size * 1.05, size * .72)).moved(**SHOULDER)
        clay.add(knob, soft=.10, of="left flipper").add(knob.mirrored(), soft=.10, of="right flipper")
    eye(clay)
    return clay


def eye(clay):
    """A wet ball under two heavy lids, on a low mound right above the corner of its mouth. Remembers where the ball goes."""
    spot = clay.struck(np.array([[3.0, *EYE]], np.float32), (-1, 0, 0), 4.0)[0]
    out = np.array([clay.far(spot[None] + step, .3)[0] - clay.far(spot[None] - step, .3)[0] for step in np.eye(3, dtype=np.float32) * .12])
    out /= np.linalg.norm(out)
    back = np.array([0, 1, 0]) - out * out[1]
    back /= np.linalg.norm(back)
    frame = np.stack([back, np.cross(out, back), out], -1)
    lid = lambda rise, sag, high, thick: limb([spot + frame @ (.165 * a, rise * (1 - a * a) + sag * a, high - .050 * a * a) for a in np.linspace(-1, 1, 9)], thick, steps=20)
    clay.swell(*both(ball(spot, .07)), by=.075, over=.34)
    clay.cut(*both(ball(spot + frame @ (0, 0, .085), (.135, .066, .080), frame)), soft=.018)
    clay.add(*both(lid(.074, -.022, .088, .034 * np.array([.35, .7, .95, 1.1, 1.15, 1.1, .95, .7, .35]))), soft=.03, of="body")  # the upper one hangs, lower behind than before
    clay.add(*both(lid(-.064, -.016, .066, .024 * np.array([.35, .7, .9, 1.05, 1.1, 1.05, .9, .7, .35]))), soft=.03, of="body")
    clay.eye = spot + frame @ (0, .004, -.012), frame


def lip_line(clay):
    """The line where its lips meet, on its left, from the tip of its snout to the corner under its eye."""
    line = MOUTH[np.argsort(MOUTH[:, 0])]
    share = np.linspace(0, len(line) - 1, 40)
    path = np.stack([sculpt.through(np.arange(len(line)), line[:, i], share) for i in (0, 1)], -1)
    start = np.column_stack([np.full(40, 3.0), at(path[:, 0]), path[:, 1]]).astype(np.float32)
    hit = clay.struck(start, (-1, 0, 0), 4.0)
    tip = clay.struck(np.array([[0, at(-.05), MOUTH[0, 1] - .01]], np.float32), (0, 1, 0), 3.0)
    return smooth(np.concatenate([tip, hit[hit[:, 0] > .12]]), 40)


def girth(points):
    """How far along its body points are, from 0 to 1, and how far round it from the line under its belly: 0 there, 90 degrees at its widest."""
    along = points[:, 1] / LONG + .5
    mid, low, half = (np.interp(along, BODY[:, 0], BODY[:, i]) for i in (2, 3, 4))
    return along, np.degrees(np.arctan2(np.abs(points[:, 0]) / half, (mid - points[:, 2]) / (mid - low)))


STEP = 6.6  # degrees round its belly from one fold to the next


def pleats(points, dice):
    """The folds of its throat, which open when it feeds: how much each point is raised or lies in one, and how deep in one it is from 0 to 1."""
    along, round_ = girth(points)
    round_ = round_ - 11 * np.exp(-(((along - .243) / .034) ** 2)) * ramp(round_, 34, 62)  # they swing up round the corner of its mouth
    round_ = round_ + 1.3 * np.sin(along * 31 + points[:, 0] * 1.1) + .8 * np.sin(along * 67 + round_ * .21)
    which = np.floor(round_ / STEP).astype(int).clip(0, 17)
    across = np.abs(round_ / STEP - which - .5) * 2  # 0 on the fold between two grooves, 1 in a groove
    left = (points[:, 0] > 0).astype(int)
    # Every groove has ends of its own, and in front only every other one goes on to the chin.
    groove = np.where(round_ / STEP - which > .5, which + 1, which)
    count = np.arange(19)
    starts = np.where(count % 2 == 1, .085, np.where(count % 4 == 2, .045, .018))[None] + dice.uniform(0, .018, (2, 19)) + np.interp(count * STEP, [0, 46, 53, 59.4, 66, 72.6, 79], [0, 0, .06, .13, .245, .262, .275]) * (1 - np.where(count % 2 == 1, .085, .03) * 2)
    ends = np.interp(count * STEP, [0, 20, 45, 60, 66, 73, 80], [.575, .565, .53, .47, .43, .345, .33])[None] + dice.uniform(-.03, .02, (2, 19))
    there = ramp(along, starts[left, groove], starts[left, groove] + .035) * ramp(along, ends[left, groove], ends[left, groove] - .07)
    there *= groove * STEP < 80
    valley = np.clip((across - .60) / .40, 0, 1) ** 1.6 * there
    near = np.interp(along, [0, .05, .15, .3], [.3, .5, .85, 1])
    return (-.052 * valley + .010 * (1 - across**2) * there) * near, valley


def bumps(shape, lips, dice):
    """Where the knobs on its head sit, and how wide each is."""
    spots = [(0, a, .085) for a in (.022, .046, .070, .094, .118, .143)]
    half = lambda a: np.interp(a, SNOUT[:, 0], SNOUT[:, 4])
    for side in (-1, 1):
        spots += [(side * .84 * half(a), a + dice.normal(0, .002), dice.uniform(.07, .10)) for a in np.arange(.014, .188, .0145)]
        spots += [(side * (.40 + .06 * dice.random()) * half(a), a, dice.uniform(.06, .08)) for a in np.arange(.034, .165, .027)]
    spots = np.array([(x + dice.normal(0, .025), a + dice.normal(0, .0022), wide * dice.uniform(.7, 1.15)) for x, a, wide in spots if dice.random() > .12])
    top = sculpt.met(shape, np.column_stack([spots[:, 0], at(spots[:, 1]), np.full(len(spots), 3.0)]), (0, 0, -1), .03)
    along = np.array([(a + dice.normal(0, .006), dice.uniform(.22, .52), dice.uniform(.05, .11)) for a in np.arange(.012, .165, .017) if dice.random() > .3]
                     + [(dice.uniform(.004, .035), dice.uniform(.2, .46), dice.uniform(.05, .11)) for _ in range(9)])
    y = at(along[:, 0])
    low = np.interp(y, lips[:, 1], lips[:, 2]) - along[:, 1]
    jaw = np.concatenate([sculpt.met(shape, np.column_stack([np.full(len(y), side * 3.0), y, low]), (-side, 0, 0), .03) for side in (-1, 1)])
    return shape.points[np.concatenate([top, jaw])], np.concatenate([spots[:, 2], along[:, 2], along[:, 2]])


def raise_bumps(points, spots, wide):
    """How much the knobs raise each point. They're low and round, and the wide ones lower still."""
    out = np.zeros(len(points), np.float32)
    near = np.flatnonzero(points[:, 1] < at(.21))
    for spot, size in zip(spots, wide):
        far = sculpt.long(points[near] - spot) / size
        out[near] = np.maximum(out[near], min(size * .42, .030) * ramp(far, 1.0, .05))
    return out


def on_flipper(points):
    """Where points are on the flipper of their side: out from its shoulder, back from its front edge's middle, and up through it."""
    return (sculpt.one_side(points) - np.array(SHOULDER["by"])) @ SHOULDER["turn"]


def shoulders(points):
    """The folds round the roots of its flippers, like rings in water, deepest before and behind them."""
    off = on_flipper(points)
    a, b = off[:, 1] / 1.15, off[:, 2] / .85
    far, way = np.hypot(a, b), np.arctan2(b, a)
    far = far + .03 * np.sin(way * 3 + 1) + .02 * np.sin(way * 7)
    ring = np.abs((far / .115) % 1 - .5) * 2
    where = ramp(far, .56, .70) * ramp(far, 1.35, .85) * (.25 + .75 * np.abs(np.cos(way)) ** 2) * ramp(off[:, 0], .35, -.1)
    return -.018 * np.clip((ring - .45) / .55, 0, 1) ** 1.7 * where


def creases(shape, clay, dice):
    """Folds round its eyes. Gives back the paths, how deep and how wide each is."""
    paths, deep, wide = [], [], []

    def fold(path, by, over):
        for flip in (1, -1):
            paths.append(np.asarray(path) * [flip, 1, 1])
            deep.append(-by * dice.uniform(.7, 1.2))
            wide.append(over)

    spot, frame = clay.eye
    for rise, long_, sag, by_ in ((.165, .24, -.05, .011), (.225, .30, -.08, .008), (-.140, .21, -.03, .009)):
        fold([spot + frame @ (long_ * b + .03, rise * (1 - .55 * b * b) + sag * b, .05) for b in np.linspace(-1, 1.15, 9)], by_, .020)
    for lift, long_ in ((.06, .20), (.01, .26), (-.05, .22), (-.11, .16)):  # behind it, where it has squinted into the light
        fold([spot + frame @ (.20 + long_ * b, -.02 + lift * (.35 + b) - .02 * b * b, .04) for b in np.linspace(0, 1, 6)], .008, .016)
    return paths, deep, wide


def skin(grain, seed):
    """Its finished form: the clay, finer where people look, with everything that folds and swells on it."""
    dice, clay = np.random.default_rng(seed), form()
    shape = clay.skin(grain, 1, 150)
    shape = sculpt.finer(shape, lambda p: (p[:, 1] < at(.235)) | ((girth(p)[1] < 100) & (p[:, 1] < at(.59)) & (np.abs(p[:, 0]) < 1.85)) | (np.abs(p[:, 0]) > 1.85) | (p[:, 1] > 6.45))
    spot = clay.eye[0]
    for near in (.52, .27):
        shape = sculpt.finer(shape, lambda p: sculpt.long(sculpt.one_side(p) - spot) < near)
    shape = clay.settled(shape, grain / 2, 2)
    raised_, valley = pleats(shape.points, dice)
    body = (np.abs(shape.points[:, 0]) < 1.75) & (shape.points[:, 1] < at(.62))
    raised_, valley = raised_ * body, valley * body
    raised_ += raise_bumps(shape.points, *bumps(shape, clay.lips, dice)) + shoulders(shape.points)
    paths, deep, wide = creases(shape, clay, dice)
    raised_ += sculpt.lines(shape, [smooth(path, 28) for path in sculpt.laid(shape, paths)], deep, wide)
    lip = np.concatenate([clay.lips[::-1] * [-1, 1, 1], clay.lips[1:]]) - [0, 0, .15]  # the lower one rolls outward
    raised_ += sculpt.lines(shape, sculpt.laid(shape, [lip]), .06, .27)
    # The back edge of its tail is ragged.
    x, y = np.abs(shape.points[:, 0]), shape.points[:, 1]
    behind = np.interp(x, FLUKE[:, 0], FLUKE[:, 2]) - y
    notch = np.sin(x * 23 + 2 * np.sin(x * 9)) * .5 + np.sin(x * 51 + shape.points[:, 0] * 4) * .3
    shape = sculpt.raised(shape, raised_)
    shape.points[:, 1] += (np.minimum(notch, .1) * .055 * ramp(behind, .22, 0) * (y > 7.7) * ramp(x, .1, .5)).astype(np.float32)
    facing = sculpt.normals(shape)
    shape.notes |= dict(rest=shape.points.copy(), fold=valley.astype(np.float32), pale=pale(shape.points, facing), over=facing[:, 2], flat=unrolled(shape.points), crusty=np.zeros(len(shape.points), np.float32))
    return shape, clay


def unrolled(points):
    """Its skin laid flat, in metres: round its body from the line under its belly, and along it."""
    along, round_ = girth(points)
    mid, low, half = (np.interp(along, BODY[:, 0], BODY[:, i]) for i in (2, 3, 4))
    return np.stack([np.sign(points[:, 0]) * np.radians(round_) * (half + mid - low) / 2, points[:, 1], 0 * along], -1).astype(np.float32)


def pale(points, facing):
    """How white it is, before its edges are ragged: under its flippers and its tail, on its chin and along its belly."""
    along, round_ = girth(points)
    off, side = on_flipper(points), np.where(points[:, :1] < 0, [[-1, 1, 1]], [[1, 1, 1]])
    under = -(facing * side) @ SHOULDER["turn"][:, 2]
    front = off[:, 1] - np.interp(off[:, 0], FLIPPER[:, 0], FLIPPER[:, 1])
    flipper = ramp(off[:, 0], .1, 2.2) * (np.abs(points[:, 0]) > 1.5)
    out = flipper * np.maximum(ramp(under, -.25, .35), .60 * ramp(front, .34, .02) + .40 * ramp(off[:, 0], 1.8, 4.6))
    belly = ramp(round_, 52, 6) * np.interp(along, [.20, .36, .48, .56, .66], [0, .62, .84, .72, 0])
    chin = ramp(along, .11, .0) * ramp(round_, 100, 40) * .66
    tail = ramp(-facing[:, 2], .1, .5) * (along > .90) * ramp(np.abs(points[:, 0]), .1, .9) * np.interp(np.abs(points[:, 0]), [0, 1.9, 2.5], [.85, .8, .3])
    return np.maximum.reduce([out, belly * (1 - flipper), chin, tail]).astype(np.float32)


def barnacle(dice):
    """One, a hand's breadth across: a low crown of plates that never grew quite alike, with a small mouth."""
    sides = 20
    a = np.arange(sides) / sides * AROUND
    plates = sum(dice.uniform(.3, 1) * np.cos(a * many + dice.random() * 6) for many in (5, 6, 7, 9)) / 4
    rise = [(1.0, 0, .26), (.86, .36, .24), (.60, .62, .20), (.34, .72, .12), (.20, .60, 0), (.10, .34, 0)]
    lean = dice.normal(0, .10, 2)
    rings = [np.stack([far * np.cos(a) * (1 + rib * plates) + lean[0] * high, far * np.sin(a) * (1 + rib * plates) + lean[1] * high, np.full(sides, high)], -1) for far, high, rib in rise]
    return Shape(np.concatenate(rings), grid(sides, len(rise), closed=True), dict(mouth=np.repeat([0.0, 0, 0, .3, 1, 1], sides)))


def guests(shape, dice, many):
    """The barnacles that ride on it: where people see them on whales, on its chin, its lips, the front edges of its flippers and the tips of its tail. Gives back them all as one
    shape, and for each of its corners the corner of the skin that it sits on."""
    points, facing = shape.points, sculpt.normals(shape)
    along, round_ = girth(points)
    off = on_flipper(points)
    front = off[:, 1] - np.interp(off[:, 0], FLIPPER[:, 0], FLIPPER[:, 1])
    lumps = np.sin(points[:, 0] * 5.1 + 1) * np.sin(points[:, 1] * 6.3) * np.sin(points[:, 2] * 5.7 + 2) > .22  # they sit in colonies
    want = ramp(along, .085, .0) * ramp(round_, 105, 50) * (.2 + 2.8 * lumps) + ramp(along, .30, .05) * (round_ < 14) * lumps * 1.2
    want += (off[:, 0] > .5) * (np.abs(points[:, 0]) > 1.6) * ramp(front, .10, -.06) * (.15 + 2.6 * lumps)
    want += (along > .9) * (np.abs(points[:, 0]) > 1.5) * ramp(np.interp(np.abs(points[:, 0]), FLUKE[:, 0], FLUKE[:, 1]) + .14 - points[:, 1], -.02, .05) * lumps * 1.4
    want += (shape.notes["fold"] < .1) * (along < .5) * (round_ < 60) * lumps * .035
    host = dice.choice(len(points), min(many * 3, int((want > 0).sum())), replace=False, p=want / want.sum())
    size = .014 + .034 * dice.random(len(host)) ** 2.0
    keep = apart(points[host], size * 1.5)[:many]
    order = np.argsort(points[:, 1])  # the skin round them is crusted too
    near = points[order]
    for i in keep:
        a, b = np.searchsorted(near[:, 1], points[host[i], 1] + np.array([-.11, .11]))
        shape.notes["crusty"][order[a:b]] = np.maximum(shape.notes["crusty"][order[a:b]], ramp(sculpt.long(near[a:b] - points[host[i]]), size[i] * 1.5 + .05, size[i]))
    kind, made, from_ = dice.integers(0, 6, len(keep)), [], []
    for i in range(6):
        some = keep[kind == i]
        if len(some):
            crown, spot, up = barnacle(dice), points[host[some]], facing[host[some]]
            wide = size[some][:, None] * [1, 1, dice.uniform(.7, 1.2)]
            made.append(crown.copies(spot - up * (size[some] * dice.uniform(.10, .45, len(some)))[:, None], pointing(up, dice.random(len(some)) * AROUND), wide, which=dice.random(len(some))))
            from_.append(np.repeat(host[some], len(crown.points)))
    return joined(*made), np.concatenate(from_)


def apart(points, gap):
    """Which points to keep so that none comes closer than its gap to one before it."""
    kept = []
    for i, spot in enumerate(points):
        if not kept or (sculpt.long(points[kept] - spot) > (gap[kept] + gap[i]) / 2).all():
            kept.append(i)
    return np.array(kept)


SPINE = {"chest": .30, "waist": .49, "loin": .59, "tail 1": .68, "tail 2": .76, "tail 3": .84, "flukes": .915}  # where along it each joint of its back is


THROUGH, HIGHEST = .16, .56  # when its snout breaks through and when it's highest, as shares of the seconds that a leap takes


class Whale(Piece):
    def swim(self, strokes, start=0.0, reach=1.0):
        beat, slow = self.cycles(max(1, round(strokes)), start), self.cycles(1, start)

        def lies(along):
            """How high its back is there and how steep: a wave that grows on its way to the tail."""
            size = lambda a: LONG * reach * (.012 - .055 * a + .115 * a * a)
            wave = lambda a: size(a) * np.sin(beat - a * 5.2)
            return wave(along), np.arctan((wave(along + .01) - wave(along - .01)) / (.02 * LONG))

        names, before = list(SPINE), 0.0
        self.shift("chest", lies(SPINE["chest"])[0], 2)
        for name, behind in zip(names, [*(SPINE[one] for one in names[1:]), 1.065]):
            steep = lies((SPINE[name] + behind) / 2)[1]
            self.turn(name, steep - before)
            before = steep
        self.turn("neck", (lies(.1)[1] - lies(SPINE["chest"])[1]) * .6)
        self.turn("neck", .05 * np.sin(slow + 1.0), 2)
        self.turn("body", .085 * reach * np.sin(slow) + .03 * np.sin(slow * 2 + 1), 1)  # it leans a little, now to one side and now to the other
        for i, name in enumerate(("waist", "loin", "tail 1")):
            self.turn(name, .022 * np.sin(slow - .5 * i), 2)
        for side, hand in ("left", 1), ("right", -1):
            self.turn(f"{side} fluke", -hand * .22 * reach * np.sin(beat - .97 * 5.2 - 1.9 - .25 * hand), 1)  # the tips of its tail hang back behind each beat
            own = .55 * hand + .5 * np.sin(slow + hand)  # its flippers never do quite the same
            self.turn(f"{side} flipper", .08 * np.cos(beat - 1.1 + own))
            self.turn(f"{side} flipper", hand * (.10 * np.sin(beat - 1.1 + own) + .16 * np.sin(slow + 1.2 * hand)), 1)
            self.turn(f"{side} flipper", hand * .12 * np.sin(slow + 2.1 * hand), 2)
            self.turn(f"{side} flipper tip", hand * .17 * np.sin(beat - 2.1 + own), 1)
            self.turn(f"{side} eye", hand * -.22 * np.sin(slow * 2 + .4), 2)
        return self.play()

    def breach(self, start=0.4, seconds=7.0, high=0.27, far=0.84, side=1):
        # Its middle flies up and comes down again as one pull would have it. All moments are shares of `seconds`.
        steep, top, rise = math.radians(62), math.radians(35), HIGHEST - THROUGH
        below, behind = -.5 * math.sin(steep), .5 * math.cos(steep)
        flies = lambda share: high - (high - below) * ((share - HIGHEST) / rise) ** 2
        hits = HIGHEST + rise * math.sqrt(max(high - .10, .02) / (high - below))  # that's when its belly touches
        under, over = hits + .34, hits + .46
        pace, falls = far / (hits - THROUGH), 2 * (high - below) * (hits - HIGHEST) / rise**2
        ahead = lambda share: behind - pace * (share - THROUGH)
        now, when = self.since(start, over * seconds)
        now = now / seconds

        def slows(begins, speed, ends):
            """It goes on into the ground as fast as it came, and slows down there."""
            t, long_ = np.clip((now - hits) / (under - hits), 0, 1), under - hits
            return begins * (2 * t**3 - 3 * t**2 + 1) + speed * long_ * (t**3 - 2 * t**2 + t) + ends * (3 * t**2 - 2 * t**3)

        rest = ahead(hits) - .20 * far, -.58  # where it's out of sight. From there it slides back to where it began
        y = np.where(now < hits, ahead(now), np.where(now < under, slows(ahead(hits), -pace, rest[0]), through(now, (under, rest[0]), (over, ahead(0)))))
        z = np.where(now < hits, flies(now), np.where(now < under, slows(flies(hits), -falls, rest[1]), through(now, (under, rest[1]), (over, flies(0)))))
        pitch = through(now, (0, steep), (THROUGH, steep), (HIGHEST, top), (hits, .02), (hits + .16, -.30), (under, -.38), (over, steep))
        self.shift("flight", y * LONG, 1)
        self.shift("flight", z * LONG, 2)
        self.turn("flight", -pitch)
        told = np.interp(now, [0, HIGHEST, hits, over], [0, HIGHEST, .90, 1.22])  # what its body does is told as if it fell more slowly
        act = lambda joint, axis, *keys: self.turn(joint, through(told, *keys), axis)
        for i, joint in enumerate(list(SPINE)[1:]):  # a last beat of its tail drives it up, then its back bends over the top, the tail after the body
            late, more = .022 * i, 1 + .12 * i
            act(joint, 0, (0, 0), (.06 + late, -.10 * more), (.17 + late, .105 * more), (.27 + late, -.02), (.52 + late, .082 * more), (.70 + late, .095), (.90 + late, -.03), (1.08 + late, 0))
            # It's wrung like a towel: its head rolls first, and its tail comes last.
            act(joint, 1, (.32 + late, 0), (.54 + late, -.15 * side), (.74 + late, -.09 * side), (.94 + late, .05 * side), (1.08 + late, 0))
            act(joint, 2, (0, 0), (.22 + late, .03 * side), (.50 + late, -.06 * side), (.72 + late, .055 * side), (.96 + late, 0))
        act("neck", 0, (0, 0), (.16, .05), (.34, -.14), (.56, -.24), (.78, .02), (1.0, 0))
        act("neck", 1, (0, 0), (.24, .05 * side), (.48, .36 * side), (.72, .18 * side), (1.0, 0))
        act("neck", 2, (0, 0), (.30, .04 * side), (.55, -.15 * side), (.82, .04 * side), (1.05, 0))
        act("body", 1, (0, 0), (.36, .05 * side), (.60, .85 * side), (.80, 1.70 * side), (1.0, 1.80 * side), (1.20, 0))
        for name, hand in ("left", 1), ("right", -1):
            act(f"{name} fluke", 1, (0, 0), (.10, -.30 * hand), (.24, .26 * hand), (.40, -.10 * hand), (.62, .30 * hand - .12), (.86, -.22 * hand), (1.05, 0))
            act(f"{name} eye", 2, (.36, 0), (.42, -.30 * hand), (.62, -.22 * hand), (.68, .20 * hand), (.95, 0))  # it looks round while it's up
            rest = SHOULDER["turn"][:, 0] * [hand, 1, 1]
            if hand == side:  # one flipper is flung out and up, and streams behind when it falls
                shoulder = (.10, (.40, .84, -.36)), (.26, (.52, .78, -.35)), (.44, (.97, -.05, .25)), (.58, (.80, -.38, .47)), (.76, (.82, .02, .57)), (.92, (.62, .60, .50))
                tip = (.12, (.66, .68, -.32)), (.34, (.60, .74, -.30)), (.52, (.80, .52, -.30)), (.66, (.93, .10, .35)), (.86, (.50, .62, .60))
            else:  # the other stays close to its breast until it has to catch the fall
                shoulder = (.10, (.42, .82, -.39)), (.30, (.36, .84, -.41)), (.55, (.42, .70, -.58)), (.70, (.74, .32, -.60)), (.84, (.93, -.12, -.34)), (.98, (.80, .50, -.33))
                tip = (.14, (.62, .74, -.26)), (.42, (.50, .80, -.33)), (.62, (.58, .60, -.55)), (.78, (.62, .74, -.25)), (.92, (.86, .10, -.50))
            for joint, poses, share in (f"{name} flipper", shoulder, 1.0), (f"{name} flipper tip", tip, .55):  # the outer half only adds to what the shoulder does
                angles = [(at, joints.toward(rest, np.asarray(way) * [hand, 1, 1]) * share) for at, way in poses]
                for axis in range(3):
                    act(joint, axis, (0, 0), *((at, angle[axis]) for at, angle in angles), (1.12, 0))
        self.play()
        middle, way = np.stack([0 * y, y * LONG, z * LONG], -1), np.stack([0 * pitch, -np.cos(pitch), np.sin(pitch)], -1)

        def at(second):
            """Where its middle is in the place and which way its head points, at one second of the loop or at many."""
            frame = np.asarray(second, float) * self.place.fps % len(middle)
            first, share = np.floor(frame).astype(int), (frame % 1)[..., None]
            there, ahead = (row[first] * (1 - share) + row[(first + 1) % len(row)] * share for row in (middle, way))
            spot = self.spot(there)
            ahead = self.spot(there + ahead) - spot
            return spot, ahead / np.linalg.norm(ahead, axis=-1, keepdims=True)

        return SimpleNamespace(through=when(THROUGH * seconds), highest=when(HIGHEST * seconds), hits=when(hits * seconds), at=at)


def finish(detail, seed):
    """Everything about it that takes long to work out: its skin with what rides on it, how much each corner goes with each joint, and where its eyes are."""
    shape, clay = skin(min(.05 / detail**.5, .12), seed + 4)  # cells any larger would lose the tips of its fins
    points = shape.points
    along = points[:, 1] / LONG + .5
    shares = dict(zip(["neck", *SPINE], joints.chain(along, [-1, .27, *list(SPINE.values())[1:]])))
    parts = clay.shares(points, ["body", "left flipper", "right flipper", "tail"], .10)
    for side, hand in ("left", 1), ("right", -1):
        out = (points * [hand, 1, 1] - np.array(SHOULDER["by"])) @ SHOULDER["turn"][:, 0]
        mine, far = parts[1 if hand > 0 else 2] * ramp(out, -.4, 1.8), ramp(out, 1.2, 3.8)
        for one in ("neck", *SPINE):
            shares[one] = shares[one] * (1 - mine)
        shares[f"{side} flipper"], shares[f"{side} flipper tip"] = mine * (1 - far), mine * far
        bend = ramp(points[:, 0] * hand, .1, 2.2) * (along > .88)
        shares[f"{side} fluke"] = shares["flukes"] * bend
        shares["flukes"] = shares["flukes"] * (1 - bend)
    crowns, host = guests(shape, np.random.default_rng(seed + 9), round(560 * min(1, 1.6 * detail)))
    return joined(shape, crowns.made_of(1)), {one: np.concatenate([share, share[host]]) for one, share in shares.items()}, clay.eye


def build(place, name, root, detail, seed, dusted=""):
    piece = Whale(place, name, root)
    shape, shares, (spot, frame) = kept(place, (name, detail, seed), lambda: finish(detail, seed))
    hang = piece.joints
    hang.add("flight", (0, 0, 0))
    hang.add("body", (0, 0, 0), "flight")
    last = "body"
    for joint, along in SPINE.items():
        hang.add(joint, (0, at(along), 0), last)
        last = joint
    hang.add("neck", (0, at(.27), 0), "chest")
    for side, hand in ("left", 1), ("right", -1):
        flip = np.array([hand, 1, 1])
        shoulder, tip = (np.array(SHOULDER["by"]) + SHOULDER["turn"] @ np.array(spot_) for spot_ in ((.1, .1, 0), (2.5, .15, .06)))
        hang.add(f"{side} flipper", shoulder * flip, "chest")
        hang.add(f"{side} flipper tip", tip * flip, f"{side} flipper")
        hang.add(f"{side} fluke", (hand * .75, 7.5, 0), "flukes")
        hang.add(f"{side} eye", spot * flip, "neck")
    piece.skin(shape, shares, place.material(hide, dusted=dusted or "", seed=seed), crust)
    for side, hand in ("left", 1), ("right", -1):
        turn = np.array([[hand, 1, 1]]).T * frame * [[hand, 1, 1]]
        ball_ = globe(.118, 36, 24)
        ball_ = Shape(ball_.points, ball_.faces, dict(ball=ball_.points)).moved(spot * [hand, 1, 1], turn)
        piece.thing(ball_ if hand > 0 else ball_.flipped(), eyeball, name=f"{side} eye", on=f"{side} eye")
    return piece


def crust(t):
    """Barnacles."""
    tone = t.mix(t.note("which"), "#8f897a", "#d5cdba")
    tone = t.mix(t.noise(t.own, .02, detail=4, rough=.7), "#4c463b", tone)
    return paint.surface(t, t.mix(t.note("mouth") * .8, tone, "#2a231e"), .9)


def eyeball(t):
    """Dark, with a long flat pupil."""
    at = t.note("ball", three=True)
    x, y = at.x, at.y
    far = t.length(t.vec(x, y, 0))
    pupil = t.step(t.length(t.vec(x / .036, y / .020, 0)), 1.0, .85)
    spokes = t.noise(t.vec(t.angle(y, x) * 2.4, far * 12, 0), .30, detail=4, rough=.7)
    iris = t.mix(spokes, "#0a0503", "#2c190d") * t.step(far, .078, .050, .35, 1)
    tone = t.mix(t.step(far, .080, .072), "#1c1614", iris)
    return t.surface(t.mix(pupil, tone, "#010101"), .03, Coat_Weight=1, Coat_Roughness=.01, Specular_IOR_Level=.8)


def hide(t, dusted="", seed=0):
    """Its skin: slate with pale clouds and old scars, tight and smooth like wet rubber, and white with ragged edges where it was told so. dusted: the colour of the sand on it."""
    rest = t.note("rest", three=True)
    own = rest + seed * 23.7
    large, small, fine, edge = t.noise(own, 1.7, detail=5, rough=.6), t.noise(own + 7, .30, detail=8, rough=.70), t.noise(rest, .03, detail=4, rough=.6), t.noise(own + 11, .85, detail=8, rough=.72)
    slate = t.mix(t.step(large, .32, .70), "#252e33", "#4d5a61")
    slate = t.mix(t.step(small, .50, .74) * .5, slate, "#7f8c92")
    white = t.mix(small, "#b4bfbe", "#f1f2ec")
    white = t.mix(t.step(t.noise(own + 3, .06, detail=4, rough=.7), .60, .72) * .7, white, "#48545a")
    share = t.step(t.note("pale") + (edge - .5) * 1.9 + (large - .5) * .4, .46, .54)
    tone = t.mix(share, slate, white)
    # Broken rings where barnacles sat, and scratches from other whales and from ropes, which come together in places and bend with the skin.
    worn = t.noise(own + 5, .16, detail=4, rough=.7)
    ring = t.step(t.abs(t.cells(own + worn * .05, .42) - .085), .030, .008) * t.step(t.cells(own, .42, what="Color").x, .70, .74) * t.step(worn, .42, .60)
    flat = t.note("flat", three=True) + seed * 5.3
    bent = flat + (t.noise(flat, 1.6, detail=2, three=True) - .5) * .55
    scratch = t.max(paint.scratches(t, bent, .42, 1.5, .008, .6, .25), t.max(paint.scratches(t, bent, .50, 1.0, .006, .6, .05), paint.scratches(t, bent, .9, 2.4, .010, .22, 1.2)))
    scratch = scratch * t.step(t.noise(flat + 20, 2.4, detail=2), .44, .62)
    tone = t.mix(t.max(ring * .28, scratch * .34), tone, "#a9b4b6")
    fold, crusty = t.note("fold"), t.note("crusty") * t.step(worn, .30, .60)
    tone = t.mix(fold * .62, tone, "#23221f")
    tone = t.mix(crusty * .75, tone, t.mix(fine, "#5f5a4e", "#aaa391"))
    # Its skin itself is dull. What shines is the water that runs off it, in streaks and beads, so a light breaks up on it into many small ones.
    grain, runs = t.noise(rest, .011, detail=3, rough=.6), t.noise(flat * (1, .10, 1), .085, detail=6, rough=.72)
    wet = t.step(runs, .49, .60) * t.step(t.noise(own + 31, .8, detail=4, rough=.65), .38, .58) * (1 - crusty)
    height = small * .0030 + fine * .0022 + grain * .0006 + wet * .0012 - scratch * .0012 + ring * .002 + crusty * fine * .012
    rough = t.mix(small, .42, .62) + crusty * .3
    if dusted:  # it lies on its back like dust on a wet car, thins out down its sides and stays in the folds
        speck, grain = t.noise(rest, .030, detail=3, rough=.7), t.noise(rest, .012, detail=2)
        lies = t.step(t.note("over") * .34 + (large - .5) * 1.0 + (edge - .5) * .55 + fold * .30 + (speck - .5) * .55, .10, .52)
        tone = t.mix(lies * .82 + .05, tone, t.mix(grain * .35, dusted, "#8d6d48"))
        height, rough = height + lies * (.010 + grain * .006), t.mix(lies, rough + .08, .95)
    return paint.surface(t, tone, rough, height=height, Specular_IOR_Level=.5, Coat_Weight=0.0 if dusted else wet * .55, Coat_Roughness=t.mix(runs, .30, .12))
