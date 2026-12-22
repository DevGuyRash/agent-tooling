"""A giant that has stood in a wood for so long that the wood has grown over it."""
import math
from types import SimpleNamespace

from mathutils import Matrix
import numpy as np

from .craft import joints, noise, sculpt, wood
from .craft.moves import angles_of, ramp, reach, through, turned_by
from .craft.piece import Piece, kept
from .craft.sculpt import Clay, ball, both, hull, limb
from .. import air
from ..shape import Shape, grid, joined, lathe, smooth

ABOUT = {
    "title": "The old one",
    "says": "A giant 27 metres tall that passes for trees: legs like trunks, a heavy body with a bank of moss for a back, one hand on its knee and the other nearly on the ground, the face of something "
            "as old as a tortoise, and antlers of living wood that reach up to 34 metres with room for a moon between them.",
    "box": ((-10.3, -6.6, -1.1), (9.3, 5.7, 34.5)),
    "stands": "The ground is at z = 0 between its feet, whose roots run on under it. It looks toward y minus.",
    "does": {
        "bow": {"says": "bow(start, seconds, glow, sees): once in the loop it leans on its knee and bows, reaches out its left hand with the palm open, tilts its head, looks for a while, blinks and straightens up "
                        "again. start: when, as a share of the loop. glow: how much its eyes shine while it looks, 0 for not at all. sees: "
                        "the spot in the place that it looks at, or else one on the ground 46 metres before it. "
                        "Gives back .looks, from which second of the loop to which. A place can have it reach farther, with add('left hand', 'goes', axis, metres) and "
                        "add('left hand', 'turns', axis, radians), a number for every frame, and play() after that", "with": {"seconds": 6}, "box": ((-11.4, -11.9, -1.1), (13.2, 5.9, 34.6))},
        "stand": {"says": "stand(): only breathes, and blinks now and then. bow() breathes too", "with": {}},
    },
    "joints": {"waist": "", "chest": "", "neck": "", "head": "", "left shoulder": "", "left elbow": "", "left wrist": "", "left finger 1": "", "left finger 1 tip": "", "left lid": "turns round x, down to 0 to shut",
               "left eye": "turns round x to look up and round z to look aside", "left shine": "the red of its colour is how much its iris glows", "left glow": "the lamp that throws "
               "that glow on its lids", "right shoulder": ""},
    "costs": {"triangles": 690000, "memory": 0.1, "build": 15},
}

# Each part follows a line of x, y, z, and is so thick there from side to side and from front to back. Its left leg stands for both.
LEG = np.array([(3.05, -.10, -1.2, 1.55, 1.55), (3.0, -.15, .9, 1.46, 1.46), (2.95, -.35, 3.4, 1.22, 1.26), (3.1, -.75, 6.4, 1.20, 1.28), (3.35, -1.10, 9.0, 1.45, 1.52), (3.1, -.45, 11.6, 1.62, 1.75), (2.7, .5, 14.0, 2.0, 2.2),
                (2.3, 1.0, 16.4, 2.0, 2.2)])
FORK = np.array([(.35, .5, 13.0, 1.15), (1.25, .2, 11.55, .95), (1.90, -.25, 9.6, .80), (2.35, -.6, 7.6, .70), (2.65, -.6, 5.8, .55)])  # its legs part in an arch, as two trunks do that have grown from one
BODY = np.array([(0, 1.6, 13.4, 3.1, 2.3), (0, .7, 15.2, 4.5, 3.6), (0, -.4, 17.2, 4.95, 4.6), (0, .4, 19.8, 4.7, 4.1), (0, 1.8, 22.4, 4.9, 3.4), (0, 1.7, 24.4, 3.7, 2.4)])  # from its hips over its belly to its shoulders
ARMS = {  # one hangs nearly to the ground, and the other rests on its knee
    "left": np.array([(5.0, .9, 23.0, 1.35, 1.35), (6.4, 1.3, 20.4, 1.12, 1.12), (7.3, 1.6, 17.3, .98, 1.02), (7.4, 1.0, 14.2, 1.10, 1.16), (7.0, -.2, 10.8, .94, 1.04), (6.6, -1.1, 7.9, .66, .78)]),
    "right": np.array([(-5.0, .9, 23.0, 1.35, 1.35), (-7.1, 1.3, 20.8, 1.12, 1.12), (-8.9, 1.2, 18.0, .98, 1.02), (-8.4, -.5, 15.4, 1.10, 1.16), (-6.9, -2.0, 13.1, .92, 1.00), (-5.4, -2.9, 11.5, .66, .76)]),
}
HANDS = {  # which way its fingers point, which way the back of the hand faces, and how far its fingers are bent at each joint
    "left": ((.07, -.22, -1.0), (.95, -.27, .10), (.12, .28, .26)),
    "right": ((.62, -.16, -.76), (-.20, -.92, .26), (.10, .46, .50)),
}
NECK = np.array([(0, 1.0, 22.6, 2.4, 2.2), (0, -1.2, 23.9, 1.62, 1.45), (0, -3.1, 24.65, 1.45, 1.4)])
HEAD = np.array([0, -3.5, 24.75])  # where its skull sits on its neck
UPPER = np.array([  # its skull and the upper half of its beak, along y: top, widest height, bottom, half its width
    (-3.10, -1.02, -1.30, -1.82, .22), (-2.95, -.55, -1.10, -1.80, .44), (-2.7, -.02, -.80, -1.64, .68), (-2.4, .46, -.50, -1.44, .90), (-2.0, .95, -.25, -1.26, 1.15), (-1.5, 1.36, 0, -1.13, 1.40),
    (-.8, 1.70, .10, -1.03, 1.58), (0, 1.90, .15, -1.0, 1.62), (1.0, 1.80, .1, -1.0, 1.44), (1.9, 1.35, 0, -.9, 1.1)])
