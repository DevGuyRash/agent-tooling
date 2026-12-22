"""Any number of models side by side: who has the least and the most of everything, and which facts tell them apart. Plain Python."""
import math
from typing import NamedTuple

from .fact import FACTS, Known

# How much of a difference counts as one step, for whatever isn't measured in doublings.
STEPS = {"share": 0.1, "degrees": 10}
# And for what is, how little of it is as good as none, so that nothing against a trifle isn't a thousandfold.
TRIFLE = {"count": 1, "dots": 1, "dots a metre": 1, "metres": 1e-3, "square metres": 1e-4, "cubic metres": 1e-6}


class Row(NamedTuple):
    """One fact for every model, in their order."""

    name: str
    known: list  # a Known for each. One that couldn't be opened has nothing but the reason
    least: "int | None"  # which model has the least, None where they're all alike or it isn't that sort of number
    most: "int | None"
    steps: float  # how far apart they are. One step is a doubling, a tenth of the whole, 10 degrees, or simply another word


def side_by_side(found):
    """A row for each fact any of them was asked for."""
    names = dict.fromkeys(name for one in found for name in one.known)
    return [_row(name, [one.known.get(name) or Known(said="?", note=one.error, state="unknown") for one in found]) for name in names]


def _row(name, known):
    values = [one.value for one in known]
    numbers = [(value, i) for i, value in enumerate(values) if isinstance(value, (int, float)) and not isinstance(value, bool)]
    if len(numbers) > 1 and min(numbers)[0] != max(numbers)[0]:
        (low, least), (high, most) = min(numbers), max(numbers)
        return Row(name, known, least, most, _apart(low, high, FACTS[name].unit))
    if len(numbers) == len(values):
        return Row(name, known, None, None, 0.0)
    lists = [value for value in values if isinstance(value, list) and all(isinstance(one, (int, float)) for one in value)]
    if len(lists) == len(values) and len({len(value) for value in lists}) == 1:  # such as three sides
        return Row(name, known, None, None, max((_apart(min(some), max(some), FACTS[name].unit) for some in zip(*lists)), default=0.0))
    return Row(name, known, None, None, float(any(value != values[0] for value in values)))


def _apart(low, high, unit):
    if unit in STEPS:
        return (high - low) / STEPS[unit]
    return min(math.log2(1 + (high - low) / (min(abs(low), abs(high)) + TRIFLE.get(unit, 0.01))), 10.0)


def differ(found, most=6):
    """The facts that tell these models apart, the furthest first. Where two weigh the same, whichever comes first on the list."""
    rows = [row for row in side_by_side(found) if row.steps > 0.05]
    return sorted(rows, key=lambda row: -row.steps)[:most]
