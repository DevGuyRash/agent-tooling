"""The big forms of a thing, worked out from its finished surface: which space it fills, that space melted down to its larger forms, and rough blocks that fill about the same.
Only numbers in and numbers out, so it needs numpy and nothing of Blender.

All of it starts from a grid of cells round the thing. That makes it the same work for a scan, for a chest of a thousand planks and for a coat that's open below, since none
of them has to be closed, whole or built in any particular way."""
import math
from typing import NamedTuple

import numpy as np

import ties

MOST = 3_000_000  # triangles that are looked at one by one. A heavier surface is dense enough that every third or tenth of them still touches every cell


class Grid(NamedTuple):
    """Cells round a thing. full: which of them it fills, (across, deep, tall). low: the corner they begin at. cell: how wide each is."""

    full: np.ndarray
    low: np.ndarray
    cell: float

    @property
    def places(self):
        """The middle of every cell that's full."""
        return self.low + (np.argwhere(self.full) + 0.5) * self.cell


def filled(points, corners, cells=96, rim=3, inside=0.72):
    """The space a surface fills. cells: how many of them its longest side is cut into, or up to three times as many where the others are short, so that a sword isn't one cell thick.
    rim: how many empty ones there are round it. inside: a cell that isn't touched counts as inside when the surface lies in this share of all directions from it, as it does under a
    skirt that's open only below."""
    low, high = points.min(0), points.max(0)
    long = float((high - low).max()) or 1.0
    cell = long / cells * min(1.0, max(1 / 3, (3 * float(np.prod((high - low) / long))) ** (1 / 3)))
    low = (low + high) / 2 - (np.ceil((high - low) / cell) / 2 + rim) * cell
    size = np.ceil((high - low) / cell).astype(int) + rim
    touched = np.zeros(size, bool)
    for some in crumbled(points[corners[:: max(1, len(corners) // MOST)]], cell * 0.9):
        for spots in (some.reshape(-1, 3), some.mean(1)):
            touched[tuple(((spots - low) / cell).astype(int).clip(0, size - 1).T)] = True
    return Grid(touched | (enclosed(touched) >= inside), low, cell)


def crumbled(triangles, step):
    """Triangles cut up until none has a side longer than a step, a lot at a time."""
    for lot in np.array_split(triangles, len(triangles) // 200_000 + 1):
        while len(lot):
            long = np.linalg.norm(lot - np.roll(lot, -1, axis=1), axis=2)
            small = long.max(1) <= step
            yield lot[small]
            lot, long = lot[~small], long[~small]
            at, rows = long.argmax(1), np.arange(len(lot))  # each is cut in two across its longest side
            a, b, c = lot[rows, at], lot[rows, (at + 1) % 3], lot[rows, (at + 2) % 3]
            half = (a + b) / 2
            lot = np.concatenate([np.stack([a, half, c], 1), np.stack([half, b, c], 1)])


def enclosed(touched):
    """In how many of all directions something lies, for every cell, from 0 to 1. Looked for along the rows of the grid and across its corners, 26 ways in all."""
    ways = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]
    found = np.zeros(touched.shape, np.uint8)
    for way in ways:
        axis = next(i for i in range(3) if way[i])
        others = [i for i in range(3) if i != axis]
        on = np.moveaxis(touched, axis, 0)[:: way[axis]]
        into = np.moveaxis(found, axis, 0)[:: way[axis]]
        behind = np.zeros(on.shape[1:], bool)
        for i in range(1, len(on)):
            behind = shifted(behind | on[i - 1], way[others[0]], way[others[1]])
            into[i] += behind
    return found / len(ways)


def shifted(sheet, down, across):
    """A sheet moved by a row and a column, with nothing coming in from beyond its edge."""
    if not down and not across:
        return sheet
    out = np.zeros_like(sheet)
    here = lambda by, many: (slice(max(by, 0), many + min(by, 0)), slice(max(-by, 0), many + min(-by, 0)))
    (to, frm), (into, out_of) = here(down, sheet.shape[0]), here(across, sheet.shape[1])
    out[to, into] = sheet[frm, out_of]
    return out


def across(triangles):
    """The way each triangle faces, as long as twice its area."""
    return np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])


def outward(points, corners):
    """The way every point of a surface looks."""
    ways = np.repeat(across(points[corners]), 3, axis=0)
    out = np.stack([np.bincount(corners.ravel(), ways[:, i], len(points)) for i in range(3)], 1)
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-30)[:, None]


def shows(points, corners, near):
    """Which triangles anybody could see, and not only what lies over them. near: how fine a cloth in front of one still hides it."""
    low, cell = points[corners].min((0, 1)) - 3 * near, near
    size = np.ceil((points[corners].max((0, 1)) + 3 * near - low) / cell).astype(int) + 1
    touched = np.zeros(size, bool)
    for some in crumbled(points[corners], cell * 0.9):
        touched[tuple(((some.mean(1) - low) / cell).astype(int).T)] = True
    hidden = enclosed(touched)
    ways = across(points[corners])
    ways /= np.maximum(np.linalg.norm(ways, axis=1), 1e-30)[:, None]
    before = points[corners].mean(1) + ways * 1.8 * cell  # a step in front of each
    at = tuple(((before - low) / cell).astype(int).clip(0, size - 1).T)
    return ~touched[at] & (hidden[at] < 0.86)


def hollows(points, corners, near):
    """How far each point of a surface stands out from the surface round it, below 0 in a hollow and above it on a ridge, whatever triangles it's made of, and which triangles that went
    by, since what's covered doesn't count. near: how far round it that looks, and what it's measured in."""
    seen = shows(points, corners, near * 0.8)
    seen = seen if seen.any() else ~seen
    cell = near / 1.6
    low = points[corners].min((0, 1)) - 4 * near
    size = np.ceil((points[corners].max((0, 1)) + 4 * near - low) / cell).astype(int) + 1
    held = np.zeros((4, int(np.prod(size))), np.float32)  # how much surface there is in every cell, and where the middle of it lies
    for some in crumbled(points[corners[seen]], cell):
        wide, spots = np.linalg.norm(across(some), axis=1), some.mean(1) - low
        at = (spots / cell).astype(int)
        number = (at[:, 0] * size[1] + at[:, 1]) * size[2] + at[:, 2]
        for into, value in zip(held, (wide, *(wide[:, None] * spots).T)):
            np.add.at(into, number, value.astype(np.float32))
    held = np.stack([blurred(one.reshape(size), 1.2) for one in held], 3)
    at = (points - low) / cell - 0.5
    first = np.floor(at).astype(int).clip(0, size - 2)
    share, found = at - first, np.zeros((len(points), 4))
    for corner in np.ndindex(2, 2, 2):
        found += np.prod(np.where(corner, share, 1 - share), axis=1)[:, None] * held[tuple((first + corner).T)]
    middle = low + found[:, 1:] / np.maximum(found[:, :1], 1e-30)
    out = np.where(found[:, 0] > 1e-12, ((points - middle) * outward(points, corners)).sum(1) / near, 0.0)
    return out, seen


# --- melted ------------------------------------------------------------------------------------------------------------------------------


def melted(grid, much):
    """What's left of a thing once every form smaller than much has run into the next: points and four-sided faces. What's thinner than that but goes on, such as a blade, a rail or a
    sheet of cloth, melts by itself and keeps about that width, or nothing would be left of it. A crumb goes."""
    room, spread, reach = 3 * max(1, round(much / grid.cell)), max(0.36 * much / grid.cell, 0.7), max(1, round(0.95 * much / grid.cell))
    full, low = np.pad(grid.full, room), grid.low - room * grid.cell
    field = without_crumbs(blurred(full, much / grid.cell) / 0.5)
    off = max(reach, round(0.04 * max(grid.full.shape)))
    thin = full & ~highest(field >= 1, reach)  # what lies off all that has melted together
    thin &= highest(full & ~highest(field >= 1, off), off + reach)  # and leads well away from it, as a blade does and the rim of a pair of glasses doesn't
    if thin.any():
        thin = full & highest(thin, reach + 2)  # and what holds it there
        soft = blurred(thin, spread)
        goes_on = np.clip(4 - soft / np.maximum(blurred(thin, 3 * spread), 1e-9) / 4, 0, 1)  # what's divided there is near 3 for a sheet, 9 for a rail and 27 for a crumb
        most = highest(soft, max(1, round(spread)))
        field = without_crumbs(np.maximum(field, np.divide(goes_on * soft, 0.5 * most, out=np.zeros_like(soft), where=most > 1e-3)))
    points, faces = surface(field, 1.0)
    return low + (points + 0.5) * grid.cell, faces


def without_crumbs(field, share=0.002):
    """The same, but with nothing where it holds a piece that touches nothing else and has less than such a share of all cells that are at 1 or over."""
    full = field >= 1
    number = np.full(full.shape, -1)
    number[full] = np.arange(full.sum())
    beside = [(np.moveaxis(number, axis, 0)[:-1].ravel(), np.moveaxis(number, axis, 0)[1:].ravel()) for axis in range(3)]
    a, b = (np.concatenate(ends) for ends in zip(*((one[(one >= 0) & (other >= 0)], other[(one >= 0) & (other >= 0)]) for one, other in beside)))
    piece, before = np.arange(full.sum()), None
    while before is None or (piece != before).any():  # each piece goes by the lowest number in it, which spreads from neighbour to neighbour
        before, low = piece.copy(), np.minimum(piece[a], piece[b])
        np.minimum.at(piece, before[a], low)
        np.minimum.at(piece, before[b], low)
        while (piece[piece] != piece).any():
            piece = piece[piece]
    out = field.copy()
    out[full] = np.where(np.bincount(piece)[piece] < share * full.sum(), 0, field[full])
    return out


def highest(field, reach):
    """The most that any cell up to so many away has, for each."""
    for axis in range(3):
        rows = np.moveaxis(field, axis, 0)
        field = np.moveaxis(np.max([shifted(rows.reshape(len(rows), -1), by, 0) for by in range(-reach, reach + 1)], 0).reshape(rows.shape), 0, axis)
    return field


def blurred(field, spread):
    """Each cell as the mean of those around it, weighted like a bell. spread: how wide that is, in cells."""
    reach = max(1, int(np.ceil(3 * spread)))
    bell = np.exp(-0.5 * (np.arange(-reach, reach + 1) / max(spread, 1e-3)) ** 2)
    bell /= bell.sum()
    field = field.astype(np.float32)
    for axis in range(3):
        rows, out = np.moveaxis(field, axis, 0), np.zeros_like(field)
        into = np.moveaxis(out, axis, 0)
        for far, share in zip(range(-reach, reach + 1), bell):
            if abs(far) < len(rows):
                into[max(far, 0) : len(rows) + min(far, 0)] += np.float32(share) * rows[max(-far, 0) : len(rows) + min(-far, 0)]
        field = out
    return field


def surface(field, level):
    """Where a field crosses a level: one point in every cell that has it on both sides, and a face across every line of the grid on which it changes over."""
    over = field > level
    size = np.array(field.shape) - 1
    total, many, faces = np.zeros((*size, 3), np.float32), np.zeros(size, np.float32), []
    number = lambda at: (at[:, 0] * size[1] + at[:, 1]) * size[2] + at[:, 2]
    for axis in range(3):
        a, b = (tuple(slice(first, field.shape[i] - (1 - first)) if i == axis else slice(None) for i in range(3)) for first in (0, 1))
        at = np.argwhere(over[a] != over[b])
        one, two = field[a][tuple(at.T)], field[b][tuple(at.T)]
        spot = at.astype(np.float32)
        spot[:, axis] += (level - one) / (two - one)
        first, second = [i for i in range(3) if i != axis]
        whole = ((at[:, [first, second]] > 0) & (at[:, [first, second]] < size[[first, second]])).all(1)
        ring = []
        for down, across in ((-1, -1), (0, -1), (0, 0), (-1, 0)):  # the four cells round this line of the grid
            cell = at.copy()
            cell[:, first] += down
            cell[:, second] += across
            good = ((cell >= 0) & (cell < size)).all(1)
            np.add.at(total, tuple(cell[good].T), spot[good])
            np.add.at(many, tuple(cell[good].T), 1)
            ring.append(number(cell))
        ring = np.stack(ring, 1)[whole]
        turned = (one[whole] > level) != (axis == 1)
        faces.append(np.where(turned[:, None], ring, ring[:, ::-1]))
    held = many > 0
    fresh = np.cumsum(held.ravel()) - 1
    return total[held] / many[held][:, None], fresh[np.concatenate(faces)]


# --- blocks ------------------------------------------------------------------------------------------------------------------------------


class Block(NamedTuple):
    """One simple solid. kind: "box", "drum" or "egg". axes: its three directions, one a row, the last of which it stands along. half: how far it reaches along each.
    taper: how much wider its upper end is than its lower one, from -1 to 1. A box or a drum that ends in a point has 1 or -1, and one that's as wide everywhere has 0."""

    kind: str
    middle: np.ndarray
    axes: np.ndarray
    half: np.ndarray
    taper: float


def blocks(grid, most=36):
    """Rough blocks that fill about the space a thing fills, as somebody would lay them down before any detail: the first few give its outline, and each one after adds what's missing
    the most, until what's missing is too small to matter. Each grows from the middle of whatever is still bare. What has two like sides gets them in pairs. Gives them as [(a block, or a
    block and its twin)], where the twin is a hair smaller, or neither would be in front where the two run into each other."""
    even = grid.full.shape[0] / 2 if twin(grid) else None
    tells = telling(grid.full)
    bare, out, failed = grid.full.copy(), [], 0
    while sum(map(len, out)) < most and failed < 3 and bare.any():
        worth = np.where(grid.full, np.where(bare, 1.0, 0.0), -EMPTY).astype(np.float32)
        thick = thickest(bare)
        found = [(grown(worth, at), None) for at in thick] + [(grown(worth, at, even), even) for at in thick if even is not None and bare[int(even), int(at[1]), int(at[2])]]
        found += [(climbed(worth, one, None, (2.0, 1.0)), None) for at in thick if (one := strand(bare, at)).half[2] > 2.2 * one.half[1]]
        block = shaped(worth, *ties.best(found, lambda one: worthy(worth, one[0]) * counts(one[0], even)))
        if even is not None and block.middle[0] != even and counts(block, even) < 1:  # its twin would stand in it, so one in the middle is what somebody would lay down
            one = climbed(worth, squared(block, even), even, (2.0, 1.0, 0.5))
            block = one if worthy(worth, one) > 0.85 * worthy(worth, block) else block
        some, told = (block, mirrored(block, even)._replace(half=block.half * 0.997)) if even is not None and block.middle[0] != even else (block,), 0.0
        for one in some:
            place, inside = within(bare.shape, one, grow=0.8)
            told += float(tells[place][inside & bare[place]].sum())
            bare[place] &= ~inside
        if told > 0.006 * tells.sum():
            out.append(some)
        else:  # smaller than anybody would block out
            failed += 1
    slim = lambda half: np.maximum(half - 0.5, 0.6 * half)  # a cell that the surface only touches counts as full, which makes everything half a cell too large on each side
    placed = lambda one: one._replace(middle=grid.low + one.middle * grid.cell, half=slim(one.half) * grid.cell)
    return alike([tuple(map(placed, some)) for some in told_most(grid.full, out)])


def alike(found):
    """The same steps, but with all blocks of one shape and size in the first of them, as somebody would lay down both shoes or all four legs of a table at once."""
    out = []
    for some in found:
        same = next((i for i, (one, *_) in enumerate(out) if one.kind == some[0].kind and np.allclose(sorted(one.half), sorted(some[0].half), rtol=0.15)), len(out))
        out[same:same + 1] = [(*(out[same] if same < len(out) else ()), *some)]
    return out


def squared(block, even):
    """The same block in the middle, with one of its sides square to it."""
    i = int(np.abs(block.axes[:, 0]).argmax())
    axes = block.axes.copy()
    axes[i] = 1.0, 0.0, 0.0
    axes[(i + 1) % 3, 0] = 0.0
    axes[(i + 1) % 3] /= max(np.linalg.norm(axes[(i + 1) % 3]), 1e-9)
    axes[(i + 2) % 3] = np.cross(axes[i], axes[(i + 1) % 3])
    return block._replace(middle=np.array([even, *block.middle[1:]]), axes=axes)


def counts(block, even):
    """How often a block counts for what it fills. One with a twin on the other side does for both, though one in the middle is what somebody would try first. One that crosses the middle
    without standing in it would run into its twin."""
    if even is None or block.middle[0] == even:
        return 1.0
    return 1.5 if abs(block.middle[0] - even) > 0.8 * np.abs(block.axes[:, 0]) @ block.half else 0.6


def told_most(full, found):
    """Blocks in the order in which each tells the most that those before it didn't."""
    holds = []
    for some in found:
        held = np.zeros(full.shape, bool)
        for one in some:
            place, inside = within(full.shape, one, grow=0.4)
            held[place] |= inside
        holds.append(np.flatnonzero(held & full))
    counts, left, out = telling(full).ravel(), list(range(len(found))), []
    while left:
        best = ties.best(left, lambda i: counts[holds[i]].sum())
        counts[holds[best]] = 0
        left.remove(best)
        out.append(found[best])
    return out


def telling(full):
    """How much every cell of a thing tells of it. One of something thin counts for more than one of something thick, so that a leg comes before a dent in the belly: together that's
    about how much of the outline each gives."""
    return full / np.sqrt(np.maximum(blurred(full, 0.05 * max(full.shape)), 0.02))


def first(found, many):
    """So many blocks, or one more where the last has a twin."""
    out = []
    for some in found:
        if len(out) >= many:
            break
        out += some
    return out


EMPTY = 2.2  # how many bare cells a block has to fill for each empty one that it takes along


def twin(grid, least=0.72):
    """Whether its left half is about its right half."""
    return (grid.full & grid.full[::-1]).sum() >= least * (grid.full | grid.full[::-1]).sum()


def mirrored(block, middle):
    return block._replace(middle=block.middle * (-1, 1, 1) + (2 * middle, 0, 0), axes=block.axes * (-1, 1, 1))


def thickest(bare, many=2):
    """The places with the most bare cells round them, well apart from each other."""
    out = []
    for spread in np.array((0.06, 0.028)) * max(bare.shape):
        field = blurred(bare, spread) * bare
        for _ in range(many):
            at = np.unravel_index(ties.highest(field), field.shape)
            if field[at] <= 0:
                break
            out.append(np.array(at) + 0.5)
            field[tuple(slice(max(0, int(i - 3 * spread)), int(i + 3 * spread) + 1) for i in at)] = 0
    return out


def strand(bare, at, steps=9):
    """A drum along whatever is bare round a place, as thick and as long as that is, so that a leg or a staff is found whichever way it goes. steps: how many cells along it that
    looks."""
    low = np.maximum(at.astype(int) - steps, 0)
    near = bare[tuple(slice(a, a + 2 * steps + 1) for a in low)]
    held = np.zeros(near.shape, bool)
    held[tuple(np.minimum(at.astype(int) - low, np.array(near.shape) - 1))] = True
    for _ in range(steps):
        for axis in range(3):
            row = np.moveaxis(held, axis, 0)
            row[1:] |= row[:-1].copy()
            row[:-1] |= row[1:].copy()
        held &= near
    spots = np.argwhere(held) + 0.5 + low if held.any() else at[None]
    spread, ways = np.linalg.eigh(np.cov(spots.T) if len(spots) > 3 else np.eye(3))
    wide = np.sqrt(np.maximum(spread, 0.1))
    return Block("drum", spots.mean(0), ways.T * np.sign(np.linalg.det(ways)), np.array([wide[0] * 1.9, wide[1] * 1.9, wide[2] * 1.7]).clip(0.8), 0.0)


def grown(worth, at, middle=None):
    """The egg that takes the most of what's worth having round a place, found by pushing its sides out and in for as long as that helps. middle: where it has to stand square to, if
    anywhere."""
    return climbed(worth, Block("egg", np.array([middle, *at[1:]]) if middle is not None else at, np.eye(3), np.full(3, 2.5), 0.0), middle, (4.0, 2.0))


def shaped(worth, egg, middle=None):
    """The kind of block that does it better than an egg, tapered and turned as suits it best."""
    ways = np.eye(3), np.eye(3)[[1, 2, 0]], np.eye(3)[[2, 0, 1]]
    starts = [egg] + [Block(kind, egg.middle, turn @ egg.axes, turn @ egg.half * 0.8, 0.0) for kind in ("drum", "box") for turn in (ways if kind == "drum" else ways[:1])]
    best = ties.best((climbed(worth, one, middle, (2.0,)) for one in starts), lambda one: worthy(worth, one) * (1 - 0.2 * abs(one.taper)))  # plain ones first
    return climbed(worth, best, middle, (1.0, 0.5))


def climbed(worth, block, middle, steps):
    """The best block that can be reached from one by small changes. Each that helps is kept, and goes on for as long as it does. steps: how large they are in cells, one size after the
    other."""
    now = worthy(worth, block)
    for step in steps:
        for _ in range(8):
            before = now
            for change in changes(block, step, middle):
                while (other := change(block)) and (much := worthy(worth, other)) > now:
                    block, now = other, much
            if now <= before * 1.004:
                break
    return block


def changes(block, step, middle):
    """Every way to change a block a little, each as a function that gives the changed one, or None where it can't go on that way."""

    def side(i, by, way):
        def moved(one):
            half = one.half.copy()
            half[i] = max(half[i] + (by if way == 0 else by / 2), 0.6)  # as thin as a sheet, and no thinner
            gone = half[i] - one.half[i]
            return one._replace(half=half, middle=one.middle + one.axes[i] * way * gone) if gone else None

        return moved

    def aside(i, by):
        return lambda one: one._replace(middle=one.middle + one.axes[i] * by)

    def narrowed(by):
        return lambda one: one._replace(taper=one.taper + by) if abs(one.taper + by) < 0.95 else None

    def turned(i, by):
        j, k, about = (i + 1) % 3, (i + 2) % 3, np.eye(3)
        about[j, j] = about[k, k] = np.cos(by)
        about[j, k], about[k, j] = -np.sin(by), np.sin(by)
        return lambda one: one._replace(axes=one.axes @ about.T)

    for i in range(3):
        across = middle is not None and abs(block.axes[i, 0]) > 0.9  # one that stands across the middle grows to both sides at once
        yield from (side(i, by, way) for by in (step, -step) for way in ((0,) if across else (1, -1)))
        yield from (aside(i, by) for by in (step / 2, -step / 2) if not across)
    if block.kind != "egg":
        yield from (narrowed(by) for by in (0.12, -0.12))
    yield from (turned(i, by) for i in (range(3) if middle is None else (0,)) for by in (np.radians(3 * step), -np.radians(3 * step)))


def worthy(worth, block):
    """What a block takes, all together. That's asked at so many places in it, spread as evenly as can be, which is as exact for a large block as for a small one. What sticks out of the
    grid is as empty as what's empty in it."""
    spots = PLACES[block.kind].copy()
    wide = 1 + block.taper * spots[:, 2:]
    spots[:, :2] *= wide
    at = np.floor(spots * block.half @ block.axes + block.middle).astype(int)
    there = ((at >= 0) & (at < worth.shape)).all(1)
    held = np.full(len(at), -EMPTY)
    held[there] = worth[tuple(at[there].T)]
    return float((held * wide[:, 0] ** 2).mean() * np.prod(block.half)) * ROOM[block.kind]


ROOM = {"box": 8.0, "drum": 2 * math.pi, "egg": 4 / 3 * math.pi}  # how much space there is in one of each that reaches 1 along each of its axes


def _places(many=3000):
    """Places in each kind of block, none of which is close to another."""
    a, b, c = ((np.arange(many) + 0.5) * share % 1 for share in (0.8191725134, 0.6710436067, 0.5497004779))  # the golden section's counterpart for three directions
    x, y = np.cos(math.tau * a), np.sin(math.tau * a)
    ring = np.sqrt(1 - (2 * b - 1) ** 2)
    return {"box": 2 * np.stack([a, b, c], 1) - 1, "drum": np.stack([np.sqrt(c) * x, np.sqrt(c) * y, 2 * b - 1], 1), "egg": np.cbrt(c)[:, None] * np.stack([ring * x, ring * y, 2 * b - 1], 1)}


PLACES = _places()


def within(shape, block, grow=0.0):
    """Which cells of a grid lie in a block, as the part of the grid that holds it and which there are inside. grow: so many cells farther out as well."""
    half = block.half + grow
    reach = np.abs(block.axes).T @ (half * (1 + abs(block.taper), 1 + abs(block.taper), 1))
    first = np.floor(block.middle - reach).astype(int).clip(0, np.array(shape) - 1)
    last = np.ceil(block.middle + reach).astype(int).clip(first + 1, shape)
    place = tuple(slice(a, b) for a, b in zip(first, last))
    off = [np.arange(a, b) + 0.5 - m for a, b, m in zip(first, last, block.middle)]
    x, y, z = (((off[0] * axis[0])[:, None, None] + (off[1] * axis[1])[None, :, None] + (off[2] * axis[2])[None, None, :]) / side for axis, side in zip(block.axes, half))
    if block.kind == "egg":
        return place, x * x + y * y + z * z <= 1
    wide = 1 + block.taper * z
    return place, ((x * x + y * y <= wide * wide) if block.kind == "drum" else (np.maximum(np.abs(x), np.abs(y)) <= wide)) & (np.abs(z) <= 1)
