"""Finds the places on a model that are worth going near, whatever the model is, and says why each of them is.

It goes by what every surface has: where there is most to see, what each of its materials looks like and where one gives way to the next, where it ends
and where it forks, where it's thinnest, where its pieces meet and which of them hang free, where it stands, what shines, and in a movement what goes
farthest, what is stretched most and whether its feet stay where they were put. Names only come on top, for the eyes and hands of whatever has them.
Plain numbers from what reading.py found, without Blender.
"""
from __future__ import annotations

import math
import re
from typing import NamedTuple

import numpy as np

from ties import even, highest, highest_first

from .reading import bends, joined, ranked
from .repertoire import WHOLE

SIDE = 1 / 56  # of the model's size: how large the cubes are that it's looked through in
NEAR = 0.055  # of the model's size: how far a place reaches, where nothing says otherwise
TOUCH = 0.012  # of the model's size: how far above the ground still counts as on it

# Every kind of place in the order in which each has its turn, how many of it may come before the others had theirs, how many there may be at all, and
# what one looks for there.
KINDS = {
    "asked": (99, 99, "somebody asked for it"),
    "eye": (2, 2, "whether something looks back"),
    "face": (1, 1, "whether it holds up from close by"),
    "sight": (4, 6, "it was made to be looked at"),
    "hand": (2, 2, "whether its fingers are apart and jointed"),
    "ground": (2, 4, "whether it stands on the ground, or floats or sinks"),
    "glow": (1, 2, "what shines by itself"),
    "detail": (2, 3, "there is most to see here"),
    "thin": (1, 1, "its thinnest place"),
    "meet": (1, 2, "how two of its pieces meet"),
    "stuff": (1, 3, "what it's made of"),
    "end": (1, 3, "how it ends"),
    "fork": (1, 1, "how it forks"),
    "change": (1, 1, "how one material gives way to another"),
    "free": (1, 2, "a piece that hangs free, joined to nothing"),
    "seam": (1, 1, "whether its paint goes on across the seam"),
    "sheet": (1, 1, "a sheet with no thickness, which some games show from one side only"),
    "rim": (1, 1, "its surface ends here, so one may see into it or through it"),
    "hidden": (4, 4, "what no other view shows"),
    # In a movement.
    "stretch": (1, 1, "where a movement stretches or squeezes it most"),
    "planted": (1, 1, "whether it holds its ground"),
    "opens": (2, 2, "what only shows in this movement"),
    "lifted": (1, 1, "what's under it"),
    "reach": (1, 1, "what goes farthest"),
}

# And what one likes to be near without looking for anything wrong, one after the other, so that it's always about something else.
ENJOYED = "face", "sight", "eye", "sight", "glow", "sight", "hand", "sight", "end", "sight", "fork", "ground", "detail", "sight", "detail", "stuff"

EYES = {"eye", "eyes", "eyeball", "eyeballs", "pupil", "pupils", "iris", "cornea"}
HANDS = {"hand", "hands", "palm", "finger", "fingers", "thumb", "index", "pinky", "claw", "claws", "pincer", "paw"}
FEET = {"foot", "feet", "toe", "toes", "hoof", "hooves", "ankle", "heel", "shoe", "boot", "root", "roots", "wheel", "wheels", "talon", "talons"}
ENDS = HANDS | FEET | {"head", "tail", "horn", "antler", "wing", "ear", "beak", "tip", "fin", "flipper"}


class Place(NamedTuple):
    """Somewhere worth going near."""

    kind: str  # one of KINDS
    name: str
    why: str
    at: np.ndarray
    reach: float  # how many metres round it belong in its picture
    toward: np.ndarray  # the way it faces, one metre long
    worth: float = 1.0  # beside others of its kind
    during: "tuple[str, float] | None" = None  # the movement it's to be seen in, and how far through that


