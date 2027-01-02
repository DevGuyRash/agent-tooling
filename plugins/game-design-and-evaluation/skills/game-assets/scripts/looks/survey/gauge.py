"""What a measured drawing is read by: the frame that is a ruler, the line across a gap, the numbers of places and the key. For any page, in its own units. Plain numpy."""
import math

import numpy as np

from paper import type as letters

WIDE, EDGE, GAP, FINER = 1600, 110, 58, 1.25  # how wide a page is, its margin, what's between two frames, and how many dots it gets for each unit
INNER = WIDE - 2 * EDGE


def step(span, most=50):
    """How long each bar of a ruler is, so that no more than that many fit along it: 1, 2 or 5 of some power of ten."""
    least = span / most
    ten = 10.0 ** math.floor(math.log10(least))
    return next(ten * k for k in (1, 2, 5, 10) if ten * k >= least * (1 - 1e-9))


def told(mm, near=None):
    """A length as somebody would say it: as fine as one of that size needs, or as its neighbours on a ruler do. near: how far apart those are."""
    if near:  # 2.5 apart takes a place behind the point as well
        digits = next((n for n in range(12) if abs(round(near, n) - near) < near * 1e-6), 12)
    else:
        digits = min(max(0, 1 - math.floor(math.log10(abs(mm))) if abs(mm) > 1e-9 else 0), 6)
    text = f"{mm:.{digits}f}"
    return (text.rstrip("0").rstrip(".") if near is None and "." in text and mm == float(text) else text).replace("-", "\u2212")


