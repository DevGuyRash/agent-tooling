"""The sheets of the map: islands in a sea with a frame, a title and a key, smaller maps of the other sides, and a plate of mountains for the numbers. Plain Python."""
import base64
import math
from pathlib import Path
import re
from typing import NamedTuple

from figures import Live, figure
from figures.kit import Gap, Stack, Words, fitted
from figures.numbers import cut, fitting, shortened
from looks.drawing import chance
from looks.drawing.boxes import InHand, Pairs, Spread, arranged, became, dealt, faced, far as length, few, in_versions, mounted, opens, plainly, reaches, seen, usual, versions
from looks.drawing.fitting import Fills, fills, lies, solid
from looks.drawing.lines import nice, outlines
from paper import Box
from paper import type as letters
from photo import Art

from . import BANDS, waters

LINES = 46  # about how many contours there are from the lowest to the highest place
EDGE, FRAME = 40, 22  # how wide the paper is round a sheet, and how wide the frame round its sea
SEA = dict(sweep=[(0.0, "#a9d2db"), (1.0, "#86bfcd")], lights=[(0.5, 0.38, 0.80, 0.62, "#c6e3e6", 0.80)])


# --- what has to be known first ----------------------------------------------------------------------------------------------------------


def surveyed(views):
    """Has the land surveyed before anything is laid out. What was found is on the page as ask.land, for each model and each view."""

    def first(ask, models, works, prints):
        known = ask.__dict__.setdefault("land", {})
        for model in (model for model in models if not model.flat):
            wanted = [view for view in views(ask, model) if (model.file, view) not in known]
            if wanted:
                told, = works.call("looks.atlas._relief:survey", [model.file], dict(views=wanted))
                known.update(((model.file, view), one) for view, one in zip(wanted, told))

    return first


class Island:
    """A model from one side as a piece of land: what its picture shows, and where things lie on it."""

    def __init__(self, ask, model, view):
        self.model, self.view, self.land = model, view, ask.land[model.file, view]
        self.measure(self.land["shares"])
        self.fills = solid(*self.land["frame"])
        self.left, self.foot, self.right, self.top = self.fills
        self.wide, self.tall = self.fills.wide, self.fills.tall

    def measure(self, shares):
        """Settles from line to line how far it is and where one colour gives way to the next. shares: the heights that are to be told apart, from the lowest to the highest, each as
        often as there is of it."""
        self.step = nice(max(shares[-1] - shares[0], 1e-6) / LINES)
        self.bands = [round(shares[round(i * (len(shares) - 1) / (len(BANDS) - 1))], 6) for i in range(len(BANDS))]
        for i in range(1, len(self.bands)):  # a flat thing has the same height again and again, and a scale has to go up
            self.bands[i] = max(self.bands[i], self.bands[i - 1] + 1e-6)

    @property
    def risen(self):
        """Whether any of it lies higher than the rest, so that there are contours."""
        return self.land["shares"][-1] - self.land["shares"][0] > 0.002 * max(self.wide, self.tall)

    def coast(self, x, y, unit, every=5):
        """Where there's land when it lies on the page like that, as one place for every so many of those that were surveyed."""
        grid = self.land["grid"]
        across, down, heights = grid["across"], grid["down"], base64.b64decode(grid["heights"])
        return [(x + (column + 0.5) / across * self.wide * unit, y - (1 - (row + 0.5) / down) * self.tall * unit)
                for row in range(0, down, every) for column in range(0, across, every) if heights[2 * (row * across + column)] or heights[2 * (row * across + column) + 1]]

    def draw(self, page, x, y, unit, room=70, live=None, heights=False):
        """Lays it on the page with its lower left corner at (x, y), a metre unit units long. room: how far the water reaches that belongs to it. heights: in the colours of height and
        not in its own."""
        more = room / unit
        frame = self.left - more, self.foot - more, self.right + more, self.top + more
        told = dict(around=self.view[0], up=self.view[1], frame=[round(v, 6) for v in frame], low=round(self.land["low"], 6), step=self.step, bands=self.bands if heights else [])
        page.picture(Art("looks.atlas._relief:island", self.model.file, told), x - room, y - self.tall * unit - room, self.wide * unit + 2 * room, self.tall * unit + 2 * room, z=1,
                     says=f"{self.model.name} as an island on a map" + (f", with a contour every {length(self.step, self.model.imperial)}" if self.risen else ""), live=live and dict(live, room=room))
        self.put = lambda at: (x + (at[0] - self.left) * unit, y - (at[1] - self.foot) * unit)


class Chart:
    """A flat picture among the islands, which hangs in the sea in a frame."""

    def __init__(self, model):
        self.model, self.wide, self.tall, self.land = model, model.size[0], model.size[2], dict(places=())
        self.fills = Fills(0, 0, self.wide, self.tall)

    def coast(self, x, y, unit):
        return [(x + self.wide * unit * i / 8, y - self.tall * unit * k / 8) for i in range(9) for k in range(9)]

    def draw(self, page, x, y, unit, *_):
        mounted(page, self.model, x, y - self.tall * unit, self.wide * unit, self.tall * unit, "town", "land")


