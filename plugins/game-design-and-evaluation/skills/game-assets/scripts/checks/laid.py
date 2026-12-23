"""What is wrong with how a page is laid out, found without drawing it. Plain Python."""

import itertools
import math

import asking
import laying
from photo import Shot


def wrong(page, many=1):
    """Everything that nobody should have to see, a sentence for each. many: how many models are on it, since the names in a photograph of a crowd may be small, and stand in a list as well."""
    if not math.isfinite(page.tall) or not 0 < page.tall < 400_000:
        yield f"the page is {page.tall} units tall"
        return
    off, hits = faults(page)
    yield from (f"{text!r} runs off the page" for text in off)
    yield from (f"{one!r} lies on {other!r}" for one, other in hits)
    yield from (f"a line {thick:g} thick runs through {text!r}" for text, thick in crossed(page))
    least = 9 if page.wide > 1000 or many > asking.MANY else 14  # a phone shows it at half its size
    for mark in page.marks:
        if not all(math.isfinite(value) for name in ("x", "y", "wide", "tall") if isinstance(value := getattr(mark, name, 0), (int, float))):
            yield f"{mark.kind} lies nowhere"
        elif mark.kind == "words" and mark.size < least:
            yield f"{mark.text[:60]!r} is {mark.size:.1f} units large, which is too small to read"
        elif mark.kind == "picture" and isinstance(mark.source, Shot) and not mark.cut and (mark.x < -2 or mark.x + mark.wide > page.wide + 2):
            yield f"the picture of {mark.says!r} runs off the page"
    if page.wide > 1000:  # somebody may want it in pieces that a viewer doesn't shrink
        for cut, _ in laying.sheets(page, 2000)[1:]:
            for mark in page.marks:
                if mark.kind == "words" and mark.z not in (0, -1, -10) and mark.box()[1] + 5 < cut < mark.box()[3] - 5:
                    yield f"where a long page goes on in another picture, it's cut through {mark.text!r}"


def lines(page):
    """Where every line of words lies, but for a name that stands behind a model, as (left, top, right, foot, what it says), from the top down."""
    return sorted(((mark.x, mark.y - 0.70 * mark.size, mark.x + mark.wide, mark.y + 0.05 * mark.size, mark.text) for mark in page.marks if mark.kind == "words" and mark.z % 100 != 99), key=lambda line: line[1])


def faults(page):
    """The lines that leave the page, and the pairs that run into each other."""
    known = lines(page)
    off = [line[4] for line in known if line[0] < -1 or line[2] > page.wide + 1]
    hits = [(a[4], b[4]) for i, a in enumerate(known) for b in itertools.takewhile(lambda b: b[1] < a[3] - 2, known[i + 1 :]) if a[2] > b[0] + 2 and b[2] > a[0] + 2 and b[3] > a[1] + 2]
    return off, hits


def crossed(page):
    """The lines of words that something drawn runs through, such as a ring that leaves its picture, and how thick that is. Unless something solid lies between the two, or the words have a rim of their own."""
    drawn = [mark for mark in page.marks if mark.kind == "shape" and mark.form and mark.form[0] == "line" and mark.fade >= 0.5]
    rings = [([*mark.form[1], *mark.form[1][:1]] if mark.form[4] else mark.form[1]) for mark in drawn]
    ends = [tuple(edge(point[i] for point in ring) for edge in (min, max) for i in (0, 1)) for ring in rings]
    out = []
    for words in page.marks:
        if words.kind != "words" or words.z % 100 == 99:
            continue
        box = words.x + 2, words.y - 0.55 * words.size, words.x + words.wide - 2, words.y - 0.08 * words.size
        near = [k for k, (left, top, right, foot) in enumerate(ends) if box[0] < right and box[2] > left and box[1] < foot and box[3] > top]
        rim = max([drawn[k].z for k in near if drawn[k].z < words.z and ends[k][0] > words.x - 14 and ends[k][2] < words.x + words.wide + 14 and ends[k][3] - ends[k][1] < 1.6 * words.size], default=-1e9)
        for k in near:
            if rim < drawn[k].z and words.z < drawn[k].z + 1.2 and any(cuts(a, b, box) for a, b in zip(rings[k], rings[k][1:])):
                if not any(drawn[k].z < one.z < words.z and holds(one, box) for one in page.marks):
                    out.append((words.text, drawn[k].form[2]))
    return out


def holds(mark, box):
    """Whether something solid covers all of a box."""
    if mark.kind == "shape" and mark.form and mark.form[0] == "panel" and mark.fade > 0.6:
        x, y, wide, tall = mark.form[1:5]
    elif mark.kind in ("picture", "ground"):
        x, y, wide, tall = mark.x, mark.y, mark.wide, mark.tall
    else:
        return False
    return x <= box[0] and y <= box[1] and x + wide >= box[2] and y + tall >= box[3]


def cuts(a, b, box):
    """Whether a line from one place to another goes through a box, given as (left, top, right, foot)."""
    begin, end = 0.0, 1.0
    for i in (0, 1):
        way = b[i] - a[i]
        if abs(way) < 1e-9:
            if not box[i] < a[i] < box[i + 2]:
                return False
            continue
        one, other = sorted(((box[i] - a[i]) / way, (box[i + 2] - a[i]) / way))
        begin, end = max(begin, one), min(end, other)
    return begin < end
