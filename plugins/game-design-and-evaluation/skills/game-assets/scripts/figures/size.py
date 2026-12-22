"""How big it is, beside something everybody knows the size of. For any number of models: all on one floor and at one scale for as long as the smallest can still be seen beside the
largest, and from there on in shelves, from what fits between two fingers to what's bigger than a house, each at a scale of its own."""
import math

from paper import Box

from . import figure
from .kit import Drawing, Gap, Stack, bounds, feel, heading, stand
from .numbers import across, fitting, introduced, pointing, seen_from, shortened
from .outlines import KNOWN, outline

LEVEL = 4  # degrees up from which a few models are seen, so that how tall they are can be read off
FEW, NAMED = 8, 40  # up to so many get a picture of their own for this, straight on, and up to so many have their size and name under them
APART = ((3, 40.0), (FEW, 14.0), (10**9, 0.0))  # how many times as large as the smallest the largest may be, for so many models at one scale
# How large something is by what you'd do with it, up to so many metres along its longest side, and what stands beside it.
CLASSES = ((0.06, "Between two fingers", "coin"), (0.30, "In one hand", "mug"), (1.0, "In both arms", "bottle"), (2.5, "As big as you", "person"), (8.0, "As big as a car or a room", "person"),
           (30.0, "As big as a house", "person"), (math.inf, "Bigger than a house", "person"))


@figure("size", "How big it is", "at its true size beside a person, or beside something smaller or larger that everybody knows, for one model or for any number of them", stages=("blocking",), numbers=(),
        live=pointing)
def size(ask, models):
    longest = [max(model.size) for model in models]
    title = "How big it is" if len(models) == 1 else "How big they are"
    if max(longest) / min(longest) <= next(apart for many, apart in APART if len(models) <= many) or len({class_of(long) for long in longest}) == 1:
        tallest = max(max(model.size[2], 0.5 * max(model.size)) for model in models)
        thing = "person" if tallest > 0.55 else min(KNOWN, key=lambda name: abs(math.log(KNOWN[name][0] / tallest)))
        return Stack(heading(title, "Everything here is at one scale."), Gap(30), Shelf(models if len(models) <= FEW else rising(models), thing, len(models), seen_from(ask), alone=True))
    shelves = {}
    for model in rising(models):
        shelves.setdefault(class_of(max(model.size)), []).append(model)
    parts = []
    for most, says, thing in CLASSES:
        if some := shelves.get(most):
            parts += [Gap(40), Drawing(54, label(says, some)), Shelf(some, thing, len(models), seen_from(ask))]
    return Stack(heading(title, "Each shelf has a scale of its own."), *parts)


def class_of(long):
    return next(most for most, _, _ in CLASSES if long <= most)


def rising(models):
    return sorted(models, key=lambda model: max(model.size[2], 0.35 * max(model.size)))


def label(says, some):
    """What a shelf holds, over it."""

    def draw(page, x, y, wide, tall):
        begins = page.words(says, x, y + 28, "label", "type") + 18
        low, high = (edge(some, key=lambda model: model.size[2]).tall for edge in (min, max))
        reach = f"from {low} to {high}" if low != high else f"{'both' if len(some) == 2 else 'all'} {low}"
        told = f"{len(some)}, {reach} tall" if len(some) > 1 else f"{low} tall"
        page.words(told, x + begins, y + 28, "note", size=fitting(page, [told], "note", wide - begins))

    return draw


