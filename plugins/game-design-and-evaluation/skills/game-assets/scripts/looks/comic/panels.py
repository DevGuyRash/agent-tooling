"""Panels of a comic: a splash page, shots from all round, movements with their sound, and the facts. Plain Python."""
import itertools
import math

from figures import figure
from figures.kit import HERO, Stack, Words, spread_over
from figures.numbers import told_apart
from figures.outlines import KNOWN, outline
from looks.colour import apart, between, lch, make
from looks.drawing import chance
from looks.drawing.boxes import InHand, Pairs, Spread, arranged, became, faced, far as distance, few, in_versions, level, mounted, moving, opens, plainly, reaches, seen, usual, versions
from looks.drawing.fitting import fills
from looks.drawing.lines import inside, moved, nice, one_way, outlines
from paper import Box
from paper import type as letters
from photo import Art, landed, outer, standing

EDGE, GUTTER, BORDER = 50, 24, 7  # how wide the paper is round the panels, how far they lie apart, and how thick their frames are
INKS = "#ffd12e", "#ff8b2c", "#ee3e2e", "#f2608f", "#7d5bd0", "#2f6fe0", "#2fb4e4", "#3fb58a", "#a6cf3c"  # what a press of this kind had
BEHIND, SIDE, ABOVE = (205, 8), (90, 2), (28, 62)
QUIET = "idle", "breath", "sleep", "rest", "sit", "stand", "wait"  # movements that make no noise
GAITS = "walk", "run", "scurry", "trot", "gallop", "jog", "sprint", "crawl", "fly", "swim", "drive", "roll", "march", "slither"  # movements that get somewhere
GRADES = "#9fe07a", "#cfe86a", "#ffe24f", "#ffab45", "#ff6f5a"  # from light work to heavy


def inks(model):
    """The colours for what's behind a model, the ones first that it stands out from best."""
    return sorted(INKS, key=lambda ink: -sum(share * min(apart(ink, one), 0.36) for one, share in model.told.get("colours", ())))


def deeper(tint, much=0.12):
    """The same ink where more of it lies. A yellow turns to orange and a lime to green, because both would turn muddy."""
    l, c, h = lch(tint)
    if 70 < h < 112:
        return make(l - 0.6 * much, c, h - 26)
    if 112 <= h < 135:
        return make(l - 0.7 * much, c, h + 18)
    return make(l - much, c, h - 6)


def strip(*rows, under=0):
    """Rows of panels as far apart as panels are, from edge to edge of the page."""
    return Spread(Stack(*rows, gap=GUTTER), EDGE, GUTTER, under)


# --- what a page is drawn with -----------------------------------------------------------------------------------------------------------


def panel(page, corners, tint, z=0.5):
    """A panel in one flat colour with its frame. Anything goes in it, and the frame comes last: see frame()."""
    page.shape([corners], tint, z=z)


def flat(page, x, y, wide, tall, tint, z=0.5):
    """A straight panel, on which the page sees to it that words can be read."""
    page.ground(x, y, wide, tall, dict(sweep=[(0.0, tint), (1.0, tint)], lights=[]), z=z)


def frame(page, corners, z=1.9):
    page.line(corners, BORDER, "black", closed=True, z=z)


def rays(page, corners, spot, tint, many=26, turn=0.0, z=0.55):
    """A burst of rays out of one place, cut to its panel."""
    far = 2 * max(math.dist(spot, corner) for corner in corners)
    for i in range(many):
        a, b = (2 * math.pi * (i + share) / many + turn for share in (0, 0.5))
        ring = inside([spot, (spot[0] + far * math.cos(a), spot[1] + far * math.sin(a)), (spot[0] + far * math.cos(b), spot[1] + far * math.sin(b))], corners)
        if ring:
            page.shape([ring], tint, z=z)


def rush(page, corners, tint, luck, many=34):
    """Lines that rush past, thick in their middle and sharp at their ends, cut to their panel."""
    left, right = min(x for x, _ in corners), max(x for x, _ in corners)
    top, foot = min(y for _, y in corners), max(y for _, y in corners)
    for _ in range(many):
        y, long, half = luck.uniform(top, foot), luck.uniform(0.25, 0.9) * (right - left), luck.uniform(0.7, 4.5)
        x = luck.uniform(left - long * 0.3, right - long * 0.7)
        ring = inside(one_way([(x, y), (x + long * 0.35, y - half), (x + long, y), (x + long * 0.35, y + half)]), corners)
        if ring:
            page.shape([ring], tint, z=0.55)


def dots(page, corners, tint, spot, reach, between=11):
    """Dots that grow, cut to a panel. spot: where on the page they grow away from. reach: from the smallest to the largest, in units. between: how far apart they are."""
    left, right = min(x for x, _ in corners), max(x for x, _ in corners)
    top, foot = min(y for _, y in corners), max(y for _, y in corners)
    wide, tall = right - left, foot - top
    told = dict(tint=tint, spot=[round((spot[0] - left) / wide, 4), round((spot[1] - top) / tall, 4)], reach=[round(one / wide, 4) for one in reach], units=round(wide, 3), between=between)
    page.picture(Art("looks.comic._ink:fading", "", told), left, top, wide, tall, z=0.6, cut=corners)


def star(x, y, across, down, points, luck, deep):
    """A burst for something loud."""
    out = []
    for i in range(2 * points):
        a = math.pi * i / points - math.pi / 2
        r = (1.0 + luck.uniform(-0.07, 0.12)) if i % 2 == 0 else deep + luck.uniform(-0.04, 0.04)
        out.append((x + across / 2 * r * math.cos(a), y + down / 2 * r * math.sin(a)))
    return out


def whole(text):
    """How wide a line of loud letters is, for a size of 1."""
    return letters.line(text.upper(), "black", -0.015)[1] or 1e-6


def shout(page, text, x, y, size, fill, wide=None, turn=0.0, bend=0.0, deep=0.08, z=2.5, grows=0.0):
    """Letters that can be heard: heavy, one behind the other in depth, bent along an arc. x, y: the middle of the line they stand on. wide: how wide they may get at most. bend: how
    far their middle rises over their ends, in sizes. grows: how much larger the last letter is than the first."""
    if any(not one.face and not one.text.isspace() for one in letters.line(text.upper(), "black", -0.015)[0]):
        return plated(page, text.upper(), x, y, min(size, wide / whole(text)) if wide else size, fill, z)
    letters_, _ = outlines(text.upper(), "black", 1.0, -0.015)
    if not letters_:
        return 0
    ends = [(min(px for ring in rings for px, _ in ring), max(px for ring in rings for px, _ in ring)) for rings in letters_]
    grow = [1 + grows * (i / max(len(letters_) - 1, 1) - 0.5) for i in range(len(letters_))]
    at, middles = 0.0, []
    for i, (left, right) in enumerate(ends):  # each letter follows the one before it as closely as it did when both were of one size
        at += (left - ends[i - 1][1]) * (grow[i] + grow[i - 1]) / 2 if i else 0
        middles.append(at + (right - left) * grow[i] / 2)
        at += (right - left) * grow[i]
    size = min(size, wide / at) if wide else size
    placed = []
    for rings, (left, right), much, middle in zip(letters_, ends, grow, middles):
        share = middle / at - 0.5
        rise, lean = bend * (1 - 4 * share * share), math.degrees(math.atan(-8 * bend * share / at))
        near = moved([[(px - (left + right) / 2, py) for px, py in ring] for ring in rings], 0, 0, -lean, much)
        placed.append([[((px + share * at) * size, (py - rise) * size) for px, py in ring] for ring in near])
    placed = [moved(rings, x, y, turn) for rings in placed]
    away = (deep * size, deep * size)
    for rings in placed:  # its depth, down and to the right, as one dark mass
        sides = []
        for ring in rings:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                sides.append(one_way([a, b, (b[0] + away[0], b[1] + away[1]), (a[0] + away[0], a[1] + away[1])]))
        page.shape(sides, "black", z=z)
        for ring in rings:
            page.line([(px + away[0], py + away[1]) for px, py in ring], 0.07 * size, "black", closed=True, z=z)
    for rings in placed:
        for ring in rings:
            page.line(ring, 0.11 * size, "black", closed=True, z=z + 0.02)
    for rings in placed:
        page.shape(rings, fill, z=z + 0.04)
    return size


def stacked(name, wide, most):
    """A name that's to be heard, on as few lines as let it be loud: those lines, and how large they are. No more than three, each about as long as the others as far as its words
    allow. most: how large it gets on a single one."""
    words, best = name.split() or [name], None
    for many, share in zip(range(1, len(words) + 1), (1.0, 0.68, 0.52)):
        ways = ([0, *ends, len(words)] for ends in itertools.combinations(range(1, len(words)), many - 1))
        lines = min(([" ".join(words[a:b]) for a, b in zip(ends, ends[1:])] for ends in ways), key=lambda lines: max(map(whole, lines)))
        size = min(share * most, wide / max(map(whole, lines)))
        if not best or size > 1.1 * best[1]:
            best = lines, size
    return best


def plated(page, text, x, y, size, fill, z):
    """Loud letters that no face here has. They come from elsewhere and can't be bent, so they stand on a dark plate as they are."""
    long = whole(text) * size
    page.shape([[(x - long / 2 - 0.30 * size, y - 0.98 * size), (x + long / 2 + 0.34 * size, y - 1.02 * size), (x + long / 2 + 0.28 * size, y + 0.32 * size), (x - long / 2 - 0.34 * size, y + 0.28 * size)]],
               "black", z=z)
    flat(page, x - long / 2 - 0.26 * size, y - 0.94 * size, long + 0.52 * size, 1.20 * size, page.colour("black"), z=z + 0.01)
    page.words(text, x, y, "name", fill, size=size, align="middle", z=z + 0.04)
    return size


