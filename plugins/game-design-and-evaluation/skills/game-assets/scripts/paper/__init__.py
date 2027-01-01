"""What a page is made of: boxes that know how tall they are, and the marks they leave. It knows nothing of models. Plain Python.

    page = Page(1600, wears)                         a page 1600 units wide in the colours and letters of a look
    Stack(Words("Lantern", "title"), Gap(20), Row(Picture(a, 1.5), Picture(b, 1.5), gap=40)).put(page, 96, 0, 1408)

A box has two methods. tall(page, wide) says how tall it is at a width, and put(page, x, y, wide) leaves its marks. For anything the boxes below can't do, give Drawing a
function that draws with the page itself: page.line, page.disc, page.panel, page.shape, page.words and page.picture.

Marks are what both painters read, paint.py for a picture and web.py for a browser, so neither can show what the other doesn't. A colour is "#rrggbb", or the name of a
part the look gives one to: ink, soft, line, type and whatever else it names. Everything is in units of the page. How many dots a unit gets is the painter's business.
"""
from looks import at as lit
from looks.colour import readable

from . import type as letters

NARROW, SMALL, LARGER = 1000, 30, 1.14  # pages narrower than this are for phones, and on those words smaller than that are set so many times as large


class Mark:
    """One thing on a page. kind: "shape", "words", "picture" or "ground". z: what lies over what. Shadows are at 0, things at 1 and words at 2."""

    def __init__(self, kind, z, **what):
        self.kind, self.z = kind, z
        self.__dict__.update(what)

    def but(self, **what):
        """The same with something changed."""
        return Mark(**{**vars(self), **what})

    def moved(self, across, down):
        """The same so far to the right and down."""
        out, shift = self.but(), lambda corners: [(x + across, y + down, *more) for x, y, *more in corners]
        if self.kind == "shape":
            if self.form is None:
                out.rings = [shift(ring) for ring in self.rings]
            elif self.form[0] == "line":
                out.form = ("line", shift(self.form[1]), *self.form[2:])
            else:
                out.form = (self.form[0], self.form[1] + across, self.form[2] + down, *self.form[3:])
        else:
            out.x, out.y = self.x + across, self.y + down
        out.within = self.within and (self.within[0] + across, self.within[1] + down, *self.within[2:])
        if getattr(self, "cut", None):
            out.cut = shift(self.cut)
        return out

    def box(self):
        """What it covers of the page, as left, top, right, foot."""
        if self.kind == "words":
            return self.x, self.y - self.size, self.x + self.wide, self.y + self.size * 0.35
        if self.kind in ("picture", "ground"):
            return self.x, self.y, self.x + self.wide, self.y + self.tall
        kind, *form = self.form or ("rings", None)
        if kind == "disc":
            x, y, across = form
            return x - across / 2, y - across / 2, x + across / 2, y + across / 2
        if kind == "panel":
            x, y, wide, tall, _ = form
            return x, y, x + wide, y + tall
        across, down = zip(*(form[0] if kind == "line" else (corner[:2] for ring in self.rings for corner in ring)))
        return min(across), min(down), max(across), max(down)


