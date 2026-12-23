"""What comes with a kit: the frame, the instructions, the paints, and the side of the box. Plain Python."""
import math

from figures import FIGURES, figure
from figures.kit import HERO, Gap, Stack, Words, fitted, heading
from figures.numbers import cut
import joined
import looks
from looks import colour
from looks.drawing import chance
from looks.drawing.boxes import InHand, Pairs, Spread, arranged, became, dealt, faced, few, in_versions, mounted, opens, painted, plainly, reaches, seen, versions
from looks.drawing.fitting import fills
from paper import Box
from paper import type as letters
from photo import Art, standing

from . import jar

WARM = "#e8432b", "#f4791d", "#f4b51a", "#e65692"
PLASTICS = *WARM, "#3fa455", "#119e97", "#2a9bd6", "#3461d8", "#7a55d6"
LABEL = 76  # how tall the strip is with what's said of a kit that stands among others
TALL, OVER, UNDER, RUNS = 1.22, 0.075, 0.135, 0.085  # how tall a frame is that's 1 wide, what shows of the wall over it and of the floor in front of it, and over how much more a floor runs out
DARK = "#1c1d21"
CARD = dict(sweep=[(0.0, "#fcfbf7"), (1.0, "#f6f3ea")], lights=[])


def plastic(ask, model):
    """The colour a kit is cast in: one of those that its finished model stands out from best, whichever its name comes to, and a warm one for a grey model, which would look like more
    shade in a cool one. Settled once for all of a page, so that a kit keeps its colour in every part, and none has the colour of one of the five before it.
    A page of stages hands over copies of its models, which are the same kits."""
    known = ask.__dict__.setdefault("plastics", {})
    if not known:
        same = {id(model): some for some in versions(ask.models).values() for model in some.values()}  # versions of one thing are cast in one colour
        for one in ask.models:
            if twin := next((other for other in same.get(id(one), {}).values() if (other.file, other.name) in known), None):
                known[one.file, one.name] = known[twin.file, twin.name]
                continue
            seen_, left = one.told.get("colours", ()), [tint for tint in PLASTICS if tint not in list(known.values())[-5:]]
            if seen_ and sum(share * colour.lch(own)[1] for own, share in seen_) < 0.03 * sum(share for _, share in seen_):
                left = [tint for tint in left if tint in WARM] or left
            worth = {tint: sum(share * min(colour.apart(tint, own), 0.34) for own, share in seen_) for tint in left}
            known[one.file, one.name] = chance(one.name, "kit").choice([tint for tint in left if worth[tint] >= 0.84 * max(worth.values())])
    return known[model.file, model.name]


def darker(tint, much):
    l, c, h = colour.lch(tint)
    return colour.make(l - much, c, h - 2)


# --- the frame ---------------------------------------------------------------------------------------------------------------------------


@figure("cover", "", "the model's real pieces on one frame, cast in one colour, and the finished thing in the gate they make", look="kit", edge=True, reads=("looks.kit._cast:castings",), first=faced, flat=True)
def cover(ask, models):
    if len(models) == 1 and not models[0].flat:
        hand = InHand.there(ask, models) and Laid(ask, models[0], InHand(ask, models[0], 10, 0), 0, 10, bare=True)
        return Stack(Cast(ask, models[0], True), hand or None)
    rows = [Tight([(Lid if model.flat else Cast)(ask, model, False, thing or name, name if thing else "") for thing, some in row for model, name in some]) for row in arranged(ask, models)]
    first = next(model for model in models if not model.flat)
    return Stack(*rows, Laid(ask, first, Words(f"“{ask.words}”", "lead", said_on(floor(plastic(ask, first))), even=True, to=1180), 34, 10) if ask.words else None)


opens("kit")