LOWER = np.array([(-2.35, -1.42, -1.62, -1.86, .28), (-2.0, -1.24, -1.55, -2.0, .64), (-1.4, -1.08, -1.50, -2.08, 1.0), (-.5, -1.0, -1.42, -2.05, 1.24), (.5, -.95, -1.3, -1.9, 1.24), (1.4, -.8, -1.1, -1.5, 1.05)])
EYE, LOOKS = HEAD + [1.02, -1.86, .16], np.array([.60, -.79, -.12])  # its left one, and the way that looks
BALL, SLOPE = .40, .27  # how large that is, and how much it slopes, in radians
BEAM = np.array([(1.0, -4.15, 26.3, .54), (2.2, -4.35, 27.15, .47), (3.9, -4.0, 27.55, .41), (5.15, -3.5, 28.5, .36), (5.55, -3.2, 29.9, .28), (5.2, -3.1, 31.2, .19), (4.7, -3.2, 32.1, .06)])


def form(dice):
    clay = Clay()
    for hand in (1, -1):  # its legs are trunks like any others in the wood
        leg = LEG * [hand, 1, 1, 1, 1]
        clay.add(limb(leg[:, :3], leg[:, 3:] * .82, side=(1, 0, 0), steps=30), soft=.5, of="trunk")
        clay.add(*wood.cords(leg, 8, 1.3 * hand, dice, 1.12, .16, 20), soft=.13, of="trunk")
        wood.burls(clay, leg, 3, dice, "trunk", (-1.3, .6) if hand > 0 else (math.pi - .6, math.pi + 1.3), (.2, .8))  # in front and outside
        fork = FORK * [hand, 1, 1, 1]
        fork[1:, 2] -= .5 * (hand < 0)  # one side of the arch comes down lower
        clay.add(limb(fork[:, :3], fork[:, 3], steps=22), soft=.5, of="trunk")
        clay.add(ball((3.3 * hand, -1.75, 9.1), (1.10, .95, 1.35)), soft=.5, of="trunk")  # its knee
        wood.roots(clay, leg[1, :3] * [1, 1, 0], dice, "trunk")
    # Its body hangs forward over its hips, heavy and round, and its back is a bank.
    clay.add(limb(BODY[:, :3], BODY[:, 3:] * .88, side=(1, 0, 0), steps=26), soft=1.0, of="body")
    clay.add(ball((.5, -2.5, 16.4), (3.2, 2.0, 2.2)), soft=2.0, of="body")  # its belly sags a little to one side
    clay.add(ball((.3, 2.6, 23.4), (4.0, 2.5, 3.0)), soft=2.0, of="body")
    clay.add(ball((-1.6, 2.3, 25.0), (1.8, 1.7, 1.2)), soft=.7, of="body")
    clay.add(*wood.cords(BODY, 13, .75, dice, .90, .12, 18), soft=.22, of="body")
    wood.burls(clay, BODY, 6, dice, "body", (-2.8, -.3), (.2, .75))
    for side, arm in ARMS.items():
        hand = 1 if side == "left" else -1
        clay.add(limb(np.array([(0, 1.2, 24.9), (2.4 * hand, 1.35, 24.7), (4.4 * hand, 1.1, 23.5), tuple(arm[1, :3])]), [1.6, 1.75, 1.66, 1.10]), soft=.7, of="body")  # its shoulders slope down, heavy and round
        clay.add(limb(arm[:, :3], arm[:, 3:].mean(1) * .84, steps=26), soft=.35, of=f"{side} arm")
        clay.add(*wood.cords(arm, 6, 2.0 * hand, dice, 1.0, .16, 20), soft=.10, of=f"{side} arm")
        clay.add(ball(arm[2, :3] + [.16 * hand, .30, 0], (.80, .85, .95)), soft=.35, of=f"{side} arm")
        for share in (.24, .38, .62, .74):  # what's left of branches
            spot = np.array([np.interp(share * 5, np.arange(6), arm[:, k]) for k in range(3)])
            way = np.array([hand * dice.uniform(.6, 1.2), dice.uniform(-.6, .8), dice.uniform(-.1, .8)])
            clay.add(limb([spot, spot + way * dice.uniform(1.1, 1.8)], [.26, .09], steps=5), soft=.16, of=f"{side} arm")
        for name, path, thin in fingers(side):
            clay.add(limb(path, thin, steps=16), soft=.20, of=name)
            for spot, size in zip(path[1:-1], thin[1:-1]):
                clay.add(ball(spot, size * 1.22), soft=.10, of=name)
    head(clay, dice)
    antlers(clay, dice)
    clay.keep(sculpt.beyond((0, 0, -1.0), (0, 0, -1)))
    return clay