def called(name):
    """What a part or a joint is called, the way it would stand on a map: 'Front.L.001' becomes 'Front left', 'Wheels 40' only 'Wheels', and 'Lid | opens' only 'Lid'."""
    name = re.sub(r"\.\d+$", "", name.split("|")[0].strip() or name)
    side = re.search(r"[._ ]([LR])$", name)
    name = re.sub(r"[._ ][LR]$|[-_ ]*-?\d+(?:_\d+)?$", "", name)
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"[_.\-|]+", " ", re.sub(r"^(DEF|ORG|MCH|mixamorig)[-:]", "", name)))
    words = " ".join(name.split()).lower()
    return (words[:1].upper() + words[1:] + ({"L": " left", "R": " right"}[side[1]] if side else "")).strip()


# --- the large sheet ---------------------------------------------------------------------------------------------------------------------


def facing(ask, model, turned=0):
    """From where a map is seen: straight at the side that says most about a model, or straight from above where it lies flat, as a rug or a chess board does, or exactly as somebody
    asked. turned: how much farther round another of its coasts lies."""
    if ask.asked_view and not turned:
        return seen(ask, model)
    around = (90 * round((ask.view or (0, 0))[0] / 90) + getattr(model, "turn", 0) + turned) % 360
    if lies(model.size) and not turned:
        across, deep = model.size[:2] if around % 180 == 0 else model.size[1::-1]
        return (around if across >= deep else (around + 90) % 360), 90
    return around, 0


def landed(ask, models, works, prints):
    """Versions that were built facing another way are turned first, since that settles which side of them is surveyed."""
    faced(ask, models, works, prints)
    surveyed(lambda ask, model: [facing(ask, model)])(ask, models, works, prints)


def altimeter(ask, models):
    """What a browser has to know to tell how high the land lies under a pointer."""
    lands = []
    for model in models:
        if not model.flat:
            land = ask.land[model.file, facing(ask, model)]
            lands.append(dict(land["grid"], over=facing(ask, model)[1] > 60, top=land["top"], low=land["frame"][1], tall=land["frame"][3] - land["frame"][1], imperial=model.imperial))
    return Live((Path(__file__).with_name("heights.js"), Path(__file__).with_name("heights.css")), lands)


@figure("cover", "", "the model as an island on a relief map, or several as an archipelago", look="atlas", edge=True, first=landed, live=altimeter, flat=True)
def cover(ask, models):
    if all(model.flat for model in models):  # there's nothing to survey
        return plainly("cover", ask, models, 96)
    return Stack(Sheet(ask, models), Spread(Shore(InHand(ask, models[0], 60, 20)), EDGE, 0, 22)) if InHand.there(ask, models) else Sheet(ask, models)


class Shore(Box):
    """A piece of the same sea in a frame of its own, for something to stand in."""

    def __init__(self, box):
        self.box = box

    def tall(self, page, wide):
        return self.box.tall(page, wide - 40) + 18

    def put(self, page, x, y, wide):
        tall = self.tall(page, wide)
        page.ground(x + 9, y + 9, wide - 18, tall - 18, SEA, z=-5)
        for less, thick in (0, 1.2), (9, 2.2):
            page.line([(x + less, y + less), (x + wide - less, y + less), (x + wide - less, y + tall - less), (x + less, y + tall - less)], thick, "land", closed=True, z=2)
        page.words("Come ashore: take hold of it and turn it", x + wide / 2, y + 52, "note", "type", size=26, align="middle", z=3)
        self.box.put(page, x + 20, y + 9, wide - 40)


opens("atlas")


class Spot(NamedTuple):
    """Where an island lies on a sheet: how far across and how far down its foot, and how many units a metre of it is long. name: what stands under it. thing: what it's a version of."""

    one: object
    across: float
    down: float
    unit: float
    room: float = 0  # how wide the words under it may get
    name: str = ""
    thing: str = ""

    @property
    def middle(self):
        return self.across + self.one.wide * self.unit / 2


