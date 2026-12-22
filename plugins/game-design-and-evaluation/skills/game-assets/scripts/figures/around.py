"""Every side."""
from . import figure
from .kit import SIDES, Box, Drawing, Gap, Line, Place, Stack, Words, heading, stand

ROUND = "front", "front left", "left", "back left", "back", "back right", "right", "front right"


@figure("around", "All the way round", "every side on one floor and at one scale, to read like a model sheet", stages=("modelling", "camera"), numbers=(), settings=dict(
    tall=(430, "how tall the tallest side may get, in units of a page that is 1600 wide"),
    least=(235, "how tall the sides have to be at least before one row becomes two"),
))
def around(ask, models):
    if len(models) > 1:
        return several(ask, models)
    model, told = models[0], ask.of("around")
    sides = [side for side in ask.sides or ROUND]
    line = lambda some, most=told.tall: Line([Place(model, *SIDES[side], words=side.capitalize()) for side in some], most=most, under=66)
    return Stack(heading("All the way round", "Every side is at one scale and stands on one floor."), Gap(26), Fair(line, sides, told.least), gap=6)


class Fair(Box):
    """Sides in one row, or in two or more where one would leave them small."""

    def __init__(self, line, sides, least=235):
        self.line, self.sides, self.least = line, sides, least

    def rows(self, wide):
        for many in range(1, len(self.sides) + 1):
            each = -(-len(self.sides) // many)
            if many > 1 and len(self.sides) % each and each > 3:  # rows of one length, while there's a choice
                continue
            lines = [self.line(self.sides[at : at + each]) for at in range(0, len(self.sides), each)]
            scale = min(line.fit(wide)[0] for line in lines)
            if max(line.fit(wide)[1] for line in lines) >= self.least or each <= 3:
                break
        tallest = max(place.top for line in lines for place in line.places)
        return Stack(*[self.line(self.sides[at : at + each], scale * tallest) for at in range(0, len(self.sides), each)], gap=6)  # and all at one scale

    def tall(self, page, wide):
        return self.rows(wide).tall(page, wide)

    def put(self, page, x, y, wide):
        self.rows(wide).put(page, x, y, wide)


def several(ask, models):
    """One row for each model, its sides under those of the one above."""
    sides = list(ask.sides or ("front", "front left", "left", "back", "right"))
    lines = [[Place(model, *SIDES[side], unit=1 / max(model.size)) for side in sides] for model in models]
    labels = [Stack(Words(model.name, "label", most=3), Words(model.credit, "note", most=4) if model.credit else None) for model in models]
    cells = [max(line[i].right - line[i].left for line in lines) for i in range(len(sides))]
    names, gap = 250, 30
    title = heading("All the way round", "Every model is seen from the same places.")

    def unit(wide):
        room = wide - names - gap * len(sides)
        return min(room / sum(cells), 360 / max(place.top for line in lines for place in line))

    def rows(page, wide):
        """How far each row reaches over its floor and under it, and how tall it is with the words beside it."""
        one = unit(wide)
        for line, label in zip(lines, labels):
            top, deep = max(place.top for place in line) * one, max(-min(place.foot, 0) for place in line) * one
            yield top, deep, max(top + deep, label.tall(page, names - 30))

    def height(wide):
        return title.tall(ask.paper, wide) + 26 + sum(tall + 54 for _, _, tall in rows(ask.paper, wide)) + 40

    def draw(page, x, y, wide, tall):
        title.put(page, x, y, wide)
        y += title.tall(page, wide) + 26
        one = unit(wide)
        spare = (wide - names - gap * len(sides) - sum(cells) * one) / len(sides)
        for model, line, label, (top, deep, tall) in zip(models, lines, labels, rows(page, wide)):
            label.put(page, x, y + (tall - label.tall(page, names - 30)) / 2, names - 30)
            across, floor = x + names, y + (tall - top - deep) / 2 + top
            for place, cell in zip(line, cells):
                room = cell * one + spare
                stand(page, model, across + room / 2 - (place.left + place.right) / 2 * one, floor - place.lift * one, one * place.unit, place.around, place.up)
                across += room + gap
            y += tall + 54
        across = x + names
        for side, cell in zip(sides, cells):
            room = cell * one + spare
            page.words(side.capitalize(), across + room / 2, y + 8, "note", "ink", align="middle")
            across += room + gap

    return Drawing(height, draw)
