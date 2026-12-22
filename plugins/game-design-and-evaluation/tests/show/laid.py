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