def fingers(side):
    """The fingers of a hand, which are roots with knuckles, and its thumb: the name, the path and the thickness of each. A path begins in the wrist, so that the hand is made of them, and
    turns at the knuckle and at two more joints."""
    along, back, bends = HANDS[side]
    along = np.array(along) / np.linalg.norm(along)
    back = back - along * np.dot(back, along)
    back /= np.linalg.norm(back)
    inner = np.cross(along, back) * (1 if side == "left" else -1)  # towards its thumb
    wrist, made = ARMS[side][-1, :3], []
    turned = lambda way, by: way * math.cos(by) - back * math.sin(by) if abs(way @ back) < 1e-6 else way * math.cos(by) - (back - way * (back @ way)) / np.linalg.norm(back - way * (back @ way)) * math.sin(by)
    for i, (aside, far, long_, spread) in enumerate(((.78, 2.0, 3.1, .15), (.26, 2.15, 3.7, .04), (-.30, 2.05, 3.4, -.07), (-.80, 1.78, 2.7, -.20))):
        way = along + inner * spread
        way /= np.linalg.norm(way)
        path = [wrist + inner * aside * .42, wrist + along * far + inner * aside + back * .05]
        for share, bend in zip((.42, .33, .25), bends):
            way = turned(way, bend * (1 + .12 * i))
            path.append(path[-1] + way * long_ * share)
        made.append((f"{side} finger {i + 1}", np.array(path), np.array([.49, .41, .33, .27, .15])))
    start = wrist + along * .37 + inner * .50
    path = [start, start + along * .78 + inner * .78 - back * .18, start + along * 1.78 + inner * 1.15 - back * .52, start + along * 2.72 + inner * 1.1 - back * 1.05]
    return [*made, (f"{side} thumb", np.array(path), np.array([.49, .41, .32, .17]))]


def on_hands(points):
    """Which points are on its hands, or close to them."""
    near = np.zeros(len(points), bool)
    for side in HANDS:
        paths = np.concatenate([path for _, path, _ in fingers(side)])
        near |= np.all((points > paths.min(0) - .5) & (points < paths.max(0) + .5), 1)
    return near


def head(clay, dice):
    """A burl with the face of a very old tortoise."""
    at = lambda *spot: HEAD + np.array(spot, float)
    along = lambda table: np.column_stack([table[:, 0] + HEAD[1], table[:, 1:4] + HEAD[2], table[:, 4]])
    clay.add(limb([(0, .9, 23.2), (0, -1.2, 23.9), at(0, .4, -.1)], [(2.1, 1.7), (1.62, 1.45), (1.45, 1.4)], side=(1, 0, 0)), soft=.9, of="neck")
    for x, start in ((-1.3, 21.9), (-.75, 21.2), (-.1, 20.9), (.6, 21.3), (1.25, 21.8)):  # the loose skin of its throat
        clay.add(limb([(x * .8, .4, start - .4), (x * .92, -1.2, 22.4), at(x * .85, .5, -1.5)], [.20, .30, .30], steps=12), soft=.34, of="neck")
    clay.add(hull(along(UPPER), [(1.35, 2.6), (1.4, 2.6), (1.5, 2.5), (1.6, 2.4), (1.75, 2.4), (1.85, 2.3), (2.0, 2.2), (2.1, 2.2), (2.1, 2.1), (2.1, 2.0)], caps=(.16, .5)), soft=.4, of="head")
    clay.add(hull(along(LOWER), [(2.4, 2.0)] * 6, caps=(.30, .4)), soft=.06, of="head")
    # The crown is a cluster of burls, out of which its antlers grow.
    for x, y, z, size in ((-.62, -.55, 1.50, 1.0), (.70, -.35, 1.52, .92), (.05, .45, 1.55, 1.1), (-1.15, .25, 1.15, .78), (1.2, .35, 1.10, .82), (.12, -1.05, 1.22, .55)):
        clay.add(ball(at(x, y, z), size * np.array([1, 1, .85])), soft=.30, of="head")
    out, frame = LOOKS / np.linalg.norm(LOOKS), eye_frame()
    clay.add(*both(ball(EYE - out * .36, .74)), soft=.45, of="head")
    # Brows of bark that lie on its eyes like hoods and run down past its temples, which makes it look kind.
    clay.add(*both(limb([at(.20, -2.36, .78), at(.60, -2.38, .94), at(1.12, -2.12, .74), at(1.52, -1.60, .30), at(1.70, -.95, -.22), at(1.62, -.2, -.72)], [(.18, .15), (.30, .24), (.36, .28), (.34, .26), (.26, .20), (.12, .10)],
                       side=(0, -.7, .7), steps=20)), soft=.30, of="head")
    clay.add(*both(ball(at(1.30, -.95, -.62), (.42, .80, .46))), soft=.40, of="head")  # cheeks
    clay.cut(*both(ball(EYE + out * .20, (.47, .47, .27), frame[:, [0, 2, 1]])), soft=.07)
    arc = lambda rise, sag, high, wide=.56: [EYE + frame @ (wide * a, high - .20 * a * a, rise * (1 - a * a) + sag * a) for a in np.linspace(-1, 1, 9)]
    lid = np.array([.40, .8, 1.05, 1.15, 1.15, 1.05, .9, .65, .35])
    clay.add(*both(limb(arc(.21, .07, .36), .125 * lid, steps=22)), soft=.07, of="head")  # the upper lid is heavy, most of all behind
    clay.add(*both(limb(arc(-.25, .04, .30), .085 * lid, steps=22)), soft=.07, of="head")
    clay.add(*both(limb(arc(-.42, .04, .20, .60), .085 * lid, steps=18)), soft=.12, of="head")  # and the bags under it
    lips = np.array([at(1.42, -.62, -.98), at(1.22, -1.35, -1.12), at(.88, -2.05, -1.32), at(.50, -2.62, -1.56), at(0, -2.98, -1.74)])
    clay.cut(limb(np.concatenate([lips, lips[-2::-1] * [-1, 1, 1]]), .045 * np.array([.2, .8, 1, .9, .8, .9, 1, .8, .2]), steps=40), soft=.08)
    clay.cut(*both(ball(at(.15, -2.98, -.98), (.055, .14, .045))), soft=.05)


