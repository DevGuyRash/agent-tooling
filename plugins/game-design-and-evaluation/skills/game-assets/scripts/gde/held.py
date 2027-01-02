"""The page of beside.py: a picture and the model from the same camera, in frames that are rulers, and for each version where the two part. Lengths are in mm at the depth of the place, or in
pixels of the picture where nobody knows how deep that is."""
import re

import numpy as np

from asking import listed, said
from gde import matched
from gde.matched import contour
import looks
from looks.drawing import dots as d
from looks.survey import gauge
from looks.survey.gauge import EDGE, FINER, GAP, INNER, WIDE, Window, fitted, told
from looks.survey.model import TONES
from paper import Page, paint
import picture

WHOLE = "Whole"  # the place that a picture has when nobody asks for one
LOOKS = {"grey": "light and dark alone", "clay": "in clay, for its form", "mesh": "in clay, with its triangles", "levels": "levels of light", "over": "laid over the picture", "edges": "its lines and the picture's",
         "difference": "lighter or darker than the picture", "direction": "which way its detail runs", "distance": "how far away it is"}
VERSIONS = ("blue", "#1663c7"), ("red", "#d8322a"), ("green", "#178a4c"), ("purple", "#8b3fb5"), ("orange", "#d97a00"), ("teal", "#0a8f9c")  # for the outlines of several versions over one picture
PARTED = {"color", "apart"}  # what a sheet has of a place anyway, and of a traced shape if somebody asks for it
ALONE = "#93a5b0"  # what the picture has nothing to tell by
LIGHT = np.float32([0.21, 0.72, 0.07])
BANDS = 8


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


def pale(photo, mask=None):
    """A picture as a pale wash, which leaves room for what's drawn on it."""
    light = photo @ LIGHT
    low, high = np.percentile(light[mask] if mask is not None and mask.any() else light, [2, 98])
    return d.ramp(np.clip((light - low) / max(high - low, 0.2), 0, 1) * 0.72 + 0.26, TONES)


def stroked(art, line, colour, thick, edge="paper", more=2.4):
    """A line over a picture, with a rim of its own, if edge isn't None, so that it reads on any colour."""
    colours = looks.named("survey").colours
    if len(line):
        for tone, wide, much in ((edge, thick * more, 0.85),) * bool(edge) + ((colour, thick, 1),):
            art = d.over(art, d.tint(colours.get(tone, tone)), d.strokes(line[:, 0], line[:, 1], wide, *art.shape[:2]) * much)
    return art


def drawn(art, lines, points=None, crosses=()):
    """A picture with lines on it, each as (colour, its pieces, the dots it has beside them). points: what somebody gave the first one by. crosses: the middles, as (colour, place)."""
    colours = looks.named("survey").colours
    thick = max(2.2, max(art.shape[:2]) / 330)
    for colour, line, dots_ in lines:
        if dots_ is not None and dots_.any():
            on = picture.spread(dots_, max(1, round(thick / 3)))
            art = d.over(art, d.tint(colours["paper"]), d.softened(picture.spread(on, round(thick / 2)).astype(np.float32), 0.6) * 0.85)
            art = d.over(art, d.tint(colours[colour]), d.softened(on.astype(np.float32), 0.6))
        art = stroked(art, line, colour, thick, "ink" if colour == "gone" else "paper", 1.9 if colour == "gone" else 2.4)
    for k, (colour, place) in enumerate(crosses):
        arms = np.array([[-1, 0], [0, -1]]) * thick * 5
        art = stroked(art, np.stack([place + arms, place - arms], 1), colour, thick * 0.8, "ink" if colour == "gone" else "paper", 2.4)
    if points is not None:
        for tone, size in ("ink", 3.4), ("paper", 2.2):
            art = d.over(art, d.tint(colours[tone]), d.strokes(points - [0.01, 0], points + [0.01, 0], thick * size, *art.shape[:2]))
    return art


def over(photo, model, cover):
    """The model half see-through over the picture, with its outline."""
    art = d.over(photo, model, cover * 0.5)
    return stroked(art, contour(cover, 0.5), "ink", max(1.4, max(cover.shape) / 700))