class Page:
    def __init__(self, wide, wears):
        self.wide, self.wears, self.marks, self.areas, self.tall = wide, wears, [], [], 0
        self.within, self.tiles = None, 0  # the tile that's being drawn, as (x, y, wide, tall, how high it lies), and how many there are
        self.part, self.stage = "", ""  # the part of the page that's being drawn by its name, and the stage of making a model that it's drawn for

    # --- what it wears -------------------------------------------------------------------------------------------------------------------

    def colour(self, name):
        return name if name.startswith("#") else self.wears.colours[name]

    def style(self, name):
        """A way of setting words: its face, its size, how far apart its lines are, how far apart its letters are, and its colour. A phone shows a unit about half as large as a window
        does, so there small words are set larger."""
        style = self.wears.styles[name]
        return style._replace(size=style.size * LARGER) if self.wide < NARROW and style.size < SMALL else style

    # --- marks ---------------------------------------------------------------------------------------------------------------------------

    def mark(self, kind, z, **what):
        self.marks.append(Mark(kind, z + (0 if self.within is None else self.within[4]), within=self.within and self.within[:4], part=self.part, **what))
        return self.marks[-1]

    def words(self, text, x, y, style="body", colour=None, size=None, align="left", fade=1.0, z=2, tag=""):
        """One line of words. y is the line they stand on. align: which end of them x is, "left", "middle" or "right". Gives back how wide they are."""
        wears = self.style(style)
        size = size or wears.size
        if style != "code":
            text = text.replace("'", "\u2019")  # as print has it
        wide = letters.width(text, wears.face, size, wears.spread)
        x -= {"left": 0, "middle": wide / 2, "right": wide}[align]
        self.mark("words", z, text=text, x=x, y=y, wide=wide, face=wears.face, size=size, spread=wears.spread, colour=self.colour(colour or wears.colour), fade=fade, tag=tag)
        return wide

    def shape(self, rings, colour="ink", fade=1.0, z=2):
        """Any filled shape: rings of corners. One that runs the other way round cuts a hole."""
        self.mark("shape", z, rings=rings, form=None, colour=self.colour(colour), fade=fade)

    def disc(self, x, y, across, colour="ink", fade=1.0, z=2):
        self.mark("shape", z, form=("disc", x, y, across), colour=self.colour(colour), fade=fade)

    def panel(self, x, y, wide, tall, colour="line", corner=0.0, fade=1.0, z=2, blend=None):
        """A bar or a panel. blend: colours that it runs through from left to right, as (how far along, colour), in place of its one colour."""
        blend = [(at, self.colour(one)) for at, one in blend] if blend else None
        self.mark("shape", z, form=("panel", x, y, wide, tall, corner), colour=self.colour(colour), fade=fade, blend=blend)

    def line(self, points, thick=1.5, colour="line", fade=1.0, dash=None, closed=False, z=2):
        self.mark("shape", z, form=("line", list(points), thick, dash, closed), colour=self.colour(colour), fade=fade)

    def picture(self, source, x, y, wide, tall, z=1, corner=0.0, soft=0.0, fade=1.0, says="", fill=True, live=None, cut=None, called=(), fine=None):
        """A picture. source: a file, or anything the painters get a file for, such as a Shot. soft: how much of it fades away at its edges, as a share of its half.
        fill: whether it's cut to fill its place, or shown whole inside it. says: what it shows, for somebody who can't see it. live: what a browser can do with it.
        cut: the corners of a shape on the page, outside of which nothing of it shows. called: what it's to be called as a file of its own, where that shouldn't come from what it shows, as (what it shows, the
        name of its model). fine: how many
        dots of paint lie along a metre of what it shows, where that's known."""
        return self.mark("picture", z, source=source, x=x, y=y, wide=wide, tall=tall, corner=corner, soft=soft, fade=fade, says=says, fill=fill, live=live, cut=cut, called=called, fine=fine)

    def ground(self, x, y, wide, tall, layers, z=-10):
        """Colour and light behind everything. layers: see looks.Ground."""
        self.mark("ground", z, x=x, y=y, wide=wide, tall=tall, layers=layers)

    def under(self, mark, x, y):
        """The colour of the ground behind a mark at one place on the page."""
        behind = [one for one in self.marks if one.kind == "ground" and one.z <= mark.z and one.x <= x <= one.x + one.wide and one.y <= y <= one.y + one.tall]
        if not behind:
            return None
        ground = max(reversed(behind), key=lambda one: one.z)  # of two at one height the one that was laid last
        return lit(ground.layers, x - ground.x, y - ground.y, ground.wide, ground.tall)

    def legible(self):
        """Sees to it that every line can be read where it came to stand, since the light on a ground makes some of it brighter than the colour it's named by. Small words have to
        stand out more than large ones. For when everything is on the page, its ground too."""
        for mark in self.marks:
            if mark.kind == "words" and mark.z % 100 != 99:  # all but a name that stands behind a model
                least = 3.0 if mark.size >= 34 else 4.5
                for share in 0.0, 0.5, 1.0:
                    under = self.under(mark, mark.x + mark.wide * share, mark.y - mark.size * 0.35)
                    mark.colour = readable(mark.colour, under, least) if under else mark.colour

    def area(self, name, x, y, wide, tall, **what):
        """Names a part of the page, so that a browser can find it."""
        self.areas.append(dict(name=name, x=x, y=y, wide=wide, tall=tall, **what))


