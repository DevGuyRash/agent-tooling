"""A page of the stages of making a model: for each one what it is, what there is to see of it, and its numbers. Plain Python. The list of stages is in facts, and nowhere else."""
import copy

from asking import NOTHING
import facts
from figures import every
from figures.kit import HUE, letters, line
import joined
from paper import Box, Drawing, Gap, Grid, Stack, Words

LEFT, BETWEEN = 390, 74  # how wide the words beside the pictures are, and how far those are away
LEAST = 3  # numbers that stand beside the pictures however low those are


def chapters(ask):
    """The stages that have something to show for these models, in the order they come, as Chapters. The others are in ask.lacking, each with why."""
    out, ask.lacking, shown = [], [], set()
    for stage in ask.stages:
        ask.stage = stage
        solid = [only(model, stage) for model in ask.models if not model.flat]
        parts = [(figure, solid) for figure in every(ask.look).values() if stage in figure.stages and not figure.alone and not (figure.needs and figure.needs(ask, solid))]
        parts = [pair for pair in parts if pair[0].name not in shown] or parts[:1]  # what tells of two stages is on the page once
        shown |= {figure.name for figure, _ in parts}
        known = [number for model in solid for number in model.numbers if number["state"] == "known"]
        if parts or known:
            out.append(Chapter(ask, stage, solid, parts))
        else:
            ask.lacking.append((stage, next((number["note"] for model in solid for number in model.numbers if number["note"]), "nothing here can tell yet")))
    ask.stage = ""
    return out


def only(model, stage):
    """The same model with nothing but the numbers of one stage. How it came about is told by whoever asks, and by nothing in its file."""
    one = copy.copy(model)
    one.numbers = [number for number in model.numbers if number["stage"] == stage] + (model.made if stage == "making" else [])
    return one


class Meant(Box):
    """A number on a line of its own, and under it what it counts, for somebody who meets it for the first time."""

    def __init__(self, number):
        self.number = number

    def boxes(self, page, wide):
        """Its line, and what stands under it. What takes more room than its title leaves, such as what was asked for, goes there as well."""
        said, title = (Words(self.number[what], style).lines(page, 1e6)[0][0] for what, style in (("said", "label"), ("title", "note")))
        label, note = page.style("label"), page.style("note")
        long = len(HUE.findall(self.number["said"])) < 2 and letters.width(said, label.face, label.size) + letters.width(title, note.face, note.size) > wide - 16
        means = self.number["means"][:1].upper() + self.number["means"][1:]
        return line(dict(self.number, said="") if long else self.number), Stack(long and Words(self.number["said"], "label", most=6), long and means and Gap(4), means and Words(means, "note", most=4))

    def tall(self, page, wide):
        head, means = self.boxes(page, wide)
        return head.tall(page, wide) + (means.tall(page, wide) + 12 if means.boxes else 0)

    def put(self, page, x, y, wide):
        head, means = self.boxes(page, wide)
        head.put(page, x, y, wide)
        means.put(page, x, y + head.tall(page, wide) - 2, wide)


class Phase(Box):
    """What begins a phase: its name, large, and what it's about."""

    def __init__(self, phase):
        self.name, self.says = phase.capitalize(), facts.PHASES[phase][0]

    def tall(self, page, wide):
        return 210 if wide > 1000 else 170

    def put(self, page, x, y, wide):
        size = 150 if wide > 1000 else 108
        across = page.words(self.name, x, y + size * 0.92, "name", size=size, tag="h2", z=2)
        if wide - across > 500:
            page.words(self.says, x + wide, y + size * 0.92, "note", align="right")


