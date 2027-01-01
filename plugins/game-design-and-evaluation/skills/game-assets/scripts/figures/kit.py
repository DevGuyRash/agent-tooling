"""What the parts of a page are drawn with, besides the boxes of paper: headings, models that stand on the page's own floor, and rows of them. Plain Python."""
import re
from typing import NamedTuple

from paper import Box, Drawing, Gap, Grid, Pad, Picture, Row, Stack, Words  # noqa: F401, the parts take them from here
from paper import type as letters
from photo import Shot, bounds, landed, outer, standing
from photo import shade as shade_of
from rigs import SIDES  # noqa: F401, where the camera stands for each side, as degrees round from the front and up from the floor

HERO = (-28, 9)  # a little from one side and a little from above, the way things are met
SHADE = 0.42  # how far a shade may reach past its model, as a share of the model


class Heading(Box):
    """The name of a part, and one plain line about how to read it. Within a stage of making a model the page has written a heading already, so there it's a small one."""

    def __init__(self, title, says=""):
        self.title, self.says = title, says

    def lines(self, page, wide):
        """The name in as many lines as it takes, how it's set and how far the first line lies under the top."""
        style = "label" if page.stage else "title"
        return Words(self.title, style, most=3).lines(page, wide)[0], style, 30 if page.stage else 62

    def tall(self, page, wide):
        lines, style, _ = self.lines(page, wide)
        return (46 if page.stage else 84) + (len(lines) - 1) * page.style(style).size * page.style(style).leading

    def put(self, page, x, y, wide):
        lines, style, down = self.lines(page, wide)
        for i, text in enumerate(lines):
            across = page.words(text, x, y + down, style, "type", tag="h2" if not i else "+")
            down += page.style(style).size * page.style(style).leading if i < len(lines) - 1 else 0
        note = page.style("note")
        if self.says and wide > 900 and across + letters.width(self.says, note.face, note.size) < wide - 60:
            page.words(self.says, x + wide, y + down, "note", align="right")


heading = Heading


class Turned(NamedTuple):
    """How much of the page a model has for being turned in a browser."""

    keys: float  # how far down the page the keys for that go
    room: tuple  # what it may fill with its shadow, as left, top, right and foot
    low: float  # how far down it may reach itself


def stand(page, model, x, y, unit, around=0, up=4, far=0.0, skin="own", clip="", at=0.0, says="", shade=True, live=None, fade=1.0, z=1):
    """Stands a model on the page: the middle of its floor comes to (x, y), and a metre is unit units long. Its picture holds just the model, and its shade lies under everything
    that stands. live: a Turned, for somebody who has the page in a browser and can take hold of the model there. Gives back the box it fills, as left, top, right, foot."""
    if model.flat:  # a picture stands there like a card
        left, foot, right, top = bounds(model.outline, 0, 0)
        page.picture(model.file, x + left * unit, y - top * unit, (right - left) * unit, (top - foot) * unit, z=z, says=says or model.name, fade=fade)
        return x + left * unit, y - top * unit, x + right * unit, y
    outline = model.outline_of(clip)
    left, foot, right, top = bounds(outline, around, up, far)
    side = max(right - left, top - foot)
    edge = side * 0.015  # the same however large it stands, so that a page of another width takes the same pictures
    frame = tuple(round(value, 6) for value in (left - edge, foot - edge, right + edge, top + edge))
    floored = 0 < up < 60  # from below a floor would hide it, and from above nothing stands on one
    shot = Shot(model.file, around, up, frame, round(far, 6), skin, clip, round(at, 4), floor="shade" if floored else "")
    place = lambda box: (x + box[0] * unit, y - box[3] * unit, (box[2] - box[0]) * unit, (box[3] - box[1]) * unit)
    turns = dict(kind="turn", id=len(page.marks), model=model.file, frame=frame, far=far, around=around, up=up, reach=model.reach, tall=model.size[2], foot=model.foot, **live._asdict()) if live and far else None
    if shade and floored:
        reach = side * SHADE
        wider = tuple(round(value, 6) for value in (left - reach, foot - reach * 0.8, right + reach, foot + max(side * 0.34, (top - foot) * 0.5)))
        page.picture(shade_of(shot._replace(frame=wider)), *place(wider), z=0, soft=0.45, fade=fade, live=turns and dict(kind="shade", of=turns["id"]))
    page.picture(shot, *place(frame), z=z, says=says or f"{model.name}, {model.what(clip, skin)}", live=turns, fade=fade)
    return x + left * unit, y - top * unit, x + right * unit, y - foot * unit