class Sheet(Box):
    """Everything between the edges of the paper: the frame, the sea in it, the islands, their name, and the key."""

    def __init__(self, ask, models):
        self.ask = ask
        land = {id(model): Chart(model) if model.flat else Island(ask, model, facing(ask, model)) for model in models}
        self.rows = {narrow: [[(thing, [(land[id(model)], name) for model, name in some]) for thing, some in row] for row in arranged(ask, models, narrow)] for narrow in (False, True)}
        self.islands = list(land.values())
        lands = [one for one in self.islands if not one.model.flat]
        self.largest = max(max(one.wide, one.tall) for one in lands)
        self.same = self.largest <= 3 * min(max(one.wide, one.tall) for one in lands)  # all at one scale, unless the small ones would be lost
        for some in [lands] if self.same else [[one for one, _ in group if not one.model.flat] for row in self.rows[False] for thing, group in row if thing]:
            for one in some:  # what lies at one scale has one key too
                one.measure(sorted(height for other in some for height in other.land["shares"]))

    def plan(self, wide):
        """Where the islands lie, as Spots, how high the name is, and how far down the sea goes."""
        inner, narrow, some = wide - 2 * (EDGE + FRAME), wide < 1000, self.islands
        name = min(inner * 0.80 / max(letters.line(self.head(wide), "map", 0.10)[1], 1e-6), inner * (0.12 if narrow else 0.066))
        down, out = 62 + name * 1.05 + 74, []
        if len(some) == 1:
            unit = some[0].fills.fit(inner * 0.84, inner * 0.86)
            foot = down + some[0].tall * unit
            return [Spot(some[0], (inner - some[0].wide * unit) / 2, foot, unit)], name, foot + 100
        for r, row in enumerate(self.rows[narrow]):
            each = [(one, label, thing, max(max(other.wide, other.tall) for other, _ in (group if thing else [(one, label)]))) for thing, group in row for one, label in group]  # versions of one thing at one scale
            sizes = [1.0 if self.same and not one.model.flat else self.largest / reach for one, _, _, reach in each]
            room = inner - 90 * (len(each) + 1)
            unit = min(room / sum(one.wide * size for (one, *_), size in zip(each, sizes)), inner * (0.62 if len(each) < 3 else 0.42) / max(one.tall * size for (one, *_), size in zip(each, sizes)))
            taking = lambda unit: [max(one.wide * size * unit + 60, 0.8 * inner / (len(each) + 1)) for (one, *_), size in zip(each, sizes)]  # a tiny one needs room for the words under it
            while sum(taking(unit)) > inner:
                unit *= 0.96
            rooms = [some + (inner - sum(taking(unit))) / len(each) for some in taking(unit)]
            tallest, left = max(one.tall * size * unit for (one, *_), size in zip(each, sizes)), 0.0
            down += 76 * any(thing for _, _, thing, _ in each)
            for k, ((one, label, thing, _), size, some) in enumerate(zip(each, sizes, rooms)):
                drift = 26 * (-1) ** (k + r) if len(each) > 1 and not thing else 0  # islands don't lie in a line
                out.append(Spot(one, left + (some - one.wide * size * unit) / 2, down + tallest + drift + 30, unit * size, some - 36, label, thing))
                left += some
            down += tallest + (218 if self.same else 280)
        return out, name, down + 10

    def head(self, wide):
        """The name of the map, or as much of it as can be written large enough to be read."""
        name = self.ask.title.upper()
        while letters.line(name, "map", 0.10)[1] * (16 if wide > 1000 else 26) > 0.80 * (wide - 2 * (EDGE + FRAME)):
            name = name[:-2].rstrip() + "…"
        return name

    def said(self):
        """What was asked for, how large the island is, and who made it."""
        one = self.islands[0].model
        words = (one.words if len(self.islands) == 1 else "") or self.ask.words
        tall, long = one.size[2], max(one.size[:2])
        sizes = [f"{one.tall} tall"] * (tall > 0.01 * long) + [f"{length(long, one.imperial)} long"] * (long > 1.2 * tall)
        return Stack(words and Words(f"“{words}”", "lead", "type", size=34, most=5), words and Gap(8),
                     len(self.islands) == 1 and Words(". ".join(filter(None, [" and ".join(sizes), one.credit])), "note", most=3))

    def key(self, wide):
        room = wide - 2 * (EDGE + FRAME) - 96
        return max(150, 40 + self.said().tall(self.ask.paper, room * 0.62)) if wide > 1000 else 160 + self.said().tall(self.ask.paper, room)

    def tall(self, page, wide):
        return self.plan(wide)[2] + 2 * (EDGE + FRAME) + self.key(wide)

    def put(self, page, x, y, wide):
        tall = self.tall(page, wide)
        spots, name, foot = self.plan(wide)
        left, top, inner = x + EDGE + FRAME, y + EDGE + FRAME, wide - 2 * (EDGE + FRAME)
        page.ground(left, top, inner, tall - 2 * (EDGE + FRAME), SEA, z=0.1)
        lands = [spot for spot in spots if not spot.one.model.flat]
        first, unit = lands[0].one, lands[0].unit if self.same and all(abs(spot.unit - lands[0].unit) < 1e-9 for spot in lands) else None
        lies = (left + spots[0].across, top + spots[0].down) if len(spots) == 1 else None
        self.graticule(page, left, top, inner, tall - 2 * (EDGE + FRAME), unit, lies)
        page.words(self.head(wide), left + inner / 2 + 0.05 * name, top + 62 + letters.face("map").capital * name, "name", size=name, align="middle", z=2, tag="h1")
        over = letters.line(self.head(wide), "map", 0.10)[1] * name / 2
        seas = left + 24, top + 24, left + inner - 24, top + foot - 24
        taken = [(left + inner / 2 - over, top + 40, left + inner / 2 + over, top + 70 + name * 0.95)]
        shore = [place for spot in spots for place in spot.one.coast(left + spot.across, top + spot.down, spot.unit)]
        scale = self.grid(page, left, top, inner, foot, unit, *lies, first, shore, taken) if lies else []
        taken += scale
        if len(spots) > 1:
            taken += [(left + spot.middle - 230, top + spot.down + 30, left + spot.middle + 230, top + spot.down + 180) for spot in spots]
        for thing, some in self.groups(spots):
            begins, ends = some[0].middle - some[0].room / 2, some[-1].middle + some[-1].room / 2
            at, size = left + (begins + ends) / 2, fitted(thing, "title", ends - begins, 58, page)
            over = letters.width(thing, "mapitalic", size) / 2 + 20
            high = top + min(spot.down - spot.one.tall * spot.unit for spot in some) - 52
            page.words(thing, at, high, "title", size=size, align="middle", z=3)
            taken.append((at - over, high - 50, at + over, high + 16))
        if not self.said().boxes:  # then half of the key is sea as well
            seas = (*seas[:3], top + tall - 2 * (EDGE + FRAME) - 24)
            taken += [(left, top + foot - 8, left + inner * (1 if wide < 1000 else 0.54), seas[3] + 24), (left, top + foot - 8, left + inner, top + foot + 8)]
        rose = waters.settled(page, seas, taken, shore, self.ask, first.view)
        self.ferry(page, left, top, spots)
        for spot in spots:
            which = lands.index(spot) if spot in lands else None
            spot.one.draw(page, left + spot.across, top + spot.down, spot.unit, 104 if len(spots) == 1 else 44, dict(kind="height", which=which))  # its water may not wash over the next one
            self.places(page, spot.one, spot.unit, (left, left + inner), (scale if lies else taken) + rose)
            if len(spots) > 1:
                self.named(page, spot, left + spot.middle, top + spot.down + (74 if not spot.thing else 60), unit is not None)
        self.legend(page, left, top + foot, inner, self.key(wide), first, unit)
        page.area("cover", x, y, wide, tall)

    @staticmethod
    def groups(spots):
        """The islands that are versions of one thing, as [(its name, its spots)]."""
        return [(thing, [spot for spot in spots if spot.thing == thing]) for thing in dict.fromkeys(spot.thing for spot in spots) if thing]

    @staticmethod
    def grid(page, x, y, wide, tall, unit, left, foot, one, shore, title):
        """What degrees are on another map: how far it is along the island, and how high up, in round metres. Gives back the boxes its words lie in. shore: places where there's land, which
        would hide them. title: the boxes that the name of the map lies in."""
        step, taken, up = nice(max(one.wide, one.tall) / 7), [], " up" if one.view[1] < 60 else ""

        def written(text, at, down):
            box = at - 6, down - 21, at + letters.width(text, page.style("body").face, 19, page.style("body").spread) + 6, down + 7
            if box[2] < x + wide and not any(box[0] < a < box[2] and box[1] < b < box[3] for a, b in shore) and not any(box[0] < o[2] and box[2] > o[0] and box[1] < o[3] and box[3] > o[1] for o in (*title, *taken)):
                page.words(text, at, down, "body", "type", size=19, z=0.6)
                taken.append(box)

        for k in range(int(one.wide / step) + 2):
            at = left + k * step * unit
            if at < x + wide - 20:
                page.line([(at, y), (at, y + tall)], 1.1, "deep", fade=0.38, z=0.4)
                written(length(k * step, one.model.imperial) if k else "0", at + 7, y + tall - 12)
        for k in range(int(one.tall / step) + 2):
            at = foot - k * step * unit
            if at > y + 60:
                page.line([(x, at), (x + wide, at)], 1.1, "deep", fade=0.38, z=0.4)
                written(f"{length(k * step, one.model.imperial)}{up}" if k else "its floor" if up else "0", x + 12, at - 7)
        return taken

    def graticule(self, page, x, y, wide, tall, unit, lies=None):
        """The frame of a map, black and white by turns, each piece a round distance long. lies: where the island begins, so that the pieces go by its grid."""
        for less, thick in (2, 1.4), (FRAME - 7, 1.4), (FRAME, 3.2):
            page.line([(x - less, y - less), (x + wide + less, y - less), (x + wide + less, y + tall + less), (x - less, y + tall + less)], thick, "land", closed=True, z=2)
        step = nice(max(self.islands[0].wide, self.islands[0].tall) / 7) * unit if lies else nice(wide / 11 / unit) * unit if unit else wide / 12
        near, far = 2, FRAME - 7
        for a, b, along in (x, x + wide, True), (y, y + tall, False):
            middle, n = lies[not along] if lies else (a + b) / 2, 0
            while middle - (n + 1) * step > a - step or middle + (n + 1) * step < b + step:
                n += 1
            for i in range(-n, n):
                if i % 2:
                    continue
                start, stop = max(a, middle + i * step), min(b, middle + (i + 1) * step)
                if stop - start < 14:
                    continue
                for edge in (0, 1):
                    if along:
                        page.panel(start, y - far if edge == 0 else y + tall + near, stop - start, far - near, "land", z=2)
                    else:
                        page.panel(x - far if edge == 0 else x + wide + near, start, far - near, stop - start, "land", z=2)

    def places(self, page, one, unit, sea, taken):
        """What has a name: the joints of a skeleton with paths between them, or else its separate things. sea: how far to the left and to the right there's room for those. taken: the boxes that
        other words lie in."""
        taken = list(taken)

        def written(text, x, y, style, colour, size, dot):
            """Words beside a place, on whichever side is free. One that finds no room is left out, as on any map."""
            wide = letters.width(text, page.style(style).face, size, page.style(style).spread)
            for a, b, align in (dot + 6, size * 0.34, "left"), (-dot - 6, size * 0.34, "right"), (0, -dot - 7, "middle"), (0, dot + size * 0.95, "middle"):
                left = x + a - {"left": 0, "right": wide, "middle": wide / 2}[align]
                box = left - 3, y + b - size * 0.8, left + wide + 3, y + b + size * 0.25
                if box[0] > sea[0] and box[2] < sea[1] and all(box[2] < o[0] or box[0] > o[2] or box[3] < o[1] or box[1] > o[3] for o in taken):
                    taken.append(box)
                    for rings in outlines(text, page.style(style).face, size, page.style(style).spread)[0]:  # a pale edge, so that they can be read on any ground
                        for ring in rings:
                            page.line([(left + px, y + b + py) for px, py in ring], 5.5, "town", closed=True, fade=0.82, z=2.9)
                    page.words(text, left, y + b, style, colour, size=size, z=3)
                    return True
            return False

        spots, large = one.land["places"], max(one.wide, one.tall) * unit > 520
        if not large:
            return
        for spot in spots:
            if spot["on"] is not None:
                a, b = one.put(spot["at"]), one.put(spots[spot["on"]]["at"])
                if math.dist(a, b) > 14:
                    page.line([a, b], 4.6, "land", fade=0.55, dash=(3, 9), z=2.1)
                    page.line([a, b], 3.0, "town", dash=(3, 9), z=2.2)
        done = set()
        for spot in sorted(spots, key=lambda spot: spot["on"] is not None):
            px, py = one.put(spot["at"])
            name = called(spot["name"])
            if any(px - 7 < o[2] and px + 7 > o[0] and py - 7 < o[3] and py + 7 > o[1] for o in taken) or name in done:
                continue
            taken.append((px - 7, py - 7, px + 7, py + 7))
            page.disc(px, py, 13, "land", z=2.4)
            page.disc(px, py, 7.5, "town", z=2.5)
            if name and written(name, px, py, "label", "land", 22, 7):
                done.add(name)

    def ferry(self, page, left, top, spots):
        """A line of dashes from each island to the next one beside it, or only to another version of the same thing where there are such."""
        for a, b in zip(spots, spots[1:]):
            begins = left + a.across + a.one.wide * a.unit + 12, top + a.down - a.one.tall * a.unit * 0.18
            ends = left + b.across - 12, top + b.down - b.one.tall * b.unit * 0.18
            if a.thing != b.thing or ends[0] - begins[0] < 40:
                continue
            bend = [(begins[0] + (ends[0] - begins[0]) * t, begins[1] + (ends[1] - begins[1]) * t + 26 * math.sin(math.pi * t)) for t in (k / 24 for k in range(25))]
            page.line(bend, 2.4, "type", dash=(9, 8), z=1.5)

    def named(self, page, spot, x, y, one_scale):
        model = spot.one.model
        size = (34 if spot.thing else 44) * fitting(page, [spot.name], "title", spot.room * page.style("title").size / (34 if spot.thing else 44)) / page.style("title").size
        page.words(cut(page, spot.name, "title", spot.room, size), x, y, "title", size=size, align="middle", z=3)
        says = ". ".join(filter(None, [not model.flat and " ".join(reaches(model)), model.credit]))
        for line in Words(says, "note", most=2).lines(page, spot.room)[0]:
            page.words(line, x, y + 32, "note", align="middle", z=3)
            y += 28
        if not self.same and not model.flat and spot.one.risen:
            page.words(f"A line every {length(spot.one.step, model.imperial)}", x, y + 34, "note", "land", align="middle", z=3)
        if not one_scale and not model.flat:
            self.bar(page, x - 90, y + 28 + 30 * (not self.same), 180, spot.unit, model)

    def bar(self, page, x, y, most, unit, model):
        """How long a round distance is on this map."""
        long = nice(most / 2.3 / unit)
        while 2 * long * unit > most:
            long = nice(long / 2.2)
        each = long * unit
        for k in range(4):
            page.panel(x + k * each / 2, y, each / 2, 7, "land" if k % 2 == 0 else "town", z=3)
        page.line([(x, y), (x + 2 * each, y), (x + 2 * each, y + 7), (x, y + 7)], 1.2, "land", closed=True, z=3)
        page.words("0", x, y + 28, "body", "land", size=19, align="middle", z=3)
        page.words(length(2 * long, model.imperial), x + 2 * each, y + 28, "body", "land", size=19, align="middle", z=3)

    def legend(self, page, x, y, wide, tall, one, unit):
        """The key: how far it is from line to line, the scale, and what was asked for."""
        imperial, narrow = one.model.imperial, wide < 900
        left, room = x + 48, wide - 96
        page.line([(left, y), (left + room, y)], 1.2, "land", fade=0.55, z=2)
        says = ["Every island has", "a scale of its own."]
        if self.same:
            says = [f"A line for every {length(one.step, imperial)}", "that it comes nearer to you" if one.view[1] < 60 else "that it rises"] if one.risen else ["It’s as flat", "as this paper."]
        for i, line in enumerate(says):
            page.words(line, left, y + 42 + 28 * i, "note", "land", z=3)
        if unit:
            self.bar(page, left + 6, y + 92, 220, unit, one.model)
        if narrow:
            self.said().put(page, left, y + 142, room)
        else:
            self.said().put(page, left + room * 0.38, y + 20, room * 0.62)