class Tight(Box):
    """Frames side by side with nothing between them, or two in a row where the page is narrow."""

    def __init__(self, boxes):
        self.boxes = boxes

    def rows(self, wide):
        each = len(self.boxes) if wide > 900 else min(2, len(self.boxes))
        return [self.boxes[at : at + each] for at in range(0, len(self.boxes), each)]

    def tall(self, page, wide):
        return sum(row[0].tall(page, wide / len(row)) for row in self.rows(wide))

    def put(self, page, x, y, wide):
        for row in self.rows(wide):
            for i, box in enumerate(row):
                box.put(page, x + i * wide / len(row), y, wide / len(row))
            y += row[0].tall(page, wide / len(row))


class Cast(Box):
    """One frame, from edge to edge of its place."""

    def __init__(self, ask, model, large, name="", version=""):
        self.model, self.tint, self.large, self.span = model, plastic(ask, model), large, 1.17
        self.under = Stack(None, band(ask, model, floor(self.tint))) if large else Stack()  # what was asked for stands on the floor
        self.around, _ = seen(ask, model)
        self.name, self.version = name or ask.title, version

    def tall(self, page, wide):
        return self.shown(wide) + (self.under.tall(page, wide) + 20 if self.large else LABEL)

    def shown(self, wide):
        return wide * (TALL + OVER + UNDER + RUNS * self.large) / self.span

    def wall(self, page, x, y, wide):
        """What's behind it, in a deeper tone of its own plastic, and the colour that words on it have."""
        ground, below = darker(self.tint, 0.13), floor(self.tint)
        page.ground(x, y, wide, self.tall(page, wide), dict(sweep=[(0.0, below), (1.0, below)], lights=[]), z=0.02)
        return ground, said_on(below)

    def put(self, page, x, y, wide):
        tall, model = self.tall(page, wide), self.model
        ground, words = self.wall(page, x, y, wide)
        shown = self.shown(wide)
        shape = fills(model.outline, self.around, 0).shape
        hero = [0.90, 0.48] if shape > 1.3 else [0.62, 0.50] if shape > 0.75 else [0.44, 0.56]
        told = dict(name=self.name.upper(), plastic=self.tint, ground=ground, around=self.around, tall=TALL, span=self.span, hero=hero, fades=round(RUNS / 0.85 / (TALL + OVER + UNDER + RUNS), 4) if self.large else 0.0)
        page.picture(Art("looks.kit._cast:frame", model.file, told), x, y, wide, shown, says=f"{model.name} as a plastic kit: its pieces on a frame, and the finished model in front of them")
        counted = model.told["castings"]
        says = (f"{counted['shown']} of its {counted['many']:,} pieces, all at one scale" if counted["shown"] < counted["many"] else f"All {counted['many']} of its pieces, at one scale" if counted["many"] > 1
                else "It's all one piece, so it comes in two halves")
        if self.version:
            says = f"{self.version}, {counted['many']:,} piece{'s' * (counted['many'] != 1)}"
        size = 27 if self.large else 21
        if self.large:
            page.words(says, x + 0.045 * wide, y + shown - 26, "label", words, size=size)
            page.words(" ".join(reaches(model)), x + 0.955 * wide, y + shown - 26, "label", words, size=size, align="right")
            self.under.put(page, x, y + shown + 20, wide)
            page.area("cover", x, y, wide, tall)
        else:
            page.ground(x, y + shown, wide, LABEL, dict(sweep=[(0.0, darker(ground, 0.07)), (1.0, darker(ground, 0.09))], lights=[]), z=0.03)
            page.words(Words(says, "label", most=1, size=size).lines(page, wide * 0.92)[0][0], x + wide / 2, y + tall - 44, "label", words, size=size, align="middle")
            if model.credit:
                page.words(Words(model.credit, "label", most=1, size=19).lines(page, wide * 0.92)[0][0], x + wide / 2, y + tall - 18, "label", words, size=19, align="middle")


