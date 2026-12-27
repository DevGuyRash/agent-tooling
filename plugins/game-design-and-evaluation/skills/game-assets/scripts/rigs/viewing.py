"""How to look at a part of a model, or at all of it from near by, with nothing in the way. Plain numbers from the points on its surface, without
Blender: each stands for a small disc of it, and what lies behind another disc can't be seen.
"""
from __future__ import annotations

import math
from typing import Callable, NamedTuple

import numpy as np

from ties import even, highest, highest_first

from . import choosing, framing, reading

GRID = 96  # dots at most across the small pictures that are drawn to see what covers what
EDGE = 0.12  # how squarely a surface has to face the camera at least for it to be seen, and not just its edge
SLACK = 1.0, 0.3  # how far behind the nearest surface something still counts as part of it, in widths of what each point stands for, and behind a flat one
LIKES = {  # from how far up each kind of place is looked at best, as shares for these degrees. What stands on the ground is looked at from low down
    "ups": [-90, -45, -12, 0, 12, 30, 60, 90],
    "ground": [0.3, 0.4, 0.55, 0.9, 1, 0.75, 0.35, 0.2],
    "planted": [0.3, 0.4, 0.55, 0.9, 1, 0.75, 0.35, 0.2],
    "lifted": [0.6, 0.9, 1, 1, 0.8, 0.5, 0.3, 0.2],
    "": [0.45, 0.55, 0.85, 1, 1, 1, 0.8, 0.6],
}


class Look(NamedTuple):
    """A camera told by what it looks at, so that it can swing round that, come nearer or follow it."""

    aim: np.ndarray
    around: float
    up: float
    lens: float
    far: float
    lean: float = 0.0

    @property
    def eye(self):
        return framing.Eye(self.aim + framing.toward(self.around, self.up) * self.far, framing.axes(self.around, self.up, self.lean), self.lens, self.far)

    def above(self, lowest):
        """The same from high enough that the camera isn't lower than this."""
        if lowest is None:
            return self
        return self._replace(up=max(self.up, math.degrees(math.asin(np.clip((lowest - self.aim[2]) / self.far, -1, 0.999)))))