def edges(photo, theirs, ours):
    """The lines that a picture and a model have in themselves over each other. Gives the picture, what share of the picture's has one of the model's beside it, how near that has to be in dots, and
    within how many half of them lie."""
    colours = looks.named("survey").colours
    size = max(theirs.shape)
    fine, art = max(1, round(size / 900)), pale(photo)
    reach = max(2, round(size / 250))
    same = [one & picture.spread(other, reach) for one, other in ((theirs, ours), (ours, theirs))]
    for colour, mask in ("goneline", theirs & ~same[0]), ("new", ours & ~same[1]), ("ink", same[1]):
        on = d.softened(picture.spread(mask, fine).astype(np.float32), 0.6)
        if colour == "goneline":
            art = d.over(art, d.tint(colours["ink"]), d.softened(picture.spread(mask, fine + 1).astype(np.float32), 0.6) * 0.55)
            colour = "gone"
        art = d.over(art, d.tint(colours[colour]), on)
    if not theirs.any() or not ours.any():
        return art, 0.0, reach, None
    far = matched.nearest(*(matched.fewer(np.argwhere(one), 20000) for one in (theirs, ours)))[1]
    return art, same[0].sum() / theirs.sum(), reach, np.median(far)


def scaled(rgb, mask):
    """How light it is, from 0 for what's darkest in there to 1 for the lightest, however it was exposed."""
    light = d.softened(rgb @ LIGHT, max(1, max(mask.shape) / 300))
    low, high = np.percentile(light[mask] if mask.any() else light, [0.5, 99.5])
    return (light - low) / max(high - low, 0.25)  # on something evenly lit that would blow up whatever small thing differs


def levels(rgb, mask):
    """Light as the heights on a map: every line runs along places that are equally light. Where form and sun agree, so do the lines."""
    colours, value = looks.named("survey").colours, scaled(rgb, mask)
    steps = np.clip(np.floor(value * BANDS), 0, BANDS - 1) / (BANDS - 1)
    thick = max(1.3, max(mask.shape) / 800)
    art = d.over(d.ramp(steps, TONES), d.tint(colours["ink"]), d.lines(np.clip(value, 0.5 / BANDS, 1 - 0.5 / BANDS), 1 / BANDS, thick) * 0.8)
    if mask.any() and not mask.all():
        art = d.over(np.broadcast_to(d.tint(colours["field"]), art.shape).copy(), art, d.softened(mask.astype(np.float32), 0.6))
        art = stroked(art, contour(mask, 0.5), "ink", thick * 1.5)
    return art


def difference(photo, model, mask):
    """Mid grey where the model is as light as the picture once both are exposed alike, lighter where it's lighter. Gives the picture and how much half of it differs by, of the whole range, or None
    where there's nothing of both."""
    colours = looks.named("survey").colours
    off = scaled(model, mask) - scaled(photo, mask)
    art = np.repeat(np.clip(0.5 + off * 0.7, 0, 1)[..., None], 3, 2).astype(np.float32)
    down, along = np.indices(mask.shape)
    wide = max(6, round(max(mask.shape) / 50))  # hatched, as no grey could be
    ground = np.where(((down + along) % (2 * wide) < wide)[..., None], d.tint(colours["field"]), d.tint(colours["gone"]) * 0.35 + d.tint(colours["paper"]) * 0.65)
    art = d.over(ground.astype(np.float32), art, d.softened(mask.astype(np.float32), 0.6))
    return art, float(np.median(abs(off[mask]))) if mask.any() else None


def together(photo, outlines):
    """Several outlines over one picture, each in its own colour. The first is the widest, so that it shows on both sides of whatever runs along it."""
    art, thick = pale(photo), max(1.4, max(photo.shape[:2]) / 400)
    more = min(1.1, 2.5 / max(len(outlines) - 1, 1))  # six of them would fill a band otherwise
    wides = [thick * (1 + more * (len(outlines) - 1 - i)) for i in range(len(outlines))]
    for rim in True, False:  # all the pale rims first, or one of them would cover the line before it
        for (_, colour), line, wide in zip(VERSIONS, outlines, wides):
            art = stroked(art, line, "paper" if rim else colour, wide + thick * 1.4 * rim, None)
    return art


