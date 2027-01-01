"""The numbers, for one model or for any number of them. How they're shown goes by what somebody wants to know:

    one            how heavy it is: a line for each number, set large, on a scale from light to heavy
    two            what became of each number: both of them, and how much more or less the second is
    up to six      which one to take: a column for each, with bars that are as long as the numbers are large
    up to forty    which ones to do something about: a line for each, the heaviest first
    more           what it looks like as a whole: how each number spreads, from the lightest through the one in the middle to the heaviest

Whatever is the same for all of them is said once, so that only what tells them apart takes up room, and what nothing can tell is said by its reason. A bar that's half as long is half as
much. A number's colour says how heavy it is, and that of a change which way it went.
"""
from itertools import groupby
import math
from pathlib import Path
import re

import compare
from compare.held import hold
from facts.say import length
import joined
from looks import contrast
from paper import Band, Box
from paper import type as letters

from . import Live, figure
from .kit import HERO, HUE, Drawing, Gap, Grid, Stack, Words, bounds, feel, grade, heading, line, stand, strip

FEW = 9  # as many as fit as large cards. Past that the ones that say most are large, and the rest are in lists
FIRST = "size", "triangles", "memory", "draws", "bones", "clips"  # the ones that say most
SIDE_BY_SIDE, LINES = 6, 40  # how many models get a column each, and how many a line each
CLOSE, LARGE = 9, 6  # rows of numbers that still get all the room they like, and how many do where there are more. The rest stand closer together
STAGED = 14  # and more than so many are put under the stages of the work that they belong to
NAMED = 5  # how many of the heaviest are named
KINDS = 6  # a number that comes in no more kinds than this is counted by kind
ADD_UP = "triangles", "draws", "memory", "file"  # what a game has to carry all of, when all of them are there at once
NAMES = 330  # units that what a number means takes up, where it stands to the left


def pointing(ask, models):
    """For a part with small pictures of several models: in a browser whoever points at one is told who it is, and a click opens it where the page knows more about it."""
    here = Path(__file__).resolve().parents[1] / "compare"
    return Live(tuple(here / name for name in ("cards.js", "cards.css", "names.js", "names.css")) if len(models) > 1 else ())


@figure("numbers", "The numbers", "what it asks of a machine and what it's made of, on a scale from light to heavy, for one model or for any number of them", stages=(), live=pointing, first=hold)
def numbers(ask, models):
    order, body, reasons = "", None, lacking(models)
    if len(models) == 1:
        body = one([number for number in longwise(models[0]) if number["state"] == "known"])
    else:
        rows, alike = told_apart(models)
        if rows and len(models) <= SIDE_BY_SIDE:
            body = Columns(models, rows, seen_from(ask))
        elif rows and len(models) <= LINES:
            things = compare.sets(models)
            body = Lines(models, rows, seen_from(ask), sums=not things and not compare.tries(ask), things=things)
            order = f" The most {body.by[0]['title'].lower()} first." if any(number["amount"] for number in body.by) else ""  # words of somebody's own have no order
        elif rows:
            body = Stack(*[Stack(spreading(row), heaviest(row, models)) for row in rows])
        body = Stack(body, body and alike and Gap(28), alike and Same(alike, len(models)))
    body = Stack(body, reasons and Gap(28), reasons and Untold(reasons))
    if ask.stage:  # the page is telling of one stage of the work, and has said so itself
        return body
    return Band(Stack(heading("The numbers", ask.judged + order), Gap(44), body), "numbers")


# --- what a number looks like ------------------------------------------------------------------------------------------------------------


def worded(number, plain="ink"):
    """The colour a number is written in: its grade's, or that of the heaviest for one that's wrong whatever the model is for."""
    return "grade4" if number["wrong"] else plain if number["load"] is None else grade(number["load"])


def bar(page, number):
    """The same for a bar or a dot, which nobody has to read."""
    return bright(page, worded(number, "soft"))


def bright(page, colour):
    """A colour for a bar or a dot. Those may be brighter than what has to be read, unless the page is that bright itself."""
    shining = colour.replace("grade", "scale")
    return shining if contrast(page.colour(shining), page.colour("ground")) > 1.4 else colour


def turned(before, after):
    """The colour of a change: green for what got lighter, how heavy it is by now for what got heavier, and plain for that as long as it's still light work."""
    if before["load"] is None or after["load"] is None or before["amount"] is None or after["amount"] is None:
        return "grade4" if after["wrong"] and not before["wrong"] else "ink"
    return "grade0" if after["amount"] < before["amount"] else grade(after["load"]) if after["load"] > 1 / 3 and after["amount"] > before["amount"] else "ink"


def gauge(number, tall=44, apart=11.0):
    """A scale from light to heavy, in strokes like those of a ruler. They're filled up to where this number lies, in the colour of its grade, and the last of them stands out."""

    def draw(page, x, y, wide, tall):
        many = max(12, int(wide / apart))
        last = min(many - 1, int(number["load"] * many))
        for i in range(many):
            at, high = x + (i + 0.5) * wide / many, tall if i == last else tall * 0.62
            page.line([(at, y + tall), (at, y + tall - high)], 5 if i == last else 3, bar(page, number) if i <= last else "line", fade=1.0 if i <= last else 0.9)

    return Drawing(tall, draw)


def across(page, text, style):
    """How wide a line of words is."""
    wears = page.style(style)
    return letters.width(text, wears.face, wears.size, wears.spread)