class Lid(Cast):
    """A flat picture among the kits, as what's printed on the lid of the box."""

    def put(self, page, x, y, wide):
        tall, (_, words) = self.tall(page, wide), self.wall(page, x, y, wide)
        mounted(page, self.model, x + 0.09 * wide, y + 0.17 * tall, 0.82 * wide, 0.70 * tall, line=DARK)
        name = Words(self.name.upper(), "title", most=1, size=0.105 * wide).lines(page, 0.82 * wide)
        page.words(name[0][0], x + wide / 2, y + 0.13 * tall, "title", words, size=name[1], align="middle")
        if self.model.credit:
            page.words(Words(self.model.credit, "label", most=1, size=19).lines(page, wide * 0.92)[0][0], x + wide / 2, y + tall - 18, "label", words, size=19, align="middle")


def floor(tint):
    """The colour of the floor that a frame stands on, where hardly any light falls on it any more. The page goes on in it."""
    return darker(tint, 0.20)


def said_on(ground):
    return "#ffffff" if colour.contrast(ground, "#ffffff") > 2.6 else DARK


def band(ask, model, ground):
    """What was asked for, on the floor in front of the frame."""
    words = model.words or ask.words
    if not words and not model.credit:
        return None
    tint = said_on(ground)
    return Spread(Stack(words and Words(f"“{words}”", "lead", tint, even=True, to=1180), words and model.credit and Gap(14), model.credit and Words(model.credit, "note", tint)), 72, 20, 10)


# --- what lies on the floor ---------------------------------------------------------------------------------------------------------------


class Laid(Box):
    """What lies on the floor of one kit, which reaches from edge to edge of the page, so that its world doesn't break off under the frame."""

    def __init__(self, ask, model, box, over=26, under=54, bare=False):
        """bare: whether its words and lines lie on the floor itself, and not on a sheet of paper."""
        self.tint, self.box, self.over, self.under, self.bare = plastic(ask, model), box, over, under, bare

    def edge(self, wide):
        return 64 if wide > 1000 else 24

    def tall(self, page, wide):
        return self.over + self.box.tall(page, wide - 2 * self.edge(wide)) + self.under

    def put(self, page, x, y, wide):
        ground = floor(self.tint)
        page.ground(x, y - 1, wide, self.tall(page, wide) + 3, dict(sweep=[(0.0, ground), (1.0, ground)], lights=[]), z=-5)  # over the edges of the next, or a browser shows a thin line between them
        before, page.wears = page.wears, looks.look(ground, said_on(ground), page.wears.styles, []) if self.bare else page.wears
        self.box.put(page, x + self.edge(wide), y + self.over, wide - 2 * self.edge(wide))
        page.wears = before


class Paper(Box):
    """A sheet of paper with the folds it came with and the shadow it throws."""

    def __init__(self, box, layers=None, folds=(0.5,), pad=40):
        self.box, self.layers, self.folds, self.pad = box, layers or CARD, folds, pad

    def tall(self, page, wide):
        return self.box.tall(page, wide - 2 * self.pad) + 2 * self.pad

    def put(self, page, x, y, wide, tall=None):
        tall = tall or self.tall(page, wide)
        for k in range(9):
            page.panel(x + 5 - 2.6 * k, y + 13 - 2.2 * k, wide + 5.2 * k, tall + 4.6 * k, "#07060c", corner=3 + 3 * k, fade=0.055, z=0.025)
        page.ground(x, y, wide, tall, self.layers, z=0.03)
        for share in self.folds:  # one side of a fold lies a little in the shade, and its edge catches the light
            at = x + share * wide
            page.panel(at, y, 0.16 * wide, tall, blend=[(0.0, "#c9c3b4"), (1.0, "#f6f3ea")], fade=0.35, z=0.035)
            page.line([(at - 1.5, y), (at - 1.5, y + tall)], 2, "#ffffff", z=0.04)
        self.box.put(page, x + self.pad, y + self.pad, wide - 2 * self.pad)


