"""Work on whole pictures with numpy alone, which every Blender brings. A picture is rows from the top down. Colours are as a screen shows them, from 0 to 1."""
import math
import struct
import zlib

import numpy as np

from paper import ink

# --- colours -----------------------------------------------------------------------------------------------------------------------------


def tint(text):
    """'#rrggbb' as three numbers."""
    return np.array([int(text[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def ramp(at, stops):
    """Colours along a scale. stops: (where on it, '#rrggbb'), from low to high."""
    where, tints = [place for place, _ in stops], np.array([tint(text) for _, text in stops])
    return np.stack([np.interp(at, where, tints[:, c]) for c in range(3)], -1).astype(np.float32)


def shown(light):
    """Amounts of light as a screen shows them."""
    light = np.clip(light, 0, None)
    return np.clip(np.where(light <= 0.0031308, 12.92 * light, 1.055 * np.maximum(light, 1e-9) ** (1 / 2.4) - 0.055), 0, 1).astype(np.float32)


def linear(seen):
    """And back: the amounts of light in what a screen shows."""
    seen = np.asarray(seen, np.float32)
    return np.where(seen <= 0.04045, seen / 12.92, ((seen + 0.055) / 1.055) ** 2.4).astype(np.float32)


def over(under, colour, much):
    """Colour laid over a picture, so much of it at each dot."""
    return under + (colour - under) * np.asarray(much, np.float32)[..., None]


def smooth(value, low, high):
    """0 below low, 1 above high, and a soft step in between."""
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def shining(glow, wide):
    """What gives off light by itself, as the colour of that light and how much it outshines what it's painted with. wide: how many dots it's softened by."""
    much = softened(glow.max(-1), wide)
    hue = shown(np.stack([softened(glow[..., c], wide) for c in range(3)], -1) / np.maximum(much, 1e-4)[..., None])
    return over(hue, 1.0, 0.7 * smooth(much, 1.5, 9)), smooth(much, 0.04, 0.4)


# --- soft and sharp ----------------------------------------------------------------------------------------------------------------------


def softened(a, wide):
    """As if seen out of focus by so many dots, however many that are: three plain averages one after the other. Where that's many, it works on fewer dots, which nobody can tell."""
    a = np.asarray(a, np.float32)
    less = int(wide // 3)
    if less > 1 and min(a.shape[:2]) > 4 * less:
        tall, wide_ = a.shape[:2]
        return grown(softened(shrunk(a, max(1, tall // less), max(1, wide_ // less)), wide / less), tall, wide_)
    size = max(3, int(round(math.sqrt(4 * wide * wide + 1))) | 1)
    share = min(1 / size, wide * wide / 6)  # what a neighbour counts, which is less than the dot itself where hardly anything is to be softened
    for _ in range(3 if wide > 0.1 else 0):
        for axis in (0, 1):
            a = _averaged(a, size, share, axis)
    return a


def _averaged(a, size, share, axis):
    half, n = size // 2, a.shape[axis]
    room = [(0, 0)] * a.ndim
    room[axis] = (half, half)
    more = np.pad(a, room, "edge")
    part = lambda first: more[tuple(slice(first, first + n) if k == axis else slice(None) for k in range(a.ndim))]
    around = part(0).copy()
    for first in range(1, size):
        if first != half:
            around += part(first)
    around *= share
    around += a * (1 - share * (size - 1))
    return around


def spread(a, on, wide):
    """What is known where on says so, going on smoothly for about so many dots past the edge of it."""
    share = softened(on, wide)
    mask = on[..., None] if a.ndim == 3 else on
    around = softened(np.where(mask, a, 0), wide) / np.maximum(share[..., None] if a.ndim == 3 else share, 1e-4)
    return np.where(mask, a, around)


def slope(a):
    """How much a value changes from one dot to the next."""
    down, across = np.gradient(a)
    return np.hypot(across, down)


def shrunk(a, tall, wide):
    """At a smaller size, each dot the average of what it takes the place of."""
    for axis, wanted in ((0, tall), (1, wide)):
        n = a.shape[axis]
        if n == wanted:
            continue
        edges = np.linspace(0, n, wanted + 1)
        whole = np.moveaxis(a, axis, 0)
        run = np.concatenate([np.zeros((1, *whole.shape[1:]), np.float64), np.cumsum(whole, 0, dtype=np.float64)])
        low = np.minimum(edges.astype(int), n - 1)
        part = (edges - low).reshape(-1, *[1] * (a.ndim - 1))
        at = run[low] + whole[low] * part
        a = np.moveaxis((np.diff(at, axis=0) * wanted / n).astype(np.float32), 0, axis)
    return a


def grown(a, tall, wide):
    """At a larger size, straight from one dot to the next."""
    for axis, wanted in ((0, tall), (1, wide)):
        n = a.shape[axis]
        at = np.clip((np.arange(wanted) + 0.5) * n / wanted - 0.5, 0, n - 1)
        low = np.minimum(at.astype(int), max(n - 2, 0))
        share = (at - low).astype(np.float32).reshape([-1 if k == axis else 1 for k in range(a.ndim)])
        a = np.take(a, low, axis) * (1 - share) + np.take(a, np.minimum(low + 1, n - 1), axis) * share
    return a


# --- edges ------------------------------------------------------------------------------------------------------------------------------


def creases(seen, reach):
    """What a line can be drawn from, for what Bench.measured() gave: how far each dot lies off the straight way between its neighbours so many dots off, which is nothing on a slope and
    much where one thing stands before another, and how far the surface turns between those two, from 0 for not at all to 2."""
    step, fold = np.zeros_like(seen.high), np.zeros_like(seen.high)
    for down, across in (0, reach), (reach, 0), (reach, reach), (reach, -reach):
        there, back = (down, across), (-down, -across)
        solid = seen.on & shifted(seen.on, *there, False) & shifted(seen.on, *back, False)
        step = np.maximum(step, np.where(solid, np.abs(shifted(seen.high, *there) + shifted(seen.high, *back) - 2 * seen.high), 0))
        fold = np.maximum(fold, np.where(solid, 1 - (shifted(seen.normal, *there) * shifted(seen.normal, *back)).sum(-1), 0))
    return step, fold


def along(what, thick):
    """A line along the dots that are set, as how much of each dot it covers. thick: half of how many dots wide it is, for all of it or for each dot."""
    return np.clip(thick - near(what, np.max(thick) + 1) + 0.5, 0, 1)


# --- shapes ------------------------------------------------------------------------------------------------------------------------------


def shifted(a, down, across, beyond=0):
    """The picture moved by so many dots, and something else where it came from beyond the edge."""
    out = np.full_like(a, beyond)
    tall, wide = a.shape[:2]
    if abs(down) < tall and abs(across) < wide:
        out[max(0, down) : tall + min(0, down), max(0, across) : wide + min(0, across)] = a[max(0, -down) : tall + min(0, -down), max(0, -across) : wide + min(0, -across)]
    return out


def near(on, most):
    """How many dots it is from each dot to the nearest one that's set, as long as that's no more than most. What lies farther away is only said to be farther."""
    reach = math.ceil(most)
    best = np.where(on, 0, 4.0 * reach * reach + 4).astype(np.float32)
    for axis in (1, 0):  # first along the rows, and then those along the columns
        from_ = best.copy()
        for step in range(1, reach + 1):
            for way in (-step, step):
                np.minimum(best, shifted(from_, *((way, 0) if axis == 0 else (0, way)), 1e6) + step * step, best)
    return np.sqrt(best)


def away(on, less=1):
    """How many dots it is from each dot to the nearest one that's set, however far that is. It floods out from them in ever smaller jumps. less: works on every so many-th dot,
    which does for anything that's drawn softly."""
    tall, wide = on.shape
    if less > 1:
        few = shrunk(on.astype(np.float32), max(1, tall // less), max(1, wide // less)) > 0.5
        return grown(away(few), tall, wide) * less
    y, x = np.arange(tall, dtype=np.float32)[:, None], np.arange(wide, dtype=np.float32)[None]
    near_y, near_x = np.where(on, y, -1e6).astype(np.float32), np.where(on, x, -1e6).astype(np.float32)
    best = (near_y - y) ** 2 + (near_x - x) ** 2
    step = 1 << max(0, math.ceil(math.log2(max(tall, wide, 2))) - 1)
    steps = []
    while step:
        steps.append(step)
        step //= 2
    for step in (*steps, 1):
        for down in (-step, 0, step):
            for across in (-step, 0, step):
                if not down and not across:
                    continue
                other_y, other_x = shifted(near_y, down, across, -1e6), shifted(near_x, down, across, -1e6)
                far = (other_y - y) ** 2 + (other_x - x) ** 2
                closer = far < best
                best, near_y, near_x = np.where(closer, far, best), np.where(closer, other_y, near_y), np.where(closer, other_x, near_x)
    return np.sqrt(best)


def wound(starts, ends, tall, wide, finer=3):
    """How often closed outlines go round each dot, which are given as stretches in any order, each from (x, y) to (x, y)."""
    a, b = starts * finer, ends * finer
    down = np.where(b[:, 1] >= a[:, 1], 1, -1)
    top, foot = np.where(down[:, None] > 0, a, b), np.where(down[:, None] > 0, b, a)
    first, last = (np.clip(np.ceil(one[:, 1] - 0.5), 0, tall * finer).astype(np.int64) for one in (top, foot))  # the rows whose middle it passes
    many = last - first
    which = np.repeat(np.arange(len(a)), many)
    row = first[which] + np.arange(len(which)) - np.repeat(np.cumsum(many) - many, many)
    across = top[which, 0] + (row + 0.5 - top[which, 1]) * ((foot[:, 0] - top[:, 0]) / np.maximum(foot[:, 1] - top[:, 1], 1e-12))[which]
    column = np.clip(np.ceil(across - 0.5), 0, wide * finer).astype(np.int64)
    turns = np.bincount(row * (wide * finer + 1) + column, down[which], tall * finer * (wide * finer + 1))
    return shrunk(np.cumsum(turns.reshape(tall * finer, -1), 1)[:, :-1].astype(np.float32), tall, wide)


def within(starts, ends, size, more):
    """What's left of straight lines no further than so much outside a picture. A close look at something large has lines that run on for many thousand dots past its edge."""
    starts, ends = np.asarray(starts, float), np.asarray(ends, float)
    low, high = np.full(2, -float(more)), np.asarray(size, float) + more
    if ((starts >= low) & (starts <= high) & (ends >= low) & (ends <= high)).all():
        return starts, ends
    along = ends - starts
    still = along == 0
    with np.errstate(divide="ignore", invalid="ignore"):
        one, two = (low - starts) / along, (high - starts) / along
    outside = still & ((starts < low) | (starts > high))
    enter = np.where(still, np.where(outside, np.inf, 0), np.minimum(one, two)).max(1).clip(0)
    leave = np.where(still, 1, np.maximum(one, two)).min(1).clip(max=1)
    kept = enter < leave
    starts, along, enter, leave = starts[kept], along[kept], enter[kept, None], leave[kept, None]
    return starts + along * enter, np.where(leave < 1, starts + along * leave, ends[kept])


def strokes(starts, ends, thick, tall, wide):
    """Straight lines from (x, y) to (x, y), so many dots thick, as how much of each dot they cover."""
    starts, ends = within(starts, ends, (wide, tall), wide + tall + thick)
    along = ends - starts
    long = np.hypot(*along.T)
    kept = long > 1e-9
    starts, ends, along = starts[kept], ends[kept], along[kept] / long[kept, None]
    side, more = along[:, ::-1] * (-1, 1) * thick / 2, along * thick / 2
    return ink.cover(list(np.stack([starts - more - side, ends + more - side, ends + more + side, starts - more + side], 1)), wide, tall)


def lines(value, step, thick, steep=None):
    """A line wherever a value passes a whole number of steps, so many dots thick. steep: how much the value changes from dot to dot, where that's known already."""
    at = value / step
    return np.clip(thick / 2 + 0.5 - np.abs(at - np.round(at)) * step / np.maximum(slope(value) if steep is None else steep, 1e-9), 0, 1).astype(np.float32)


def clouds(tall, wide, size, seed=1, layers=1):
    """Soft random values, mostly from -1 to 1, with a cloud about so many dots across, and finer ones over it for each layer more. The same seed always gives the same."""
    make, out, whole = np.random.default_rng(seed), np.zeros((tall, wide), np.float32), 0.0
    for layer in range(layers):
        each = max(1.0, size / 2**layer)
        few = make.normal(size=(int(tall / each) + 3, int(wide / each) + 3)).astype(np.float32)
        (y, down), (x, across) = (_between(n, each) for n in (tall, wide))
        rows = few[y] * (1 - down[:, None]) + few[y + 1] * down[:, None]
        out += (rows[:, x] * (1 - across) + rows[:, x + 1] * across) / 2**layer
        whole += 0.4 / 4**layer
    return out / math.sqrt(whole) / 2


def _between(n, each):
    at = np.arange(n) / each
    low = at.astype(int)
    share = (at - low).astype(np.float32)
    return low, share * share * (3 - 2 * share)


# --- a file ------------------------------------------------------------------------------------------------------------------------------


def save(path, colour, cover=None, dots=None):
    """Writes a picture as a PNG. cover: how much of each dot it fills, or nothing where it fills them all. dots: how wide and how tall it's to be, where it was drawn larger than that."""
    if dots and cover is not None:
        less = shrunk(cover.astype(np.float32), dots[1], dots[0])
        colour, cover = shrunk(colour * cover[..., None], dots[1], dots[0]) / np.maximum(less, 1e-4)[..., None], less
    parts = [colour] if cover is None else [colour, cover[..., None]]
    rows = (np.clip(np.concatenate(parts, -1), 0, 1) * 255 + 0.5).astype(np.uint8)
    tall, wide, many = rows.shape
    steps = rows.reshape(tall, -1).copy()
    steps[1:] -= rows.reshape(tall, -1)[:-1]  # each row as what changes from the one above it packs best
    piece = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    lined = np.concatenate([np.full((tall, 1), 2, np.uint8), steps], 1)
    with open(path, "wb") as file:
        file.write(b"\x89PNG\r\n\x1a\n" + piece(b"IHDR", struct.pack(">IIBBBBB", wide, tall, 8, {3: 2, 4: 6}[many], 0, 0, 0)))
        file.write(piece(b"IDAT", zlib.compress(lined.tobytes(), 4)) + piece(b"IEND", b""))
