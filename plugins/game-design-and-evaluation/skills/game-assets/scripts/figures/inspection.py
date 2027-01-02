"""A model looked over: the moments of a film that show most, each with its number and time, what it shows and why that's worth a look. inspecting.py finds them."""
from rigs.setups import MOVING, WHOLE

from . import figure
from .kit import Drawing, Gap, Grid, Picture, Stack, Words

EDGE, BETWEEN = 44, 20  # units free at the sides and between two pictures, so that they come out as large as they can
SIZE = 21  # of what's said under a picture


@figure("inspection", "", "the moments of a film round a model that show most, numbered. --inspect makes them", edge=True, alone=True, numbers=(),
        needs=lambda ask, models: "it's of one model, or of two side by side" if len(models) > 2 else "" if ask.inspected else "nobody has looked it over yet. --inspect does", settings=dict(
            columns=(0, "how many moments stand side by side. Unless you say, views of all of it are small, and up close there are three of one model or two of two versions"),
        ))
def inspection(ask, models):
    pairs, asked = len(models) > 1, ask.columns or ask.of("inspection").columns
    boxes, groups = [Gap(30), Words(ask.title, "title", "type", tag="h1"), Gap(20)], {}
    for one in ask.inspected:  # once it has begun to move, whatever is seen from close by is part of a movement
        groups.setdefault(MOVING if MOVING in groups or one["why"].startswith(MOVING) else WHOLE if one["why"].startswith(WHOLE) else "", []).append(one)
    round_ = len(groups.get(WHOLE, ()))  # in one row, or in two
    for kind, heading, says, columns in (WHOLE, "All round", "every side from as far away", 3 if pairs else max(3, round_ if round_ < 7 else (round_ + 1) // 2)), ("", "Up close", "whatever is worth a look on this one", 2 if pairs else 3), (MOVING, "In motion", "each of its movements, and what shows only there", 2 if pairs else 4):
        if some := groups.get(kind):
            if len(groups) > 1:
                boxes += [Gap(12), headed(heading, says), Gap(16)]
            boxes += [Grid([moment(ask.paper, one, ask.shape or 16 / 9, models if pairs else ()) for one in some], columns=asked or columns, gap=BETWEEN, below=20), Gap(26)]

    def draw(page, x, y, wide, tall):
        for box in boxes:
            box.put(page, x + EDGE, y, wide - 2 * EDGE)
            y += box.tall(page, wide - 2 * EDGE)

    return Drawing(lambda wide: sum(box.tall(ask.paper, wide - 2 * EDGE) for box in boxes), draw)


def headed(heading, says):
    """What a group of moments has in common, on a line that it hangs from."""
    def draw(page, x, y, wide, tall):
        page.panel(x, y, wide, 2, "ink")
        page.words(heading, x, y + 44, "figure", "type", tag="h2")
        page.words(says, x + wide, y + 42, "note", align="right")

    return Drawing(lambda wide: 52, draw)


def numbered(paper, one, name):
    """The number that --frames takes in a box, and what the picture shows."""
    number = str(one["number"])
    plate, says = SIZE * (0.62 * len(number) + 0.9), Words(name, "label", size=SIZE, most=3)

    def draw(page, x, y, wide, tall):
        foot = y + SIZE * 1.45
        page.line([(x + 1, y + 1), (x + plate, y + 1), (x + plate, foot), (x + 1, foot)], 2, "ink", closed=True)
        page.words(number, x + plate / 2, y + SIZE * 1.1, "label", "ink", SIZE, "middle")
        says.put(page, x + plate + 10, y + 1, wide - plate - 10)

    return Drawing(lambda wide: max(SIZE * 1.5, says.tall(paper, wide - plate - 10)), draw)


def moment(paper, one, shape, versions=()):
    """One picture, or that of each version side by side, with its number, what it shows, when in the film it comes and why it's worth a look."""
    name = one["name"][:1].upper() + one["name"][1:]
    pictures = [Picture(file, shape, says=f"{one['number']}: {name}") for file in one["pictures"]]
    told = [Words(model.name, "note", "soft", size=19, most=1) for model in versions]
    why = [Gap(5), Words(f"{one['why'][:1].upper()}{one['why'][1:]}, at {one['at']:.1f} s", "note", size=18, most=3)] if one["why"] and not one["why"].startswith((WHOLE, MOVING)) else []
    return Stack(Grid(pictures, columns=len(pictures), gap=6, below=0), Grid(told, columns=len(told), gap=6, below=0) if told else None, Gap(9), numbered(paper, one, name), *why)