def on_the_floor(part):
    """A part that this look has no drawing of, laid on the floor of the first kit."""
    def draw(ask, models):
        first = next((model for model in ask.models if not model.flat), None)
        box = part.draw(ask, models)
        return Laid(ask, first, box, 70, 70, bare=True) if first and not ask.stage else box

    return draw


def in_pieces(ask, models):
    return "" if all(model.told["castings"]["many"] > 1 for model in models) else "it's all one piece"


@figure("table", "On the table", "what's laid out for building it: the instructions, which turn it by a quarter at every step, and beside them its paints", look="kit", edge=True,
        reads=("looks.kit._cast:castings",), needs=few("table", in_pieces))
def table(ask, models):
    return Stack(*[Laid(ask, model, Table(ask, model, len(models) > 1)) for model in models])


class Table(Box):
    """The sheet of instructions and the one that the jars stand on, side by side where there's room for both."""

    def __init__(self, ask, model, several):
        self.steps, self.jars = Paper(Steps(ask, model, several)), [Paper(Paints(ask, model, several, each), folds=(), pad=34) for each in (2, 3, 4)]

    def plan(self, wide):
        return (0.63 * wide - 14, 0.37 * wide - 14) if wide > 1000 else (wide, wide)

    def paints(self, page, wide):
        """The jars in rows of as many as make their sheet about as tall as the instructions."""
        left, right = self.plan(wide)
        return min(self.jars, key=lambda sheet: abs(math.log(sheet.tall(page, right) / self.steps.tall(page, left)))) if left < wide else self.jars[-1]

    def tall(self, page, wide):
        left, right = self.plan(wide)
        each = self.steps.tall(page, left), self.paints(page, wide).tall(page, right)
        return max(each) if left < wide else sum(each) + 28

    def put(self, page, x, y, wide):
        left, right = self.plan(wide)
        if left == wide:
            return Stack(self.steps, self.paints(page, wide), gap=28).put(page, x, y, wide)
        self.steps.put(page, x, y, left, self.tall(page, wide))
        self.paints(page, wide).put(page, x + left + 28, y, right, self.tall(page, wide))


# --- the instructions --------------------------------------------------------------------------------------------------------------------


@figure("steps", "Put together", "how it comes together from the few large pieces to the many small ones, and how much of it each step makes", stages=("blocking", "modelling"),
        reads=("looks.kit._cast:castings",), needs=few("steps", lambda ask, models: "" if any(model.told["castings"]["many"] > 1 for model in models) else "it's all one piece"))
def steps(ask, models):
    return Stack(*[Steps(ask, model, len(models) > 1) for model in models if model.told["castings"]["many"] > 1], gap=40)