class Cubes:
    """A model cut into small cubes, to know what lies next to what."""

    def __init__(self, model, side=SIDE):
        self.side, self.low = side * model.size, model.points.min(0)
        places = self.place(model.points)
        self.span = places.max(0) + 2
        self.keys, first, self.of = np.unique(self._key(places), return_index=True, return_inverse=True)
        self.of, self.places, self.many = self.of.reshape(-1), places[first], len(self.keys)
        self.area = self.sum(model.area)
        self.at = np.stack([self.mean(model.points[:, i]) for i in range(3)], 1)
        a, b = [], []
        for step in [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) > (0, 0, 0)]:
            other = self.find(self.places + step)
            a.append(np.flatnonzero(other >= 0))
            b.append(other[other >= 0])
        self.a, self.b = np.concatenate(a), np.concatenate(b)  # every two that touch, once
        self.long = np.linalg.norm(self.at[self.a] - self.at[self.b], axis=1)

    def place(self, points):
        return np.floor((points - self.low) / self.side).astype(np.int64) + 1

    def _key(self, places):
        return (places[:, 0] * self.span[1] + places[:, 1]) * self.span[2] + places[:, 2]

    def find(self, places):
        """The number of the cube at each of these places, or -1 where there's nothing."""
        inside = ((places >= 0) & (places < self.span)).all(1)
        keys = np.where(inside, self._key(places), -1)
        i = np.minimum(np.searchsorted(self.keys, keys), self.many - 1)
        return np.where(self.keys[i] == keys, i, -1)

    def sum(self, values):
        return np.bincount(self.of, values, self.many)

    def mean(self, values):
        return self.sum(values) / np.bincount(self.of, minlength=self.many)

    def smooth(self, values):
        """Values averaged with those next to them, by how much surface there is."""
        weight, total = self.area.copy(), values * self.area
        for one, other in ((self.a, self.b), (self.b, self.a)):
            np.add.at(weight, one, self.area[other])
            np.add.at(total, one, (values * self.area)[other])
        return total / weight

    def beside(self, some):
        """These cubes and all that touch them."""
        out = some.copy()
        out[self.a[some[self.b]]] = True
        out[self.b[some[self.a]]] = True
        return out

    def groups(self, some):
        """Which of some cubes hang together: a number for each cube, -1 for those that weren't asked about."""
        both = some[self.a] & some[self.b]
        return np.where(some, joined(self.many, self.a[both], self.b[both]), -1)


def steady(model):
    """By how many degrees something can be tilted before it falls over. It's less than none for what wouldn't stand at all."""
    low, heavy = model.points[:, 2].min(), model.area @ model.points
    on = model.points[model.points[:, 2] < low + 0.006 * max(model.tall, 1e-9), :2]
    turns = np.radians(np.arange(0, 360, 5))
    ways = np.stack([np.cos(turns), np.sin(turns)])
    return math.degrees(math.atan2(((on @ ways).max(0) - heavy[:2] @ ways).min(), max(heavy[2] - low, 1e-9)))


# --- words -------------------------------------------------------------------------------------------------------------------------------


