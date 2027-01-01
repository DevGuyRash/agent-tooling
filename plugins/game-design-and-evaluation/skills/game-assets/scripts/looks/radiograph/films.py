"""What hangs in the dark room: films on boxes full of light, with what a doctor wrote on them. Plain Python."""
from itertools import chain, count
import math
from pathlib import Path

from figures import Live, figure
from figures.cover import headline
from figures.kit import HERO, Drawing, Gap, Grid, Row, Stack, Words, fitted, spread_over
from figures.outlines import KNOWN, outline
from looks.drawing import chance
from looks.drawing.boxes import InHand, Pairs, Spread, arranged, became, faced, far as distance, few, in_versions, moving, opens, plainly, reaches, seen, usual, versions
from looks.drawing.fitting import fills
from looks.drawing.lines import moved, nice, outlines
from paper import Box
from paper import type as letters
from photo import Art, Shot, standing

FRAME, ROOM = 20, 14  # how much light shows round the films on a box, and between two of them
FILM, BURNT, LIGHT, WAX = "#04070b", "#cfe4ee", "#eef9fe", "#ff5a3c"
SIZES = (0.03, 0.04), (0.06, 0.09), (0.09, 0.13), (0.13, 0.18), (0.18, 0.24), (0.24, 0.30), (0.35, 0.43)  # real films, in metres. Beyond those each is twice as long as the one before
DARK = dict(sweep=[(0.0, FILM), (1.0, FILM)], lights=[])
SHEET = dict(sweep=[(0.0, "#fdfdf8"), (1.0, "#f6f6ee")], lights=[])
SIDE, OVER = 84, 54  # how much of the wall is left free beside a box, and over the next one
FAR = 7.0  # the tube stands well away, so that near things don't loom


class Film(Box):
    """A radiograph on its film, with what's burnt into its corner. frame: what it shows, in metres, as a photo.Shot has it. told: more for _ray.film()."""

    def __init__(self, model, around, up, frame, far=0.0, says="", burnt="", **told):
        self.model, self.around, self.up, self.frame, self.far, self.says, self.burnt, self.told = model, around, up, tuple(round(v, 6) for v in frame), round(far, 6), says, burnt, told
        self.shape = (frame[2] - frame[0]) / (frame[3] - frame[1])

    def tall(self, page, wide):
        return wide / self.shape

    def put(self, page, x, y, wide, live=None):
        tall = self.tall(page, wide)
        plate(page, x, y, wide, tall)
        page.picture(Art("looks.radiograph._ray:film", self.model.file, dict(self.told, around=self.around, up=self.up, frame=self.frame, far=self.far)), x, y, wide, tall, corner=9,
                     says=f"{self.model.name}, a radiograph{self.says}", live=live)
        if self.burnt:
            lines = Words(self.burnt, "note", most=2).lines(page, wide - 40)[0]
            long = max(letters.width(line, "typed", page.style("note").size) for line in lines)
            down = y + 9 if not self.told.get("name") else y + tall - 18 - 28 * len(lines)
            page.panel(x + 8, down, long + 26, 28 * len(lines) + 8, FILM, corner=6, fade=0.62, z=1.6)  # so that it can be read wherever something bright lies under it
            for i, line in enumerate(lines):  # over the picture, or at its foot where a name lies at the top
                page.words(line, x + 20, y + 34 + 28 * i if not self.told.get("name") else y + tall - 18 - 28 * (len(lines) - 1 - i), "note", BURNT)


def plate(page, x, y, wide, tall):
    """The dark of a film. Words that lie on it take their colour from it."""
    page.ground(x + 4, y + 4, wide - 8, tall - 8, DARK, z=0.4)
    page.shape([[(x + a, y + b) for a, b in ((9, 0), (wide - 9, 0), (wide, 9), (wide, tall - 9), (wide - 9, tall), (9, tall), (0, tall - 9), (0, 9))]], FILM, z=0.3)


class Photograph(Box):
    """A flat picture among the films: a print on white paper, with its name typed under it."""

    def __init__(self, model):
        self.model, self.shape = model, model.size[0] / (model.size[2] + 0.09)

    def tall(self, page, wide):
        return wide / self.shape

    def put(self, page, x, y, wide):
        tall, edge = self.tall(page, wide), 0.03 * wide
        page.ground(x, y, wide, tall, SHEET, z=0.4)
        page.picture(self.model.file, x + edge, y + edge, wide - 2 * edge, (wide - 2 * edge) / self.model.size[0] * self.model.size[2], says=self.model.name)
        page.words(Words(self.model.name, "note", most=1).lines(page, wide - 2 * edge)[0][0], x + edge, y + tall - 14, "note")


