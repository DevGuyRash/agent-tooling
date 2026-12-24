"""How a stiff thing falls among soft ones, with weight, friction and its true centre, so that a spider falls unlike a train and nobody has to draw it.

The thing is a field that says how far any place is from its surface. Whatever it can hit is a ball: soft ones belong to toys, which hang on springs where they lie, give way, push back and
pass a blow on to those beside them. Fixed ones make edges. Many falls that begin a little differently run side by side, so that one can be chosen that ends the way it's wanted. It's all
plain numbers in steps too small to see, and nothing here opens Blender. Lengths are in metres, z is up, and weights are shares of the thing's.

The same beginning has to have the same end. But a sum comes out otherwise in its last digit by how many threads share it, and in a fall such a difference grows until it lands elsewhere. So
after every step all that goes on into the next one is rounded to KEPT digits.
"""
import math

import numpy as np

from .heap import ends

PULL = 9.8
RATE = 420  # steps a second, at least
KEPT = 7
RUBS, SLIDES = 0.55, 0.24  # how much plush and metal hold back what slides over them


def crossed(a, b):
    """np.cross for rows of three, without what makes that slow."""
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)


def turned(by):
    """The turns about axes by their own lengths in radians, as (many, 3, 3)."""
    angle = np.linalg.norm(by, axis=-1)[..., None, None] + 1e-12
    x, y, z = np.moveaxis(by / angle[..., 0], -1, 0)
    o = np.zeros_like(x)
    k = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def between(now, wanted):
    """About which axis and how far something still has to turn: from (many, 3, 3) to (many, 3)."""
    way = wanted @ np.swapaxes(now, -1, -2)
    axis = np.stack([way[..., 2, 1] - way[..., 1, 2], way[..., 0, 2] - way[..., 2, 0], way[..., 1, 0] - way[..., 0, 1]], -1)
    sine = np.linalg.norm(axis, axis=-1, keepdims=True) / 2
    angle = np.arctan2(sine, (np.trace(way, axis1=-2, axis2=-1)[..., None] - 1) / 2)
    return axis / (2 * sine + 1e-9) * angle