# --- the other sides ---------------------------------------------------------------------------------------------------------------------


def coasts(ask, model):
    """The other sides, named after the large map, because nobody knows which way a model that somebody made looks. From above it lies along its longer side."""
    front, up = facing(ask, model)
    side = (front + 90) % 360
    lies = fills(model.outline, front, 90)
    last = ("From above", (front if lies.wide >= lies.tall else side, 90)) if up < 60 else ("The near coast", (front, 0))
    return ("The right coast", (side, 0)), ("The far coast", ((front + 180) % 360, 0)), last


@figure("around", "The other coasts", "small maps, all at one scale: the same side in the colours of its heights, and the other sides", stages=("modelling", "camera"), look="atlas", edge=True,
        first=surveyed(lambda ask, model: [facing(ask, model), *(view for _, view in coasts(ask, model))]), needs=few("around"), settings=usual("around"))
def around(ask, models):
    if ask.sides:  # somebody named the sides they want to see
        return plainly("around", ask, models, 96, 60)
    return Spread(Stack(*[Insets(ask, model, len(models) > 1) for model in models], gap=22), EDGE, 0, 22)


class Insets(Box):
    """The heights and the other sides next to each other, each frame as wide as what's in it needs. All in one row, or in two where they'd get too small for that."""

    def __init__(self, ask, model, several):
        view = facing(ask, model)
        whole = [("The near coast" if view[1] < 60 else "From above", view)] * bool(ask.stage)  # which is the large map on every other page
        self.some = [("How near each part comes" if view[1] < 60 else "How high each part lies", Island(ask, model, view))] + [(says, Island(ask, model, one)) for says, one in (*whole, *coasts(ask, model))]
        self.name = model.name if several else ""

    def rows(self, wide):
        """Which stand side by side, and how long a metre is for them."""
        def fits(some, most):
            return min((wide - 22 * (len(some) - 1) - 104 * len(some)) / sum(one.wide for _, one in some), most / max(one.tall for _, one in some))

        ways = [[self.some], [self.some[:2], self.some[2:]]] if wide > 1000 else [[self.some[:2], self.some[2:]], [[one] for one in self.some]]
        units = [min(fits(row, (0.34 if wide > 1000 else 0.6) * wide) for row in rows) for rows in ways]
        i = 0 if units[0] * max(max(one.wide, one.tall) for _, one in self.some) > 0.165 * wide else 1
        return [(row, units[i]) for row in ways[i]]

    def high(self, row, unit):
        return max(one.tall for _, one in row) * unit + 158

    def tall(self, page, wide):
        return sum(self.high(*row) + 22 for row in self.rows(wide)) - 22 + 60 * bool(self.name)

    def put(self, page, x, y, wide):
        if self.name:
            size = min(44, fitting(page, [self.name], "title", wide))
            page.words(shortened(page, self.name, "title", wide, 1, size)[0], x, y + 36, "title", size=size)
            y += 60
        for row, unit in self.rows(wide):
            tall, a = self.high(row, unit), x
            spare = (wide - 22 * (len(row) - 1) - sum(one.wide * unit for _, one in row)) / len(row)
            more = max(0.0, 340 - row[0][1].wide * unit - spare) if row[0] is self.some[0] and len(row) > 1 else 0.0  # what the colours of the heights stand for needs so much
            for says, one in row:
                heights = one is self.some[0][1]
                each = one.wide * unit + spare + (more if heights else -more / (len(row) - 1 or 1))
                page.ground(a + 9, y + 9, each - 18, tall - 18, SEA, z=0.1)
                for less, thick in (0, 1.2), (9, 2.2):
                    page.line([(a + less, y + less), (a + each - less, y + less), (a + each - less, y + tall - less), (a + less, y + tall - less)], thick, "land", closed=True, z=2)
                middle = (max(two.tall for _, two in row) - one.tall) * unit / 2
                one.draw(page, a + (each - one.wide * unit) / 2, y + tall - 100 - middle, unit, 42, heights=heights)
                page.words(says, a + each / 2, y + tall - (54 if heights else 26), "note", "type", size=min(24, (each - 40) / max(letters.width(says, "mapitalic", 1), 1e-6)), align="middle", z=3)
                if heights:
                    self.band(page, a + each / 2, y + tall - 40, min(each - 210, 300), one)
                a += each + 22
            y += tall + 22

    @staticmethod
    def band(page, x, y, wide, one):
        """The colours of height, from its far side to what comes nearest."""
        for i, tint in enumerate(BANDS):
            page.panel(x - wide / 2 + i * wide / len(BANDS), y, wide / len(BANDS) + 0.5, 12, tint, z=2)
        page.line([(x - wide / 2, y), (x + wide / 2, y), (x + wide / 2, y + 12), (x - wide / 2, y + 12)], 1.2, "land", closed=True, z=3)
        far, near = (length(value, one.model.imperial) for value in (one.bands[0], one.bands[-1]))
        page.words(far, x - wide / 2 - 8, y + 12, "body", "land", size=17, align="right", z=3)
        page.words(near, x + wide / 2 + 8, y + 12, "body", "land", size=17, z=3)


