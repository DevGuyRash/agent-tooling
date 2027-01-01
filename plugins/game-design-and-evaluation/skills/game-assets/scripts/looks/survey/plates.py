"""Pictures of a model on survey paper, each as large as its place allows with its name under it, and whole figures in a line on one floor, all at one scale. Every picture goes in dot for dot, so an
album says how large each has to be before anybody takes it. Knows nothing of Blender."""
from itertools import combinations
import json
import math
import re
from typing import NamedTuple

import numpy as np

from facts.say import length
import looks
from looks.colour import readable, written
from looks.drawing.lines import nice
from paper import Page, paint

from .gauge import fitted

GROUNDS = "#dfe6e9", "#8c9ca7", "#26313a"  # what a model can stand before: light, between and dark, in the order they're liked
LOST, SAME = 0.2, 0.06  # an edge nearer than this to the ground behind it can hardly be told from it, and a surface nearer than that looks like a hole


class Plate(NamedTuple):
    """A picture as rows of dots from the top down, each with how much of it isn't the plain ground, and what it shows. whole: the same for somebody who sees nothing else of the page."""

    dots: np.ndarray
    says: str = ""
    whole: str = ""

    def of(self, what):
        return self._replace(whole=f"{what}, {self.whole or self.says}")

    def too(self, what):
        return self._replace(whole=f"{self.whole or self.says}, {what}")


def over(dots, colour):
    """A picture on a ground of this colour."""
    return dots[..., :3] * dots[..., 3:] + (1 - dots[..., 3:]) * np.array(looks.colour.rgb(colour), np.float32)


def _lost(taken):
    """How much of a model each ground would hide in the picture of it where that's most."""
    lost = [[0.0] * len(GROUNDS)]
    for dots in taken:
        on = dots[..., 3] > min(0.5, 0.5 * dots[..., 3].max())  # a thread covers no dot by half, and a veil none at all
        edge = on & ~_inner(on)
        if on.any():
            lost.append([max((np.linalg.norm(over(dots[some][None], one)[0] - looks.colour.rgb(one), axis=1) < near).mean() for some, near in ((edge, LOST), (on, SAME))) for one in GROUNDS])
    return np.max(lost, 0)


def _liked(lost):
    return next((one for one, share in zip(GROUNDS, lost) if share < 0.03), GROUNDS[int(np.argmin(lost))])


def grounds(models):
    """What each of these models stands out from: one ground for all, or each its own where every one would hide somebody. models: for each of them some pictures."""
    lost = np.array([_lost(taken) for taken in models])
    worst = lost.max(0)
    return [_liked(worst)] * len(lost) if worst.min() < 0.3 else [_liked(one) for one in lost]


def _inner(on):
    """Without its outermost dots, which are half ground, and the few inside of those."""
    for _ in range(4):
        on = on & np.roll(on, 1, 0) & np.roll(on, -1, 0) & np.roll(on, 1, 1) & np.roll(on, -1, 1)
    return on


def rows(shapes, wide, gap, tall):
    """Cuts a line of pictures into rows that each fill the page, all about as tall as asked. shapes: how wide each is for each unit it's tall. Gives back for each row the sizes of its pictures."""
    def height(row):
        return (wide - gap * (len(row) - 1)) / sum(row)

    ways = [[shapes[a:b] for a, b in zip((0, *cuts), (*cuts, len(shapes)))] for many in range(len(shapes)) for cuts in combinations(range(1, len(shapes)), many)]
    best = min(ways, key=lambda way: round(max(abs(math.log(height(row) / tall)) for row in way), 6))
    return [[(max(8, int(shape * up)), max(8, int(up))) for shape in row] for row in best for up in [min(height(row), 1.4 * tall)]]


