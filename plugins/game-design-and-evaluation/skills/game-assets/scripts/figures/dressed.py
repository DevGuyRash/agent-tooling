"""Models in any coat and any shape of photo.coats: in rows on one floor and at one scale, or from close by through a round glass, each with what it shows written under it. The parts that
show the stages of making a model are drawn with this. Plain Python."""
from functools import partial
import math

from looks import deep
from paper import Box, Gap, Stack, Words
from paper import type as letters
from photo import Shot, bounds, coats, landed
from photo import shade as shade_of

from . import figure as listed
from .kit import HERO, SHADE, feel

figure = partial(listed, numbers=())  # these parts show pictures, and nobody has to wait for numbers

class Seen:
    """One picture of a model on the floor. skin, much, made, clip and at are a Shot's own. words, note: what's written under it, a name and a line or two. far: how many times as far as
    usual the camera stands. unit: how long a metre of it is beside a metre of the others. file: another file that's as large as the model and stands where it does."""

    under = 0  # how high its shade lies on the page. A long page is only cut through shades that lie at 0

    def __init__(self, ask, model, skin="own", words="", note="", much=0.0, made="", clip="", at=0.0, view=None, far=1.0, unit=1.0, fade=1.0, shade=True, file=""):
        self.model, self.skin, self.words, self.note, self.much, self.made, self.clip, self.at, self.unit, self.fade, self.shade = model, skin, words, note, much, made, clip, at, unit, fade, shade
        self.file = file or model.file
        self.around, self.up = view or ask.view or HERO
        self.far = feel(model, far)
        shape, _ = coats.parted(skin)
        outline = model.outline_of(clip)
        if shape == "apart":
            told = model.told["pieces"]
            self.much, outline = told["much"], told["outline"]
            self.far *= 1 + told["much"]
        self.box = bounds(outline, self.around, self.up, self.far)
        if shape == "unwrapped":
            self.box = coats.with_its_sheet(self.box)
        self.left, self.foot, self.right, self.top = (value * unit for value in self.box)

    @property
    def wide(self):
        return self.right - self.left

    def says(self):
        return f"{self.model.name}, {coats.says(self.skin)}" + (f", {self.words}" if self.words else "")

    def shot(self, box, floored):
        return Shot(self.file, self.around, self.up, tuple(round(value, 6) for value in box), round(self.far, 6), self.skin, self.clip, round(self.at, 4), "shade" if floored else "", round(self.much, 4), self.made)

    def stand(self, page, x, y, unit, cut=None, z=1):
        """Puts it on the page: the middle of its floor comes to (x, y), and a metre of the others is unit units long. cut: as page.picture() takes it."""
        if self.shade and cut is None:
            self.shadow(page, x, y, unit)
        left, foot, right, top = self.box
        edge = max(right - left, top - foot) * 0.015  # the same however large it stands, so that a page of another width takes the same pictures
        frame = left - edge, foot - edge, right + edge, top + edge
        page.picture(self.shot(frame, self.floored), *self.place(frame, x, y, unit), z=z, says=self.says(), fade=self.fade, **({"cut": cut} if cut else {}))

    def shadow(self, page, x, y, unit):
        """Only the shade it throws on the page's floor."""
        if not self.floored:
            return
        left, foot, right, top = self.box
        side = max(right - left, top - foot)
        reach = side * SHADE
        wider = left - reach, foot - reach * 0.8, right + reach, foot + max(side * 0.34, (top - foot) * 0.5)
        page.picture(shade_of(self.shot(wider, True)), *self.place(wider, x, y, unit), z=self.under, soft=0.45, fade=self.fade)

    @property
    def floored(self):
        return self.shade and 0 < self.up < 60

    def place(self, box, x, y, unit):
        """Where a frame in metres lies on the page."""
        one = unit * self.unit
        return x + box[0] * one, y - box[3] * one, (box[2] - box[0]) * one, (box[3] - box[1]) * one


