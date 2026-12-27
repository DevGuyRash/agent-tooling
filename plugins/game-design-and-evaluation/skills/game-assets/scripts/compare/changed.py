"""What became of a thing from one version to the next: where it looks different, lit up, and those places close up in every version."""
import math

import compare
from compare.kit import OnPhone
from figures import figure
from figures.kit import SIDES, Drawing, Gap, Grid, Row, Stack, Words, bounds, heading
from figures.numbers import across, seen_from, shortened
from photo import Art, Shot, landed

GLOW = "#c2410c", "#ff6a1f", "#ffd23e"  # from what has changed a little to what has changed most
SAME = 0.004  # nobody would say that less than this of what they see has changed
EDGES = 0.025  # how much of a place has to be there in only one of two versions before anybody speaks of its outline. Copies with thinner rods come out at 0.03, blurred colours at 0.01
BARE = 0.3  # and how much of a difference has to be left without any colours before it's one of form. Bent shapes come out at 0.4 to 0.8, and blurred colours at 0.1 to 0.2


def first(ask, models, works, prints):
    """Has them held against each other, and leaves what came out on the page."""
    models = models[: compare.FEW]
    times = [1.0] + [compare.grown(models[0], model) for model in models[1:]]
    moved = [(0.0, 0.0, 0.0)] + [compare.laid_over(models[0], model, much)[1] for model, much in zip(models[1:], times[1:])]
    around, up = seen_from(ask)  # that side comes first, then all the way round and from above, and last what the first one hides
    views = [(*view, framed(models, moved, times, *view)) for view in ((around, up), *((turn, 9) for turn in range(0, 360, 45)), (around, 55), (around + 180, up))]
    ask.changed = dict(works.call("compare._differ:places", [model.file for model in models], dict(moved=moved, times=times, views=views, engine=works.engine)),
                       moved=moved, times=times, views=views, prints=[prints[model.file] for model in models])


def framed(models, moved, times, around, up, room=0.02):
    """What a picture has to hold so that every version is in it, in metres from the middle of the first one's floor."""
    boxes = []
    for model, off, much in zip(models, moved, times):
        (dx, dy), (left, foot, right, top) = landed([off], around, up)[0], (value * much for value in bounds(model.outline, around, up))
        boxes.append((left + dx, foot + dy, right + dx, top + dy))
    left, foot, right, top = (edge(sides) for edge, sides in zip((min, min, max, max), zip(*boxes)))
    room *= max(right - left, top - foot)
    return tuple(round(value, 5) for value in (left - room, foot - room, right + room, top + room))


@figure("changed", "What changed", "where versions of one thing look different, lit up, and those places close up in each of them", stages=("likeness",), first=first,
        needs=lambda ask, models: "" if 1 < len(models) <= compare.FEW else f"it takes two to {compare.FEW} versions of one thing")
def changed(ask, models):
    told, spots = ask.changed, ask.changed["spots"]
    says = lambda share: "looks the same" if share < SAME else f"looks different on {'less than 1%' if share < 0.01 else f'{share:.0%}'} of what you see"
    if len(models) == 2:
        shown = [Stack(Lit(ask, models, 1, view, spots, (0, -1)), Gap(12), Words(f"{models[1].name}, {seen_as(told['views'][view])}", "label", align="middle")) for view in (0, -1)]
        whole = Row(*shown, gap=30)
        near = [Stack(Drawing(46, title(i, spot, told["views"][spot["view"]])), Row(*[near_(ask, models, k, i) for k in (0, 1)], gap=22), gap=8) for i, spot in enumerate(spots)]
        sentence = f"{models[1].name} {says(told['share'][0])}."
        begins = heading("What changed", sentence), OnPhone(Words(sentence, "note"))
        if told["times"][1] != 1:  # which has to be said, and is too long to stand beside the heading
            begins = heading("What changed"), Words(f"{models[1].name} is {models[1].tall} tall and {models[0].name} {models[0].tall}. At the same size it {says(told['share'][0])}.", "note")
        return Stack(*begins, Gap(24), whole, spots and Gap(46), Grid(near, least=560, gap=56, below=48))
    row = Row(Lit(ask, models, 0, 0, spots, (0,)), *[Stack(Lit(ask, models, k, 0, [], (0,))) for k in range(1, len(models))], gap=26)
    sized = lambda k: says(told["share"][k - 1]) + (f" at the same size. It's {models[k].tall} tall" if told["times"][k] != 1 else "")
    names = Row(*[Stack(Words(model.name, "label"), Words(sized(k) if k else "the one the others are held against", "note", most=4)) for k, model in enumerate(models)], gap=26)
    near = [Stack(Drawing(46, title(i, spot, told["views"][spot["view"]])), Row(*[near_(ask, models, k, i, named=False) for k in range(len(models))], gap=26), gap=8) for i, spot in enumerate(spots)]
    sentence = f"Lit up where they look different from {models[0].name}."
    return Stack(heading("What changed", sentence), OnPhone(Words(sentence, "note")), Gap(24), row, Gap(14), names, spots and Gap(40), *[box for one in near for box in (one, Gap(36))][:-1])


def seen_as(view):
    """From where something is seen, in words."""
    around, up, _ = view
    side = min((name for name, (_, high) in SIDES.items() if high == 4), key=lambda name: abs((SIDES[name][0] - around + 180) % 360 - 180))
    return "from above" if up > 40 else f"seen from the {side}"


