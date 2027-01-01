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
LOST = 0.2  # a dot nearer than this to the ground behind it can hardly be told from it


class Plate(NamedTuple):
    """A picture as rows of dots from the top down, and what it shows."""

    dots: np.ndarray
    says: str = ""


def ground(taken):
    """What the edge of these models stands out from best. taken: pairs of a picture and where the model is in it."""
    edges = np.concatenate([dots[on & ~_inner(on)][:, :3] for dots, on in taken])
    if not len(edges):
        return GROUNDS[1]
    lost = [(np.linalg.norm(edges - looks.colour.rgb(one), axis=1) < LOST).mean() for one in GROUNDS]
    return next((one for one, share in zip(GROUNDS, lost) if share < 0.03), GROUNDS[int(np.argmin(lost))])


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
    """Whole figures side by side on one floor, at the one scale that shows them all as large as the room allows. lines: for each line of them how wide each figure is, in metres. tall: the tallest."""

    ROOM = 1.07  # how much wider a place is than its figure

    def __init__(self, album, lines, tall, most):
        self.album, self.lines = album, lines
        self.over, self.under = round(album.words * 1.1), round(album.words * 1.5)  # room over their heads and for the floor
        self.left = round(album.words * 4.2)  # where the ruler has its numbers
        across = album.inner - self.left
        room = (across - album.gap * max(len(line) - 1 for line in lines)) / max(sum(line) * self.ROOM for line in lines)
        self.unit = min(room, (most / len(lines) - self.over - self.under) / max(tall, 1e-9))  # dots for each metre
        self.up = max(1, math.ceil(tall * self.unit))
        self.tall = self.up + self.over + self.under

    def place(self, wide):
        """How large the picture of a figure that wide has to be, in dots. Its floor lies `under` dots above the foot."""
        return max(8, math.ceil(wide * self.unit * self.ROOM)), self.tall

    def put(self, plates, title=""):
        """Stands them on the page. Each picture must have the plain ground behind its figure."""
        album = self.album
        colour = np.median(np.concatenate([plate.dots[0, :, :3] for plate in plates]), 0)
        dark = colour.mean() < 0.5
        whole = np.tile(colour.astype(np.float32), (self.tall, album.inner, 1))
        across = album.inner - self.left
        spare = (across - sum(plate.dots.shape[1] for plate in plates)) / len(plates)
        x, places = self.left + spare / 2, []
        for plate in plates:
            wide = plate.dots.shape[1]
            at = min(max(0, round(x)), album.inner - wide)
            whole[:, at : at + wide] = plate.dots[..., :3]
            places.append((at, wide, plate.says))
            x += wide + spare
        empty = np.abs(whole - colour).max(2) < 0.012
        floor = self.tall - self.under
        rest = np.convolve((~empty[max(0, floor - 4) : floor]).any(0), np.hanning(2 * self.under + 1) / self.under, "same").clip(0, 1)  # where something touches it, which shades it
        shade = 1 - 0.45 * rest * np.linspace(1, 0, self.tall - floor)[:, None] ** 2
        whole[floor:][empty[floor:]] = ((colour * (1.35 if dark else 0.9) + (0.02 if dark else 0)) * shade[..., None])[empty[floor:]]
        step = nice(self.up / self.unit / 4)
        faint = np.clip(colour + (0.09 if dark else -0.09), 0, 1)
        names = []
        for i in range(1, int((self.up + self.over * 0.3) / self.unit / step + 1e-6) + 1):
            row = floor - round(i * step * self.unit)
            if row > 2:
                whole[row, empty[row]] = faint
                names.append((row, re.sub(r"\.?0+ ", " ", length(i * step)) if "." in length(i * step) else length(i * step)))
        y, ink = album.y, readable("#4f606b", written(colour))
        album.picture(Plate(whole, title), album.edge, y, note=False)
        for row, text in names:
            album.page.words(text, album.edge + album.words * 0.6, y + row + album.words * 0.34, "note", ink, album.words * 0.85)
        for at, wide, says in places:
            album.note(says, album.edge + at, y, wide, self.tall)
            album.caption(says, album.edge + at + wide / 2, y + self.tall, wide + spare, "middle")
        album.y += self.tall + album.under


class Album:
    def __init__(self, wide, title, says=""):
        self.page, self.wide = Page(wide, looks.named("survey")), wide
        self.edge, self.gap = round(wide * 0.02), max(6, round(wide * 0.007))
        self.inner = wide - 2 * self.edge
        self.words = 12 + wide / 196  # the size of what's said under a picture
        self.under = round(self.words * 2.3)
        self.taken = []  # where each picture lies and what it shows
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

    def note(self, says, x, y, wide, tall):
        self.taken.append([round(x), round(y), wide, tall, says])

    def picture(self, plate, x, y, note=True):
        tall, wide = plate.dots.shape[:2]
        self.page.picture(plate.dots, x, y, wide, tall, says=plate.says)
        if note:
            self.note(plate.says, x, y, wide, tall)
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
