"""How soft things lie on a heap in a box. Each is a few balls that belong together, and all of them sink and push each other away until they lie. Nothing here opens Blender."""
import numpy as np

SOFT = 0.90  # how close two of them come, as a share of the room they'd need if they were hard


class Heap:
    """Things in a box. middles, sizes: the balls of each, from its own middle. at, turn: where each is, and its 3 x 3 turn. shut: boxes that nothing may lie in, each as (from x, to x,
    from y, to y). slope: how high the heap may be at a spot, as slope(x, y). shapes: the ends() of each of them, which can reach farther than its balls, as paws and ears do, and mustn't stick
    through a wall or the floor."""

    def __init__(self, low, high, middles, sizes, at, turn, shut=(), slope=None, shapes=None):
        self.low, self.high, self.shut, self.slope = np.asarray(low, float), np.asarray(high, float), shut, slope
        self.middles, self.sizes = np.asarray(middles, float), np.asarray(sizes, float)
        self.at, self.turn = np.array(at, float), np.array(turn, float)
        self.own = np.repeat(np.arange(len(self.at)), self.middles.shape[1])
        self.shapes = shapes or ()

    def balls(self):
        return self.at[:, None] + np.einsum("nij,nkj->nki", self.turn, self.middles)

    def reaches(self):
        """How much farther each reaches than its balls, the way it's turned now, toward lower and toward higher numbers."""
        over = np.zeros((len(self.at), 2, 3))
        for i, spots in enumerate(self.shapes):
            balls, spots = self.middles[i] @ self.turn[i].T, spots @ self.turn[i].T
            over[i] = np.maximum([(balls - self.sizes[i][:, None]).min(0) - spots.min(0), spots.max(0) - (balls + self.sizes[i][:, None]).max(0)], 0)
        return over[self.own]

    def sink(self, steps, far, keeps=0.0):
        """Lets everything come to rest. far: how far it sinks in a step. keeps: how much of the way each had been turned it keeps to in every step,
        so that it doesn't end on its nose."""
        n, many = self.middles.shape[:2]
        r, was = self.sizes.ravel(), self.turn.copy()
        room = (r[:, None] + r) * SOFT
        room[self.own[:, None] == self.own] = 0
        for step in range(steps):
            if step % 20 == 0:
                reach = self.reaches()
            self.at[:, 2] -= far * (1 - 0.8 * step / steps)
            spots = self.balls().reshape(-1, 3)
            for _ in range(2):
                off = spots[:, None] - spots
                away = np.sqrt(np.einsum("ijk,ijk->ij", off, off)) + 1e-9
                over = np.maximum(room - away, 0)
                spots = spots + np.einsum("ijk,ij->ik", off, over / away) * (0.55 / np.sqrt(np.maximum((over > 0).sum(1), 1)))[:, None]
                for x0, x1, y0, y1 in self.shut:
                    right, back = x1 + r + reach[:, 0, 0], y1 + r + reach[:, 0, 1]
                    inside = (spots[:, 0] > x0 - r) & (spots[:, 0] < right) & (spots[:, 1] > y0 - r) & (spots[:, 1] < back)
                    ways = np.stack([right - spots[:, 0], back - spots[:, 1]], 1)  # out to the right or to the back, whichever is nearer
                    aside = ways[:, 0] <= ways[:, 1]
                    spots[:, 0] += np.where(inside & aside, ways[:, 0], 0)
                    spots[:, 1] += np.where(inside & ~aside, ways[:, 1], 0)
                fits = np.minimum(r[:, None], (self.high - self.low) / 2)
                spots = np.clip(spots, self.low + fits + reach[:, 0], self.high - fits - reach[:, 1])
                if self.slope:
                    spots[:, 2] = np.minimum(spots[:, 2], np.maximum(self.slope(spots[:, 0], spots[:, 1]) - r, self.low[2] + r))
            self.at, self.turn = stiff(self.middles, self.sizes, spots.reshape(n, many, 3), was * keeps)
            self.at += self.outside()
        return self

    def outside(self):
        """How far each sticks through the floor or a wall, and which way it has to go to be inside as a whole. Its balls alone don't keep it there: those in thin legs count for so little that
        it would stand in the floor up to its knees."""
        spots = [spots @ turn.T + at for spots, turn, at in zip(self.shapes, self.turn, self.at)]
        return np.array([np.maximum(self.low - some.min(0), 0) - np.maximum(some.max(0) - self.high, 0) for some in spots]).reshape(-1, 3) if spots else 0.0


def stiff(middles, sizes, spots, rather=0.0):
    """Where a thing is and how it's turned if its balls went there but it keeps its shape. Large balls count for more. rather: turns that it would rather have, each times how much."""
    weigh = (sizes**2 / (sizes**2).sum(1, keepdims=True))[..., None]
    from_, to = (middles * weigh).sum(1, keepdims=True), (spots * weigh).sum(1, keepdims=True)
    spread = np.einsum("nki,nkj->nij", (spots - to) * weigh, middles - from_)
    size = np.einsum("nki,nki->n", (middles - from_) * weigh, middles - from_)[:, None, None]
    u, _, v = np.linalg.svd(spread + (rather + 1e-6 * np.eye(3)) * size)
    flip = np.ones((len(u), 3))
    flip[:, 2] = np.sign(np.linalg.det(u @ v))
    turn = (u * flip[:, None]) @ v
    return to[:, 0] - np.einsum("nij,nj->ni", turn, from_[:, 0]), turn


def ends(spots, many=220):
    """The spots that stand out in some direction, which are all that count where something touches a wall or the floor."""
    ways = np.random.default_rng(0).normal(size=(3, many)).astype(spots.dtype)
    some = np.concatenate([part[np.unique((part @ ways).argmax(0))] for part in np.array_split(spots, len(spots) // 20000 + 1)])
    return some[np.unique((some @ ways).argmax(0))]


def stuffed(spots, many=7):
    """A few balls that fill a thing about the way toys are filled, and reach so far that nothing gets in between its legs: their middles and their sizes. spots: all over its surface."""
    some = spots[:: max(1, len(spots) // 3000)]
    middles, far = [some[0]], np.full(len(some), np.inf)
    for _ in range(many - 1):  # begin with spots far from each other
        far = np.minimum(far, ((some - middles[-1]) ** 2).sum(1))
        middles.append(some[int(far.argmax())])
    middles = np.array(middles)
    for _ in range(14):
        near = ((some[:, None] - middles) ** 2).sum(2).argmin(1)
        middles = np.array([some[near == i].mean(0) if (near == i).any() else middles[i] for i in range(many)])
    away = np.linalg.norm(some - middles[near], axis=1)
    return middles, np.array([np.quantile(away[near == i], 0.92) if (near == i).any() else 0.01 for i in range(many)])
