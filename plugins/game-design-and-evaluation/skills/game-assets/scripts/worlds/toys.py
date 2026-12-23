"""Plush toys, sewn out of numbers: the animals of every fair, and a few old acquaintances from the other places.

    from worlds import toys
    toys.ANIMALS, toys.FRIENDS          every one there is
    toy = toys.sewn("bear", dice)       one of them, about 0.45 m tall, with its middle at 0, 0, 0 and its front toward y minus
    toy.shape, toy.balls                what it looks like, fluffy all over, and a few balls that fill it, for a heap to lie on

Its faces have four materials: 0 the plush with its hairs, 1 beads of glass, which are its eyes, 2 the thread it's embroidered with and 3 satin and felt. Its corners are noted with 'dye',
the colour of the cloth, and with 'nap', which way the cloth under them faces, so that a hair is lit like what it grows from. Nothing here opens Blender.
"""
import math
from typing import NamedTuple

import numpy as np

from .nodes import light
from .pieces.craft.sculpt import Clay, ball, both, limb, normals
from .shape import AROUND, Shape, ball as bead, grid, joined, smooth, tube, turns

GRAIN = .017  # how fine they are sewn


class Toy:
    """A toy while it's being sewn. Each stuffed part has a colour of its own, and where two of them meet there's a seam."""

    def __init__(self, tone):
        self.clay, self.tones, self.on = Clay(), {"first": tone}, []

    def stuff(self, *strokes, tone=None, soft=.03):
        """Adds stuffed parts. tone: the colour of their cloth, if it's another than the first."""
        name = tone or "first"
        self.tones.setdefault(name, tone)
        self.clay.add(*strokes, soft=soft, of=name)
        return self

    def on_front(self, x, z, from_=-2.0):
        """Where a needle that comes straight from the front meets the cloth."""
        start = np.column_stack([np.atleast_1d(np.asarray(x, float)), np.full(np.size(x), from_), np.atleast_1d(np.asarray(z, float))])
        return self.clay.struck(start.astype(np.float32), (0, 1, 0), 4.0)

    def eyes(self, x, z, size, tone="#0a0705", white=True):
        """Two beads. white: a stitch of light in each, so that it looks at somebody."""
        for one in self.on_front([x, -x], [z, z]):
            self.on.append(bead(size, 20, 10).moved(one + [0, -.25 * size, 0]).made_of(1).noted(dye=np.tile(light(tone), (len(bead(size, 20, 10).points), 1))))
            if white:
                spot = bead(size * .30, 8, 4)
                self.on.append(spot.moved(one + np.array([.35, -1.12, .42]) * size).made_of(2).noted(dye=np.tile(light("#ffffff"), (len(spot.points), 1))))
        return self

    def stitched(self, x, z, tone="#1a100c", thick=.011):
        """Embroiders a line through spots as they're seen from the front."""
        at = self.on_front(x, z)
        line = tube(at + [0, -.3 * thick, 0], thick, 8)
        self.on.append(line.made_of(2).noted(dye=np.tile(light(tone), (len(line.points), 1))))
        return self

    def smile(self, z, wide=.07, deep=.03, y=0.0, **more):
        a = np.linspace(-1, 1, 9)
        return self.stitched(a * wide + y, z - deep * (1 - a**2), **more)

    def sewn(self, grain):
        shape = self.clay.skin(grain)
        names = list(self.tones)
        shares = self.clay.shares(shape.points, names, .004)
        dye = shares.T @ np.array([light(self.tones[name]) for name in names])
        most = np.sort(shares, 0)
        between = (most[-1] - (most[-2] if len(names) > 1 else 0)) * .03  # 0 where two cloths meet
        seam = np.minimum(between, np.abs(shape.points[:, 0]) + .3 * (shape.points[:, 1] < 0))  # and one runs down its back
        return joined(shape.noted(dye=dye, seam=seam), *self.on)


def bunny():
    toy = Toy("#e8c9c2").stuff(ball((0, .01, .25), (.20, .17, .25)), ball((0, -.03, .63), (.205, .18, .175)), soft=.05)
    toy.stuff(*both(limb([(.07, 0, .76), (.115, .02, .97), (.10, -.03, 1.16)], [(.050, .028), (.068, .032), (.034, .022)], side=(1, 0, 0))), *both(limb([(.15, -.01, .42), (.25, -.08, .31), (.27, -.15, .22)], [.055, .060, .062])))
    toy.stuff(*both(ball((.115, -.17, .075), (.080, .125, .075))), ball((0, .20, .14), .075), soft=.02)
    toy.stuff(ball((0, -.105, .24), (.145, .115, .19)), ball((0, -.165, .585), (.095, .065, .062)), tone="#f6ece4", soft=.015)
    toy.stuff(*both(limb([(.085, -.028, .80), (.115, -.012, .97), (.102, -.052, 1.09)], [(.026, .012), (.040, .014), (.018, .012)], side=(1, 0, 0))), tone="#d58f92", soft=.008)
    toy.stuff(*both(ball((.075, -.175, .445), (.075, .035, .050), turns(roll=.35)[0])), ball((0, -.185, .445), (.030, .034, .032)), tone="#a8231f", soft=.006)
    toy.stitched([-.022, 0, .022, 0, -.022], [.618, .604, .618, .624, .618], "#b04a55", .010).smile(.578, .04, .022)
    return toy.eyes(.088, .655, .026)