def words(name):
    return {word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", name)}


def side_of(name):
    """Left or right, where a name tells."""
    told = words(name)
    return "left " if told & {"left", "l"} else "right " if told & {"right", "r"} else ""


def whereabouts(model, at):
    """How high up a model something is, whether it's at the front or the back, and on which side, in words, or nothing where that's in the middle."""
    size = np.maximum(model.high - model.low, 1e-9)
    x, y, z = (np.asarray(at) - model.middle) / size
    high = "at the top" if z > 0.36 else "high" if z > 0.17 else "at the foot" if z < -0.38 else "low" if z < -0.17 else "half way up"
    along, across = "at the back" if y > 0.2 else "at the front" if y < -0.2 else "", "on its left" if x > 0.17 else "on its right" if x < -0.17 else ""
    return high if size[2] > 0.06 * model.size else "", along if size[1] > 0.1 * size[0] else "", across if size[0] > 0.1 * size[1] else ""


def where(model, at):
    return ", ".join(filter(None, whereabouts(model, at))) or "in the middle"


def titled(move):
    """What a movement is called, where it has a name."""
    return "its movement" if move.name == WHOLE else move.name


def length(metres):
    much, unit = (metres / 1000, "km") if metres >= 1000 else (metres, "m") if metres >= 1 else (metres * 100, "cm") if metres >= 0.01 else (metres * 1000, "mm")
    return f"{much:.0f} {unit}" if much >= 10 else f"{much:.1f} {unit}"


# --- where to look ------------------------------------------------------------------------------------------------------------------------


class Search:
    """A model that was read closely, to be looked through for places."""

    def __init__(self, model):
        self.model, self.closer, self.cubes, self.near = model, model.closer, Cubes(model), NEAR * model.size
        self.rich = self.cubes.smooth(self.cubes.mean(model.worth))
        self.stands = model.scenery or steady(model) > -20  # a tree leans and has roots, and a whale is held by the water
        self.names = (model.closer.bone, model.closer.bones), (model.closer.thing, model.closer.things), (model.closer.stuff, model.closer.stuffs)
        self.wide, self.open = max(float(np.ptp(model.tips[:, 0])), 1e-9), 1.0

    def find(self):
        """Every place that something speaks for, the best of each kind first."""
        found = [*self.named(), *self.ground(), *self.glow(), *self.details(), *self.thin(), *self.pieces(), *self.stuffs(), *self.ends(), *self.lines()]
        found = [found[i] for i in highest_first([place.worth for place in found])]
        return sorted(found, key=lambda place: list(KINDS).index(place.kind))

    # --- what the searches share ---------------------------------------------------------------------------------------------------------

    def place(self, kind, name, points, reach=None, why="", worth=1.0, spots=None, facing=None, during=None):
        """A place made of some of the model's points. spots, facing: where they all are and which way they face, if that isn't as they were read."""
        model = self.model
        spots, facing = model.points if spots is None else spots, model.normals if facing is None else facing
        weight = model.area[points] * (0.2 + model.worth[points])
        at = weight @ spots[points] / weight.sum()
        at = spots[points][highest(-np.linalg.norm(spots[points] - at, axis=1))]  # on the surface, and not in the hollow of a hand
        way, outward = weight @ facing[points], at - model.middle
        much = np.linalg.norm(way)
        if much > 0.15 * weight.sum():
            toward = way / much
        else:  # it faces every way, as a tip does
            toward = outward / np.linalg.norm(outward) if np.linalg.norm(outward) > 0.05 * model.size else np.array([0.0, -1.0, 0.0])
        return Place(kind, name, why or KINDS[kind][2], at, float(reach or self.near), toward, float(worth), during)

    def around(self, at, reach=None, only=None):
        """The points within reach of a spot, and among only some of them where told."""
        near = np.linalg.norm(self.model.points - at, axis=1) < (reach or self.near)
        return np.flatnonzero(near if only is None else near & only)

    def known(self, points, shown):
        """What has been seen of it so far, at some points of its surface. A place that can be seen from outside goes before one that can't."""
        of = self.cubes.find(self.cubes.place(points))
        many, there = np.bincount(of[of >= 0], minlength=self.cubes.many), np.bincount(of[(of >= 0) & shown], minlength=self.cubes.many)
        self.open = 0.12 + 0.88 * self.cubes.smooth(np.where(many > 0, there / np.maximum(many, 1), 0.5))

    def best(self, score, many, apart):
        """The cubes with the highest scores that lie well apart from each other, with their scores."""
        score, found = np.where(np.isfinite(score), score, 0).astype(float) * self.open, []
        while len(found) < many and score.max() > 0:
            i = highest(score)
            found.append((i, float(score[i])))
            score[np.linalg.norm(self.cubes.at - self.cubes.at[i], axis=1) < apart] = 0
        return found

    def purely(self, some):
        """How much of what's in each cube and next to it is some of the points."""
        return self.cubes.smooth(self.cubes.sum(self.model.area * some) / self.cubes.area)

    def filled(self, share=0.6):
        """How well each cube is filled, from 0 to 1, so that a stray edge isn't taken for a surface."""
        return np.minimum(self.cubes.area / np.quantile(self.cubes.area, share), 1)

    def called(self, points):
        """What some points are called by whoever made them: the name of their object, if there is more than one, or of their material."""
        for kind, names in self.names[1:]:
            if len(names) > 1 and len(points):
                values, many = np.unique(kind[points], return_counts=True)
                if many.max() > 0.8 * len(points) and values[many.argmax()] >= 0:
                    return names[values[many.argmax()]]
        return ""

    def mostly(self, points, much):
        """What it is that most of something happens to, by the name of its object or else of its material. much: how much of it happens to each of these points."""
        for kind, names in self.names[1:]:
            if len(names) > 1 and len(points):
                shares = np.bincount(kind[points] + 1, much, len(names) + 1)
                if shares[1:].max() > 0:
                    return names[highest(shares[1:])]
        return ""

    def part(self, points, wanted):
        """What the part is that some points are on, with its side, if it has one of the names that are wanted."""
        for kind, names in self.names:
            for i in np.unique(kind[points]):
                if i >= 0 and words(names[i]) & wanted:
                    x = self.model.points[points, 0].mean() - self.model.middle[0]
                    return (side_of(names[i]) or self.side(x)) + sorted(words(names[i]) & wanted)[0]
        return ""

    def side(self, x):
        """A model's left is to the right of whoever stands before it."""
        return "" if abs(x) < 0.08 * self.wide else "left " if x > 0 else "right "

    # --- by name, or by looking like it --------------------------------------------------------------------------------------------------

    def named(self):
        """Eyes, hands and a face, of whatever has them."""
        model, found = self.model, []
        for kind, wanted in (("eye", EYES), ("hand", HANDS)):
            told, sides = np.zeros(len(model.points), bool), np.full(len(model.points), "", "<U6")
            for of, names in self.names:
                for i, name in enumerate(names):
                    if words(name) & wanted:
                        fresh = (of == i) & ~told
                        told |= fresh
                        sides[fresh] = side_of(name)
            if not told.any() or model.area[told].sum() > 0.5:
                continue
            for side in np.unique(sides[told]):
                mine = told & (sides == side)
                label = self.cubes.groups(self.cubes.sum(mine * 1.0) > 0)[self.cubes.of]
                groups = [np.flatnonzero(mine & (label == one)) for one in np.unique(label[mine])]
                for points in [groups[i] for i in highest_first([model.area[points].sum() for points in groups])[: 1 if side else 4]]:
                    reach = float(np.linalg.norm(np.ptp(np.quantile(model.points[points], (0.03, 0.97), 0), axis=0))) / 2
                    name = (side or self.side(model.points[points, 0].mean() - model.middle[0])) + kind
                    size = np.clip(reach * (2.6 if kind == "eye" else 1.15), 0.012 * model.size, 0.11 * model.size)
                    found.append(self.place(kind, name, points, size, worth=model.area[points].sum() + 0.01))
        if not any(place.kind == "eye" for place in found):
            found += self.balls()
        if model.face and len(self.around(model.face.at, model.face.reach)):
            found.append(Place("face", model.face.name, KINDS["face"][2], model.face.at, 0.9 * model.face.reach, model.face.toward))
        return found

    def balls(self):
        """Two small balls that mirror each other high up at its front. In something alive they are its eyes."""
        model, piece, balls = self.model, self.closer.piece, []
        shares, counts = np.bincount(piece, model.area), np.bincount(piece)
        for i in np.flatnonzero((shares > 1e-5) & (shares < 0.02) & (counts >= 12))[:400]:
            points = model.points[piece == i]
            middle = (points.min(0) + points.max(0)) / 2
            far = np.linalg.norm(points - middle, axis=1)
            if far.std() < 0.12 * far.mean() and np.ptp(points, axis=0).min() > 0.75 * np.ptp(points, axis=0).max():
                balls.append((middle, float(far.mean())))
        for i, (at, wide) in enumerate(balls):
            for other, wide_too in balls[i + 1 :]:
                mirrored, apart = other * [-1, 1, 1] + [2 * model.middle[0], 0, 0], 2 * abs(at[0] - model.middle[0])
                ahead = at[1] < model.middle[1] + 0.1 * model.size and at[2] > model.middle[2]
                if 2 * wide < apart < 0.22 * model.size and ahead and np.linalg.norm(mirrored - at) < wide and abs(wide - wide_too) < 0.15 * wide:
                    why, reach = "one of two balls that mirror each other, as eyes do", max(2.6 * wide, 0.012 * model.size)
                    return [self.place("eye", self.side(spot[0] - model.middle[0]) + "eye", self.around(spot, 1.3 * wide), reach, why) for spot in (at, other)]
        return []

    # --- on its surface ------------------------------------------------------------------------------------------------------------------

    def details(self, many=8):
        """Where there is most to see: where the surface turns, its colours change and its maker took care."""
        cubes, reach, found = self.cubes, self.near, []
        score = self.rich * self.filled(0.7) ** 0.3
        usual = float(np.median(score))
        for i, much in self.best(score, 3 * many, 2.2 * reach):
            if self.mirrored(cubes.at[i], found) or found and much < 1.12 * usual:  # or as plain as everything else
                continue
            found.append(self.place("detail", "detail, " + where(self.model, cubes.at[i]), self.around(cubes.at[i], 0.8 * reach), worth=much))
        return found[:many]

    def sights(self, many=6):
        """What was made to be looked at: put together from many small pieces, changing its colours many times over, carved or shining, and rather in front
        than behind and near a face than far from it. A fold of plain cloth is none of that, and neither is its hem. Only for whoever asks, since nothing is
        wrong with it."""
        model, cubes, piece, found = self.model, self.cubes, self.closer.piece, []
        wide = lambda values: cubes.smooth(cubes.smooth(cubes.smooth(values)))  # over about as much as fits into its picture
        seen = np.cbrt(model.colours).T
        colours = [cubes.mean(values) for values in seen]
        usual = [values @ cubes.area / cubes.area.sum() for values in colours]
        within = np.sqrt(sum(np.maximum(cubes.mean(values**2) - mean**2, 0) for values, mean in zip(seen, colours)))
        pieces = np.bincount(np.unique(cubes.of * (piece.max() + 1) + piece) // (piece.max() + 1), minlength=cubes.many).astype(float)
        score = sum(much * ranked(values, cubes.area / cubes.area.sum()) for much, values in (
            (0.4, wide(pieces)),
            (0.35, wide(within)),
            (0.1, sum((wide(values) - one) ** 2 for values, one in zip(colours, usual))),
            (0.15, wide(bends(model.normals, cubes.mean))),
        ))
        ahead = np.interp((cubes.at[:, 1] - model.middle[1]) / model.size, [-0.3, 0.3], [1, 0.7])
        if model.face:
            ahead = ahead * np.interp(np.linalg.norm(cubes.at - model.face.at, axis=1) / model.size, [0.1, 0.8], [1, 0.7])
        score = (score + 0.3 * np.minimum(wide(cubes.mean(model.glow)), 1)) * ahead * self.filled(0.7) ** 0.3
        for i, much in self.best(score, 3 * many, 1.7 * self.near):
            if len(found) < many and not self.mirrored(cubes.at[i], found):
                points = self.around(cubes.at[i], self.near)
                name = self.called(points) or "something to look at"
                found.append(self.place("sight", f"{name}, {where(model, cubes.at[i])}", points, 1.1 * self.near, worth=much))
        return found

    def mirrored(self, at, found):
        """Whether some places have the same already on the other side of something that's alike on both."""
        twin = at * [-1, 1, 1] + [2 * self.model.middle[0], 0, 0]
        return any(np.linalg.norm(twin - place.at) < 1.6 * self.near for place in found)

    def stuffs(self, least=0.02):
        """One place for each material, where there is nothing but that and enough of it to see what it's like, and one where the two that share the longest
        border meet."""
        model, closer, found = self.model, self.closer, []
        shares = np.bincount(closer.stuff[closer.stuff >= 0], model.area[closer.stuff >= 0], max(len(closer.stuffs), 1))
        large = [int(i) for i in highest_first(shares) if shares[i] >= least][:12]
        pure = {i: self.purely(closer.stuff == i) for i in large}
        for i in large:
            score = pure[i] ** 3 * (0.4 + 0.6 * self.rich) * self.filled()
            for best, _ in self.best(score, 1, 1):
                points = self.around(self.cubes.at[best], only=closer.stuff == i)
                if len(points):
                    name = closer.stuffs[i] or "its surface"
                    found.append(self.place("stuff", name, points, 0.8 * self.near, f"what {name} looks like, which is {100 * shares[i]:.0f}% of it", shares[i]))
        borders = []
        for k, i in enumerate(large):
            for j in large[k + 1 :]:
                both = np.minimum(pure[i], pure[j])
                if (both > 0.2).any():
                    borders.append((min(int((both > 0.2).sum()), 40) * math.sqrt(shares[j]), i, j, both))
        for much, i, j, both in [borders[k] for k in highest_first([one[0] for one in borders])[:3]]:
            best = highest(np.minimum(both, 0.35) * (0.3 + self.rich) * self.open)
            points = self.around(self.cubes.at[best], only=np.isin(closer.stuff, (i, j)))
            if len(points):
                names = [closer.stuffs[one] or "a material without a name" for one in (i, j)]
                found.append(self.place("change", f"where {names[0]} gives way to {names[1]}", points, worth=much))
        return found

    def glow(self):
        model, found = self.model, []
        shines = model.glow > 0.6
        if model.area[shines].sum() > 1e-3:
            for i, _ in self.best(self.cubes.sum(shines * model.area * np.minimum(model.glow, 4)), 2, 0.2 * model.size):
                points = self.around(self.cubes.at[i], only=shines)
                if len(points):
                    found.append(self.place("glow", "what shines, " + where(model, self.cubes.at[i]), points))
        return found

    def lines(self):
        """Where most of a seam runs, and where most of an open edge does unless all of it is sheets, whose edges are all open."""
        found, closer = [], self.closer
        sheets = self.model.area[closer.thick == 0].sum()
        for kind, along, name in (("seam", closer.seams, "a seam of its paint, "), ("rim", closer.rims if sheets < 0.3 else closer.rims[:0], "an open edge, ")):
            of = self.cubes.find(self.cubes.place(along)) if len(along) else np.zeros(0, int)
            much = np.bincount(of[of >= 0], minlength=self.cubes.many).astype(float)
            ahead = np.interp((self.cubes.at[:, 1] - self.model.middle[1]) / self.model.size, [-0.3, 0.3], [1, 0.6])  # rather where one looks first
            for i, score in self.best(np.sqrt(self.cubes.smooth(much)) * (0.3 + self.rich) * ahead, 1, 1):
                points = self.around(self.cubes.at[i])
                if len(points):
                    found.append(self.place(kind, name + where(self.model, self.cubes.at[i]), points, worth=score))
        return found

    def thin(self):
        """Where it's thinnest of all that has a thickness, and the largest sheet that has none."""
        model, thick, cubes, found = self.model, self.closer.thick, self.cubes, []
        solid, sheet = (thick > 0) & np.isfinite(thick), thick == 0
        if model.area[solid].sum() > 0.02:
            many = cubes.sum(solid * 1.0)
            mean = np.where(many >= 4, cubes.sum(np.where(solid, np.minimum(thick, model.size), 0)) / np.maximum(many, 1), np.inf)
            for i, _ in self.best(1 / np.maximum(mean, 1e-4 * model.size), 2, 0.2 * model.size):
                points = self.around(cubes.at[i], only=solid)
                if len(points):
                    why = f"its thinnest place, {length(mean[i])} through"
                    found.append(self.place("thin", "its thinnest place, " + where(model, cubes.at[i]), points, why=why, worth=1 / (mean[i] / model.size + 1e-4)))
        share = model.area[sheet].sum()
        if share > 0.01:
            for i, _ in self.best(self.purely(sheet) ** 2 * (0.3 + self.rich) * self.filled(0.5), 1, 1):
                points = self.around(cubes.at[i], only=sheet)
                if len(points):
                    why = f"{100 * share:.0f}% of its surface is a sheet with no thickness, which some games show from one side only"
                    found.append(self.place("sheet", "a sheet without thickness, " + where(model, cubes.at[i]), points, why=why, worth=share))
        return found

    # --- how it's put together -----------------------------------------------------------------------------------------------------------

    def pieces(self, least=0.004):
        """Where its pieces meet, and those that hang free."""
        model, piece, cubes = self.model, self.closer.piece, self.cubes
        shares = np.bincount(piece, model.area)
        large = np.flatnonzero(shares >= least)
        large = large[highest_first(shares[large])][:60]
        if len(large) < 2:
            return []
        rank = np.full(len(shares), -1)
        rank[large] = np.arange(len(large))
        number = rank[piece]
        here = np.zeros((len(large), cubes.many), bool)
        here[number[number >= 0], cubes.of[number >= 0]] = True
        beside, pairs, found = np.stack([cubes.beside(one) for one in here]), [], []
        for i in range(len(large)):
            for j in range(i + 1, len(large)):
                both = here[i] & beside[j] | here[j] & beside[i]
                if both.any():
                    pairs.append((math.sqrt(shares[large[j]]) * min(both.sum(), 12), i, j, both))
        named = [self.called(np.flatnonzero(number == k)) for k in range(len(large))]
        for much, i, j, both in [pairs[k] for k in highest_first([pair[0] for pair in pairs])[:6]]:
            best = highest(np.where(both, (self.rich + 1e-6) * self.open, 0))
            points = self.around(cubes.at[best], only=np.isin(number, (i, j)))
            if len(points):
                told = f"where {named[i]} meets {named[j]}" if named[i] and named[j] and named[i] != named[j] else "where two pieces meet, " + where(model, cubes.at[best])
                found.append(self.place("meet", told, points, worth=much))
        for k in range(len(large)):
            if shares[large[k]] < 0.25 and not (beside[k] & here[np.arange(len(large)) != k].any(0)).any():
                points = np.flatnonzero(number == k)
                reach = np.clip(0.75 * np.linalg.norm(np.ptp(model.points[points], axis=0)), 0.02 * model.size, 0.14 * model.size)
                found.append(self.place("free", (named[k] or "a piece by itself") + ", " + where(model, model.points[points].mean(0)), points, reach, worth=shares[large[k]]))
        return found

    def ends(self):
        """Where its limbs end and where they fork. Measured along its surface from where it stands, or else from its middle, the farthest place of all
        is an end. Going back from there, whatever joins with something that began elsewhere does so at a fork."""
        model, cubes = self.model, self.cubes
        start = cubes.at[:, 2] < model.low[2] + 0.02 * model.size
        if not 0 < start.mean() < 0.5:
            out = np.linalg.norm(cubes.at - model.middle, axis=1)
            start = out <= np.quantile(out, 0.03)
        far = np.where(start, 0.0, np.inf)
        while True:
            new = far.copy()
            np.minimum.at(new, cubes.a, far[cubes.b] + cubes.long)
            np.minimum.at(new, cubes.b, far[cubes.a] + cubes.long)
            if np.array_equal(new, far):
                break
            far = new
        away = even(np.where(np.isfinite(far), far, -1))
        order = [int(i) for i in np.argsort(-away, kind="stable") if np.isfinite(far[i])]
        beside = [[] for _ in range(cubes.many)]
        for a, b in zip(cubes.a.tolist(), cubes.b.tolist()):
            beside[a].append(b)
            beside[b].append(a)
        root, begun, ended = {}, {}, []

        def top(i):
            while root[i] != i:
                root[i] = root[root[i]]
                i = root[i]
            return i

        for i in order:
            root[i] = begun[i] = i
            for j in beside[i]:
                if j in root and (one := top(i)) != (other := top(j)):
                    if away[begun[one]] < away[begun[other]]:
                        one, other = other, one
                    if begun[other] != i:
                        ended.append((float(far[begun[other]] - far[i]), begun[other], i))
                    root[other] = one
        if order:
            ended.append((float(far[order[0]]), order[0], None))
        found, taken = [], []
        outside = np.broadcast_to(self.open, cubes.many) > 0.4
        for long, tip, fork in [ended[k] for k in highest_first([one[0] for one in ended])]:
            if long < 0.09 * model.size or len(taken) > 7:
                break
            if outside[tip] and all(np.linalg.norm(cubes.at[tip] - at) > 0.12 * model.size for at in taken):
                taken.append(cubes.at[tip])
                points = self.around(cubes.at[tip])
                found.append(self.place("end", f"{self.part(points, ENDS) or 'an end'}, {where(model, cubes.at[tip])}", points, worth=long / model.size))
            if fork is not None and outside[fork] and long > 0.15 * model.size:
                found.append(self.place("fork", "a fork, " + where(model, cubes.at[fork]), self.around(cubes.at[fork], 1.3 * self.near), 1.5 * self.near, worth=long / model.size))
        return found

    # --- the ground ----------------------------------------------------------------------------------------------------------------------

    def ground(self):
        """Every place it stands on, and what's between them. Of what flies, hangs or lies on a corner, only the lowest place."""
        model, cubes, found = self.model, self.cubes, []
        own = (np.abs(model.points - model.middle) <= (model.high - model.low) / 2 + 1e-9).all(1)  # whoever stands in scenery of his own, and not that
        touches = cubes.sum((own & (model.points[:, 2] < model.low[2] + TOUCH * model.size)) * model.area) > 0.02 * np.quantile(cubes.area, 0.5)
        label = cubes.groups(touches)
        groups = [label == one for one in np.unique(label[touches])]
        groups = [groups[i] for i in highest_first([cubes.area[some].sum() for some in groups])]
        reach = lambda some: float(np.linalg.norm(np.ptp(cubes.at[some][:, :2], axis=0))) / 2 + cubes.side
        feet = [some for some in groups[:8] if reach(some) < 0.2 * model.size][: 4 if self.stands else 1]
        for k, some in enumerate(feet):
            middle = cubes.at[some].mean(0)
            points = self.around(middle, max(1.3 * reach(some), 0.6 * self.near))
            if len(points):
                told = "where it stands" if self.stands else "its lowest place"
                name = self.stands and self.part(points, FEET) or ", ".join(filter(None, (told, *whereabouts(model, middle)[1:])))
                why = "" if self.stands else "whether it touches the ground there. It wouldn't stand by itself"
                place = self.place("ground", name, points, np.clip(1.6 * reach(some), 0.7 * self.near, 0.12 * model.size), why, worth=8 - k)
                found.append(place._replace(at=middle))  # right where it touches the ground
        self.feet = found[:] if self.stands else []
        if len(feet) > 1:  # all of them at once show what lies between them
            both = np.any(feet, 0)
            middle, wide = (cubes.at[both].min(0) + cubes.at[both].max(0)) / 2, reach(both)
            points = self.around(middle, 1.2 * wide)
            if wide < 0.34 * model.size and len(points) and self.open_below(middle, wide):
                place = self.place("ground", "between its feet", points, 1.15 * wide, "what's between the places it stands on", 6.5)
                found.append(place._replace(at=middle + [0, 0, 0.35 * wide], toward=np.array([0.0, -1.0, 0.0])))
        if not feet and groups:  # it lies or stands on something broad, and its edge is what tells
            edge = np.flatnonzero(groups[0])[highest_first(-cubes.at[groups[0]][:, 1])[: max(1, groups[0].sum() // 12)]]
            points = self.around(cubes.at[edge].mean(0), 1.5 * self.near)
            if len(points):
                found.append(self.place("ground", "where it meets the ground", points, 1.3 * self.near))
        return found

    def open_below(self, middle, wide):
        """Whether one can look in between the places it stands on, or whether it's one thing down there."""
        ways, steps = np.array([(0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)]), np.arange(0, 1.6 * wide, 0.5 * self.cubes.side)
        spots = np.array([*middle[:2], self.model.low[2] + 1.5 * self.cubes.side]) + ways[:, None] * steps[:, None]
        return bool((self.cubes.find(self.cubes.place(spots.reshape(-1, 3))).reshape(4, -1) < 0).all(1).any())

    # --- in a movement -------------------------------------------------------------------------------------------------------------------

    def moving(self, move, feet=()):
        """What to look at in a movement: where it stretches most, what goes farthest, and what its feet do, which are places it stands on when it's still."""
        model, cubes, size, found = self.model, self.cubes, self.model.size, []
        far, last = np.linalg.norm(move.spots - model.points, axis=2), len(move.spots) - 1  # a row for each moment
        if far.max() < 0.004 * size:
            return []

        def seen(kind, name, points, when, reach, why, worth):
            place = self.place(kind, f"{titled(move)}: {name}", points, reach, why, worth, move.spots[when], move.facing[when], (move.name, when / last))
            found.append(place)

        most = lambda rows: np.unravel_index(highest(rows), rows.shape)
        pulled = np.stack([cubes.mean(row) for row in np.minimum(move.stretched, 3)])
        when, best = most(pulled)
        if pulled[when, best] > 0.35:
            points = self.around(cubes.at[best])
            what = self.mostly(points, model.area[points] * move.stretched[when][points].astype(float) ** 2)  # it may be the moss on something and not the skin
            name = ", ".join(filter(None, ("stretched most", what, where(model, cubes.at[best]))))
            label = cubes.groups(pulled[when] > 0.6 * pulled[when, best])
            across = math.sqrt(float(cubes.sum(self.closer.apart**2)[label == label[best]].sum()))  # what bends at a joint stretches in a small spot
            much = f"{what or 'its surface'} is {2 ** float(pulled[when, best]):.1f} times as long or as short there as when it's still, over about {length(across)}"
            seen("stretch", name, points, when, 1.2 * self.near, much, pulled[when, best])
        gone = np.stack([cubes.mean(row) for row in far])
        when, best = most(gone)
        if gone[when, best] > 0.03 * size:
            name, why = f"what goes farthest, {where(model, cubes.at[best])}", f"it goes {length(gone[when, best])}"
            seen("reach", name, self.around(cubes.at[best]), when, 1.4 * self.near, why, gone[when, best] / size)
        self.held(move, feet, far @ model.area / size, seen)
        return found

    def held(self, move, feet, leans, seen):
        """Whether what it stands on stays where it is while the rest of it moves, and what's under it when it's lifted. leans: how far all of it has
        moved at each moment, in shares of its size."""
        size, rest, held, up = self.model.size, self.model.points, [], []
        for place in feet:
            for foot, points in self.apart(move, place):
                high = move.spots[:, points, 2] - rest[points, 2]  # than when it stood
                on = high < 0.5 * TOUCH * size
                goes = np.linalg.norm(np.diff(move.spots[:, points, :2], axis=0), axis=2) * (on[1:] & on[:-1])  # along the ground, from one moment to the next
                slides = float(np.quantile(goes.sum(0) - goes.max(0), 0.8))  # less its longest way, which may be a step that nobody saw in between
                deep = -np.quantile(high, 0.03, axis=1)
                if deep.max() > 0.5 * TOUCH * size:
                    when, much, why = highest(deep), 2 + float(deep.max()) / size, f"it's {length(deep.max())} under the ground there"
                elif slides > 0.03 * size:
                    when, much = highest(goes.mean(1)), 1 + slides / size
                    why = f"it goes {length(slides)} along the ground while it's planted, as it should only where it walks on the spot"
                else:
                    when, why = highest(leans * (on.mean(1) > 0.5)), "whether it stays where it's put while the rest of it moves"
                    much = float(leans[when])
                held.append((much, when, foot, points, why))
                up.append((float(-deep.min()) / size, highest(-deep), foot, points))
        if held and (best := held[highest([one[0] for one in held])])[0] > 0.01:
            much, when, foot, points, why = best
            seen("planted", f"{foot.name}, planted", points, when, 1.2 * foot.reach, why, much)
        if up and (best := up[highest([one[0] for one in up])])[0] > 0.02:
            much, when, foot, points = best
            seen("lifted", f"{foot.name}, lifted", points, when, 1.1 * foot.reach, f"what's under it, {length(much * size)} above the ground", much)

    def apart(self, move, place):
        """The lowest points of a place it stands on, or of both feet where two stand so close that they were taken for one place. Those are up at
        different times."""
        points, rest = self.around(place.at, place.reach), self.model.points
        if len(points) < 3:
            return []
        points = points[highest_first(-rest[points, 2])[: max(3, len(points) // 5)]]
        high = (move.spots[:, points, 2] - rest[points, 2]).T
        one = high[highest(high.max(1))]
        other = high[highest(np.abs(high - one).max(1))]
        first = np.abs(high - one).mean(1) < np.abs(high - other).mean(1)
        if np.abs(one - other).max() < 0.02 * self.model.size or not 0.1 < first.mean() < 0.9:
            return [(place, points)]
        both, made = (points[first], points[~first]), []
        named = [self.part(some, FEET) for some in both]
        for some, others, name in zip(both, both[::-1], named):
            if not name or named[0] == named[1]:  # neither is told from the other by what it's called
                aside, along, _ = rest[some].mean(0) - rest[others].mean(0)
                half = ("left foot" if aside > 0 else "right foot") if abs(aside) > abs(along) else "front part" if along < 0 else "back part"
                name = f"{place.name}, {half}"
            made.append((place._replace(name=name, at=rest[some].mean(0), reach=max(0.7 * place.reach, 0.5 * self.near)), some))
        return made


# --- which of them to go to ----------------------------------------------------------------------------------------------------------------


def choose(found, most):
    """The places to go to, and those that are left out with the reason why. Each kind has its turn, and none is gone to twice."""
    turns = {kind: [place for place in found if place.kind == kind] for kind in KINDS}
    chosen, left = [], []
    for again in range(6):
        for kind, (many, ever, _) in KINDS.items():
            for _ in range(many if not again else int(sum(one.kind == kind for one in chosen) < ever)):
                while turns[kind]:
                    place = turns[kind].pop(0)
                    twin = next((one for one in chosen if _shows(one, place)), None)
                    if twin is None and len(chosen) < most:
                        chosen.append(place)
                        break
                    left.append((place, f"{twin.name} shows it" if twin else "there was no time for more"))
    left += [(place, f"{KINDS[kind][1]} of its kind are enough") for kind, more in turns.items() for place in more]
    return chosen, left


def enjoyed(found):
    """Of some places those that one likes to be near, in the order to go there."""
    waits = {kind: [place for place in found if place.kind == kind] for kind in KINDS}
    return waits["asked"] + [waits[kind].pop(0) for kind in ENJOYED if waits[kind]]


def _shows(one, place):
    """Whether whoever goes to one place sees the other there."""
    near = np.linalg.norm(one.at - place.at) < 0.75 * max(one.reach, place.reach)
    return near and 0.4 * one.reach < place.reach < 2.2 * one.reach and (one.during or ("",))[0] == (place.during or ("",))[0]