def to_eye(points):
    """How far points are from the nearer of its eyes."""
    return sculpt.long(sculpt.one_side(points) - EYE)


def eye_frame():
    """Columns: along its left eye towards its beak, out of it, and up. Its eyes slope down behind, so that they still look kind when it bows over somebody."""
    out = LOOKS / np.linalg.norm(LOOKS)
    fore = np.cross(out, [0, 0, 1.0])
    fore /= np.linalg.norm(fore)
    fore = fore * math.cos(SLOPE) + np.cross(fore, out) * math.sin(SLOPE)
    return np.stack([fore, out, np.cross(fore, out)], -1)


def socket_frame(hand):
    """The same for either eye. The right one's first direction is turned round, so that both open and look alike."""
    return eye_frame() * np.array([[hand], [1], [1]]) * [hand, 1, 1]


def antlers(clay, dice):
    """Two crooked boughs with room for a moon between them."""
    clay.twigs, clay.boughs = [], []
    for hand in (1, -1):
        beam = np.column_stack([wood.crooked(BEAM[:, :3], dice, .10) * [hand, 1, 1], BEAM[:, 3] * dice.uniform(.92, 1.08, len(BEAM))])
        beam[-3:, 2] += dice.uniform(-.5, .1)
        clay.add(limb(beam[:, :3], beam[:, 3], steps=30), soft=.22, of="head")
        fine, thin = smooth(beam[:, :3], 60), np.interp(np.linspace(0, 1, 60), np.linspace(0, 1, len(beam)), beam[:, 3])
        for share, long_, up, out in ((.12, 1.7, .5, .2), (.34, 2.6, 1.0, .25), (.47, 3.4, .55, 1.0), (.58, 2.6, -.05, 1.0), (.68, 3.0, .8, .8), (.80, 2.0, .9, .5), (.52, 1.4, 1.0, -.5), (.90, 1.1, .8, -.4)):
            i = round((share + dice.uniform(-.03, .03)) * 59)
            way = np.array([out * hand, dice.uniform(-.55, .45), up + dice.uniform(-.1, .2)])
            clay.boughs.append(wood.bough(clay, clay.twigs, fine[i], way, long_ * dice.uniform(.85, 1.2), thin[i] * .62, dice, "head"))


PARTS = ["head", "neck", "body", "trunk", "left arm", "right arm"]


