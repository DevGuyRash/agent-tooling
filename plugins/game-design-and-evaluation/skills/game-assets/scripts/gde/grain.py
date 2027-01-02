"""Which way the detail in a picture runs, such as hair, brushed metal, wood or folds, how a model's runs beside it, and both drawn as fine strokes. Plain numpy.

A direction here has no front end, so 10 degrees and 190 are the same. Each dot holds one complex number: its angle is twice the direction's, which makes those two one, and its length says how clear
that is, from 0 to 1. So neighbours can be averaged, and where they run every which way they cancel out."""
from typing import NamedTuple

import numpy as np

from gde.held import ALONE, LIGHT
from gde.matched import between
import looks
from looks.drawing import dots as d
import ties

FAINT = 0.006, 0.03  # how much the light has to change from dot to dot, as a share of itself, before that's a line at all, and for a clear one
CLEAR = 0.35  # what's less clear than that isn't drawn or counted
ALIKE, APART = 15, 45  # degrees


def grain(rgb, mask, fine=1):
    """What runs which way. mask: where the subject is, whose outline would otherwise be the strongest line there. fine: how many dots the finest detail takes."""
    light = np.log(np.asarray(rgb, np.float32) @ LIGHT + 0.04)
    light = d.spread(light, mask, 3 * fine)  # the same light going on past the outline, so that there's no edge
    total, strength = 0, 0
    for wide in 0.8 * fine, 1.4 * fine:
        down, across = np.gradient(d.softened(light, wide))
        steep = (across + 1j * down) * wide  # the line runs across where it changes most
        total, strength = total - steep**2, strength + abs(steep) ** 2
    inside = np.where(mask, 1, 0).astype(np.float32)
    total, strength = np.where(mask, total, 0), np.where(mask, strength, 0)
    real, imaginary, strength, share = (d.softened(one, 2.6 * fine) for one in (total.real, total.imag, strength, inside))
    sure = d.smooth(np.sqrt(strength / np.maximum(share, 1e-3)) / fine, *FAINT)
    return np.where(mask, (real + 1j * imaginary) / np.maximum(strength, 1e-9) * sure, 0).astype(np.complex64)


def off(one, other):
    """How far apart two directions are, from 0 to 90 degrees."""
    return np.degrees(abs(np.angle(one * np.conj(other)))) / 2


class Held(NamedTuple):
    """A model's directions against the picture's, where the picture has clear ones and the model is."""

    half: float  # half of them lie within so many degrees, or None where there are none to compare
    apart: float  # the share that's more than APART off
    bare: float  # the share of what's clear in the picture where the model has none
    worst: tuple  # where most of it runs another way, as (x, y) in dots, and how far off there, or None


def held(theirs, ours, both):
    """both: where there's something of the two."""
    clear = (abs(theirs) >= CLEAR) & both
    if clear.sum() < 16:
        return Held(None, 0.0, 0.0, None)
    same = clear & (abs(ours) >= CLEAR)
    bare = 1 - same.sum() / clear.sum()
    if same.sum() < 16:
        return Held(None, 0.0, bare, None)
    far = off(theirs, ours)
    wide = max(both.shape) / 40
    share = d.softened(same.astype(np.float32), wide)
    around = np.where(share > 0.15, d.softened(np.where(same, far, 0), wide) / np.maximum(share, 1e-3), 0)
    y, x = np.unravel_index(ties.highest(around), around.shape)
    return Held(float(np.median(far[same])), float(np.mean(far[same] > APART)), float(bare), ((x + 0.5, y + 0.5), float(around[y, x])) if around[y, x] > ALIKE else None)


