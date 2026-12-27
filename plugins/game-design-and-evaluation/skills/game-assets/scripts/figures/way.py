"""The whole way from the first rough blocks to the finished picture, on one model."""
import math
from pathlib import Path

from photo import landed, outer

from . import Live
from .dressed import Seen, Strip, by_model, drawn, figure, heavy
from .kit import Box, Gap, Stack, Words, heading, letters

FEW = "Blocks", "Shape", "Triangles", "Colour", "Finished"  # the steps that a phone's page has room for


def steps(ask, model, few=False):
    """What each strip shows, as (what it's called, how it's asked for), and only what this model has. few: those that tell the most, for a narrow page."""
    has, rough, master = model.told["maps"]["has"], model.earlier.get("blocking"), heavy(model)
    out = [
        ("Blocks", dict(skin="clay", file=rough.file) if rough else dict(skin="blocks", much=ask.of("way").blocks)),
        ("Forms", dict(skin="melted", much=0.012)),
        ("Shape", dict(skin="bare", file=master.file if master else "")),
        ("Triangles", dict(skin="wire")),
        model.told["maps"]["seams"] and ("UVs", dict(skin="islands")),
        has["relief"] and ("Normals", dict(skin="normal")),
        ("Occlusion", dict(skin="open")),
        has["rough"] and ("Roughness", dict(skin="rough")),
        not drawn(model) and ("Colour", dict(skin="flat")),  # what's drawn looks like that when it's finished
        ("Finished", dict(skin="own")),
    ]
    return [one for one in out if one and (not few or one[0] in FEW)]


def alive(ask, models):
    """In a browser each strip shows its whole stage while somebody points at it. For that it has to know how many strips each model has on the wide page and on the narrow one."""
    return Live((Path(__file__).with_suffix(".js"),), [[len(steps(ask, model, few)) for model in models] for few in (False, True)])


@figure("way", "From blocks to light", "one model cut into strips, each at another step of being made, and every step by itself below", reads=("photo.stages:maps",), live=alive,
        settings=dict(lean=(13.0, "how many degrees the cuts lean"), blocks=(14, "how many blocks the first strip is made of")))
def way(ask, models):
    back = "Forms are" if all("blocking" in model.earlier for model in models) else "Blocks and forms are"
    return Stack(heading("From blocks to light"), Words(f"{back} worked back from the finished model.", "note"), Gap(24), by_model(models, lambda model: Stack(Swept(ask, model), Gap(20), Every(ask, model)), 36))


class Every(Box):
    """Every step whole, in a row."""

    def __init__(self, ask, model):
        self.ask, self.model = ask, model

    def strip(self, wide):
        return Strip([Seen(self.ask, self.model, words=name, **how) for name, how in steps(self.ask, self.model, wide < 900)], 260, 90, 12, "note")

    def tall(self, page, wide):
        return self.strip(wide).tall(page, wide)

    def put(self, page, x, y, wide):
        self.strip(wide).put(page, x, y, wide)


