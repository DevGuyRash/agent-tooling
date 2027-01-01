"""A model cut into strips, each of which shows it another way. Plain Python. Whoever uses it reads photo.stages:body of the model."""
from bisect import bisect_left, bisect_right
import math

from photo import landed, outer

from .dressed import Seen
from .kit import Box, Gap, Stack, Words, letters


class Swept(Box):
    """One large picture cut across into strips, each showing the model another way. They follow each other along its longer side, from its feet to its head or from the left to the right.

    shown(few): what the strips show from the first to the last, as (its name, how a Seen is asked for it). few: whether there's only room for some, on a phone's page. lean: how many degrees the cuts
    lean. tall: how tall it may get. large: how the names are set where they've room to be larger, and then each can have a line under it, as how["note"]. between: how far the strips stand apart."""

    def __init__(self, ask, model, shown, lean, tall=900, large="label", between=0.0):
        self.ask, self.model, self.shown, self.lean, self.most, self.large, self.between = ask, model, shown, math.tan(math.radians(lean)), tall, large, between
        self.whole = Seen(ask, model)
        self.upright = (self.whole.top - self.whole.foot) > 0.6 * self.whole.wide  # its names stand beside it, so that's the better way for all but long things
        self.shape = outer(landed(model.outline, self.whole.around, self.whole.up, self.whole.far))
        self.broad = max(self.whole.wide, 1e-3 * max(model.size))  # a sheet that's seen from its edge has no width at all
        spots = landed(model.told["body"], self.whole.around, self.whole.up, self.whole.far)
        self.held = sorted((self.along(spot), spot[0 if self.upright else 1]) for spot in spots)  # how far along its surface lies, and how far across

    def fit(self, wide):
        """How many units a metre gets, and in how many rows its names stand over it, so that none runs into the next."""
        tall, many = self.whole.top - self.whole.foot, len(self.shown(wide < 900))
        if self.upright:
            beside = 210 if self.large == "label" and wide > 900 else 34 + max(self.long(name, wide) for name, _ in self.shown(wide < 900))
            return min((wide - 2 * beside) / self.broad, ((self.most if wide > 900 else 700) - self.between * (many - 1)) / tall), 0
        unit = min((wide * 0.94 - self.between * (many - 1)) / self.broad, min(self.most, 760) / max(tall, 1e-3 * self.broad))
        rows, names = math.ceil(150 * many / (self.broad * unit)), [(self.named(first, last)[0] * unit, self.long(name, 1000)) for _, name, first, last in self.strips(wide)]
        while rows < many and any(at + long / 2 + 8 > other - more / 2 for k in range(rows) for (at, long), (other, more) in zip(names[k::rows], names[k + rows :: rows])):
            rows += 1  # a thin end has narrow strips, and some letters are wide
        return unit, rows

    def strips(self, wide):
        """The strips from the first to the last, as (which one it is, its name, from where, to where). The outer ones go on for ever, but are named as if they were as wide as the next."""
        shown = self.shown(wide < 900)
        cuts = self.cuts(len(shown))
        return [(i, name, max(first, cuts[1] - (cuts[2] - cuts[1])), min(last, cuts[-2] + (cuts[-2] - cuts[-3]))) for i, ((name, _), first, last) in enumerate(zip(shown, cuts, cuts[1:]), 1)]

    def named(self, first, last, below=False):
        """The spot on the edge of the model that the name of a strip points to, in metres. below: at the other end of the strip."""
        middle = (first + last) / 2
        near = self.across(middle - 1.5 * self.step, middle + 1.5 * self.step)
        if not near and (there := [along for along, _ in self.held if first <= along <= last]):  # it can reach over a gap between two parts
            middle = min(there, key=lambda along: abs(along - middle))
            near = self.across(middle - 1.5 * self.step, middle + 1.5 * self.step)
        if not near:
            return (0, middle) if self.upright else (middle, self.whole.top)
        edge = near[0 if below else 1]
        return (edge, middle + edge * self.lean) if self.upright else (middle - edge * self.lean, edge)

    def long(self, text, wide):
        """How long a name comes out, which is set smaller on a phone's page to leave the model some room."""
        style = self.ask.paper.style(self.style(wide))
        return letters.width(text, style.face, style.size)

    def style(self, wide):
        return self.large if wide > 900 else "note"

    def tall(self, page, wide):
        unit, rows = self.fit(wide)
        apart = self.between * (len(self.shown(wide < 900)) - 1) if self.upright else 0
        return 36 * rows + 20 * bool(rows) + (self.whole.top - self.whole.foot) * unit + apart + 30 + self.notes(wide).tall(page, wide)

    def notes(self, wide):
        """What the strips have to say beside their names, under them all where there's no room for it beside each."""
        some = [] if self.upright and wide > 900 else [f"{name}: {how['note']}." for name, how in self.shown(wide < 900)[::-1] if how.get("note")]
        return Stack(Gap(30), Words(" ".join(some), "note", even=True)) if some else Stack()

    def along(self, spot):
        """How far along the way a spot lies, in metres. A cut goes through all that lie equally far."""
        a, b = spot
        return b - a * self.lean if self.upright else a + b * self.lean

    def cuts(self, many):
        """Where along the way it's cut, in metres, so that every strip shows about equally much of it."""
        along = [self.along(spot) for spot in self.shape]
        low, high = min(along), max(along)
        slices, total = [], 0.0
        for i in range(200):
            at = low + (i + 0.5) / 200 * (high - low)
            if there := self.across(at - 1.5 * self.step, at + 1.5 * self.step):  # a gap between two parts counts for nothing
                total += there[1] - there[0] + 0.12 * (high - low)  # a thin end still gets strips that can be seen
            slices.append(total)
        ends = [low + (next(k for k, held in enumerate(slices) if held >= total * i / many) + 1) / 200 * (high - low) for i in range(1, many)]
        return [low - 1e3, *ends, high + 1e3]

    @property
    def step(self):
        """A hundredth of the whole way, in metres."""
        return (self.held[-1][0] - self.held[0][0]) / 100

    def across(self, first, last):
        """From where to where its surface reaches across the way on a stretch of it, in metres, or None where there's nothing."""
        some = [across for _, across in self.held[bisect_left(self.held, (first,)) : bisect_right(self.held, (last, math.inf))]]
        return (min(some), max(some)) if some else None

    def put(self, page, x, y, wide):
        unit, rows = self.fit(wide)
        over, shown = 36 * rows + 20 * bool(rows), self.shown(wide < 900)
        cuts = self.cuts(len(shown))
        middle, floor = x + wide / 2 - (self.whole.left + self.whole.right) / 2 * unit, y + over + self.whole.top * unit + (self.between * (len(shown) - 1) / 2 if self.upright else 0)

        def moved(i):
            """Where the middle of the model's floor is for one of the strips, and from there any spot of it in metres."""
            away = (i - (len(shown) - 1) / 2) * self.between
            across, down = (middle, floor - away) if self.upright else (middle + away, floor)
            return across, down, lambda a, b: (across + a * unit, down - b * unit)

        left, foot, right, top = self.whole.box
        for i, ((name, how), first, last) in enumerate(zip(shown, cuts, cuts[1:])):
            strip = [(left, foot), (right, foot), (right, top), (left, top)]
            strip = kept(kept(strip, lambda spot: self.along(spot) - first), lambda spot: last - self.along(spot))
            if strip:
                across, down, at = moved(i)
                Seen(self.ask, self.model, words=name, shade=False, **{"note": "", **how}).stand(page, across, down, unit, cut=[at(*spot) for spot in strip])
        if self.upright or not self.between:  # one that lies under all of them would show through the gaps
            self.whole.shadow(page, *moved(0)[:2], unit)
        for place in cuts[1:-1] if not self.between else ():  # where they stand apart the gap says it
            self.edge(page, moved(0)[2], place)
        for i, name, first, last in self.strips(wide):
            self.name(page, moved(i - 1)[2], x, y + 36 * ((i - 1) % rows) if rows else y, wide, i, name, shown[i - 1][1].get("note", ""), first, last)
        self.notes(wide).put(page, x, y + self.tall(page, wide) - self.notes(wide).tall(page, wide), wide)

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

    def name(self, page, at, x, y, wide, number, text, note, first, last):
        """A strip's name: beside it on one side and the other in turn, or over it."""
        if self.upright:
            left = number % 2 == 1
            spot = at(*self.named(first, last, left))
            least, out = (40, 190) if wide > 900 and self.large == "label" else (40 if wide > 900 else 22, (16 if wide > 900 else 12) + max(self.long(name, wide) for name, _ in self.shown(wide < 900)))
            edge = min(x + out, spot[0] - least) if left else max(x + wide - out, spot[0] + least)
            page.line([(edge, spot[1]), (spot[0] + (-10 if left else 10), spot[1])], 1.4, "soft", fade=0.8, z=1.4)
            to, align = edge + (-16 if left else 16), "right" if left else "left"
            page.words(text, to, spot[1] + page.style(self.style(wide)).size * 0.32, self.style(wide), "ink", align=align)
            if note and wide > 900:
                room = to - x if left else x + wide - to
                for k, line in enumerate(Words(note, "note", most=3, even=True).lines(page, room)[0]):
                    page.words(line, to, spot[1] + page.style(self.style(wide)).size * 0.32 + 36 + 30 * k, "note", align=align)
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
