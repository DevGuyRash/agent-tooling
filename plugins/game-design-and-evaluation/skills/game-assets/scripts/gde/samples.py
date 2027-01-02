"""The page of game.py --paint: each picture with the spots that its colours were taken from, and each of them up close beside the colour it stands for, so that a wrong one can be told and put right."""
from pathlib import Path

import numpy as np

from asking import said
from gde import look
from gde.held import framed
import looks
from looks.survey import gauge
from looks.survey.gauge import EDGE, FINER, GAP, INNER, WIDE, fitted
from paper import Page, paint

TALL = 1500  # no picture takes more of the page than that
SPOT, SWATCH = 186, 74  # how tall a spot is up close, and how wide the colour beside it


def rounds(page, window, box, colour):
    """A box of the picture's dots, as a frame that reads on any colour."""
    (x, y), (right, foot) = window.put([box[0], -box[1]]), window.put([box[0] + box[2], -box[1] - box[3]])
    corners = [(x, y), (right, y), (right, foot), (x, foot)]
    for thick, tone in (9, "ink"), (6, "paper"), (3, colour):
        page.line(corners, thick, tone, closed=True, z=3)
    return np.array([x, y]), np.array([right, foot])


def card(page, x, y, wide, number, colour, art, box):
    """One colour: as it is on the model, the spot it was taken from, and where that is."""
    left, top, across, down = box
    spot = art[max(top, 0) : top + down, max(left, 0) : left + across]
    page.panel(x - 2.5, y - 2.5, wide + 5, SPOT + 5, "ink", z=1)
    page.panel(x, y, SWATCH, SPOT, colour)
    page.panel(x + SWATCH, y, wide - SWATCH, SPOT, "field")
    page.picture(spot, x + SWATCH, y, wide - SWATCH, SPOT, z=2, fill=False)  # whole, since what's wrong with it may lie at its rim
    gauge.number(page, (x + SWATCH, y + SPOT - 34), number, 23)
    page.words(colour, x, y + SPOT + 44, "label", size=29)
    page.words(f"{left}, {top}, {across} × {down} px", x + wide, y + SPOT + 44, "note", size=22, align="right")


def show(path, spots):
    """spots: {colour: (picture, (left, top, wide, tall))}, the colours as #rrggbb."""
    wears = looks.named("survey")
    page = Page(WIDE, wears)
    title, size = fitted("Where the paint is from", "serif", 150, INNER)
    page.words(title, EDGE - size * 0.04, 196, "name", size=size)
    for i, line in enumerate(("Each colour of the model beside the spot of the picture it was painted by.", "To move one: --paint \"#colour=left,top,width,height\", or =none for a plain one.")):
        page.words(line, EDGE + 2, 262 + 42 * i, "body", "soft", 30)
    y, number, each = 400, 0, 3
    wide = (INNER - (each - 1) * GAP) / each
    pictures = list(dict.fromkeys(picture for picture, _ in spots.values()))
    for picture in pictures:
        art = look.load(picture)
        tall, across = art.shape[:2]
        mine = [(colour, tuple(map(int, box))) for colour, (one, box) in spots.items() if one == picture]
        name, size = fitted(said(Path(picture).name), "serif", 54, INNER)
        page.words(name, EDGE, y + 20, "title", size=size)
        y += 66
        room = min(INNER, TALL * across / tall)
        window = framed(page, (0, 0, across, tall), 1, True, EDGE, y, room)
        page.picture(art, window.x, window.y, window.wide, window.tall, z=2)
        ends = [rounds(page, window, box, colour) for colour, box in mine]

        def full(x, y_):
            """Numbers stand beside the boxes and not in one."""
            return float(any((a - 20 <= [x, y_]).all() and ([x, y_] <= b + 20).all() for a, b in ends))

        taken = []
        for k, (a, b) in enumerate(ends):
            corner = np.array([a[0], a[1]])
            taken.append(gauge.free(corner, taken, full, (window.x, window.y), (window.x + window.wide, window.y + window.tall), size=42, least=28))
            page.line([corner, taken[-1]], 5, "paper", z=3)
            page.line([corner, taken[-1]], 2.2, "ink", z=3)
            gauge.number(page, taken[-1], number + k + 1, 25)
        y += window.tall + 90
        for k, (colour, box) in enumerate(mine):
            card(page, EDGE + k % each * (wide + GAP), y + k // each * (SPOT + 92), wide, number + k + 1, colour, art, box)
        number += len(mine)
        y += (len(mine) + each - 1) // each * (SPOT + 92) + 60
    page.panel(0, 0, WIDE, y, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, y, FINER, str(path))
    print("picture:", path)