def whale():
    toy = Toy("#2f6f94").stuff(ball((0, -.03, .33), (.33, .42, .30)), limb([(0, .26, .36), (0, .50, .44), (0, .60, .62)], [.20, .10, .055]), soft=.08)
    toy.stuff(*both(ball((.14, .63, .70), (.17, .085, .034), turns(.5, .5, -.35)[0])), *both(ball((.34, -.02, .15), (.17, .10, .040), turns(.35, 0, .45)[0])), soft=.03)
    toy.stuff(ball((0, -.09, .205), (.305, .385, .205)), tone="#efe6d2", soft=.012)
    toy.stuff(ball((0, -.02, .64), (.040, .040, .022)), tone="#1c4660", soft=.012)
    for x in np.linspace(-.16, .16, 5):
        toy.stitched([x, x * 1.05, x * 1.05], [.245 - abs(x) * .10, .14, .05], "#c9b99a", .006)
    a = np.linspace(-1, 1, 11)
    return toy.stitched(a * .20, .315 - .045 * (1 - a**2) + .02 * a**4, "#17384c").eyes(.225, .385, .030)


def heron():
    toy = Toy("#7d93a6").stuff(ball((0, .06, .40), (.165, .25, .165)), ball((0, .30, .36), (.07, .10, .05)), soft=.05)
    toy.stuff(limb([(0, -.10, .43), (0, -.20, .58), (0, -.10, .72), (0, -.13, .85)], [.095, .068, .058, .070]), ball((0, -.15, .88), (.088, .11, .080)), ball((0, -.10, .36), (.12, .13, .13)), tone="#ece8dc", soft=.03)
    toy.stuff(*both(limb([(.045, -.20, .935), (.062, -.09, .945), (.03, .10, .935)], [.018, .030, .010])), *both(ball((.150, .10, .42), (.030, .17, .09))), tone="#25303c", soft=.008)
    toy.stuff(limb([(0, -.235, .87), (0, -.40, .855), (0, -.52, .845)], [.046, .030, .012]), *both(limb([(.065, .02, .27), (.085, -.10, .10), (.10, -.29, .055)], [.034, .028, .026])), *both(ball((.10, -.32, .05), (.050, .075, .028))),
              tone="#d98a34", soft=.010)
    a = np.arange(5) / 5 * AROUND + AROUND / 4
    toy.stuff(*(limb([(0, -.545, .835), (.085 * math.cos(t), -.545, .835 + .085 * math.sin(t))], [.036, .012]) for t in a), tone="#f2c14a", soft=.012)
    return toy.eyes(.060, .895, .020)


def old_one():
    toy = Toy("#5e7a3a").stuff(ball((0, .03, .30), (.235, .20, .285)), *both(limb([(.17, 0, .46), (.30, -.05, .27), (.30, -.13, .10)], [.075, .070, .075])), *both(ball((.12, -.14, .075), (.095, .13, .080))), soft=.05)
    toy.stuff(ball((0, -.05, .62), (.185, .165, .150)), limb([(0, -.17, .58), (0, -.27, .50)], [.10, .045]), tone="#6b4a30", soft=.03)
    toy.stuff(ball((0, .01, .715), (.175, .150, .070)), ball((0, -.13, .27), (.13, .09, .15)), tone="#86a04e", soft=.012)
    horn = [limb([(.08, 0, .74), (.17, .01, .86), (.16, 0, 1.00)], [.034, .030, .018]), limb([(.165, .01, .86), (.27, 0, .92), (.30, 0, 1.0)], [.024, .020, .014]), limb([(.165, 0, .93), (.09, 0, 1.0)], [.018, .013])]
    toy.stuff(*both(*horn), tone="#c9a878", soft=.010)
    toy.smile(.505, .035, -.012)
    return toy.eyes(.095, .645, .050, "#d9820e", False).eyes(.090, .642, .022, "#0a0705")


def black_hole():
    toy = Toy("#141218").stuff(ball((0, 0, .44), .255), soft=.02)
    tilt = turns(0, .30, .16)[0]
    for far, tone, thick in (.335, "#fbe9c0", .050), (.415, "#f3a13c", .052), (.485, "#c4461d", .044):
        a = np.linspace(0, AROUND, 33)
        ring = np.stack([far * np.cos(a), far * np.sin(a), 0 * a], -1) @ tilt.T + [0, 0, .44]
        toy.stuff(limb(ring, np.tile([thick, .034], (33, 1)), side=tuple(tilt[:, 2]), steps=96), tone=tone, soft=.008)
    a = np.linspace(-1, 1, 9)
    toy.stitched(a * .055, .515 - .026 * (1 - a**2), "#fbe9c0", .010)
    return toy.eyes(.085, .575, .024, "#fbe9c0", False)


