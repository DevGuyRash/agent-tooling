"""The page of beside.py: a picture and the model from the same camera, in frames that are rulers, and for each version where the two part. Lengths are in mm at the depth of the place, or in
pixels of the picture where nobody knows how deep that is."""
import numpy as np

from asking import listed, said
import looks
from looks.drawing import dots as d
from looks.survey import gauge
from looks.survey.gauge import EDGE, FINER, GAP, INNER, WIDE, Window, fitted, told
from looks.survey.model import TONES
from paper import Page, paint
import picture

WHOLE = "Whole"  # the place that a picture has when nobody asks for one
LOOKS = {"grey": "light and dark alone", "clay": "in clay, for its form", "mesh": "in clay, with its triangles"}


def called(place):
    """A place as somebody asked for it, in words."""
    fields = place.split(",")
    return said(fields[0] + ".") if len(fields) < 3 else f"At {', '.join(fields[:3])} m"


def solid(mask):
    """Without what's only a dot wide, which two pictures of the same thing differ by. Two dots stay."""
    def four(a):
        return a[:-1, :-1], a[1:, :-1], a[:-1, 1:], a[1:, 1:]

    wide = np.pad(mask, 1)
    whole = np.logical_and.reduce(four(wide))  # where a square of two by two lies in it
    wide[:] = False
    for corner in four(wide):
        corner |= whole
    return d.softened(wide[1:-1, 1:-1].astype(np.float32), 0.6)


def apart(detail, take, path, edges, gap=None):
    """The picture as a pale wash, with what only the model covers in red, what only the picture shows in yellow, and the model's outline over it. gap: the widest one, if it's to be drawn in."""
    colours = looks.named("survey").colours
    photo, mask = np.load(detail.photo), detail.mask
    light = photo @ np.float32([0.21, 0.72, 0.07])
    low, high = np.percentile(light[mask] if mask.any() else light, [2, 98])
    wash = d.ramp(np.clip((light - low) / max(high - low, 0.2), 0, 1) * 0.72 + 0.26, TONES)
    cover = np.load(take["cover"])
    if detail.plain:
        art = d.over(np.broadcast_to(d.tint(colours["field"]), wash.shape).copy(), wash, d.softened(mask.astype(np.float32), 0.6))
        art = d.over(art, d.tint(colours["new"]), solid((cover >= 0.5) & ~mask))
        art = d.over(art, d.tint(colours["gone"]) * (0.88 + 0.12 * light[..., None]), solid(mask & (cover < 0.5)))
    else:
        art = wash
    if edges or not detail.plain:
        art = d.over(art, d.tint(colours["newline"]), d.softened(take["inside"].astype(np.float32), 0.5) * 0.9)
        art = d.over(art, d.tint(colours["ink"]), d.softened(picture.spread(take["front"], 1).astype(np.float32), 0.6) * 0.9)
    art = d.over(art, d.tint(colours["ink"] if detail.plain else colours["newline"]), np.clip(d.slope(d.softened(cover, 0.9)) * 2.6, 0, 1))
    if gap and gap["far"]:
        scale = np.array([detail.width, detail.height]) / detail.box[2:]
        a, b = (np.array(gap[end]) * scale for end in ("start", "end"))
        long = np.linalg.norm(b - a)
        if long > 6:
            thick = max(2, max(detail.width, detail.height) / 400)
            foot = np.array([a[1] - b[1], b[0] - a[0]]) / long * thick * 3
            starts, ends = np.array([a, a - foot, b - foot]), np.array([b, a + foot, b + foot])
            for tone, more in ("paper", 2.6), ("ink", 1):
                art = d.over(art, d.tint(colours[tone]), d.strokes(starts, ends, thick * more, detail.height, detail.width))
    d.save(path, art)
    return path