# --- the numbers as mountains ------------------------------------------------------------------------------------------------------------


@figure("numbers", "Comparative heights", "each number as a mountain, the higher the more it asks of a machine, as old atlases compared the mountains of the world", look="atlas", edge=True)
def mountains(ask, models):
    if len(models) > 1:
        return plainly("numbers", ask, models, 96, 40, 40, sheet=("#d5e8ec", "#1f4c5c"))
    known = [number for number in models[0].numbers if number["state"] == "known"]
    high, flat = [number for number in known if number["load"] is not None], Pairs([(number["title"], number["said"]) for number in known if number["load"] is None], 380, colour="land")

    class Plate(Framed):
        def beside(self, wide):
            """How much of its width whatever isn't a mountain takes beside the ridge, where there are too few of those to fill it."""
            return 0.29 * wide if wide > 1000 and 0 < len(high) < 5 and flat.pairs else 0

        def tall(self, page, wide):
            ridges = (ridge_tall(high) + 40) * len(dealt(high, 9 if wide > 1000 else 4)) if high else 0
            if room := self.beside(wide):
                return 150 + max(ridges, flat.tall(page, room) + 20)
            return 150 + ridges + (flat.tall(page, wide - 100) + 56 if flat.pairs else 0)

        def put(self, page, x, y, wide):
            self.framed(page, x, y, wide, "Comparative heights", f"The higher a mountain, the more it asks of a machine. {ask.judged}")
            down, room = y + 150, self.beside(wide)
            for row in dealt(high, 9 if wide > 1000 else 4):
                ridge(page, row, x + 44, down, wide - 124 - (room + 40) * bool(room), ridge_tall(high))
                down += ridge_tall(high) + 40
            if room:
                flat.put(page, x + wide - 50 - room, down - 40 - flat.tall(page, room) + 14, room)  # its last line on the floor of the mountains
            else:
                flat.put(page, x + 50, down + 16, wide - 100)

    return Spread(Plate(), EDGE, 40, EDGE)