def boxed(page, text, wide, style="body", size=None, most=None):
    """How words come out in a box no wider than that: its lines, how large they are and how far apart, and how wide and how tall the box is."""
    lines, size, step = Words(text, style, size=size, most=most, even=True).lines(page, wide - 36)
    return lines, size, step, max(letters.width(line, "hand", size) for line in lines) + 38, len(lines) * step + 24


def caption(page, text, x, y, wide, style="body", tint="caption", size=None, align="left", most=None):
    """Words in a box of their own, not quite straight, with its upper corner at (x, y)."""
    lines, size, step, across, tall = boxed(page, text, wide, style, size, most)
    left, luck = x if align == "left" else x - across, chance(text)
    ring = [(a + luck.uniform(-2.2, 2.2), b + luck.uniform(-2.2, 2.2)) for a, b in ((left, y), (left + across, y), (left + across, y + tall), (left, y + tall))]
    page.shape([[(a + 6, b + 7) for a, b in ring]], "black", z=3.0)
    page.ground(left + 5, y + 5, across - 10, tall - 10, dict(sweep=[(0.0, page.colour(tint)), (1.0, page.colour(tint))], lights=[]), z=3.005)
    page.shape([ring], tint, z=3.01)
    page.line(ring, 4, "black", closed=True, z=3.02)
    for i, line in enumerate(lines):
        page.words(line, left + 18, y + 10 + step * (i + 0.76), style, "black", size=size, z=3.03)


def inked(page, model, x, y, unit, around, up, feel=0.0, clip="", at=0.0, z=1.5, cut=None, line=1.0, way="inked", box=None, back=None, **told):
    """A model in ink with the middle of its floor at (x, y), a metre unit units long. feel: how near the camera stands. box: a piece of it, in metres, in place of all of it. back:
    the colour behind it, some of which its dark edges catch."""
    far = standing(model.reach, feel) if feel else 0.0
    left, foot, right, top = box or fills(model.outline_of(clip), around, up, far)
    room = 9 / unit
    shown = left - room, foot - room, right + room, top + room
    wide, tall = (shown[2] - shown[0]) * unit, (shown[3] - shown[1]) * unit
    given = dict(told, around=around, up=up, frame=[round(v, 6) for v in shown], far=round(far, 6), units=round(wide, 3))
    if way != "shadow":  # what's small is drawn with a finer pen
        given["line"] = round(line * min(1.2, max(0.5, (min(wide, 1.6 * tall) / 620) ** 0.6)), 3)
    if way != "wired":
        given.update(clip=clip, at=round(at, 4))
    if way == "inked" and back:
        given["rim"] = between(back, "#ffffff", 0.5)
    page.picture(Art(f"looks.comic._ink:{way}", model.file, given), x + shown[0] * unit, y - shown[3] * unit, wide, tall, z=z, cut=cut,
                 says=f"{model.name}, inked and printed as in a comic" + (f", in the middle of {clip}" if clip else ""))


def silhouette(model, around, up, feel, x, y, unit):
    """The corners of a rope drawn tight round a model that stands on the page with the middle of its floor at (x, y), a metre unit units long."""
    return [(x + a * unit, y - b * unit) for a, b in outer(landed(model.outline, around, up, standing(model.reach, feel) if feel else 0.0))]


