"""What became of a whole set of things from their first version to their last: a strip for each number, and on it every thing as far to the left as it lost, or to the right as it gained. A sum
goes by the heaviest of them. This shows whether all of them went the same way."""
import math

import compare
from compare.facing import face
from compare.kit import headed
from compare.tape import SAID
from figures import figure
from figures.kit import Drawing, Gap, Stack, Words
from figures.numbers import NAMES, across, beside, little, pointing, seen_from, told_apart

MARKS = ((1, "the same"), (1 / 10, "a tenth"), (10, "10 times"), (1 / 100, "a hundredth"), (100, "100 times"), (1 / 2, "half"), (2, "twice"))  # those that say most first
FARTHEST = 9.0  # doublings after which it goes no farther out


@figure("moved", "What became of them", "for several things in the same versions: a strip for each number, with every thing where it went from the first version to the last", live=pointing, first=face,
        needs=lambda ask, models: "" if len(both(models)) > 2 else "it takes three things or more, each in the same two versions")
def moved(ask, models):
    every, view = both(models), seen_from(ask)
    apart, _ = told_apart([model for ends in every.values() for model in ends])
    strips = [Strip(row, [ends[1] for ends in every.values()], view) for name in SAID for row in apart if row[0]["name"] == name and any(map(told, row))]
    versions = list(dict.fromkeys(version for some in compare.sets(models).values() for version in some))
    return Stack(headed("What became of them", f"“{versions[-1]}” held against “{versions[0]}”, thing by thing. What got lighter stands to the left, and what got heavier to the right."), Gap(26), *strips)


def both(models):
    """Each thing's first and last version, for those that have both."""
    things = compare.sets(models)
    versions = list(dict.fromkeys(version for some in things.values() for version in some))
    return {thing: (some[versions[0]], some[versions[-1]]) for thing, some in things.items() if versions[0] in some and versions[-1] in some}


def told(number):
    """Whether it's known how much a number is. None at all is an answer too."""
    return number["amount"] is not None or number["said"] in ("none", "–")


class Strip(Drawing):
    """One number. row: it for the first and the last version of each thing in turn. models: the last versions, which are the ones that are shown. A thing whose number nobody could
    work out isn't on it."""

    def __init__(self, row, models, view):
        known = [(ends, model) for ends, model in zip(zip(row[::2], row[1::2]), models) if all(map(told, ends))]
        self.name, self.title, self.models, self.view = row[0]["name"], row[0]["title"], [model for _, model in known], view
        self.steps = [self.step(*ends) for ends, _ in known]
        models = self.models
        self.most = max([1.6] + [abs(step) for step in self.steps if abs(step) < math.inf])
        less, more = (sum(one for one in map(way, self.steps)) for way in (lambda step: step < 0, lambda step: step > 0))
        parts = [f"{'less' if self.name in ('memory', 'file') else 'fewer'} in {less}" * bool(less), f"more in {more}" * bool(more), f"the same in {len(models) - less - more}" * (less + more < len(models))]
        self.said = ", ".join(filter(None, parts))
        super().__init__(self.high, self.draw)

    @staticmethod
    def step(before, after):
        """How many doublings a number grew by, or shrank by where that's less than nothing. Without end where there was none before, or is none now."""
        a, b = before["amount"] or 0, after["amount"] or 0
        if a == b:
            return 0.0
        return math.inf if not a else -math.inf if not b else max(-FARTHEST, min(FARTHEST, math.log2(b / a)))

    def placed(self, wide):
        """Where everybody stands, as (how far along, on which level, which of them), how large they are, and how many levels there are."""
        room = wide - beside(wide)
        size = max(30.0, min(92.0 if wide > 1000 else 70.0, room / (len(self.models) ** 0.72 * 2.2)))
        out, ends, first = [], [], {}
        for step, i in sorted((step, i) for i, step in enumerate(self.steps)):
            along = self.at(step, room, size)
            if abs(step) == math.inf:  # these have no place of their own, so they stand two and two, up to the edge
                k = first[step] = first.get(step, -1) + 1
                along += (k if step < 0 else k - self.steps.count(step) + 1) // 2 * size
            level = next((k for k, end in enumerate(ends) if along - end >= size * 0.96), len(ends))
            ends[level : level + 1] = [along]
            out.append((along, level, i))
        return out, size, len(ends)

    def at(self, step, room, size):
        """How far along the strip a change lies. What had none before or has none now stands at its very ends."""
        endless = max(self.steps.count(math.inf), self.steps.count(-math.inf))
        half, edge = room / 2, size * (0.55 + (endless + 1) // 2 + 0.2 * bool(endless))
        return half + math.copysign(half - size * 0.55, step) if abs(step) == math.inf else half + step / self.most * (half - edge)

    def high(self, wide):
        _, size, levels = self.placed(wide)
        return (0 if beside(wide) else 60) + max(levels * size * 0.94 + 74, 118) + 22

    def draw(self, page, x, y, wide, tall):
        left, (placed, size, levels) = beside(wide), self.placed(wide)
        page.line([(x, y), (x + wide, y)], 1.5)
        title = page.words(self.title, x, y + 42, "label")
        if left:
            Words(self.said, "note", most=3).put(page, x, y + 56, NAMES - 44)
        else:
            page.words(self.said, x + title + 14, y + 42, "note")
        x, room, top = x + left, wide - left, y + (18 if left else 66)
        floor, middle = top + max(levels * size * 0.94, 50) + 6, x + room / 2
        page.panel(x, top, room / 2 - 2, floor - top, "scale0", corner=8, fade=0.18, z=0)
        page.panel(middle + 2, top, room / 2 - 2, floor - top, "scale3", corner=8, fade=0.18, z=0)
        taken = []
        for sign, words in (-1, "none any more"), (1, "none before"):
            if sign * math.inf in self.steps:
                long = across(page, words, "note")
                page.words(words, x if sign < 0 else x + room, floor + 27, "note", align="left" if sign < 0 else "right")
                taken.append((x, x + long) if sign < 0 else (x + room - long, x + room))
        for share, words in MARKS:
            if abs(math.log2(share)) <= self.most:
                at, half = x + self.at(math.log2(share), room, size), across(page, words, "note") / 2 + 8
                if share != 1:
                    page.line([(at, top), (at, floor)], 1.5, dash=(4, 6), z=0)
                if all(at + half < begins or at - half > ends for begins, ends in taken):  # a line that has no room for its words goes without them
                    page.words(words, at, floor + 27, "note", align="middle")
                    taken.append((at - half, at + half))
        for along, level, i in placed:
            little(page, self.models[i], self.view, x + along, floor - level * size * 0.94 - 4, size * 0.9, size * 0.86)