class Window:
    """A rectangle cut out of a plane, in mm, and where it lies on a page. Its edges stand on whole steps of its ruler unless it's exact."""

    def __init__(self, low, high, x, y, wide, tall=None, most=50, exact=False):
        low, high = np.asarray(low, float), np.asarray(high, float)
        size = high - low
        if tall is not None:  # as much more on both sides as it takes to fill the place
            size = np.maximum(size, size[::-1] * [wide / tall, tall / wide])
            low = (low + high - size) / 2
            high = low + size
        self.step = step(size[0], most)
        if not exact and tall is None:
            low, high = np.floor(low / self.step) * self.step, np.ceil(high / self.step) * self.step
        self.low, self.high, self.x, self.y, self.wide = low, high, x, y, wide
        self.unit = wide / (high - low)[0]  # of the page, for each mm
        self.tall = (high - low)[1] * self.unit

    def put(self, points):
        """Where places on the plane lie on the page."""
        return (np.asarray(points, float) - self.low) * [self.unit, -self.unit] + [self.x, self.y + self.tall]

    def dots(self, points, finer):
        """And in a picture that fills it with so many dots for each unit of the page."""
        return (self.put(points) - [self.x, self.y]) * finer

    def holds(self, points, more=0):
        p = np.asarray(points, float)
        return ((p >= self.low - more) & (p <= self.high + more)).all(-1)

    def within(self, line):
        """For each stretch of a line whether any of it is in here, and the middle of what is, which lies in here even where both ends don't."""
        a, along = line[:-1], np.diff(line, axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            ends = np.sort(np.stack([(self.low - a) / along, (self.high - a) / along]), axis=0)
        level = along == 0  # never comes to the sides in that direction: always between them, or never
        between = (a >= self.low) & (a <= self.high)
        first = np.where(level, np.where(between, 0, 2), ends[0]).max(1).clip(0)
        last = np.where(level, np.where(between, 1, -1), ends[1]).min(1).clip(None, 1)
        return first <= last, a + along * ((first + last) / 2)[:, None]


def frame(page, window, band=14, words=23, z=1, unit="mm", down=False):
    """The frame is the ruler: each bar is one step of it, and every fifth has its number beside it, if words isn't 0, or as many as there's room for. down: for a picture, whose dots are counted from the top, which the window holds as
    less than nothing."""
    w, edge = window, band * 0.45
    for more, colour in (edge + 2.5, "ink"), (edge, "paper"):
        page.panel(w.x - band - more, w.y - band - more, w.wide + 2 * (band + more), w.tall + 2 * (band + more), colour, z=z)
    for k in range(2):
        for i in range(math.floor(w.low[k] / w.step + 1e-6), math.ceil(w.high[k] / w.step - 1e-6)):
            a, b = (min(max(v * w.step, w.low[k]), w.high[k]) for v in (i, i + 1))
            (x, y), (right, foot) = w.put([a, b] if k else [a, w.low[1]]), w.put([w.low[0], a] if k else [b, w.low[1]])
            if i % 2 == 0:
                for side in (0, 1):
                    if k:
                        top = w.put([0, b])[1]
                        page.panel(w.x - band if side else w.x + w.wide, top, band, w.put([0, a])[1] - top, "ink", z=z)
                    else:
                        page.panel(x, w.y - band if side else w.y + w.tall, right - x, band, "ink", z=z)
        if not words:
            continue
        first, last = math.ceil(w.low[k] / w.step), math.floor(w.high[k] / w.step)
        for every in (5, 10, 20, 40, 100):
            named = [(told(-i * w.step if k and down else i * w.step, w.step * 5) if i else "0", i * w.step) for i in range(first, last + 1) if i % every == 0]
            if not k and named:
                named[0] = f"{named[0][0]} {unit}", named[0][1]
            if max((letters.width(text, "text", words) + words * 0.6 if k == 0 else words * 1.15 for text, _ in named), default=0) <= every * w.step * w.unit:
                break
        for text, value in named:
            place = w.put([value, w.low[1]] if k == 0 else [w.low[0], value])
            if k == 0:
                page.words(text, place[0], w.y + w.tall + band + words * 1.8, "note", size=words, align="middle")
            else:
                page.words(text, w.x - band - words * 0.85, place[1] + words * 0.35, "note", size=words, align="right")


def gap(page, a, b, colour="ink", thick=2.6, z=3):
    """The line across a gap, with a bar at each end, as on a drawing that somebody builds from. It has a pale edge, so that it reads on any colour."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    along = (b - a) / long if long > 1e-9 else np.array([1.0, 0.0])
    side, head = along[::-1] * [-1, 1], min(11, long / 3)
    for tone, more in ("paper", 5), (colour, 0):
        page.line([a, b], thick + more, tone, z=z)
        for end, way in (a, 1), (b, -1):
            page.line([end - side * 15, end + side * 15], thick + more, tone, z=z)
            if long > 24:
                page.line([end + along * way * head + side * 6, end, end + along * way * head - side * 6], thick + more, tone, z=z)


def cross(page, x, y, long=26, open_=7, z=3):
    """A small cross with an open middle, so that what it stands on can still be seen."""
    for tone, thick in ("paper", 6.5), ("ink", 2.2):
        for way in (1, 0), (-1, 0), (0, 1), (0, -1):
            way = np.array(way)
            page.line([(x, y) + way * open_, (x, y) + way * long], thick, tone, z=z)


def number(page, place, text, size=26, hollow=False, z=4):
    """The number of a place on a disc. hollow: for one that can't be seen from here."""
    x, y = place
    page.disc(x, y, size * 1.62, "ink", z=z)
    if hollow:
        page.disc(x, y, size * 1.62 - 5, "paper", z=z + 0.1)
    page.words(str(text), x, y + size * 0.35, "label", "ink" if hollow else "paper", size, "middle", z=z + 0.2)


def busy(full, window):
    """What free() asks of a picture in that window. full: for each of its dots whether something is drawn there."""
    def much(x, y):
        j, i = ((np.array([x, y]) - [window.x, window.y]) * FINER).astype(int)
        one = full[max(i - 26, 0):i + 26, max(j - 26, 0):j + 26]
        return float(one.max()) if one.size else 1.0
    return much


def free(place, taken, full, low, high, size=44, least=60, most=460):
    """Somewhere near a place for its number, clear of the others and if possible of what's drawn. taken: where numbers are already. full(x, y): how much of what's there is drawn on, 0 to 1."""
    best = None
    for reach in np.arange(least, most, 20):
        for turn in np.arange(48) * math.pi / 24:
            at = place + reach * np.array([math.cos(turn), math.sin(turn)])
            if (at < np.asarray(low) + size * 0.7).any() or (at > np.asarray(high) - size * 0.7).any() or any(np.linalg.norm(at - other) < size * 1.35 for other in taken):
                continue
            cost = reach + 900 * full(*at)
            if best is None or cost < best[0] - 1e-6:
                best = cost, at
        if best and best[0] < reach:
            break
    return best[1] if best else np.asarray(place, float)


def swatch(page, x, y, colour, name, says, draw=None, room=400):
    """One line of the key. draw(x, y): draws into the square in place of a colour. room: how long its name may be."""
    if draw:
        draw(x, y)
    else:
        page.panel(x, y, 66, 66, "ink")
        page.panel(x + 2.4, y + 2.4, 61.2, 61.2, colour)
    face = page.style("label").face
    size = min(30, max(22, 30 * room / max(letters.width(name, face, 30), 1e-9)))
    page.words(letters.lines(name, face, size, room, most=1)[0], x + 92, y + (29 if says else 44), "label", size=size)
    if says:
        page.words(says, x + 92, y + 63, "note", size=25)


def fitted(text, face, size, room):
    """A line of words that fits, smaller if that does it and shortened if it has to be."""
    size = max(size * 0.5, min(size, size * room / max(letters.width(text, face, size), 1e-9)))
    return letters.lines(text, face, size, room, most=1)[0], size