class Standing:
    """Whole figures side by side on one floor, at the one scale that shows them all as large as the room allows. lines: for each line of them how wide each figure is, in metres. tall: the tallest. most: how tall that may come out."""

    ROOM = 1.07  # how much wider a place is than its figure

    def __init__(self, album, lines, tall, most):
        self.album, self.lines = album, lines
        self.over, self.under = round(album.words * 1.1), round(album.words * 1.5)  # room over their heads and for the floor
        self.left = 0 if album.bare else round(album.words * 4.2)  # where the ruler has its numbers
        self.least = round(album.words * 3.4)  # a name has to fit under the thinnest
        across = album.inner - self.left
        self.unit = min(*(self._fits(line, across - album.gap * (len(line) - 1)) for line in lines), most / max(tall, 1e-9))  # dots for each metre
        self.up = max(1, math.ceil(tall * self.unit))
        self.tall = self.up + self.over + self.under
        self.flat = tall * self.unit < 6  # nothing to see of it from the side

    def _fits(self, line, room):
        """The scale at which they fill the room, though none gets a narrower place than its name needs."""
        line = sorted(line)
        while len(line) > 1 and line[0] * room / sum(line) < self.least:
            room -= self.least
            line.pop(0)
        return room / (sum(line) * self.ROOM)

    def place(self, wide):
        """How large the picture of a figure that wide has to be, in dots. Its floor lies `under` dots above the foot."""
        return max(self.least, int(wide * self.unit * self.ROOM)), self.tall

    def put(self, plates, title=""):
        """Stands them on the page."""
        album = self.album
        colour = np.array(looks.colour.rgb(album.ground), np.float32)
        dark = colour.mean() < 0.5
        across = album.inner - self.left
        spare = (across - sum(plate.dots.shape[1] for plate in plates)) / len(plates)
        figures = np.zeros((self.tall, album.inner, 4), np.float32)
        x, places = self.left + spare / 2, []
        for plate in plates:
            wide = plate.dots.shape[1]
            at = min(max(0, round(x)), album.inner - wide)
            figures[:, at : at + wide] = plate.dots
            places.append((at, wide, plate))
            x += wide + spare
        whole, names = np.tile(colour, (self.tall, album.inner, 1)), []
        if not album.bare:
            floor = self.tall - self.under
            rest = np.convolve((figures[max(0, floor - 4) : floor, :, 3] > 0.5).any(0), np.hanning(2 * self.under + 1) / self.under, "same").clip(0, 1)  # where something touches it, which shades it
            shade = 1 - 0.45 * rest * np.linspace(1, 0, self.tall - floor)[:, None] ** 2
            whole[floor - 2 : floor][figures[floor - 2 : floor, :, 3] > 0] = colour * 0.6  # where their feet cover half a dot, or a light line would part them from the floor
            whole[floor:] = (colour * (1.35 if dark else 0.9) + (0.02 if dark else 0)) * shade[..., None]
            step = nice(max(self.up / 4, album.words * 1.6) / self.unit)  # nice() may take the next smaller one
            for i in range(1, int((self.up + self.over * 0.3) / self.unit / step + 1e-6) + 1):
                row = floor - round(i * step * self.unit)
                if row > 2:
                    whole[row, round(album.words * 4) :] = np.clip(colour + (0.09 if dark else -0.09), 0, 1)
                    names.append((row, re.sub(r"\.?0+ ", " ", length(i * step)) if "." in length(i * step) else length(i * step)))
        if any(np.diff(plate.dots[..., 3].max(0) > 0.1).sum() > 2 for plate in plates):  # where one side shows things that stand apart, nobody could tell it from the next
            for (at, wide, _), (to, *_) in zip(places, places[1:]):
                whole[:, (at + wide + to) // 2] = looks.colour.rgb(album.page.wears.colours["ground"])
        whole = figures[..., :3] * figures[..., 3:] + (1 - figures[..., 3:]) * whole
        y, ink = album.y, readable("#4f606b", written(colour))
        album.picture(Plate(np.dstack([whole, np.ones(whole.shape[:2], np.float32)]), title), album.edge, y, note=False)
        for row, text in names:
            album.page.words(text, album.edge + album.words * 0.6, y + row + album.words * 0.34, "note", ink, album.words * 0.85)
        for at, wide, plate in places:
            album.note(plate, album.edge + at, y, wide, self.tall)
            album.caption(plate.says, album.edge + at + wide / 2, y + self.tall, wide + spare, "middle")
        album.y += self.tall + album.under


class Album:
    """A page of them. ground: what they stand before, one of GROUNDS or another colour. bare: nothing but the pictures and their names."""

    def __init__(self, wide, title, says="", ground=GROUNDS[0], bare=False):
        self.page, self.wide, self.ground, self.bare = Page(wide, looks.named("survey")), wide, ground, bare
        self.edge, self.gap = 0 if bare else round(wide * 0.02), max(6, round(wide * 0.007))
        self.inner = wide - 2 * self.edge
        self.words = 12 + wide / 196  # the size of what's said under a picture
        self.under = round(self.words * 2.3)
        self.taken = []  # where each picture lies and what it shows
        self.y = 0
        if bare:
            return
        large = self.words * 2.5
        title, large = fitted(title, "serif", large, self.inner)
        self.page.words(title, self.edge, self.edge + large * 0.8, "title", size=large)
        self.y = round(self.edge + large * 1.05)
        if says:
            says, size = fitted(says, "text", self.words, self.inner)
            self.page.words(says, self.edge, self.y + self.words * 1.1, "note", size=size)
            self.y += round(self.words * 1.6)
        self.y += round(self.words * 0.8)

    def side(self, many):
        """How wide each of so many pictures in a row is."""
        return (self.inner - (many - 1) * self.gap) // many

    def pair(self):
        """How large the two large pictures of a close look are, and the two small ones that stand over each other beside them."""
        large = int((self.inner - 2 * self.gap + self.under / 2) / 2.5)
        return large, (large - self.under) // 2

    def heading(self, text):
        text, size = fitted(text, "strong", self.words * 1.25, self.inner)
        self.page.words(text, self.edge, self.y + size, "label", size=size)
        self.y += round(size * 1.7)

    def caption(self, text, x, y, wide, align="left"):
        if text:
            text, size = fitted(text, "strong", self.words, wide)
            self.page.words(text, x, y + self.words * 1.35, "label", size=size, align=align)

    def note(self, plate, x, y, wide, tall):
        self.taken.append([round(x), round(y), wide, tall, plate.whole or plate.says])

    def picture(self, plate, x, y, note=True):
        tall, wide = plate.dots.shape[:2]
        self.page.picture(over(plate.dots, self.ground), x, y, wide, tall, says=plate.says)
        if note:
            self.note(plate, x, y, wide, tall)
            self.caption(plate.says, x, y + tall, wide)

    def row(self, plates):
        """Side by side from the left, or over the whole page where only the gaps are missing."""
        x = self.edge
        for plate in plates:
            self.picture(plate, x, self.y)
            x += plate.dots.shape[1] + self.gap
        self.y += max(len(plate.dots) for plate in plates) + self.under

    def close(self, plates):
        """Two large ones, and two small ones over each other beside them."""
        y, wide = self.y, plates[0].dots.shape[1] + self.gap
        for plate, x, down in zip(plates, (0, wide, 2 * wide, 2 * wide), (0, 0, 0, len(plates[-1].dots) + self.under)):
            self.picture(plate, self.edge + x, y + down)
        self.y += len(plates[0].dots) + self.under

    def save(self, path):
        """Writes it down, with where each picture lies for whoever wants to cut one out. Gives back how large it came out."""
        tall = math.ceil(self.y + self.edge * 0.4)
        self.page.panel(0, 0, self.wide, tall, self.page.wears.colours["ground"], z=-9)
        paint.paint(self.page.marks, self.wide, tall, 1, path, notes=[("Pictures", json.dumps(self.taken))])
        return self.wide, tall
