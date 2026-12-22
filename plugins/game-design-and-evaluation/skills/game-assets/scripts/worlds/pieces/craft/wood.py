"""Old trees, and whatever is made of them: cords that wind round each other, roots, dead boughs, bark, and the moss, ferns and beards that grow on it.

A part follows a line: rows of x, y, z and its two radii there, first to its left and then to its back.
"""
import math

import numpy as np

from ...nodes import light
from ...shape import AROUND, Shape, frames, grid, joined, smooth, tube, turns
from . import noise, paint, plumage, sculpt
from .moves import ramp
from .sculpt import ball, limb


# -- the wood under the bark -------------------------------------------------------------------------------------------------------------------


def cords(line, many, twist, dice, thick=1.28, wander=0.10, pieces=30, broken=0.0, least=0.0):
    """A part made of cords that wind round each other. twist: how far they wind round it, in radians. thick: more than 1 has them grow into one another. broken: over how much of it,
    from its end, they are torn off, each at another height and to a point. least: how thin they may get, in metres, before the skin would lose them."""
    n = 60
    fine = smooth(line[:, :3], n)
    size = smooth(np.column_stack([line[:, 3:], line[:, 3]]), n)[:, :2]
    ahead = np.gradient(fine, axis=0)
    ahead /= sculpt.long(ahead)[:, None]
    left = int(np.abs(ahead[:, 0]).max() > 0.9)  # x, but y for a part that runs along x
    side = np.eye(3)[left] - ahead * ahead[:, left : left + 1]
    side /= sculpt.long(side)[:, None]
    up = np.cross(ahead, side)
    share, made = np.linspace(0, 1, n), []
    torn = broken * (dice.permutation(many) + dice.random(many)) / many if broken else np.zeros(many)
    for k in range(many):
        turn = (k + dice.uniform(-0.25, 0.25)) / many * AROUND + twist * share + wander * 3 * np.sin(share * dice.uniform(4, 9) + dice.random() * 6)
        own = dice.uniform(0.62, 1.35) * (1 + 0.20 * np.sin(share * dice.uniform(9, 19) + dice.random() * 6))
        out = 1 - 0.55 * math.pi / many * own  # so that its outside lies about where the part's is
        path = fine + side * (np.cos(turn) * size[:, 0] * out)[:, None] + up * (np.sin(turn) * size[:, 1] * out)[:, None]
        thin = size.mean(1) * math.pi / many * thick * own * np.minimum(1, 0.35 + 4 * np.minimum(share, 1 - share))
        last = n - 1
        if broken:
            stop = 1 - torn[k]
            last, thin = max(3, int(stop * (n - 1))), thin * np.clip((stop - share) / (broken * 0.45), 0.10, 1)
        some = np.unique(np.linspace(0, last, pieces // 2).astype(int))
        made.append(limb(path[some], np.maximum(thin[some], least), steps=pieces))
    return made


def burls(clay, line, many, dice, of, turn=(0, AROUND), among=(0.1, 0.9)):
    """Knots that a part has grown round its old wounds. turn, among: which way they face, and how far along it they are."""
    for _ in range(many):
        i = dice.uniform(*among) * (len(line) - 1)
        x, y, z, a, b = (np.interp(i, np.arange(len(line)), column) for column in line.T)
        way = dice.uniform(*turn)
        spot = np.array([x + math.cos(way) * a * 0.86, y + math.sin(way) * b * 0.86, z])
        clay.add(ball(spot, dice.uniform(0.24, 0.52) * (a + b) / 2 * np.array([1, 1, 1.25])), soft=0.30 * (a + b) / 2, of=of)


def crooked(points, dice, by):
    """A path that has been bent by many winters."""
    path = np.asarray(points, float).copy()
    path[1:-1] += dice.normal(0, by, path[1:-1].shape)
    return path


def roots(clay, foot, dice, of, many=9, size=1.0):
    """What a trunk stands on, spread out over the ground and running on under it. foot: the middle of the trunk at the ground."""
    foot = np.asarray(foot, float)
    for i in range(many):
        turn, long_ = (i + dice.uniform(-0.3, 0.3)) / many * AROUND, dice.uniform(2.6, 5.2) * size
        out = np.array([math.cos(turn), math.sin(turn), 0])
        side, bend = np.array([-out[1], out[0], 0]), dice.normal(0, 0.35)
        high, near = dice.uniform(1.5, 2.7) * size, 1.22 * size
        path = [foot + out * 0.72 * size + [0, 0, high + 1.3 * size], foot + out * near + [0, 0, high * 0.62], foot + out * (near + long_ * 0.25) + side * bend * 0.3 + [0, 0, 0.42 * size],
                foot + out * (near + long_ * 0.55) + side * bend * long_ * 0.4 + [0, 0, 0.20 * size], foot + out * (near + long_ * 0.8) + side * bend * long_ * 0.65 + [0, 0, 0.02],
                foot + out * (near + long_) + side * bend * long_ * 0.8 + [0, 0, -0.55 * size]]
        wide = dice.uniform(0.32, 0.56) * size
        clay.add(limb(path, wide * np.array([1.0, 1.05, 0.80, 0.58, 0.42, 0.22]), steps=16), soft=0.30 * size, of=of)
        if dice.random() < 0.75:
            fork = path[2] * 0.5 + path[3] * 0.5
            way = (out * dice.uniform(0.8, 1.5) + side * dice.choice([-1, 1]) * dice.uniform(0.8, 1.5)) * size
            clay.add(limb([fork, fork + way * 0.5 + [0, 0, -0.02], fork + way * 1.1 + [0, 0, -0.5 * size]], wide * np.array([0.52, 0.38, 0.18]), steps=8), soft=0.18 * size, of=of)


def bare(twigs, coarse=1.0):
    """Twigs with what bark() needs to know. Those too short to be seen from where something so coarse is looked at are left out."""
    return [one.made_of(0).noted(rest=one.points, furrow=0.4, dead=1.0) for one in twigs if np.ptp(one.points, 0).max() > 0.5 * (coarse - 1)]


def bough(clay, twigs, start, way, long_, wide, dice, of, level=1, last=4, lifts=0.07):
    """A bare branch, crooked all the way out. Its first length is laid on the clay, or put in a list if it's given one instead, and what branches off it goes to the list `twigs`. last:
    how often it branches. lifts: how much it reaches up, less than 0 for one that droops. Gives back the line of its first length, for runs()."""
    steps, path, way = 6, [np.asarray(start, float)], np.asarray(way, float) / np.linalg.norm(way)
    for _ in range(steps):
        way = way + dice.normal(0, 0.17, 3) + [0, 0, lifts]
        way /= np.linalg.norm(way)
        path.append(path[-1] + way * long_ / steps)
    path = np.array(path)
    thin = wide * np.linspace(1, 0.30, steps + 1) ** 0.9
    if level < 2 and not isinstance(clay, list):
        clay.add(limb(path, np.maximum(thin, 0.045), steps=12), soft=min(0.10, wide), of=of)
    else:
        rings, sides = 24 if level < 2 else 12, 5 if level < 3 else 3
        size = np.maximum(np.interp(np.linspace(0, 1, rings), np.linspace(0, 1, steps + 1), thin), 0.010)
        made = tube(smooth(path, rings), size, sides)
        turn, size = made.notes["round"] * AROUND, np.repeat(size, sides)
        made.notes = dict(wood=np.stack([np.cos(turn) * size, np.sin(turn) * size, made.notes["along"]], -1) + path[0].sum())
        (clay if level < 2 else twigs).append(made)
    if level < last:
        for _ in range((3, 4, 3)[level - 1]):
            i = int(dice.integers(2, steps + 1))
            bough(clay, twigs, path[i], way + dice.normal(0, 0.62, 3), long_ * dice.uniform(0.42, 0.70), thin[i] * 0.72, dice, of, level + 1, last, lifts)
    return np.column_stack([path, thin, thin])


# -- its bark ------------------------------------------------------------------------------------------------------------------------------------


def runs(points, lines):
    """Where each point is on the wood it's part of: off its middle to one side and to the other, and along it, which is the way its bark runs. With that, how thick the wood is there."""
    best, spot, thick = np.full(len(points), np.inf), np.zeros((len(points), 3), np.float32), np.ones(len(points), np.float32)
    for i, line in enumerate(lines):
        path = smooth(line[:, :3], 36)
        size = np.interp(np.linspace(0, 1, 36), np.linspace(0, 1, len(line)), line[:, 3:].mean(1))
        room = 2 * size.max() + 1  # what's farther off isn't part of it
        near = np.flatnonzero(np.all((points > path.min(0) - room) & (points < path.max(0) + room), 1))
        far, share = sculpt.from_line(points[near], path)
        at = np.minimum((share * 35).round().astype(int), 35)
        far = far - size[at]  # how far off its bark, or a thick limb would claim what belongs to a thin one beside it
        nearer = far < best[near]
        near, at, far = near[nearer], at[nearer], far[nearer]
        ahead, side, up = frames(path)
        off = points[near] - path[at]
        along = np.concatenate([[0], np.cumsum(sculpt.long(np.diff(path, axis=0)))])[at] + np.einsum("ij,ij->i", off, ahead[at])
        spot[near] = np.stack([np.einsum("ij,ij->i", off, side[at]), np.einsum("ij,ij->i", off, up[at]), along], -1) + i * 31.7
        thick[near], best[near] = size[at], far
    return spot, thick


def warped(points):
    """How far the bark strays from its course, in metres."""
    return np.stack([noise.clouds(points + shift, 1.6, 2) for shift in (0, 40, 80)], -1) * 0.28


def furrows(spot, fine=1.0):
    """Old bark along the wood: 0 at the bottom of a furrow, up to 1 on the ridges between them. fine: how much there is of the small ones, less where a skin is too coarse for them."""
    small = noise.ridges(spot * [1, 1, 0.30], 0.21, 2, 0.5, 7)
    return noise.ridges(spot * [1, 1, 0.17], 0.62, 3, 0.55) * 0.75 + (small * fine + 0.72 * (1 - fine)) * 0.25


def barked(shape, lines, likes, dead=0.0, fine=1.0, most=0.24, cushion=0.06):
    """A skin with bark on it and moss where it's damp, and what bark() needs to know. likes(points, facing): how much better moss likes some places. dead: how far each corner has
    lost its bark, from 0 to 1. fine: as for furrows(). cushion: how thick the moss is, in metres."""
    p, facing = shape.points, sculpt.normals(shape)
    spot, thick = runs(p, lines)
    high = furrows(spot + warped(p), fine) * (1 - dead) + (0.72 + 0.10 * noise.ridges(spot * [1, 1, 0.10], 0.14, 2, 0.5, 11)) * dead
    moss = ramp(damp(p, facing) + likes(p, facing), 0.40, 0.68)
    rise = (high - 0.72) * np.minimum(most, most * thick) * (1 - 0.65 * moss) + noise.clouds(p, 1.1, 3) * 0.05 * np.minimum(thick, 1)
    shape = sculpt.raised(shape, rise + moss * cushion * (0.3 + 1.0 * noise.ridges(p, 0.42, 2, 0.5, 31)))
    shape.notes = dict(rest=p.copy(), wood=spot, furrow=((1 - high) * (1 - 0.7 * moss)).astype(np.float32), moss=moss.astype(np.float32), dead=np.broadcast_to(np.asarray(dead, np.float32), len(p)).copy())
    return shape


def damp(points, facing):
    """How much moss would like it there: more where it's level, and in patches."""
    return facing[:, 2] * 0.9 + noise.clouds(points, 1.9, 4, 0.6, 21) * 0.62 + noise.clouds(points, 0.35, 2, 0.5, 5) * 0.16


# -- what grows on it -----------------------------------------------------------------------------------------------------------------------------


def tuft(dice, blades=10):
    """A cushion of moss, a metre across here."""
    turn, lean, high = dice.random(blades) * AROUND, dice.uniform(0.1, 1.25, blades), dice.uniform(0.45, 0.95, blades)
    out = np.stack([np.cos(turn), np.sin(turn), 0 * turn], -1)
    side = np.stack([-np.sin(turn), np.cos(turn), 0 * turn], -1)
    t = np.array([0, 0.55, 1.0])
    middle = out[:, None] * (np.sin(lean)[:, None] * t * 0.75 + t * t * 0.16)[..., None] + np.array([0, 0, 1.0]) * ((np.cos(lean) * high)[:, None] * t + 0.1 * np.sin(math.pi * t))[..., None]
    half = side[:, None] * (0.095 * np.array([0.8, 1.0, 0.12]))[None, :, None]
    points = np.stack([middle - half, middle + half], 2).reshape(-1, 3)
    rows = np.array([[0, 1, 3, 2], [2, 3, 5, 4]])
    return Shape(points, (rows[None] + np.arange(blades)[:, None, None] * 6).reshape(-1, 4), dict(tip=np.tile(np.repeat(t, 2), blades)))


def sprig(dice, needles=14):
    """The same for where people stand beside it: needles that spread from one spot."""
    turn, lean, long_ = dice.random(needles) * AROUND, dice.uniform(0.15, 1.35, needles), dice.uniform(0.35, 0.60, needles)
    side = np.stack([-np.sin(turn), np.cos(turn), 0 * turn], -1) * 0.035
    tips = np.stack([np.cos(turn) * np.sin(lean), np.sin(turn) * np.sin(lean), np.cos(lean)], -1) * long_[:, None]
    return Shape(np.stack([-side, side, tips], 1).reshape(-1, 3), np.arange(needles * 3).reshape(-1, 3), dict(tip=np.tile([0, 0, 1.0], needles)))


def fern(dice, fronds=9, pairs=9):
    """A fern, a metre across here."""
    made = []
    for i in range(fronds):
        t = np.linspace(0, 1, pairs + 2)
        bend = 1.15 - t * dice.uniform(1.5, 2.1)
        path = np.stack([np.concatenate([[0], np.cumsum(np.cos(bend[:-1]))]), 0 * t, np.concatenate([[0], np.cumsum(np.sin(bend[:-1]))])], -1) * dice.uniform(0.45, 0.62) / (pairs + 1)
        parts = [plumage.ribbon(path, 0.022 * (1 - t * 0.8), t)]
        for j in range(1, pairs + 1):
            size = 0.20 * math.sin(math.pi * min(0.12 + t[j] * 0.9, 1)) ** 0.8
            wide = np.array([0.045 * math.cos(bend[j]), 0, 0.045 * math.sin(bend[j])])
            for side in (-1, 1):
                corners = np.array([path[j] - wide * 0.5, path[j] + np.array([size * 0.35, side * size, -size * 0.18]), path[j] + wide * 0.5])
                parts.append(Shape(corners, np.array([[0, 1, 2]] if side > 0 else [[2, 1, 0]]), dict(tip=[t[j], 1.0, t[j]], edge=[0, 1.0, 0])))
        made.append(joined(*parts).moved(turn=turns((i + dice.uniform(-0.3, 0.3)) / fronds * AROUND)))
    return joined(*made)


class Growth:
    """What's put on a skin, gathered in two shapes: one that stands on it and one that hangs from it. With each, the corner of the skin that each of its corners grows from.
    coarse: how much larger and fewer everything is, for a tree that's seen from afar."""

    def __init__(self, shape, dice, coarse=1.0):
        self.shape, self.dice, self.coarse, self.facing = shape, dice, coarse, sculpt.normals(shape)
        self.stands, self.hangs, self.shelves = [], [], []
        self.strand = [plumage.lock(dice, wide * coarse**0.5, max(3, round(7 / coarse)), thin * coarse, 5 if coarse < 2 else 3) for wide, thin in ((0.13, 0.011), (0.09, 0.013), (0.18, 0.010), (0.12, 0.012))]

    def spots(self, where, gap, some=1.0):
        host = plumage.spots(self.shape, gap, self.dice, where)
        return host[self.dice.random(len(host)) < some]

    def moss(self, where, gap=0.19, close=False):
        """close: for where people stand beside it, half as large and more than twice as dense."""
        dice, host = self.dice, self.spots(where, gap * (0.4 if close else self.coarse))
        if not len(host):
            return
        lean = plumage.lying(self.facing[host], np.tile([1.0, 0.2, 0], (len(host), 1)) + dice.normal(0, 1, (len(host), 3)), 0)
        green = np.array([light(one) for one in ("#33450f", "#4a5f17", "#24330c", "#69781f")])[dice.integers(0, 4, len(host))]
        size = dice.uniform(0.13, 0.28, len(host)) * (0.45 if close else self.coarse)
        self.stands.append(plumage.laid([sprig(dice) if close else tuft(dice) for _ in range(4)], dice, self.shape.points[host] - self.facing[host] * 0.02, lean, size, green, host))

    def ferns(self, where, gap=0.95, some=0.6, size=(0.8, 1.7)):
        dice, host = self.dice, self.spots(where, gap, some)
        if not len(host):
            return
        upright = plumage.lying(self.facing[host] * 0.5 + [0, 0, 0.5], dice.normal(0, 1, (len(host), 3)), 0)
        green = np.tile(light("#4d6626"), (len(host), 1)) * dice.uniform(0.7, 1.2, (len(host), 1))
        self.stands.append(plumage.laid([fern(dice) for _ in range(3)], dice, self.shape.points[host], upright, dice.uniform(*size, len(host)), green, host))

    def beards(self, where, gap, long_, some=1.0):
        """Lichen that hangs straight down. long_(points): how long it is where it grows."""
        dice, host = self.dice, self.spots(where, gap * self.coarse**0.5, some)
        if not len(host):
            return
        size = long_(self.shape.points[host]) * dice.uniform(0.35, 1.0, len(host)) ** 0.8 * 1.25
        turn = plumage.lying(np.column_stack([dice.normal(0, 1, (len(host), 2)), np.zeros(len(host))]), np.tile([0, 0, -1.0], (len(host), 1)), 0)
        grey = np.array(light("#858c72")) * dice.uniform(0.55, 1.15, (len(host), 1))
        made, from_ = plumage.laid(self.strand, dice, self.shape.points[host], turn, size, grey, host)
        self.hangs.append((made.noted(root=self.shape.points[from_], hang=np.clip(made.notes["tip"] * 2.5, 0, 1)), from_))

    def brackets(self, spots, way):
        """Fungi like shelves, one above the other. spots: where each stands on the wood. way: which way each sticks out, level."""
        dice, sides = self.dice, 15
        far, high = np.array([(0.02, 0.62), (0.40, 0.52), (0.72, 0.34), (0.92, 0.14), (1.0, 0.0), (0.93, -0.09), (0.50, -0.26), (0.02, -0.40)]).T
        for spot, out in zip(spots, way):
            size, a = 0.07 + 0.34 * dice.random() ** 1.7, np.radians(np.linspace(-100, 100, sides))
            rim = size * (1 + 0.09 * np.sin(a * 3 + dice.random() * 6) + 0.05 * np.sin(a * 7 + dice.random() * 6)) * dice.uniform(0.75, 1.1)
            points = np.stack([np.outer(far, rim * np.sin(a)), np.outer(far, rim * np.cos(a)) - 0.30 * size, np.repeat(high[:, None] * size, sides, 1)], -1).reshape(-1, 3)
            turn = turns(math.atan2(-out[0], out[1]), dice.normal(0, 0.10), dice.normal(0, 0.10))[0]
            self.shelves.append(Shape(points, grid(sides, len(far)), dict(edge=np.repeat([0, 0.40, 0.72, 0.92, 1, 1, 1, 1], sides), which=np.full(len(points), dice.random()))).moved(spot, turn))

    def done(self):
        """What stands on the skin and what hangs from it, each with the corner of the skin that each of its own grows from, for a skin that bends."""
        return [(joined(*(one for one, _ in some)), np.concatenate([host for _, host in some])) for some in (self.stands, self.hangs)]

    def whole(self):
        """All of it for a skin that keeps still, to be joined with that. It's painted with GROWN."""
        told = "tip", "edge", "which", "dye"
        some = [one for one, _ in self.stands], [one for one, _ in self.hangs], self.shelves
        return [Shape(one.points, one.faces, {note: one.notes[note] for note in told if note in one.notes}).made_of(i + 1) for i, kind in enumerate(some) for one in kind]


# -- what it's painted with -------------------------------------------------------------------------------------------------------------------------


def bark(t):
    """Old bark, darker in its furrows, with grey lichen where it's dry and moss where it's wet. Where it's dead the bark is gone, and the wood is as pale as bone."""
    rest, wood, furrow, moss = t.note("rest", three=True), t.note("wood", three=True), t.note("furrow"), t.note("moss")
    fine = 1 - t.abs(t.noise(wood * (1, 1, 0.16), 0.16, detail=5, rough=0.66) * 2 - 1)
    crumbs, cloud = t.noise(rest, 0.05, detail=5, rough=0.7), t.noise(rest, 1.9, detail=5, rough=0.6)
    crack, plate = t.step(fine, 0.70, 0.96), t.noise(wood * (1, 1, 0.22), 0.45, detail=3)  # no two plates of it are of one colour
    tone = t.mix(cloud * 0.6 + plate * 0.4, "#3a2f26", "#857564")
    tone = t.mix(crumbs * t.step(plate, 0.42, 0.66, 0.10, 0.60), tone, "#a19280")
    tone = t.mix(t.max(crack * 0.75, t.step(furrow, 0.30, 0.80) * t.mix(t.noise(rest, 3.1, detail=2), 0.45, 1.0)), tone, "#120d0a")
    pale = t.step(t.noise(rest + 9, 0.55, detail=6, rough=0.68), 0.58, 0.66) * (1 - moss) * (1 - t.step(furrow, 0.3, 0.6))
    tone = t.mix(pale * 0.55, tone, "#9aa191")
    split = t.step(1 - t.abs(t.noise(wood * (1, 1, 0.05), 0.07, detail=4, rough=0.6) * 2 - 1), 0.80, 0.97)
    bare = t.step(t.note("dead") + (cloud - 0.5) * 0.5, 0.35, 0.60)
    tone = t.mix(bare, tone, t.mix(split * 0.65, t.mix(fine * 0.6 + crumbs * 0.4, "#5a5249", "#928a7c"), "#241d18"))
    grown, rosette = t.step(moss + (crumbs - 0.5) * 0.7, 0.35, 0.62), t.step(t.cells(rest, 0.021), 0.85, 0.20)  # moss is made of these, and it's dark between them
    tone = t.mix(grown, tone, t.mix(rosette * (0.25 + crumbs * 0.75), "#162009", t.mix(t.step(cloud, 0.35, 0.65), "#3c5214", "#66761f")))
    height = t.mix(bare, (1 - crack) * 0.030 + crumbs * 0.012, (1 - split) * 0.010 + fine * 0.002) * (1 - grown) + grown * (rosette * 0.009 + crumbs * 0.035)
    return paint.surface(t, tone, t.mix(grown, 0.78, 0.95), height=height, Specular_IOR_Level=t.mix(grown, 0.35, 0.10), Sheen_Weight=grown * 0.35)


def green(t):
    """Moss and ferns, dark at the foot, with the light coming through."""
    tip, dye = t.note("tip"), t.note("dye", three=True)
    return t.leaf(t.mix(tip, dye * 0.35, dye * 1.35), dye * 2.0, share=0.35, rough=0.85, Specular_IOR_Level=0.2)


def shelf(t):
    """Fungi like shelves: rings of brown, a pale rim, and the colour of old paper underneath."""
    ring, grain = t.note("edge"), t.noise(t.own, 0.05, detail=5, rough=0.65)
    waves = t.sin(ring * 24 + t.note("which") * 6 + grain * 3) * 0.5 + 0.5
    tone = t.mix(waves * 0.65 + grain * 0.35, "#1f1712", "#6b5138")
    tone = t.mix(t.step(ring, 0.86, 0.99), tone, t.mix(grain, "#6f5c40", "#b39c74"))
    return paint.surface(t, tone, 0.9, height=waves * 0.006 + grain * 0.010, Specular_IOR_Level=0.2)


def beard(t):
    dye = t.note("dye", three=True)
    tone = t.mix(t.note("which") * 0.5, dye, dye * (0.75, 0.85, 0.55)) * (1.05 - t.note("tip") * 0.25)
    return t.leaf(tone, tone * 1.6, share=0.40, rough=0.9, Specular_IOR_Level=0.15)


GROWN = bark, green, beard, shelf  # wood with all that grows on it, as one object