def seen(model, eye, shape, points=None, normals=None):
    """Which points a camera sees, how squarely each faces it, less than 0 where it's seen from behind, and how far away the nearest surface is in every dot
    of a small picture. Each point is drawn as the disc of the surface that it stands for, lying as the surface does there. points, normals: where they
    are, if that isn't where they were read."""
    points, normals, apart = model.points if points is None else points, model.normals if normals is None else normals, model.closer.apart
    side, high = framing.half(eye.lens, shape)
    local, facing = (points - eye.at) @ eye.turn, normals @ eye.turn
    depth = -local[:, 2]
    ahead = depth > 1e-3 * eye.far
    safe = np.where(ahead, depth, 1.0)
    about = ahead & (np.abs(local[:, 0]) < side * safe) & (np.abs(local[:, 1]) < high * safe) & (depth < 2 * eye.far)
    size = float(np.median(apart[about] / safe[about])) * 1.2 / side / 2 if about.any() else 0.0  # of a disc, in widths of the picture
    wide = int(np.clip(3 / max(size, 1e-9), 28, GRID))  # nothing is gained by many dots where each point covers a lot of them
    tall = max(8, round(wide * high / side))
    dot = 2 * side * safe / wide  # metres to a dot there
    x, y, reach = (0.5 + local[:, 0] / safe / side / 2) * wide, (0.5 - local[:, 1] / safe / high / 2) * tall, 1.2 * apart  # the discs overlap, or one could look through a wall
    along = facing[:, 2] - (facing[:, :2] * local[:, :2]).sum(1) / safe  # how much it faces along the line of sight to it
    lean = facing[:, :2] / np.copysign(np.maximum(np.abs(along), 0.1), along)[:, None]
    slopes = lean * [1, -1] * dot[:, None]  # how much farther away its surface is a dot to the right of it and a dot below
    column, row = np.floor(np.where(ahead, x, -99)).clip(-99, wide + 99).astype(int), np.floor(np.where(ahead, y, -99)).clip(-99, tall + 99).astype(int)
    near, many = np.full((tall, wide), np.inf), reach / dot  # dots from the middle of a disc to its edge
    behind = depth + np.where(model.flat, SLACK[1], SLACK[0]) * apart + 5e-4 * depth
    middle = slopes[:, 0] * (column + 0.5 - x) + slopes[:, 1] * (row + 0.5 - y)  # how much farther away its surface is in the middle of the dot it's in
    middle = np.where(np.abs(along) < 0.2, np.clip(middle, -reach, reach), middle)  # seen from its edge, a disc goes no farther than it reaches
    there = ahead & (x > -many) & (x < wide + many) & (y > -many) & (y < tall + many)
    for low, most in ((0, 0.7), (0.7, 1.5), (1.5, 2.5), (2.5, 4.5), (4.5, np.inf)):
        here = np.flatnonzero(there & (many >= low) & (many < most))
        if most == np.inf:  # the few that are right before the camera, one after the other
            for i in here.tolist():
                out = int(math.ceil(min(many[i], GRID)))
                c, r = (np.arange(max(at - out, 0), min(at + out + 1, end)) for at, end in ((column[i], wide), (row[i], tall)))
                if len(c) and len(r):
                    aside, below = c + 0.5 - x[i], (r + 0.5 - y[i])[:, None]
                    deeper = slopes[i, 0] * aside + slopes[i, 1] * below
                    on = (aside**2 + below**2) * dot[i] ** 2 + deeper**2 < reach[i] ** 2
                    part = near[r[0] : r[-1] + 1, c[0] : c[-1] + 1]
                    np.minimum(part, np.where(on, behind[i] + deeper, np.inf), out=part)
            continue
        out = 0 if most < 1 else int(math.ceil(most))
        for down in range(-out, out + 1) if len(here) else ():
            for across in range(-out, out + 1):
                if across * across + down * down > (out + 0.5) ** 2:
                    continue
                c, r = column[here] + across, row[here] + down
                aside, below = c + 0.5 - x[here], r + 0.5 - y[here]
                deeper = slopes[here, 0] * aside + slopes[here, 1] * below if across or down else middle[here]
                on = (c >= 0) & (c < wide) & (r >= 0) & (r < tall)
                if across or down:
                    on &= (aside**2 + below**2) * dot[here] ** 2 + deeper**2 < reach[here] ** 2
                np.minimum.at(near, (r[on], c[on]), (behind[here] + deeper)[on])
    inside = ahead & (x >= 0) & (x < wide) & (y >= 0) & (y < tall)
    way = eye.at - points
    square = (normals * way).sum(1) / np.maximum(np.linalg.norm(way, axis=1), 1e-9)
    clear = inside & (np.abs(square) > EDGE) & ((square > 0) | ~model.single)
    clear[clear] = (depth + middle)[clear] <= near[row[clear], column[clear]]
    return clear, square, near


class Seen(NamedTuple):
    """What one look shows of each side of every point, the side that its normal points out of first."""

    square: np.ndarray  # how squarely it's seen, from 0 where it isn't or only from its edge to 1
    large: np.ndarray  # how large, as how many widths of the picture a metre of it would be
    fine: np.ndarray  # how much there is that's seen better from nearer or from another side, from 0 where it's flat and all alike to 1
    way: int  # from which side, as a bit for each of eight round it, one for from above and one for from below


def shown(model, cubes, look, shape, points=None, normals=None):
    """What a look shows. cubes: of a size to compare what lies next to each other in. points, normals: as for seen()."""
    points, eye = model.points if points is None else points, look.eye
    clear, square, _ = seen(model, eye, shape, points, normals)
    depth = np.maximum((eye.at - points) @ eye.turn[:, 2], 1e-3 * eye.far)
    sides = np.stack([clear & (square > 0), clear & (square < 0)])
    way = 8 if look.up > 60 else 9 if look.up < -60 else int(round(look.around / 45)) % 8
    large = sides * np.abs(square) / depth / 2 / framing.half(eye.lens, shape)[0]
    return Seen(sides * np.minimum(2 * np.abs(square), 1), large, sides * _fine(model, cubes, sides.any(0)), 1 << way)