class Steps(Box):
    """A sheet of instructions, one picture for each step."""

    def __init__(self, ask, model, several):
        self.ask, self.model = ask, model
        self.head = heading("Put together" + (f": {model.name}" if several else ""), "Each step adds the largest pieces that are left.")
        counted = model.told["castings"]
        ends = [min(end, counted["many"]) for end in counted["steps"]] + [counted["many"]]
        says = "half of all you see", "four fifths of it", "nearly all of it", "all of it"
        self.steps = [(before, now, text) for before, now, text in zip([0, *ends], ends, says) if now > before]
        around, self.up = ask.view or HERO
        self.around = [around + 360 * i / len(self.steps) for i in range(len(self.steps))]  # so that every side of it has been seen once it's together
        self.far = standing(model.reach, 6.0)
        self.boxes = [fills(model.outline, each, self.up, self.far) for each in self.around]

    def plan(self, wide):
        across, tall = max(box.wide for box in self.boxes), max(box.tall for box in self.boxes)
        n = len(self.steps)
        columns = min(n, 4 if across < 1.5 * tall and wide > 1000 else 2)
        each = (wide - 24 * (columns - 1)) / columns
        unit = min((each - 60) / across, each * 0.86 / tall)
        return columns, each, unit, tall * unit + 176

    def tall(self, page, wide):
        columns, _, _, high = self.plan(wide)
        return self.head.tall(page, wide) + 24 + math.ceil(len(self.steps) / columns) * (high + 24) - 24

    def put(self, page, x, y, wide):
        columns, each, unit, high = self.plan(wide)
        model, tint = self.model, plastic(self.ask, self.model)
        self.head.put(page, x, y, wide)
        top = y + self.head.tall(page, wide) + 24
        for i, (before, now, says) in enumerate(self.steps):
            row, column = divmod(i, columns)
            a, b = x + column * (each + 24), top + row * (high + 24)
            page.ground(a, b, each, high, CARD, z=0.05)
            page.line([(a, b), (a + each, b), (a + each, b + high), (a, b + high)], 3, DARK, closed=True, z=2)
            page.panel(a, b, 62, 62, DARK, z=2)
            page.ground(a, b, 62, 62, dict(sweep=[(0.0, DARK), (1.0, DARK)], lights=[]), z=2.05)
            page.words(str(i + 1), a + 31, b + 46, "figure", "#ffffff", size=46, align="middle", z=2.1)
            which = f"Piece{'s' * (now > before + 1)} {before + 1:,}" + (f" to {now:,}" if now > before + 1 else "")
            page.words(which, a + 80, b + 43, "label", DARK, size=fitted(which, "label", each - 100, 32, page))
            page.words(says, a + 24, b + high - 26, "note", DARK)
            if i:
                turned(page, a + each - 40, b + high - 40, 20)
            room, box = 8 / unit, self.boxes[i]
            frame = [round(v, 6) for v in (box[0] - room, box[1] - room, box[2] + room, box[3] + room)]
            across, tall = (frame[2] - frame[0]) * unit, (frame[3] - frame[1]) * unit
            told = dict(around=self.around[i], up=self.up, frame=frame, far=round(self.far, 6), before=before, now=now, tint=tint, units=round(across, 2))
            page.picture(Art("looks.kit._cast:step", model.file, told), a + (each - across) / 2, b + 78 + (high - 78 - 60 - tall) / 2, across, tall,
                         says=f"{model.name} with its first {now} pieces, the last {now - before} of them in colour")


def turned(page, x, y, size):
    """The arrow that tells whoever builds it to turn it round."""
    way = [math.radians(a) for a in range(-150, 121, 10)]
    page.line([(x + size * math.cos(a), y + size * math.sin(a)) for a in way], 6, DARK, z=2)
    a = way[-1]
    tip, side = (x + size * math.cos(a) - 15 * math.sin(a), y + size * math.sin(a) + 15 * math.cos(a)), (math.cos(a), math.sin(a))
    page.shape([[tip, (x + (size + 12) * side[0], y + (size + 12) * side[1]), (x + (size - 12) * side[0], y + (size - 12) * side[1])]], DARK, z=2)


# --- the paints --------------------------------------------------------------------------------------------------------------------------


@figure("paints", "The paints", "the colours it wears, each in a jar that's filled as high as it's used", stages=("colour", "texturing"), needs=few("paints"))
def paints(ask, models):
    return Stack(*[Paints(ask, model, len(models) > 1) for model in models], gap=34)


