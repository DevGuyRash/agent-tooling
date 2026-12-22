"""Boxes and words that more than one of these looks needs. Plain Python."""
import math
import re
from typing import NamedTuple

from facts.say import length
import joined
import looks

from figures import FIGURES, figure
from figures.cover import BAR, ROW, key_rows
from figures.kit import HERO, HUE, Turned, Words, feel, grade, stand, strip
from figures.numbers import told_apart
from looks.drawing.fitting import fills, lies
from paper import Band, Box
from paper import type as letters


class Spread(Box):
    """What reaches the edges of the page and brings its own margins, so that the next one can come as near as it likes. side: how wide they are on a page 1600 wide, and less on a
    narrower one. over, under: how much room there is above and below."""

    def __init__(self, box, side=50, over=0, under=0):
        self.box, self.side, self.over, self.under = box, side, over, under

    def edge(self, wide):
        return round(self.side * min(1, wide / 1600) ** 0.5)

    def tall(self, page, wide):
        return self.over + self.box.tall(page, wide - 2 * self.edge(wide)) + self.under

    def put(self, page, x, y, wide):
        self.box.put(page, x + self.edge(wide), y + self.over, wide - 2 * self.edge(wide))


class Pairs(Box):
    """What things are called and what they come to, in as many columns as there's room for, each read from the top down. A value that's too long to stand beside its name goes on under
    it, so nothing is cut off, and colours are shown as what they are. dotted: whether what leads from one to the next is a row of dots and not a thin line."""

    def __init__(self, pairs, least=400, gap=56, name="note", value="label", colour="ink", dotted=False, step=46):
        self.pairs, self.least, self.gap, self.name, self.value, self.colour, self.dotted, self.step = pairs, least, gap, name, value, colour, dotted, step

    def columns(self, page, wide):
        """Every column as its rows, each as (name, lines of its value, whether those stand beside it), and how wide they are."""
        many = max(1, min(len(self.pairs), int((wide + self.gap) / (self.least + self.gap))))
        each = (wide - self.gap * (many - 1)) / many
        name, value = page.style(self.name), page.style(self.value)
        rows = []
        for title, said in self.pairs:
            beside = len(HUE.findall(said)) > 1 or letters.width(title, name.face, name.size, name.spread) + letters.width(said, value.face, value.size, value.spread) + 24 <= each
            rows.append((title, [said] if beside else Words(said, self.value).lines(page, each)[0], beside))
        high = [self.high(row) for row in rows]
        out, filled, share = [[]], 0.0, sum(high) / many
        for row, tall in zip(rows, high):
            if len(out) < many and out[-1] and filled + tall / 2 > share * len(out):
                out.append([])
            out[-1].append(row)
            filled += tall
        return out, each

    def high(self, row):
        _, lines, beside = row
        return self.step + (0 if beside else 30 * len(lines))

    def tall(self, page, wide):
        return max(sum(map(self.high, column)) for column in self.columns(page, wide)[0]) if self.pairs else 0

    def put(self, page, x, y, wide):
        columns, each = self.columns(page, wide)
        for column in columns if self.pairs else []:
            down = y
            for row in column:
                title, lines, beside = row
                page.words(title, x, down + 30, self.name, self.colour)
                hues = len(HUE.findall(lines[0])) > 1
                if hues:
                    strip(page, lines[0], x + 0.4 * each, down + 13, 0.6 * each, 20)
                for i, line in enumerate(() if hues else lines):
                    page.words(line, x + each, down + 30 + (0 if beside else 30 * (i + 1)), self.value, self.colour, align="right")
                down += self.high(row)
                if self.dotted:
                    for k in range(int(each // 12)):
                        page.disc(x + 4 + 12 * k, down - 5, 1.8, self.colour, fade=0.35, z=1)
                else:
                    page.line([(x, down - 4), (x + each, down - 4)], 1, self.colour, fade=0.3)
            x += each + self.gap


def mounted(page, model, x, y, wide, tall, card="#ffffff", line="#1c1d21", thick=3, z=1.5):
    """A flat picture on a card of its own, as large as it fits between these edges. Gives back where the card is, as (left, top, right, foot)."""
    unit = min(wide / model.size[0], tall / model.size[2])
    across, high = model.size[0] * unit, model.size[2] * unit
    left, top, edge = x + (wide - across) / 2, y + (tall - high) / 2, 0.03 * min(across, high)
    ring = [(left, top), (left + across, top), (left + across, top + high), (left, top + high)]
    page.shape([ring], card, z=z)
    page.picture(model.file, left + edge, top + edge, across - 2 * edge, high - 2 * edge, z=z + 0.01, says=model.name)
    page.line(ring, thick, line, closed=True, z=z + 0.02)
    return left, top, left + across, top + high


def few(name, needs=None, most=4, things=0):
    """Leaves a part that takes a row for each model off a ready-made page of more than it has room for. Whoever asks for that part by its name gets it for all of them. things: how many
    things there may be where they come in the same versions, and the part has only one place for each thing."""

    def lacks(ask, models):
        if len(models) > most and name not in ask.parts and not 0 < len(versions(models)) <= things:
            return f"there are more than {most} models. --parts {name} shows it for all of them"
        return needs(ask, models) if needs else ""

    return lacks


def versions(models):
    """{a thing: {a version: the model}} for several things in the same versions, the way compare/ reads it out of their names, or nothing where they aren't such things."""
    ways = joined.library("compare")
    return ways.sets([model for model in models if not model.flat]) if ways else {}


class Became(NamedTuple):
    """What became of one number from the first version of a thing to the last. lighter: whether that's less of it, or nothing where neither is more."""

    name: str
    what: str  # how it's called in a sentence
    before: dict
    after: dict
    said: str
    lighter: object

    @property
    def sentence(self):
        """As a sentence would have it: "29% fewer triangles", or "4.54 MB of texture memory, none before"."""
        return {"none before": f"{self.after['said']} {self.what}, none before", "none any more": f"no {self.what} any more", "the same": f"the same {self.what}"}.get(self.said, f"{self.said} {self.what}")


def became(models):
    """What became of several things in the same versions, as {a thing: its numbers as Became}, what weighs most first. A thing with only one version isn't among them."""
    tape, things = joined.library("compare.tape"), versions(models)
    if not tape or not things:
        return {}
    solid, out = [model for model in models if not model.flat], {}
    apart, alike = told_apart(solid)
    rows = {row[0]["name"]: {id(model): number for model, number in zip(solid, row)} for row in apart + alike}
    for thing, some in things.items():
        first, *_, last = [*some.values(), None][:-1] if len(some) > 1 else (None, None)
        if first:
            ends = [(name, what, rows[name][id(first)], rows[name][id(last)]) for name, what in tape.SAID.items() if name in rows]
            out[thing] = [Became(name, what, a, b, tape.came_to(a, b) or "the same", None if (a["amount"] or 0) == (b["amount"] or 0) else (b["amount"] or 0) < (a["amount"] or 0)) for name, what, a, b in ends]
    return out


class InHand(Box):
    """The model itself, as it is in a game, for whoever has the page in a browser to take hold of and turn. On a picture there's nothing to take hold of, so it's left out there."""

    def __init__(self, ask, model, over=30, under=0):
        self.model, self.over, self.under = model, over, under
        self.around, self.up = ask.view or HERO
        self.far = feel(model)
        self.box = fills(model.outline, self.around, max(self.up, 4), self.far)

    @staticmethod
    def there(ask, models):
        return bool(ask.window) and len(models) == 1 and not models[0].flat

    def plan(self, wide):
        """How large it is, and how much the keys under it take."""
        return self.box.fit(0.72 * wide, 0.40 * wide if wide > 1000 else 0.80 * wide), BAR[wide > 1000] + ROW * (key_rows(self.model) - 1) * (wide < 1000)

    def tall(self, page, wide):
        unit, keys = self.plan(wide)
        return self.over + self.box.tall * unit + 24 + keys + self.under

    def put(self, page, x, y, wide):
        unit, keys = self.plan(wide)
        lowest = y + self.over + self.box.tall * unit
        low = lowest + 24
        stand(page, self.model, x + wide / 2 - self.box.middle * unit, lowest + self.box.foot * unit, unit, self.around, max(self.up, 4), self.far, live=Turned(low + 8, (x, y, x + wide, low + keys), low))


def opens(look):
    """Has a look's cover open the pages about several models as well, which other looks begin with one photograph of all of them, or with two versions cut down the middle."""
    cover = FIGURES["cover"][look]
    for other, says, needs in (("crowd", "every model on this look's cover", None), ("halves", "both versions on this look's cover", lambda ask, models: "" if len(models) == 2 else "it takes two versions of one thing")):
        figure(other, "", says, look=look, edge=cover.edge, first=cover.first, live=cover.live, reads=cover.reads, flat=cover.flat, needs=needs)(cover.draw)


def in_versions(ask, models):
    return "" if versions(models) else 'it takes several things in the same versions, named such as "Lantern / Before" and "Lantern / After"'


def arranged(ask, models, narrow=False):
    """The rows that models stand in on a cover. Each is a list of groups, and those are (a thing, [(a model, what it's called there)]). The versions of one thing stay together, two
    things to a row. Whatever isn't that stands in a group without a name. narrow: for a phone, where no more than two or one thing fit side by side."""
    things = versions(models)
    if not things:
        rows = [1] * len(models) if narrow and len(models) < 3 else [min(2, len(models) - at) for at in range(0, len(models), 2)] if narrow else ask.rows(len(models))
        return [[("", [(model, model.name) for model in models[sum(rows[:i]) : sum(rows[: i + 1])]])] for i in range(len(rows))]
    groups = [(thing, [(model, version) for version, model in some.items()]) for thing, some in things.items()]
    each = 1 if narrow or max(len(some) for _, some in groups) > 2 else 2
    flat = [("", [(model, model.name)]) for model in models if model.flat]
    return [groups[at : at + each] for at in range(0, len(groups), each)] + [flat[at : at + 4] for at in range(0, len(flat), 4)]


def faced(ask, models, works, prints):
    """For @figure(first=...): turns versions that were built facing another way than the first of them, so that all show the same side."""
    if versions(models):
        joined.library("compare.facing").face(ask, [model for model in models if not model.flat], works, prints)


def seen(ask, model):
    """From where a model is seen on a cover: from the side that says most about the first of them, or from farther round where it was built facing another way."""
    around, up = ask.view or HERO
    return around + getattr(model, "turn", 0), up


class Sheet(Band):
    """The band that the numbers of several models lie on, in colours of this look's own. Other looks turn light into dark there. ground, kind: what it's made of, and what its
    headings are painted in. edge: how thick a line goes along its top and its foot."""

    def __init__(self, band, ground, kind, edge=0):
        super().__init__(band.box, band.sheet, band.over, band.under)
        self.made, self.edge = (ground, kind), edge

    def put(self, page, x, y, wide):
        page.wears.sheets[self.sheet] = looks.look(*self.made, page.wears.styles, [])
        super().put(page, x, y, wide)
        for down in (y, y + self.tall(page, wide)) if self.edge else ():
            page.line([(0, down), (page.wide, down)], self.edge, "#17121c", z=-8)


def dealt(some, most):
    """What goes side by side in each row, when no more than so many fit: about as many in every one, so that the last isn't left with a hole."""
    rows = math.ceil(len(some) / most)
    ends = [len(some) // rows * r + min(r, len(some) % rows) for r in range(rows + 1)] if rows else [0]
    return [some[a:b] for a, b in zip(ends, ends[1:])]


def painted(model):
    """What a model is painted with, as [(a colour, how much of it that is)]: what stands on its own pictures, where somebody has counted that, or else what's seen of it in the light."""
    told = next((number["said"] for number in model.numbers if number["name"] == "colours" and number["state"] == "known"), "")
    own = [(tint, float(share) / 100) for tint, share in HUE.findall(told)]
    return own or [tuple(pair) for pair in model.told["colours"]]


def usual(name):
    """What can be set about a part in any other look, for one of this look's own that sometimes comes as it is there: see plainly()."""
    joined.library(f"figures.{name}")
    return FIGURES[name][""].settings


def plainly(name, ask, models, *room, sheet=None):
    """A part as it is in any other look, for what this one has no drawing of. room: what Spread is told. sheet: what Sheet is told, where the part lies on one."""
    box = FIGURES[name][""].draw(ask, models)
    return Spread(Sheet(box, *sheet) if sheet and isinstance(box, Band) else box, *room)


def moving(ask, models):
    return "" if any(model.clips for model in models) else "nothing in it moves"


def level(number):
    """Which of five steps from light work to heavy a number that can be judged is on, from 0 to 4."""
    return int(grade(number["load"]).removeprefix("grade"))


def reaches(model):
    """How large a model is in one length, and which that is: how tall it stands, or how long it is where it lies flat."""
    return (length(max(model.size[:2]), model.imperial), "long") if lies(model.size) else (model.tall, "tall")


def far(metres, imperial=False):
    """A length without the noughts that a round one doesn't need."""
    return re.sub(r"\.0+(?= )", "", length(metres, imperial))