def star():
    a = np.arange(5) / 5 * AROUND + AROUND / 4
    toy = Toy("#e9b73c").stuff(ball((0, 0, .47), (.24, .15, .24)), *(limb([(0, 0, .47), (.30 * math.cos(t), 0, .47 + .30 * math.sin(t)), (.50 * math.cos(t), 0, .47 + .50 * math.sin(t))], [.16, .105, .040]) for t in a), soft=.05)
    toy.stuff(*both(ball((.125, -.125, .435), (.038, .020, .026))), tone="#e08a6a", soft=.006)
    b = np.linspace(-1, 1, 7)
    for side in (-1, 1):
        toy.stitched(side * .085 + b * .034, .505 - .020 * (1 - b**2), thick=.011)  # it's asleep
    return toy.smile(.435, .032, .016)


def lighthouse():
    toy = Toy("#efe6d2").stuff(limb([(0, 0, .13), (0, 0, .40), (0, 0, .68)], [.205, .165, .135]), soft=.02)
    toy.stuff(limb([(0, 0, .30), (0, 0, .36)], [.186, .180]), limb([(0, 0, .53), (0, 0, .57)], [.158, .154]), tone="#b5372b", soft=.004)
    toy.stuff(ball((0, 0, .06), (.27, .25, .085)), tone="#7f8b8f", soft=.02)
    toy.stuff(limb([(0, 0, .80), (0, 0, .88)], [.105, .100]), tone="#f6cf62", soft=.010)
    toy.stuff(ball((0, 0, .775), (.170, .170, .032)), limb([(0, 0, .955), (0, 0, 1.03), (0, 0, 1.07)], [.135, .070, .020]), tone="#b5372b", soft=.010)
    return toy.smile(.425, .045, .024).eyes(.065, .470, .021)


def mushroom():
    toy = Toy("#f0e4cd").stuff(limb([(0, 0, .13), (0, 0, .30), (0, 0, .46)], [.165, .145, .130]), *both(ball((.10, -.12, .05), (.065, .085, .050))), soft=.03)
    toy.stuff(ball((0, 0, .58), (.36, .34, .235)), tone="#b32a24", soft=.012)
    for x, z, r in (-.13, .70, .062), (.10, .74, .050), (.23, .60, .055), (-.27, .57, .042), (.02, .61, .036):
        at = toy.on_front(x, z)[0]
        toy.stuff(ball(at, (r, .022, r * .85)), tone="#f7efe0", soft=.004)
    return toy.smile(.225, .04, .022).eyes(.062, .275, .022)


def moon():
    a = np.radians(np.linspace(50, 310, 21))
    way = np.stack([.30 * np.cos(a), 0 * a, .46 + .36 * np.sin(a)], -1)
    toy = Toy("#ecd9a0").stuff(limb(way, .03 + .150 * np.sin(np.linspace(0, math.pi, 21)) ** .8, steps=80), soft=.02)
    toy.stuff(limb([(-.14, 0, .74), (.06, .01, .90), (.27, .01, .80)], [.150, .085, .030]), tone="#3c5a8c", soft=.012)
    toy.stuff(ball((.295, .01, .755), .055), ball((-.17, 0, .70), (.175, .165, .050), turns(0, 0, -.55)[0]), tone="#f4efe2", soft=.010)
    b = np.linspace(-1, 1, 7)
    for x in (-.36, -.23):
        toy.stitched(x + b * .032, .52 - .018 * (1 - b**2))
    return toy.stitched(-.285 + b * .030, .42 - .016 * (1 - b**2))


FRIENDS = {"bunny": bunny, "whale": whale, "heron": heron, "old one": old_one, "black hole": black_hole, "lighthouse": lighthouse, "mushroom": mushroom, "star": star, "moon": moon}

PLUSH, BEAD, THREAD, SATIN = range(4)