class Paints(Box):
    """row: how many jars stand in a row at most, on a sheet that's no wider than they need. Otherwise as many as there's room for."""

    def __init__(self, ask, model, several, row=None):
        self.ask, self.model, self.row = ask, model, row
        self.head = heading("The paints" + (f" of {model.name}" if several and not row else ""), "The fuller a jar, the more of it you see on the model.")
        self.paints = [(tint, share) for tint, share in sorted(painted(model), key=lambda pair: -pair[1]) if share > 0.012][:8]

    def rows(self, wide):
        each = math.ceil(len(self.paints) / math.ceil(len(self.paints) / self.row)) if self.row else 8 if wide > 1000 else 4
        return [self.paints[at : at + each] for at in range(0, len(self.paints), each)]

    def high(self, row, across):
        """How tall the picture of a row is: as its jars are, with some room over and under them."""
        return across * (1.23 * self.size(row) + 0.075)

    def size(self, row):
        """How wide a jar is, as a share of its row."""
        return 0.76 / len(row) if self.row else jar(len(row))

    def tall(self, page, wide):
        return self.head.tall(page, wide) + 16 + sum(self.high(row, self.across(row, wide)) + 70 for row in self.rows(wide))

    def across(self, row, wide):
        """The last of several rows may have fewer jars, which stay as large as the others."""
        return wide * len(row) / len(self.rows(wide)[0])

    def put(self, page, x, y, wide):
        most = max(share for _, share in self.paints)
        self.head.put(page, x, y, wide)
        y += self.head.tall(page, wide) + 16
        for row in self.rows(wide):
            across = self.across(row, wide)
            high = self.high(row, across)
            told = dict(paints=[[tint, round((share / most) ** 0.6, 4)] for tint, share in row], lids=plastic(self.ask, self.model), size=round(self.size(row), 4))
            page.picture(Art("looks.kit._cast:pots", "", told), x, y, across, high, soft=0.10 if self.row else 0.0,
                         says=f"{len(row)} jars of paint in the colours of {self.model.name}")
            if not self.row:
                page.line([(x, y), (x + across, y), (x + across, y + high), (x, y + high)], 3, DARK, closed=True, z=2)
            for i, (tint, share) in enumerate(row):
                middle = x + across * (i + 0.5) / len(row)
                page.words(tint.upper(), middle, y + high + 34, "label", align="middle", size=24)
                page.words(f"{share:.0%}", middle, y + high + 62, "note", align="middle")
            y += high + 70


# --- the decals --------------------------------------------------------------------------------------------------------------------------


FIRST = "triangles", "draws", "memory", "size", "materials", "bones", "clips", "file"  # what most people ask about first
FILM = dict(sweep=[(0.0, "#e3f2f5"), (0.45, "#d3e8ee"), (0.55, "#dcedf2"), (1.0, "#cde3ea")], lights=[])  # the paper that decals come on


@figure("numbers", "The decals", "the numbers that matter as the decals that go on a kit, and the others in small print under them", look="kit", edge=True)
def numbers(ask, models):
    if len(models) > 1:
        return plainly("numbers", ask, models, 96, 0, 0, sheet=("#d9ebf0", "#c9331f"))
    known = [number for number in models[0].numbers if number["state"] == "known"]
    first = sorted((number for number in known if number["load"] is not None or number["wrong"] or number["name"] == "size"),
                   key=lambda number: (not number["wrong"], FIRST.index(number["name"]) if number["name"] in FIRST else 99))[:8]
    first.sort(key=lambda number: FIRST.index(number["name"]) if number["name"] in FIRST else 99)
    first = [dict(number, title="Tall", said=models[0].tall) if number["name"] == "size" else number for number in first]
    return Laid(ask, models[0], Paper(Decals(ask, models[0], first, [(number["title"], number["said"]) for number in known if number["name"] not in {one["name"] for one in first}]), FILM, (), 44), 0, 70)