def skin(grain, seed):
    """Its bark. Gives back the shape, the clay under it and how much of each corner belongs to each of its parts and its fingers."""
    dice = np.random.default_rng(seed)
    clay = form(dice)
    shape = clay.skin(grain, 1, 150)
    face = lambda p: (p[:, 1] < HEAD[1] + .2) & (np.abs(p[:, 2] - HEAD[2] + .2) < 2.3) & (np.abs(p[:, 0]) < 1.9)
    shape = sculpt.finer(shape, lambda p: face(p) | on_hands(p))
    shape = sculpt.finer(shape, lambda p: to_eye(p) < .85)
    shape = clay.settled(shape, grain / 2, 2)
    p = shape.points
    names = [*PARTS, *(one for side in HANDS for one, _, _ in fingers(side))]
    parts = clay.shares(p, names, .42)
    parts = np.maximum(parts - .15 * parts.max(0), 0)  # or a hand would drag along the leg that it hangs beside
    parts = dict(zip(names, parts / parts.sum(0)))
    on_head = parts["head"]
    beams = np.column_stack([BEAM, BEAM[:, 3]])
    digits = [np.column_stack([path, thin, thin]) for side in HANDS for _, path, thin in fingers(side)]
    spot, thick = wood.runs(p, [*(line * [hand, 1, 1, 1, 1] for line in (LEG, beams) for hand in (1, -1)), *ARMS.values(), BODY, NECK, *clay.boughs, *digits])
    warp, near = wood.warped(p), to_eye(p)
    body = wood.furrows(spot + warp)
    face_ = noise.ridges((p + warp) * [1, .55, .34], .34, 3, .55, 3) * .7 + noise.ridges((p + warp) * [1, .7, .30], .13, 2, .5, 17) * .3
    rings = .5 + .5 * np.cos(near * 27 + 2.2 * noise.clouds(p, .5, 2, .5, 9))  # wood grows round what's in its way
    round_eye = ramp(near, 1.45, .70) * on_head
    face_ = face_ * (1 - round_eye * .85) + rings * round_eye * .85
    high = body * (1 - on_head) + face_ * on_head
    calm = ramp(near, .40, .80) * on_head + (1 - on_head)
    deep = np.minimum(.24, .24 * thick) * (1 - on_head) + .070 * on_head
    shape = sculpt.raised(shape, (high - .72) * deep * (.25 + .75 * calm) + noise.clouds(p, 1.1, 3) * .05 * (1 - on_head))
    bank = ramp(p[:, 2], 21.5, 24.5) * (1 - on_head) * .28 + ramp(p[:, 2], 2.6, .2) * .22
    moss = ramp(wood.damp(p, sculpt.normals(shape)) + bank, .38, .66) * (1 - ramp(near, 1.0, .72) * on_head)
    shape.notes = dict(rest=p.copy(), wood=np.where(on_head[:, None] > .5, p * [1, .55, 2.2], spot).astype(np.float32), furrow=(1 - high).astype(np.float32), moss=moss.astype(np.float32))
    return shape, clay, parts


def growth(shape, parts, dice, coarse):
    """What grows on it: cushions of moss, ferns on its back, and beards."""
    p, moss, made = shape.points, shape.notes["moss"], wood.Growth(shape, dice, coarse)
    down, at = made.facing[:, 2], p - HEAD
    near = to_eye(p)
    arms, head = parts["left arm"] + parts["right arm"], parts["head"] > .5
    made.moss((moss > .62) & (near > .9) & ~on_hands(p) & ~((at[:, 1] < -2.1) & (at[:, 2] < .5)), .205)
    made.ferns((moss > .6) & (p[:, 2] > 22.5) & (parts["head"] < .3) & (down > .35), 1.1)
    jaw = (parts["head"] + parts["neck"] > .5) & (at[:, 2] < np.interp(at[:, 1], [-2.3, 0, 1], [-1.70, -1.52, -1.40])) & (at[:, 2] > -2.7) & (at[:, 1] < 1.0) & (at[:, 1] > -2.28)
    made.beards(jaw & (down < .45), .19, lambda q: np.interp(np.abs(q[:, 0]), [0, .7, 1.5], [6.4, 4.6, 2.4]) * np.interp(q[:, 1] - HEAD[1], [-2.4, .8], [1.0, .75]))
    made.beards(head & (at[:, 2] < -.72) & (at[:, 2] > -1.12) & (np.abs(p[:, 0]) > 1.05) & (at[:, 1] < .6), .20, lambda q: np.full(len(q), 1.7))
    made.beards((arms > .5) & (down < -.05) & (p[:, 2] > 11), .70, lambda q: np.interp(q[:, 2], [11, 21], [.8, 2.3]))
    arch = (parts["trunk"] + parts["body"] > .5) & (down < -.10) & (p[:, 2] > 7.2) & (p[:, 2] < 13) & (np.abs(p[:, 0]) < 2.3)
    made.beards(arch, .34, lambda q: np.interp(np.abs(q[:, 0]), [0, .5, 1.5], [.35, .8, 2.3]))  # longer towards its legs, so that nothing hangs in the middle
    made.beards(head & (at[:, 2] > 2.1) & (down < -.35), .42, lambda q: np.interp(np.abs(q[:, 0]), [1, 5], [.7, 1.9]))
    made.beards((parts["body"] > .4) & (p[:, 2] > 20.6) & (down < .10) & (np.abs(p[:, 0]) > 1.7), .62, lambda q: np.full(len(q), 2.2), .8)
    return made.done()


def eyeball():
    """An eye with depth: a white, a bowl for its iris and a hole for its pupil. It looks along its own y."""
    round_ = np.radians(np.linspace(180, 37, 24))
    outline = np.concatenate([np.stack([np.sin(round_), np.cos(round_)], -1), [(.585, .74), (.50, .67), (.38, .61), (.275, .575), (.25, .54), (.235, .30), (0, .22)]]) * BALL
    made = lathe(outline, 48)
    points = made.points[:, [0, 2, 1]] * [1, 1, -1]  # what stood upright now looks ahead
    return Shape(points, made.faces, dict(ball=points.copy()))


def cornea():
    """The clear dome over its iris."""
    a = np.radians(np.linspace(64, 0, 10))
    made = lathe(np.stack([.70 * np.sin(a), .50 + .56 * np.cos(a)], -1) * BALL, 48)
    return Shape(made.points[:, [0, 2, 1]] * [1, 1, -1], made.faces[:1])  # without a floor