class Lit(Box):
    """A box full of light on the dark wall, which films hang on."""

    def __init__(self, box, glows=1.0):
        self.box, self.glows = box, glows

    def tall(self, page, wide):
        return self.box.tall(page, wide - 2 * FRAME) + 2 * FRAME + 14

    def put(self, page, x, y, wide):
        tall, wall, more = self.tall(page, wide), page.colour("ground"), OVER
        half = (tall / 2 + more) / page.wide
        if wide > 0.8 * page.wide:  # what it throws on the wall, unless something else hangs beside it there
            page.ground(0, y - more, page.wide, tall + 2 * more, dict(sweep=[(0.0, wall), (1.0, wall)], lights=[(0.5, half, 0.62, half, "#4f86a3", 0.62 * self.glows)]), z=0.01)
        for k in range(7):
            page.panel(x - 3 * k - 4, y - 3 * k - 4, wide + 6 * k + 8, tall + 6 * k + 8, "#a9dcf5", corner=14 + 3 * k, fade=0.05 * self.glows, z=0.02)
        page.panel(x, y, wide, tall, "#2a353c", corner=12, z=0.03)
        page.panel(x + 2, y + 2, wide - 4, 3, "#5d707b", corner=2, z=0.04)
        page.ground(x + 7, y + 7, wide - 14, tall - 14, dict(sweep=[(0.0, "#ffffff"), (0.5, LIGHT), (1.0, "#d9edf6")], lights=[]), z=0.05)
        page.panel(x + 7, y + 7, wide - 14, 9, "#46555e", z=0.45)  # the strip that films are clipped under
        page.panel(x + 7, y + 7, wide - 14, 2, "#8b9ea9", z=0.46)
        self.box.put(page, x + FRAME, y + FRAME + 7, wide - 2 * FRAME)


def hung(box, over=OVER, under=0):
    return Spread(Lit(box), SIDE, over, under)


def side_by_side(films, wide, room=ROOM):
    """How wide each film is, so that all in a row come out equally tall and fill it."""
    whole = sum(film.shape for film in films)
    return [(wide - room * (len(films) - 1)) * film.shape / whole for film in films]


class Hung(Box):
    """Films in a row, all equally tall."""

    def __init__(self, films, room=ROOM):
        self.films, self.room = films, room

    def tall(self, page, wide):
        return self.films[0].tall(page, side_by_side(self.films, wide, self.room)[0])

    def put(self, page, x, y, wide):
        for film, across in zip(self.films, side_by_side(self.films, wide, self.room)):
            film.put(page, x, y, across)
            x += across + self.room


# --- the first film ----------------------------------------------------------------------------------------------------------------------


def lens(ask, models):
    """The finished model from the same place, for a browser to show through a lens over the films."""
    if len(models) > 1 or models[0].flat:
        return Live(())
    film = ask.film
    dots = round(1408 * 1.2), round(1408 * 1.2 / film.shape)
    return Live(tuple(Path(__file__).with_name(name) for name in ("lens.js", "lens.css")), pictures=dict(own=(Shot(film.model.file, film.around, film.up, film.frame, film.far, floor=""), dots)))


@figure("cover", "", "a radiograph with the name in letters of lead, and a ruler of lead at its edge", look="radiograph", edge=True, live=lens, first=faced, flat=True)
def cover(ask, models):
    if len(models) == 1 and not models[0].flat:
        return Stack(hung(Large(ask, models[0])), Table(InHand(ask, models[0], 60, 10)) if InHand.there(ask, models) else None)
    asked = ask.words and Spread(Words(f"“{ask.words}”", "lead", even=True, to=1100), SIDE, 4, 6)
    return Stack(Spread(heading(ask.title), SIDE), asked or None, *[hung(Wall(ask, row), over=26) for row in arranged(ask, models)])


opens("radiograph")


class Wall(Box):
    """A row of films, all equally tall. The versions of one thing hang closer together than two things do."""

    def __init__(self, ask, row):
        self.ask, self.row = ask, row
        every = [model for _, some in row for model, _ in some if not model.flat]
        shape = min(1.25, max([0.62, *(across(model, ask) for model in every)]))
        names = [thing or name for thing, some in row for _, name in some if (thing or name).strip()]
        most = min([0.060, *(0.84 * shape * letters.face("lead").capital / letters.line(name, "lead", -0.02)[1] for name in names)])  # one size for all of a row
        self.groups = [Hung([Photograph(model) if model.flat else named(ask, model, shape, most, thing or name, name if thing else "") for model, name in some], 8 if thing else ROOM) for thing, some in row]

    def pick(self, wide):
        """Next to each other, or under each other where the page is narrow."""
        under = [Row(*[Words(model.credit, "note", "#2b3a43") if model.credit else Gap(0) for model, _ in some], gap=ROOM) if any(model.credit for model, _ in some) else None for _, some in self.row]
        groups = [Stack(group, words and Gap(16), words) for group, words in zip(self.groups, under)]
        return Row(*groups, gap=44) if wide > 900 else Stack(*groups, gap=30)

    def tall(self, page, wide):
        return self.pick(wide).tall(page, wide)

    def put(self, page, x, y, wide):
        self.pick(wide).put(page, x, y, wide)


def heading(text):
    return Drawing(150, lambda page, x, y, wide, tall: page.words(text, x, y + 132, "name", size=min(118, 0.9 * wide / max(letters.width(text, "lead", 1, -0.02), 1e-6)), tag="h1"))


def across(model, ask):
    return fills(model.outline, *seen(ask, model), standing(model.reach, FAR)).shape * 0.8


def lead(text, wide, most):
    """How high the capitals of a name can be so that it's as wide as there's room for, and how far apart that is from its middle to its ends."""
    face, whole = letters.face("lead"), letters.line(text, "lead", -0.02)[1]
    high = min(most, wide / whole * face.capital)
    return high, whole * high / face.capital / 2