class Decals(Box):
    """Numbers as they go on the side of something fast, each in a shape of its own, and a few that no kit comes without."""

    HIGH = 226

    def __init__(self, ask, model, numbers, others):
        self.ask, self.model, self.numbers = ask, model, numbers
        self.others = Pairs(others, 380, 56, colour="#2a3a42") if others else None

    def rows(self, wide):
        return dealt(self.numbers, 4 if wide > 1000 else 2)

    def tall(self, page, wide):
        return 96 + len(self.rows(wide)) * self.HIGH + (self.others.tall(page, wide) + 34 if self.others else 0) + 52 * self.ask.hidden

    def put(self, page, x, y, wide):
        tint, down = plastic(self.ask, self.model), y + 96
        page.words("Decals", x, y + 44, "title", DARK, tag="h2")
        if wide > 1000 and self.ask.judged:
            page.words(Words(self.ask.judged, "note", most=1).lines(page, wide * 0.6)[0][0], x + wide, y + 44, "note", "#2a3a42", align="right")
        for row in self.rows(wide):
            for i, number in enumerate(row):
                decal(page, number, x + (i + 0.5) * wide / len(row), down + 74, wide / len(row) - 46, tint, self.numbers.index(number))
            down += self.HIGH
        if self.others:
            self.others.put(page, x, down, wide)
            down += self.others.tall(page, wide) + 34
        if self.ask.hidden:
            small = ("NO STEP", "THIS WAY UP", "LIFT HERE", "NO STEP", "MIND THE PAINT", "DO NOT PUSH", "NO STEP")[: 7 if wide > 1000 else 3]
            for i, text in enumerate(small):
                page.words(text, x + (i + 0.5) * wide / len(small), down + 22, "note", "#c2272d" if i % 2 else DARK, size=15, align="middle")


@figure("pairs", "What became of them", "for several things in the same versions: a decal for each that says what changed most, and the rest under it", look="kit", edge=True, needs=in_versions)
def pairs(ask, models):
    return Laid(ask, models[0], Paper(Changed(ask, models, became(models)), FILM, (), 44), 40, 60)


class Changed(Box):
    """What became of several things in the same versions: a large decal for each, and under it the rest of what changed."""

    HIGH = 322

    def __init__(self, ask, models, things):
        self.ask, self.things, self.tints = ask, list(things.items()), [plastic(ask, next(iter(some.values()))) for thing, some in versions(models).items() if thing in things]
        self.names = [name for some in versions(models).values() for name in some]

    def columns(self, wide):
        return min(4 if wide > 1000 else 2, len(self.things))

    def tall(self, page, wide):
        return 96 + math.ceil(len(self.things) / self.columns(wide)) * self.HIGH

    def put(self, page, x, y, wide):
        page.words("What became of them", x, y + 44, "title", DARK, tag="h2")
        if wide > 1000:
            page.words(Words(f"“{self.names[-1]}” beside “{self.names[0]}”", "note", most=1).lines(page, wide * 0.5)[0][0], x + wide, y + 44, "note", "#2a3a42", align="right")
        each = wide / self.columns(wide)
        for i, ((thing, some), tint) in enumerate(zip(self.things, self.tints)):
            row, column = divmod(i, self.columns(wide))
            middle, down = x + (column + 0.5) * each, y + 96 + row * self.HIGH
            first = some[0]
            decal(page, dict(name=first.name, said=first.said, title=first.what, word="", wrong=False), middle, down + 74, each - 46, tint, i, thing)
            for k, one in enumerate([one for one in some[1:] if one.lighter is not None][:3]):
                page.words(Words(one.sentence, "note", most=1).lines(page, each - 20)[0][0], middle, down + 216 + 28 * k, "note", "#2f6b45" if one.lighter else "#a8432a", align="middle")