@figure("pairs", "What became of them", "for several things in the same versions: two mountains for each, as heavy as it was and as it is now", look="atlas", edge=True, needs=in_versions)
def pairs(ask, models):
    return Spread(Twins(ask, became(models)), EDGE, 40, EDGE)


class Framed(Box):
    """A plate of an atlas: a double line round it, and its name in the middle over what's on it."""

    def framed(self, page, x, y, wide, name, says):
        tall = self.tall(page, wide)
        for less, thick in (0, 3), (8, 1.2):
            page.line([(x + less, y + less), (x + wide - less, y + less), (x + wide - less, y + tall - less), (x + less, y + tall - less)], thick, "land", closed=True, z=2)
        page.words(name, x + wide / 2, y + 74, "title", "land", align="middle", tag="h2")
        page.words(Words(says, "note", most=1).lines(page, wide - 100)[0][0], x + wide / 2, y + 110, "note", "land", align="middle")


class Twins(Framed):
    """For several things in the same versions: two mountains for each, the pale one as heavy as it was and the other as heavy as it is now, and under them what became of it."""

    def __init__(self, ask, things):
        self.ask, self.things = ask, list(things.items())
        self.most = max([1.0, *(number["amount"] or 0 for _, some in self.things for number in some[0][2:4])])

    def rows(self, wide):
        each = max(1, min(4 if wide > 1000 else 2, len(self.things)))
        return [self.things[at : at + each] for at in range(0, len(self.things), each)]

    def tall(self, page, wide):
        return 150 + len(self.rows(wide)) * (HIGHEST + 214) + 16

    def put(self, page, x, y, wide):
        versions_ = [name for some in versions(self.ask.models).values() for name in some]
        what = self.things[0][1][0].what
        self.framed(page, x, y, wide, "What became of them", f"The pale mountain is “{versions_[0]}”, the other “{versions_[-1]}”. The higher, the more {what}.")
        base = y + 150
        for row in self.rows(wide):
            base += HIGHEST + 40
            each = (wide - 100) / len(row)
            for i, (thing, some) in enumerate(row):
                middle, luck = x + 50 + (i + 0.5) * each, chance(thing)
                for number, side in zip(some[0][2:4], (-1, 1)):
                    high = 34 + (HIGHEST - 34) * ((number["amount"] or 0) / self.most) ** 0.5
                    half, at = max(0.17 * each, 0.42 * high), middle + side * 0.115 * each
                    if side < 0:
                        line = [(at - half + 2 * half * t / 12, base - high * (1 - abs(t / 6 - 1)) * (1 + luck.uniform(-0.10, 0.06) * (0 < t < 12))) for t in range(13)]
                        page.shape([line], "#c9c1b4", z=3)
                        page.line(line, 1.4, "land", fade=0.55, z=3.1)
                    else:
                        peak(page, at, base, half, high, 0.5, number["load"] if number["load"] is not None else 0.4, luck, 4)
                    page.words(number["said"], at + side * 6, base - high - 10, "label", "land", size=22, align="middle", z=30)
                page.line([(middle - 0.47 * each, base), (middle + 0.47 * each, base)], 2, "land", z=30)
                page.words(Words(thing, "title", most=1, size=36).lines(page, 0.94 * each)[0][0], middle, base + 42, "title", "land", size=36, align="middle", z=30)
                for k, one in enumerate([one for one in some if one.lighter is not None][:4]):
                    page.words(Words(one.sentence, "note", most=1, size=22).lines(page, 0.95 * each)[0][0], middle, base + 74 + 27 * k, "note", "type" if one.lighter else "route", size=22, align="middle", z=30)
            base += 174