def lid():
    """A shell that slides over an eye, shut as it is made. Its edge is an arch, so that no corner of it stands in the open eye. It lies in the eye's own directions: x along the eye, y out
    of it and z up."""
    side, down = np.radians(np.linspace(-74, 74, 29)), np.linspace(0, 1, 15)[:, None]
    a, low = np.broadcast_to(side, (15, 29)), np.radians(-41) * np.sqrt(np.clip(1 - (side / np.radians(75)) ** 2, 0, 1))
    e = low + (np.radians(48) - low) * down
    far = BALL + .042 + .012 * np.cos(e * 34) + .022 * np.exp(-(((e - low) / .10) ** 2))
    points = np.stack([far * np.cos(e) * np.sin(a), far * np.cos(e) * np.cos(a), far * np.sin(e)], -1).reshape(-1, 3)
    return Shape(points, grid(29, 15)[:, ::-1], dict(rest=points + EYE, wood=points * [1, 1, 3], furrow=np.full(len(points), .25)))


OPEN, DROWSY = math.radians(78), .55  # how far a lid is turned up when it's out of sight, and when it's half shut


class OldOne(Piece):
    def stand(self):
        """Every movement begins with this, so it happens once however many there are."""
        if "stand" not in self.did:
            self.did.add("stand")
            air = (1 - np.cos(self.cycles(self.place.times(7.5)))) / 2  # a slow breath fills its belly first and then lifts its shoulders
            late = (1 - np.cos(self.cycles(self.place.times(7.5)) - .7)) / 2
            self.add("belly", "scale", 0, .16 * air)
            self.turn("breath", -.024 * late)
            self.shift("breath", .15 * late, 2)
            slow = self.cycles(1)
            self.turn("head", .015 * np.sin(slow + 1), 2)
            self.add("left hand", "goes", 1, .10 * np.sin(slow))
            shut = through(self.share, (0, 0), (.080, 0), (.092, 1), (.100, 1), (.125, 0), (.90, 0), (.912, 1), (.925, 1), (.955, 0))
            for side in HANDS:
                self.turn(f"{side} lid", DROWSY * (1 - shut))
                self.turn(f"{side} eye", -.03)
        return self.play()

    def bow(self, start=0.0, seconds=30.0, glow=1.0, sees=None):
        self.stand()
        now, when = self.since(start, seconds)
        now = now * 30 / seconds  # it's told as if it took half a minute
        act = lambda joint, axis, *keys: self.turn(joint, through(now, *keys), axis)
        follow = through(now, (8.6, 0), (9.6, 1), (22.0, 1), (24.0, 0))
        self.add("eyes", "follow", 0, follow)
        spot = x, y, z = (0, -46.0, 1.0) if sees is None else self.own(sees)
        for axis, far in enumerate(spot):
            self.add("eyes", "see", axis, follow * far)
        # Its eyes can't reach far by themselves: its neck and its head turn to a spot that's further aside or nearer than the usual one.
        aside, down = np.clip(math.atan2(x, -y), -.6, .6), np.clip(math.atan2(21.5 - z, math.hypot(x, y) - 6.5) - .48, -.3, .4)
        for joint, share, late in ("neck", .4, 0), ("head", .6, .5):
            for axis, far in (0, down * share), (2, aside * share):
                act(joint, axis, (7.5 + late, 0), (12.0 + late, far), (21.0 + late, far), (26.5 + late, 0))
        # It leans on its knee and lets all of its weight follow, from its hips up to its neck, but it keeps its face up to see.
        for joint, much, late in ("waist", .17, 0), ("chest", .25, .5), ("neck", .03, 1.0), ("head", -.07, 1.5):
            act(joint, 0, (2.6 + late, 0), (10.5 + late, much), (21.0 + late, much * .97), (27.6 + late, 0))
        act("waist", 1, (2.0, 0), (9.0, -.075), (21.5, -.070), (27.5, 0))
        act("chest", 1, (3.0, 0), (10.5, -.05), (21.5, -.05), (27.5, 0))
        act("chest", 2, (4.0, 0), (12.0, .13), (21.0, .12), (27.0, 0))
        act("neck", 1, (9.5, 0), (13.5, .14), (20.5, .13), (25, 0))
        act("head", 1, (10.0, 0), (14.0, .22), (17.2, .22), (19.5, .17), (21.5, .15), (25.5, 0))
        act("head", 2, (9.0, 0), (12.5, -.20), (16.0, -.09), (20.5, -.08), (25.0, 0))
        # Its left hand reaches out low and shows its open palm, as somebody does who means no harm.
        for axis, far in enumerate((2.7, -1.6, .5)):
            self.add("left hand", "goes", axis, through(now, (5.5, 0), (13.0, far), (20.5, far * .96), (27.2, 0)))
        for axis, far in enumerate((-.62, 0, 1.15)):
            self.add("left hand", "turns", axis, through(now, (6.5, 0), (13.6, far), (20.5, far * .97), (26.6, 0)))
        for side, hand in ("left", 1), ("right", -1):
            wide = OPEN - DROWSY  # its lids are half shut until it has something to look at
            act(f"{side} lid", 0, (7.0, 0), (11.0, wide), (16.0, wide), (16.35, -DROWSY), (16.55, -DROWSY), (17.1, wide), (21.5, wide * .9), (25.0, 0))
            act(f"{side} eye", 2, (13.2, 0), (13.4, .07), (14.6, .07), (14.8, -.05), (15.9, -.05), (16.1, 0))  # it goes over all of what it sees
            burns = glow * through(now, (8.0, 0), (12.5, 1), (16.0, 1), (16.35, 0), (16.6, 0), (17.3, 1), (21.0, .9), (25.0, 0))
            self.add(f"{side} shine", "color", 0, burns)
            self.add(f"{side} glow", "energy", 0, burns * 3.4 * (self.size * self.place.unit) ** 2)
        for i, aside in enumerate((-.20, -.06, .09, .24)):  # its fingers spread, stir once, one after the other, and close again
            late = .42 * i
            act(f"left finger {i + 1}", 0, (8 + late, 0), (12.6 + late, aside), (21.0 + late, aside), (25.4 + late, 0))
            act(f"left finger {i + 1}", 1, (8 + late, 0), (12.6 + late, -.20), (15.2 + late, -.22), (16.4 + late, .24), (17.8 + late, -.22), (21.4 + late, -.18), (25.4 + late, 0))
            act(f"left finger {i + 1} tip", 1, (8.2 + late, 0), (12.9 + late, -.42), (15.4 + late, -.44), (16.7 + late, .20), (18.1 + late, -.42), (21.6 + late, -.36), (25.6 + late, 0))
        act("left thumb", 0, (8, 0), (12.6, -.30), (21.0, -.28), (25.4, 0))
        self.play()
        return SimpleNamespace(looks=(when(12.5 * seconds / 30), when(21 * seconds / 30)))

    def settle(self):
        """Its arms reach from wherever its shoulders are to where its hands are. The right one stays on its knee, and the left one hangs and goes where it's told. Both eyes turn to the same
        spot, and no lid turns past shut."""
        made, rest = {(f"{side} lid", "rotation_euler", 0): np.maximum(-self.total(f"{side} lid"), 0) for side in HANDS}, self.joints.rest
        told = lambda who, what: np.stack([self.total(who, what, axis) for axis in range(3)], -1)
        crown, face = self.posed("head")
        follow = self.total("eyes", "follow", 0)
        spot = told("eyes", "see") / np.maximum(follow, 1e-6)[:, None]
        for side, hand in ("left", 1), ("right", -1):
            way = np.einsum("nji,nj->ni", face @ socket_frame(hand), spot - crown - face @ (EYE * [hand, 1, 1] - rest["head"]))
            for axis, angle, most in (0, np.arctan2(way[:, 2], np.hypot(way[:, 0], way[:, 1])), .20), (2, np.arctan2(-way[:, 0], way[:, 1]), .64):
                made[f"{side} eye", "rotation_euler", axis] = np.minimum(follow, 1) * np.clip(angle, -most, most)
        by, way = self.posed("breath")
        for side in HANDS:
            shoulder, elbow, wrist = (rest[f"{side} {joint}"] for joint in ("shoulder", "elbow", "wrist"))
            at = by + way @ (shoulder - rest["breath"])
            to, hand = (wrist + at - shoulder + told("left hand", "goes"), turned_by(told("left hand", "turns"))) if side == "left" else (wrist + 0 * at, np.eye(3))
            upper, lower = reach(shoulder, elbow, wrist, at, to)
            back = lambda turn: np.swapaxes(turn, 1, 2)
            for joint, turn in ("shoulder", back(way) @ upper), ("elbow", back(upper) @ lower), ("wrist", back(lower) @ hand):
                made |= {(f"{side} {joint}", "rotation_euler", axis): angle for axis, angle in enumerate(angles_of(turn).T)}
        return made


