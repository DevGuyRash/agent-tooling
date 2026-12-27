"""Several comparisons at once, for things that come in the same versions. Two versions of a few things get a poster for each thing: both on a balance, where the heavier one sinks, over what
each number became. More of either stand in a table, a row for each thing and a column for each version.

Names say which model is which, with a slash between the thing and its version: "Lantern / Before" and "Lantern / After"."""
import math
from pathlib import Path

import looks
from paper import Box, Tile

import compare
from compare import cards
from compare.facing import face
from compare.kit import headed
from compare.tape import CHANGED, SAID, Tape, came_to
from figures import Live, figure
from figures.kit import Drawing, Gap, Grid, Stack, Words
from figures.numbers import bar, comes_out, cut, fitting, little, longest, same, seen_from, told_apart, turned

HERE = Path(__file__).resolve().parent
POSTERS = 10  # up to so many things get a poster each
TILT = 12, 46  # how many units a plate of the balance sinks for each doubling, and at most
BEAM = 42  # how far the beam lies under the plates


@figure("pairs", "Side by side", "several comparisons at once: both versions of each thing on a balance, and what every number became. Name them \"Lantern / Before\" and \"Lantern / After\"",
        live=lambda ask, models: Live((*cards.FILES, HERE / "pairs.js", HERE / "pairs.css"), dict(cards.told(ask, models), sets=numbered(models)), cards.pictures(ask, models)),
        first=face, needs=lambda ask, models: "" if compare.sets(models) else 'it takes several things in the same versions, named such as "Lantern / Before" and "Lantern / After"')
def pairs(ask, models):
    things = compare.sets(models)
    versions = list(dict.fromkeys(version for some in things.values() for version in some))
    posters = len(versions) == 2 and len(things) <= POSTERS
    says = "The one with more triangles sinks. Both are seen from the same place and made equally large." if posters else "In one row everybody is seen from the same place and made equally large."
    if any(getattr(model, "turn", 0) for model in models):
        says += " What was built facing another way is turned."
    if not posters:
        return Stack(headed("Side by side", says), Gap(26), Table(models, seen_from(ask), versions))
    return Stack(headed("Side by side", says), Gap(26), Posters([Poster(ask, thing, some, versions) for thing, some in things.items()], least=600 if len(things) > 2 else 1000, gap=20))


def numbered(models):
    """Which models are the versions of each thing, by their places among all of them."""
    place = {id(model): i for i, model in enumerate(models)}
    return {thing: [place[id(model)] for model in some.values()] for thing, some in compare.sets(models).items()}