def wrapped(page, text, style, room, most):
    """A text in lines that fit a width, in the letters that this page writes it with."""
    wears = page.style(style)
    return letters.lines(text, wears.face, wears.size, room, wears.spread, most)


def cut(page, text, style, room, size=None):
    """The beginning of a text, as much of it as there's room for on one line."""
    return Words(text, style, most=1, size=size).lines(page, room)[0][0]


def named_across(page, title, wide, most):
    """What stands across a page in its largest letters, and how large those are: as much of it as can be read. most: how large they may get, as a share of the width."""
    title = cut(page, title, "name", wide, 13 if page.wide > 1000 else 20)
    wears = page.style("name")
    return title, min(wide * most, wide * 1.02 / max(letters.width(title, wears.face, 1, wears.spread), 1e-6))


def shortened(page, name, style, room, most, size=None):
    """A name in lines. One that's too long loses words in its middle, since names that begin alike are told apart by their ends. Where a thing and its version don't fit on one line,
    as in "Lantern / Before", the version gets lines of its own."""
    words, wears = name.split(), page.style(style)
    thing, slash, version = name.rpartition(" / ")
    if slash and most > 1 and letters.width(name, wears.face, size or wears.size, wears.spread) > room:
        own = shortened(page, version, style, room, most - 1, size)
        return [*shortened(page, thing, style, room, most - len(own), size), *own]
    tries = [name] + [f"{' '.join(words[:begin])} … {' '.join(words[len(words) - end:])}" for kept in range(len(words) - 1, 1, -1) for end in (min(kept - 1, (kept + 1) // 2),) for begin in (kept - end,)]
    for text in tries:
        lines = letters.lines(text, wears.face, size or wears.size, room, wears.spread)
        if len(lines) <= most and all(letters.width(word, wears.face, size or wears.size, wears.spread) <= room for word in text.split()):
            return lines
    return letters.lines(name, wears.face, size or wears.size, room, wears.spread, most)


def fitting(page, texts, style, room, least=0.55):
    """The size at which each of some words fits in the same room, for what stands side by side and should look alike."""
    return page.style(style).size * max(least, min(1.0, room / max([across(page, text, style) for text in texts] + [1e-6])))


def large_enough(page, size):
    """A size for small words, or what they need on a phone's page, where a unit is about half as large as in a window: 23.5 of them are 12 pixels."""
    return size if page.wide > 1000 else max(size, 23.5)


def seen_from(ask):
    """The side that small pictures show, as degrees round and up. Where a few stand side by side it's the one on the cover, so that no other picture has to be taken. That says most
    about the first of them, and nothing about the hundredth, so many are all seen from the front left, unless somebody asked for another side."""
    return tuple((ask.view if len(ask.models) <= SIDE_BY_SIDE else ask.asked_view) or HERO)


LONG = 1.5  # how many times as long as wide a model with a face may be, for its front still to show what it is. A horse is three times as long
UPRIGHT = 0.8  # and how tall it has to be beside its width. Somebody who holds out both arms is as tall as wide. A plane with a nose and a chest with a skull on it are wider, and need an angle to be known


def straight(model):
    """The side from which somebody looks its face in the eye, as degrees round and up, or None where it has none or is so long that this hides most of it."""
    spot = next(iter(model.told.get("closeup") or ()), None)
    if model.flat or not spot or not spot["name"].endswith("face") or math.hypot(*spot["toward"][:2]) < 0.7 or spot["at"][2] < 0.55 * model.size[2]:
        return None
    around = round(math.degrees(math.atan2(spot["toward"][0], -spot["toward"][1])) / 15) * 15
    (left, _, right, _), (near, _, far, _) = bounds(model.outline, around, 0), bounds(model.outline, around + 90, 0)
    return (around, 4) if far - near <= LONG * (right - left) and model.size[2] >= UPRIGHT * (right - left) else None


def cut_from(ask, models):
    """From where two versions that are cut into one are seen, and which of them has the face that the cut goes through, as its number, or None where it goes through the middle of all there is to see. With a face
    both are seen from straight ahead, unless somebody asked for another side."""
    k, face = next(((k, face) for k, face in enumerate(map(straight, models)) if face), (None, None))
    view = tuple(ask.asked_view) if ask.asked_view else face or seen_from(ask)
    return view, k if face and (view[0] - face[0]) % 360 == 0 else None


def aimed(model, view):
    """From where a model is seen for it to show that side: from there, or from farther round where it was built facing another way than what it's held against. See compare/facing.py."""
    return view[0] + getattr(model, "turn", 0), view[1]


def reaches(model, view):
    """The box a small picture of it fills: left, foot, right, top, in metres. A flat picture is always seen from the front."""
    return bounds(model.outline, 0, 0) if model.flat else bounds(model.outline, *aimed(model, view), feel(model))


def little(page, model, view, middle, floor, wide, tall):
    """Stands a model in a small place, as large as it fits, with its lowest point on the floor. view: see seen_from()."""
    left, foot, right, _ = reaches(model, view)
    unit = comes_out(model, view, wide, tall)[0] / (right - left)
    stand(page, model, middle - (left + right) / 2 * unit, floor + foot * unit, unit, *aimed(model, view), 0.0 if model.flat else feel(model), says=introduced(model), shade=tall > 90)


def comes_out(model, view, wide, tall):
    """How wide and how tall a model gets in a small place, where it's as large as it fits."""
    left, foot, right, top = reaches(model, view)
    unit = min(wide / (right - left), tall / (top - foot))
    return (right - left) * unit, (top - foot) * unit


def introduced(model):
    """Who a model is, for a small picture of it that has no words beside it: its name, and after a semicolon what's first to know about it. A browser shows this to whoever points at it."""
    known = {number["name"]: number for number in model.numbers}
    return f"{model.name}; " + ", ".join(["a picture" if model.flat else f"{model.tall} tall", *(f"{known[name]['said']} {known[name]['title'].lower()}" for name in ("triangles",) if name in known), *filter(None, [model.credit])])


def beside(wide):
    """How much of the width what a number means takes up. On a phone's page it stands over the numbers and takes none."""
    return NAMES if wide > 1000 else 0


def named(page, number, x, y, wide):
    """What a number is called and what it means, to the left of it or over it. y: where its line begins."""
    page.line([(x, y), (x + wide, y)], 1.5)
    title = page.words(number["title"], x, y + 42, "label", size=fitting(page, [number["title"]], "label", NAMES - 20 if beside(wide) else wide))
    if beside(wide):
        Words(number["means"], "note", most=3, even=True).put(page, x, y + 56, NAMES - 44)
    else:
        page.words(cut(page, number["means"], "note", wide - title - 14), x + title + 14, y + 42, "note")


# --- one model ---------------------------------------------------------------------------------------------------------------------------


def longwise(model):
    """A model's numbers for a page of its own, where its size is how wide or long it is if that says more than how tall: a rat is as long as it's long, and a rug would be 0 m."""
    axis = max(range(3), key=lambda axis: model.size[axis])
    if model.size[axis] <= 1.25 * model.size[2]:
        return model.numbers
    said = [length(value, model.imperial) for value in model.size]
    others = ", ".join(f"{said[i]} {way}" for i, way in enumerate(("wide", "long", "tall")) if i != axis)
    return [dict(number, title=("Real width", "Real length")[axis], said=said[axis], note=others + number["note"].partition(" deep")[2]) if number["name"] == "size" else number for number in model.numbers]


def one(numbers):
    """A model's numbers: a few large, one under the other, or the most telling large and all the others in lists, by what they're about."""
    cards = lambda some: Stack(*[Entry(number) for number in some])
    if len(numbers) <= FEW:
        return cards(numbers)
    large = sorted((number for number in numbers if number["load"] is not None or number["name"] in FIRST), key=lambda number: (number["name"] not in FIRST, number["load"] is None))[:6]
    rest = [number for number in numbers if number not in large]
    lists = []
    for stage, some in groupby(rest, key=lambda number: number["stage"]):
        lists += [Gap(20), title(stage), Grid([line(number) for number in some], least=400, gap=64, below=0)]
    return Stack(cards(large), large and Gap(34), *lists)


def title(stage):
    """The stage of the work that some numbers belong to, over them."""
    return stage and Stack(Words(joined.named(stage), "label", "type"), Gap(6))


class Entry(Box):
    """One number on a line of its own: what it counts, how much that is, set large, and how heavy that is. On a phone's page one comes under the other."""

    def __init__(self, number):
        self.number = number
        self.what = Stack(Words(number["title"], "label", most=2), Gap(2), Words(number["note"] or number["means"], "note", most=3))

    def parts(self, page, wide):
        """How wide what it counts is and where the number begins, and the number in as many lines as it takes."""
        broad = wide > 1000
        first = wide * 0.27 if broad else wide
        size = 104 if len(self.number["said"]) < 11 and broad else 64 if len(self.number["said"]) < 24 else 40
        return broad, first, Words(self.number["said"], "number", most=2, size=size)

    def tall(self, page, wide):
        broad, first, said = self.parts(page, wide)
        if broad:
            return 56 + max(self.what.tall(page, first - 40), said.tall(page, wide * 0.42))
        return 52 + self.what.tall(page, first) + said.tall(page, wide) + (82 if self.number["load"] is not None else 8)

    def put(self, page, x, y, wide):
        broad, first, said = self.parts(page, wide)
        number, whole = self.number, self.tall(page, wide)
        page.line([(x, y), (x + wide, y)], 1.5)
        judged = number["load"] is not None
        if not broad:
            self.what.put(page, x, y + 22, wide)
            under = y + 26 + self.what.tall(page, first)
            said.put(page, x, under, wide)
            if judged:
                gauge(number).put(page, x, y + whole - 80, wide * 0.72)
                page.words(number["word"], x + wide, y + whole - 38, "label", worded(number), align="right")
            return
        self.what.put(page, x, y + 28, first - 40)
        said.put(page, x + first, y + (whole - said.tall(page, wide * 0.42)) / 2 + 2, wide * 0.42)
        if judged:
            begins = x + wide * 0.71
            gauge(number).put(page, begins, y + whole / 2 - 26, x + wide - begins - 110)
            page.words(number["word"], x + wide, y + whole / 2 + 18, "label", worded(number), align="right")


# --- several models, whatever their number -----------------------------------------------------------------------------------------------

LACKING = dict(said="–", note="", load=None, word="", value=None, amount=None, state="none", wrong=False)


def told_apart(models):
    """The numbers of several models, a row for each and in it one for each model, which also says how much it is: see amount(). First the rows that differ, then those that are
    the same for all of them. What none of them has anything to say about is left out."""
    every = [{number["name"]: dict(number, amount=amount(number, model)) for number in model.numbers} for model in models]
    apart, alike = [], []
    for name in dict.fromkeys(name for known in every for name in known):
        about = next(known[name] for known in every if name in known)
        row = [known.get(name) or dict(about, **LACKING) for known in every]
        if any(number["state"] == "known" for number in row):
            (alike if same(row) else apart).append(row)
    return apart, alike


def same(row):
    """Whether a number is the same for all of them. A size has to be so in every direction, and movements by their names as well."""
    name = row[0]["name"]
    if name == "size" and all(number["value"] for number in row):
        return all(map(close, zip(*(number["value"] for number in row))))
    if name == "clips" and len({re.sub(r"[\d.,]+", "", number["note"]) for number in row}) > 1:
        return False
    return len({number["said"] for number in row}) == 1 or close([number["amount"] for number in row])


def close(amounts):
    """Whether what was measured differs by less than a hundredth, which nobody means by a difference. What's counted is another matter."""
    if None in amounts:  # that's words, or nobody knows
        return False
    return len(set(amounts)) == 1 or all(isinstance(value, float) and value > 0 for value in amounts) and max(amounts) / min(amounts) < 1.01


def amount(number, model):
    """How much a number is, to measure one against another, or nothing where it isn't that sort of number."""
    if number["name"] in ("size", "clips"):  # these are said in words, and the model itself knows how much they are
        return model.size[2] if number["name"] == "size" else len(model.clips)
    return number["value"] if isinstance(number["value"], (int, float)) and not isinstance(number["value"], bool) else None


def total(row):
    """What all of them come to, for what adds up."""
    amounts = [number["amount"] for number in row if number["amount"] is not None]
    if row[0]["name"] not in ADD_UP or not amounts:
        return ""
    whole = sum(amounts)
    if not any(number["said"].endswith("B") for number in row):
        return f"{whole:,.0f}"
    return f"{whole / 1000:,.3g} GB" if whole >= 1000 else f"{whole:.3g} MB"


def longest(row):
    """The most in a row, which is as long as a bar gets, or nothing where bars would say nothing."""
    amounts = [number["amount"] for number in row if number["amount"] is not None]
    return max(amounts) if len(amounts) > 1 and min(amounts) >= 0 and row[0]["name"] != "clips" else 0


def change(before, after):
    """What became of a number, in words, or nothing where nobody can say how much it changed."""
    a, b = before["amount"], after["amount"]
    if a is None or b is None:
        return ""
    if a == b:
        return "the same"
    if before["said"].endswith("%") and after["said"].endswith("%"):  # of a share, a share more could mean two things
        points = abs(b - a) * 100
        return ("under 1 point" if points < 1 else "1 point" if points < 1.5 else f"{points:.0f} points") + (" more" if b > a else " less")
    if a <= 0 or b <= 0:
        return "" if not isinstance(b, int) else "none any more" if b == 0 else "new" if a == 0 else ""
    less, more, times_as = ("shorter", "taller", "tall") if after["name"] == "size" else ("fewer", "more", "many") if isinstance(b, int) else ("less", "more", "much")
    times, share = b / a, abs(b / a - 1) * 100
    if times >= 1.995:
        return (f"{times:,.0f}" if times >= 9.95 else f"{times:.1f}".removesuffix(".0")) + f" times as {times_as}"
    said = "under 1%" if share < 1 else "over 99.9%" if share > 99.9 else f"{share:.1f}%" if share > 99 else f"{share:.0f}%"
    return f"{said} {more if times > 1 else less}"


def lacking(models):
    """Why some numbers can't be told, as [(the reason, whose or which they are)]: by their titles where none of the models has them, and else by the names of those that don't."""
    whole, some = {}, {}
    numbers = {}
    for model in models:
        for number in model.numbers:
            numbers.setdefault(number["name"], []).append((model, number))
    for told in numbers.values():
        missing = [(model, number["note"]) for model, number in told if number["state"] != "known" and number["note"]]
        if len(missing) == len(models):
            whole.setdefault(missing[0][1], []).append(told[0][1]["title"])
        else:
            for model, reason in missing:
                some.setdefault(reason, {})[model.name] = None
    named = lambda names: ", ".join(names) if len(names) <= SIDE_BY_SIDE else f"{len(names)} of the {len(models)}"
    return [(reason, ", ".join(titles)) for reason, titles in whole.items()] + [(reason, named(names)) for reason, names in some.items()]


class Untold(Box):
    """What can't be told, said by its reason, so that nobody meets a dash and wonders."""

    def __init__(self, reasons):
        self.lines = [Words(f"{whose}: {reason}", "note", most=4) for reason, whose in reasons]

    def tall(self, page, wide):
        return (24 if beside(wide) else 66) + sum(line.tall(page, wide - beside(wide)) + 8 for line in self.lines)

    def put(self, page, x, y, wide):
        left = beside(wide)
        page.line([(x, y), (x + wide, y)], 1.5)
        page.words("Not told", x, y + 42, "label")
        y += 18 if left else 60
        for line in self.lines:
            line.put(page, x + left, y, wide - left)
            y += line.tall(page, wide - left) + 8


class Same(Box):
    """What's the same for all of them, said once: each number after its name, on as many lines as that takes."""

    STEP, BETWEEN, HUES = 44, 44, 260  # units from line to line, between two of them, and for the colours of a model

    def __init__(self, rows, many):
        self.numbers, self.head = [row[0] for row in rows], "The same for both" if many == 2 else "The same for all"

    def places(self, page, wide):
        """Where each goes, as (how far along, how far down, the number), and how far down the last of them is."""
        out, x, down = [], 0.0, 0.0
        for number in self.numbers:
            long = across(page, number["title"], "note") + 10 + (self.HUES if len(HUE.findall(number["said"])) > 1 else across(page, number["said"], "label"))
            if x and x + long > wide:
                x, down = 0.0, down + self.STEP
            out.append((x, down, number))
            x += long + self.BETWEEN
        return out, down

    def tall(self, page, wide):
        return self.places(page, wide - beside(wide))[1] + (60 if beside(wide) else 104)

    def put(self, page, x, y, wide):
        left = beside(wide)
        page.line([(x, y), (x + wide, y)], 1.5)
        page.words(self.head, x, y + 42, "label")
        for along, down, number in self.places(page, wide - left)[0]:
            at, down = x + left + along, y + (42 if left else 88) + down
            at += page.words(number["title"], at, down, "note") + 10
            if len(HUE.findall(number["said"])) > 1:
                strip(page, number["said"], at, down - 18, self.HUES, 20)
            else:
                page.words(cut(page, number["said"], "label", x + wide - at), at, down, "label", worded(number) if number["state"] == "known" else "soft")


# --- a column for each -------------------------------------------------------------------------------------------------------------------

class Columns(Box):
    """A column for each model, under a small picture of it. The bars of one row share one measure, so one that's half as long is half as much. With two models the change
    from the first to the second gets a column too."""

    HEAD, GAP = 150, 24

    def __init__(self, models, rows, view):
        self.models, self.view, self.changes = models, view, len(models) == 2
        large = rows if len(rows) <= CLOSE else sorted(telling(rows, LARGE), key=renown)
        rest = [row for row in rows if not any(row is other for other in large)]
        self.boxes = [Wide(self, row) for row in large] + [Gap(26)] * bool(rest)
        for stage, some in groupby(rest, key=lambda row: row[0]["stage"] if len(rest) > STAGED else ""):
            self.boxes += [stage and Stack(Gap(20), title(stage)), *[Close(self, row) for row in some]]
        self.boxes = list(filter(None, self.boxes))

    def each(self, wide):
        """How wide a column is, with the room between it and the next."""
        return (wide - beside(wide)) / (len(self.models) + self.changes)

    def room(self, wide):
        return self.each(wide) - self.GAP

    def names(self, page, wide):
        """What stands over the columns, small enough that hardly any word has to be broken."""
        room = self.room(wide)
        size = fitting(page, [word for model in self.models for word in model.name.split()], "label", room, least=0.8)
        return [Words(chr(10).join(shortened(page, model.name, "label", room, 3, size)), "label", "type", size=size) for model in self.models]

    def head(self, page, wide):
        return self.HEAD + 14 + max(name.tall(page, self.room(wide)) for name in self.names(page, wide)) + 18

    def tall(self, page, wide):
        return self.head(page, wide) + sum(box.tall(page, wide) for box in self.boxes)

    def put(self, page, x, y, wide):
        room, floor = self.room(wide), y + self.HEAD
        for k, (model, name) in enumerate(zip(self.models, self.names(page, wide))):
            at = x + beside(wide) + k * self.each(wide)
            fits = min(room, 220), self.HEAD - 16
            little(page, model, self.view, at + comes_out(model, self.view, *fits)[0] / 2, floor, *fits)
            name.put(page, at, floor + 14, room)
        y += self.head(page, wide)
        for box in self.boxes:
            box.put(page, x, y, wide)
            y += box.tall(page, wide)


class Wide(Box):
    """One number of every model, with room for what it means and for what else there is to know about it."""

    STYLE, OVER, LINE = "figure", 56, 31  # how numbers are set, how much room a title takes over them on a phone's page, and from line to line of what's under them

    def __init__(self, columns, row):
        self.columns, self.row = columns, row
        self.most = longest(row) if max(len(number["said"]) for number in row) <= 16 else 0
        self.hues = all(len(HUE.findall(number["said"])) > 1 for number in row if number["state"] == "known")

    def long(self, page, room):
        """Whether it's so many words that they have to go on several lines. A number is only written smaller."""
        return not self.hues and any(len(number["said"]) > 16 and across(page, number["said"], self.STYLE) > 1.5 * room for number in self.row)

    def under(self, number, page, room):
        """What stands under a number, in lines: how heavy it is, or what else there is to know. Of a number that's all words it's these."""
        said = number["said"] if self.long(page, room) else number["word"] or (number["note"] if len({one["note"] for one in self.row}) > 1 else "")  # a note that's the same for all tells nobody apart
        return wrapped(page, said, "note", room, 3) if said and number["state"] == "known" else []

    def tall(self, page, wide):
        room = self.columns.room(wide)
        words = max(len(self.under(number, page, room)) for number in self.row) * self.LINE
        means = 80 + 31 * len(wrapped(page, self.row[0]["means"], "note", NAMES - 44, 3)) if beside(wide) else 0
        return max(means, (0 if beside(wide) else self.OVER) + (0 if self.long(page, room) else 60 + (22 if self.most else 6)) + words + 24)

    def put(self, page, x, y, wide):
        named(page, self.row[0], x, y, wide)
        down, room = y + (0 if beside(wide) else self.OVER), self.columns.room(wide)
        self.cells(page, x + beside(wide), wide, down + 50, down + 66, 8)
        begins = down + (34 if self.long(page, room) else 98 if self.most else 82)
        for k, number in enumerate(self.row):
            for i, words in enumerate(self.under(number, page, room)):
                page.words(words, x + beside(wide) + k * self.columns.each(wide), begins + self.LINE * i, "note", worded(number, "soft"))

    def cells(self, page, x, wide, foot, bars, thick):
        """The numbers themselves with their bars. foot: the line they stand on. bars: how far down the page those begin."""
        room, each = self.columns.room(wide), self.columns.each(wide)
        size = fitting(page, [number["said"] for number in self.row], self.STYLE, room)
        for k, number in enumerate(self.row):
            at = x + k * each
            if self.hues and number["state"] == "known":
                strip(page, number["said"], at, foot - 26, room, 26)
            elif not self.long(page, room):
                page.words(cut(page, number["said"], self.STYLE, room + 1, size), at, foot, self.STYLE, self.colour(number), size)
            if self.most and number["amount"]:
                page.panel(at, bars, max(thick, room * number["amount"] / self.most), thick, bar(page, number), corner=thick / 2)
        if self.columns.changes and (said := change(*self.row)):
            page.words(said, x + 2 * each, foot, self.STYLE, "soft" if said == "the same" else turned(*self.row), fitting(page, [said], self.STYLE, each))

    @staticmethod
    def colour(number):
        return "soft" if number["state"] != "known" else "grade4" if number["wrong"] else "ink"


class Close(Wide):
    """The same in half the height, for when there are many."""

    STYLE, LINE, OVER = "label", 28, 29  # the last is what a number's name takes over its line, where it has no room beside it

    def under(self, number, page, room):
        return super().under(number, page, room) if self.long(page, room) else []

    def tall(self, page, wide):
        words = max(len(self.under(number, page, self.columns.room(wide))) for number in self.row)
        return (0 if beside(wide) else self.OVER) + (54 if not words else 24 + self.LINE * words)

    def put(self, page, x, y, wide):
        left = beside(wide)
        page.line([(x, y), (x + wide, y)], 1)
        page.words(cut(page, self.row[0]["title"], "note", left - 20 if left else wide), x, y + (34 if left else 27), "note", "ink" if left else "soft")
        down = y + (0 if left else self.OVER)
        self.cells(page, x + left, wide, down + 33, down + 42, 5)
        for k, number in enumerate(self.row):
            for i, words in enumerate(self.under(number, page, self.columns.room(wide))):
                page.words(words, x + left + k * self.columns.each(wide), down + 32 + self.LINE * i, "note", self.colour(number), large_enough(page, 20))

    @staticmethod
    def colour(number):
        return worded(number) if number["state"] == "known" else "soft"


# --- a line for each ---------------------------------------------------------------------------------------------------------------------


class Lines(Box):
    """A line for each model with its picture, the heaviest first. Where there are more numbers than fit side by side, they go on in a second list, and so on."""

    HIGH, LEAST, CLOSEST = 64, 140, 112  # units: how tall a line is, how wide a column likes to be, and how wide it has to be where that saves a whole list
    OVER = 46  # units that a thing's name takes over its versions, on a phone, where one line has no room for both

    def __init__(self, models, rows, view, sums=True, things=None):
        self.models, self.rows, self.view = models, sorted(rows, key=renown), view
        self.total = total if sums else lambda row: ""  # what they come to matters where a game carries all of them, and not where somebody takes one
        self.by = next((row for row in self.rows if any(number["load"] is not None for number in row)), self.rows[0])
        weighs = {id(model): number["amount"] or 0 for model, number in zip(models, self.by)}
        together = {id(model): (-max(weighs[id(one)] for one in some.values()), i) for thing, some in (things or {}).items() for i, model in enumerate(some.values())}  # the versions of a thing stay in one place
        self.order = sorted(range(len(models)), key=lambda k: (*together.get(id(models[k]), (-weighs[id(models[k])], 0)), k))
        self.called = {id(model): (thing, version) for thing, some in (things or {}).items() for version, model in some.items()}

    def headings(self, wide):
        """How much room the names of things take in one list, where each stands over its versions."""
        return self.OVER * len({thing for thing, _ in self.called.values()}) * (wide < 1000)

    def lists(self, wide):
        """How much room the names get, and which numbers stand side by side."""
        names = 360 if wide > 1000 else 240
        most = max(1, int((wide - names) // self.LEAST))
        rows = self.rows
        fewer = -(-len(rows) // max(-(-len(rows) // most) - 1, 1))  # so many side by side would do with one list less
        most = fewer if most < fewer <= (wide - names) // self.CLOSEST else most
        return names, [rows[at : at + most] for at in range(0, len(rows), most)]

    def tall(self, page, wide):
        names, lists = self.lists(wide)
        each = (wide - names) / max(map(len, lists))
        return sum(self.head(page, rows, each) + self.HIGH * (len(self.models) + any(map(self.total, rows))) + self.headings(wide) for rows in lists) + 56 * (len(lists) - 1)

    def titles(self, page, rows, each):
        """What stands over the columns, small enough that no word has to be broken."""
        size = fitting(page, [word for row in rows for word in row[0]["title"].split()], "label", each - 14)
        return [Words(row[0]["title"], "label", "type", most=2, size=size) for row in rows]

    def head(self, page, rows, each):
        return max(title_.tall(page, each - 12) for title_ in self.titles(page, rows, each)) + 18

    def put(self, page, x, y, wide):
        names, lists = self.lists(wide)
        each = (wide - names) / max(map(len, lists))
        for rows in lists:
            head = self.head(page, rows, each)
            for i, title_ in enumerate(self.titles(page, rows, each)):
                title_.put(page, x + names + i * each, y + head - 18 - title_.tall(page, each - 12), each - 12)
            y += head
            before = None
            for k in self.order:
                page.line([(x, y), (x + wide, y)], 1)
                thing = self.called.get(id(self.models[k]), (None,))[0]
                if self.headings(wide) and thing != before:
                    page.words(cut(page, thing, "label", wide), x, y + 34, "label")
                    y, before = y + self.OVER, thing
                little(page, self.models[k], self.view, x + 38, y + self.HIGH - 7, 72, self.HIGH - 14)
                self.named(page, self.models[k], x + 88, y, names - 104, wide)
                for i, row in enumerate(rows):
                    self.cell(page, row[k], x + names + i * each, y, each - 26, longest(row))
                y += self.HIGH
            page.line([(x, y), (x + wide, y)], 1.5)
            if any(map(self.total, rows)):
                page.words("All together", x + 88, y + 40, "label", size=fitting(page, ["All together"], "label", names - 104))
                for i, row in enumerate(rows):
                    page.words(self.total(row), x + names + i * each, y + 40, "label", size=fitting(page, [self.total(row)], "label", each - 26))
                y += self.HIGH
            y += 56

    def named(self, page, model, x, y, room, wide):
        """A model's name, on two lines where one isn't enough. A version of a thing has one line and the thing the other, unless that stands over its versions already."""
        thing, version = self.called.get(id(model), ("", model.name))
        size = large_enough(page, 21)
        if thing and not self.headings(wide):
            lines = [shortened(page, text, "note", room, 1, size)[0] for text in (thing, version)]
        elif across(page, version, "body") <= room:
            page.words(version, x, y + 40, "body")
            return
        else:
            lines = shortened(page, version, "note", room, 2, size)
        for i, line in enumerate(lines):
            page.words(line, x, y + (26 if len(lines) > 1 else 39) + 28 * i, "note", "ink", size)

    @staticmethod
    def cell(page, number, x, y, room, long):
        known = number["state"] == "known" and number["said"] != "none"
        if known and len(HUE.findall(number["said"])) > 1:
            strip(page, number["said"], x, y + 14, room, 24)
            return
        size = fitting(page, [number["said"]], "body", room)
        page.words(cut(page, number["said"], "body", room + 1, size), x, y + 34, "body", "grade4" if number["wrong"] else "ink" if known else "soft", size)
        if number["load"] is not None and long and number["amount"]:
            page.panel(x, y + 46, max(5, room * number["amount"] / long), 6, bar(page, number), corner=2.5)


def telling(rows, most):
    """As many rows as asked for, in their order: those that everybody asks for, and then whatever tells the models apart best."""
    if len(rows) <= most:
        return rows
    kept = sorted(range(len(rows)), key=lambda i: (rows[i][0]["name"] not in FIRST, not any(number["wrong"] for number in rows[i]), -steps(rows[i])))[:most]
    return [rows[i] for i in sorted(kept)]


def renown(row):
    """Where a number stands among those that everybody asks for, or after them."""
    return FIRST.index(row[0]["name"]) if row[0]["name"] in FIRST else len(FIRST)


def steps(row):
    """How far apart the numbers of a row are, in doublings. Another word counts as one."""
    amounts = [number["amount"] for number in row if number["amount"] is not None]
    if len(amounts) < 2:
        return 1.0
    low, high = min(amounts), max(amounts)
    if low <= 0:  # nothing has no double, so what's counted begins at one more
        return math.log2(high - low + 1) if isinstance(high, int) else 1.0
    return min(math.log2(high / low), 10.0)


# --- more than anybody reads one by one --------------------------------------------------------------------------------------------------


def heaviest(row, models):
    """Which of them are the heavy ones, or which weigh most where none is, since a count alone helps nobody to find them."""
    if not any(number["load"] is not None for number in row):
        return None
    order = sorted((k for k, number in enumerate(row) if number["amount"]), key=lambda k: -row[k]["amount"])
    heavy = [k for k in order if row[k]["word"] == "heavy" or row[k]["wrong"]]
    named = ", ".join(f"{models[k].name} ({row[k]['said']})" for k in (heavy or order)[:NAMED])
    more = len(heavy) - NAMED
    return order and Beside(Words(f"{'Heavy' if heavy else 'The most'}: {named}" + (f", and {more} more" if more > 0 else ""), "note", most=4))


class Beside(Box):
    """A box in the column of the numbers, to the right of what they're called."""

    def __init__(self, box):
        self.box = box

    def tall(self, page, wide):
        return self.box.tall(page, wide - beside(wide)) + 22

    def put(self, page, x, y, wide):
        self.box.put(page, x + beside(wide), y - 6, wide - beside(wide))


def spreading(row):
    """How one number spreads: a dot for each model from the least to the most, under the few words that say it all."""
    amounts = sorted(number["amount"] for number in row if number["amount"] is not None)
    if len({number["said"] for number in row}) <= KINDS or len(set(amounts)) < 2:
        return counted(row)
    known = sorted((number for number in row if number["amount"] is not None), key=lambda number: number["amount"])
    place, more = placing(amounts), summed(row)

    def draw(page, x, y, wide, tall):
        named(page, row[0], x, y, wide)
        left, floor = beside(wide), y + (0 if beside(wide) else 56) + 118
        start, room = x + left, wide - left
        size = min(10.0, math.sqrt(0.55 * room * 96 / len(known)))
        for along, up, number in piled(known, place, room, size, 96):
            page.disc(start + along, floor - 6 - up, size * 0.9, bar(page, number))
        page.line([(start, floor), (start + room, floor)], 1.5)
        middle = known[len(known) // 2]
        ends = [page.words(known[0]["said"], start, floor + 38, "label"), page.words(known[-1]["said"], start + room, floor + 38, "label", align="right")]
        half = max(across(page, middle["said"], "label"), across(page, "in the middle", "note")) / 2
        at = min(max(start + place(middle["amount"]) * room, start + max(ends[0], 60) + 24 + half), start + room - max(ends[1], 60) - 24 - half)
        page.line([(start + place(middle["amount"]) * room, floor), (start + place(middle["amount"]) * room, floor + 9), (at, floor + 9)], 1.5, "soft")
        page.words(middle["said"], at, floor + 38, "label", align="middle")
        for text, where, align in ("least", start, "left"), ("in the middle", at, "middle"), ("most", start + room, "right"):
            page.words(text, where, floor + 66, "note", align=align)
        if more:
            more(page, start, floor + 108, room)

    return Drawing(lambda wide: (0 if beside(wide) else 56) + 118 + (134 if more else 90), draw)


def summed(row):
    """What a row comes to, as something that writes it on one line: how many of the models are good, fair, heavy or wrong, and all of them together."""
    words = [(sum(number["word"] == word for number in row), word, colour) for word, colour in (("good", grade(0.2)), ("fair", grade(0.5)), ("heavy", grade(0.9)))]
    words = [one for one in [*words, (sum(bool(number["wrong"]) for number in row), "wrong", "grade4")] if one[0]]

    def write(page, x, y, wide):
        whole = f"{total(row)} all together" if total(row) else ""
        said = [f"{many} {word}" for many, word, _ in words] + [whole] * bool(whole)
        size = fitting(page, ["".join(said)], "label", wide - 30 * (len(said) - 1))
        begins = x
        for text, (_, _, colour) in zip(said, words):
            begins += page.words(text, begins, y, "label", colour, size) + 26
        if whole:
            page.words(whole, x + wide, y, "label", size=size, align="right")

    return write if words or total(row) else None


def placing(amounts):
    """Where along a line from 0 to 1 a number belongs. Each doubling is as far as the one before where a plain measure would leave all but a few at one end."""
    low, high = amounts[0], amounts[-1]
    least = next((value for value in amounts if value > 0), high)
    if low >= 0 and high / least > 30:
        return lambda value: math.log(max(value, least) / least) / math.log(high / least)
    return lambda value: (value - low) / (high - low)


def judged(row):
    """Where good ends and where heavy begins, worked out from any two models whose numbers lie between the ends of the scale: each doubling weighs the same."""
    known = sorted((number["load"], number["amount"]) for number in row if number["load"] is not None and 0 < number["load"] < 1)
    if not known or known[-1][0] - known[0][0] < 1e-3:
        return None
    (low, a), (high, b) = known[0], known[-1]
    step = math.log(b / a) / (high - low)
    return [a * math.exp((load - low) * step) for load in (1 / 3, 2 / 3)]


def piled(known, place, room, size, tall):
    """A place for each dot, as (how far along, how far up, whose it is): over the place of its number, on top of what lies there, or right beside that where the pile is full."""
    columns, most, piles, out = max(1, int(room // size)), max(1, int(tall // size)), {}, []
    for number in known:
        wanted = min(columns - 1, int(place(number["amount"]) * columns))
        column = next(at for step in range(2 * columns) if 0 <= (at := wanted + (step + 1) // 2 * (1 if step % 2 else -1)) < columns and piles.get(at, 0) < most)
        out.append(((column + 0.5) * size, (piles.get(column, 0) + 0.5) * size - size / 2, number))
        piles[column] = piles.get(column, 0) + 1
    return out


def counted(row):
    """The same for a number that comes in a few kinds only, such as how many draw calls there are: a pile for each kind, and how many models are in it. Of many kinds the rarest
    share the last pile."""
    kinds = {}
    for number in row:
        kinds.setdefault(number["said"], []).append(number)
    more = summed(row)
    common = sorted(kinds.items(), key=lambda pair: -len(pair[1]))
    few = sorted(common[: KINDS if len(kinds) <= KINDS else KINDS - 1], key=lambda pair: (pair[1][0]["amount"] is None, pair[1][0]["amount"] or 0))
    if len(kinds) > KINDS:
        few.append((f"{len(kinds) - KINDS + 1} others", [number for _, some in common[KINDS - 1 :] for number in some]))

    def draw(page, x, y, wide, tall):
        named(page, row[0], x, y, wide)
        floor, each = y + (0 if beside(wide) else 56) + 118, (wide - beside(wide)) / len(few)
        size = min(10.0, math.sqrt(0.85 * (each - 30) * 96 / max(len(some) for _, some in few)))
        most = int(96 // size)
        for i, (said, some) in enumerate(few):
            left = x + beside(wide) + i * each
            for k, number in enumerate(some):
                page.disc(left + (k // most + 0.5) * size, floor - 6 - (k % most) * size, size * 0.9, bar(page, number))
            page.line([(left, floor), (left + each - 30, floor)], 1.5)
            begins = left + page.words(cut(page, said, "label", each * 0.6), left, floor + 38, "label", "soft" if said == "none" else "ink") + 8
            page.words(cut(page, f"in {len(some)}", "note", left + each - 20 - begins), begins, floor + 38, "note")
        if more:
            more(page, x + beside(wide), floor + 78, wide - beside(wide))

    return Drawing(lambda wide: (0 if beside(wide) else 56) + 118 + (104 if more else 66), draw)