def skeleton():
    """Its joints: the name of each, where it is and which it hangs on."""
    bones = [("ground", (0, 0, 0), None), ("waist", (0, 1.1, 15.0), "ground"), ("chest", (0, 1.3, 20.0), "waist"), ("breath", (0, 1.2, 21.0), "chest"), ("neck", (0, -.3, 23.7), "breath"), ("head", HEAD + [0, .3, -.2], "neck"),
             ("belly", (.3, -1.2, 17.2), "waist")]
    for side, arm in ARMS.items():
        bones += [(f"{side} shoulder", arm[0, :3], "breath"), (f"{side} elbow", arm[2, :3], f"{side} shoulder"), (f"{side} wrist", arm[5, :3], f"{side} elbow")]
        for name, path, _ in fingers(side):
            bones += [(name, path[1], f"{side} wrist"), (f"{name} tip", path[2], name)]
    return bones


def finish(detail, seed):
    """Everything about it that takes long to work out: its bark and what grows on it, and how much each of their corners goes with each joint."""
    shape, clay, parts = skin(min(.125 / detail**.5, .22), seed + 5)  # cells any larger would lose its fingers
    p, digits = shape.points, [finger for side in HANDS for finger in fingers(side)]
    low, middle, high = joints.chain(p[:, 2], [-20, 14.6, 20.0], .75) * (parts["body"] + parts["trunk"])
    goes = {"ground": low, "waist": middle, "breath": high, "neck": parts["neck"], "head": parts["head"]}
    for side, arm in ARMS.items():
        far, along = sculpt.from_line(p, arm[:, :3])
        for joint, share in zip(("shoulder", "elbow", "wrist"), joints.chain(along, [0, .4, .97], .5)):
            goes[f"{side} {joint}"] = share * parts[f"{side} arm"]
    for one, path, _ in digits:
        _, along = sculpt.from_line(p, path)
        knuckle = 1 / (len(path) - 1)
        palm, goes[one], goes[f"{one} tip"] = joints.chain(along, [-1, knuckle, 2 * knuckle], .7) * parts[one]
        goes[f"{one.split()[0]} wrist"] += palm
    goes = joints.evened(shape, goes, 5)
    (stands, on), (hangs, under) = growth(shape, parts, np.random.default_rng(seed + 12), max(1, detail**-.5))
    twigs = joined(*clay.twigs)
    twigs = twigs.noted(rest=twigs.points, furrow=.5)
    follow = lambda host: {joint: share[host] for joint, share in goes.items()}
    return (shape, goes), (stands, follow(on)), (hangs, follow(under)), twigs