def decal(page, number, x, y, wide, tint, k, thing=""):
    """One number with its middle at (x, y), and under it what it's called and how heavy that is, or what thing it's about."""
    said, wrong = number["said"], number["wrong"]
    way = 5 if wrong else k % 5 if wide > 280 or k % 5 != 3 else 1
    second = darker(tint, 0.24)
    long, sides = letters.width(said, "cast", 1), (72, 130, 72, 210, 60, 96)[way]  # how much of the width goes to what's round it
    size = min(92, (wide - sides) / max(long, 1e-6))
    half, up = long * size / 2, 0.36 * size  # half of how wide it is, and how far its middle is over the line it stands on
    bar = lambda a, b, c, e, lean, colour_: page.shape([[(a + lean, b), (c + lean, b), (c - lean, e), (a - lean, e)]], colour_, z=1)
    ink = "#ffffff"
    if way == 0:  # a roundel with a bar across it
        for r, one in (74, DARK), (66, "#ffffff"), (54, tint):
            page.disc(x, y, 2 * r, one, z=0.9)
        for out, one in (7, DARK), (0, "#ffffff"):
            page.panel(x - half - 24 - out, y - up - 13 - out, 2 * half + 48 + 2 * out, 2 * up + 26 + 2 * out, one, corner=6, z=1)
        ink = DARK
    elif way == 1:  # stripes that lean forward
        for i, one in enumerate((second, "#ffffff", tint)):
            bar(x - half - 62 + 17 * i, y - 60, x - half - 50 + 17 * i, y + 60, 17, one)
        ink, x = second, x + 22
    elif way == 2:  # a plate as racing cars have it
        for out, one in (12, DARK), (6, "#ffffff"), (0, tint):
            page.panel(x - half - 24 - out, y - up - 22 - out, 2 * half + 48 + 2 * out, 2 * up + 44 + 2 * out, one, corner=16 + out, z=1)
        page.ground(x - half - 14, y - up - 12, 2 * half + 28, 2 * up + 24, dict(sweep=[(0.0, tint), (1.0, tint)], lights=[]), z=1.1)
        ink = said_on(tint)
    elif way == 3:  # chevrons
        for i, one in enumerate((tint, "#ffffff", second)):
            for side in (-1, 1):
                at = x + side * (half + 34 + 20 * i)
                page.shape([[(at, y - 46), (at + side * 14, y - 46), (at + side * 36, y), (at + side * 14, y + 46), (at, y + 46), (at + side * 22, y)]], one, z=1)
        ink = second
    elif way == 4:  # a board of black and yellow, as wherever something swings
        a, b, c, e = x - half - 26, y - up - 30, x + half + 26, y + up + 30
        page.panel(a, b, c - a, e - b, "#f4b51a", corner=8, z=1)
        for i in range(int((c - a) // 28) + 1):
            for top in (b, e - 14):
                left = a + 28 * i
                page.shape([[(min(max(left + p, a), c), top + q) for p, q in ((8, 0), (22, 0), (14, 14), (0, 14))]], DARK, z=1.05)
        ink = DARK
    else:  # something's wrong
        page.shape([[(x + (half + 40) * math.cos(t), y + 66 * math.sin(t)) for t in (math.pi / 8 + math.pi / 4 * i for i in range(8))]], "#c2272d", z=1)
        page.ground(x - half - 6, y - up - 4, 2 * half + 12, 2 * up + 8, dict(sweep=[(0.0, "#c2272d"), (1.0, "#c2272d")], lights=[]), z=1.1)
        page.line([(x + (half + 32) * math.cos(t), y + 58 * math.sin(t)) for t in (math.pi / 8 + math.pi / 4 * i for i in range(8))], 4, "#ffffff", closed=True, z=1.05)
    page.words(said, x, y + up, "number", ink, size=size, align="middle", z=2)
    name = f"{thing}: {number['title']}" if thing else number["title"] + (f", {number['word']}" if number["word"] else "")
    size = max(18, fitted(name, "label", 0.98 * wide, 27, page))
    if thing and size == 18:  # rather less of a long name than letters that nobody can read
        name = cut(page, thing, "label", 0.98 * wide - letters.width(name[len(thing) :], "box", size), size) + name[len(thing) :]
    page.words(name, x, y + 108, "label", "#2a3a42", size=size, align="middle", z=2)


for home, part in ("figures", "match"), ("figures", "scene"), ("figures", "around"), ("figures", "layers"), ("figures", "size"), ("figures", "moves"), ("compare", "changed"), ("looks", "steps"), ("looks", "paints"):
    if home == "looks" or joined.library(f"{home}.{part}"):
        whole = FIGURES[part][""]
        FIGURES[part]["kit"] = whole._replace(draw=on_the_floor(whole), look="kit", edge=True)