def _fine(model, cubes, some):
    """How far the surface turns and how much its colours differ from one spot to the next, among only those points that can be seen. What a model's parts
    are worth is told by comparing them with the rest of it. This isn't, so it can be nothing all over."""
    many = np.bincount(cubes.of, some, cubes.many)
    mean = lambda values: np.bincount(cubes.of, values * some, cubes.many) / np.maximum(many, 1)
    spread = lambda values: np.maximum(mean(values**2) - mean(values) ** 2, 0)
    differs = np.sqrt(sum(spread(values) for values in (*np.cbrt(model.colours).T, 0.5 * model.rough, 0.5 * model.metal)))
    turns = np.where(many > 1, reading.bends(model.normals, mean), 0)
    return np.clip(np.maximum(turns / 0.02, differs / 0.06), 0, 1)[cubes.of]


class Known:
    """What has been seen of a model so far, so that it can be said whether another look would add to that."""

    def __init__(self, sides):
        """sides: how much surface each side of every point stands for."""
        self.sides = sides
        self.square, self.large, self.ways = np.zeros(sides.shape), np.zeros(sides.shape), np.zeros(sides.shape, int)

    @property
    def shown(self):
        """Which points something has shown, from in front and from behind."""
        return self.square > 0

    def learn(self, seen):
        self.square, self.large = np.maximum(self.square, seen.square), np.maximum(self.large, seen.large)
        self.ways |= np.where(seen.large > 0, seen.way, 0)

    def news(self, seen):
        """How much of what a look shows is new, from 0 to 1: surface that nothing has shown yet or only at a slant, and what's fine enough to be worth
        seeing from nearer or from another side. Something flat that's the same all over is seen once and that's all there is to it. Less than 0 where
        it shows next to nothing of the model."""
        there = seen.large > 0
        much = (there * self.sides).sum()
        if much < 0.004 * self.sides.sum():
            return -1.0
        nearer = np.clip(np.log2(np.where(there, seen.large, 1) / np.maximum(self.large, 1e-9)), 0, 1)
        aside = 0.5 * ((self.ways & seen.way) == 0) * (seen.large > 0.6 * self.large)
        new = np.maximum(seen.square - self.square, seen.fine * np.maximum(nearer, aside)) * there
        return float((new * self.sides).sum() / much)


def approach(model, place, shape, floor=None, glass=True, lens=50.0, points=None, normals=None, counts=None, ways=160):
    """The best way to look at a place from close by, and how much of it can be seen from there, from 0 to 1. floor: how high the camera has to stay.
    glass: whether it may look up through that at what faces down. points, normals: as for seen().
    counts: how much each side of every point matters, where that isn't the same."""
    points, normals = model.points if points is None else points, model.normals if normals is None else normals
    apart, reach = model.closer.apart, place.reach
    off = points - place.at
    out = np.linalg.norm(off, axis=1)
    mine = np.flatnonzero(out < reach)
    if len(mine) < 3:
        mine = highest_first(-out)[: min(12, len(out))]
    weight = model.area[mine] * (0.25 + model.worth[mine]) * (1.0 if counts is None else counts[:, mine])
    front, back = np.broadcast_to(weight, (2, len(mine)))
    toward = reading.around(ways)
    faces = normals[mine] @ toward.T
    shows = front @ np.maximum(faces, 0) + 0.75 * (back * ~model.single[mine]) @ np.maximum(-faces, 0)
    ups = np.degrees(np.arcsin(toward[:, 2]))
    likes = shows / max(shows.max(), 1e-12) * np.interp(ups, LIKES["ups"], LIKES.get(place.kind, LIKES[""]))
    if place.kind == "face":  # which nobody looks at from behind
        likes = likes * np.interp(toward @ place.toward, [-0.2, 0.4, 0.75, 0.9, 1], [0.02, 0.15, 0.75, 1, 0.95])
    best = None
    for through in dict.fromkeys((lens, min(lens, 32.0), min(lens, 21.0))):  # where there's no room to stand back, a shorter lens lets it come nearer
        far = 1.06 * reach / min(framing.half(through, shape))
        score = likes * _free(off, out, apart, toward, reach, far) ** 2
        if floor is not None:
            under = place.at[2] + toward[:, 2] * far < floor + 0.004 * model.size
            never = not glass or place.kind in ("ground", "planted")  # whether something touches the ground is to be seen from above that
            score = np.where(under, score * (0 if never else 0.02 if place.toward[2] > -0.35 else 1), score)
        for i in highest_first(score)[:5]:
            look = Look(place.at, math.degrees(math.atan2(toward[i, 0], -toward[i, 1])) if abs(ups[i]) < 88 else 0.0, float(ups[i]), through, far)
            clear, square, near = seen(model, look.eye, shape, points, normals)
            filled = float((near < 0.45 * far).mean())  # how much of the picture is something that hangs before the lens
            share = float(np.where(square[mine] > 0, front, back) @ clear[mine] / np.maximum(front, back).sum()) * max(1 - 1.6 * filled, 0)
            mark = round(share * (0.4 + 0.6 * score[i] / max(score.max(), 1e-12)) * (1.0 if through == lens else 0.8), 7)  # as even() has it, or the last digit would settle a tie
            if best is None or mark > best[0]:
                best = mark, share, look
            if share > 0.8:
                break
        if best[1] > 0.3:
            break
    return best[2], best[1]


