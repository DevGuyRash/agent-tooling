"""Every model by its name, on one wall. The heaviest come first, and each stands on a bar that says how heavy it is, so the ones to do something about stand out without reading a word.

In a browser the wall answers: a model can be found by its name, all of them can be put in order or spread out by any number, and those that are picked stand side by side."""
from pathlib import Path

from paper import Box
from paper import type as letters

from compare import cards
from figures import Live, figure
from figures.kit import Gap, Stack, Words, heading
from figures.numbers import bar, beside, comes_out, cut, large_enough, little, longest, seen_from, shortened, told_apart

HERE = Path(__file__).resolve().parent
LONG = 0.62  # how long the longest bar is, as a share of a place: as wide as the narrowest of them, so that all bars share one measure
TOOLS = 214  # units that what a browser puts over the wall takes up on a phone's page. On a wide one it stands in the heading's own line


@figure("index", "One by one", "every model by its name, the heaviest first, on a bar that says how heavy it is. In a browser they can be found, sorted, spread out by any number, picked and held side by side",
        live=lambda ask, models: Live((*cards.FILES, HERE / "index.js", HERE / "index.css"), told(ask, models), cards.pictures(ask, models)), flat=True)
def index(ask, models):
    row = weighed(models)
    says = f"The heaviest first. A bar half as long means half as {'much' if isinstance(longest(row), float) else 'many'} {row[0]['title'].lower()}." if row else ""
    return Stack(heading("One by one", says), Gap(34), Wall(ask, models, row))


def weighed(models):
    """The number that says how heavy they are, for each of them: the first one that anybody can judge and that isn't the same for all."""
    apart, alike = told_apart(models)
    return next((row for row in apart + alike if any(number["load"] is not None for number in row) and longest(row)), None)


class Wall(Box):
    """The models in rows, each on its bar and over its name. The more there are, the smaller each is, and what's wide gets a wide place."""

    def __init__(self, ask, models, row):
        order = sorted(range(len(models)), key=lambda k: -(row[k]["amount"] or 0)) if row else range(len(models))  # a drawing weighs nothing and comes last
        self.columns, self.view, self.long = ask.columns, seen_from(ask), row and longest(row)
        self.pairs = [(models[k], row and row[k]) for k in order]
        self.credits = any(map(cards.briefly, models))

    def across(self, wide):
        """How many stand in a row, if all of them are about as wide as they're tall."""
        many = len(self.pairs)
        if self.columns:
            return self.columns
        steps = ((4, many), (10, 5), (24, 6), (40, 8), (120, 10), (400, 12)) if wide > 1000 else ((2, many), (6, 2), (40, 3), (400, 4))
        return next((columns for most, columns in steps if many <= most), 16 if wide > 1000 else 5)

    def rows(self, page, wide):
        """The rows, each as [(a model, its number, how wide its place is, its name in lines)], how tall the models in it get, and how tall it is with what's written under them."""
        place = wide / self.across(wide)
        size, out, row = large_enough(page, min(25, max(14, place * 0.115))), [], []
        for model, number in self.pairs:
            across, high = comes_out(model, self.view, place * 2, place * 0.84)
            row.append((model, number, min(max(across + place * 0.14, place * 0.72), place * 2)))
            if sum(room for *_, room in row) > wide + 1 and len(row) > 1:
                out.append(row[:-1])
                row = row[-1:]
        out.append(row)
        laid = []
        for i, row in enumerate(out):
            spare = wide - sum(room for *_, room in row)
            more = spare / len(row) if i < len(out) - 1 or spare < place * 0.5 else 0  # every row but a short last one reaches from edge to edge
            some = [(model, number, room + more, Words(chr(10).join(shortened(page, model.name, "note", room + more - place * 0.1, 2, size)), "note", "ink", size=size)) for model, number, room in row]
            high = max(comes_out(model, self.view, room - place * 0.14, place * 0.84)[1] for model, _, room, _ in some)
            laid.append((some, high, high + 20 + max(name.tall(page, room - place * 0.1) for _, _, room, name in some) + size * 1.3 * (bool(self.long) + self.credits) + size * 0.2 + place * 0.16))
        return laid, place, size

    def tall(self, page, wide):
        return sum(tall for *_, tall in self.rows(page, wide)[0]) + (0 if beside(wide) else TOOLS)

    def put(self, page, x, y, wide):
        rows, place, size = self.rows(page, wide)
        y += 0 if beside(wide) else TOOLS
        for some, high, tall in rows:
            left, floor = x, y + high
            for model, number, room, name in some:
                little(page, model, self.view, left + room / 2, floor, room - place * 0.14, place * 0.84)
                at, inner = left + place * 0.05, room - place * 0.1
                name.put(page, at, floor + 16, inner)
                if self.long and number["amount"]:
                    page.panel(at, floor + 6, max(3, place * LONG * number["amount"] / self.long), 5, bar(page, number), corner=2.5)
                under = floor + 16 + name.tall(page, inner) + size * 1.05
                if made := cards.briefly(model):
                    page.words(cut(page, made, "note", inner + 1, size), at, under + size * 1.3 * bool(self.long), "note", size=size)
                if self.long and number["amount"] is not None:
                    said = f"{number['said']} {number['title'].lower()}"
                    said = number["said"] if letters.width(said, page.style("note").face, size) > inner else said
                    page.words(cut(page, said, "note", inner + 1, size), at, under, "note", size=size)
                left += room
            y += tall


# --- for a browser -----------------------------------------------------------------------------------------------------------------------


def told(ask, models):
    """What the wall has to know to answer: how many stand in a row on a wide page and on a phone's, how much room it has for its tools, and how many dots its small pictures have."""
    wall = Wall(ask, models, None)
    return dict(cards.told(ask, models), tools=TOOLS, columns=[wall.across(wide) for wide in (1408, 668)], small=cards.sharp(models)[1])