class Place:
    """One model on a floor: which, from where, dressed in what, in the middle of what, and what's written under it."""

    def __init__(self, model, around=0, up=4, words="", skin="own", clip="", at=0.0, far=0.0, unit=1.0):
        around, up, far = (0, 0, 0.0) if model.flat else (around, up, far)  # a flat picture is always seen from the front
        self.model, self.around, self.up, self.words, self.skin, self.clip, self.at, self.far = model, around, up, words, skin, clip, at, far
        self.unit = unit  # how long a metre of it is beside a metre of the others
        self.left, self.foot, self.right, self.top = (value * unit for value in bounds(model.outline_of(clip), around, up, far))
        self.lift = 0.0  # how far above the floor the middle of its own floor comes, in the measure of the others
        if abs(up) > 45:  # seen from above or below it lies there like a drawing, and its edge stands on the line
            self.lift, self.foot, self.top = -self.foot, 0.0, self.top - self.foot


class Line(Box):
    """Models on one floor, all at one scale, as wide as the page has room for. most: how tall the tallest may get. gap: between two of them, in units.
    under: how many units there are below the floor, for what's written there."""

    def __init__(self, places, most=520, gap=34, under=64, style="note", colour="ink"):
        self.places, self.most, self.gap, self.under, self.style, self.colour = places, most, gap, under, style, colour
        self.keys = None  # how far down the page the keys go to turn them with, where a browser may do that

    def fit(self, wide):
        """How many units a metre gets, and how many the floor lies under the top."""
        room = wide - self.gap * (len(self.places) - 1)
        across = [place.right - place.left for place in self.places]
        unit = room / max(sum(across), 1e-9)
        unit = min(unit, self.most / max(max(place.top - min(place.foot, 0) for place in self.places), 1e-9))
        return unit, max(place.top for place in self.places) * unit

    def middles(self, wide):
        """How far along the middle of each lies."""
        unit = self.fit(wide)[0]
        widths = [(place.right - place.left) * unit for place in self.places]
        spare = (wide - sum(widths) - self.gap * (len(widths) - 1)) / len(widths)  # shared out, so that they stand evenly across the page
        return [sum(widths[:i]) + (spare + self.gap) * i + (spare + across) / 2 for i, across in enumerate(widths)], widths, spare

    def readable(self, page, wide):
        """Whether what's written under each has room there, beside what's written under the next."""
        style = page.style(self.style)
        edges = [(middle - long / 2, middle + long / 2) for middle, place in zip(self.middles(wide)[0], self.places) for long in [letters.width(place.words or "", style.face, style.size, style.spread)]]
        return edges[0][0] >= -1 and edges[-1][1] <= wide + 1 and all(one[1] + 6 <= other[0] for one, other in zip(edges, edges[1:]))

    def tall(self, page, wide):
        unit, over = self.fit(wide)
        return over + max(-min(place.foot for place in self.places) * unit, 0) + self.under

    def put(self, page, x, y, wide):
        unit, over = self.fit(wide)
        middles, widths, spare = self.middles(wide)
        floor = y + over
        lowest = floor + max(-min(place.foot for place in self.places) * unit, 0)
        for place, across, middle in zip(self.places, widths, [x + middle for middle in middles]):
            live = self.keys and Turned(self.keys, (x - self.gap / 2, y - self.gap, x + spare + across + self.gap / 2, lowest + self.under + 2 * self.gap), lowest + 0.6 * self.under)
            stand(page, place.model, x + spare / 2 - place.left * unit, floor - place.lift * unit, unit * place.unit, place.around, place.up, place.far, place.skin, place.clip, place.at, live=live)
            if place.words:
                page.words(place.words, middle, lowest + self.under - 14, self.style, self.colour, align="middle")
            x += spare + across + self.gap


