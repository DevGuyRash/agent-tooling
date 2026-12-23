"""How heavy a whole collection is: every model stands over its own number, on top of those that are as heavy. What's usual makes a hill, and who stands apart is the one to look at."""
import math

from figures import figure
from figures.kit import Drawing, Gap, Stack, heading
from figures.numbers import across, cut, grade, judged, little, placing, pointing, seen_from, summed, told_apart

LEAST = 7  # fewer than that make no hill
FULL = 780, 940  # units that the tallest pile may take up, on a wide page and on a phone's


@figure("spread", "How heavy they are", "every model over the number that says how heavy it is, so that it shows what's usual and who stands apart",
        needs=lambda ask, models: "" if heavy(models) else f"it takes {LEAST} models or more, and a number that somebody can judge", live=pointing)
def spread(ask, models):
    row = heavy(models)
    pairs = sorted(((number["amount"], k) for k, number in enumerate(row) if number["amount"] is not None))
    place, edges, more, view = placing([value for value, _ in pairs]), judged(row) if len({model.role for model in models}) == 1 else None, summed(row), seen_from(ask)
    lines = [place(min(max(edge, pairs[0][0]), pairs[-1][0])) for edge in edges or ()]

    def piles(wide):
        """How large each can be so that the tallest pile still fits, and where everybody stands, as (how many along, how many up, which model)."""
        low, high = 6.0, min(wide / 5, 150)
        for _ in range(18):
            size = (low + high) / 2
            low, high = (size, high) if max(up for _, up, _ in piled(size, wide)) + 1 <= FULL[wide < 1000] / size else (low, size)
        return low, piled(low, wide)

    def piled(size, wide):
        columns, many, out = max(1, int(wide / size)), {}, []
        middle = lambda at: (wide % size / 2 + (at + 0.5) * size) / wide
        zones = [sum(middle(at) >= line for line in lines) for at in range(columns)]
        for value, k in pairs:
            at, zone = min(columns - 1, int(place(value) * columns)), sum(place(value) >= line for line in lines)
            if zone in zones:  # whoever is just past a line stands past it, and not over what lies before it
                at = min((one for one in range(columns) if zones[one] == zone), key=lambda one: abs(one - at))
            out.append((at, many.get(at, 0), k))
            many[at] = many.get(at, 0) + 1
        return out

    def tall(wide):
        size, some = piles(wide)
        return (max(up for _, up, _ in some) + 1) * size

    def draw(page, x, y, wide, high):
        size, some = piles(wide)
        floor, spare = y + tall(wide), wide % size / 2
        for at, up, k in sorted(some, key=lambda one: -one[1]):
            little(page, models[k], view, x + spare + (at + 0.5) * size, floor - up * size - size * 0.04, size * 0.94, size * 0.92)
        page.line([(x, floor + 4), (x + wide, floor + 4)], 1.5)
        ends = x - 100
        for value in ticks(pairs[0][0], pairs[-1][0]):
            at = x + place(value) * wide
            page.line([(at, floor + 4), (at, floor + 12)], 1.5)
            text = short(value)
            half = across(page, text, "note") / 2
            middle = min(max(at, x + half), x + wide - half)
            if middle - half > ends + 10:  # a mark without a number is better than two numbers in one
                ends = page.words(text, middle, floor + 38, "note", align="middle") / 2 + middle
        marks = [pairs[0][0], *(min(max(edge, pairs[0][0]), pairs[-1][0]) for edge in edges), pairs[-1][0]] if edges else []
        for (start, stop), colour in zip(zip(marks, marks[1:]), (grade(0.2), grade(0.5), grade(0.9))):
            begin, long = x + place(start) * wide, (place(stop) - place(start)) * wide
            if long > 3:
                page.panel(begin, floor + 54, long - 3, 7, colour.replace("grade", "scale"), corner=3.5)
        if more:
            more(page, x, floor + 100, wide)
        for (value, k), align, at in ((pairs[0], "left", x), (pairs[-1], "right", x + wide)):
            page.words(cut(page, f"{'Lightest' if align == 'left' else 'Heaviest'}: {models[k].name}, {row[k]['said']}", "note", wide / 2 - 20), at, floor + 140, "note", align=align)

    return Stack(heading("How heavy they are", f"Each stands over the number of its {row[0]['title'].lower()}."), Gap(30), Drawing(lambda wide: tall(wide) + 150, draw))


def heavy(models):
    """The first number that somebody can judge and that isn't the same for all, for every model."""
    if len(models) < LEAST:
        return None
    return next((row for row in told_apart(models)[0] if sum(number["load"] is not None for number in row) >= LEAST and len({number["amount"] for number in row}) > 2), None)


def ticks(low, high):
    """Round numbers between two others: every tenfold where they lie far apart, or else a few in even steps."""
    low = max(low, 1e-9)
    if high / low > 30:
        return [10.0**p for p in range(math.ceil(math.log10(low)), math.floor(math.log10(high)) + 1)]
    step = 10 ** math.floor(math.log10(max(high - low, 1e-9)))
    step *= next(by for by in (0.1, 0.2, 0.25, 0.5, 1, 2) if (high - low) / (step * by) <= 7)
    return [step * i for i in range(math.ceil(low / step), math.floor(high / step) + 1)]


def short(value):
    return f"{value / 1e6:g} million" if value >= 1e6 else f"{value:,.0f}" if value >= 10 else f"{value:g}"
