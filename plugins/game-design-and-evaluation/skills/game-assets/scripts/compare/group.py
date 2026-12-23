"""What a page about a few models begins with: all of them on one floor and about equally large, each over its own name, in front of the name they share."""
from itertools import accumulate

from paper import Box
from paper import type as letters
from photo import bounds

from figures.kit import HERO, Drawing, Gap, Line, Place, Stack, Words, feel
from figures.numbers import named_across


MOST = 12  # up to so many it's worth trying how many rows of them show them largest


def together(ask, models):
    from figures.cover import BAR, ROW, key_rows  # that file calls this one

    view, many = ask.view or HERO, len(models)
    asked = ask.words and Words(f"“{ask.words}”", "lead", align="middle", even=True, most=4)

    def title(page, wide):
        """The name that they share and how large it is, and where the first row begins under it."""
        name, size = named_across(page, ask.title, wide, 0.18 if ask.window and wide > 1000 else 0.27)
        return (name, size), wide * 0.045 + size * 0.42

    def keys(wide):
        """How much room the keys to turn them take up, in a browser."""
        return BAR[wide > 1000] + ROW * (max((key_rows(model) for model in models), default=1) - 1) * (wide < 1000) if ask.window else 0

    def lines(page, wide):
        """The rows, with the models in them as tall as leaves them, their names and the keys on the first screen of whoever has the page in a browser. There they stand in as many rows
        as show them largest, two in each at least. A picture may be as tall as it likes."""
        if not ask.window or ask.columns or not 2 < many <= MOST:
            return filled(page, wide, ask.rows(many))
        tries = (filled(page, wide, [many // rows + (i < many % rows) for i in range(rows)]) for rows in range(1, (many + 1) // 2 + 1))
        return max(tries, key=lambda some: min(line.laid(page, wide)[0].fit(wide)[0] for line in some))

    def filled(page, wide, counts):
        """Rows of so many models each."""
        ends = list(accumulate(counts))
        rows = [models[end - count : end] for count, end in zip(counts, ends)]
        each = min(wide * 0.52, wide * 1.12 / max(map(len, rows)) + 60) if len(rows) > 1 else wide * 0.46
        if ask.window:
            written = sum(Named(some, view, 0, own=not ask.words).tall(page, wide) for some in rows) + keys(wide)
            each = min(each, max((ask.window * page.wide - title(page, wide)[1] - written) / len(rows), wide * 0.15))
        return [Named(some, view, each, own=not ask.words) for some in rows]

    def height(wide):
        page = ask.paper
        return title(page, wide)[1] + sum(line.tall(page, wide) for line in lines(page, wide)) + (asked.tall(page, wide * 0.8) + 20 if asked else 0) + keys(wide)

    def draw(page, x, y, wide, tall):
        (name, size), down = title(page, wide)
        page.words(name, x + wide / 2, y + wide * 0.045 + letters.face(page.style("name").face).capital * size, "name", size=size, align="middle", z=-1, tag="h1")
        down += y
        every = lines(page, wide)
        under = down + sum(line.tall(page, wide) for line in every)
        for line in every:
            line.keys = under + 8 if ask.window else None
            line.put(page, x, down, wide)
            down += line.tall(page, wide)
        down += keys(wide)
        if asked:
            asked.put(page, x + wide * 0.1, down, wide * 0.8)
        page.area("cover", x, y, wide, tall)

    return Drawing(height, draw)


class Named(Box):
    """Models on one floor, each over its own name. A place is as wide as its name needs, so that a thin thing doesn't lose its letters. most: how tall the tallest may get.
    own: whether what was asked for stands under each, where it wasn't the same for all."""

    GAP = 46

    def __init__(self, models, view, most, own=True):
        self.models, self.view, self.most, self.own, self.keys = models, view, most, own, None  # the last as a Line has it

    def names(self, page, wide):
        """How large the names are written, and how much room each takes: on two lines, or on three if it's long, and never with a broken word."""
        style = page.style("figure")
        across = [narrowest(model.name, style, 3 if len(model.name) > 28 else 2) + 2 for model in self.models]
        smaller = min(1.0, (wide - self.GAP * (len(across) - 1)) / sum(across))
        return style.size * smaller, [one * smaller for one in across]

    def laid(self, page, wide):
        """The models as a Line whose places are as wide as the names need, how wide each comes out, and how large the names are."""
        size, across = self.names(page, wide)
        places = [Place(model, *self.view, far=feel(model), unit=1 / extent(model, *self.view)) for model in self.models]
        room, tallest = wide - self.GAP * (len(places) - 1), max(place.top - min(place.foot, 0) for place in places)
        used = lambda unit: sum(max((place.right - place.left) * unit, one) for place, one in zip(places, across))
        low, high = 0.0, max(self.most, 1e-3) / tallest
        if used(high) > room:
            for _ in range(24):
                middle = (low + high) / 2
                low, high = (middle, high) if used(middle) <= room else (low, middle)
            high = max(low, 1e-6)
        for place, one in zip(places, across):
            more = max(0.0, one / high - (place.right - place.left)) / 2
            place.left, place.right = place.left - more, place.right + more
        spare = (room - used(high)) / len(places)
        return Line(places, most=tallest * high, gap=self.GAP, under=0), [(place.right - place.left) * high + spare for place in places], size

    def label(self, model, size):
        asked = self.own and model.words
        return Stack(Words(model.name, "figure", align="middle", most=3, size=size), Gap(4), model.credit and Words(model.credit, "note", align="middle", even=True, most=4),
                     asked and Gap(10), asked and Words(f"“{asked}”", "note", "ink", align="middle", even=True, most=5))

    def tall(self, page, wide):
        line, widths, size = self.laid(page, wide)
        return line.tall(page, wide) + 30 + max(self.label(model, size).tall(page, one) for model, one in zip(self.models, widths)) + 40

    def put(self, page, x, y, wide):
        line, widths, size = self.laid(page, wide)
        line.keys = self.keys
        line.put(page, x, y, wide)
        down = y + line.tall(page, wide) + 30
        for model, one in zip(self.models, widths):
            self.label(model, size).put(page, x, down, one)
            x += one + self.GAP


def extent(model, around, up):
    """What a model is measured by so that several come out about equally large, whatever their shapes: half its height and half its longer side."""
    left, foot, right, top = bounds(model.outline, 0, 0) if model.flat else bounds(model.outline, around, up, feel(model))
    return (top - foot) * 0.5 + max(top - foot, right - left) * 0.5


def narrowest(text, style, most):
    """In how little room a text goes on no more than that many lines, without a word being broken."""
    wide = lambda some: letters.width(some, style.face, style.size, style.spread)
    low, high = max(map(wide, text.split()), default=0.0), wide(text)
    for _ in range(16):
        middle = (low + high) / 2
        low, high = (low, middle) if len(letters.lines(text, style.face, style.size, middle, style.spread)) <= most else (middle, high)
    return high
