"""What can be seen of a model from one side, dot by dot, worked out with numbers alone. It needs no graphics card, comes out the same on every computer, and takes little memory
however heavy the model is, because it goes through the triangles a handful at a time."""
import math

import numpy as np

HANDFUL = 1_000_000  # how many triangles to look at together, and at most four times as many dots


class Eye:
    """A square picture without perspective, as a grid of dots counted from its upper left corner."""

    def __init__(self, at, round_, up, middle, half, dots=512, stretch=(1, 1, 1)):
        """at: the corners of every triangle, (n, 3, 3), in metres. round_, up: where it's seen from in degrees, with the front at 0 and 0. middle: the point in the
        middle of the picture. half: how many metres that is from its edge. dots: how many it is across. stretch: how many times larger to see it
        along X, Y and Z."""
        a, e = math.radians(round_), math.radians(up)
        toward = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
        right = np.array([math.cos(a), math.sin(a), 0.0])
        self.at, self.axes = at, np.stack([right, np.cross(toward, right), toward]) * stretch  # right, up and toward the eye
        self.middle, self.dots, self.step = np.asarray(middle, float), dots, 2 * half / dots

    def hits(self, only=None, first="", done=None):
        """Every triangle at every dot it covers, some at a time: (dots, triangles, how near, whether they look at the eye). only: which triangles to look at. first: "large" or "near",
        for those to come before the others. done: gets how near some of them reach at most, and says which dots, as rows, nobody needs to hear of again. A triangle that has only
        such dots is left out, so a thousand sheets on top of each other take no longer than a few."""
        for start in range(0, len(self.at), HANDFUL):
            some = np.arange(start, min(start + HANDFUL, len(self.at)))
            if only is not None:
                some = some[only[some]]
            x, y, near = ((np.asarray(self.at[some], float) - self.middle) @ self.axes.T).transpose(2, 0, 1)
            # A dot is looked at a little beside its middle. A model that stands straight has its edges and its middle line right there, and what lies
            # exactly on an edge belongs to two triangles or to none.
            x, y = x / self.step + self.dots / 2 - 0.0137, self.dots / 2 - y / self.step - 0.0071
            size = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (y[:, 1] - y[:, 0]) * (x[:, 2] - x[:, 0])
            # The first dot whose middle can lie in it, and the first that can't any more.
            low, high = (np.stack([np.clip(np.ceil(v - 0.5), 0, self.dots) for v in ends], 1).astype(np.int64) for ends in ((x.min(1), y.min(1)), (x.max(1), y.max(1))))
            wide, tall = (high - low).T
            count = np.where(np.abs(size) > 1e-12, wide * tall, 0)
            pick = np.flatnonzero(count)
            pick = pick[np.argsort(-(count if first == "large" else near.max(1))[pick], kind="stable")] if first else pick
            ends = np.cumsum(count[pick])
            cuts = np.unique(np.r_[0, np.searchsorted(ends, np.arange(4 * HANDFUL, ends[-1] if len(ends) else 0, 4 * HANDFUL)), len(pick)])
            for begin, end in zip(cuts, cuts[1:]):
                now = pick[begin:end]
                if done:
                    many = np.pad(done(near[now].max()).cumsum(0).cumsum(1), ((1, 0), (1, 0)))  # how many up to each dot, which gives how many are in any box
                    (left, top), (right, bottom) = low[now].T, high[now].T
                    now = now[many[bottom, right] - many[top, right] - many[bottom, left] + many[top, left] < count[now]]
                if not len(now):
                    continue
                i = np.repeat(now, count[now])
                run = np.arange(len(i)) - np.repeat(np.cumsum(count[now]) - count[now], count[now])
                down, across = low[i, 1] + run // wide[i], low[i, 0] + run % wide[i]
                share = [((x[i, b] - x[i, a]) * (down + 0.5 - y[i, a]) - (y[i, b] - y[i, a]) * (across + 0.5 - x[i, a])) / size[i] for a, b in ((1, 2), (2, 0), (0, 1))]
                inside = np.flatnonzero((share[0] >= 0) & (share[1] >= 0) & (share[2] >= 0))
                i = i[inside]
                yield down[inside] * self.dots + across[inside], some[i], sum(part[inside] * near[i, k] for k, part in enumerate(share)), size[i] < 0

    def covered(self, only=None):
        """Which dots it covers, as rows from the top down."""
        seen = np.zeros((self.dots, self.dots), bool)
        for dot, *_ in self.hits(only, "large", lambda _: seen):
            seen.ravel()[dot] = True
        return seen

    def nearest(self, only=None, past=None):
        """The triangle that shows at each dot, -1 where there's none, and how near it is. past: how near something is at each dot that one can see through, for finding what's next behind it, and
        -inf where nobody looks any further."""
        who, near = np.full(self.dots**2, -1, np.int64), np.full(self.dots**2, -np.inf)
        past = np.full(self.dots**2, np.inf) if past is None else past - 1e-6 * self.step * self.dots  # what lies on the very same spot is seen along with it
        for dot, triangle, deep, _ in self.hits(only, "near", lambda front: np.where(past > -np.inf, near, np.inf).reshape(self.dots, self.dots) >= front):
            behind = deep < past[dot]
            dot, triangle, deep = dot[behind], triangle[behind], deep[behind]
            np.maximum.at(near, dot, deep)
            shown = deep == near[dot]
            who[dot[shown]] = triangle[shown]
        return who, near

    def shares(self, who):
        """How much each corner of the triangle that shows at a dot counts there, by what nearest() gave: a row for every dot that shows one."""
        dot = np.flatnonzero(who >= 0)
        x, y, _ = ((self.at[who[dot]] - self.middle) @ self.axes.T).transpose(2, 0, 1)
        x = x / self.step + self.dots / 2 - 0.0137 - (dot % self.dots + 0.5)[:, None]  # from that dot, looked at beside its middle as in hits()
        y = self.dots / 2 - y / self.step - 0.0071 - (dot // self.dots + 0.5)[:, None]
        share = np.stack([x[:, b] * y[:, c] - x[:, c] * y[:, b] for b, c in ((1, 2), (2, 0), (0, 1))], 1)
        return share / share.sum(1, keepdims=True)

    def layers(self, only=None):
        """Everything behind each dot, from near to far: (dots, how near, whether it looks at the eye), and where each dot's own begin."""
        found = [(dot.astype(np.int32), deep.astype(np.float32), faces) for dot, _, deep, faces in self.hits(only)]
        dot, deep, faces = (np.concatenate(some) for some in zip(*found)) if found else (np.zeros(0, np.int32), np.zeros(0, np.float32), np.zeros(0, bool))
        # One number to sort by: the dot, and then how far behind the nearest thing of all.
        far = (deep.max(initial=0) - deep.astype(float)) / max(float(np.ptp(deep)) if len(deep) else 0, 1e-30)
        order = np.argsort((dot.astype(np.uint64) << np.uint64(32)) | (far * (2**32 - 1)).astype(np.uint64))
        dot, deep, faces = dot[order], deep[order], faces[order]
        return dot, deep, faces, np.flatnonzero(np.r_[True, dot[1:] != dot[:-1]][: len(dot)])

    def solid(self, only=None):
        """How much of the line behind each dot runs inside the model, in metres, and how near the middle of that is. A line enters through a face that looks at the eye and
        leaves through one that looks away. Pieces that run through each other count once, and a hollow counts for nothing."""
        dot, deep, faces, first = self.layers(only)
        if not len(dot):
            return np.zeros(self.dots**2), np.zeros(self.dots**2)
        deep, row = deep.astype(float), np.repeat(np.arange(len(first)), np.diff(np.r_[first, len(dot)]))
        total = np.cumsum(np.where(faces, 1, -1))
        total -= np.r_[0, total][first][row]
        # Whoever leaves before entering was never inside, so counting starts again there. Each line lies far below the one before, which keeps their lowest counts apart.
        apart = row * (2 * len(dot) + 2)
        inside = total - (np.minimum.accumulate(np.minimum(total, 0) - apart) + apart)
        length = np.where((inside > 0) & np.r_[dot[1:] == dot[:-1], False], deep - np.r_[deep[1:], 0], 0)
        thick, middle = (np.bincount(dot, some, self.dots**2) for some in (length, length * (deep - length / 2)))
        return thick, np.divide(middle, thick, out=middle, where=thick > 0)