class Strip(Box):
    """Pictures on one floor and at one scale, in one row or in as many as it takes for each to be large enough to see. most: how tall the tallest may get. least: how wide each has to be,
    with what's written under it. below: how much farther down that begins, where a lamp behind the model throws its shadow this way."""

    WORDS = 130  # units that what's written under one has at least

    def __init__(self, seen, most=400, least=150, gap=30, style="label", below=0):
        self.seen, self.most, self.least, self.gap, self.style, self.below = [one for one in seen if one], most, least, gap, style, below
        for one in self.seen if below else ():
            one.under = 0.2  # with that much room under them, a long page could be cut there

    def fit(self, wide):
        """How many stand in a row, and how many units a metre gets. As few rows as they can stand in while they're still large enough to see something on them, and as even as they come."""
        large = max(self.seen, key=lambda one: max(one.wide, one.top - one.foot))
        for many in range(1, len(self.seen) + 1):
            across = math.ceil(len(self.seen) / many)
            rows = [self.seen[at : at + across] for at in range(0, len(self.seen), across)]
            room = wide - self.gap * (across - 1)
            unit = min(min(self.unit(row, wide - self.gap * (len(row) - 1)) for row in rows), self.most / max(one.top - min(one.foot, 0) for one in self.seen))
            seen = max(large.wide, large.top - large.foot) * unit
            if across == 1 or room / across >= self.least and seen >= 0.7 * self.most:
                return across, unit

    def unit(self, row, room):
        """How many units a metre can get so that a row fits, where even something as slim as a needle has room for its name."""
        slim, least = [], min(self.WORDS, room / len(row))
        while True:
            broad = [one for one in row if one not in slim]
            unit = (room - least * len(slim)) / sum(one.wide for one in broad)
            more = [one for one in broad if one.wide * unit < least - 1e-9]
            if not more or len(more) == len(broad):
                return unit
            slim += more

    def rows(self, wide):
        across, unit = self.fit(wide)
        return [self.seen[at : at + across] for at in range(0, len(self.seen), across)], unit, across

    def cells(self, row, unit, wide, across):
        """How wide each one's place is, which is what its words have: the same for all, but for those that are wider themselves. A last row that isn't full is spaced like the others."""
        def even(some):
            left, places = wide - self.gap * (across - 1), across
            for one in sorted(some, key=lambda one: -one.wide):
                if one.wide * unit <= left / places:
                    break
                left, places = left - one.wide * unit, places - 1
            return left / max(places, 1)

        each = max(min(even(self.seen[:across]), even(row)), min(self.WORDS, (wide - self.gap * (across - 1)) / across))
        return [max(one.wide * unit, each) for one in row]

    def height(self, page, row, unit, wide, across):
        over = max(one.top for one in row) * unit
        under = max(-min(one.foot for one in row) * unit, 0) + self.below
        return over, under, max(caption(one, self.style).tall(page, cell) for one, cell in zip(row, self.cells(row, unit, wide, across)))

    def tall(self, page, wide):
        rows, unit, across = self.rows(wide)
        return sum(sum(self.height(page, row, unit, wide, across)) + 16 for row in rows) + 26 * (len(rows) - 1)

    def put(self, page, x, y, wide):
        rows, unit, across = self.rows(wide)
        for row in rows:
            over, under, words = self.height(page, row, unit, wide, across)
            at = x
            for one, cell in zip(row, self.cells(row, unit, wide, across)):
                one.stand(page, at + cell / 2 - (one.left + one.right) / 2 * unit, y + over, unit)
                caption(one, self.style).put(page, at, y + over + under + 16, cell)
                at += cell + self.gap
            y += over + under + words + 16 + 26


def several(models, of, most=400, only=None, **how):
    """The pictures of one model in a row. Of several models, one row for each thing that's shown, with all of them in it. of: gives the pictures of a model, always as many. only: how
    many of those are shown of several, since the first ones tell the most."""
    if len(models) == 1:
        return Strip(of(models[0]), most, **how)
    rows = []
    for same in list(zip(*(of(model) for model in models)))[:only]:
        same = [one for one in same if one]
        if not same:
            continue
        head, says = (one if len({one, *others}) == 1 else "" for one, *others in (tuple(one.words for one in same), tuple(one.note for one in same)))  # what holds for all of them is said once
        for one in same:
            one.words, one.note = one.model.name, ", ".join(filter(None, (not head and one.words, not says and one.note)))
            one.unit = 1 / max(one.model.size)
            one.left, one.foot, one.right, one.top = (value * one.unit for value in one.box)
        rows += [Stack(head and Words(head, "label", "type"), says and Words(says, "note", most=2)), Strip(same, most * 0.8, **how)]
    return Stack(*rows, gap=18)