def named(ask, model, shape, most, name, burnt=""):
    """A film of any shape, with the model in it and a name over it, whose capitals take at most that share of its height. burnt: what's written into its corner."""
    around, up = seen(ask, model)
    far = standing(model.reach, FAR)
    left, foot, right, top = fills(model.outline, around, up, far)
    wide = max((right - left) / 0.86, (top - foot) / (0.75 if burnt else 0.80) * shape)
    tall = wide / shape
    middle, low = (left + right) / 2, foot - (0.14 if burnt else 0.09) * tall  # with room under it for what's burnt in
    high, _ = lead(name, 0.84 * wide, most * tall)
    frame = middle - wide / 2, low, middle + wide / 2, low + tall
    return Film(model, around, up, frame, far, burnt=burnt, name=name, size=round(high, 6), spot=(round(middle - wide / 2 + 0.05 * wide, 6), round(low + tall - high - 0.045 * tall, 6)),
                says=f" {model.what()}")


class Large(Box):
    """The model on as many films as it takes, across the whole box, with somebody in front of it where it's large enough for that, and what a doctor wrote on it."""

    MOST = 7  # how many films there may be side by side, or over each other, before larger ones are taken

    def __init__(self, ask, model):
        self.ask, self.model = ask, model
        self.around, self.up = ask.view or HERO
        self.far = standing(model.reach, FAR)
        self.bounds = left, foot, right, top = fills(model.outline, self.around, self.up, self.far)
        wide, tall = 1.14 * (right - left), 1.17 * (top - foot)
        for across, over in chain(SIZES, ((SIZES[-1][0] * 2**k, SIZES[-1][1] * 2**k) for k in count(1))):  # the smallest that will do
            if wide > tall and math.ceil(wide / across) == 1 or math.ceil(wide / across) == 1 < math.ceil(tall / over):
                across, over = over, across  # a single one can lie on its side
            self.columns, self.rows = math.ceil(wide / across), math.ceil(tall / over)
            if max(self.columns, self.rows) <= self.MOST:
                break
        self.film = across, over
        middle, spare = (left + right) / 2, self.rows * over - (top - foot)
        low = foot - min(0.42 * spare, 0.09 * (top - foot))
        self.frame = middle - self.columns * across / 2, low, middle + self.columns * across / 2, low + self.rows * over
        size, half = lead(ask.title, 0.6 * self.columns * across, 0.045 * self.rows * over)
        edge = 0.022 * self.columns * across
        self.name = self.frame[0] + edge, self.frame[3] - edge, self.frame[0] + edge + 2 * half, self.frame[3] - edge - size  # left, top, right and foot of it, in metres
        self.shown = ask.film = Film(model, self.around, self.up, self.frame, self.far, name=ask.title, size=round(size, 6), spot=(round(self.frame[0] + edge, 6), round(self.frame[3] - edge - size, 6)))

    def tall(self, page, wide):
        return self.shown.tall(page, wide)

    def put(self, page, x, y, wide):
        tall, unit, model = self.tall(page, wide), wide / (self.frame[2] - self.frame[0]), self.model
        self.shown.put(page, x, y, wide, dict(kind="lens"))
        left, foot, right, top = self.bounds
        at = lambda across, up: (x + (across - self.frame[0]) * unit, y + (self.frame[3] - up) * unit)
        luck = chance(model.name, "films")
        for k in range(1, self.columns):  # light comes through between them
            a = x + k * wide / self.columns
            page.line([(a, y), (a, y + tall)], 13, LIGHT, fade=0.10, z=1.4)
            page.line([(a, y), (a, y + tall)], 4.5, LIGHT, z=1.5)
        for k in range(1, self.rows):
            b = y + k * tall / self.rows
            page.line([(x, b), (x + wide, b)], 13, LIGHT, fade=0.10, z=1.4)
            page.line([(x, b), (x + wide, b)], 4.5, LIGHT, z=1.5)
            for i in range(self.columns):  # and strips of tape hold the lower ones
                if luck.random() < 0.55:
                    a = x + (i + luck.uniform(0.3, 0.7)) * wide / self.columns
                    page.shape([[(a - 34 + luck.uniform(-3, 3), b - 11), (a + 34, b - 11 + luck.uniform(-3, 3)), (a + 34 + luck.uniform(-3, 3), b + 11), (a - 34, b + 11 + luck.uniform(-3, 3))]], "#dfe8dc", fade=0.62, z=1.55)
        ruler(page, model, x + wide - 26, at(0, foot)[1], unit, top if self.up < 60 else top - foot, self.written(page, at, unit, min(1.0, max(0.55, wide / 1300))))
        high, _ = KNOWN["person"]
        if model.size[2] > 0.95 and high * unit < 0.94 * tall and self.up < 40:  # somebody stands before the box, where the films are tall enough for them
            rings, across = outline("person")
            width = across * high * unit
            right_ = at(right, 0)[0] + 30 + width < x + wide - 120
            a = min(at(right, 0)[0] + 0.05 * wide, x + wide - 130 - width) if right_ else max(x + 24, at(left, 0)[0] - 0.05 * wide - width)
            floor = at(0, foot)[1] + 0.03 * tall
            ring = [[(a + px * high * unit, floor - py * high * unit) for px, py in one] for one in rings]
            page.line(ring[0], 7, "#bfe6f8", closed=True, fade=0.9, z=2.0)  # the light behind them runs round their edges
            page.shape(ring, "#1d2f3a", z=2.01)
        page.area("cover", x, y, wide, tall)

    def took(self):
        """How many films it took, and how large each is, which says how large the model is."""
        (across, over), many = (distance(value, self.model.imperial) for value in self.film), self.columns * self.rows
        return f"Taken on {many} films, each {across} by {over}." if many > 1 else f"Taken on one film, {across} by {over}."

    def written(self, page, at, unit, large):
        """What a doctor would ring and point at, in grease pencil. large: how large they write. Gives back where the words are, as (left, top, right, foot)."""
        left, foot, right, top = self.bounds
        known = {number["name"]: number for number in self.model.numbers if number["state"] == "known"}
        tall = (top - foot) * unit
        x, y = at((left + right) / 2, top)
        said, which = reaches(self.model)
        said += " long" * (which == "long")  # a ruler beside it says already that it's how tall it is
        size, high = 46 * large, 36 * large  # of the letters, and of their capitals
        wide = letters.width(said, "hand", size)
        a = self.within(at, at(right, 0)[0] + 12 - (wide if at(right, 0)[0] + 140 > at(self.frame[2], 0)[0] - 120 else 0), wide)
        b = max(y + 30, at(0, self.frame[3])[1] + 130 * large)
        wax(page, said, a, b, size)
        taken = [(a, b - high, a + wide, b + 0.3 * high)]
        bones = known.get("bones")
        if bones and bones["said"] not in ("none", "0"):
            said = f"{bones['said']} bones"
            wide = letters.width(said, "hand", size)
            a, b = at(left + 0.27 * (right - left), top)
            a = self.within(at, max(a, at(self.frame[0], 0)[0] + 330 * large) - wide / 2, wide)
            b = max(b - 0.03 * tall, at(0, self.frame[3])[1] + 74 * large)  # over all of it, where there's room for that
            ends, low = at(*self.name[2:])
            if a < ends + 12 and b - high < low + 10:  # and under its name, where that's long
                b = low + 10 + high
            wax(page, said, a, b, size)
            taken.append((a, b - high, a + wide, b + 0.3 * high))
            arrow(page, (a + 0.70 * wide, b + 18), at((left + right) / 2 - 0.03 * (right - left), foot + 0.56 * (top - foot)))
        under = known.get("goes_into_the_ground")
        if under and under["value"] and under["value"] > 0.004 * self.model.reach:
            a, b = at((left + right) / 2, foot)
            loop(page, a, b, min(0.30 * (right - left) * unit, 300), 34, chance(self.model.name, "loop"))
            wide = wax(page, f"{under['said']} into the ground", a, b - 46, 40 * large, align="middle")
            taken.append((a - wide / 2, b - 46 - high, a + wide / 2, b - 46 + 0.3 * high))
        return taken

    def within(self, at, begins, wide):
        """Where words begin when they keep to one film, as far as they fit on one, and don't run across the light between two."""
        each = (self.frame[2] - self.frame[0]) / self.columns
        for k in range(self.columns):
            a, b = (at(self.frame[0] + (k + side) * each, 0)[0] for side in (0, 1))
            if a <= begins + wide / 2 < b and b - a > wide + 32:
                return min(max(begins, a + 16), b - 16 - wide)
        return begins