def apart(detail, take, path, edges, gap=None):
    """The picture as a pale wash, with what only the model covers in red, what only the picture shows in yellow, and the model's outline over it. gap: the widest one, if it's to be drawn in."""
    colours = looks.named("survey").colours
    photo, mask = np.load(detail.photo), detail.mask
    light, wash = photo @ LIGHT, pale(photo, mask)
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


def framed(page, box, each, counted, x, top, wide, band=9, words=15):
    """The frame of a tile, which is its ruler. box: what it shows of the picture, as left, top, wide and tall in dots. each: how long one of them is. counted: whether the ruler has the picture's own dots
    on it, with their numbers, so that a place can be read off. Gives its window."""
    size = np.array(box[2:]) * each
    low = np.array([box[0], -box[1] - box[3]]) if counted else np.zeros(2)
    window = Window(low, low + size, x, top, wide, exact=True, most=40)
    gauge.frame(page, window, band, words * counted, unit="px", down=True)
    return window


class Sheet:
    def __init__(self, page):
        self.page, self.y = page, 0

    def frame(self, detail, art, x, top, wide):
        """One tile in its ruler. Gives its window."""
        window = framed(self.page, detail.box, detail.each, detail.counted, x, top, wide, words=24 if wide == INNER else 15)  # beside another there's less room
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
        scale, unit, gap = detail.each, detail.unit, take["gap"]
        if gap is None:
            self.caption(x, wide, name, "", "the picture has no plain background to measure against" if not detail.plain else "no outline of both in this frame")
        else:
            self.caption(x, wide, name, f"{told(gap['far'] * scale)} {unit}" if gap["far"] else "", f"half within {told(gap['median'] * scale)} {unit}, 95 % within {told(gap['most'] * scale)}")
        window = self.frame(detail, art, x, self.y + 92, wide)
        if gap and gap["far"] * scale * window.unit > 6:
            gauge.gap(self.page, *((np.array(one) * scale * window.unit + [window.x, window.y]) for one in (gap["start"], gap["end"])))
        return window

    def alone(self, detail):
        """A picture without any model."""
        self.caption(EDGE, INNER, "The picture", "", f"bars of {told(gauge.step(detail.box[2] * detail.each, 40))} {detail.unit}, from its left and top")
        self.y += 92 + self.frame(detail, detail.ground, EDGE, self.y + 92, INNER).tall + 9 + 50
        if "direction" in detail.partners:
            self.caption(EDGE, INNER, LOOKS["direction"].capitalize(), "", "where it clearly runs one way")
            self.y += 92 + self.frame(detail, detail.partners["direction"], EDGE, self.y + 92, INNER).tall + 9 + 50

    def detail(self, detail, labels, folder, edges):
        """The picture and the newest version, and where each version parts from it. For a single one that's the largest: under the two where they're wide, beside them where they aren't, and in one row with
        them where they're tall."""
        alone, tall = len(labels) == 1, detail.height / detail.width
        arts = [apart(detail, take, str(folder / f"apart-{detail.index}-{i}.png"), edges) for i, take in enumerate(detail.takes)]
        half, third = (INNER - GAP) / 2, (INNER - 2 * GAP) / 3
        under, beside = tall <= 0.8, alone and 0.8 < tall <= 1.3
        wide = half if under or not alone else third
        bars = f"bars of {told(gauge.step(detail.box[2] * detail.each, 40))} {detail.unit}" + ", from its left and top" * detail.counted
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
        """The looks somebody asked for, each beside what it's to be held against, and then every version at once."""
        several = len(labels) > 1
        for group in ("grey", "clay", "mesh"), ("levels",), ("over",), ("edges",), ("difference",), ("direction",), ("distance",):
            tiles = [(name if several else LOOKS[look].capitalize(), "", take.get(look) or LOOKS[look] * several, take["looks"][look]) for look in group for name, take in zip(labels, detail.takes) if look in take["looks"]]
            if tiles and "grey" in group:
                tiles.insert(0, ("The picture in grey", "", "", detail.grey))
            if tiles and group[0] in detail.partners:
                tiles.insert(0, ("The picture", "", LOOKS[group[0]] + detail.also.get(group[0], ""), detail.partners[group[0]]))
            self.tiles(detail, tiles)
        if "together" in detail.partners and any(len(take["outline"]) for take in detail.takes):
            self.together(detail, labels)

    def tiles(self, detail, tiles):
        """Pictures of one place in rows, each as (name, how much, what there is to say, picture)."""
        each = len(tiles) if len(tiles) < 3 else 2 if len(tiles) == 4 else 3
        for start in range(0, len(tiles), each or 1):
            wide, row = (INNER - (each - 1) * GAP) / each, tiles[start : start + each]
            told_ = [lines_of(says, wide) for _, _, says, _ in row]
            under = 61 + 31 * max(1, max(map(len, told_)))
            for i, ((name, much, _, art), lines) in enumerate(zip(row, told_)):
                x = EDGE + i * (wide + GAP)
                self.caption(x, wide, name, much)
                self.notes(x, self.y + 64, lines)
                window = self.frame(detail, art, x, self.y + under, wide)
            self.y += under + window.tall + 9 + 50

    def notes(self, x, y, lines):
        for k, line in enumerate(lines):
            self.page.words(line, x, y + 31 * k, "note", size=23)

    def together(self, detail, labels):
        """Every outline over one picture, with what each colour is and how far off that is beside it."""
        scale, unit, top = detail.each, detail.unit, self.y
        narrow = (INNER - 2 * GAP) / 3
        wide = 2 * narrow + GAP
        self.caption(EDGE, wide, "All of them", "", "their outlines over the picture")
        window = self.frame(detail, detail.partners["together"], EDGE, top + 92, wide)
        x, y = EDGE + wide + GAP, top + 92
        for (_, colour), name, take in zip(VERSIONS, labels, detail.takes):
            self.page.line([(x, y + 16), (x + 52, y + 16)], 7, colour)
            name, size = fitted(name, "strong", 30, narrow - 72)
            self.page.words(name, x + 72, y + 26, "label", size=size)
            says = f"half within {told(take['gap']['median'] * scale)} {unit}, 95 % within {told(take['gap']['most'] * scale)}. " if take["gap"] else ""
            lines = lines_of(says + (matched.put(take["fit"], scale, unit) if take["fit"] else ""), narrow - 72)
            self.notes(x + 72, y + 60, lines)
            y += 60 + 31 * len(lines) + 22
        self.y = max(top + 92 + window.tall + 9 + 50, y + 20)

    def traced(self, detail, labels):
        """What somebody traced in the picture, and the same on each version."""
        given = "as traced, with the places it was given by" if detail.trace.kind != "inside" else "found from one place inside"
        self.tiles(detail, [("The picture", "", given, detail.partners["traced"]), *((name, take["much"], take["told"], take["looks"]["traced"]) for name, take in zip(labels, detail.takes))])