def by_model(models, of, gap=24):
    """What there is to see of each model, one under the other, each with its name over it where there are several."""
    rows = [Stack(len(models) > 1 and Words(model.name, "label"), len(models) > 1 and Gap(6), of(model)) for model in models]
    return Stack(*rows, gap=gap)


UNLIT = "its colours are drawn and no light changes them"  # what a page says of such a model


def drawn(model):
    """Whether it shows its colours whatever the light, as many cartoons do."""
    return model.told["maps"]["has"]["drawn"]


def heavy(model):
    """The heavy model that a light one was made from, if somebody handed it over with --earlier."""
    return model.earlier.get("sculpting") or model.earlier.get("modelling")


def outline(ask):
    """The coat that shows an outline on this page: white on a dark ground and black on a light one."""
    return "outline" if deep(ask.paper.wears.colours["ground"]) else "black"


def toward(ask, spot, most=70):
    """Where to look at a place from: the page's own view, or from in front of it where that would only show it from behind or edge on."""
    around, up = ask.view or HERO
    x, y, z = spot["toward"]
    faces = math.degrees(math.atan2(x, -y))
    if abs((faces - around + 180) % 360 - 180) <= most and abs(z) < 0.8:
        return around, up
    return (faces - 22, max(-10.0, min(55.0, math.degrees(math.asin(max(-1, min(1, z)))) + 8)))


def caption(one, style="label"):
    """What's under a picture: its name, what to see in it, and what its colours stand for."""
    _, coat = coats.parted(one.skin)
    told = coats.COATS.get(coat)
    return Stack(one.words and Words(one.words, style, "ink", align="middle", most=3), one.note and Words(one.note, "note", align="middle", most=5), told and told.ends and Gap(8), told and told.ends and Scale(told))


class Scale(Box):
    """The colours of a coat from one end to the other, and what the ends stand for: beside each other, or one under the other where there's no room for that."""

    def __init__(self, told, thick=8, to=230):
        self.colours, self.ends, self.thick, self.to = coats.SCALES[told.scale], told.ends, thick, to

    def fit(self, page, wide):
        """How wide it gets, how large its words are and how far the second of them is moved down."""
        across, style = min(wide, self.to), page.style("note")
        size = style.size * 0.82
        longs = [letters.width(text, style.face, size, style.spread) for text in self.ends]
        return across, size * min(1.0, across / max(longs)), size + 4 if sum(longs) + 8 > across else 0

    def tall(self, page, wide):
        return 4 + self.thick + 28 + self.fit(page, wide)[2]

    def put(self, page, x, y, wide):
        across, size, down = self.fit(page, wide)
        left = x + (wide - across) / 2
        page.panel(left, y + 4, across, self.thick, corner=self.thick / 2, blend=[(i / (len(self.colours) - 1), one) for i, one in enumerate(self.colours)])
        for text, at, align, lower in zip(self.ends, (left, left + across), ("left", "right"), (0, down)):
            page.words(text, at, y + 4 + self.thick + size + 3 + lower, "note", size=size, align=align)


class Glass:
    """A place on a model from close by. spot: one of the places in told["closeup"]. The rest is as in Seen."""

    def __init__(self, ask, model, spot, skin="own", words="", note="", much=0.0, made="", clip="", at=0.0, view=None, wide=1.12):
        self.model, self.file, self.spot, self.skin, self.words, self.note, self.much, self.made, self.clip, self.at = model, model.file, spot, skin, words, note, much, made, clip, at
        self.around, self.up = view or ask.view or HERO
        self.far = feel(model)
        ((x, y),) = landed([spot["at"]], self.around, self.up, self.far)
        half = spot["reach"] * wide
        self.box = x - half, y - half, x + half, y + half

    says = Seen.says
    shot = Seen.shot

    def put(self, page, x, y, across):
        """Puts it on the page as a round picture, with its upper left corner there."""
        page.disc(x + across / 2, y + across / 2, across, "line", fade=0.35, z=0.5)
        page.picture(self.shot(self.box, False), x, y, across, across, corner=across / 2, says=self.says(), z=1)
        ring(page, x + across / 2, y + across / 2, across)


def ring(page, x, y, across, thick=2.5, colour="ink"):
    page.line([(x + across / 2 * math.cos(i / 90 * math.tau), y + across / 2 * math.sin(i / 90 * math.tau)) for i in range(90)], thick, colour, closed=True)