def curves(way, each, long, seed=4):
    """Short curved strokes that follow the directions, as (the places along each, how clear it is where it begins). each: how far apart they begin, in dots. long: how long they are."""
    tall, wide = way.shape
    make = np.random.default_rng(seed)
    y, x = np.mgrid[each / 2 : tall : each, each / 2 : wide : each]
    places = np.stack([x, y], -1).reshape(-1, 2)
    places = (places + make.uniform(-0.45, 0.45, places.shape) * each).clip(0.5, [wide - 0.5, tall - 0.5])
    clear = abs(between(way, places))
    places, clear = places[clear >= CLEAR], clear[clear >= CLEAR]
    step, many = max(1.5, long / 16), 8
    first = np.exp(0.5j * np.angle(between(way, places)))
    sides = []
    for turn in 1, -1:
        at, last, line = places, first * turn, []
        for _ in range(many):
            here = between(way, at)
            ahead = np.exp(0.5j * np.angle(here))
            ahead *= np.where((ahead * np.conj(last)).real < 0, -1, 1)  # go on the way it came
            on = (abs(here) >= CLEAR * 0.6) & ((ahead * np.conj(last)).real > 0.6)
            last = np.where(on, ahead, last)
            at = np.where(on[:, None], (at + np.stack([last.real, last.imag], 1) * step).clip(0.5, [wide - 0.5, tall - 0.5]), at)
            line.append(at)
        sides.append(line)
    return np.stack([*sides[1][::-1], places, *sides[0]], 1), clear


def stroked(art, lines, clear, colour, thick):
    """Strokes that are thin at both ends, as an engraver cuts them, and paler where the direction is less clear."""
    if not len(lines):
        return art
    share = np.sin(np.linspace(0, np.pi, lines.shape[1] + 1)[1:-1]) ** 0.6  # how wide each piece is
    shape, sure = art.shape[:2], d.smooth(clear, CLEAR * 0.8, 0.75)
    much = np.zeros(shape, np.float32)
    for low, high in (0, 0.4), (0.4, 0.8), (0.8, 1.01):  # a few shades, and not one for each stroke
        some = lines[(sure >= low) & (sure < high)]
        tone = 0.35 + 0.6 * (low + high) / 2
        for k in range(len(share)) if len(some) else ():
            much = np.maximum(much, d.strokes(some[:, k], some[:, k + 1], thick * share[k], *shape) * min(tone, 1))
    return d.over(art, d.tint(looks.named("survey").colours.get(colour, colour)), much)


def sizes(shape):
    """How far apart strokes begin, how long they are and how thick."""
    size = max(shape)
    return max(5, size / 85), max(16, size / 24), max(1.5, size / 460)


def drawn(art, way):
    """A pale picture with its directions over it."""
    each, long, thick = sizes(way.shape)
    return stroked(art, *curves(way, each, long), "ink", thick)


def parted(art, theirs, ours, both, worst=None):
    """The model's directions over a pale picture of it: dark where they run as the picture's do, red where they run another way, grey where the picture has none to tell by. And in yellow the picture's
    own where the model has none. worst: where most of it runs another way, which gets a ring."""
    each, long, thick = sizes(ours.shape)
    lines, clear = curves(ours, each, long)
    places = lines[:, lines.shape[1] // 2]
    other = between(np.where(both, theirs, 0), places)
    known, far = abs(other) >= CLEAR, off(between(ours, places), other)
    lacks = np.where((abs(d.softened(abs(ours), 2)) < CLEAR) & both, theirs, 0)
    more, sure = curves(lacks, each, long, 5)
    art = stroked(art, lines[~known], clear[~known], ALONE, thick)
    art = stroked(art, more, sure, "ink", thick * 1.9)
    art = stroked(art, more, sure, "gone", thick * 1.25)
    art = stroked(art, lines[known & (far <= ALIKE)], clear[known & (far <= ALIKE)], "ink", thick)
    for low, high, tone in (ALIKE, 30, "#b0443a"), (30, 91, "new"):
        some = known & (far > low) & (far <= high)
        art = stroked(art, lines[some], clear[some], tone, thick * 1.2)
    if worst:
        turn = np.linspace(0, 2 * np.pi, 49)
        ring = np.array(worst) + long * 0.9 * np.stack([np.cos(turn), np.sin(turn)], 1)
        for tone, more in ("paper", 3.2), ("ink", 1.3):
            art = d.over(art, d.tint(looks.named("survey").colours[tone]), d.strokes(ring[:-1], ring[1:], thick * more, *ours.shape))
    return art


def mapped(way):
    """The directions as a picture for other programs: red is the cosine of twice the angle and green its sine, each from -1 to 1 as 0 to 1, and blue is how clear it is."""
    much = np.maximum(abs(way), 1e-9)
    turned = np.conj(way) / much  # up is up, and not down the picture
    return np.stack([0.5 + 0.5 * turned.real, 0.5 + 0.5 * turned.imag, abs(way).clip(0, 1)], -1).astype(np.float32)
