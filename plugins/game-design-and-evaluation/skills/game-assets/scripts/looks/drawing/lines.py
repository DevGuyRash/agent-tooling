"""Letters and curves as shapes, for a page to draw. Plain Python."""
import math

from paper import type as letters


def outlines(text, face, size, spread=0.0, steps=10):
    """The letters of a line as shapes, standing on 0 and beginning at 0, with y going down: one list of rings for each, and how wide the whole is."""
    line, wide = letters.line(text, face, spread)
    out = []
    for one in line:
        if one.face:
            rings = [_flat(ring, steps) for ring in letters.face(one.face).shape(one.shape)]
            out.append([[((one.at + x) * size, -y * size) for x, y in ring] for ring in rings if len(ring) > 2])
    return [rings for rings in out if rings], wide * size


def _flat(ring, steps):
    """A ring of a letter with its curves broken into short straight pieces."""
    if not ring:
        return []
    dots = []
    for (x, y, on), (next_x, next_y, next_on) in zip(ring, ring[1:] + ring[:1]):  # between two places that only bend the line, there's one halfway that lies on it
        dots.append((x, y, on))
        if not on and not next_on:
            dots.append(((x + next_x) / 2, (y + next_y) / 2, True))
    first = next((i for i, dot in enumerate(dots) if dot[2]), 0)
    dots = dots[first:] + dots[:first]
    out, bend = [dots[0][:2]], None
    for x, y, on in [*dots[1:], dots[0]]:
        if not on:
            bend = x, y
            continue
        if bend:
            a, b = out[-1], bend
            out += [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * x, (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * y) for t in (k / steps for k in range(1, steps))]
        out.append((x, y))
        bend = None
    return out[:-1]


def moved(rings, x=0.0, y=0.0, turn=0.0, grow=1.0):
    """Rings turned about 0 by so many degrees, clockwise as they lie on a page, made larger and then moved."""
    c, s = math.cos(math.radians(turn)) * grow, math.sin(math.radians(turn)) * grow
    return [[(x + a * c - b * s, y + a * s + b * c) for a, b in ring] for ring in rings]


def nice(value):
    """The round number nearest to a value: 1, 2 or 5 with noughts."""
    power = math.floor(math.log10(value))
    return min((m * 10.0**e for e in (power, power + 1) for m in (1, 2, 5)), key=lambda one: abs(math.log(one / value)))


def area(ring):
    """How large a ring is, more than 0 where it runs clockwise on a page."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def one_way(ring):
    """The same ring, running clockwise. Pieces that all run the same way add up to one shape where they lie over each other."""
    return ring if area(ring) >= 0 else ring[::-1]


def inside(ring, panel):
    """What's left of a ring within a panel without dents, whose corners run clockwise."""
    for a, b in zip(panel, panel[1:] + panel[:1]):
        kept, side = [], lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for p, q in zip(ring, ring[1:] + ring[:1]):
            here, there = side(p), side(q)
            if here >= 0:
                kept.append(p)
            if (here > 0) != (there > 0) and here != there:
                t = here / (here - there)
                kept.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        ring = kept
        if len(ring) < 3:
            return []
    return ring
