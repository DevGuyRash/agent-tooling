"""Where it all goes: a field for everything the models take together, and in it for each of them as much room as is its share."""
import math

from figures import figure
from figures.kit import Drawing, Gap, Grid, Stack, Words, heading
from figures.numbers import bar, large_enough, little, pointing, seen_from, shortened, told_apart, total

LEAST = 4
SMALL = {True: (96, 64), False: (104, 92)}  # units that the shorter side of a place has at least, among a few models and among many, on a wide page and on a phone's. Whoever would get less
# is counted with the others
OTHERS = 150  # units that those have across at least
MOST = 24  # places of their own that anybody still looks at


@figure("budget", "Where it all goes", "each model with as much room as it takes of all the triangles, and of all the texture memory, so that it shows where saving pays",
        needs=lambda ask, models: "" if len(models) >= LEAST and measures(models) else f"it takes {LEAST} models or more that don't all weigh the same", live=pointing)
def budget(ask, models):
    fields = [Stack(Words(f"{row[0]['title']}, {total(row)} all together", "label", "type"), Gap(14), Drawing(lambda wide: wide * 0.8, field(ask, models, row))) for row in measures(models)]

    return Stack(heading("Where it all goes", "Each has as much room as it takes of the whole."), Gap(30), Grid(fields, least=600, gap=44))


def measures(models):
    """What adds up and isn't shared out evenly: triangles and texture memory."""
    return [row for row in told_apart(models)[0] if row[0]["name"] in ("triangles", "memory") and total(row)]


def field(ask, models, row):
    """Draws the places of a field, the largest first and each under a bar in the colour of how heavy it is, and beside them everybody who would get too small a place, all in one."""
    shares = sorted(((number["amount"] or 0, k) for k, number in enumerate(row)), key=lambda pair: -pair[0])
    whole, view = sum(value for value, _ in shares), seen_from(ask)

    def draw(page, x, y, wide, tall):
        own, places, part = [(value, k) for value, k in shares if value > 0][:MOST], [], 0.0
        while own:
            part = 1.0 if len(own) == len(models) else min(sum(value for value, _ in own) / whole, 1 - OTHERS / wide)
            places = squares([value for value, _ in own], x, y, wide * part, tall)
            if min(min(place[2:]) for place in places) >= SMALL[page.wide > 1000][len(models) > 40]:
                break
            own.pop()
            part = 0.0
        for (value, k), (left, top, across, high) in zip(own, places):
            page.panel(left + 3, top + 3, across - 6, high - 6, "ink", corner=6, fade=0.10, z=0)
            page.panel(left + 17, top + 13, across - 34, 5, bar(page, row[k]), corner=2.5)
            tile(page, models[k], view, f"{value / whole:.0%}", left + 3, top + 15, across - 6, high - 18)
        if len(own) < len(models):
            some = shares[len(own):]
            says = f"{len(some)} other{'s' * (len(some) != 1)}: {sum(value for value, _ in some) / whole:.0%}" if own else f"Nobody takes more than {math.ceil(100 * some[0][0] / whole)}%"
            others(page, [models[k] for _, k in some], view, says, x + wide * part + 3, y + 3, wide * (1 - part) - 6, tall - 6)

    return draw


def others(page, models, view, says, x, y, wide, tall):
    """Everybody who has no place of their own, in the one they have together."""
    page.panel(x, y, wide, tall, "ink", fade=0.08)
    said = Words(says, "label", most=3)
    said.put(page, x + 14, y + 12, wide - 24)
    top = said.tall(page, wide - 24) + 22
    size = max(size for size in range(8, 97) if size == 8 or int((wide - 20) // size) * int((tall - top - 8) // size) >= len(models))
    across = max(1, int((wide - 20) // size))
    if size >= 14:
        for i, model in enumerate(models):
            little(page, model, view, x + 10 + (i % across + 0.5) * size, y + top + (i // across + 1) * size, size * 0.9, size * 0.86)


def tile(page, model, view, share, x, y, wide, tall):
    """One place: the model in it, as large as it fits, and its share."""
    size, small = large_enough(page, min(40, tall * 0.22, wide * 0.24)), large_enough(page, 18)
    page.words(share, x + 14, y + 8 + size, "figure", size=size)
    named = tall > 150 and wide > 130
    if named:
        page.words(shortened(page, model.name, "note", wide - 28, 1, small)[0], x + 14, y + tall - 14, "note", "ink", size=small)
    floor = tall - (44 if named else 14)
    little(page, model, view, x + wide / 2, y + floor, wide * 0.84, floor - size - 22)


def squares(values, x, y, wide, tall):
    """Shares a field out, as (left, top, across, down) for each value, the largest first, with places as nearly square as they come. After Bruls, Huizing and van Wijk's
    'Squarified Treemaps'."""
    out, scale, left = [], wide * tall / sum(values), list(values)
    while left:
        short = min(wide, tall)
        many, best = 1, None
        while many <= len(left):
            deep = sum(left[:many]) * scale / short
            worst = max(max(deep / (value * scale / deep), value * scale / deep / deep) for value in left[:many])
            if best is not None and worst > best:
                break
            best, many = worst, many + 1
        some, left = left[: many - 1], left[many - 1 :]
        deep, at = sum(some) * scale / short, 0.0
        for value in some:
            long = value * scale / deep
            out.append((x, y + at, deep, long) if wide >= tall else (x + at, y, long, deep))
            at += long
        x, y, wide, tall = (x + deep, y, wide - deep, tall) if wide >= tall else (x, y + deep, wide, tall - deep)
    return out