def title(i, spot, view):
    """The number of a place, as on the pictures of the whole, what it is that differs there, and from where it's seen."""
    side = seen_as(view)

    def draw(page, x, y, wide, tall):
        mark(page, x + 17, y + 20, i)
        less = min(1.0, (wide - 60) / (across(page, about(spot), "label") + across(page, side, "note")))  # some letters are wide, and a phone's page isn't
        at = x + 46 + page.words(about(spot), x + 46, y + 29, "label", size=page.style("label").size * less)
        page.words(side, at + 12, y + 29, "note", size=page.style("note").size * less)

    return draw


def about(spot):
    """What it is that differs at a place: its outline, where one version has something and the other nothing, its form, where it still differs without its colours, and those."""
    form = spot["bare"] / max(spot["own"], 1e-9)
    return "Its " + " and ".join((["outline"] * (spot["edges"] > EDGES) + ["form"] * (form > BARE) + ["colours"] * (form < 0.75))[:2])


def mark(page, x, y, i):
    page.disc(x, y, 34, "ink", z=3)
    page.words(str(i + 1), x, y + 8.5, "label", "ground", size=24, align="middle", z=99)  # where page.legible() leaves its colour alone, since it stands on the disc and not on the ground


class Lit(Drawing):
    """A version from one side: the first as it is, and any other in grey, lit up where it looks different from the first. Rings show where the close-ups are. beside: the views of the pictures in its row,
    which all leave as much room as the rings of any of them need over it and under it, so that none runs through words."""

    MOST, LEAST = 620, 24  # units: how tall a picture gets, and how far a ring reaches at least

    def __init__(self, ask, models, k, view, spots, beside=()):
        told = self.told = ask.changed
        self.beside = beside
        around, up, (left, foot, right, top) = told["views"][view]
        if k:
            source = Art("compare._differ:lit", models[k].file, dict(first=models[0].file, moved=told["moved"][k], times=told["times"][k], around=around, up=up, frame=(left, foot, right, top), dim="#d3d7dd",
                                                                    glow=GLOW, stamp=told["prints"][0]))
        else:
            source = Shot(models[0].file, around, up, (left, foot, right, top), floor="")

        def draw(page, x, y, wide, tall):
            unit = self.unit(view, wide)
            y += self.room(wide)[0]
            begin = x + (wide - (right - left) * unit) / 2
            page.picture(source, begin, y, (right - left) * unit, (top - foot) * unit, called=(f"changed {seen_as(told['views'][view])}", models[k].name), says=f"{models[k].name}, " + (f"lit up where it looks different from {models[0].name}" if k else "as it is"))
            for i, (at, high, size) in self.rings(spots, view, unit):
                px, py = begin + (at - left) * unit, y + (top - high) * unit
                page.line([(px + size * math.cos(turn / 32 * math.pi), py + size * math.sin(turn / 32 * math.pi)) for turn in range(64)], 2.5, "ink", closed=True, z=3)
                mark(page, px + size * 0.72, py - size * 0.72, i)

        super().__init__(lambda wide: (top - foot) * self.unit(view, wide) + sum(self.room(wide)), draw)

    def unit(self, view, wide):
        """How many units a metre gets."""
        left, foot, right, top = self.told["views"][view][2]
        return min(wide / (right - left), self.MOST / (top - foot))

    def rings(self, spots, view, unit):
        """Those of these places that can be seen from there, as (which it is, (how far along and how far up its ring lies in metres, how far that reaches in units))."""
        for i, spot in enumerate(spots):
            if spot["seen"][view]:
                yield i, (*landed([tuple(spot["point"])], *self.told["views"][view][:2])[0], max(self.LEAST, spot["reach"] * unit))

    def room(self, wide):
        """How far the rings of this row reach over their pictures, with their numbers, and under them."""
        over = under = 0.0
        for view in self.beside:
            (_, foot, _, top), unit = self.told["views"][view][2], self.unit(view, wide)
            for _, (_, high, size) in self.rings(self.told["spots"], view, unit):
                over, under = max(over, max(size, 0.72 * size + 18) - (top - high) * unit), max(under, size - (high - foot) * unit)
        return over, under


def near_(ask, models, k, i, named=True):
    """A place close up in one version, as through a magnifying glass. i: which of the places it is."""
    spot = ask.changed["spots"][i]
    around, up, _ = ask.changed["views"][spot["view"]]
    (dx, dy), = landed([ask.changed["moved"][k]], around, up)
    (x_, y_), reach, times = spot["at"], spot["reach"], ask.changed["times"][k]
    shot = Shot(models[k].file, around, up, tuple(round(value / times, 6) for value in (x_ - reach - dx, y_ - reach - dy, x_ + reach - dx, y_ + reach - dy)), floor="")

    def draw(page, x, y, wide, tall):
        size = min(wide, 330)
        left = x + (wide - size) / 2 if not named else x
        page.disc(left + size / 2, y + size / 2, size, "ink", fade=0.10, z=0.5)
        page.picture(shot, left, y, size, size, corner=size / 2, says=f"{models[k].name}, close up", called=(f"changed {i + 1}", models[k].name))
        if named:
            page.words(shortened(page, models[k].name, "note", size, 1)[0], left + size / 2, y + size + 34, "note", align="middle")

    return Drawing(lambda wide: min(wide, 330) + (44 if named else 0), draw)