def grade(load):
    """The colour of a grade by its name in the look: the first two are good, the middle one fair and the last two heavy, just as the words have it."""
    return f"grade{sum(load > edge for edge in (1 / 6, 1 / 3, 2 / 3, 5 / 6))}"


HUE = re.compile(r"(#[0-9a-f]{6}) ([\d.]+)%")  # colours and how much of each there is, as facts writes them


def strip(page, said, x, y, wide, tall):
    """The colours of a model side by side, each as wide as its share."""
    hues = [(hue, float(share)) for hue, share in HUE.findall(said)]
    whole = sum(share for _, share in hues) or 1
    for hue, share in hues:
        page.panel(x, y, max(wide * share / whole - 2, 1), tall, hue, corner=min(4, wide * share / whole / 3))
        x += wide * share / whole


def line(number):
    """A number on a line of its own, after what it counts."""

    def draw(page, x, y, wide, tall):
        page.line([(x, y), (x + wide, y)], 1)
        if len(HUE.findall(number["said"])) > 1:
            across = wide * 0.62
            strip(page, number["said"], x + wide - across, y + 13, across, 20)
        else:
            colour = "grade4" if number["wrong"] else grade(number["load"]) if number["load"] is not None else "ink" if number["state"] == "known" else "soft"
            across = page.words(Words(number["said"], "label", most=1).lines(page, wide * 0.6)[0][0], x + wide, y + 31, "label", colour, align="right")
        page.words(Words(number["title"], "note", most=1).lines(page, wide - across - 16)[0][0], x, y + 31, "note", "ink")

    return Drawing(44, draw)


def fitted(text, style, wide, most, page):
    """How large a line can be set so that it's as wide as there's room and no larger than most."""
    wears = page.style(style)
    return min(most, wide / max(letters.width(text, wears.face, 1, wears.spread), 1e-6))


def feel(model, more=1.0):
    """How far the camera stands from it for a picture that's to look like one, and not like a drawing. more: how many times as far as the page has it otherwise."""
    return standing(model.reach, model.far * more)


def spread_over(along, many, closes):
    """Which moments of a movement show it best: as many as asked for, equally far apart on the way it goes. along: how much of the way is done at each of its moments."""
    steps = len(along) - 1
    out = []
    for i in range(many):
        goal = i / (many if closes else max(many - 1, 1))
        k = next((k for k in range(steps) if along[k + 1] >= goal), steps - 1)
        part = (goal - along[k]) / max(along[k + 1] - along[k], 1e-9)
        out.append(min(1.0, (k + min(max(part, 0), 1)) / steps))
    return out


THIN, EMPTY, CELLS = 0.01, 0.02, 40  # how thick a thing is at least as a share of how long it is, and how much of so many cells along each side of its picture it fills at least


def lost(ask, models, part):
    """Why a part of a page would show next to nothing of these models, if that's so and nobody asked for that part. Whoever draws it reads photo.stages:body."""
    if part in ask.chosen:
        return ""
    why = ""
    for model in models:
        left, foot, right, top = bounds(model.outline, *HERO)
        long, shape = max(right - left, top - foot), outer(landed(model.outline, *HERO))
        area = abs(sum(a * d - b * c for (a, b), (c, d) in zip(shape, shape[1:] + shape[:1]))) / 2
        filled = {(int((x - left) / long * CELLS), int((y - foot) / long * CELLS)) for x, y in landed(model.told["body"], *HERO)}
        if area >= THIN * long**2 and len(filled) >= EMPTY * CELLS**2:
            return ""
        why = "it's too thin to be made out there" if area < THIN * long**2 else "its parts lie so far apart that they can't be made out there"
    return why