def apart_from(ring, box):
    """How far a box (left, top, right, foot) is from what a rope goes round, or less than 0 for how deep it lies in it."""
    left, top, right, foot = box
    ring, best = one_way(ring), -9e9
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):  # the rope runs the same way round all along, so one side of each stretch is outside
        long = math.hypot(bx - ax, by - ay) or 1
        best = max(best, min(((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / long for x in (left, right) for y in (top, foot)))
    return best


def corner(page, text, corners, ring):
    """The first corner of a panel where a caption doesn't cover the model, or the one where it covers least, how far it stays from it there, and how wide it may get."""
    wide = min(400, min(corners[1][0], corners[2][0]) - max(corners[0][0], corners[3][0]) - 30)
    *_, across, tall = boxed(page, text, wide)
    a, b, c, e = corners
    spots = [(max(x, min(a[0], e[0]) + 16), y) for x, y in ((a[0] + 16, a[1] + 16), (b[0] - 16 - across, b[1] + 16), (c[0] - 16 - across, c[1] - 16 - tall), (e[0] + 16, e[1] - 16 - tall))]
    free = [apart_from(ring, (x, y, x + across, y + tall)) for x, y in spots]
    best = next((i for i, much in enumerate(free) if much > 6), free.index(max(free)))
    return spots[best], free[best], wide


def pool(page, outline, around, up, feel, reach, x, y, unit, luck, z=1.2, cut=None):
    """The dark that something stands in: straight under it, however it's seen, with strokes that run out at its ends. outline: its outermost points. x, y: where the middle of its floor
    is on the page."""
    ring = outer(landed([(a, b, 0.0) for a, b, _ in outline], around, up, standing(reach, feel) if feel else 0.0))
    left, right = min(p[0] for p in ring), max(p[0] for p in ring)
    low, high = min(p[1] for p in ring), max(p[1] for p in ring)
    middle, heart, wide, tall = (left + right) / 2, (low + high) / 2, max(right - left, 1e-9), max(high - low, 0.035 * (right - left), 1e-9)
    grow = min(1.0, 0.16 * wide / tall)  # seen from high up it would be a lake
    out = []
    for i in range(56):  # where a line from its middle leaves it
        a, b = math.cos(2 * math.pi * i / 56) * wide, math.sin(2 * math.pi * i / 56) * tall
        far = min((((px - middle) * (qy - py) - (py - heart) * (qx - px)) / side for (px, py), (qx, qy) in zip(ring, ring[1:] + ring[:1]) if (side := a * (qy - py) - b * (qx - px)) and
                   ((px - middle) * (qy - py) - (py - heart) * (qx - px)) / side > 0), default=0.5)
        far = max(min(far, 0.75), 0.5 * (abs(b) > 0.6 * tall))
        runs = 1 + (0.18 * luck.random() if abs(b) < 0.55 * tall and i % 2 else 0)
        out.append((x + (middle + a * far * runs) * unit, y - (heart + b * far * grow) * unit))
    ring = inside(one_way(out), cut) if cut else out
    if ring:
        page.shape([ring], "black", z=z)


# --- the splash --------------------------------------------------------------------------------------------------------------------------


@figure("cover", "", "a splash panel with the name lettered over it, or one against the other where there are several", look="comic", edge=True, first=faced, flat=True)
def cover(ask, models):
    if len(models) == 1 and not models[0].flat:
        return Stack(Splash(ask, models[0]), strip(Touched(ask, models[0]))) if InHand.there(ask, models) else Splash(ask, models[0])
    return Versus(ask, models)


class Touched(Box):
    """A panel whose model comes out of the page, for whoever has it in a browser."""

    def __init__(self, ask, model):
        self.model, self.box = model, InHand(ask, model, 96, 6)

    def tall(self, page, wide):
        return self.box.tall(page, wide)

    def put(self, page, x, y, wide):
        tall, back = self.tall(page, wide), inks(self.model)[2]
        corners = [(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)]
        flat(page, x, y, wide, tall, back, z=-5)
        rays(page, corners, (x + wide / 2, y + 0.55 * tall), between(back, "#fff6d8", 0.42), 36, z=-4.5)
        frame(page, corners, 0.9)
        caption(page, "It comes out of the page! Take hold of it and turn it.", x + 20, y + 20, 0.8 * wide)
        self.box.put(page, x, y, wide)


opens("comic")


@figure("pairs", "", "for several things in the same versions: both on a seesaw, where the heavier one sinks, and what became of it", look="comic", edge=True, first=faced,
        needs=lambda ask, models: in_versions(ask, models) or ("" if "pairs" in ask.parts else "the first panels show them"))
def pairs(ask, models):
    return Versus(ask, models)


class Mate:
    """Something everybody knows the size of, to stand beside a model at one scale with it, and who can't believe it."""

    def __init__(self, model):
        tallest = max(model.size[2], 0.5 * max(model.size))
        self.name = "person" if tallest > 0.55 else min(KNOWN, key=lambda name: abs(math.log(KNOWN[name][0] / tallest)))
        self.high, self.says = KNOWN[self.name]
        self.rings, across = outline(self.name)
        self.wide = across * self.high

    def put(self, page, x, y, unit, z=1.5):
        """With its left end at x, on the floor at y."""
        rings = [[(x + a * self.high * unit, y - b * self.high * unit) for a, b in ring] for ring in self.rings]
        page.line(rings[0], 7, "balloon", closed=True, z=z)  # so that it can be told from what's dark behind it
        page.shape(rings, "black", z=z + 0.01)
        size = min(92, max(46, 0.42 * self.high * unit))
        shout(page, "!", x + self.wide * unit / 2 + 6, y - self.high * unit - 0.24 * size, size, "#fff04a", turn=8, z=2.4)


class Splash(Box):
    """The model over everything, with its name behind it. Whoever stands beside it shows how big it is, where both fit."""

    def __init__(self, ask, model):
        self.ask, self.model, self.mate = ask, model, Mate(model)
        self.around, self.up = ask.view or HERO
        self.feel = 4.2
        self.box = fills(model.outline, self.around, self.up, standing(model.reach, self.feel))

    def beside(self):
        """Whether somebody stands beside it. Who'd be much taller than the model would be all that anybody sees."""
        return self.mate.high < 1.25 * self.box.tall

    def plan(self, wide):
        """How tall the letters are, how large the model gets, how tall the panel is, and how much of its width goes to whoever stands beside the model."""
        inner = wide - 2 * EDGE
        size = min(inner * 0.80 / whole(self.ask.title) / 1.05, inner * 0.30)
        across, tall = self.box.wide, self.box.tall
        aside = self.mate.wide * 1.35 if self.beside() else 0.0
        unit = min(inner * 0.88 / (across + aside), inner * (0.80 if wide > 1000 else 1.0) / tall)
        lies = min(0.26 * size, 0.10 * tall * unit)
        return inner, size, unit, 46 + size * 0.86 - lies + tall * unit + 78, aside * unit

    def tall(self, page, wide):
        return EDGE + self.plan(wide)[3]

    def put(self, page, x, y, wide):
        inner, size, unit, tall, aside = self.plan(wide)
        ask, model = self.ask, self.model
        a, b = x + EDGE, y + EDGE
        corners = [(a, b), (a + inner, b), (a + inner, b + tall), (a, b + tall)]
        back, across = inks(model)[0], self.box.wide * unit
        left = a + (inner - across - aside) / 2 + aside  # where the model begins
        middle, floor = left - self.box[0] * unit, b + tall - 74 + min(self.box[1], 0) * unit
        heart = left + across / 2, floor - (self.box[1] + self.box[3]) / 2 * unit
        panel(page, corners, back)
        rays(page, corners, heart, between(back, "#fff6d8", 0.42), 30, 0.05)
        dots(page, corners, deeper(back, 0.17), heart, (inner * 0.24, inner * 0.72))
        page.shape([inside([(a, floor - 10), (a + inner, floor - 34), (a + inner, b + tall), (a, b + tall)], corners)], deeper(back, 0.22), z=0.7)
        frame(page, corners, 1.4)  # the model stands in front of it
        pool(page, model.outline, self.around, self.up, self.feel, model.reach, middle, floor, unit, chance(model.name), cut=corners)
        inked(page, model, middle, floor, unit, self.around, self.up, self.feel, z=1.6, line=1.1, back=back)
        light = max(INKS, key=lambda ink: min(apart(ink, back), 0.3) + 0.6 * lch(ink)[0] - 0.5 * min(0.2, abs(lch(ink)[0] - 0.85)))
        shout(page, ask.title, a + inner / 2, b + 40 + size * 0.74, size, light, inner * 0.88, turn=-3.2, bend=0.05, z=1.45)
        words, down, high = model.words or ask.words, b + tall - 26, 0
        if aside:
            self.mate.put(page, left - aside, floor + 26, unit, z=1.8)
        if words:
            room = min(inner * 0.40, 540) if wide > 1000 else inner * 0.86
            *_, high = boxed(page, f"“{words}”", room, size=30)
            over = floor - self.mate.high * unit - 150 - high  # whoever stands there asked for it, where there's room over their head
            says = bool(aside) and over > b + 40 + size
            caption(page, f"“{words}”", a - 18, over if says else down - high, room, "body", "balloon" if says else "caption", size=30)
        if model.credit:
            room = 420 if wide > 1000 else inner * 0.5
            caption(page, model.credit, a + inner + 14, (down + 12 if wide > 1000 or not words else b + tall - 40 - high) - boxed(page, model.credit, room, "note")[4], room, "note", "balloon", align="right")
        if wide > 1000:
            ring, over = silhouette(model, self.around, self.up, self.feel, middle, floor, unit), whole(ask.title) * min(size, inner * 0.88) / 2 + 30
            title = a + inner / 2 - over, b, a + inner / 2 + over, b + 40 + size * 0.95
            spots = [(side, b + 130 + 40 * i) for i in range(int(0.55 * tall / 40)) for side in (a + inner - 128, *([] if aside else [a + 128]))]
            clear = lambda x, y, r: min(apart_from(ring, (x - r, y - 0.86 * r, x + r, y + 0.86 * r)), max(title[0] - x - r, x - r - title[2], y - 0.86 * r - title[3]))
            said, which = reaches(model)
            for long in 250, 190:
                spot = max(spots, key=lambda at: min(clear(*at, 0.44 * long), 60))
                if clear(*spot, 0.44 * long) > 0:
                    loud(page, said, f"{which}!", *spot, long)
                    break
            else:
                caption(page, f"{said} {which}!", a + inner - 18, b + 40 + size * 1.04, 420, "lead", align="right")
        page.area("cover", x, y, wide, self.tall(page, wide))


def loud(page, big, small, x, y, across, z=2.6):
    """A number in a burst."""
    page.shape([star(x + 8, y + 9, across, across * 0.86, 15, chance(big), 0.80)], "black", z=z)
    page.shape([star(x, y, across, across * 0.86, 15, chance(big), 0.80)], "#ffffff", z=z + 0.01)
    page.line(star(x, y, across, across * 0.86, 15, chance(big), 0.80), 5, "black", closed=True, z=z + 0.02)
    size = min(56, across * 0.62 / max(letters.width(big, "black", 1, -0.02), 1e-6))
    page.ground(x - across * 0.3, y - 40, across * 0.6, 80, dict(sweep=[(0.0, "#ffffff"), (1.0, "#ffffff")], lights=[]), z=z + 0.015)
    page.words(big, x, y + size * 0.18, "number", "type", size=size, align="middle", z=z + 0.04)
    page.words(small, x, y + size * 0.18 + 0.128 * across, "body", "black", size=0.108 * across, align="middle", z=z + 0.04)


class Versus(Box):
    """Several side by side in slanted panels, each on a colour of its own. Two stand against each other, and so do two versions of one thing, under the name they share."""

    def __init__(self, ask, models):
        self.ask, self.models, self.became = ask, models, became(models)

    def rows(self, wide):
        return arranged(self.ask, self.models, wide < 1000)

    def sinks(self, thing, unit):
        """How far the last version of a thing sinks on the seesaw, or rises where that's less than 0, and as far as the first does the other way: so much for each doubling."""
        first, last = (max(self.became[thing][0][k]["amount"] or 0, 1) for k in (2, 3)) if self.became.get(thing) else (1, 1)
        return max(-3.4, min(3.4, math.log2(last / first))) * unit

    def high(self, wide, row):
        many = sum(len(some) for _, some in row)
        return (wide - 2 * EDGE) * {1: 0.62, 2: 0.70, 3: 0.60}.get(many, 0.62 if self.became else 0.50)

    def name(self, wide):
        """How large the name over all of them is."""
        return min(0.138 * wide, 0.94 * (wide - 2 * EDGE) / whole(self.ask.title))

    def head(self, wide):
        return 1.09 * self.name(wide) + (56 if self.ask.words else 0)

    def tall(self, page, wide):
        return EDGE + self.head(wide) + sum(self.high(wide, row) + GUTTER for row in self.rows(wide)) - GUTTER

    def put(self, page, x, y, wide):
        inner, down, used = wide - 2 * EDGE, y + EDGE + self.head(wide), []
        shout(page, self.ask.title, x + wide / 2, y + EDGE + 0.79 * self.name(wide), self.name(wide), "type", turn=-1.6, bend=0.03, z=2.2)
        if self.ask.words:
            page.words(Words(f"“{self.ask.words}”", "lead", most=1, size=34).lines(page, inner)[0][0], x + wide / 2, y + EDGE + self.head(wide) - 24, "lead", "black", size=34, align="middle", z=2.2)
        for row in self.rows(wide):
            many, tall, at = sum(len(some) for _, some in row), self.high(wide, row), 0
            each, slant = (inner - GUTTER * (many - 1)) / many, 0.17 * inner / max(many, 2)
            for thing, some in row:
                left, top = x + EDGE + at * (each + GUTTER), 0.62 * slant  # and how far its panels lean to the right where its name stands
                begins, ends = left + top * (at > 0), left + (each + GUTTER) * len(some) - GUTTER + top * (at + len(some) < many)
                plank = len(some) == 2 and thing in self.became
                sinks = self.sinks(thing, 0.014 * tall) if plank else 0
                for k, (model, name) in enumerate(some):
                    a, b = x + EDGE + at * (each + GUTTER), x + EDGE + at * (each + GUTTER) + each
                    lean, end = slant * (at > 0), slant * (at < many - 1)
                    back = next((ink for ink in inks(model) if ink not in used[-3:]), INKS[0])
                    used.append(back)
                    self.one(page, model, [(a + lean, down), (b + end, down), (b - end, down + tall), (a - lean, down + tall)], back, each, tall, at, name, None if thing else stacked(name, 0.75 * each, 0.13 * tall),
                             (0.20 * tall, sinks * (1 if k else -1)) if plank else None)
                    at += 1
                across = (each + GUTTER) * len(some) - GUTTER
                if plank:
                    self.result(page, thing, left - slant * (at - 2 > 0) * 0.2, left + across + slant * (at < many) * 0.2, down, tall, sinks, across)
                if thing:
                    shout(page, thing, (begins + ends) / 2, down + 0.19 * tall, 0.17 * tall, "#ffffff", 0.86 * (ends - begins), turn=-1.5, z=2.1)
                if len(some) == 2 and (thing or many == len(self.models)) and not any(model.flat for model, _ in some):
                    self.against(page, left + across / 2, down + tall * (0.52 if thing else 0.60), 0.21 * across if many == 2 else 0.24 * across)
            down += tall + GUTTER
        page.area("cover", x, y, wide, self.tall(page, wide))

    def result(self, page, thing, left, right, down, tall, sinks, across):
        """The seesaw that both stand on, and on a strip under it what became of it."""
        middle, floor, half = (left + right) / 2, down + 0.80 * tall, 0.40 * across
        page.shape([[(middle, floor + 4), (middle - 34, floor + 60), (middle + 34, floor + 60)]], "black", z=1.45)
        ends = (middle - half, floor - sinks * 1.18), (middle + half, floor + sinks * 1.18)
        page.line(ends, 24, "black", z=1.46)
        page.line(ends, 12, "#f0a53a", z=1.47)
        said, *others = self.became[thing]
        strip_, high = [(left + 16, down + 0.865 * tall), (right - 16, down + 0.865 * tall), (right - 16, down + 0.985 * tall), (left + 16, down + 0.985 * tall)], 0.12 * tall
        page.shape([strip_], "black", z=2.0)
        flat(page, left + 22, down + 0.87 * tall, right - left - 44, high - 0.01 * tall, page.colour("black"), z=2.01)
        shout(page, f"{said.sentence}!" if said.lighter is not None else f"just as many {said.what}!", middle, down + 0.925 * tall + 0.012 * tall, 0.052 * tall, GRADES[0] if said.lighter else GRADES[3], 0.88 * across, z=2.1)
        rest = [one.sentence for one in others[:3] if one.lighter is not None]
        for many in range(len(rest), 0, -1):  # as many of them as there's room for from end to end
            line = Words(". ".join(rest[:many]), "note", most=1, size=21).lines(page, 0.90 * across)[0][0]
            if many == 1 or not line.endswith("…"):
                page.words(line, middle, down + 0.972 * tall, "note", "#ffffff", size=21, align="middle", z=2.1)
                break

    @staticmethod
    def against(page, x, y, wide):
        for tint, off in ("black", 9), ("#fff4c4", 0):
            page.shape([star(x + off, y + off, wide, 0.9 * wide, 13, chance("versus"), 0.70)], tint, z=2.3)
        page.line(star(x, y, wide, 0.9 * wide, 13, chance("versus"), 0.70), 6, "black", closed=True, z=2.31)
        shout(page, "VS", x - 4, y + 0.15 * wide, 0.44 * wide, "type", turn=-7, z=2.4)

    def one(self, page, model, corners, back, wide, tall, k, name, loud=None, stands=None):
        """loud: the lines of its name over it and how large they are, or None where it says in a corner which version it is. stands: how far over the foot of the panel it stands on
        something, and how far it has sunk there."""
        around, up = seen(self.ask, model)
        a, b, c, e = corners
        across = lambda share: ((a[0] + b[0]) * (1 - share) + (e[0] + c[0]) * share) / 2  # the middle of a panel that leans, so far down it
        top, middle = a[1], across(0.75)
        panel(page, corners, back)
        frame(page, corners, 1.4)
        if loud:
            lines, size = loud
            for i, line in enumerate(lines):
                down = top + 0.04 * tall + (0.98 + 1.06 * i) * size
                shout(page, line, across((down - top) / tall - 0.05), down, size, "#ffffff", turn=-2.5, z=2.1)
            if model.credit:
                caption(page, model.credit, across(0.25) - wide * 0.36, down + 0.42 * size, wide * 0.74, "note", "balloon", size=21, most=2)
        else:
            *_, long, high = boxed(page, name, 0.8 * wide)
            caption(page, name, across(0.30 if stands else 0.93) - long / 2, top + (0.255 * tall if stands else tall - 14 - high), 0.8 * wide)
        if model.flat:
            dots(page, corners, deeper(back, 0.17), (middle, top + 0.6 * tall), (wide * 0.30, wide * 0.95))
            mounted(page, model, across(0.6) - wide * 0.38, top + 0.29 * tall, wide * 0.76, 0.65 * tall, line="black", thick=5, z=1.6)
            return
        box = fills(model.outline, around, up, standing(model.reach, 4.6))
        unit = box.fit(wide * (0.80 if stands else 0.86), tall * (0.43 if stands else 0.60))
        foot = top + tall - (stands[0] + 12 - stands[1] if stands else 0.075 * tall if loud else 0.05 * tall + 56) + min(box[1], 0) * unit
        heart = middle, foot - (box[1] + box[3]) / 2 * unit
        rays(page, corners, heart, between(back, "#fff6d8", 0.42), 22, 0.1 * k)
        dots(page, corners, deeper(back, 0.17), heart, (wide * 0.30, wide * 0.95))
        if not stands:
            pool(page, model.outline, around, up, 4.6, model.reach, middle - (box[0] + box[2]) / 2 * unit, foot, unit, chance(model.name), cut=corners)
        inked(page, model, middle - (box[0] + box[2]) / 2 * unit, foot, unit, around, up, 4.6, z=1.6, line=1.1, back=back)


# --- shots from all round ----------------------------------------------------------------------------------------------------------------


@figure("around", "From all round", "shots from other places, each in a slanted panel: close up, from below, from behind and from above", stages=("modelling", "camera"), look="comic", edge=True,
        reads=("looks.comic._ink:face",), needs=few("around"), settings=usual("around"))
def around(ask, models):
    if ask.sides:  # somebody named the sides they want to see
        return plainly("around", ask, models, 96, 90)
    return strip(*[Shots(model, i, len(models) > 1) for i, model in enumerate(models)])


class Shots(Box):
    """Two rows of panels whose sides lean, no two alike."""

    def __init__(self, model, i, several):
        self.model, self.several = model, several
        self.tints = inks(model)[:5]
        self.tints = self.tints[i % 5 :] + self.tints[: i % 5]  # so that no two rows look alike

    def second(self, wide):
        """The second row: which share of the width each of its shots gets, by how wide it is for its height, and how tall that makes the row."""
        shape = [min(1.9, max(0.75, fills(self.model.outline, *view, standing(self.model.reach, 4.6)).shape)) for view in (BEHIND, SIDE, ABOVE)]
        shares = [one / sum(shape) for one in shape]
        return shares, min(0.42 * wide, max(0.24 * wide, 0.86 * wide / sum(shape) / 0.87 + 50))

    def tall(self, page, wide):
        return wide * 0.27 if self.several and wide > 900 else wide * 0.40 + GUTTER + self.second(wide)[1] if wide > 900 else wide * 1.9

    def put(self, page, x, y, wide):
        tints, tall = self.tints, self.tall(page, wide)
        if self.several and wide > 900:  # one row for each of them, with the same shots under each other
            ends, some = [x + wide * share for share in (0, 0.26, 0.50, 0.74, 1)], []
            for i, (shot, k) in enumerate((("face", 1), ("below", 0), ("behind", 3), ("above", 4))):
                a, b = 20 * (-1) ** i * (i > 0), -20 * (-1) ** i * (i < 3)
                left, right = ends[i] + GUTTER / 2 * (i > 0), ends[i + 1] - GUTTER / 2 * (i < 3)
                some.append(([(left + a, y), (right + b, y), (right - b, y + tall), (left - a, y + tall)], shot, tints[k]))
        elif wide > 900:
            shares, _ = self.second(wide)
            high, s = 0.40 * wide, 46
            first, second, third = x + wide * 0.40, x + wide * (1 - shares[2]), x + wide * shares[0]
            top = [
                ([(x, y), (first + s, y), (first - s, y + high), (x, y + high)], "face", tints[1]),
                ([(first + s + GUTTER, y), (x + wide, y), (x + wide, y + high), (first - s + GUTTER, y + high)], "below", tints[0]),
            ]
            low, s, foot = y + high + GUTTER, 0.6 * s, y + tall
            under = [
                ([(x, low), (third - s, low), (third + s, foot), (x, foot)], "behind", tints[3]),
                ([(third - s + GUTTER, low), (second + s, low), (second - s, foot), (third + s + GUTTER, foot)], "side", tints[2]),
                ([(second + s + GUTTER, low), (x + wide, low), (x + wide, foot), (second - s + GUTTER, foot)], "above", tints[4]),
            ]
            some = top + under
        else:
            high = (tall - 2 * GUTTER) / 3
            some = [([(x, y), (x + wide, y), (x + wide, y + high - 16), (x, y + high + 16)], "face", tints[1]),
                    ([(x, y + high + 16 + GUTTER), (x + wide, y + high - 16 + GUTTER), (x + wide, y + 2 * high + GUTTER), (x, y + 2 * high + GUTTER)], "below", tints[0]),
                    ([(x, y + 2 * high + 2 * GUTTER), (x + wide, y + 2 * high + 2 * GUTTER), (x + wide, y + tall), (x, y + tall)], "behind", tints[3])]
        for corners, shot, tint in some:
            getattr(self, shot)(page, corners, tint)
            frame(page, corners)

    def stands(self, page, corners, tint, view, feel, text, share=0.86, low=0.05, line=1.0):
        """The model as large as a panel lets it be, on its floor, with a caption in a corner. Where that would cover it, it makes room for the caption at the top."""
        left, right = max(corners[0][0], corners[3][0]), min(corners[1][0], corners[2][0])
        top, foot = corners[0][1], corners[2][1]
        box = fills(self.model.outline, *view, standing(self.model.reach, feel))
        for over in 0.08 * (foot - top), 72:
            room = (foot - top) * (1 - low) - over
            unit = box.fit((right - left) * share, room)
            x, y = (left + right) / 2 - (box[0] + box[2]) / 2 * unit, foot - (foot - top) * low + box[1] * unit - 0.3 * (room - (box[3] - box[1]) * unit)
            spot, free, wide = corner(page, text, corners, silhouette(self.model, *view, feel, x, y, unit))
            if free > 6:
                break
        inked(page, self.model, x, y, unit, *view, feel, cut=corners, line=line, back=tint)
        caption(page, text, *spot, wide)

    def face(self, page, corners, tint):
        """Close up."""
        model, view, feel = self.model, (-18, 2), 3.4
        low, high = model.told["face"]
        seen = landed([(x, y, z) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], *view, standing(model.reach, feel))
        left, right, top, foot = min(corners[0][0], corners[3][0]), max(corners[1][0], corners[2][0]), corners[0][1], corners[2][1]
        across, over = ([place[k] for place in seen] for k in (0, 1))
        most = max(model.size)
        wide = min(0.75 * most, max(0.24 * most, 1.02 * (max(across) - min(across)), 1.02 * (max(over) - min(over)) * (right - left) / (foot - top)))
        fx, fy, unit = (min(across) + max(across)) / 2, (min(over) + max(over)) / 2, (right - left) / wide
        tall = (foot - top) / unit
        panel(page, corners, tint)
        heart = (left + right) / 2, (top + foot) / 2
        dots(page, corners, deeper(tint, 0.16), heart, (0.1 * (right - left), 0.8 * (right - left)), 13)
        x, y = heart[0] - fx * unit, heart[1] + fy * unit
        inked(page, model, x, y, unit, *view, feel, cut=corners, box=(fx - wide / 2, fy - tall / 2, fx + wide / 2, fy + tall / 2), line=1.5, back=tint)
        caption(page, f"{model.name}, up close!" if self.several else "Up close!", corners[0][0] + 18, corners[0][1] + 18, min(400, corners[1][0] - corners[0][0] - 40))

    def below(self, page, corners, tint):
        """From far down, as something small would see it."""
        panel(page, corners, tint)
        rays(page, corners, (corners[2][0] * 0.45 + corners[3][0] * 0.55, corners[2][1] + 60), between(tint, "#ffffff", 0.35), 44)
        self.stands(page, corners, tint, (34, -16), 3.0, "From down here…", 0.92, 0.03, 1.2)

    def behind(self, page, corners, tint):
        panel(page, corners, tint)
        dots(page, corners, deeper(tint, 0.18), (corners[0][0], corners[2][1]), (0, 1.1 * (corners[1][0] - corners[0][0])))
        self.stands(page, corners, tint, BEHIND, 4.6, "From behind.")

    def side(self, page, corners, tint):
        panel(page, corners, tint)
        rush(page, corners, between(tint, "#ffffff", 0.45), chance(self.model.name, "side"))
        self.stands(page, corners, tint, SIDE, 5.0, "From the side.")

    def above(self, page, corners, tint):
        panel(page, corners, tint)
        middle = (corners[0][0] + corners[1][0]) / 2, (corners[0][1] + corners[2][1]) / 2
        dots(page, corners, deeper(tint, 0.18), middle, (0.05 * (corners[1][0] - corners[0][0]), 0.8 * (corners[1][0] - corners[0][0])))
        self.stands(page, corners, tint, ABOVE, 4.0, "From above.", 0.84, 0.06)


# --- moving ------------------------------------------------------------------------------------------------------------------------------


@figure("moves", "How it moves", "each movement in one large panel at the moment that tells it, with the moments before it as shadows, and its name as its sound", stages=("animation",),
        look="comic", edge=True, reads=("looks.drawing.acting:acting",), needs=few("moves", moving))
def moves(ask, models):
    acts = []
    for model in models:
        clips = [clip for clip in model.clips if clip["moves"] > 0.002]
        wanted = [clip for clip in clips if clip["name"].lower() in ask.clips] or sorted(clips, key=lambda clip: -min(clip["moves"], 0.5))[: 1 if len(models) > 1 else 3]
        acts += [Act(ask, model, clip, i, len(models) > 1) for i, clip in enumerate(wanted, len(acts))]
    going, others = [act for act in acts if act.goes], [act for act in acts if not act.goes]
    return strip(*[Scenes([act]) for act in going], *[Scenes(others[i : i + 2]) for i in range(0, len(others), 2)])


class Act:
    """One movement. A gait comes out of the distance and toward whoever reads. Of anything else there's the moment when it has gone farthest, from the front and as near as what moves
    allows. The moments before are shadows in the colour of the panel."""

    def __init__(self, ask, model, clip, i, several):
        self.model, self.clip, self.i, self.several = model, clip, i, several
        self.goes = clip["closes"] and any(word in clip["name"].lower() for word in GAITS)
        self.around, self.up, self.feel = (-52, 7, 5.0) if self.goes else (-22, 3, 3.6)
        self.told = model.told["acting"][clip["name"]]
        self.box = fills(model.outline_of(clip["name"]), self.around, self.up, standing(model.reach, self.feel))
        self.across, self.high = self.box.wide, self.box.tall
        self.quiet = any(word in clip["name"].lower() for word in QUIET)

    def tall(self, wide, whole):
        """How tall its panel wants to be. whole: how wide the page's strip of panels is."""
        return min(0.44 * wide, max(0.26 * wide, 0.62 * wide * self.high / self.across + 60)) if self.goes else min(0.92 * wide, 0.42 * whole)

    def put(self, page, corners):
        back = inks(self.model)[(1 + self.i) % 4]
        left, right = max(corners[0][0], corners[3][0]), min(corners[1][0], corners[2][0])
        panel(page, corners, back)
        ring = (self.comes if self.goes else self.acts)(page, corners, back, left, right, corners[0][1], corners[2][1])
        frame(page, corners)
        seconds = f"{self.clip['seconds']:.1f}".removesuffix(".0")
        says = (f"{self.model.name}: " if self.several else "") + f"{seconds} second{'s' * (seconds != '1')}, " + ("and round it goes." if self.clip["closes"] else "and that's that.")
        caption(page, says, corners[3][0] + 18, min(corners[2][1], corners[3][1]) - 10 - boxed(page, says, 0.7 * (right - left))[-1], 0.7 * (right - left))
        self.sounds(page, corners, ring, back)

    def comes(self, page, corners, back, left, right, top, foot):
        wide, tall, floor = right - left, foot - top, foot - 34
        unit = self.box.fit(0.60 * wide, 0.88 * tall)
        eye = floor - 0.40 * self.high * unit  # what's half as large stands half as far below it
        page.shape([inside([(left - 60, eye + 8), (right + 60, eye + 8), (right + 60, foot), (left - 60, foot)], corners)], deeper(back, 0.18), z=0.56)
        rays(page, inside([(left - 60, eye + 8), (right + 60, eye + 8), (right + 60, foot), (left - 60, foot)], corners), (left + 0.04 * wide, eye), deeper(back, 0.24), 60, z=0.57)
        dots(page, corners, deeper(back, 0.20), (right, top + 0.6 * tall), (0.3 * wide, 1.0 * wide))
        x = right - 0.02 * wide - self.box[2] * unit
        places = [(0.24, 0.06), (0.38, 0.22), (0.60, 0.42)]  # how large each shadow is beside it, and how far along the way it stands
        moments = spread_over(self.clip["along"], len(places) + 1, self.clip["closes"])
        for k, ((much, along), share) in enumerate(zip(places, moments)):
            at, down = left + along * wide - self.box[0] * unit * much, eye + (floor - eye) * much
            inked(page, self.model, at, down + min(self.box[1], 0) * unit * much, unit * much, self.around, self.up, self.feel, self.clip["name"], share, z=1.1 + 0.02 * k, way="shadow",
                  cut=corners, tint=deeper(back, 0.12 + 0.10 * k))
        down = floor + min(self.box[1], 0) * unit
        pool(page, self.model.outline_of(self.clip["name"]), self.around, self.up, self.feel, self.model.reach, x, down, unit, chance(self.i), z=1.3, cut=corners)
        inked(page, self.model, x, down, unit, self.around, self.up, self.feel, self.clip["name"], moments[-1], z=1.5, cut=corners, back=back)
        return silhouette(self.model, self.around, self.up, self.feel, x, down, unit)

    def acts(self, page, corners, back, left, right, top, foot):
        wide, tall, far = right - left, foot - top, standing(self.model.reach, self.feel)
        low, high = self.told["box"]
        if self.told["whole"]:
            box = self.box
            unit, floor = box.fit(0.88 * wide, 0.80 * tall), foot - 44
            x, y = (left + right) / 2 - (box[0] + box[2]) / 2 * unit, floor + min(box[1], 0) * unit
            page.shape([inside([(left - 60, floor - 12), (right + 60, floor - 26), (right + 60, foot), (left - 60, foot)], corners)], deeper(back, 0.20), z=0.56)
            pool(page, self.model.outline_of(self.clip["name"]), self.around, self.up, self.feel, self.model.reach, x, y, unit, chance(self.i), z=0.9, cut=corners)
            shown = None
        else:  # as near as what moves allows, wherever that is
            seen_ = landed([(a, b, c) for a in (low[0], high[0]) for b in (low[1], high[1]) for c in (low[2], high[2])], self.around, self.up, far)
            across, over = ([place[k] for place in seen_] for k in (0, 1))
            metres = max(2.0 * (max(across) - min(across)), 1.7 * (max(over) - min(over)) * wide / tall, 0.34 * max(self.model.size))
            unit, fx, fy = wide / metres, (min(across) + max(across)) / 2, (min(over) + max(over)) / 2
            x, y = (left + right) / 2 - fx * unit, (top + foot) / 2 + fy * unit
            half = (max(p[0] for p in corners) - min(p[0] for p in corners)) / 2 / unit, tall / 2 / unit
            shown = fx - half[0], fy - half[1], fx + half[0], fy + half[1]
        rays(page, corners, ((left + right) / 2, (top + foot) / 2), between(back, "#fff6d8", 0.42), 40, 0.07 * self.i)
        dots(page, corners, deeper(back, 0.17), ((left + right) / 2, (top + foot) / 2), (0.30 * wide, 0.9 * wide))
        given = dict(around=self.around, up=self.up, feel=self.feel, clip=self.clip["name"], cut=corners, box=shown)
        for k, share in enumerate((0.0, 0.5, 0.78)):
            inked(page, self.model, x, y, unit, at=share * self.told["at"], z=1.1 + 0.02 * k, way="shadow", tint=deeper(back, 0.10 + 0.09 * k), **given)
        inked(page, self.model, x, y, unit, at=self.told["at"], z=1.5, line=1.1, back=back, **given)
        return silhouette(self.model, self.around, self.up, self.feel, x, y, unit)

    def sounds(self, page, corners, ring, back):
        """Its name in the upper corner where it's least in the way."""
        (ax, ay), (bx, _), (cx, cy), (ex, _) = corners
        size = 0.15 * (cy - ay) * (0.8 if self.quiet else 1.0)
        text = self.clip["name"] + ("…" if self.quiet else "!")
        long = min(whole(text) * size, 0.52 * (bx - ax))
        size = long / whole(text)
        spots = [(max(ax, ex) + 34 + long / 2, ay + 34 + 0.76 * size), (min(bx, cx) - 34 - long / 2, ay + 34 + 0.76 * size)]
        x, y = spots[0] if self.goes else max(spots, key=lambda at: apart_from(ring, (at[0] - long / 2, at[1] - size, at[0] + long / 2, at[1])))
        shout(page, text, x, y, size, "#ffffff" if apart(back, "#fff04a") < 0.2 else "#fff04a", turn=-3 if x < (ax + bx) / 2 else 3, z=2.2)


class Scenes(Box):
    """One movement across the page, or two beside each other with a slanted gap between them. On a narrow page they stand under each other."""

    def __init__(self, acts):
        self.acts = acts

    def tall(self, page, wide):
        n = len(self.acts) if wide > 900 else 1
        each = [act.tall((wide - GUTTER * (n - 1)) / n, wide) for act in self.acts]
        return max(each) if n > 1 or len(each) == 1 else sum(each) + GUTTER * (len(each) - 1)

    def put(self, page, x, y, wide):
        if len(self.acts) > 1 and wide <= 900:
            for act in self.acts:
                Scenes([act]).put(page, x, y, wide)
                y += act.tall(wide, wide) + GUTTER
            return
        tall, slant, half = self.tall(page, wide), 34 * (len(self.acts) - 1), GUTTER / 2 * (len(self.acts) - 1)
        middle = x + wide / len(self.acts)
        self.acts[0].put(page, [(x, y), (middle + slant - half, y), (middle - slant - half, y + tall), (x, y + tall)])
        if len(self.acts) > 1:
            self.acts[1].put(page, [(middle + slant + half, y), (x + wide, y), (x + wide, y + tall), (middle - slant + half, y + tall)])


# --- under the skin, and how big ---------------------------------------------------------------------------------------------------------


@figure("layers", "Under the skin", "one half in ink and the other as the triangles it's built from, torn apart by a bolt", stages=("modelling", "retopology"), look="comic", edge=True,
        reads=("looks.comic._ink:face", "looks.comic._ink:weave"), needs=few("layers"))
def layers(ask, models):
    torn = [Torn(ask, model, len(models) > 1) for model in models]
    return strip(*[Side(torn[at : at + 2]) for at in range(0, len(torn), 2)])


class Side(Box):
    """Two panels beside each other, equally tall, where there's room for that and both are narrow enough. Or one under the other."""

    def __init__(self, boxes):
        self.boxes = boxes

    def pairs(self, page, wide):
        return len(self.boxes) == 2 and wide > 900 and all(box.shape < 1.15 for box in self.boxes)

    def tall(self, page, wide):
        if self.pairs(page, wide):
            return max(box.tall(page, (wide - GUTTER) / 2) for box in self.boxes)
        return Stack(*self.boxes, gap=GUTTER).tall(page, wide)

    def put(self, page, x, y, wide):
        if not self.pairs(page, wide):
            return Stack(*self.boxes, gap=GUTTER).put(page, x, y, wide)
        for i, box in enumerate(self.boxes):
            box.put(page, x + i * (wide + GUTTER) / 2, y, (wide - GUTTER) / 2, self.tall(page, wide))


class Torn(Box):
    """One panel. It comes nearer than it fits, so that its triangles can be seen: what's narrow loses its feet to the frame, and of what's made of small ones there's the part that
    somebody looks at first."""

    LEAST, NEAREST = 13, 3.0  # how many units an edge should be long for the most part, and how much nearer than all of it the camera may come for that

    def __init__(self, ask, model, several):
        self.model, self.several = model, several
        self.around, self.up = ask.view or HERO
        self.box = fills(model.outline, self.around, self.up, standing(model.reach, 5.0))
        self.shape = self.box.shape

    def unit(self, wide):
        most = 0.50 if wide > 900 else 0.80
        return max(self.box.fit(0.80 * wide, most * wide), 0.40 * wide / self.box.wide)

    def nearer(self, unit):
        """How much nearer it comes than that."""
        return min(self.NEAREST, max(1.0, self.LEAST / max(self.model.told["weave"] * unit, 1e-6)))

    def tall(self, page, wide):
        return min((self.box[3] - self.box[1]) * self.unit(wide), (0.62 if wide > 900 else 1.0) * wide) + 120

    def put(self, page, x, y, wide, tall=None):
        unit, tall, model = self.unit(wide), tall or self.tall(page, wide), self.model
        middle = x + wide / 2
        zig = [(middle + dx * tall / 560, y + share * tall) for share, dx in ((0, 74), (0.30, -26), (0.27, 34), (0.62, -48), (0.58, 12), (1, -86))]
        left, right = [(x, y)] + zig + [(x, y + tall)], zig[:1] + [(x + wide, y), (x + wide, y + tall)] + zig[:0:-1]
        tints = inks(model)
        at, floor, shown, near = middle - (self.box[0] + self.box[2]) / 2 * unit, y + max(tall - 46 + min(self.box[1], 0) * unit, 74 + self.box[3] * unit), None, self.nearer(unit)
        if near > 1.2:
            unit *= near
            low, high = model.told["face"]
            fx, fy = landed([[(a + b) / 2 for a, b in zip(low, high)]], self.around, self.up, standing(model.reach, 5.0))[0]
            at, floor = middle - fx * unit, y + tall * 0.52 + fy * unit
            floor = max(floor, y + tall - 46 + min(self.box[1], 0) * unit)  # it doesn't come off its floor for that
            shown = (x - at) / unit, (floor - y - tall) / unit, (x + wide - at) / unit, (floor - y) / unit
        page.shape([left], tints[0], z=0.5)
        dots(page, [(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)], deeper(tints[0], 0.17), (middle, y + tall * 0.5), (0.18 * wide, 0.62 * wide))
        page.shape([right], "#141033", z=0.8)
        luck = chance(model.name, "under")
        for _ in range(60):
            page.disc(luck.uniform(middle + 60, x + wide - 14), luck.uniform(y + 12, y + tall - 12), luck.choice((2.4, 3.4, 5)), "#8fe6ff", fade=0.8, z=0.85)
        pool(page, model.outline, self.around, self.up, 5.0, model.reach, at, floor, unit, chance(model.name), z=1.0, cut=[(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)])
        inked(page, model, at, floor, unit, self.around, self.up, 5.0, z=1.5, cut=left, line=1.1, box=shown, back=tints[0])
        inked(page, model, at, floor, unit, self.around, self.up, 5.0, z=1.5, cut=right, line=1.1, way="wired", box=shown)
        page.line(zig, 26, "black", z=1.7)
        page.line(zig, 13, "#fff04a", z=1.72)
        page.line(zig, 5, "#ffffff", z=1.74)
        triangles = next((number["said"] for number in model.numbers if number["name"] == "triangles" and number["state"] == "known"), f"{model.told['triangles']:,}")
        caption(page, f"{model.name}: it looks like this…" if self.several else "It looks like this…", x + 20, y + 20, 460)
        caption(page, f"…and it's {triangles} triangles!", x + wide - 20, y + tall - 72, 560, align="right")
        frame(page, [(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)])


def shown_already(ask, models):
    if "size" in ask.parts:
        return ""
    return "the first panel shows it" if len(models) == 1 and Splash(ask, models[0]).beside() else "these are versions of the same things. --parts size shows how large each is" if versions(models) else ""


@figure("size", "How big it is", "beside a person, or beside something smaller that everybody knows, who can't believe it", stages=("blocking",), look="comic", edge=True,
        needs=few("size", shown_already, most=8))
def size(ask, models):
    if len(models) == 1:
        return strip(Beside(ask, models[0]))
    longest = [max(model.size) for model in models]
    return strip(LineUp(ask, models)) if len(models) < 7 and max(longest) < 16 * min(longest) else plainly("size", ask, models, 96, 90)


class LineUp(Box):
    """All of them at one scale before a wall with their heights on it, as suspects stand."""

    def __init__(self, ask, models):
        self.models = sorted(models, key=lambda model: model.size[2])
        self.mate = Mate(max(models, key=lambda model: model.size[2]))
        self.views = [(seen(ask, model)[0], 3) for model in self.models]
        self.boxes = [fills(model.outline, *view) for model, view in zip(self.models, self.views)]
        self.top = max([self.mate.high, *(box[3] for box in self.boxes)])
        widths = [self.mate.wide, *(box.wide for box in self.boxes)]
        self.apart = 0.10 * sum(widths) / len(widths) + 0.05 * self.top
        self.whole = sum(widths) + self.apart * (len(widths) + 1)

    @staticmethod
    def sides(wide):
        """How much of the wall is left free for the heights on it, on its left and on its right, so that nobody stands before them."""
        return 104, 104 if wide > 900 else 0

    def unit(self, wide):
        return min((wide - sum(self.sides(wide))) / self.whole, 0.42 * wide / self.top)

    def begins(self, wide):
        """How far along the first of them stands."""
        left, right = self.sides(wide)
        return left + (wide - left - right - self.whole * self.unit(wide)) / 2 + self.apart * self.unit(wide)

    def boards(self, page, wide):
        """What each is given to hold, as (the words, how far along it begins and how far under the floor, how wide it may get), and how much room that takes. One that would lie on another hangs lower."""
        unit, out, ends, deep, at = self.unit(wide), [], [], [], self.begins(wide)
        named = [(self.mate.says, self.mate.wide, 230)] + [(f"{model.name}, {model.tall}", box.wide, max((box.wide + self.apart) * unit, 190)) for model, box in zip(self.models, self.boxes)]
        for says, across, room in named:
            *_, long, tall = boxed(page, says, min(room, 420), "note")
            left = min(max(at + across * unit / 2 - long / 2, 10), wide - long - 10)
            row = next((k for k, end in enumerate(ends) if end + 10 < left), len(ends))
            ends[row : row + 1], deep[row : row + 1] = [left + long], [max([tall, *deep[row : row + 1]])]
            out.append((says, left, row, min(room, 420)))
            at += (across + self.apart) * unit
        return [(says, left, 38 + sum(deep[:row]) + 12 * row, room) for says, left, row, room in out], max(148, 38 + sum(deep) + 12 * len(deep) + 14)

    def tall(self, page, wide):
        return self.top * self.unit(wide) + 128 + self.boards(page, wide)[1]

    def put(self, page, x, y, wide):
        unit, tall = self.unit(wide), self.tall(page, wide)
        boards, under = self.boards(page, wide)
        floor, corners = y + tall - under, [(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)]
        panel(page, corners, "#c9d6df")
        step = nice(max(self.top / 7, 44 / unit))  # with room for a word from line to line
        for k in range(int((floor - y) / unit / step) + 1):
            up = floor - k * step * unit
            if k % 2:
                page.shape([[(x, up), (x + wide, up), (x + wide, max(y, up - step * unit)), (x, max(y, up - step * unit))]], "#dde7ed", z=0.52)
            page.line([(x, up), (x + wide, up)], 3 if k % 2 else 5, "#7d909e", z=0.54)
            if k and up > y + 40:
                for at, align in ((x + 14, "left"), (x + wide - 14, "right"))[: 2 if self.sides(wide)[1] else 1]:
                    page.words(distance(k * step, self.models[0].imperial), at, up - 8, "note", "#4a5b68", align=align, z=0.6)
        page.shape([[(x, floor), (x + wide, floor), (x + wide, y + tall), (x, y + tall)]], "#8396a3", z=0.56)
        at = x + self.begins(wide)
        self.mate.put(page, at, floor + 12, unit)
        at += (self.mate.wide + self.apart) * unit
        for model, view, box in zip(self.models, self.views, self.boxes):
            across = (box[2] - box[0]) * unit
            pool(page, model.outline, *view, 0.0, model.reach, at - box[0] * unit, floor + 12, unit, chance(model.name), z=1.1)
            inked(page, model, at - box[0] * unit, floor + 12, unit, *view, z=1.6, line=1.1, back="#c9d6df")
            at += across + self.apart * unit
        for says, along, down, room in boards:
            caption(page, says, x + along, floor + down, room, "note", "balloon")
        frame(page, corners)


class Beside(Box):
    def __init__(self, ask, model):
        self.model, self.around, self.mate = model, (ask.view or HERO)[0], Mate(model)
        self.box = fills(model.outline, self.around, 4)
        self.apart = 0.22 * max(model.size[2], 0.5 * max(model.size), self.mate.high)
        self.whole = self.mate.wide + self.apart + self.box[2] - self.box[0]

    def unit(self, wide):
        return min(wide * 0.84 / self.whole, wide * (0.40 if wide > 900 else 0.7) / max(self.mate.high, self.box[3]))

    def tall(self, page, wide):
        return max(self.mate.high, self.box[3]) * self.unit(wide) + 150

    def put(self, page, x, y, wide):
        unit, tall, model = self.unit(wide), self.tall(page, wide), self.model
        corners = [(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)]
        back, floor, left = inks(model)[1], y + tall - 44, x + (wide - self.whole * unit) / 2
        panel(page, corners, back)
        rays(page, corners, (left + self.whole * unit * 0.66, floor), between(back, "#fff6d8", 0.42), 40)
        dots(page, corners, deeper(back, 0.17), (x + wide * 0.6, floor), (0.2 * wide, 0.75 * wide))
        page.shape([inside([(x, floor - 8), (x + wide, floor - 8), (x + wide, y + tall), (x, y + tall)], corners)], deeper(back, 0.22), z=0.7)
        self.mate.put(page, left, floor, unit)
        at = left + (self.mate.wide + self.apart) * unit
        ends = at + (self.box[2] - self.box[0]) * unit
        pool(page, model.outline, self.around, 4, 0.0, model.reach, at - self.box[0] * unit, floor, unit, chance(model.name), z=1.1)
        inked(page, model, at - self.box[0] * unit, floor, unit, self.around, 4, z=1.6, line=1.1, back=back)
        caption(page, f"{self.mate.says}.", x + 20, y + tall - 66, 420)
        page.line([(ends + 22, floor), (ends + 22, floor - model.size[2] * unit)], 4, "black", z=2)
        for end in (floor, floor - model.size[2] * unit):
            page.line([(ends + 12, end), (ends + 32, end)], 4, "black", z=2)
        caption(page, f"{model.tall}!", x + wide - 20, y + 20, 420, "lead", align="right")
        frame(page, corners)


# --- the back page -----------------------------------------------------------------------------------------------------------------------


FIRST = "triangles", "draws", "memory", "bones", "materials", "size", "clips", "file"  # what most people ask about first


@figure("numbers", "The back page", "the numbers that matter as the small ads at the back of a comic, or for two models as the tale of the tape, and the others in small print", look="comic",
        edge=True)
def numbers(ask, models):
    if len(models) == 2:
        return strip(Tale(ask, models), under=40)
    if len(models) > 2:
        return plainly("numbers", ask, models, 96, 90, 60, sheet=("#ffe27a", "#d8321f", 7))
    known = [number for number in models[0].numbers if number["state"] == "known"]
    judged = sorted((number for number in known if number["load"] is not None or number["wrong"]), key=lambda number: (not number["wrong"], FIRST.index(number["name"]) if number["name"] in FIRST else 99))
    shown = sorted(judged[:8], key=lambda number: FIRST.index(number["name"]) if number["name"] in FIRST else 99)
    others = [(number["title"], number["said"]) for number in known if number not in shown]
    return strip(shown and Ads(shown, ask.judged), others and Print(others), under=40)


class Ads(Box):
    """A page of small ads, no two in one style."""

    ROWS = {1: (1,), 2: (2,), 3: (3,), 4: (2, 2), 5: (2, 3), 6: (3, 3), 7: (3, 4), 8: (4, 4)}
    SHARES = {1: ((1,),), 2: ((0.56, 0.44), (0.42, 0.58)), 3: ((0.40, 0.31, 0.29), (0.29, 0.31, 0.40)), 4: ((0.28, 0.22, 0.27, 0.23), (0.23, 0.27, 0.22, 0.28))}

    def __init__(self, numbers, judged):
        self.numbers, self.judged = numbers, judged

    def rows(self, wide):
        return self.ROWS[len(self.numbers)] if wide > 900 else (1,) * len(self.numbers)

    def tall(self, page, wide):
        return 128 + len(self.rows(wide)) * (HIGH + GUTTER) - GUTTER

    def put(self, page, x, y, wide):
        shout(page, "Read this!", x + min(wide * 0.5, 330), y + 88, 92, "type", wide * 0.8, turn=-2, z=2.2)
        if self.judged and wide > 900:
            page.words(Words(self.judged, "note", most=1).lines(page, wide - 660)[0][0], x + wide, y + 92, "note", "black", align="right")
        down, left = y + 128, list(self.numbers)
        for r, many in enumerate(self.rows(wide)):
            at = x
            for share in self.SHARES[many][r % len(self.SHARES[many])]:
                each = (wide - GUTTER * (many - 1)) * share
                number = left.pop(0)
                self.ad(page, number, at, down, each, STYLES[(len(self.numbers) - len(left) - 1) % len(STYLES)])
                at += each + GUTTER
            down += HIGH + GUTTER

    @staticmethod
    def ad(page, number, x, y, wide, style):
        """One number for sale: large, with a picture of what it counts, what it's called and how heavy that is."""
        ground, ink, loud_, way = style
        corners = [(x, y), (x + wide, y), (x + wide, y + HIGH), (x, y + HIGH)]
        flat(page, x, y, wide, HIGH, ground)
        side = min(0.62 * HIGH, 0.34 * wide)
        icon, across = x + 24 + side / 2, wide - side - 66
        size = min(92, across / whole(number["said"]) / 1.04)
        middle = x + 42 + side + across / 2
        if way == "rays":
            rays(page, corners, (icon, y + HIGH / 2), between(ground, "#ffffff", 0.45), 22)
        elif way == "dots":
            dots(page, corners, between(ground, "#ffffff", 0.34), (x + wide * 0.7, y), (0.0, 0.9 * wide))
        elif way == "coupon":
            inner = [(x + 16, y + 16), (x + wide - 16, y + 16), (x + wide - 16, y + HIGH - 16), (x + 16, y + HIGH - 16)]
            page.line([*inner, inner[0]], 4, ink, z=0.7, dash=(16, 11))
        elif way == "stripes":
            for k in range(int((wide + HIGH) // 56) + 1):
                ring = inside([(x + 56 * k, y), (x + 56 * k + 26, y), (x + 56 * k + 26 - HIGH, y + HIGH), (x + 56 * k - HIGH, y + HIGH)], corners)
                if ring:
                    page.shape([ring], between(ground, "#ffffff", 0.22), z=0.55)
        sign(page, number["name"], icon, y + 0.44 * HIGH, side)
        shout(page, number["said"], middle, y + 0.33 * HIGH + 0.36 * size, size, loud_, across, turn=-2, z=2.0)
        name = number["title"] + "!"
        page.words(name, middle, y + 0.80 * HIGH, "body", ink, size=min(38, across / max(letters.width(name, "hand", 1), 1e-6)), align="middle", z=2.1)
        word = "uh-oh!" if number["wrong"] else number["word"]
        if word:
            caption(page, word, x - 10, y + HIGH - 36, 220, "label", GRADES[4] if number["wrong"] else GRADES[level(number)])
        frame(page, corners)


HIGH = 212  # how tall a small ad is
STYLES = (  # what each is printed on, in what, the colour of what's loud on it, and what lies behind
    ("#ffd12e", "black", "#ee3e2e", "rays"), ("#fffdf4", "black", "#2f6fe0", "coupon"), ("#2fb4e4", "black", "#fff04a", "dots"), ("#17121c", "#ffffff", "#ffd12e", ""),
    ("#f2608f", "black", "#ffffff", "stripes"), ("#a6cf3c", "black", "#ffffff", "rays"), ("#fffdf4", "black", "#ee3e2e", "coupon"), ("#7d5bd0", "#ffffff", "#fff04a", "dots"),
)


def sign(page, name, x, y, size, z=1.0):
    """A small picture of what a number counts."""
    k, black = size / 100, "black"

    def ring(points, tint, closed=True):
        points = [(x + a * k, y + b * k) for a, b in points]
        page.shape([points], tint, z=z)
        page.line(points, 5, black, closed=closed, z=z + 0.01)

    def disc(a, b, r, tint):
        page.disc(x + a * k, y + b * k, r * k + 2.5, black, z=z)
        page.disc(x + a * k, y + b * k, r * k - 2.5, tint, z=z + 0.01)

    if name == "triangles":
        for i, tint in enumerate(("#fffdf4", "#2fb4e4", "#ffd12e", "#ee3e2e")):
            a, b = ((-26, 6), (26, 6), (0, -40), (0, 6))[i]
            ring([(a - 26, b + 38), (a + 26, b + 38), (a, b - 8)] if i < 3 else [(-26, -1), (26, -1), (0, 44)], tint)
    elif name == "draws":  # a pencil
        ring([(-44, 30), (24, -38), (42, -20), (-26, 48), (-50, 52)], "#ffd12e")
        ring([(-44, 30), (-26, 48), (-50, 52)], "#f6d3a8")
        ring([(24, -38), (42, -20), (50, -28), (32, -46)], "#f2608f")
    elif name in ("memory", "largest", "density", "maps"):  # a picture
        ring([(-48, -38), (48, -38), (48, 38), (-48, 38)], "#fffdf4")
        ring([(-38, -28), (38, -28), (38, 28), (-38, 28)], "#2fb4e4")
        ring([(-38, 28), (-12, -8), (6, 14), (18, 2), (38, 28)], "#3fb58a")
        disc(20, -14, 8, "#ffd12e")
    elif name in ("bones", "joints", "influences"):
        for a, b in ((-34, 22), (-22, 34), (34, -22), (22, -34)):
            disc(a, b, 15, "#fffdf4")
        points = [(-34, 18), (18, -34), (34, -18), (-18, 34)]
        page.shape([[(x + a * k, y + b * k) for a, b in points]], "#fffdf4", z=z + 0.02)
        page.line([(x - 26 * k, y + 10 * k), (x + 10 * k, y - 26 * k)], 5, black, z=z + 0.03)
        page.line([(x - 10 * k, y + 26 * k), (x + 26 * k, y - 10 * k)], 5, black, z=z + 0.03)
    elif name in ("materials", "colours"):
        for a, b, tint in ((-20, -14, "#ee3e2e"), (20, -14, "#ffd12e"), (0, 20, "#2f6fe0")):
            disc(a, b, 28, tint)
    elif name in ("clips", "fastest", "loops"):  # a strip of film
        ring([(-48, -32), (48, -32), (48, 32), (-48, 32)], black)
        for a in (-32, 0, 32):
            page.shape([[(x + (a + p) * k, y + q * k) for p, q in ((-13, -17), (13, -17), (13, 17), (-13, 17))]], "#fffdf4", z=z + 0.02)
            for b in (-25, 25):
                page.shape([[(x + (a + p) * k, y + (b + q) * k) for p, q in ((-6, -3.4), (6, -3.4), (6, 3.4), (-6, 3.4))]], "#fffdf4", z=z + 0.02)
    elif name in ("size", "depth"):  # a ruler
        ring([(-50, 20), (28, -46), (48, -22), (-30, 44)], "#ffd12e")
        for i in range(6):
            t = (i + 1) / 7
            a, b, long = -50 + 78 * t, 20 - 66 * t, 14 if i % 2 else 22
            page.line([(x + a * k, y + b * k), (x + (a + 0.64 * long) * k, y + (b + 0.77 * long) * k)], 4, black, z=z + 0.02)
    elif name in ("file", "weight"):  # a parcel
        ring([(-44, -18), (0, -44), (44, -18), (0, 6)], "#f6d3a8")
        ring([(-44, -18), (0, 6), (0, 50), (-44, 26)], "#dba16a")
        ring([(44, -18), (0, 6), (0, 50), (44, 26)], "#c98a52")
    else:
        page.shape([star(x, y, size, size, 9, chance(name), 0.62)], "#fffdf4", z=z)
        page.line(star(x, y, size, size, 9, chance(name), 0.62), 5, black, closed=True, z=z + 0.01)


class Tale(Box):
    """Two of them, number against number, as before a fight. What's lighter wins its round."""

    ROW, MOST = 104, 7

    def __init__(self, ask, models):
        self.models, self.things = models, versions(models)
        apart_, alike = told_apart(models)
        rank = lambda row: FIRST.index(row[0]["name"]) if row[0]["name"] in FIRST else 99 - 40 * any(number["load"] is not None for number in row)
        apart_.sort(key=rank)
        self.rows, rest = apart_[: self.MOST], apart_[self.MOST :]
        pairs = [(row[0]["title"], f"{row[0]['said']} / {row[1]['said']}") for row in rest] + [(row[0]["title"], f"{row[0]['said']} for both") for row in alike]
        self.print, self.judged = Print(pairs) if pairs else None, ask.judged

    def names(self):
        return [next((version for some in self.things.values() for version, one in some.items() if one is model), model.name) for model in self.models]

    def tall(self, page, wide):
        return 232 + len(self.rows) * self.ROW + 30 + (GUTTER + self.print.tall(page, wide) if self.print else 0)

    def put(self, page, x, y, wide):
        high, middle = 232 + len(self.rows) * self.ROW + 30, x + wide / 2
        corners = [(x, y), (x + wide, y), (x + wide, y + high), (x, y + high)]
        tints = [inks(self.models[0])[0], next(ink for ink in inks(self.models[1]) if ink != inks(self.models[0])[0])]
        plate = 0.30 * wide if wide > 900 else 0.36 * wide
        for ring, tint in zip(([(x, y), (middle + 40, y), (middle - 40, y + high), (x, y + high)], [(middle + 40, y), (x + wide, y), (x + wide, y + high), (middle - 40, y + high)]), tints):
            page.shape([ring], tint, z=0.5)
        dots(page, corners, "#17121c", (middle, y + high / 2), (0.36 * wide, 1.15 * wide), 13)
        shout(page, "Tale of the tape", middle, y + 106, 96, "#ffffff", 0.9 * wide, turn=-1.2, z=2.2)
        for name, at in zip(self.names(), (x + wide * 0.18, x + wide * 0.82)):
            *_, long, tall = boxed(page, name, 0.32 * wide)
            caption(page, name, at - long / 2, y + 196 - tall / 2, 0.32 * wide)
        for i, row in enumerate(self.rows):
            top = y + 232 + i * self.ROW
            page.shape([[(middle - plate / 2 + 14, top + 14), (middle + plate / 2 + 14, top + 14), (middle + plate / 2 - 14, top + self.ROW - 14), (middle - plate / 2 - 14, top + self.ROW - 14)]], "black", z=1.0)
            flat(page, middle - plate / 2 + 16, top + 16, plate - 32, self.ROW - 32, page.colour("black"), z=1.05)
            lines, size, step = Words(row[0]["title"], "body", most=2, even=True, size=32).lines(page, plate - 50)
            for k, line in enumerate(lines):
                page.words(line, middle, top + self.ROW / 2 + 11 + (k - (len(lines) - 1) / 2) * step, "body", "#ffffff", size=size, align="middle", z=1.1)
            amounts = [number["amount"] for number in row]
            wins = None if None in amounts or amounts[0] == amounts[1] or any(number["load"] is None for number in row) else amounts.index(min(amounts))
            for side, number in enumerate(row):
                room = (wide - plate) / 2 - 90
                size = min(66, room / whole(number["said"]))
                at = middle + (-1 if side == 0 else 1) * (plate / 2 + 44 + whole(number["said"]) * size / 2)
                if wins == side:
                    long, tall = whole(number["said"]) * size * 1.30 + 76, self.ROW * 1.16
                    page.shape([star(at, top + self.ROW / 2, long, tall, 17, chance(number["name"]), 0.80)], "#fff04a", z=1.2)
                    page.line(star(at, top + self.ROW / 2, long, tall, 17, chance(number["name"]), 0.80), 4, "black", closed=True, z=1.21)
                shout(page, number["said"], at, top + self.ROW / 2 + 0.36 * size, size, "type" if wins == side else "#ffffff", turn=0, z=1.3)
        frame(page, corners)
        if self.print:
            self.print.put(page, x, y + high + GUTTER, wide)


class Print(Box):
    """Every other number, in the small print at the foot of the last page, and the end."""

    def __init__(self, pairs):
        self.box = Pairs(pairs, 400, 50, "small", "small", "black", step=42)

    def beside(self, page, wide):
        """How much of the width a few lines take, where the end fits beside them and doesn't have to go under them."""
        return wide - 460 if wide > 900 and self.box.tall(page, wide - 460) < 150 else 0

    def tall(self, page, wide):
        room = self.beside(page, wide)
        return max(self.box.tall(page, room), 84) + 38 if room else self.box.tall(page, wide - 56) + 44 + 96

    def put(self, page, x, y, wide):
        tall, room = self.tall(page, wide), self.beside(page, wide)
        page.ground(x, y, wide, tall, dict(sweep=[(0.0, "#fffdf4"), (1.0, "#fffdf4")], lights=[]), z=0.4)
        page.line([(x, y), (x + wide, y), (x + wide, y + tall), (x, y + tall)], 5, "black", closed=True, z=2)
        self.box.put(page, x + 28, y + ((tall - self.box.tall(page, room)) / 2 if room else 16), room or wide - 56)
        shout(page, "The end?", x + wide - (212 if room else 236), y + (tall / 2 + 30 if room else tall - 34), 70, "type", 0.5 * wide, turn=-3, z=2.2)