def lines_of(says, wide, size=23):
    """A few words in as many lines as they take, each sentence on one of its own."""
    lines = []
    for sentence in filter(None, says.split(". ")):
        line = ""
        for word in re.sub(r"(?<=\d) (?=[^\d ])", "\N{NO-BREAK SPACE}", sentence[0].upper() + sentence[1:] if lines else sentence).split(" "):
            if line and gauge.letters.width(f"{line} {word}", "text", size) > wide:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        lines.append(line)
    return [line.replace("\N{NO-BREAK SPACE}", " ") for line in lines]


def draw(details, labels, path, folder, args):
    wears = looks.named("survey")
    page, sheet = Page(WIDE, wears), None
    groups = {}
    for one in details:
        groups.setdefault(one.place, []).append(one)
    title = called(next(iter(groups)))
    if len(groups) > 1 or title == WHOLE:  # which says nothing by itself
        title = labels[0] if len(labels) == 1 else "Beside the picture" if labels else "The picture"
    title, size = fitted(title, "serif", 150, INNER)
    page.words(title, EDGE - size * 0.04, 196, "name", size=size)
    seen = len({one.name for one in details})
    who = "Held" if not labels or title == listed(labels) else f"{listed(labels)}, held"
    says = f"{who} against {'the picture, from the same camera' if seen == 1 else f'{seen} pictures, each from its own camera'}." if labels else "Places count from its left and its top, in its own dots."
    says, small = fitted(says, "text", 30, INNER)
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
            if one.trace:
                sheet.traced(one, labels)
                if PARTED & set(one.looks):
                    sheet.detail(one, labels, folder, "lines" in args.looks)
                else:
                    sheet.dressed(one, labels)
            elif labels:
                sheet.detail(one, labels, folder, "lines" in args.looks)
            else:
                sheet.alone(one)
            sheet.y += 44
    shapes, details = [one for one in details if one.trace], [one for one in details if not one.trace or PARTED & set(one.looks)]
    plain = [one for one in details if one.plain and labels]
    wide = (INNER - 2 * GAP) / 3

    def line(tone):
        return lambda x, y: page.line([(x, y + 50), (x + 20, y + 22), (x + 44, y + 30), (x + 66, y + 10)], 3, tone)

    def washes(x, y, tone):
        for k in range(6):
            page.panel(x + 11 * k, y, 11, 66, tone, fade=(k + 0.5) / 6)
        for k in range(3):
            page.line([(x, y + 14 + 20 * k), (x + 66, y + 8 + 20 * k)], 1.6, "ink")

    def strokes(tone):
        return lambda x, y: [page.line([(x + k, y + 56 - k / 3), (x + k + 14, y + 32 - k / 3), (x + k + 32, y + 18 - k / 3)], 3.4, tone) for k in (0, 11, 22, 33)]

    entries = [("new", "Only the model", "it sticks out there", None), ("gone", "Only the picture", "the model lacks that", None), (None, "Its outline", "and where a part stands in front" if "lines" in args.looks else "over the picture, washed pale", line("ink")),
               (None, "The widest gap", "that ends inside the frame", lambda x, y: gauge.gap(page, (x + 2, y + 33), (x + 64, y + 33)))] if plain else []
    if shapes:
        also = ", or a line of its own" * ("edges" in args.looks)
        entries += [(None, "A yellow line", "traced in the picture" + also, line("gone")), (None, "A red line", "the same on the model" + also, line("new"))]
    elif "edges" in args.looks:
        entries += [(None, "A yellow line", "only in the picture", line("gone")), (None, "A red line", "only on the model", line("new"))]
    elif labels and ("lines" in args.looks or len(plain) < len(details)):
        entries.append((None, "A red line", "a strong change of shade on it" if len(plain) == len(details) else "the model over the picture", line("newline")))
    if "edges" in args.looks:
        entries.append((None, "A dark line", "both, as near as it says", line("ink")))
    if "difference" in args.looks:
        entries += [("#808080", "Mid grey", "as light as the picture", None), (None, "Hatched", "only one of them, or neither", lambda x, y: [page.line([(x + k, y + 60), (x + k + 22, y + 6)], 6, "gone", fade=0.5) for k in (0, 20, 40)])]
    if "direction" in args.looks and labels:
        entries += [(None, "Dark strokes", "run as in the picture", strokes("ink")), (None, "Red strokes", "run another way", strokes("new")), (None, "Yellow strokes", "only in the picture", strokes("gone")),
                    (None, "Grey strokes", "the picture shows none there", strokes(ALONE))]
    if "distance" in args.looks:
        entries += [(None, "Reddened", "nearer than the picture", lambda x, y: washes(x, y, "new")), (None, "Yellowed", "farther away than it", lambda x, y: washes(x, y, "gone"))]
    for i, one in enumerate(entries):
        gauge.swatch(page, EDGE + (i % 3) * (wide + GAP), sheet.y + (i // 3) * 104, *one)
    sheet.y += (len(entries) + 2) // 3 * 104 + 52
    page.panel(0, 0, WIDE, sheet.y, wears.colours["ground"], z=-9)
    paint.paint(page.marks, WIDE, sheet.y, FINER, path)