class Box:
    def tall(self, page, wide):
        return 0

    def put(self, page, x, y, wide):
        pass


class Gap(Box):
    def __init__(self, much):
        self.much = much

    def tall(self, page, wide):
        return self.much


class Words(Box):
    """Words in lines. most: how many lines there may be. even: lines about equally long, for headings and quotations. to: how wide they may get, where that's less than there is."""

    def __init__(self, text, style="body", colour=None, align="left", most=None, even=False, to=None, size=None, tag=""):
        self.text, self.name, self.colour, self.align, self.most, self.even, self.to, self.size, self.tag = str(text), style, colour, align, most, even, to, size, tag

    def lines(self, page, wide):
        wears = page.style(self.name)
        size = self.size or wears.size
        return (letters.balanced if self.even else letters.lines)(self.text, wears.face, size, min(wide, self.to or wide), wears.spread, self.most), size, size * wears.leading

    def tall(self, page, wide):
        lines, _, step = self.lines(page, wide)
        return len(lines) * step

    def put(self, page, x, y, wide):
        lines, size, step = self.lines(page, wide)
        face = letters.face(page.style(self.name).face)
        drop = (step - (face.up - face.down) * size) / 2 + face.up * size  # each line stands in the middle of its step
        at = x + {"left": 0, "middle": wide / 2, "right": wide}[self.align]
        for i, line in enumerate(lines):
            if line:
                page.words(line, at, y + drop + i * step, self.name, self.colour, size, self.align, tag=self.tag if not i else "+")


class Picture(Box):
    """A picture in a frame of its own. shape: how wide it is for each unit it's tall. most: how tall it may get, which keeps it in the middle of its place."""

    def __init__(self, source, shape, most=None, align="middle", **how):
        self.source, self.shape, self.most, self.align, self.how = source, shape, most, align, how

    def tall(self, page, wide):
        return min(wide / self.shape, self.most or 1e9)

    def put(self, page, x, y, wide):
        tall = self.tall(page, wide)
        across = tall * self.shape
        page.picture(self.source, x + {"left": 0, "middle": (wide - across) / 2, "right": wide - across}[self.align], y, across, tall, **self.how)


class Drawing(Box):
    """Whatever draw(page, x, y, wide, tall) draws. height: how tall it is, as a number or worked out from its width."""

    def __init__(self, height, draw):
        self.height, self.draw = height, draw

    def tall(self, page, wide):
        return self.height(wide) if callable(self.height) else self.height

    def put(self, page, x, y, wide):
        self.draw(page, x, y, wide, self.tall(page, wide))


class Stack(Box):
    """One under the other."""

    def __init__(self, *boxes, gap=0):
        self.boxes, self.gap = [box for box in boxes if box], gap

    def tall(self, page, wide):
        return sum(box.tall(page, wide) for box in self.boxes) + self.gap * max(len(self.boxes) - 1, 0)

    def put(self, page, x, y, wide):
        for box in self.boxes:
            box.put(page, x, y, wide)
            y += box.tall(page, wide) + self.gap