class Swept(Box):
    """One large picture cut across into strips. They follow each other along its longer side, from its feet to its head or from the left to the right."""

    def __init__(self, ask, model):
        self.ask, self.model, self.lean = ask, model, math.tan(math.radians(ask.of("way").lean))
        self.whole = Seen(ask, model)
        self.upright = (self.whole.top - self.whole.foot) > 0.6 * self.whole.wide  # its names stand beside it, so that's the better way for all but long things
        self.shape = outer(landed(model.outline, self.whole.around, self.whole.up, self.whole.far))

    def fit(self, wide):
        """How many units a metre gets, and in how many rows its names stand over it, so that none runs into the next."""
        tall, many = self.whole.top - self.whole.foot, len(steps(self.ask, self.model, wide < 900))
        if self.upright:
            beside = 210 if wide > 900 else 34 + max(self.long(f"{i}  {name}", wide) for i, (name, _) in enumerate(steps(self.ask, self.model, True), 1))
            return min((wide - 2 * beside) / self.whole.wide, (900 if wide > 900 else 700) / tall), 0
        unit = min(wide * 0.94 / self.whole.wide, 760 / tall)
        rows, names = math.ceil(150 * many / (self.whole.wide * unit)), [(self.named(first, last)[0] * unit, self.long(f"{i}  {name}", 1000)) for i, name, first, last in self.strips(wide)]
        while rows < many and any(at + long / 2 + 8 > other - more / 2 for k in range(rows) for (at, long), (other, more) in zip(names[k::rows], names[k + rows :: rows])):
            rows += 1  # a thin end has narrow strips, and some letters are wide
        return unit, rows

    def strips(self, wide):
        """The strips from the first to the last, as (which one it is, its name, from where, to where). The outer ones go on for ever, but are named as if they were as wide as the next."""
        shown = steps(self.ask, self.model, wide < 900)
        cuts = self.cuts(len(shown))
        return [(i, name, max(first, cuts[1] - (cuts[2] - cuts[1])), min(last, cuts[-2] + (cuts[-2] - cuts[-3]))) for i, ((name, _), first, last) in enumerate(zip(shown, cuts, cuts[1:]), 1)]

    def named(self, first, last, below=False):
        """The spot on the edge of the model that the name of a strip points to, in metres. below: at the other end of the strip."""
        middle = (first + last) / 2
        ends = self.ends(middle)
        return ends[0 if below else 1] if ends else (0, middle) if self.upright else (middle, self.whole.top)

    def long(self, text, wide):
        """How long a name comes out, which is set smaller on a phone's page to leave the model some room."""
        style = self.ask.paper.style(self.style(wide))
        return letters.width(text, style.face, style.size)

    @staticmethod
    def style(wide):
        return "label" if wide > 900 else "note"

    def tall(self, page, wide):
        unit, rows = self.fit(wide)
        return 36 * rows + 20 * bool(rows) + (self.whole.top - self.whole.foot) * unit + 30

    def along(self, spot):
        """How far along the way a spot lies, in metres. A cut goes through all that lie equally far."""
        a, b = spot
        return b - a * self.lean if self.upright else a + b * self.lean

    def cuts(self, many):
        """Where along the way it's cut, in metres, so that every strip shows about equally much of it."""
        along = [self.along(spot) for spot in self.shape]
        low, high = min(along), max(along)
        slices, total = [], 0.0
        ring = list(zip(along, [a if self.upright else b for a, b in self.shape]))
        for i in range(200):
            at = low + (i + 0.5) / 200 * (high - low)
            hits = [q[1] + (at - q[0]) / (p[0] - q[0]) * (p[1] - q[1]) for p, q in zip(ring, ring[1:] + ring[:1]) if (p[0] - at) * (q[0] - at) < 0]
            total += (max(hits) - min(hits) if hits else 0.0) + 0.12 * (high - low)  # a thin end still gets strips that can be seen
            slices.append(total)
        ends = [low + (next(k for k, held in enumerate(slices) if held >= total * i / many) + 1) / 200 * (high - low) for i in range(1, many)]
        return [low - 1e3, *ends, high + 1e3]

    def put(self, page, x, y, wide):
        unit, rows = self.fit(wide)
        over, shown = 36 * rows + 20 * bool(rows), steps(self.ask, self.model, wide < 900)
        cuts = self.cuts(len(shown))
        middle, floor = x + wide / 2 - (self.whole.left + self.whole.right) / 2 * unit, y + over + self.whole.top * unit
        at = lambda a, b: (middle + a * unit, floor - b * unit)
        left, foot, right, top = self.whole.box
        for (name, how), first, last in zip(shown, cuts, cuts[1:]):
            strip = [(left, foot), (right, foot), (right, top), (left, top)]
            strip = kept(kept(strip, lambda spot: self.along(spot) - first), lambda spot: last - self.along(spot))
            if strip:
                Seen(self.ask, self.model, words=name, shade=False, **how).stand(page, middle, floor, unit, cut=[at(*spot) for spot in strip])
        self.whole.shadow(page, middle, floor, unit)
        for place in cuts[1:-1]:
            self.edge(page, at, place)
        for i, name, first, last in self.strips(wide):
            self.name(page, at, x, y + 36 * ((i - 1) % rows) if rows else y, wide, i, f"{i}  {name}", first, last)

    def ends(self, place):
        """Where a cut enters the model and leaves it, in metres."""
        hits = []
        for (a, b), (c, d) in zip(self.shape, self.shape[1:] + self.shape[:1]):
            one, other = self.along((a, b)) - place, self.along((c, d)) - place
            if one * other < 0:
                t = one / (one - other)
                hits.append((a + (c - a) * t, b + (d - b) * t))
        hits.sort(key=lambda hit: hit[0 if self.upright else 1])
        return (hits[0], hits[-1]) if hits else None

    def edge(self, page, at, place):
        if ends := self.ends(place):
            (a, b), (c, d) = ends
            long = math.hypot(c - a, d - b)
            grow = 0.018 * max(self.whole.wide, self.whole.top - self.whole.foot) / max(long, 1e-9)
            page.line([at(a - (c - a) * grow, b - (d - b) * grow), at(c + (c - a) * grow, d + (d - b) * grow)], 2.2, "ink", z=1.4)

    def name(self, page, at, x, y, wide, number, text, first, last):
        """A strip's name: beside it on one side and the other in turn, or over it."""
        if self.upright:
            left = number % 2 == 1
            spot = at(*self.named(first, last, left))
            least, out = (40, 190) if wide > 900 else (22, self.long(text, wide) + 12)
            edge = min(x + out, spot[0] - least) if left else max(x + wide - out, spot[0] + least)
            page.line([(edge, spot[1]), (spot[0] + (-10 if left else 10), spot[1])], 1.4, "soft", fade=0.8, z=1.4)
            page.words(text, edge + (-12 if left else 12), spot[1] + 8, self.style(wide), "ink", align="right" if left else "left")
        else:
            spot = at(*self.named(first, last))
            page.line([(spot[0], y + 36), (spot[0], spot[1] - 8)], 1.4, "soft", fade=0.8, z=1.4)
            page.words(text, spot[0], y + 24, "label", align="middle")


def kept(shape, side):
    """The part of a shape that lies on one side of a line. side: how far a spot lies on the side to keep, below 0 on the other."""
    out = []
    for spot, after in zip(shape, shape[1:] + shape[:1]):
        here, there = side(spot), side(after)
        if here >= 0:
            out.append(spot)
        if here * there < 0:
            share = here / (here - there)
            out.append((spot[0] + (after[0] - spot[0]) * share, spot[1] + (after[1] - spot[1]) * share))
    return out
