"""Everybody in one photograph, for a page with more models than fit side by side. What's larger looks larger: the small ones stand in front, and the giants at the back. Several things
in the same versions stand in as many camps, side by side, each over what it comes to."""
import hashlib

from facts.say import length
from paper import type as letters

import compare
from compare.facing import face
from compare.kit import Opens
from compare.tape import Tape
from figures import figure
from figures.kit import Drawing, Gap, Grid, Stack, Words, feel, stand
from figures.numbers import aimed, fitting, introduced, named_across, pointing, reaches, seen_from, told_apart, total

LARGEST = 0.42  # how large the largest may get, as a share of the width
HIDDEN = 0.34  # how much of somebody may be hidden by those in front
AIR = 0.16  # how much room there is beside each, as a share of how wide it is
FULL = 0.50, 1.05  # how tall the crowd gets as a share of the page's width, on a wide page and on a phone's
ABREAST = 3  # so many stand in one row whatever their size, since the name over them can be made of theirs, and "Before & After" says which is which
SEEN = 0.86  # how much of the name shows above the tallest


@figure("crowd", "", "every model in one photograph by its true size, in front of the name they share, with what they come to all together", edge=True, live=pointing, first=face, flat=True,
        settings=dict(sizes=(0.34, "how much of the difference in size shows. At 0.34 what's a thousand times as long looks ten times as long, as if it stood that much farther away. 0 makes all equally large, and 1 "
                                   "is the bare truth")),
        needs=lambda ask, models: "" if len(models) > 1 else "it takes more than one model")