def wax(page, text, x, y, size, align="left", turn=-3.0):
    """Words in grease pencil, not quite straight. Gives back how wide they are."""
    shapes, wide = outlines(text, "hand", size)
    left = x - {"left": 0, "middle": wide / 2, "right": wide}[align]
    for rings in shapes:
        page.shape(moved(rings, left, y, turn), WAX, z=2.6)
        for ring in moved(rings, left, y, turn):
            page.line(ring, 2.2, WAX, closed=True, z=2.6)
    return wide


def loop(page, x, y, wide, tall, luck):
    """Something ringed twice in one go."""
    points = [(x + (wide + 7 * math.sin(2.3 * t) + 5 * t / 6.3) * math.cos(t - 0.4), y + (tall + 4 * math.cos(1.7 * t) + 3 * t / 6.3) * math.sin(t - 0.4)) for t in (0.14 * k + luck.uniform(-0.01, 0.01) for k in range(84))]
    page.line(points, 5, WAX, fade=0.92, z=2.55)


def arrow(page, a, b):
    """A line somebody drew from one place to another, with a head."""
    bend = (a[0] + b[0]) / 2 - 0.12 * (b[1] - a[1]), (a[1] + b[1]) / 2 + 0.12 * (b[0] - a[0])
    way = [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * bend[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * bend[1] + t * t * b[1]) for t in (k / 20 for k in range(21))]
    page.line(way, 5, WAX, fade=0.92, z=2.55)
    along = math.atan2(b[1] - way[-4][1], b[0] - way[-4][0])
    for side in (-0.5, 0.5):
        page.line([b, (b[0] - 30 * math.cos(along + side), b[1] - 30 * math.sin(along + side))], 5, WAX, fade=0.92, z=2.55)