def build(place, name, root, detail, seed):
    piece = OldOne(place, name, root)
    itself, stands, hangs, twigs = kept(place, (name, detail, seed), lambda: finish(detail, seed))
    hang = piece.joints
    for joint, at, on in skeleton():
        hang.add(joint, at, on)
    fills = ("belly", 5.0)
    piece.skin(*itself, wood.bark, swell=fills)
    piece.skin(*stands, wood.green, name="moss", swell=fills)
    piece.skin(*hangs, wood.beard, name="beards", wind=(.10, 5.0), hangs=True, swell=fills)
    piece.thing(twigs, wood.bark, name="twigs", on="head")
    for side, hand in ("left", 1), ("right", -1):
        socket = place.group(f"{side} socket", group=hang["head"], at=tuple(EYE * [hand, 1, 1] - hang.rest["head"]), turn=Matrix(socket_frame(hand).tolist()).to_euler())
        for what, on, shape, paint_ in ("lid", "lid", lid(), wood.bark), ("eye", "eye", eyeball(), gaze), ("cornea", "eye", cornea(), tears):
            if what == on:
                hang.take(f"{side} {on}", place.group(f"{side} {on}", group=socket))
            piece.parts[f"{side} {what}"] = place.thing(shape, paint_, name=f"{name} {side} {what}", group=hang[f"{side} {on}"])
        hang.take(f"{side} shine", piece.parts[f"{side} eye"])
        glow = air.lamp(place, "POINT", 0.0, "#ff8a2a", f"{name} {side} glow", (0, BALL + .30, -.04), group=socket, shadow_soft_size=.08 * piece.size)  # its light on its lids, brow and cheeks
        hang.take(f"{side} glow", glow)
        piece.parts[f"{side} eye"].color = (0, 0, 0, 1)
        hang[f"{side} lid"].rotation_euler.x = DROWSY
    return piece


def gaze(t):
    """An eye like old amber. It shines by as much red as its object's colour has."""
    at = t.note("ball", three=True)
    far, turn = t.length(t.vec(at.x, at.z, 0)) / BALL, t.angle(at.z, at.x)
    spokes = t.noise(t.vec(turn * 4.2, far * 4, 0), .30, detail=5, rough=.7)
    veins = t.step(1 - t.abs(t.noise(at + 3, .11, detail=5, rough=.6) * 2 - 1), .93, .99) * t.step(far, .62, .85)
    iris = t.mix(spokes * t.step(far, .25, .50, .55, 1.0), "#2a1002", "#b86a10")
    iris = t.mix(t.step(far, .50, .60), iris, "#1a0a03")
    white = t.mix(veins, t.mix(t.step(far, .60, .80), "#3a2c22", "#7c6b57"), "#6e2a1a")
    ahead = t.step(at.y / BALL, 0, .15)  # the back of the ball has a middle too
    pupil = t.step(far, .262, .245) * ahead
    tone = t.mix(t.step(far, .60, .58) * ahead, white, iris)
    shine = t.node("ShaderNodeObjectInfo")["Color"].x
    burns = t.step(far, .60, .42) * ahead * (.03 + t.step(spokes, .30, .72) * .34) * t.step(far, .26, .40, 1.6, 1.0)
    lit = t.both(t.surface(tone, .22, Specular_IOR_Level=.3), t.glow((1, .27, .025), burns * shine))
    return t.blend(pupil, lit, t.glow((0, 0, 0), 0.0))  # nothing comes back out of its pupil


def tears(t):
    """Clear, but for what it mirrors."""
    return t.blend(t.node("ShaderNodeFresnel", {"IOR": 1.42})[0], t.clear(), t.surface((1, 1, 1), .015, 1.0))