class Row(Box):
    """Side by side. shares: how wide each is beside the others, or its width in units where that's 20 or more. down: where the shorter ones stand, "top", "middle" or "foot"."""

    def __init__(self, *boxes, gap=0, shares=None, down="top"):
        kept = [(box, share) for box, share in zip(boxes, shares or [1] * len(boxes)) if box]
        self.boxes, self.shares, self.gap, self.down = [box for box, _ in kept], [share for _, share in kept], gap, down

    def widths(self, wide):
        fixed = sum(share for share in self.shares if share >= 20)
        rest = wide - fixed - self.gap * (len(self.boxes) - 1)
        whole = sum(share for share in self.shares if share < 20) or 1
        return [share if share >= 20 else rest * share / whole for share in self.shares]

    def tall(self, page, wide):
        return max((box.tall(page, one) for box, one in zip(self.boxes, self.widths(wide))), default=0)

    def put(self, page, x, y, wide):
        tall = self.tall(page, wide)
        for box, one in zip(self.boxes, self.widths(wide)):
            box.put(page, x, y + {"top": 0, "middle": 0.5, "foot": 1}[self.down] * (tall - box.tall(page, one)), one)
            x += one + self.gap


class Grid(Box):
    """As many side by side as fit, then the next row. least: how wide each must be, or columns: how many stand in a row."""

    def __init__(self, boxes, least=None, columns=None, gap=0, below=None, down="top"):
        self.boxes, self.least, self.columns, self.gap, self.below, self.down = [box for box in boxes if box], least, columns, gap, gap if below is None else below, down

    def across(self, wide):
        most = self.columns or max(1, int((wide + self.gap) // ((self.least or wide) + self.gap)))
        return max(1, most if self.columns else min(most, len(self.boxes)))

    def rows(self, wide):
        across = self.across(wide)
        filled = [self.boxes[at : at + across] for at in range(0, len(self.boxes), across)]
        return [Row(*row, *[Gap(0)] * (across - len(row)), gap=self.gap, down=self.down) for row in filled]

    def tall(self, page, wide):
        return Stack(*self.rows(wide), gap=self.below).tall(page, wide)

    def put(self, page, x, y, wide):
        Stack(*self.rows(wide), gap=self.below).put(page, x, y, wide)


class Pad(Box):
    """Room around a box, as (over it, right, under it, left)."""

    def __init__(self, box, over=0, right=0, under=0, left=0):
        self.box, self.over, self.right, self.under, self.left = box, over, right, under, left

    def tall(self, page, wide):
        return self.over + self.box.tall(page, wide - self.left - self.right) + self.under

    def put(self, page, x, y, wide):
        self.box.put(page, x + self.left, y + self.over, wide - self.left - self.right)


class Tile(Box):
    """A page within the page: a box on a ground of its own, in a look of its own, and nothing of it shows outside. shape: how wide it is for each unit it's tall.
    pad: how much room there is around the box."""

    def __init__(self, box, wears, shape, pad=0):
        self.box, self.wears, self.shape, self.pad = box, wears, shape, pad

    def tall(self, page, wide):
        return wide / self.shape

    def put(self, page, x, y, wide):
        before, tall = (page.wears, page.within), self.tall(page, wide)
        page.tiles += 1
        page.wears, page.within = self.wears, (x, y, wide, tall, 100 * page.tiles)  # each lies over the page and the tiles before it, with all it holds
        page.ground(x, y, wide, tall, self.wears.ground)
        self.box.put(page, x + self.pad, y + self.pad, wide - 2 * self.pad)
        page.wears, page.within = before


class Band(Box):
    """A box on a ground of its own from edge to edge of the page, where words and lines take the colours that suit it. sheet: which of the look's sheets it is."""

    def __init__(self, box, sheet, over=96, under=104):
        self.box, self.sheet, self.over, self.under = box, sheet, over, under

    def tall(self, page, wide):
        return self.over + self.box.tall(page, wide) + self.under

    def put(self, page, x, y, wide):
        before, page.wears = page.wears, page.wears.on(self.sheet)
        page.ground(0, y, page.wide, self.tall(page, wide), page.wears.ground, z=-9)
        self.box.put(page, x, y + self.over, wide)
        page.wears = before