class Chapter(Box):
    """One stage: on the left what it is and its numbers, on the right what there is to see. On a phone's page one comes under the other."""

    def __init__(self, ask, stage, models, parts):
        self.ask, self.stage, self.models, self.parts = ask, stage, models, parts
        self.words = Stack(Words(joined.named(stage), "figure", "type", tag="h3", most=2), Gap(6), Words(facts.STAGES[stage][:1].upper() + facts.STAGES[stage][1:] + ".", "note"))
        self.many, self.figures = len(models) > 1, [figure for figure, _ in parts]

    def lines(self):
        if self.many:
            return []
        known = [number for number in self.models[0].numbers if number["state"] == "known"]
        none = [number for number in known if not number["wrong"] and number["said"] in NOTHING]
        lines = [Meant(number) for number in known if number not in none]
        if none:
            titles = ", ".join(number["title"][:1].lower() + number["title"][1:] for number in none)
            lines.append(Stack(Drawing(1, lambda page, x, y, wide, tall: page.line([(x, y), (x + wide, y)], 1)), Gap(12), Words(f"Looked for, and none found: {titles}.", "note"), Gap(12)))
        return lines

    @staticmethod
    def side_by_side(lines, wide, gap=54):
        """Numbers in as many columns as fit, and none of them wider than that where there are only a few."""
        return Grid(lines, columns=max(1, int((wide + gap) // (380 + gap))), gap=gap, below=0) if lines else None

    def boxes(self, page, wide):
        """What's on the left, on the right and under both, and how wide the left is."""
        self.ask.stage = page.stage = self.stage
        seen = Stack(*[figure.draw(self.ask, models) for figure, models in self.parts], gap=30)
        lines = self.lines()
        if wide < 1000:
            under = numbers(self.ask, self.models) if self.many else self.side_by_side(lines, wide)
            return Stack(self.words, Gap(20), seen, Gap(20) if self.parts else None, under), None, None, wide
        if self.many:
            return self.words, seen, numbers(self.ask, self.models), LEFT
        if not self.parts:
            return self.words, self.side_by_side(lines, wide - LEFT - BETWEEN), None, LEFT
        room, beside = seen.tall(page, wide - LEFT - BETWEEN) - self.words.tall(page, LEFT) - 24, 0
        while beside < len(lines) and (beside < LEAST or room >= lines[beside].tall(page, LEFT)):
            room, beside = room - lines[beside].tall(page, LEFT), beside + 1
        beside = len(lines) if len(lines) - beside < 3 else beside
        return Stack(self.words, Gap(24), *lines[:beside]), seen, self.side_by_side(lines[beside:], wide), LEFT

    def tall(self, page, wide):
        left, right, under, narrow = self.boxes(page, wide)
        beside = max(left.tall(page, narrow), right.tall(page, wide - narrow - BETWEEN) if right else 0)
        tall = beside + (34 + under.tall(page, wide) if under else 0) + 26
        self.ask.stage = page.stage = ""
        return tall

    def put(self, page, x, y, wide):
        page.line([(x, y), (x + wide, y)], 1.5)
        left, right, under, narrow = self.boxes(page, wide)
        y += 26
        left.put(page, x, y, narrow)
        if right:
            right.put(page, x + narrow + BETWEEN, y, wide - narrow - BETWEEN)
        if under:
            down = y + max(left.tall(page, narrow), right.tall(page, wide - narrow - BETWEEN) if right else 0) + 34
            under.put(page, x, down, wide)
        self.ask.stage = page.stage = ""


def numbers(ask, models):
    """The numbers of several models side by side, the way every page shows them."""
    return every(ask.look)["numbers"].draw(ask, models) if any(number["state"] == "known" for model in models for number in model.numbers) else None


def lacking(ask):
    """The stages with nothing to show, and why. That one was left out can be worth knowing as well."""
    whys = {}
    for stage, why in ask.lacking:
        whys.setdefault(why, []).append(joined.named(stage))
    lines = [Stack(Words(", ".join(stages), "label"), Words(why[:1].upper() + why[1:] + ".", "note"), Gap(14)) for why, stages in sorted(whys.items(), key=lambda pair: len(pair[1]))]
    return Stack(Words("Nothing to show for", "figure", "type"), Gap(14), Grid(lines, least=400, gap=54, below=0))