class Body:
    """A stiff thing that weighs 1. spots: many, all over its surface."""

    def __init__(self, spots, cells=52, margin=0.15):
        low, high = spots.min(0) - margin, spots.max(0) + margin
        self.cell = float((high - low).max()) / cells
        self.shape = np.ceil((high - low) / self.cell).astype(int) + 1
        far, inside, wall = self.field(spots, low)
        corners = low + self.cell * np.stack(np.meshgrid(*map(np.arange, self.shape), indexing="ij"), -1)
        much = inside + 0.5 * wall
        self.middle = np.round((corners * much[..., None]).sum((0, 1, 2)) / much.sum(), KEPT)
        off = (corners - self.middle)[much > 0]
        much = much[much > 0] / much.sum()
        self.heavy = (much @ np.einsum("ni,ni->n", off, off)) * np.eye(3) - (off * much[:, None]).T @ off + np.eye(3) * 0.4 * self.cell**2  # how hard it is to turn
        self.heavy = np.round(self.heavy, KEPT + 2)
        self.low = low - self.middle
        self.table = np.concatenate([far[..., None], np.stack(np.gradient(far, self.cell), -1)], -1).reshape(-1, 4).astype(np.float32)
        self.along = np.array([self.shape[1] * self.shape[2], self.shape[2], 1])
        self.eight = np.array([[a, b, c] for a in (0, 1) for b in (0, 1) for c in (0, 1)])
        self.spots = spots - self.middle
        self.ends = ends(self.spots)
        sides = np.ptp(spots, axis=0)
        room = max(float(inside.sum() + 0.3 * wall.sum()) * self.cell**3, 1e-5)
        self.air = 0.6 * 0.5 * np.array([sides[1] * sides[2], sides[0] * sides[2], sides[0] * sides[1]]) * 1.2 / (90 * room)  # how much air holds it back, seen along each axis

    def field(self, spots, low):
        """How far each corner of the grid is from the surface, less than 0 inside. Each corner asks those around it which spot is nearest, from far off to right beside it."""
        shape, cell = tuple(self.shape), self.cell
        corners = low + cell * np.stack(np.meshgrid(*map(np.arange, shape), indexing="ij"), -1)
        nearest, far = np.full(shape, -1), np.full(shape, np.inf)
        spot = np.rint((spots - low) / cell).astype(int)
        nearest[tuple(spot.T)] = np.arange(len(spots))
        known = nearest >= 0
        far[known] = ((corners[known] - spots[nearest[known]]) ** 2).sum(-1)
        steps = [2**i for i in range(int(math.log2(max(shape))) - 1, -1, -1)] + [1, 1]
        for step in steps:
            for axis in range(3):
                for way in (step, -step):
                    if step >= shape[axis]:
                        continue
                    to, of = [slice(None)] * 3, [slice(None)] * 3
                    to[axis], of[axis] = (slice(step, None), slice(None, -step)) if way > 0 else (slice(None, -step), slice(step, None))
                    to, of = tuple(to), tuple(of)
                    other = nearest[of]
                    long = np.where(other >= 0, ((corners[to] - spots[other]) ** 2).sum(-1), np.inf)
                    closer = long < far[to]
                    far[to] = np.where(closer, long, far[to])
                    nearest[to] = np.where(closer, other, nearest[to])
        far = np.sqrt(far)
        wall = far < 0.72 * cell
        out = np.zeros(shape, bool)
        out[0], out[-1], out[:, 0], out[:, -1], out[:, :, 0], out[:, :, -1] = (True,) * 6
        for _ in range(4 * max(shape)):  # what's outside spreads from the edges until the surface stops it
            grown = out.copy()
            grown[1:] |= out[:-1]
            grown[:-1] |= out[1:]
            grown[:, 1:] |= out[:, :-1]
            grown[:, :-1] |= out[:, 1:]
            grown[:, :, 1:] |= out[:, :, :-1]
            grown[:, :, :-1] |= out[:, :, 1:]
            grown &= ~wall
            if (grown == out).all():
                break
            out = grown
        inside = ~out & ~wall
        more = inside.astype(np.int8) - out.astype(np.int8)
        for axis in range(3):
            more = more + np.roll(more, 1, axis) + np.roll(more, -1, axis)
        return np.where(inside | (wall & (more > 0)), -far, far), inside, wall


class Soft:
    """Toys on springs. at: where the balls of each are while nothing touches it, as (toys, balls, 3). sizes: how large those are. down: how far each can be pressed down until the floor stops
    it, which it does nowhere unless you say."""

    def __init__(self, at, sizes, down=np.inf, weigh=0.30):
        self.at, self.sizes, self.weigh = np.asarray(at, float), np.asarray(sizes, float), weigh
        self.down = np.broadcast_to(np.asarray(down, float), len(self.at))
        self.middle = self.at.mean(1)
        self.arms = self.at - self.middle[:, None]
        off = np.linalg.norm(self.middle[:, None] - self.middle, axis=2)
        ties = np.exp(-((off / 0.24) ** 2)) * (off > 1e-6)
        self.ties = ties / np.maximum(ties.sum(1, keepdims=True), 1)

    def gives(self, moved, fast, push, twist):
        """How much faster each gets, from how far it has been moved, how fast it goes and what pushes it. All as (falls, toys, 3 for the way and 2 for the tilt). While something presses it, it
        gives back what it was given, and once it's free it swells up again slowly."""
        way, tilt = moved[..., :3], moved[..., 3:]
        far = np.einsum("kti,kti->kt", way, way)[..., None]
        beside = self.ties @ way - way * self.ties.sum(1)[:, None]
        calms = np.where(np.abs(push).sum(-1) > 0.2, 1.7, 5.0)[..., None]
        push = push - 15.0 * (1 + far / 0.011) * way + 26.0 * beside - calms * fast[..., :3]
        return np.concatenate([push / self.weigh, (twist - 1.3 * tilt - 0.075 * fast[..., 3:]) / (self.weigh * 0.016)], -1)