class Sheet:
    def __init__(self, page):
        self.page, self.y = page, 0

    def frame(self, detail, art, x, top, wide):
        """One tile in its ruler. Gives its window."""
        size = np.array(detail.box[2:]) * (detail.mm or 1)
        window = Window((0, 0), size, x, top, wide, exact=True, most=40)
        gauge.frame(self.page, window, 9, 0)
        self.page.picture(art, window.x, window.y, window.wide, window.tall, z=2)
        return window

    def caption(self, x, wide, name, much="", says=""):
        name, size = fitted(name, "strong", 31, wide - (gauge.letters.width(much, "strong", 31) + 20 if much else 0))
        self.page.words(name, x, self.y + 31, "label", size=size)
        if much:
            self.page.words(much, x + wide, self.y + 31, "label", size=31, align="right")
        if says:
            says, size = fitted(says, "text", 23, wide)
            self.page.words(says, x, self.y + 64, "note", size=size)

    def part(self, detail, name, take, art, x, wide):
        """Where one version parts from the picture, with the widest gap drawn in. Gives its window."""
        scale, unit, gap = detail.mm or 1, "mm" if detail.mm else "px", take["gap"]
        if gap is None:
            self.caption(x, wide, name, "", "the picture has no plain background to measure against" if not detail.plain else "no outline of both in this frame")
        else:
            self.caption(x, wide, name, f"{told(gap['far'] * scale)} {unit}" if gap["far"] else "", f"half within {told(gap['median'] * scale)} {unit}, 95 % within {told(gap['most'] * scale)}")
        window = self.frame(detail, art, x, self.y + 92, wide)
        if gap and gap["far"] * scale * window.unit > 6:
            gauge.gap(self.page, *((np.array(one) * scale * window.unit + [window.x, window.y]) for one in (gap["start"], gap["end"])))
        return window

    def detail(self, detail, labels, folder, edges):
        """The picture and the newest version, and where each version parts from it. For a single one that's the largest: under the two where they're wide, beside them where they aren't, and in one row with
        them where they're tall."""
        alone, tall = len(labels) == 1, detail.height / detail.width
        arts = [apart(detail, take, str(folder / f"apart-{detail.index}-{i}.png"), edges) for i, take in enumerate(detail.takes)]
        half, third = (INNER - GAP) / 2, (INNER - 2 * GAP) / 3
        under, beside = tall <= 0.8, alone and 0.8 < tall <= 1.3
        wide = half if under or not alone else third
        bars = f"bars of {told(gauge.step(detail.box[2] * (detail.mm or 1), 40))} {'mm' if detail.mm else 'px'}"
        top = self.y
        for i, (name, says, art) in enumerate((("The picture", bars, detail.ground), (labels[-1], "from the same camera", detail.takes[-1]["art"]))):
            x = EDGE + (0 if beside else i * (wide + GAP))
            self.caption(x, wide, name, "", says)
            window = self.frame(detail, art, x, self.y + 92, wide)
            if i or beside:
                self.y += 92 + window.tall + 9 + 50
        if alone:
            after = self.y
            if not under:
                self.y = top
            window = self.part(detail, "Where they part", detail.takes[0], arts[0], EDGE if under else EDGE + (wide + GAP) * (1 if beside else 2), INNER if under else 2 * third + GAP if beside else third)
            self.y = max(after, self.y + 92 + window.tall + 9 + 50)
        self.dressed(detail, labels)
        if alone:
            return
        each = 2 if len(labels) in (2, 4) else 3
        small = (INNER - (each - 1) * GAP) / each
        for start in range(0, len(labels), each):
            for i, at in enumerate(range(start, min(start + each, len(labels)))):
                window = self.part(detail, labels[at], detail.takes[at], arts[at], EDGE + i * (small + GAP), small)
            self.y += 92 + window.tall + 9 + 50

    def dressed(self, detail, labels):
        """The looks somebody asked for, each beside the picture without its colours."""
        tiles = [(name if len(labels) > 1 else LOOKS[look].capitalize(), LOOKS[look] if len(labels) > 1 else "", take["looks"][look]) for look in LOOKS for name, take in zip(labels, detail.takes) if look in take["looks"]]
        if not tiles:
            return
        tiles.insert(0, ("The picture in grey", "", detail.grey))
        each = 2 if len(tiles) in (2, 4) else 3
        wide = (INNER - (each - 1) * GAP) / each
        for start in range(0, len(tiles), each):
            for i, (name, says, art) in enumerate(tiles[start : start + each]):
                self.caption(EDGE + i * (wide + GAP), wide, name, "", says)
                window = self.frame(detail, art, EDGE + i * (wide + GAP), self.y + 92, wide)
            self.y += 92 + window.tall + 9 + 50


def draw(details, labels, path, folder, args):
    wears = looks.named("survey")
    page, sheet = Page(WIDE, wears), None
    groups = {}
    for one in details:
        groups.setdefault(one.place, []).append(one)
    title = called(next(iter(groups)))
    if len(groups) > 1 or title == WHOLE:  # which says nothing by itself
        title = labels[0] if len(labels) == 1 else "Beside the picture"
    title, size = fitted(title, "serif", 150, INNER)
    page.words(title, EDGE - size * 0.04, 196, "name", size=size)
    seen = len({one.name for one in details})
    who = "Held" if title == listed(labels) else f"{listed(labels)}, held"
    says, small = fitted(f"{who} against {'the picture, from the same camera' if seen == 1 else f'{seen} pictures, each from its own camera'}.", "text", 30, INNER)
    page.words(says, EDGE + 2, 270, "body", "soft", small)
    sheet = Sheet(page)
    sheet.y = 360
    for place, some in groups.items():
        for one in some:
            heads = [called(place)] * (len(groups) > 1) + [said(one.name + ".")]
            page.words(heads[0], EDGE, sheet.y + 20, "title", size=54)
            if len(heads) > 1:
                page.words(heads[1], WIDE - EDGE, sheet.y + 20, "body", "soft", 30, "right")
            sheet.y += 66
            sheet.detail(one, labels, folder, "lines" in args.looks)
            sheet.y += 44
    plain = [one for one in details if one.plain]
    wide = (INNER - 2 * GAP) / 3

    def line(tone):
        return lambda x, y: page.line([(x, y + 50), (x + 20, y + 22), (x + 44, y + 30), (x + 66, y + 10)], 3, tone)

    entries = [("new", "Only the model", "it sticks out there", None), ("gone", "Only the picture", "the model lacks that", None), (None, "Its outline", "and where a part stands in front" if "lines" in args.looks else "over the picture, washed pale", line("ink")),
               (None, "The widest gap", "that ends inside the frame", lambda x, y: gauge.gap(page, (x + 2, y + 33), (x + 64, y + 33)))] if plain else []
    if "lines" in args.looks or len(plain) < len(details):
        entries.append((None, "A red line", "a strong change of shade on it" if len(plain) == len(details) else "the model over the picture", line("newline")))
    for i, one in enumerate(entries):
        gauge.swatch(page, EDGE + (i % 3) * (wide + GAP), sheet.y + (i // 3) * 104, *one)
    sheet.y += (len(entries) + 2) // 3 * 104 + 52
    page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, sheet.y, FINER, path)