HIGHEST = 242  # how tall a mountain gets that's as heavy as can be


def ridge_tall(numbers):
    """How much room mountains take with the words over them, and at least as much as the line needs where heavy begins."""
    return 84 + 46 + max(0.72, *(number["load"] for number in numbers)) * (HIGHEST - 46)


def ridge(page, numbers, x, y, wide, tall):
    """Mountains side by side, the higher ones farther back, each under its name and its value."""
    base, most = y + tall, HIGHEST
    edge = 0.10 * wide / len(numbers)  # the outer ones reach over the ends of their places, so those lie farther in
    each = (wide - 2 * edge) / len(numbers)
    for share, says in (0, "light"), (1 / 3, "fair"), (2 / 3, "heavy"):
        down = base - (46 + share * (most - 46)) if share else base
        if share:
            page.line([(x, down), (x + wide, down)], 1.1, "land", fade=0.4, dash=(3, 7), z=0.2)
            page.words(says, x + wide + 22, down + 6, "note", "land", size=19, align="middle", z=2)
    luck, many = chance("range", len(numbers)), max(9, round(wide / 105))
    for k in range(many):  # a range far off, up to where the heaviest things stand, so that low ones look low
        high = (46 + (0.42 + 0.58 * luck.random()) * (most - 46)) * (0.86 + 0.14 * math.sin(k * 1.7))
        half, line = high * luck.uniform(0.62, 0.95), []
        middle = x + half + (wide - 2 * half) * (k + luck.uniform(0.3, 0.7)) / many
        for t in range(13):
            share = t / 12
            line.append((middle - half + 2 * half * share, base - high * (1 - abs(2 * share - 1)) * (1 + luck.uniform(-0.10, 0.06) * (0 < t < 12))))
        page.shape([line], ("#c9c1b4", "#d6cfc1", "#cdc8c4")[k % 3], fade=0.62, z=0.06 + 0.001 * k)
        tip = [p for p in line if p[1] < base - 0.76 * high]
        if len(tip) > 2 and high > 0.62 * most:
            page.shape([tip], "#f7f3ea", fade=0.8, z=0.0605 + 0.001 * k)
    for number, i in sorted(((number, i) for i, number in enumerate(numbers)), key=lambda pair: -pair[0]["load"]):
        load = number["load"]
        high, middle = 46 + load * (most - 46), x + edge + (i + 0.5) * each
        lean = 0.5 + 0.06 * math.sin(i * 2.3)
        half = max(min(each * 0.60, 1.5 * high + 40), high * 0.46)
        peak(page, middle, base, half, high, lean, load, chance(number["title"]), 10 - 9 * load)
        page.words(Words(number["said"], "label", most=1).lines(page, each * 1.1)[0][0], middle, base - high - 14, "label", "land", align="middle", z=30)
        for k, line in enumerate(reversed(Words(number["title"], "note", most=2, size=21, even=True).lines(page, each * 0.98)[0])):
            page.words(line, middle, base - high - 42 - 24 * k, "note", "land", size=21, align="middle", z=30)
    page.line([(x, base), (x + wide, base)], 2, "land", z=30)