class Fall:
    """Falls of one body side by side. low, high: the box that it can't leave. edges: the middles of fixed balls, and edge: how large those are."""

    def __init__(self, body, soft, edges, edge, low, high, rate):
        self.body, self.soft, self.low, self.high = body, soft, low, high
        toys, balls = soft.at.shape[:2]
        self.base = np.concatenate([soft.at.reshape(-1, 3), edges, [[0, 0, -99.0]]])
        self.arms = np.concatenate([soft.arms.reshape(-1, 3), np.zeros((len(edges) + 1, 3))])
        self.sizes = np.concatenate([soft.sizes.ravel(), np.full(len(edges), edge), [0.0]])
        self.owner = np.concatenate([np.repeat(np.arange(toys), balls), np.full(len(edges) + 1, toys)])  # what's fixed belongs to one toy more that never moves
        self.toys, self.rate, self.steps, self.tired = toys, rate, math.ceil(RATE / rate), 0.0
        self.dt = 1 / (rate * self.steps)

    def begin(self, at, turn, speed=0.0, spin=0.0, moved=None, many=None):
        """at: where the middle of its weight is. Each may be given for all falls at once or one by one."""
        many = many or (len(at) if np.ndim(at) == 2 else 1)
        spread = lambda what, *shape: np.array(np.broadcast_to(np.asarray(what, float), (many, *shape)))
        self.many, self.at, self.turn = many, spread(at, 3), spread(turn, 3, 3)
        self.speed, self.spin = spread(speed, 3), spread(spin, 3)
        self.moved = np.zeros((many, self.toys + 1, 5))
        if moved is not None:
            self.moved[:, :-1] = moved
        self.fast = np.zeros_like(self.moved)
        self.time, self.count, self.calm, self.scale = 0.0, 0, np.zeros(many), np.ones(many)  # scale: how large it is, as a share of what it was
        self.rows = np.arange(many)[:, None]
        return self

    def held(self, which=0):
        """How one of the falls is now, to go on from there with resumed()."""
        return {name: getattr(self, name)[[which]] for name in ("at", "turn", "speed", "spin", "moved", "fast", "calm", "scale")} | {"time": self.time}

    def resumed(self, held, many=1):
        """Goes on from there, so many times over."""
        for name, was in held.items():
            setattr(self, name, np.repeat(was, many, 0) if name != "time" else was)
        self.many, self.rows, self.count = many, np.arange(many)[:, None], 0
        return self

    def look(self):
        """Finds out which balls it could touch within the next few steps."""
        every = self.base + self.moved[:, self.owner, :3]
        spot = (every - self.at[:, None]) @ self.turn / self.scale[:, None, None]
        reach = (self.sizes[:, None] + 0.05) / self.scale[:, None, None]
        near = ((spot > self.body.low + 0.15 - reach) & (spot < self.body.low + (self.body.shape - 1) * self.body.cell - 0.15 + reach)).all(2)
        most = max(int(near.sum(1).max()), 1)
        self.near = np.argsort(~near, axis=1, kind="stable")[:, :most]
        self.near[~np.take_along_axis(near, self.near, 1)] = len(self.base) - 1
        self.own, self.arm, self.size = self.owner[self.near], self.arms[self.near], self.sizes[self.near]

    def step(self, hand=None):
        """One small step. hand(fall): how it's pushed and twisted beside all that, as if it weighed 1 and were as easy to turn as a ball: (falls, 3) twice."""
        body, turn, many = self.body, self.turn, self.many
        if self.count % 6 == 0:
            self.look()
        heavy = turn @ body.heavy @ np.swapaxes(turn, 1, 2)
        wind = np.einsum("kji,kj->ki", turn, self.speed)
        push = np.array([0, 0, -PULL]) - np.einsum("kij,kj->ki", turn, body.air * wind * np.abs(wind))
        twist = -crossed(self.spin, np.einsum("kij,kj->ki", heavy, self.spin)) - 0.12 * np.einsum("kij,kj->ki", heavy, self.spin)
        # What it touches.
        moved, fast = self.moved[self.rows, self.own], self.fast[self.rows, self.own]
        tipped = lambda tilt, arm: np.stack([tilt[..., 1] * arm[..., 2], -tilt[..., 0] * arm[..., 2], tilt[..., 0] * arm[..., 1] - tilt[..., 1] * arm[..., 0]], -1)
        away = self.base[self.near] + moved[..., :3] + tipped(moved[..., 3:], self.arm) - self.at[:, None]
        spot = (away @ turn / self.scale[:, None, None] - body.low) / body.cell
        corner = np.rint(spot).astype(int)
        there = ((corner >= 0) & (corner < body.shape)).all(-1)
        flat = (corner @ body.along) * there
        k, m = np.nonzero(there & (body.table[flat, 0] * self.scale[:, None] < self.size + 0.9 * body.cell))
        soft_push, soft_twist = np.zeros((many, self.toys + 1, 3)), np.zeros((many, self.toys + 1, 2))
        if len(k):
            spot = spot[k, m]
            corner = np.clip(np.floor(spot).astype(int), 0, body.shape - 2)
            part = (spot - corner)[:, None]
            share = np.where(body.eight, part, 1 - part).prod(2)
            value = (body.table[(corner @ body.along)[:, None] + body.eight @ body.along] * share[..., None]).sum(1)
            value[:, 0] *= self.scale[k]
            deep = self.size[k, m] - value[:, 0]
            hit = deep > 0
            k, m, value, deep = k[hit], m[hit], value[hit], deep[hit]
        if len(k):
            way = np.einsum("nij,nj->ni", turn[k], value[:, 1:])
            way /= np.linalg.norm(way, axis=1, keepdims=True) + 1e-9
            at = away[k, m] - way * value[:, :1]  # from its middle to where they touch
            toy, size, arm = self.own[k, m], self.size[k, m], self.arm[k, m]
            metal = toy == self.toys
            goes = fast[k, m]
            rush = self.speed[k] + crossed(self.spin[k], at) - goes[:, :3] - tipped(goes[:, 3:], arm)
            into = np.einsum("ni,ni->n", rush, way)
            press = np.maximum(np.where(metal, 2400.0, 420.0 * (1 + 6 * deep / np.maximum(size, 0.01))) * deep + np.where(metal, 26.0, 5.0) * into, 0)
            press *= np.minimum(1.0, 900.0 / np.maximum(np.bincount(k, press, many), 1e-9))[k]
            along = rush - way * into[:, None]
            quick = np.linalg.norm(along, axis=1) + 1e-9
            force = -way * press[:, None] - along / quick[:, None] * np.minimum(np.where(metal, SLIDES, RUBS) * press, 26.0 * quick)[:, None]
            lever = crossed(at, force)
            push = push + np.stack([np.bincount(k, force[:, i], many) for i in range(3)], 1)
            twist = twist + np.stack([np.bincount(k, lever[:, i], many) for i in range(3)], 1)
            which, places = k * (self.toys + 1) + toy, many * (self.toys + 1)
            soft_push = -np.stack([np.bincount(which, force[:, i], places) for i in range(3)], 1).reshape(many, -1, 3)
            lever = crossed(at + self.at[k] - self.base[self.near[k, m]] + arm, -force)  # about the middle of the toy
            soft_twist = np.stack([np.bincount(which, lever[:, i], places) for i in range(2)], 1).reshape(many, -1, 2)
        # The walls and the floor.
        arms = body.ends @ np.swapaxes(turn, 1, 2) * self.scale[:, None, None]
        ends = arms + self.at[:, None]
        for axis, free, deep in [(i, 1, self.low[i] - ends[..., i]) for i in range(3)] + [(i, -1, ends[..., i] - self.high[i]) for i in range(2)]:
            if deep.max() <= 0:
                continue
            k, m = np.nonzero(deep > 0)
            fast_ = self.speed[k] + crossed(self.spin[k], arms[k, m])
            press = np.maximum(1500.0 * deep[k, m] - 36.0 * fast_[:, axis] * free, 0) / np.sqrt(np.bincount(k, minlength=many)[k])
            along = fast_.copy()
            along[:, axis] = 0
            quick = np.linalg.norm(along, axis=1) + 1e-9
            force = -along * (np.minimum(0.20 * press, 6.0 * quick) / quick)[:, None]
            force[:, axis] = press * free
            lever = crossed(arms[k, m], force)
            push = push + np.stack([np.bincount(k, force[:, i], many) for i in range(3)], 1)
            twist = twist + np.stack([np.bincount(k, lever[:, i], many) for i in range(3)], 1)
        gains = np.linalg.solve(heavy, twist[..., None])[..., 0]
        if hand is not None:
            more = hand(self)
            push, gains = push + more[0], gains + more[1]
        # What hardly moves any more lies down for good.
        self.calm = np.where(self.lively < 0.15 + 0.6 * self.tired, np.minimum(self.calm + self.dt * 2.0, 1), np.maximum(self.calm - self.dt * 8, 0))
        slows = 1 - np.minimum((self.calm[:, None] ** 2 * 26 + 12 * self.tired) * self.dt, 0.5)
        self.fast[:, :-1] += self.soft.gives(self.moved[:, :-1], self.fast[:, :-1], soft_push[:, :-1], soft_twist[:, :-1]) * self.dt
        self.moved += self.fast * self.dt
        self.moved[..., 3:] = np.clip(self.moved[..., 3:], -0.7, 0.7)
        lands = self.moved[:, :-1, 2] < -self.soft.down  # the floor holds those
        self.moved[:, :-1, 2] = np.maximum(self.moved[:, :-1, 2], -self.soft.down)
        self.fast[:, :-1, 2][lands] = 0
        self.speed = (self.speed + push * self.dt) * slows
        self.spin = (self.spin + gains * self.dt) * slows
        self.spin *= np.minimum(1, 20.0 / np.maximum(np.linalg.norm(self.spin, axis=1, keepdims=True), 1e-9))
        self.at = self.at + self.speed * self.dt
        turn = turned(self.spin * self.dt) @ turn
        self.turn = turn @ (1.5 * np.eye(3) - 0.5 * np.swapaxes(turn, 1, 2) @ turn)
        for name in ("at", "turn", "speed", "spin", "moved", "fast", "calm"):
            setattr(self, name, np.round(getattr(self, name), KEPT))
        self.time += self.dt
        self.count += 1

    def runs(self, frames, hand=None, rests=False):
        """Lets them go on for so many frames, and gives back how it is at each of them, as (frames, falls, ...): at and turn of the thing, how far every toy has been moved, how much is still
        going on, and how large the thing is. The first of them is how it was before. rests: whether all of it has to lie still at the end, for which it gets tired in the last second."""
        kept = []
        for i in range(frames):
            self.tired = max(1 - (frames - i) / self.rate, 0.0) * rests
            kept.append((self.at.copy(), self.turn.copy(), self.moved[:, :-1].copy(), self.lively, self.scale.copy()))
            if hand is None and self.calm.min() >= 1 and self.lively.max() < 0.004 and np.abs(self.fast).max() < 0.004:
                kept += kept[-1:] * (frames - len(kept))  # nothing happens any more
                break
            for _ in range(self.steps):
                self.step(hand)
        self.tired = 0.0
        return [np.array(what) for what in zip(*kept)]

    @property
    def lively(self):
        """How much is still going on in each: about how fast its surface moves, in metres a second."""
        return np.linalg.norm(self.speed, axis=1) + 0.35 * np.linalg.norm(self.spin, axis=1)