def _free(off, out, apart, toward, reach, far):
    """For every direction, how much of the way from a place to a camera there is free, from 0 to 1. Something right before the lens closes it."""
    free, some = np.ones(len(toward)), np.flatnonzero((out > 0.75 * reach) & (out < 1.05 * far))
    if not len(some):
        return free
    off, out, apart = off[some].astype(np.float32), out[some].astype(np.float32), apart[some].astype(np.float32)
    for start in range(0, len(toward), 48):
        way = toward[start : start + 48].astype(np.float32)
        along = off @ way.T
        aside = np.sqrt(np.maximum(out[:, None] ** 2 - along**2, 0))
        between = (along > 0.35 * reach) & (along < 0.985 * far)
        cone = np.maximum(reach * (1 - along / far), 1e-9)
        covers = np.where(between & (aside < cone + apart[:, None]), (0.8 * apart[:, None] / np.maximum(cone, 0.8 * apart[:, None])) ** 2, 0).sum(0)
        lens = np.sqrt(np.maximum(out[:, None] ** 2 - 2 * far * along + far * far, 0)).min(0)
        free[start : start + 48] = np.exp(-1.5 * covers) * np.clip((lens / far - 0.06) / 0.1, 0, 1)
    return free


# --- all of it ------------------------------------------------------------------------------------------------------------------------------


def thin_as_a_card(model):
    """Whether it stands there like a card or a coin on its edge, with two sides to look at and next to nothing between them, and from how many degrees
    round its first side is seen. Nothing if it isn't such a thing."""
    x, y, z = np.maximum(model.high - model.low, 1e-9)
    return (0.0 if y < x else 90.0) if min(x, y) < 0.07 * max(x, y) and z > 0.5 * max(x, y) else None


def round_all_over(model, cubes):
    """Whether it looks the same from every side, as a coin, a vase or a ball does: turned a little it falls onto itself, with the same colours in the same
    places. cubes: of a size to compare what lies next to each other in."""
    colours = np.stack([cubes.mean(values) for values in np.cbrt(model.colours).T], 1)
    steps = 0.5 * cubes.side * np.array([(0, 0, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)])
    for turn in (45, 100):
        off = model.points - model.middle
        there = np.stack([math.cos(math.radians(turn)) * off[:, 0] - math.sin(math.radians(turn)) * off[:, 1], math.sin(math.radians(turn)) * off[:, 0] + math.cos(math.radians(turn)) * off[:, 1], off[:, 2]], 1)
        met = np.stack([cubes.find(cubes.place(there + model.middle + step)) for step in steps])
        alike = (met >= 0) & (np.abs(colours[met] - colours[cubes.of]).max(2) < 0.07)
        if model.area @ alike.any(0) < 0.98:
            return False
    return True