def ruler(page, model, x, floor, unit, top, taken=()):
    """Marks of lead up the edge of a film. What stands near a tube looks larger than it is, so they lie where they tell the true height of the model at its top, and not at the film. taken: where something
    else is written, as (left, top, right, foot)."""
    high = model.size[2]
    if high * unit < 60:  # it lies flat, so there's nothing to measure
        return
    unit = unit * top / high
    step = nice(max(high / 7, 38 / unit))  # with room for a word from mark to mark
    many = int(high / step + 0.03)
    page.line([(x, floor), (x, floor - many * step * unit)], 2, BURNT, fade=0.9)
    for i in range(5 * many + 1):
        whole = i % 5 == 0
        y = floor - i * step / 5 * unit
        page.line([(x - (18 if whole else 9), y), (x, y)], 2 if whole else 1.4, BURNT, fade=0.9)
        if whole and i:
            text = distance(i // 5 * step, model.imperial)
            begins = x - 28 - letters.width(text, page.style("note").face, 19)
            if not any(begins < right and x - 28 > left and y - 12 < foot and y + 12 > top_ for left, top_, right, foot in taken):
                page.panel(begins - 6, y - 12, x - 22 - begins, 24, FILM, corner=4, fade=0.78, z=1.9)  # over the model, and over the light that comes through between two films
                page.words(text, x - 28, y + 7, "note", BURNT, size=19, align="right")


@figure("outside", "From outside", "a photograph of the finished thing, so that nobody has to guess, with what was asked for, how large the films are that it took, and the first few numbers", look="radiograph",
        edge=True, needs=lambda ask, models: "" if len(models) == 1 else "it takes one model")
def outside(ask, models):
    return Spread(Beneath(ask, models[0], Large(ask, models[0]).took()), SIDE + 20, OVER - 4)


class Table(Box):
    """Where the patient lies, under a lamp in the dark."""

    def __init__(self, box):
        self.box = box

    def tall(self, page, wide):
        return self.box.tall(page, wide) + 40

    def put(self, page, x, y, wide):
        tall, wall = self.tall(page, wide), page.colour("ground")
        half = tall / 2 / page.wide
        page.ground(0, y, page.wide, tall, dict(sweep=[(0.0, wall), (1.0, wall)], lights=[(0.5, half, 0.46, half, "#c9e2ee", 0.72)]), z=-5)
        page.words("The patient. Take hold of it and turn it", x + wide / 2, y + 48, "note", BURNT, align="middle", z=3)
        self.box.put(page, x, y + 40, wide)


class Beneath(Box):
    """Under the first box: a photograph of the finished thing, so that nobody has to guess, with what was asked for and the first few numbers beside it."""

    def __init__(self, ask, model, took):
        words = model.words or ask.words
        said = Stack(words and Words(f"“{words}”", "lead", even=True), words and Gap(16), Words(". ".join(filter(None, [model.credit, took])), "note"))
        line = headline(model, across=True)
        self.model, self.rest = model, Stack(said, line if line.boxes else None, gap=38)
        view = ask.view or HERO
        far = standing(model.reach, FAR)
        left, foot, right, top = fills(model.outline, *view, far)
        room = 0.07 * max(right - left, top - foot)
        self.frame = left - room, foot - room, right + room, top + room
        self.shot = Shot(model.file, *view, tuple(round(v, 6) for v in self.frame), round(far, 6), floor="")
        self.shape = (self.frame[2] - self.frame[0]) / (self.frame[3] - self.frame[1])

    def plan(self, wide):
        """How wide and how tall the print is, and whether the words stand beside it."""
        across = min(0.42 * wide, 430 * self.shape, 620) if wide > 1000 else min(wide, 480 * self.shape)
        return max(across, 270), across / self.shape, wide > 1000  # what's narrow has some paper beside it, so that the words under it fit on that

    def tall(self, page, wide):
        across, high, beside = self.plan(wide)
        rest = self.rest.tall(page, wide - across - 90 if beside else wide)
        return max(high + 60, rest) if beside else high + 60 + 40 + rest

    def put(self, page, x, y, wide):
        across, high, beside = self.plan(wide)
        for k in range(6):
            page.panel(x - 3 * k, y + 6 - 2 * k, across + 6 * k, high + 60 + 5 * k, "#000000", corner=3 + 3 * k, fade=0.09, z=0.3)
        page.ground(x, y, across, high + 60, dict(sweep=[(0.0, "#f4f6f4"), (1.0, "#e2e7e7")], lights=[]), z=0.4)
        page.ground(x + 14, y + 14, across - 28, high + 4, dict(sweep=[(0.0, "#c8d6dc"), (1.0, "#9fb3bd")], lights=[]), z=0.5)
        page.picture(self.shot, x + 14 + (across - 28 - (high - 10) * self.shape) / 2, y + 20, (high - 10) * self.shape, high - 10, z=1, says=f"{self.model.name}, a photograph")
        says = "As it looks from outside"
        page.words(says, x + 16, y + high + 45, "note", "#33434c", size=fitted(says, "note", across - 32, page.style("note").size, page), z=2)
        page.shape([[(x + across / 2 - 46, y - 13), (x + across / 2 + 44, y - 16), (x + across / 2 + 46, y + 12), (x + across / 2 - 44, y + 15)]], "#dfe8dc", fade=0.7, z=2)
        if beside:
            rest = wide - across - 90
            self.rest.put(page, x + across + 90, y + (high + 60 - self.rest.tall(page, rest)) / 2, rest)
        else:
            self.rest.put(page, x, y + high + 100, wide)


# --- from every side ---------------------------------------------------------------------------------------------------------------------


@figure("around", "From three sides", "films from the front, the side and above, at one scale. A ray sees front and back at once", stages=("modelling", "camera"), look="radiograph", edge=True, needs=few("around"), settings=usual("around"))
def around(ask, models):
    if ask.sides:  # somebody named the sides they want to see
        return plainly("around", ask, models, SIDE, 60)
    return Spread(Stack(*[projections(model, len(models) > 1) for model in models], gap=40), SIDE, OVER)


def projections(model, several):
    films = []
    for says, (turn, up) in (("From the front", (0, 0)), ("From the side", (90, 0)), ("From above", (90, 90))):
        left, foot, right, top = fills(model.outline, turn, up)
        films.append((says, turn, up, left, foot, right, top))
    edge = 0.09 * max(max(right - left, top - foot) for *_, left, foot, right, top in films)

    def row(some):
        """All of a row are equally tall, and all of them at one scale. None is much taller than the row is wide, so whatever is slim has some dark beside it."""
        tall = max(top - foot for *_, foot, _, top in some) + 2.6 * edge
        spare = max(0.0, 0.94 * tall - sum(right - left + 2 * edge for *_, left, _, right, _ in some)) / len(some) / 2
        out = []
        for says, turn, up, left, foot, right, top in some:
            left, right = left - spare, right + spare
            low = (foot + top - tall - 0.4 * edge) / 2 if up else max(foot - edge - 0.3 * (tall - (top - foot) - 2.6 * edge), (foot + top - tall) / 2)
            out.append(Film(model, turn, up, (left - edge, low, right + edge, low + tall), says=f" {says.lower()}", burnt=(f"{model.name}. " if several else "") + says))
        return Hung(out)

    class Best(Box):
        """One row or two, whichever shows it larger."""

        def rows(self, wide):
            one, two = [row(films)], [row(films[:1]), row(films[1:])]
            if several or wide < 900:
                return one if several else [row([film]) for film in films]
            scale = lambda rows: min(side_by_side(some.films, wide)[0] / (some.films[0].frame[2] - some.films[0].frame[0]) for some in rows)
            return two if scale(two) > 1.7 * scale(one) else one

        def box(self, wide):
            return Stack(*[Lit(some) for some in self.rows(wide)], gap=OVER)  # so that the light of one doesn't reach the next, and a long page can be cut there

        def tall(self, page, wide):
            return self.box(wide).tall(page, wide)

        def put(self, page, x, y, wide):
            self.box(wide).put(page, x, y, wide)

    return Best()


# --- cut across --------------------------------------------------------------------------------------------------------------------------


CUTS = "cuts through the body from its feet to its top, as a scanner makes them, which shows what's hollow and what's solid"


@figure("slices", "Cut across", CUTS, stages=("modelling", "retopology"), reads=("looks.radiograph._ray:levels",), needs=few("slices", most=2))
def slices(ask, models):
    return Stack(*[scanned(model, len(models) > 1) for model in models], gap=30)


@figure("slices", "Cut across", CUTS + ", on a box full of light", stages=("modelling", "retopology"), look="radiograph", edge=True,
        reads=("looks.radiograph._ray:levels",), needs=few("slices", most=2))
def hanging(ask, models):
    return Spread(Stack(*[Lit(scanned(model, len(models) > 1)) for model in models], gap=40), SIDE, OVER)


def scanned(model, several):
    heights = model.told["levels"]
    many = len(heights)
    left, front, right, back = fills(model.outline, 0, 90)
    edge = 0.07 * max(right - left, back - front)
    frame = left - edge, front - edge - 0.16 * max(right - left, back - front), right + edge, back + edge  # with room for its height under each cut
    shape = (frame[2] - frame[0]) / (frame[3] - frame[1])
    side = fills(model.outline, 0, 0)

    def grid(wide):
        """How the cuts stand: how many in a row, how wide each is, and how wide the film beside them that shows where they lie."""
        scout = wide * 0.24 if wide > 900 else 0
        room = wide - scout
        columns = min((1, 2, 4), key=lambda n: abs(room / n / shape * (many / n) - room * 0.52))
        return scout, columns, room / columns

    def height(wide):
        _, columns, each = grid(wide)
        return each / shape * (many // columns) + 56

    def draw(page, x, y, wide, tall):
        scout, columns, each = grid(wide)
        plate(page, x, y, wide, tall)
        rows = many // columns
        high = each / shape
        page.picture(Art("looks.radiograph._ray:slices", model.file, dict(heights=[round(h, 6) for h in heights], columns=columns, frame=[round(v, 6) for v in frame])), x + scout, y + 52,
                     each * columns, high * rows, says=f"{model.name}, cut across at {many} heights")
        page.words(Words((f"{model.name}. " if several else "") + "Cut across, from its feet up. What's filled is solid.", "note", most=1).lines(page, wide - 40)[0][0], x + 20, y + 34, "note", BURNT)
        for i, h in enumerate(heights):
            row, column = divmod(i, columns)
            page.words(distance(h, model.imperial), x + scout + (column + 0.5) * each, y + 52 + row * high + high - 8, "note", BURNT, size=19, align="middle")
        if scout:
            wide_, tall_, unit = side.wide, side.tall, side.fit(scout - 100, tall - 130)
            foot = y + 52 + (tall - 60 + tall_ * unit) / 2
            middle = x + scout / 2 - 18
            room = 0.04 * max(wide_, tall_)
            shown = side[0] - room, side[1] - room, side[2] + room, side[3] + room
            at = middle - (side[0] + side[2]) / 2 * unit
            page.picture(Art("looks.radiograph._ray:film", model.file, dict(around=0, up=0, frame=[round(v, 6) for v in shown], far=0.0, grain=0.6)), at + shown[0] * unit, foot - shown[3] * unit,
                         (shown[2] - shown[0]) * unit, (shown[3] - shown[1]) * unit, says=f"{model.name} from the front, with the places of the cuts")
            for h in heights:
                page.line([(at + shown[0] * unit - 12, foot - h * unit), (at + shown[2] * unit + 12, foot - h * unit)], 1.2, "#ffb03a", fade=0.85, z=2)

    return Drawing(height, draw)


# --- moving ------------------------------------------------------------------------------------------------------------------------------


@figure("moves", "How it moves", "each movement on one film that was exposed several times, the later the brighter, with the skeleton that makes it", stages=("animation",), look="radiograph",
        edge=True, reads=("looks.drawing.acting:acting",), needs=few("moves", moving))
def moves(ask, models):
    rows = []
    for model in models:
        clips = [clip for clip in model.clips if clip["moves"] > 0.002]
        wanted = [clip for clip in clips if clip["name"].lower() in ask.clips] or sorted(clips, key=lambda clip: -min(clip["moves"], 0.5))[: 3 if len(models) == 1 else 2]
        films = [exposed(ask, model, clip, len(models) > 1) for clip in wanted]
        rows += [Lit(Films(films[i : i + 3])) for i in range(0, len(films), 3)]
    return Spread(Stack(*rows, gap=40), SIDE, OVER)


class Films(Hung):
    """Films in a row, or under each other on a narrow page."""

    def tall(self, page, wide):
        return super().tall(page, wide) if wide > 900 else sum(film.tall(page, wide) + self.room for film in self.films) - self.room

    def put(self, page, x, y, wide):
        if wide > 900:
            return super().put(page, x, y, wide)
        for film in self.films:
            film.put(page, x, y, wide)
            y += film.tall(page, wide) + self.room


def exposed(ask, model, clip, several):
    """All of a movement on one film: the moment that tells it, and what came before that, the weaker the longer ago. It comes as near as what moves allows."""
    told, goes = model.told["acting"][clip["name"]], clip["closes"] and any(word in clip["name"].lower() for word in ("walk", "run", "trot", "crawl"))
    turn, up = 62 if goes else (ask.view or HERO)[0], 5
    if told["whole"] or goes:
        left, foot, right, top = fills(model.outline_of(clip["name"]), turn, up)
    else:
        low, high = told["box"]
        places = [(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
        left, foot, right, top = fills(places, turn, up)
        least = 0.42 * max(model.size)
        across, over = max(0, 1.5 * least - (right - left)) / 2, max(0, least - (top - foot)) / 2
        left, foot, right, top = left - across, foot - over, right + across, top + over
    edge = 0.07 * max(right - left, top - foot)
    middle, wide, tall = (left + right) / 2, right - left + 2 * edge, top - foot + 3.2 * edge
    wide = min(max(wide, 0.85 * tall), 1.9 * tall)
    moments = spread_over(clip["along"], 4, clip["closes"]) if goes else [told["at"] * share for share in (0.0, 0.4, 0.72, 1.0)]
    ends = "it loops" if clip["closes"] else "it plays once"
    return Film(model, turn, up, (middle - wide / 2, foot - 1.2 * edge, middle + wide / 2, foot - 1.2 * edge + tall), says=f" of {clip['name']}, exposed four times", clip=clip["name"], at=round(moments[-1], 4),
                also=[(round(when, 4), much) for when, much in zip(moments, (0.10, 0.17, 0.30))], burnt=(f"{model.name}. " if several else "") + f"{clip['name']}, {clip['seconds']:.2g} s, {ends}")


# --- the numbers -------------------------------------------------------------------------------------------------------------------------


FIRST = "triangles", "draws", "memory", "bones", "materials", "size", "clips", "file"  # what most people ask about first


@figure("numbers", "What it asks of a machine", "what was measured, on a film: what can be judged against a staircase of metal, the thicker the brighter, which is how films are read", look="radiograph",
        edge=True)
def numbers(ask, models):
    if len(models) > 1:
        return plainly("numbers", ask, models, SIDE, 60, sheet=("#10191f", "#dcf0fa"))
    known = [number for number in models[0].numbers if number["state"] == "known"]
    judged = sorted((number for number in known if number["load"] is not None or number["wrong"]), key=lambda number: (not number["wrong"], FIRST.index(number["name"]) if number["name"] in FIRST else 99))[:8]
    judged.sort(key=lambda number: FIRST.index(number["name"]) if number["name"] in FIRST else 99)
    others = Pairs([(number["title"], number["said"]) for number in known if number not in judged], 420, 60, "note", "note", BURNT, dotted=True, step=44)
    fits = len(judged) % 2 and 0 < len(others.pairs) < 3  # then the rest goes where the last row would be left with a hole
    body = Stack(judged and Grid([*map(wedge, judged), *([others] if fits else [])], least=560, gap=64, below=18), judged and others.pairs and not fits and Gap(26), others.pairs and not fits and others)
    return hung(Reading("What it asks of a machine", ask.judged or "The brighter, the heavier.", body), under=70)


class Reading(Box):
    """A film with words and numbers on it."""

    def __init__(self, name, says, box):
        self.name, self.says, self.box = name, says, box

    def tall(self, page, wide):
        return 104 + self.box.tall(page, wide - 80) + 40

    def put(self, page, x, y, wide):
        plate(page, x, y, wide, self.tall(page, wide))
        long = letters.width(self.name, "lead", 1, -0.012)
        size = min(50, (wide - 80) / long)
        page.words(self.name, x + 40, y + 62, "title", "#ffffff", size=size, tag="h2")
        if wide > 900:
            room = wide - 140 - long * size
            small = max(16, fitted(self.says, "note", room, page.style("note").size, page))
            page.words(Words(self.says, "note", most=1, size=small).lines(page, room)[0][0], x + wide - 40, y + 60, "note", BURNT, size=small, align="right")
        self.box.put(page, x + 40, y + 104, wide - 80)


STEPS = "#0d1a24", "#1b3142", "#2f4c62", "#4a6b83", "#6b8fa6", "#8fb0c3", "#b3cedb", "#d6e7ee", "#ffffff"  # a staircase of aluminium on a film, each step thicker and so brighter


def stairs(page, x, y, wide):
    for i, tint in enumerate(STEPS):
        page.panel(x + i * wide / len(STEPS), y - 3.2 * i, wide / len(STEPS) + 0.5, 14 + 3.2 * i, tint, z=1.1)


def changed(one):
    """What became of one number, as a way from one step to another. Where nobody can judge it, it's the way from the smaller to the larger."""

    def draw(page, x, y, wide, tall):
        size = max(15, fitted(one.sentence, "note", 0.52 * wide, page.style("note").size, page))
        page.words(Words(one.sentence, "note", most=1, size=size).lines(page, 0.53 * wide)[0][0], x, y + 40, "note", BURNT if one.lighter else WAX, size=size)
        left, across = x + 0.56 * wide, 0.44 * wide
        stairs(page, left, y + 26, across)
        most = max(one.before["amount"] or 0, one.after["amount"] or 0) or 1
        judged = one.before["load"] is not None and one.after["load"] is not None
        begins, ends = (left + across * (0.03 + 0.94 * (number["load"] if judged else (number["amount"] or 0) / most)) for number in (one.before, one.after))
        page.line([(begins, y + 56), (ends, y + 56)], 3, BURNT if one.lighter else WAX, z=1.9)
        mark = lambda at: [(at, y + 44), (at - 9, y + 63), (at + 9, y + 63)]
        page.shape([mark(begins)], FILM, z=2)
        page.line(mark(begins), 2.5, BURNT, closed=True, z=2.01)
        page.shape([mark(ends)], "#ffffff" if one.lighter else WAX, z=2.02)

    return Drawing(76, draw)


@figure("pairs", "What became of them", "for several things in the same versions: how far every number went on a staircase of metal", look="radiograph", edge=True, needs=in_versions)
def pairs(ask, models):
    rows = [Stack(Drawing(64, lambda page, x, y, wide, tall, thing=thing: page.words(Words(thing, "figure", most=1).lines(page, wide)[0][0], x, y + 40, "figure", "#ffffff")),
                  *[changed(one) for one in some if one.lighter is not None], Gap(18)) for thing, some in became(models).items()]
    names = [name for some in versions(models).values() for name in some]
    return hung(Reading("What became of them", f"From the hollow arrow, “{names[0]}”, to the full one, “{names[-1]}”", Grid(rows, least=560, gap=64, below=0)), under=30)


def wedge(number):
    """One number beside a staircase of aluminium, with an arrow of lead at the step that it comes to."""

    def draw(page, x, y, wide, tall):
        page.words(number["said"], x, y + 46, "number", "#ffffff", size=min(48, 0.42 * wide / max(letters.width(number["said"], "lead", 1, -0.01), 1e-6)))
        page.words(Words(number["title"] + (f", {number['word']}" if number["word"] else ""), "note", most=1).lines(page, 0.46 * wide)[0][0], x, y + 80, "note", BURNT)
        left = x + 0.48 * wide
        stairs(page, left, y + 40, 0.52 * wide)
        if number["load"] is not None:
            at = left + (0.03 + 0.94 * number["load"]) * 0.52 * wide
            page.shape([[(at, y + 58), (at - 11, y + 80), (at + 11, y + 80)]], WAX if number["wrong"] or number["load"] > 2 / 3 else "#ffffff", z=2)
        elif number["wrong"]:
            loop(page, x + letters.width(number["said"], "lead", 40, -0.01) / 2, y + 30, letters.width(number["said"], "lead", 40, -0.01) / 2 + 22, 24, chance(number["name"]))

    return Drawing(96, draw)