class Laid:
    """One of the pictures a model wears, laid flat, to hang in a Strip beside the model itself or among others in Tiles. which: the material it belongs to, counted from 0. beside: the
    Seen that it hangs next to."""

    clip = ""

    def __init__(self, model, which, coat, words, note="", beside=None):
        self.model, self.skin, self.words, self.note = model, f"sheet {coat}", words, note
        self.picture = Shot(model.file, 0, 0, (-0.5, 0.0, 0.5, 1.0), 0.0, self.skin, floor="", much=float(which + 1))
        if beside:
            tall = beside.top - beside.foot
            side = min(0.62 * tall, max(1.1 * beside.wide, 0.35 * tall)) if tall > beside.wide else max(0.8 * tall, 0.4 * beside.wide)  # something long and thin is no measure for a square
            self.left, self.foot, self.right, self.top, self.wide = -side / 2, beside.foot + 0.10 * tall, side / 2, beside.foot + 0.10 * tall + side, side

    def stand(self, page, x, y, unit):
        self.put(page, x + self.left * unit, y - self.top * unit, self.wide * unit)

    def put(self, page, x, y, across):
        page.picture(self.picture, x, y, across, across, corner=10, says=f"{self.model.name}, {coats.says(self.skin)}")


class Tiles(Box):
    """Glasses or flat pictures side by side, all equally large, each with its words under it. columns: how many in a row, or as many as there's room for."""

    def __init__(self, seen, most=300, least=170, gap=34, columns=None):
        self.seen, self.most, self.least, self.gap, self.columns = seen, most, least, gap, columns

    def fit(self, wide):
        across = self.columns or max(1, min(len(self.seen), int((wide + self.gap) // (self.least + self.gap))))
        across = math.ceil(len(self.seen) / math.ceil(len(self.seen) / across))  # rows about equally long
        cell = (wide - self.gap * (across - 1)) / across
        return across, cell, min(cell, self.most)

    def rows(self, page, wide):
        across, cell, size = self.fit(wide)
        for at in range(0, len(self.seen), across):
            row = self.seen[at : at + across]
            yield row, cell, size, max(caption(one).tall(page, cell) for one in row)

    def tall(self, page, wide):
        return sum(size + 16 + words + 26 for _, _, size, words in self.rows(page, wide)) - 26

    def put(self, page, x, y, wide):
        for row, cell, size, words in self.rows(page, wide):
            for i, one in enumerate(row):
                left = x + i * (cell + self.gap)
                one.put(page, left + (cell - size) / 2, y, size)
                caption(one).put(page, left, y + size + 16, cell)
            y += size + 16 + words + 26


class Small(Box):
    """Models as small as they get on a screen, each exactly so many units tall, side by side on one floor with its words under it. shown: [(a Seen, how tall)]. gap: between two of them,
    and their words need room as well."""

    def __init__(self, shown, gap=34):
        self.shown, self.gap = shown, gap

    def fit(self, wide):
        """How much smaller all of them have to be for the row to fit, and how much room each gets."""
        across = [one.wide * tall / (one.top - one.foot) for one, tall in self.shown]
        least = [min(190, wide / len(self.shown) - self.gap) if one.words else 0 for one, _ in self.shown]
        less = min(1.0, (wide - self.gap * (len(across) - 1) - sum(least)) / sum(across)) if sum(across) + self.gap * (len(across) - 1) > wide else 1.0
        return less, [max(one * less, room) for one, room in zip(across, least)]

    def tall(self, page, wide):
        less, rooms = self.fit(wide)
        return max(tall for _, tall in self.shown) * less + max(16 + caption(one).tall(page, room) if one.words else 0 for (one, _), room in zip(self.shown, rooms))

    def put(self, page, x, y, wide):
        less, rooms = self.fit(wide)
        floor = y + max(tall for _, tall in self.shown) * less
        at = x + (wide - sum(rooms) - self.gap * (len(rooms) - 1)) / 2
        for (one, tall), room in zip(self.shown, rooms):
            unit = tall * less / (one.top - one.foot)
            one.stand(page, at + room / 2 - (one.left + one.right) / 2 * unit, floor + one.foot * unit, unit)
            if one.words:
                caption(one).put(page, at, floor + 16, room)
            at += room + self.gap