def lies(model):
    """Whether it's so low and broad that one looks down on it."""
    return model.tall < 0.3 * float(np.ptp(model.tips[:, :2], axis=0).min())


def circle(model, shape, up, lens, room=0.07):
    """How far a camera has to stay that goes round all of it at one distance and one height."""
    side, high = framing.half(lens, shape)
    need = 0.0
    for around in range(0, 360, 10):
        x, y, z = ((model.tips - model.middle) @ framing.axes(around, up)).T
        need = max(need, (z + np.abs(x) / side / (1 - 2 * room)).max(), (z + np.abs(y) / high / (1 - 2 * room)).max())
    return float(need)


class Loop(NamedTuple):
    """A way round a model from near by."""

    name: str
    look: Callable  # gives the Look for how far along it one is, from 0 to 1
    many: int  # how many pictures it takes to see all there is along it


def loops(model, shape, lens, begin=0.0):
    """Round it from near by: once, or twice at two heights where it's taller than fits the picture. Round something compact that's a circle, along
    something long it goes straight, and past something thin along one side and then along the other. begin: from how many degrees round."""
    side, high = framing.half(lens, shape)
    broad = float(np.ptp(model.tips[:, :2], axis=0).min())
    shows = float(np.clip(max(0.62 * model.tall, 0.42 * broad), 0.16 * model.size, 0.6 * model.size))  # metres of it that fill the picture's height
    away, stops = shows / high / 2, 72
    card = thin_as_a_card(model)
    if card is None:
        aims, arounds, low, top, long = _outline(model, away, side, shows, stops, begin)
    else:
        aims, arounds, low, top, long = _two_sides(model, card, away, side, stops)
    whole = np.arange(stops + 1) / stops
    find = lambda values, share: float(np.interp(share % 1, whole, np.append(values, values[0])))
    steep = 36 if lies(model) else 17

    many = int(np.clip(round((long - 2 * math.pi * away * (card is None)) / (1.4 * away * side)), 6, 12))

    def level(name, height, up, wave=0.0, later=0.0):
        """One loop. height: the middle of what it looks at, at every stop. later: by how many pictures it begins farther round."""

        def look(share):
            share += later / many
            swing = math.cos(4 * math.pi * share)  # now a little from above, and now from below
            aim = np.array([find(aims[:, 0], share), find(aims[:, 1], share), find(height, share) + 0.12 * shows * wave * swing])
            i, k = int(share % 1 * stops), share % 1 * stops % 1
            after = arounds[(i + 1) % stops]
            step = (after - arounds[i] + 180) % 360 - 180 if card is None or i != stops // 2 - 1 and i != stops - 1 else 0.0
            return Look(aim, arounds[i] + step * k, up + 19 * wave * swing, lens, away * 1.15)

        return Loop(name, look, many)

    if np.median(top - low) > 1.25 * shows:  # the second one looks from between where the first one did
        return [level("its upper part", top - 0.44 * shows, 20), level("its lower part", low + 0.42 * shows, -3, later=0.5 * (card is None))]
    return [level("", (low + top) / 2, steep, 1.0)]