def crowd(ask, models):
    view, things = seen_from(ask), compare.sets(models)
    camps = list(dict.fromkeys(version for some in things.values() for version in some)) if things else [""]
    people = [Person(thing, some, view) for thing, some in things.items()] if things else [Person(model.name, {"": model}, view) for model in models]
    solid = [one.long for one in people if not any(model.flat for model in one.some.values())]
    for one in people:
        if any(model.flat for model in one.some.values()):  # a drawing has no size of its own, so it's as large as what's in the middle
            one.long = sorted(solid)[len(solid) // 2] if solid else one.long
    for i, one in enumerate(people):  # a few stand as they were named. Many stand in any order but that of their sizes
        one.turn = i if len(people) <= compare.FEW else hashlib.sha256(one.name.encode()).digest()
    people.sort(key=lambda one: (-one.long, one.name))  # the largest stand at the back, so they're placed first
    foot = Stack(Names(camps), Gap(18), Tape(things, camps)) if things else summary([model for model in models if not model.flat])
    foot = Stack(ask.words and Words(f"“{ask.words}”", "lead", even=True, most=4), ask.words and Gap(40), foot)

    def crowded(wide):
        """How wide one camp is, and where everybody stands in it."""
        each = wide / len(camps) - 40 * (len(camps) > 1)
        full = FULL[wide < 1000] * (1 if len(camps) == 1 else 1.15 if wide > 1000 else 0.62) * each
        if ask.window:  # all of them are on the first screen
            full = min(full, ask.window * ask.wide - title(ask.paper, wide)[1] * SEEN - 60)
        return each, arranged(people, each, full, ask.of("crowd").sizes)

    def title(page, wide):
        name, size = named_across(page, ask.title, wide, 0.18 if ask.window and wide > 1000 else 0.27)
        return (name, size), wide * 0.045 + letters.face(page.style("name").face).capital * size

    def height(wide):
        _, (_, tall) = crowded(wide)
        return title(ask.paper, wide)[1] * SEEN + tall + 60 + foot.tall(ask.paper, wide)

    def draw(page, x, y, wide, tall):
        (each, (placed, over)), ((name, size), base) = crowded(wide), title(page, wide)
        page.words(name, x + wide / 2, y + base, "name", size=size, align="middle", z=-1, tag="h1")
        floor = y + base * SEEN + over
        for i, version in enumerate(camps):
            for one, along, up, large in placed:  # from the back to the front
                one.stand(page, version, x + (i + 0.5) * wide / len(camps) - each / 2 + along, floor - up, large)
        foot.put(page, x, floor + 60, wide)

    return Opens(Drawing(height, draw))


class Person:
    """One place in the photograph: a model, or a thing in each of its versions, which all come out equally large there."""

    def __init__(self, name, some, view):
        self.name, self.view, self.some = name, view, some
        self.boxes = {version: reaches(model, view) for version, model in some.items()}
        sizes = [(right - left, top - foot) for left, foot, right, top in self.boxes.values()]
        self.long = sorted(max(size) for size in sizes)[len(sizes) // 2]  # metres
        self.wide, self.tall = (max(size[i] / max(size) for size in sizes) for i in (0, 1))  # beside its longer side
        self.turn = 0  # where it comes among those in its row

    def stand(self, page, version, middle, foot, large):
        """middle, foot: where on the page the middle of it and its lowest point come to. large: how long its longer side gets there."""
        if version in self.some:
            model, box = self.some[version], self.boxes[version]
            unit = large / max(box[2] - box[0], box[3] - box[1])
            stand(page, model, middle - (box[0] + box[2]) / 2 * unit, foot + box[1] * unit, unit, *aimed(model, self.view), 0.0 if model.flat else feel(model), says=introduced(model), shade=large > 26)


def arranged(people, wide, full, sizes):
    """Where everybody stands, as (who, how far along, how far up, how large) from the back to the front, and how tall that is. They get as large as they can while the whole of it
    isn't taller than that. people: the largest first. sizes: how much of their difference in size shows, see above."""
    low, high, best = 1.0, LARGEST * wide, None
    for _ in range(12):
        size = (low + high) / 2  # of the largest
        placed, tall = rowed(people, wide, size, sizes)
        if tall <= full and (len(people) > ABREAST or sum(one.wide * size * (one.long / people[0].long) ** sizes for one in people) * (1 + AIR) <= wide):
            low, best = size, (placed, tall)
        else:
            high = size
    return best or rowed(people, wide, low, sizes)


def rowed(people, wide, size, sizes):
    """The same with the largest so large. The rows are filled from the back, so that the first one is left with a few of the smallest. Then each is moved up from the front, just far
    enough to be seen over those before it."""
    rows, used = [[]], 0.0
    for one in people:
        large = size * (one.long / people[0].long) ** sizes
        room = one.wide * large * (1 + AIR)
        if rows[-1] and used + room > wide:
            rows.append([])
            used = 0.0
        rows[-1].append((one, large, room))
        used += room
    columns, out = 160, []
    heads, floors = [0.0] * columns, [-1.0] * columns  # how far up those in front reach there, and stand
    for row in reversed(rows):
        spare = (wide - sum(room for *_, room in row)) / len(row)
        along, placed = 0.0, []
        for one, large, room in sorted(row, key=lambda place: place[0].turn):
            half, middle = one.wide * large / 2, along + (spare + room) / 2
            span = range(max(0, int((middle - half * 0.86) / wide * columns)), min(columns, int((middle + half * 0.86) / wide * columns) + 1))
            tall = one.tall * large
            up = max(0.0, max(heads[i] for i in span) - HIDDEN * tall, max(floors[i] for i in span) + 1)
            placed.append((one, middle, up, large, span, tall))
            along += room + spare
        for one, middle, up, large, span, tall in placed:
            for i in span:
                heads[i], floors[i] = max(heads[i], up + tall), max(floors[i], up)
            out.append((one, middle, up, large))
    return sorted(out, key=lambda place: -place[2]), max(up + one.tall * large for one, _, up, large in out)


class Names(Drawing):
    """What each camp is called, under it."""

    def __init__(self, camps):
        def draw(page, x, y, wide, tall):
            size = fitting(page, camps, "figure", wide / len(camps) - 30)
            for i, name in enumerate(camps):
                page.words(name, x + (i + 0.5) * wide / len(camps), y + 34, "figure", size=size, align="middle")

        super().__init__(44, draw)


def summary(models):
    """What they come to all together, in the few numbers that say most, and which of them are the smallest and the largest."""
    if not models:
        return Stack()  # they're all drawings
    apart, alike = told_apart(models)
    rows = {row[0]["name"]: row for row in apart + alike}
    said = []
    for name, what in ("triangles", "triangles all together"), ("memory", "of texture memory"), ("draws", "draw calls"):
        if name in rows and total(rows[name]):
            said.append((total(rows[name]), what))
    low, high = (edge(models, key=lambda model: max(model.size)) for edge in (min, max))
    ends = [length(max(model.size), model.imperial) for model in (low, high)]
    if ends[0] != ends[1]:
        said.append((" to ".join(ends), f"along the longest side, from {low.name} to {high.name}"))

    def figure_(text):
        """One of them, written as large as all of them can be."""

        def draw(page, x, y, wide, tall):
            page.line([(x, y), (x + wide, y)], 1.5)
            page.words(text, x, y + 48, "figure", size=fitting(page, [one for one, _ in said], "figure", wide))

        return Drawing(58, draw)

    return Grid([Stack(figure_(text), Words(what, "note", most=3)) for text, what in said], least=290, gap=48, below=26)