class Stuffed:
    """An animal while it's being sewn from stuffed parts, which only have to overlap, since its fluff hides where they meet. Lengths are in metres."""

    def __init__(self):
        self.parts, self.balls, self.bare = [], [], []

    def part(self, shape, tone, made_of=PLUSH, fluff=1.0):
        many = len(shape.points)
        self.parts.append(shape.made_of(made_of).noted(dye=np.tile(light(tone), (many, 1)), nap=normals(shape), fluff=np.full(many, fluff if made_of == PLUSH else 0.0)))
        return self

    def ball(self, at, size, tone, made_of=PLUSH, turn=None, fluff=1.0, taper=0.0, square=1.0, fine=26):
        """taper: how much narrower it is at its top than at its middle. square: less than 1 fills its corners out."""
        size = np.broadcast_to(np.asarray(size, float), 3)
        round_ = bead(1.0, fine, fine * 2 // 3)
        points = np.sign(round_.points) * np.abs(round_.points) ** square
        points = points * np.stack([1 - taper * points[:, 2]] * 2 + [np.ones(len(points))], 1) * size
        if made_of == PLUSH and size.min() > 0.03:
            self.balls.append((np.asarray(at, float), float(np.sort(size)[:2].mean() * 0.95)))
        return self.part(Shape(points if turn is None else points @ turns(*turn)[0].T, round_.faces).moved(at), tone, made_of, fluff)

    def limb(self, path, thick, tone, made_of=PLUSH, flat=1.0, side=(0, -1, 0), fluff=1.0, sides=14, fine=5):
        """An arm, an ear or a ribbon through a few spots, round at both ends. thick: half of how wide it is at each. flat: how thick it is along `side`, as a share of that."""
        path, thick = np.asarray(path, float), np.broadcast_to(np.asarray(thick, float), len(path))
        if made_of == PLUSH and thick.max() > 0.03:
            self.balls += [(at, float(r) * 0.95) for at, r in zip(path[1:], thick[1:])]
        steps = (len(path) - 1) * fine + 1
        way, wide = smooth(path, steps), np.maximum(smooth(np.repeat(thick[:, None], 3, 1), steps)[:, 0], 1e-4)
        along = np.gradient(way, axis=0)
        along /= np.linalg.norm(along, axis=1, keepdims=True)
        cap = np.linspace(0, math.pi / 2, 6)[:-1]
        way = np.concatenate([way[0] - along[0] * (wide[0] * np.cos(cap))[:, None], way, way[-1] + along[-1] * (wide[-1] * np.sin(cap))[:, None]])
        wide, along = np.concatenate([wide[0] * np.maximum(np.sin(cap), 0.03), wide, wide[-1] * np.cos(cap)]), np.concatenate([np.repeat(along[:1], 5, 0), along, np.repeat(along[-1:], 5, 0)])
        up = np.asarray(side, float) - along * (along @ np.asarray(side, float))[:, None]
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        across, turn = np.cross(along, up), np.arange(sides) / sides * AROUND
        points = way[:, None] + wide[:, None, None] * (np.cos(turn)[None, :, None] * across[:, None] + flat * np.sin(turn)[None, :, None] * up[:, None])
        many = len(way)
        faces = [(grid(sides, many, closed=True)[:, ::-1], 0), (np.arange(sides)[None], 0), (np.arange(sides)[None, ::-1] + (many - 1) * sides, 0)]
        return self.part(Shape(points.reshape(-1, 3), faces), tone, made_of, fluff)

    # -- its face, on the front of an oval with that middle and those three radii

    @staticmethod
    def on(at, size, x, z, out=0.0):
        size = np.asarray(size, float)
        spot = np.array([x, -size[1] * math.sqrt(max(1 - (x / size[0]) ** 2 - (z / size[2]) ** 2, 0.02)), z])
        way = spot / size**2
        return np.asarray(at, float) + spot + way / np.linalg.norm(way) * out

    def eyes(self, at, size, x, z, large, white=None):
        for hand in (-1, 1):
            spot = self.on(at, size, hand * x, z, large * 0.25)
            if white:
                self.ball(spot, (large * 1.55, large * 0.7, large * 1.6), white, SATIN, fine=16)
                spot = spot + [-hand * large * 0.2, -large * 0.45, 0]
            self.ball(spot, (large, large * 0.8, large * 1.12), "#0b0808", BEAD, fine=16)
            self.ball(spot + np.array([-0.32, -0.70, 0.45]) * large, large * 0.27, "#ffffff", THREAD, fine=9)
            self.bare.append((spot, large * (2.3 if white else 1.6)))
        return self

    def smile(self, at, size, z, wide, deep, tone="#3a1c20", thick=0.0028, twice=False):
        for middle in (-wide, wide) if twice else (0.0,):
            path = [self.on(at, size, middle + u * wide, z - deep * (1 - u * u), 0.003) for u in np.linspace(-1, 1, 9)]
            self.limb(path, thick, tone, THREAD, sides=6, fine=2)
            self.bare += [(spot, 0.009) for spot in path]
        return self

    def cheeks(self, at, size, x, z, large, tone):
        for hand in (-1, 1):
            spot = self.on(at, size, hand * x, z, -0.004)
            self.ball(spot, (large, large * 0.35, large * 0.8), tone, turn=(math.atan2(spot[0] - at[0], at[1] - spot[1]),), fluff=0.6, fine=14)
        return self

    def tag(self, x, z, tone="#ffffff"):
        out = math.copysign(1, x)
        return self.limb([(x, 0.03, z), (x + out * 0.022, 0.03, z - 0.004), (x + out * 0.04, 0.034, z - 0.012)], 0.013, tone, SATIN, flat=0.12, sides=8, fine=2)

    def sits(self, tone, soles, arm=0.030, leg=0.040):
        """Arms that hang, and legs that it stretches toward us."""
        for hand in (-1, 1):
            self.limb([(hand * 0.075, -0.01, 0.055), (hand * 0.112, -0.038, 0.022), (hand * 0.128, -0.066, -0.010)], [arm * 0.85, arm, arm * 1.08], tone)
            self.limb([(hand * 0.058, -0.02, -0.075), (hand * 0.082, -0.085, -0.088), (hand * 0.090, -0.125, -0.082)], [leg * 0.95, leg, leg * 0.95], tone)
            self.ball((hand * 0.0915, -0.155, -0.078), (leg * 0.72, leg * 0.30, leg * 0.76), soles, fluff=0.5, fine=16)
        return self


def bear(tone, inside, scarf):
    toy = Stuffed().ball((0, 0, 0), (0.104, 0.092, 0.110), tone, taper=0.14).ball((0, -0.034, -0.01), (0.070, 0.068, 0.076), inside)
    head = (0, -0.012, 0.168), (0.112, 0.098, 0.098)
    toy.ball(*head, tone, square=0.95)
    for hand in (-1, 1):
        toy.ball((hand * 0.082, 0, 0.245), (0.040, 0.026, 0.040), tone, fine=20).ball((hand * 0.082, -0.017, 0.244), (0.025, 0.014, 0.025), inside, fluff=0.5, fine=16)
    muzzle = (0, -0.098, 0.146), (0.043, 0.030, 0.033)
    toy.ball(*muzzle, inside, fluff=0.7).ball((0, -0.130, 0.158), (0.016, 0.010, 0.011), "#2a1512", BEAD, fine=16)
    toy.bare.append((np.array((0, -0.128, 0.158)), 0.018))
    toy.eyes(*head, 0.047, 0.016, 0.0135).smile(*muzzle, -0.010, 0.017, 0.008).sits(tone, inside).tag(0.104, -0.03)
    round_ = [(0.088 * math.cos(a), 0.080 * math.sin(a) - 0.004, 0.088) for a in np.linspace(0, AROUND, 15)]
    return toy.limb(round_, 0.016, scarf, SATIN, flat=0.7, side=(0, 0, 1), sides=10, fine=3).limb([(0.035, -0.085, 0.085), (0.045, -0.108, 0.045), (0.047, -0.110, 0.005)], [0.013, 0.018, 0.019], scarf, SATIN, flat=0.3, sides=10)


def cat(tone, inside, marks):
    toy = Stuffed().ball((0, 0, 0), (0.100, 0.090, 0.108), tone, taper=0.16).ball((0, -0.036, -0.01), (0.062, 0.064, 0.074), inside)
    head = (0, -0.012, 0.165), (0.122, 0.098, 0.092)
    toy.ball(*head, tone, square=0.94)
    for hand in (-1, 1):
        toy.limb([(hand * 0.070, 0, 0.222), (hand * 0.086, 0, 0.262), (hand * 0.094, 0, 0.290)], [0.040, 0.026, 0.006], tone, flat=0.45)
        toy.limb([(hand * 0.071, -0.014, 0.226), (hand * 0.085, -0.014, 0.256), (hand * 0.092, -0.009, 0.276)], [0.024, 0.015, 0.004], marks, flat=0.3, fluff=0.5)
        for k in (-1, 1):
            spot = toy.on(*head, hand * 0.080, -0.018 + k * 0.007, 0.002)
            toy.limb([spot, spot + [hand * 0.040, -0.006, k * 0.007]], 0.0017, "#ffffff", THREAD, sides=6, fine=2)
    for x in (-0.028, 0, 0.028):
        toy.limb([toy.on(*head, x, 0.056, -0.001), toy.on(*head, x * 1.05, 0.082, -0.001)], [0.007, 0.004], marks, flat=0.6, sides=8, fluff=0.6)
    muzzle = (0, -0.103, 0.145), (0.034, 0.018, 0.022)
    toy.ball(*muzzle, inside, fluff=0.6).ball((0, -0.121, 0.153), (0.010, 0.007, 0.007), marks, SATIN, fine=12)
    toy.eyes(*head, 0.052, 0.010, 0.0155).smile(*muzzle, -0.004, 0.010, 0.006, twice=True).sits(tone, inside)
    return toy.limb([(0.03, 0.08, -0.07), (0.11, 0.10, -0.05), (0.15, 0.08, 0.02), (0.14, 0.07, 0.08)], [0.022, 0.022, 0.021, 0.018], tone).tag(-0.1, -0.02, "#ffe14d")


def frog(tone, inside):
    toy = Stuffed().ball((0, 0, 0), (0.112, 0.095, 0.100), tone, taper=0.12).ball((0, -0.034, -0.008), (0.080, 0.070, 0.076), inside)
    head = (0, -0.014, 0.148), (0.130, 0.104, 0.084)
    toy.ball(*head, tone, square=0.94)
    for hand in (-1, 1):
        toy.ball((hand * 0.066, -0.022, 0.224), (0.042, 0.040, 0.040), tone, fine=20)
        spot = np.array((hand * 0.064, -0.056, 0.228))
        toy.ball(spot, (0.027, 0.012, 0.028), "#ffffff", SATIN, fine=16).ball(spot + [-hand * 0.003, -0.010, -0.001], (0.0165, 0.007, 0.0185), "#0b0808", BEAD, fine=14)
        toy.ball(spot + [-hand * 0.003 - 0.005, -0.016, 0.006], 0.0045, "#ffffff", THREAD, fine=8)
        toy.bare.append((spot, 0.031))
    return toy.smile(*head, -0.004, 0.066, 0.026, "#1f4a1c", 0.0034).cheeks(*head, 0.092, -0.006, 0.017, "#ff9aa0").sits(tone, inside, leg=0.042).tag(0.11, -0.03)


def chick(tone, feet):
    body = (0, 0, 0.045), (0.132, 0.120, 0.138)
    toy = Stuffed().ball(*body, tone, taper=0.10, square=0.97, fluff=1.3)
    toy.ball(toy.on(*body, 0, 0.020, 0.006), (0.027, 0.026, 0.014), feet, SATIN, fine=18).ball(toy.on(*body, 0, 0.007, 0.004), (0.020, 0.018, 0.010), "#e0701a", SATIN, fine=16)
    toy.eyes(*body, 0.050, 0.042, 0.0165).cheeks(*body, 0.078, 0.012, 0.020, "#ff9d7a")
    for hand in (-1, 1):
        toy.limb([(hand * 0.120, -0.01, 0.065), (hand * 0.158, -0.028, 0.030), (hand * 0.166, -0.034, -0.010)], [0.030, 0.036, 0.020], tone, flat=0.5, side=(hand, 0, 0))
        toy.limb([(hand * 0.045, -0.06, -0.085), (hand * 0.050, -0.105, -0.092)], [0.020, 0.030], feet, SATIN, flat=0.5, side=(0, 0, 1))
    for x, k in (-0.02, -0.4), (0, 0.1), (0.02, 0.5):
        toy.limb([(x * 0.5, 0, 0.176), (x + k * 0.02, -0.004, 0.205), (x + k * 0.055, -0.008, 0.222)], [0.012, 0.011, 0.005], tone, fluff=1.2)
    return toy.tag(0.128, -0.02, "#5bd2ff")


def octopus(tone, spots):
    head = (0, 0, 0.085), (0.124, 0.114, 0.122)
    toy = Stuffed().ball(*head, tone, square=0.95)
    for a in (np.arange(8) + 0.5) / 8 * AROUND:
        x, y = math.cos(a), math.sin(a)
        toy.limb([(x * 0.070, y * 0.070, 0.010), (x * 0.125, y * 0.120, -0.045), (x * 0.180, y * 0.172, -0.058), (x * 0.200, y * 0.190, -0.026)], [0.040, 0.034, 0.026, 0.017], tone)
        toy.ball((x * 0.190, y * 0.182, -0.045), 0.015, spots, fluff=0.4, fine=12)
    toy.eyes(*head, 0.050, 0.0, 0.0185).smile(*head, -0.022, 0.018, 0.011).cheeks(*head, 0.083, -0.022, 0.020, spots)
    for x, z, r in (-0.05, 0.072, 0.014), (-0.02, 0.090, 0.010), (0.055, 0.068, 0.011):
        toy.ball(toy.on(*head, x, z, -0.003), (r, r * 0.6, r), spots, fluff=0.5, fine=14)
    return toy


def penguin(tone, feet):
    toy = Stuffed().ball((0, 0, 0.050), (0.114, 0.104, 0.150), tone, taper=0.14).ball((0, -0.030, 0.015), (0.084, 0.083, 0.104), "#ffffff", taper=0.1)
    for hand in (-1, 1):
        toy.ball((hand * 0.030, -0.055, 0.128), (0.040, 0.036, 0.040), "#ffffff", fine=20)
        spot = np.array((hand * 0.036, -0.090, 0.130))
        toy.ball(spot, (0.0135, 0.009, 0.0155), "#0b0808", BEAD, fine=14).ball(spot + [-0.004, -0.008, 0.006], 0.004, "#ffffff", THREAD, fine=8)
        toy.bare.append((spot, 0.020))
        toy.limb([(hand * 0.098, 0, 0.085), (hand * 0.142, -0.012, 0.040), (hand * 0.160, -0.020, -0.015)], [0.026, 0.033, 0.015], tone, flat=0.4, side=(hand, 0, 0.4))
        toy.limb([(hand * 0.045, -0.05, -0.095), (hand * 0.052, -0.112, -0.100)], [0.026, 0.034], feet, SATIN, flat=0.45, side=(0, 0, 1))
        toy.ball((hand * 0.066, -0.084, 0.103), (0.014, 0.007, 0.011), "#ff9fb4", fluff=0.4, fine=12)
    return toy.limb([(0, -0.090, 0.110), (0, -0.122, 0.104)], [0.017, 0.005], feet, SATIN, sides=12).tag(0.11, 0.0)


def pig(tone, snout):
    toy = Stuffed().ball((0, 0, 0), (0.112, 0.100, 0.106), tone, taper=0.1)
    head = (0, -0.014, 0.152), (0.118, 0.102, 0.096)
    toy.ball(*head, tone, square=0.94).limb([(0, -0.100, 0.142), (0, -0.134, 0.140)], [0.034, 0.032], snout, flat=0.78, side=(0, 0, 1), fluff=0.5)
    for hand in (-1, 1):
        toy.ball((hand * 0.012, -0.166, 0.141), (0.0055, 0.004, 0.010), "#a83a5c", SATIN, fine=10)
        toy.limb([(hand * 0.070, -0.01, 0.220), (hand * 0.088, -0.040, 0.240), (hand * 0.094, -0.070, 0.215)], [0.034, 0.026, 0.008], snout, flat=0.35, side=(0, -0.6, 0.8), fluff=0.6)
    return toy.eyes(*head, 0.056, 0.018, 0.0145).cheeks(*head, 0.086, -0.018, 0.018, "#ff7fa0").sits(tone, snout).tag(-0.11, -0.02, "#9cf08a")


def dinosaur(tone, inside, spikes):
    toy = Stuffed().ball((0, 0, 0), (0.106, 0.096, 0.112), tone, taper=0.18).ball((0, -0.036, -0.008), (0.074, 0.070, 0.084), inside)
    head, muzzle = ((0, -0.030, 0.172), (0.104, 0.110, 0.084)), ((0, -0.105, 0.150), (0.062, 0.046, 0.036))
    toy.ball(*head, tone, square=0.94).ball(*muzzle, tone)
    for hand in (-1, 1):
        toy.ball((hand * 0.020, -0.148, 0.164), (0.0045, 0.004, 0.005), "#1b3b3a", SATIN, fine=8)
    toy.eyes(*head, 0.064, 0.022, 0.0150).smile(*muzzle, -0.004, 0.036, 0.012, "#12403c")
    for y, z, k in (-0.055, 0.256, 0.9), (-0.005, 0.262, 1.1), (0.05, 0.240, 1.1), (0.088, 0.180, 1.0), (0.092, 0.10, 1.0), (0.100, 0.03, 0.9):
        way = np.array((0, y + 0.01, z - 0.13)) if z > 0.14 else np.array((0, 1, 0.35))
        way, spot = way / np.linalg.norm(way), np.array((0, y, z))
        toy.limb([spot - way * 0.012, spot + way * 0.016 * k, spot + way * 0.040 * k], [0.026 * k, 0.018 * k, 0.004], spikes, flat=0.42, side=(1, 0, 0), fluff=0.6)
    return toy.sits(tone, inside).limb([(0, 0.07, -0.06), (0.03, 0.14, -0.075), (0.07, 0.19, -0.06)], [0.055, 0.036, 0.014], tone).tag(0.106, -0.02)


def elephant(tone, inside):
    toy = Stuffed().ball((0, 0, 0), (0.108, 0.096, 0.112), tone, taper=0.12).ball((0, -0.036, -0.01), (0.070, 0.068, 0.078), inside)
    head = (0, -0.012, 0.168), (0.112, 0.100, 0.100)
    toy.ball(*head, tone, square=0.95)
    for hand in (-1, 1):
        toy.ball((hand * 0.140, 0.012, 0.176), (0.066, 0.018, 0.072), tone, turn=(-hand * 0.30,), fine=22).ball((hand * 0.140, -0.004, 0.174), (0.047, 0.012, 0.052), "#ffb3c7", turn=(-hand * 0.30,), fluff=0.5, fine=18)
    toy.limb([(0, -0.095, 0.158), (0, -0.140, 0.125), (0, -0.165, 0.080), (0, -0.195, 0.070)], [0.036, 0.028, 0.022, 0.019], tone, fluff=0.7)
    return toy.eyes(*head, 0.052, 0.020, 0.0145).cheeks(*head, 0.082, -0.016, 0.018, "#ff9db5").sits(tone, inside).tag(0.106, -0.03, "#ffe14d")


def panda(dark, light_):
    toy = Stuffed().ball((0, 0, 0), (0.106, 0.094, 0.112), light_, taper=0.14)
    head = (0, -0.012, 0.168), (0.116, 0.100, 0.100)
    toy.ball(*head, light_, square=0.95)
    for hand in (-1, 1):
        toy.ball((hand * 0.082, 0.004, 0.248), (0.038, 0.026, 0.037), dark, fine=20)
        toy.ball(toy.on(*head, hand * 0.047, 0.008, -0.004), (0.028, 0.016, 0.034), dark, turn=(0, 0, hand * 0.45), fluff=0.5, fine=16)
    toy.ball(toy.on(*head, 0, -0.022, 0.004), (0.014, 0.010, 0.010), "#100c10", BEAD, fine=14)
    return toy.eyes(*head, 0.045, 0.012, 0.0135).smile(*head, -0.040, 0.014, 0.008).sits(dark, "#ff9db5").tag(0.104, -0.03)


ANIMALS = {
    "caramel bear": (bear, "#c9803e", "#f6dcae", "#2fb7c4"), "ginger cat": (cat, "#ff9a3c", "#fff1dc", "#e0592a"), "frog": (frog, "#5fc944", "#dff7a8"), "purple octopus": (octopus, "#9a4fe0", "#ff9ee0"),
    "chick": (chick, "#ffd22e", "#ff8a1f"), "penguin": (penguin, "#2f4fb8", "#ff9d1f"), "pig": (pig, "#ff9fbe", "#ff7ba3"), "dinosaur": (dinosaur, "#22b0b8", "#c9f6e2", "#ff8b2e"),
    "red octopus": (octopus, "#ff5a54", "#ffc36b"), "elephant": (elephant, "#4fa9e8", "#cfeaff"), "panda": (panda, "#2a2630", "#f4f0e8"), "lilac bear": (bear, "#a78bf0", "#efe4ff", "#ffd23f"),
    "grey cat": (cat, "#7f93b8", "#eaf1ff", "#ff86a8"), "blue chick": (chick, "#6cc8ff", "#ffb01f"), "green dinosaur": (dinosaur, "#a4d92f", "#f7ffc9", "#ff5a8a"), "mint frog": (frog, "#35c9a0", "#d6fff0"),
}


class Sewn(NamedTuple):
    """A finished toy."""

    shape: Shape
    middles: np.ndarray  # of the balls that fill it
    sizes: np.ndarray


def sewn(name, dice, fluff=1.0, balls=7):
    """One of them. fluff: how thick its hairs stand, from 1 down to 0 for none."""
    if name in ANIMALS:
        make, *tones = ANIMALS[name]
        toy = make(*tones)
        shape, bare = joined(*toy.parts), toy.bare
        filling = sorted(toy.balls, key=lambda one: -one[1])
    else:
        toy = FRIENDS[name]()
        shape, bare, filling = toy.sewn(GRAIN), [], []
        low, high = shape.points.min(0), shape.points.max(0)
        size, middle = 0.46 / float((high - low).max()), (low + high) / 2
        shape = Shape((shape.points - middle) * size, shape.faces, shape.notes)
        shape = shape.noted(nap=normals(shape), fluff=np.full(len(shape.points), 0.55))
        spots = np.stack(np.meshgrid(*(np.arange(a + 0.02, b, 0.04) for a, b in zip(low, high)), indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
        room = -toy.clay.far(spots, 0.5)
        for _ in range(balls):  # the largest ball that still fits, and then the next
            i = int(room.argmax())
            filling.append(((spots[i] - middle) * size, max(float(room[i]), 0.02) * size))
            room = np.where(np.linalg.norm(spots - spots[i], axis=1) < 0.95 * max(float(room[i]), 0.02), 0, room)
    filling = (filling + filling[:1] * balls)[:balls]
    shape = Shape(shape.points, shape.faces, {name: values for name, values in shape.notes.items() if name in ("dye", "nap", "fluff")})
    return Sewn(fluffy(shape, bare, dice, fluff) if fluff else shape, np.array([at for at, _ in filling]), np.array([r for _, r in filling]))


def fluffy(shape, bare, dice, much, dense=105000, long=0.0135, wide=0.0026):
    """A toy with its hairs: `dense` of them on every square metre of its plush, each one narrow triangle. bare: spots that have none, as (where, how far round it)."""
    thirds = np.concatenate([rows[:, [0, i, i + 1]] for rows, made_of in shape.faces if made_of == PLUSH for i in range(1, rows.shape[1] - 1)])
    a, b, c = (shape.points[thirds[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2 * (shape.notes["fluff"][thirds].min(1) > 0)
    wide, many = wide / math.sqrt(much), int(area.sum() * dense * much)  # fewer hairs are wider ones
    which = thirds[np.searchsorted(np.cumsum(area), dice.random(many) * area.sum()).clip(0, len(area) - 1)]
    u, v = dice.random((2, many))
    u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
    share = np.stack([1 - u - v, u, v], 1)
    of = lambda values: np.einsum("ni,ni...->n...", share, values[which])
    at = of(shape.points)
    keep = np.ones(many, bool)
    for spot, round_ in bare:
        keep &= np.linalg.norm(at - spot, axis=1) > round_
    at, nap, dye, length = at[keep], of(shape.notes["nap"])[keep], of(shape.notes["dye"])[keep], of(shape.notes["fluff"])[keep] * long
    many = len(at)
    nap /= np.linalg.norm(nap, axis=1, keepdims=True) + 1e-9
    tuft = np.sin(at[:, 0] * 210 + 3 * np.sin(at[:, 2] * 170)) * np.sin(at[:, 2] * 190 + 2 * np.sin(at[:, 1] * 230))
    way = nap + dice.normal(0, 0.42, (many, 3)) + [0, 0, -0.30] + 0.25 * tuft[:, None] * [1, 0, 0.4]
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    across = np.cross(way, dice.normal(size=(many, 3)))
    across *= wide / 2 / np.linalg.norm(across, axis=1, keepdims=True)
    root = at - nap * 0.001
    points = np.stack([root - across, root + across, at + way * (length * (0.6 + 0.6 * dice.random(many)))[:, None]], 1).reshape(-1, 3)
    tone = dye * (0.84 + 0.26 * dice.random(many) + 0.10 * tuft)[:, None]
    hairs = Shape(points, np.arange(3 * many).reshape(-1, 3), dict(dye=np.stack([tone * 0.88, tone * 0.88, np.minimum(tone * 1.12, 1)], 1).reshape(-1, 3), nap=np.repeat(nap, 3, 0), fluff=np.ones(3 * many)))
    return joined(shape, hairs)
