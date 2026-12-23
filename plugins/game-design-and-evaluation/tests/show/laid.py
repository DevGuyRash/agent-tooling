"""What is wrong with how the words of a page lie, for tests that lay pages out."""

import itertools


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