def peak(page, x, base, half, high, lean, load, make, z):
    """One mountain: its outline broken as rock is, one side in the light and the other in the shade, green at its foot, and snow on it where the air is thin."""
    def broken(a, b, rough, deep=5):
        line = [a, b]
        for step in range(deep):
            out = [line[0]]
            for p, q in zip(line, line[1:]):
                much = rough * math.dist(p, q)
                out += [((p[0] + q[0]) / 2 + make.uniform(-much, much) * 0.5, (p[1] + q[1]) / 2 + make.uniform(-much, much)), q]
            line = out
        return line

    top = x + (lean - 0.5) * half * 0.5, base - high
    left, right = broken((x - half, base), top, 0.10), broken(top, (x + half, base), 0.10)
    foot = x + half * make.uniform(-0.12, 0.16), base
    crest = broken(top, foot, 0.20)
    tone = BANDS[min(len(BANDS) - 3, 1 + round(load * 5))]
    page.shape([left + right[1:]], tone, z=z)
    page.shape([crest + [(x + half, base)] + right[::-1][1:]], "#4a4468", fade=0.42, z=z + 0.01)
    for k in range(max(5, int(high / 11))):  # strokes that run down the slopes, as an engraver would draw them
        for side, line, much in (-1, left, 0.32), (1, right[::-1], 0.5):
            share = (k + 0.6) / max(5, int(high / 11))
            i = min(int(share * (len(line) - 1)), len(line) - 2)
            a = line[i]
            into = crest[min(int((1 - share) * (len(crest) - 1)), len(crest) - 1)]
            reach = make.uniform(0.25, 0.62)
            b = a[0] + (into[0] - a[0]) * reach + side * -2, min(base, a[1] + (base - a[1]) * make.uniform(0.18, 0.5) + 6)
            page.line([a, ((a[0] + b[0]) / 2 + side * 3, (a[1] + b[1]) / 2 - 3), b], 1.1, "land", fade=much, z=z + 0.02)
    if load > 0.5:
        deep = 0.16 + 0.32 * (load - 0.5)
        edge = lambda line: next(p for p in line if p[1] > base - high + deep * high)
        l, r = edge(left[::-1]), edge(right)
        zig = [l] + [(l[0] + (r[0] - l[0]) * t, max(l[1], r[1]) + (16 if k % 2 else -14) * (0.6 + 0.5 * make.random()) * high / 330) for k, t in enumerate((0.14, 0.27, 0.41, 0.55, 0.69, 0.83))] + [r]
        cap = [p for p in left if p[1] <= l[1]] + [p for p in right[1:] if p[1] <= r[1]] + zig[::-1]
        page.shape([cap], "#ffffff", z=z + 0.03)
        shade = [p for p in crest if p[1] <= max(l[1], r[1]) - 4] + [p for p in zig[4:]] + [p for p in right[1:] if p[1] <= r[1]][::-1] + [top]
        page.shape([shade], "#8f93b8", fade=0.5, z=z + 0.04)
    page.line(left + right[1:], 1.6, "land", z=z + 0.05)
    page.line(crest[: int(len(crest) * 0.72)], 1.2, "land", fade=0.7, z=z + 0.05)