class Posters(Grid):
    """Posters side by side. Those in one row are equally tall, and everything on them stands on one line."""

    def rows(self, wide):
        across = self.across(wide)
        for i, poster in enumerate(self.boxes):
            poster.row = self.boxes[i // across * across :][:across]
        return super().rows(wide)


class Poster(Box):
    """One thing in both its versions, in the colours that suit it."""

    def __init__(self, ask, thing, some, versions):
        self.thing, self.some, self.versions, self.view, self.row = thing, some, versions, seen_from(ask), [self]  # the last are those it stands in a row with
        self.tape = Tape({thing: some}, versions)
        self.wears = looks.dress([[tuple(pair) for pair in model.told["colours"]] for model in some.values()], ask.letters, thing)
        amounts = [next((number["value"] or 0 for number in some[version].numbers if number["name"] == "triangles"), 0) if version in some else 0 for version in versions]
        self.tilt = max(-TILT[1], min(TILT[1], TILT[0] * math.log2(amounts[1] / amounts[0]))) if all(amounts) else 0.0  # to the right where that one's heavier

    @staticmethod
    def sizes(wide):
        """How large the name is, how wide and how tall a model may get, and how far everything keeps from the edges."""
        return (64, wide * 0.36, 400, 40) if wide > 1000 else (46, wide * 0.42, 270, 20)

    def stands(self, wide):
        """How far down the middle of the balance is."""
        return max(poster.reaches(wide) for poster in self.row)

    def reaches(self, wide):
        """How much room the name takes with the taller of the two under it, however far that's lifted."""
        name, across, tall, pad = self.sizes(wide)
        lifts = [comes_out(model, self.view, across, tall)[1] - self.tilt * (1 if version == self.versions[1] else -1) for version, model in self.some.items()]
        return pad + name * 1.25 + max(lifts)

    def tall(self, page, wide):
        return self.stands(wide) + self.sinks() + BEAM + 70 + max(poster.tape.tall(page, wide - 2 * self.sizes(wide)[3]) for poster in self.row) + self.sizes(wide)[3] * 0.8

    def sinks(self):
        return max(abs(poster.tilt) for poster in self.row)

    def put(self, page, x, y, wide):
        high = self.tall(page, wide)
        Tile(Drawing(high, self.draw), self.wears, wide / high).put(page, x, y, wide)

    def draw(self, page, x, y, wide, high):
        name, across, tall, pad = self.sizes(wide)
        middle, floor = x + wide / 2, y + self.stands(wide)
        page.words(self.thing, middle, y + pad * 0.6 + name, "title", size=fitting(page, [self.thing], "title", wide - 2 * pad, least=0.3) * name / page.style("title").size, align="middle")
        ends = [(x + wide * share, floor + self.tilt * way) for share, way in ((0.25, -1), (0.75, 1))]  # a plate under each, and the beam that joins them under that
        page.line([(at, down + BEAM) for at, down in ends], 4, "ink")
        page.shape([[(middle, floor + BEAM), (middle - 17, floor + BEAM + 32), (middle + 17, floor + BEAM + 32)]], "ink")
        for at, down in ends:
            page.line([(at, down), (at, down + BEAM)], 4, "ink")
            page.panel(at - wide * 0.17, down, wide * 0.34, 5, "ink", corner=2.5)
        size = fitting(page, self.versions, "label", wide * 0.4)
        for (at, down), version in zip(ends, self.versions):
            if version in self.some:
                little(page, self.some[version], self.view, at, down, across, tall)
            else:
                page.words("not here", at, down - 20, "note", align="middle")
            page.words(version, at, floor + self.sinks() + BEAM + 48, "label", size=size, align="middle")
        self.tape.put(page, x + pad, floor + self.sinks() + BEAM + 70, wide - 2 * pad)


class Table(Box):
    """A row for each thing and a column for each of its versions, what changed at the end of every row, and what that comes to at the foot."""

    HEAD, ROOM = 54, 44  # units over the first row, and between two rows

    def __init__(self, models, view, versions):
        self.sets, self.view, self.versions = compare.sets(models), view, versions
        apart, alike = told_apart(models)
        self.rows = {row[0]["name"]: dict(zip(map(id, models), row)) for row in apart + alike}
        self.main = next((name for name in SAID if name in self.rows), None)

    def widths(self, wide):
        """How much room a thing's name takes, a picture, and what changed. On a phone's page the name stands over the pictures and what changed under them."""
        if wide < 1000:
            return 0, wide / len(self.versions), 0
        names_, end = 230, 370
        return names_, (wide - names_ - end) / len(self.versions), end

    def high(self, thing, wide):
        """How tall the pictures of a row get: as tall as the tallest of them where it fits its place."""
        place = self.widths(wide)[1]
        return max(comes_out(model, self.view, *self.room(place))[1] for model in self.sets[thing].values())

    @staticmethod
    def room(place):
        """How wide and how tall one of them may get."""
        return place * 0.86, min(place, 330) * 0.86

    def changes(self, some):
        """What became of the numbers from the first version to the last, as (what's said of one, its colour). What most depends on comes first."""
        if self.versions[0] not in some or self.versions[-1] not in some:
            return []
        every = {**SAID, **CHANGED}
        ends = [[self.rows[name][id(some[version])] for version in (self.versions[0], self.versions[-1])] for name in every if name in self.rows]
        what = lambda said, last: {"none before": f"{last['said']} {every[last['name']]}, none before", "none any more": f"no {every[last['name']]} any more"}.get(said) or (said if last["name"] == "size" else f"{said} {every[last['name']]}")
        return [(what(said, last), turned(first, last)) for first, last in ends if (said := came_to(first, last)) not in ("", "the same") and (last["name"] in SAID or not same([first, last]))]

    def row(self, page, thing, wide):
        """How tall a row is, with the words under its pictures."""
        said, body = len(self.changes(self.sets[thing])) * 34 + 14, self.high(thing, wide) + 62
        return max(body, said + 20) if self.widths(wide)[2] else 52 + body + said

    def tall(self, page, wide):
        return self.HEAD + sum(self.row(page, thing, wide) + self.ROOM for thing in self.sets) + 74

    def put(self, page, x, y, wide):
        names_, place, end = self.widths(wide)
        for i, version in enumerate(self.versions):
            Words(version, "label", "type", align="middle", most=1).put(page, x + names_ + i * place, y, place - 14)
        if end and len(self.versions) > 2:
            Words(f"{self.versions[-1]} beside {self.versions[0]}", "label", "type", most=1).put(page, x + wide - end + 24, y, end - 24)
        y += self.HEAD
        every = [self.changes(some) for some in self.sets.values()]
        large = fitting(page, [word for thing in self.sets for word in thing.split()], "figure", names_ - 24) if end else None  # so that no name has to be broken
        first = fitting(page, [some[0][0] for some in every if some], "figure", (end or wide) - 24)
        size = min(first, fitting(page, [text for some in every for text, _ in some[1:]], "label", (end or wide) - 24))
        for (thing, some), told in zip(self.sets.items(), every):
            tall = self.row(page, thing, wide)
            page.line([(x, y), (x + wide, y)], 1.5)
            floor = y + 14 + (0 if end else 52) + self.high(thing, wide)
            name = Words(thing, "figure" if end else "label", most=3 if end else 1, size=large)
            name.put(page, x, floor - name.tall(page, names_ - 24) if end else y + 14, (names_ or wide) - 24)
            most = longest([self.rows[self.main][id(model)] for model in some.values()]) if self.main else 0
            for i, version in enumerate(self.versions):
                left = x + names_ + i * place
                if version in some:
                    self.stand(page, some[version], left, floor, place, most)
                else:
                    page.words("not here", left + place / 2, floor, "note", align="middle")
            down = floor + 16 - 34 * len(told) if end else floor + 62
            for i, (text, colour) in enumerate(told):
                page.words(text, x + wide - end + 24 if end else x, down + (24 if i else 26), "figure" if not i else "label", colour, size=size if i else first)
                down += 34 if i else 48
            y += tall + self.ROOM
        self.foot(page, x, y, wide)

    def stand(self, page, model, left, floor, place, most):
        """One version, on a bar that says how heavy it is beside the others, over the number that says so."""
        little(page, model, self.view, left + place / 2, floor, *self.room(place))
        number = self.main and self.rows[self.main][id(model)]
        if number:
            if most and number["amount"]:
                page.panel(left + place * 0.07, floor + 10, max(4, place * 0.86 * number["amount"] / most), 6, bar(page, number), corner=3)
            page.words(cut(page, f"{number['said']} {SAID[self.main]}", "note", place * 0.94), left + place / 2, floor + 46, "note", "ink", align="middle")

    def foot(self, page, x, y, wide):
        """What each version comes to, over all the things that every version has."""
        names_, place, end = self.widths(wide)
        page.line([(x, y), (x + wide, y)], 1.5)
        rows = [sides for sides in Tape(self.sets, self.versions).rows if sides[0]["name"] == self.main]
        if not rows or len(self.sets) < 2:
            return
        if end:
            page.words("All together", x, y + 42, "label")
        for i, side in enumerate(rows[0]):
            page.words(side["said"], x + names_ + (i + 0.5) * place, y + 42, "label", align="middle")
        said = came_to(rows[0][0], rows[0][-1])
        if end and said:
            text = f"{said} {SAID[self.main]}"
            page.words(text, x + wide - end + 24, y + 42, "label", size=fitting(page, [text], "label", end - 24))