class Shelf(Box):
    """Models at one scale, in as many rows as it takes, with something beside them that everybody knows the size of. all_: how many models there are on the whole page, which
    settles how much room each may take. alone: whether this is the only shelf."""

    def __init__(self, models, thing, all_, view, alone=False):
        self.models, self.thing, self.all, self.named, self.straight = models, thing, all_, all_ <= NAMED, all_ <= FEW
        self.view = (view[0], LEVEL) if self.straight else view
        self.most = 500 if alone and self.straight else 280 if all_ <= 20 else 220 if self.named else 150
        self.gap = 40 if all_ <= FEW else 26 if self.named else 16
        self.boxes = [self.box(model) for model in models]

    def box(self, model):
        return bounds(model.outline, *self.view, self.far(model))

    def far(self, model):
        return 0.0 if self.straight else feel(model)

    def label(self, page, model):
        """How much room the words under a model take. A long name is cut before it pushes the others away."""
        return min(max(across(page, model.tall, "label"), across(page, model.name, "note")), 190) if self.named else 0

    def rows(self, page, wide):
        """How many units a metre gets, and the rows, each as [(how much room it takes, a model and its box, or nothing for the thing everybody knows)]."""
        most = self.most * (1 if wide > 1000 else 0.72)
        long = outline(self.thing)[1] * KNOWN[self.thing][0]
        labels = [(across(page, KNOWN[self.thing][1], "note"), long, None)] + [(self.label(page, model), box[2] - box[0], (model, box)) for model, box in zip(self.models, self.boxes)]
        tallest = max(KNOWN[self.thing][0], *(box[3] for box in self.boxes))
        full = min(most / tallest, 0.86 * wide / max(across_ for _, across_, _ in labels))

        def rowed(unit):
            rows, used = [[]], 0.0
            for words, across_, what in labels:
                room = max(words, across_ * unit)
                if rows[-1] and used + room > wide:
                    rows, used = [*rows, []], 0.0
                rows[-1].append((room, what))
                used += room + self.gap
            return rows

        rows = rowed(full)
        for share in (0.88, 0.76, 0.64, 0.52) if self.straight else (0.95, 0.9, 0.85):  # rather a little smaller than a few in a row of their own
            if len(rows) == 1 or not self.straight and sum(room for room, _ in rows[-1]) > 0.3 * wide:
                break
            fewer = rowed(full * share)
            if len(fewer) < len(rows) and (not self.straight or len(fewer) == 1):
                return full * share, fewer
        return full, rows

    def spans(self, unit, row):
        """How far a row reaches over its floor and under it."""
        boxes = [what[1] for _, what in row if what]
        over = max([box[3] for box in boxes] + [KNOWN[self.thing][0] for _, what in row if not what])
        return over * unit, max([-min(box[1], 0) for box in boxes] + [0]) * unit

    def tall(self, page, wide):
        unit, rows = self.rows(page, wide)
        return sum(sum(self.spans(unit, row)) + (96 if self.named else 40) for row in rows)

    def put(self, page, x, y, wide):
        unit, rows = self.rows(page, wide)
        for i, row in enumerate(rows):
            over, low = self.spans(unit, row)
            floor, spare = y + over, wide - sum(room for room, _ in row) - self.gap * (len(row) - 1)
            between = spare / max(len(row) - 1, 1)
            full = (i < len(rows) - 1 or spare < 0.12 * wide) and between < 0.1 * wide
            spread = spare / len(row) if len(rows) == 1 and self.straight else between if full else 0  # a full row reaches from edge to edge, and one with holes in it stands at the left
            at = x + (spread / 2 if len(rows) == 1 and self.straight else 0)
            page.line([(x, floor), (x + wide, floor)], 1.5, "line", z=-1)
            for room, what in row:
                self.stand(page, what, at + room / 2, floor, floor + low, room, unit)
                at += room + self.gap + spread
            y = floor + low + (96 if self.named else 40)

    def stand(self, page, what, middle, floor, foot, room, unit):
        if what is None:
            rings, long = outline(self.thing)
            tall, says = KNOWN[self.thing]
            page.shape([[(middle + (a - long / 2) * tall * unit, floor - b * tall * unit) for a, b in ring] for ring in rings], "soft", fade=0.55, z=1)
            if self.named:
                page.words(says, middle, foot + 40, "note", align="middle")
            return
        model, (left, _, right, top) = what
        stand(page, model, middle - (left + right) / 2 * unit, floor, unit, *self.view, self.far(model), says=introduced(model), shade=max(right - left, top) * unit > 60)
        if self.named:
            page.words(model.tall, middle, foot + 40, "label", align="middle")
            if self.all > 1:
                page.words(shortened(page, model.name, "note", max(room, 60), 1)[0], middle, foot + 70, "note", align="middle")