def _outline(model, away, side, shows, stops, begin):
    """Round a model's outline at one distance: what the camera looks at in plan at every stop, from how many degrees round, from how low up to how high the
    model goes there, and how long the way is."""
    turns = np.radians(begin) + np.linspace(0, 2 * math.pi, 721)
    out = np.stack([np.sin(turns), -np.cos(turns)], 1)  # from its front round to its left
    flat = (model.tips - model.middle)[:, :2]
    ring = flat[even(flat @ out.T).argmax(0)] + out * away
    gone = np.append(0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1)))
    long, short = np.ptp(flat, axis=0).max(), np.ptp(flat, axis=0).min()
    walked = np.arange(stops) / stops * gone[-1] if long > 2.2 * short else np.interp(np.arange(stops) / stops, np.linspace(0, 1, 721), gone)  # by the way walked, or by the angle
    at, way = (np.stack([np.interp(walked, gone, values[:, i]) for i in (0, 1)], 1) for values in (ring, out))
    way /= np.linalg.norm(way, axis=1)[:, None]
    low, top, spare, points = np.zeros(stops), np.zeros(stops), np.zeros(stops), model.points - [*model.middle[:2], 0]
    for i in range(stops):
        off = points[:, :2] - at[i]
        aside, ahead = np.abs(off @ [-way[i, 1], way[i, 0]]), -(off @ way[i])
        some = aside < max(0.6 * away * side, aside.min() + 0.02 * model.size)
        near = ahead[some].min()
        low[i], top[i] = np.quantile(points[some & (ahead < near + 0.7 * shows), 2], (0.04, 0.96))
        spare[i] = max(near - away, 0)  # where its outline bulges out elsewhere, it can go nearer to what is here
    spare = np.stack([np.roll(spare, i) for i in range(-3, 4)]).min(0)
    spare, low, top = (_even(values) for values in (spare, low, top))
    aims = at - way * (away * 1.15 + spare)[:, None] + model.middle[:2]
    return aims, np.degrees(np.arctan2(way[:, 0], -way[:, 1])) % 360, low, top, gone[-1]


def _even(values, wide=4):
    """Values round a loop, averaged with their neighbours."""
    return sum(np.roll(values, i) for i in range(-wide, wide + 1)) / (2 * wide + 1)


def _two_sides(model, card, away, side, stops):
    """The same for something thin, along one side of it and then along the other."""
    half, long = stops // 2, float(np.ptp(model.tips[:, 0 if card == 0 else 1]))
    t = np.linspace(-0.5, 0.5, half)
    travel = max(long - 1.3 * away * side, 0.0)
    aims, arounds = [], []
    for front in (card, card + 180):
        aims.append(model.middle[:2] + np.outer(t * travel, framing.axes(front, 0)[:2, 0]))
        arounds.append(front + 70 * t)
    ones = np.ones(stops)
    return np.concatenate(aims), np.concatenate(arounds) % 360, ones * model.low[2], ones * model.high[2], 2 * long


def _meets(cubes, spots, ways, far):
    """For every spot and every way from there the first cube one meets, or -1 where there's none, and how far away that is."""
    met, away = np.full((len(spots), len(ways)), -1), np.full((len(spots), len(ways)), np.inf)
    for out in np.arange(1, far / cubes.side, 0.8) * cubes.side:
        found = cubes.find(cubes.place((spots[:, None] + ways[None] * out).reshape(-1, 3))).reshape(met.shape)
        new = (found >= 0) & (met < 0)
        met[new], away[new] = found[new], out
    return met, away


def closed_in(cubes, spot, size):
    """How much of all there is round a spot is shut off by the model, from 0 to 1. Hardly any light gets to where all of it is."""
    return float((_meets(cubes, spot[None], reading.around(48), 1.8 * size)[0] >= 0).mean())


class Stand(NamedTuple):
    """Somewhere to stand inside a model."""

    at: np.ndarray  # where one's eyes are there
    around: float  # from how many degrees round one looks, to see as much of the inside as can be
    far: float  # how many metres away most of that is
    clear: float  # how much free space there is round it

    def look(self, around, up, lens):
        """What one sees from there, looking the other way from so many degrees round and from so far up."""
        return Look(self.at - framing.toward(around, up) * self.far, around, up, lens, self.far)


def inside(model, cubes, tries=500, many=5):
    """Where to stand inside a model that's a room, a cave or a cabin: in the middle first, and then as far from there and from each other as there's space.
    There's nowhere where it has no inside. That of something solid is none, since nobody ever sees the backs of its surfaces."""
    rng = np.random.default_rng(3)
    spots = model.low + rng.random((8 * tries, 3)) * (model.high - model.low)
    spots = spots[cubes.find(cubes.place(spots)) < 0][:tries]
    if len(spots) < 20:
        return []
    ways = reading.around(48)
    hit, _ = _meets(cubes, spots, ways, 1.8 * model.size)
    facing = np.stack([cubes.mean(model.normals[:, i]) for i in range(3)], 1)
    sheet = cubes.mean((model.closer.thick == 0) * 1.0) > 0.5
    shows = np.where(hit >= 0, ((facing[hit] * -ways[None]).sum(2) > 0.15) | sheet[hit], False)
    fair = ((hit >= 0).mean(1) > 0.72) & (shows.sum(1) > 0.6 * np.maximum((hit >= 0).sum(1), 1))
    clear = lambda spots: np.array([np.linalg.norm(cubes.at - spot, axis=1).min() for spot in spots])
    if not fair.any() or clear(spots[fair]).max() < 0.09 * model.size:
        return []
    spots = _eye_high(model, cubes, spots[fair])
    free = clear(spots)
    chosen = [highest(free)]
    while len(chosen) < many:
        apart = np.linalg.norm(spots[:, None] - spots[chosen], axis=2).min(1) * (free > 0.35 * free.max())
        if apart.max() < 0.16 * model.size:
            break
        chosen.append(highest(apart))
    turns = np.arange(0, 360, 15)
    level = np.stack([[framing.toward(turn, up) for turn in turns] for up in (-25, -8, 10)])
    away = _meets(cubes, spots[chosen], level.reshape(-1, 3), 1.8 * model.size)[1].reshape(len(chosen), 3, -1)
    away = np.where(np.isfinite(away), away, 0).mean(1)  # out of a window there's nothing of it to be seen
    ahead = np.stack([np.roll(away, turn, 1) for turn in (-2, -1, 0, 1, 2)])  # what lies in the picture, for every way to look
    best = even(ahead.mean(0)).argmax(1)
    far = [away[0] if k == 0 else ahead[:, k, best[k]] for k in range(len(chosen))]  # from the middle one looks all round
    return [Stand(spots[i], float(turns[best[k]] + 180) % 360, max(float(np.median(far[k])), 0.02 * model.size), float(free[i])) for k, i in enumerate(chosen)]


def _eye_high(model, cubes, spots):
    """Spots inside a model moved to where the eyes of somebody are who stands there, as far as nothing is in between."""
    down, up = (_meets(cubes, spots, np.array([[0.0, 0.0, way]]), 1.8 * model.size)[1][:, 0] for way in (-1, 1))
    floors, roofs = np.maximum(spots[:, 2] - down, model.low[2]), np.minimum(spots[:, 2] + up, model.high[2])
    low = np.quantile(floors, 0.1)  # what's in between stands on the floor there
    floors = np.where((floors > low + 1.2 * choosing.EYES) & (roofs > floors + 1.1 * choosing.EYES), floors, low)  # unless it's the next one up
    eyes = floors + np.minimum(choosing.EYES, 0.62 * (np.quantile(roofs, 0.9) - low))
    free = np.where(eyes < spots[:, 2], spots[:, 2] - eyes < down, eyes - spots[:, 2] < up) & (eyes < model.high[2])
    moved = np.column_stack([spots[:, :2], eyes])[free]
    moved = moved[cubes.find(cubes.place(moved)) < 0]
    return moved if len(moved) else spots


def lanterns(cubes, stands, points, normals, size):
    """Lamps to hang where one can stand inside a model, so that its inside is about as bright everywhere, as (x, y, z, how many metres away one of them
    makes white paper about white). points, normals: what's to be lit. None hangs near a wall, which it would burn out."""
    at = np.array([stand.at for stand in stands if stand.clear > 0.6 * stands[0].clear][:4])
    above = np.minimum(_meets(cubes, at, np.array([[0.0, 0.0, 1.0]]), 1.8 * size)[1][:, 0], 1.0)
    at = at + np.outer(0.5 * above, [0, 0, 1])
    way = at[:, None] - points
    far = np.maximum(np.linalg.norm(way, axis=2), 0.05 * size)
    light = (np.abs((way * normals).sum(2)) / far**3).sum(0)
    strong = min(0.6 / max(float(np.median(light)), 1e-12), 1.3 / max(float(np.quantile(light, 0.95)), 1e-12))
    return np.column_stack([at, np.full(len(at), math.sqrt(strong))])


def natural(model):
    """How far up to look from on the way round all of it."""
    return 35.0 if lies(model) else float(np.clip(choosing.natural(model), 6, 16))
