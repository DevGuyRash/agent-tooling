"""Grow what a picture shows over a whole part: fur, stone, leather, bark, brushwork. One clean spot of it is enough, and nothing has to line up.

stuffs() tells which plain colours a model has, however it was coloured. find() looks for each in the picture. lay() grows what it finds there over every dot of
that colour. Marks, faces and words stay the model's own."""
import json
import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import look
from .basics import noise

GREY = np.array([.2126, .7152, .0722])
_XYZ = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) / np.array([[.9505], [1.], [1.089]])


def _linear(a):
    return np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4)


def _lab(c):
    """Colours as the eye tells them apart, from linear ones."""
    t = np.maximum(np.asarray(c, float) @ _XYZ.T, 0)
    f = np.where(t > .008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _paper(a):
    """The even ground a drawing stands on, as a mask. Empty where the picture is full to its edges."""
    h, w = a.shape[:2]
    rim = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    lab = _lab(_linear(a))
    near = np.linalg.norm(lab - _lab(_linear(np.median(rim, 0))), axis=2) < 9
    edge = np.concatenate([near[0], near[-1], near[:, 0], near[:, -1]])
    return near if edge.mean() > .8 else np.zeros((h, w), bool)


def _sums(a):
    return np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1)


def meet(own, art, box):
    """The colour to paint a plain one in: the picture's hue, as light as halfway between the two."""
    x, y, w, h = (int(v) for v in box)
    seen = np.median(_linear(art[max(y, 0):y + h, max(x, 0):x + w]).reshape(-1, 3), 0)
    return np.clip(seen / max(seen @ GREY, 1e-4) * (np.asarray(own) @ GREY + seen @ GREY) / 2, 0, 1)


def find(art, colours, lies=None):
    """Where in the picture each colour shows largest and cleanest, as {name: (x, y, width, height)}. colours: {name: linear colour}, all the model has, since a spot goes to the one it fits best.
    lies: from straight(), {name: how much of each dot is that stuff on the model}. What stands behind the model can have its colours too."""
    k = max(1, max(art.shape[:2]) / 700)
    small = look.resize(art, (art.shape[1] / k, art.shape[0] / k)) if k > 1 else art
    lab, paper = _lab(_linear(small)), _paper(small)
    H, W = lab.shape[:2]
    boxes = {}
    far_ = {name: np.linalg.norm((lab - _lab(np.asarray(c, float))) * (.45, 1, 1), axis=2) for name, c in colours.items()}       # a picture has light and shade, so lightness counts for less
    best_ = np.min(list(far_.values()), 0) if far_ else None
    for name in colours:
        away = far_[name] + np.clip(far_[name] - best_, 0, 20)
        away[paper] = 99
        best, good, far, off = None, _sums((away < 27).astype(float)), _sums((away > 42).astype(float)), _sums(np.minimum(away, 60))
        own = _sums(look.resize(lies[name][..., None], (W, H))[..., 0].astype(float)) if lies and name in lies else None
        for side in (140, 115, 95, 78, 64, 52, 42, 34, 27, 20, 14):
            for bw, bh in ((side, side), (side * 3 // 2, side), (side, side * 3 // 2)):
                if bw >= W or bh >= H:
                    continue
                y, x = np.mgrid[0:H - bh:3, 0:W - bw:3]

                def inside(s):
                    return (s[y + bh, x + bw] - s[y, x + bw] - s[y + bh, x] + s[y, x]) / (bw * bh)
                # large beats pure: a vein, a scratch or a glint belongs to the stuff, and only a large spot grows without repeating itself
                rank = np.where((inside(good) > .88) & (inside(far) < .02), (bw * bh) ** .4 * np.exp(-inside(off) / 9), 0)
                if own is not None:
                    rank = np.where(inside(own) > .8, rank, 0)
                i = np.unravel_index(rank.argmax(), rank.shape)
                if rank[i] > (best[0] if best else 0):
                    best = (rank[i], x[i], y[i], bw, bh)
        if best and min(best[3:]) * k >= 24:
            boxes[name] = tuple(int(round(v * k)) for v in best[1:])
    return boxes


def measure(art, box, height, camera=None):
    """Metres to a dot of the picture around this box: from the figure the box lies on, which stands as tall as the model, or from the scene's own camera."""
    paper = _paper(art)
    if paper.any():
        k = max(1, max(art.shape[:2]) // 300)
        solid = ~paper[::k, ::k]
        y, x = int((box[1] + box[3] / 2) / k), int((box[0] + box[2] / 2) / k)
        reach = np.zeros_like(solid)
        reach[min(y, len(solid) - 1), min(x, solid.shape[1] - 1)] = True
        for _ in range(sum(solid.shape)):           # flood from the box to the edge of its figure
            grown = reach.copy()
            grown[1:] |= reach[:-1]
            grown[:-1] |= reach[1:]
            grown[:, 1:] |= grown[:, :-1]
            grown[:, :-1] |= grown[:, 1:]
            grown &= solid | reach
            if (grown == reach).all():
                break
            reach = grown
        rows = np.flatnonzero(reach.any(1))
        tall = (rows[-1] - rows[0] + 1) * k
        if tall > art.shape[0] * .12:
            return height / tall
    return camera / art.shape[1] if camera else height / (art.shape[0] * .8)


class Swatch:
    """One clean spot of a picture, made even in light, its colours bent to a bell curve so that overlapping scraps blend without going to mush."""

    def __init__(self, art, box, texel, form):
        """texel: dots of the picture to one dot of the sheet, so nothing finer than the sheet can hold gets in. form: whatever is wider than this many dots is the shape of the thing, not the stuff it's made of."""
        x, y, w, h = (int(v) for v in box)
        a = _linear(art[max(y, 0):y + h, max(x, 0):x + w]).astype(np.float64)
        if min(a.shape[:2]) < 12:
            raise SystemExit("the spot %s is too small or outside the picture, which is %d x %d" % (",".join(map(str, box)), art.shape[1], art.shape[0]))
        grey = a @ GREY
        wide = self._blur(grey, min(min(a.shape[:2]) / 3, form))
        a *= (np.median(grey) / np.maximum(wide, 1e-3))[..., None].clip(.4, 2.5)       # light and shade of the drawing go, the stuff itself stays
        odd = np.linalg.norm((_lab(a) - np.median(_lab(a).reshape(-1, 3), 0)) * (.8, 1, 1), axis=2)
        good = self._blur((odd > max(11, 3.2 * np.median(odd))).astype(float), 1.2) < .2       # a glint, a fleck, a seam or what lies behind is rare and far off. It isn't the stuff
        if not good.all() and good.mean() > .3:                                         # itself, and would be repeated all over, so it's filled in from around it
            hole, fill = ~good, np.zeros_like(a)
            for reach in (2, 5, 12, 30):
                share = self._blur(good.astype(float), reach)
                now = hole & (share > .15)
                for i in range(3):
                    fill[..., i][now] = (self._blur(a[..., i] * good, reach) / np.maximum(share, 1e-6))[now]
                hole &= ~now
            a[~good] = np.where(hole[~good][:, None], np.median(a[good], 0), fill[~good])
        if texel > 1.3:
            a = np.stack([self._blur(a[..., i], texel * .4) for i in range(3)], -1)
        self.mean = a.mean((0, 1))
        flat = (np.log(np.maximum(a, 1e-4)) - np.log(np.maximum(self.mean, 1e-4))).reshape(-1, 3)
        self.axes = np.linalg.eigh(np.cov(flat.T) + np.eye(3) * 1e-9)[1]
        flat = flat @ self.axes
        n = len(flat)
        order = flat.argsort(0)
        bell = self._bell((np.arange(n) + .5) / n)
        g = np.empty_like(flat)
        for i in range(3):
            g[order[:, i], i] = bell
        lum = np.log(np.maximum(a @ GREY, 1e-4))         # only what is fine stands out as relief. The wide swell of light over a bulge is shape again
        rise = lum - self._blur(lum, max(1.5, min(form / 4, min(a.shape[:2]) / 8)))
        self.g = np.dstack([g.reshape(a.shape), rise]).astype(np.float32)
        self.steps = np.linspace(-3.2, 3.2, 256)
        self.back = np.stack([np.interp(self.steps, bell, flat[order[:, i], i]) for i in range(3)], 1).astype(np.float32)

    @staticmethod
    def _blur(a, reach):
        n = int(reach * 2)
        if n < 1:
            return a
        if reach < 3:
            k = np.exp(-.5 * (np.arange(-n, n + 1) / reach) ** 2)
            widths, k = [], k / k.sum()
        else:                                       # three running means are as good as a bell curve, and cost the same however wide it is
            widths = [int(math.sqrt(4 * reach * reach + 1) / 2)] * 3
        for axis in (0, 1):
            a = np.moveaxis(a, axis, 0)
            for half in widths or [n]:
                half = max(half, 1)
                b = np.pad(a, ((half, half), (0, 0)), "reflect" if len(a) > half else "edge")
                if widths:
                    total = np.concatenate([np.zeros((1, b.shape[1])), np.cumsum(b, 0, np.float64)])
                    a = (total[2 * half + 1:] - total[:-2 * half - 1]) / (2 * half + 1)
                else:
                    a = sum(w * b[i:i + len(a)] for i, w in enumerate(k))
            a = np.moveaxis(a, 0, axis)
        return a

    @staticmethod
    def _bell(u):
        """The bell curve's value that a share u of it lies below (Acklam's fit)."""
        a = (-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239)
        b = (-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572)
        c = (-.007784894002430293, -.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783)
        d = (.007784695709041462, .3224671290700398, 2.445134137142996, 3.754408661907416)
        u = np.clip(u, 1e-5, 1 - 1e-5)
        q = np.sqrt(-2 * np.log(np.minimum(u, 1 - u)))
        tail = np.polyval(c, q) / np.polyval(d + (1,), q) * np.where(u < .5, 1, -1)
        r = (u - .5) ** 2
        return np.where((u < .02425) | (u > .97575), tail, (u - .5) * np.polyval(a, r) / np.polyval(b + (1,), r))

    def at(self, x, y):
        """The bent colours at places counted in dots from the middle of the spot, mirrored at its rim."""
        h, w = self.g.shape[:2]
        x, y = np.abs((x + w / 2) % (2 * w) - w), np.abs((y + h / 2) % (2 * h) - h)
        x, y = np.clip(w - x - .5, 0, w - 1.001), np.clip(h - y - .5, 0, h - 1.001)
        j, i = x.astype(np.int32), y.astype(np.int32)
        fx, fy = (x - j)[:, None].astype(np.float32), (y - i)[:, None].astype(np.float32)
        return (self.g[i, j] * (1 - fx) + self.g[i, j + 1] * fx) * (1 - fy) + (self.g[i + 1, j] * (1 - fx) + self.g[i + 1, j + 1] * fx) * fy

    def colours(self, g):
        """Bent colours back to how far each channel stands from the spot's own mean, as a factor, and how far the paint stands out, in dots of the picture."""
        out = np.stack([np.interp(g[:, i], self.steps, self.back[:, i]) for i in range(3)], 1)
        return np.c_[np.exp(out @ self.axes.T), g[:, 3]].astype(np.float32)


def _chance(i, seed):
    """Two numbers in 0..1 for each corner of the lattice."""
    h = (i[:, 0] * 73856093 ^ i[:, 1] * 19349663 ^ i[:, 2] * 83492791 ^ (seed + 1) * 2654435761) & 0xffffffff
    a = (h * 1103515245 + 12345) & 0x7fffffff
    b = (a * 1103515245 + 12345) & 0x7fffffff
    return (a >> 7) % 8191 / 8191, (b >> 7) % 8191 / 8191


def _grow(swatch, P, N, metres, seed):
    """The swatch laid over points P with outward directions N, up staying up. Space is cut into tetrahedra whose corners each lay a scrap of their own."""
    h, w = swatch.g.shape[:2]
    edge = .4 * min(w, h) * metres                  # a scrap reaches this far, so it stays inside the spot it was cut from
    # up the surface, and level along it. Where the surface is level itself, towards the back
    up = np.array([0, .12, 1.]) - N * (N @ np.array([0, .12, 1.]))[:, None]
    up /= np.maximum(np.linalg.norm(up, axis=1), 1e-9)[:, None]
    side = np.cross(up, N)
    side *= np.where(np.abs(N[:, :1]) > .5, np.sign(N[:, :1]), 1)       # both flanks run the same way, from head to tail
    p = P / (edge * 1.2)
    skew = p + p.sum(1, keepdims=True) / 3
    cell = np.floor(skew)
    f = skew - cell
    order = np.argsort(-f, 1)
    s = np.take_along_axis(f, order, 1)
    weight = np.stack([1 - s[:, 0], s[:, 0] - s[:, 1], s[:, 1] - s[:, 2], s[:, 2]], 1) ** 3
    weight /= np.sqrt((weight ** 2).sum(1, keepdims=True))
    total, corner, rows = 0, cell.astype(np.int64), np.arange(len(P))
    for k in range(4):
        if k:
            corner = corner.copy()
            corner[rows, order[:, k - 1]] += 1
        place = (corner - corner.sum(1, keepdims=True) / 6) * edge * 1.2
        d = P - place
        a, b = _chance(corner, seed)
        x = (d * side).sum(1) / metres + (a - .5) * max(0, w - 2 * edge / metres)
        y = -(d * up).sum(1) / metres + (b - .5) * max(0, h - 2 * edge / metres)
        total = total + swatch.at(x, y) * weight[:, k:k + 1]
    return swatch.colours(total)


def grow(swatch, P, N, metres, seed=0):
    """_grow() over any number of points, as many at a time as there are processors."""
    wide = swatch.g.shape[0] * metres

    def some(j):
        p = P[j:j + 40000]
        tone = noise(p, wide * 1.7, seed) + .5 * noise(p, wide * .7, seed + 1)          # no hide or wall is the same all over
        out = _grow(swatch, p, N[j:j + 40000], metres, seed)
        out[:, :3] *= np.exp(tone.clip(-.8, .8)[:, None] * (.11, .15, .19))
        return out
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        return np.concatenate(list(pool.map(some, range(0, len(P), 40000))))


def stuffs(maps, used, most=12):
    """What the sheet is made of so far: the plain colours on it, largest first, and which of them each dot wears. -1 where it already has a pattern, shines as metal or glows."""
    lab = _lab(np.clip(maps["color"][..., :3], 0, 1)).astype(np.float32) * np.float32([.6, 1, 1])
    plain = used & (maps["metal"][..., 0] < .5)
    if "glow" in maps:
        plain &= maps["glow"][..., :3].max(2) < .02
    for axis in (0, 1):
        for step in (-2, 2):
            near = np.roll(used, step, axis)
            plain &= ~near | (np.abs(np.roll(lab, step, axis) - lab).max(2) < 3.5)
    seen = lab[plain]
    which = np.full(used.shape, -1, np.int32)
    if len(seen) < used.sum() * .02:
        return which, np.zeros((0, 3))
    some = seen[np.random.default_rng(0).integers(0, len(seen), min(len(seen), 60000))]
    bins, count = np.unique(np.round(some / 7).astype(np.int32), axis=0, return_counts=True)
    mids = []
    for b in bins[np.argsort(-count)].astype(np.float32) * 7:
        if len(mids) < most and all(np.linalg.norm(b - m) > 15 for m in mids):
            mids.append(b)
    mids = np.array(mids)
    for _ in range(4):
        own = np.linalg.norm(some[:, None] - mids[None], axis=2).argmin(1)
        mids = np.array([some[own == i].mean(0) if (own == i).any() else m for i, m in enumerate(mids)], np.float32)
    own = np.concatenate([np.linalg.norm(seen[j:j + 200000, None] - mids[None], axis=2).argmin(1) for j in range(0, len(seen), 200000)])
    size = np.bincount(own, minlength=len(mids))
    order = [i for i in np.argsort(-size) if size[i] > used.sum() * .004]
    place = np.full(len(mids), -1)
    place[order] = np.arange(len(order))
    which[plain] = place[own]
    return which, np.array([np.median(maps["color"][which == k][:, :3], 0) for k in range(len(order))]).reshape(-1, 3)


def tag(c):
    """A colour the way people write it, #rrggbb."""
    c = np.clip(np.where(np.asarray(c) <= .0031308, np.asarray(c) * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055), 0, 1)
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in c)


def plan(colours, pictures, said, lies=None, only=False):
    """Which spot of which picture each colour takes its surface from: {number: (picture, box)}, and the ones nothing was found for. said: {"#rrggbb": box or None}, the person's own word.
    lies: from straight() or over(), {picture: {number: where on the model}}. only: look nowhere else."""
    out, want = {}, dict(enumerate(colours))
    for name, box in said.items():
        c = _linear(np.array([int(name.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]) / 255)
        i = int(np.linalg.norm((_lab(colours) - _lab(c)) * (.6, 1, 1), axis=1).argmin())
        want.pop(i, None)
        if box:
            out[i] = (pictures[0], box)
    for where in (lies,) if only else (lies, None) if lies else (None,):     # on the model itself first, and anywhere in the picture for what doesn't show there
        for p in where or pictures:
            for i, box in find(look.load(p), dict(enumerate(colours)), where and where[p]).items():
                if i in want and i not in out:
                    out[i] = (p, box)
    return out, [i for i in want if i not in out]


class Sight:
    """What one camera sees of a model, at the size of a picture."""

    def __init__(self, w, h, at, toward, corners, parallel=False):
        """at(points): where in the picture they lie, in dots from its upper left corner, and how far away. toward(points): which way to the camera.
        corners: every triangle of the model, (n, 3, 3), in metres. parallel: the camera has no perspective."""
        self.w, self.h, self.at, self.toward = w, h, at, toward
        self.near = np.full(w * h, np.inf, np.float32)
        x, y, far = (v.reshape(-1, 3) for v in at(corners.reshape(-1, 3)))
        ok = (far > 1e-3).all(1) & (x.max(1) > 0) & (x.min(1) < w) & (y.max(1) > 0) & (y.min(1) < h)
        # Across a flat face in a picture it's 1 over the distance that changes evenly, or without perspective the distance itself.
        most = far[ok].max() + 1 if ok.any() else 1
        x, y, back = x[ok], y[ok], most - far[ok] if parallel else 1 / far[ok]
        lo = np.stack([np.clip(np.floor(v.min(1)), 0, n - 1) for v, n in ((x, w), (y, h))], 1).astype(np.int64)
        size = np.maximum(np.stack([np.clip(np.ceil(v.max(1)), 1, n) for v, n in ((x, w), (y, h))], 1).astype(np.int64) - lo, 1)
        area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (y[:, 1] - y[:, 0]) * (x[:, 2] - x[:, 0])
        n = np.where(np.abs(area) > 1e-9, size.prod(1), 0)
        if not n.sum():
            return
        ends, deep = np.cumsum(n), np.zeros(w * h, np.float32)
        cuts = [0] + sorted({int(i) for i in np.searchsorted(ends, np.arange(4e6, ends[-1], 4e6))} - {0}) + [len(n)]
        for i, j in zip(cuts, cuts[1:]):
            k = np.repeat(np.arange(i, j), n[i:j])
            run = np.arange(len(k)) - np.repeat(np.cumsum(n[i:j]) - n[i:j], n[i:j])
            px, py = lo[k, 0] + run % size[k, 0], lo[k, 1] + run // size[k, 0]
            share = [((x[k, b] - x[k, a]) * (py + .5 - y[k, a]) - (y[k, b] - y[k, a]) * (px + .5 - x[k, a])) / area[k] for a, b in ((1, 2), (2, 0), (0, 1))]
            hit = (share[0] >= 0) & (share[1] >= 0) & (share[2] >= 0)
            np.maximum.at(deep, (py * w + px)[hit], sum(s * back[k, c] for c, s in enumerate(share))[hit].astype(np.float32))
        self.near = np.where(deep > 0, most - deep if parallel else 1 / np.maximum(deep, 1e-9), np.inf).astype(np.float32)

    def sees(self, p, N, dot):
        """Which dot of the picture shows each point, and how squarely: 0 where it's hidden or turned away. dot: metres to one dot of the picture, about."""
        x, y, far = self.at(p)
        ok = (far > 1e-3) & (x >= 1) & (x < self.w - 1) & (y >= 1) & (y < self.h - 1)
        i, j = np.where(ok, y, 0).astype(np.int64), np.where(ok, x, 0).astype(np.int64)
        square = (self.toward(p) * N).sum(1)
        ok &= np.abs(self.near[i * self.w + j] - far) < 3 * dot / np.maximum(square, .2)
        t = np.clip((square - .2) / .3, 0, 1)
        return x, y, np.where(ok, t * t * (3 - 2 * t), 0)


def _through(cam, w, h):
    """A Blender camera, as Sight wants it."""
    import bpy
    P = np.array(cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=w, y=h), np.float64)
    M = np.array(cam.matrix_world.normalized(), np.float64)
    V = np.linalg.inv(M)

    def at(p):
        v = p @ V[:3, :3].T + V[:3, 3]
        c, deep = v @ P[:3, :3].T + P[:3, 3], v @ P[3, :3] + P[3, 3]
        deep = np.where(np.abs(deep) < 1e-9, 1e-9, deep)
        return (c[:, 0] / deep + 1) / 2 * w, (1 - c[:, 1] / deep) / 2 * h, -v[:, 2]

    def toward(p):
        d = np.tile(M[:3, 2], (len(p), 1)) if cam.data.type == "ORTHO" else M[:3, 3] - p
        return d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    return at, toward


def _measured(view, k):
    """A camera sight.py worked out, as Sight wants it. k: how many dots of its picture make one here."""
    def at(p):
        x, y = (view.project(p) + np.array(view.crop[:2])).T / k
        return x, y, p @ view.rotation[2] + view.shift[2]

    def toward(p):
        d = view.place - p
        return d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    return at, toward


def cameras(pictures, cam):
    """Every picture whose camera is known: the ones named, seen by the scene's own camera, and whatever sight.py measured beside them."""
    import views
    found = [(p, None, cam) for p in pictures if cam]
    for folder in dict.fromkeys(os.path.dirname(os.path.abspath(p)) for p in pictures):
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".json") or os.path.getsize(os.path.join(folder, name)) > 5e6:
                continue
            try:
                seen = views.load(os.path.join(folder, name))
            except (ValueError, KeyError, TypeError, AttributeError):
                continue                    # some other file
            for which, v in seen.items():
                art = os.path.join(folder, os.path.basename(v.art))
                if os.path.exists(art):
                    found.append((art, which, v))
    return found


def _pick(im, y, x):
    """im at places between its dots, counted from the middle of the first one."""
    h, w = im.shape[:2]
    y, x = np.clip(y, 0, h - 1.001), np.clip(x, 0, w - 1.001)
    i, j = y.astype(np.int64), x.astype(np.int64)
    v, u = ((t - k).astype(np.float32).reshape(t.shape + (1,) * (im.ndim - 2)) for t, k in ((y, i), (x, j)))
    k, l = np.minimum(i + 1, h - 1), np.minimum(j + 1, w - 1)
    return (im[i, j] * (1 - u) + im[i, l] * u) * (1 - v) + (im[k, j] * (1 - u) + im[k, l] * u) * v


def added(photo, art):
    """What a painter put on a photograph of the model: (how far to trust it, the paint as a logarithm per colour, how deep it lies) for every dot of the photograph.
    Both show the same thing in the same light, so one divided by the other leaves the paint alone."""
    blur = Swatch._blur
    h, w = photo.shape[:2]
    if art.shape[:2] != (h, w):
        art = look.resize(art, (w, h))
    a, b = (np.maximum(_linear(x[..., :3]), 0).astype(np.float32) for x in (photo, art))

    def edges(x):
        g = blur(np.log(x @ np.float32(GREY) + .02), 1)
        gy, gx = np.gradient(g)
        return np.stack([gx, gy], -1).astype(np.float32)
    ea, eb = edges(a), edges(b)
    much = np.linalg.norm(ea, axis=2)
    much = np.minimum(much / max(np.percentile(much, 97), 1e-6), 1)                  # only the photograph's own edges count: the rest of the painting's are the paint
    few = 4                             # neighbouring dots shift together, so how well a shift fits is kept once for each block of them
    H, W = h // few, w // few

    def blocks(x):
        return x[:H * few, :W * few].reshape(H, few, W, few).mean(3).mean(1)
    reach, wide = max(3, round(w * .006)), max(6., w * .012) / few
    na = ea / (np.linalg.norm(ea, axis=2, keepdims=True) + .02)
    nb = eb / (np.linalg.norm(eb, axis=2, keepdims=True) + .02)

    def misses(by):
        return blur(blocks(much * np.abs(na - np.roll(nb, by, (0, 1))).sum(2)), wide) + .004 * math.hypot(*by)
    still, best = misses((0, 0)), np.inf
    dy, dx = np.zeros((2, H, W), np.float32)
    tries = [(j, i) for j in range(-reach, reach + 1) for i in range(-reach, reach + 1)]
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        for (j, i), cost in zip(tries, pool.map(misses, tries)):
            win = cost < best
            best = np.where(win, cost, best)
            dx[win], dy[win] = i, j
    sure = blur(blocks(much), wide) * np.clip((still - best) / .02, 0, 1) + 1e-4                 # a place without edges follows its neighbours
    dx, dy = (blur(d * sure, wide * 1.5) / blur(sure, wide * 1.5) for d in (dx, dy))
    y, x = np.mgrid[0:h, 0:w]
    shift = _pick(np.stack([dy, dx], -1).astype(np.float32), (y + .5) / few - .5, (x + .5) / few - .5)
    b = _pick(b, y - shift[..., 0], x - shift[..., 1])
    paint = np.log(b + .012) - np.log(a + .012)
    # at the rim of things the two never meet to the dot, so what lies there comes from a little further in
    rim = np.linalg.norm(np.stack(np.gradient(_lab(np.clip(a, 0, 1)).astype(np.float32), axis=(0, 1)), -1).reshape(h, w, -1), axis=2)
    odd = np.abs(paint - np.stack([blur(paint[..., c], 6) for c in range(3)], -1)).max(2)
    good = np.clip(1.4 - blur((rim > 5).astype(np.float32), 1.2) * 3, 0, 1) * (odd < .9)
    trust = good.copy()
    for size in (2, 5):
        share = blur(good, size)
        fill = np.stack([blur(paint[..., c] * good, size) for c in range(3)], -1) / np.maximum(share, 1e-3)[..., None]
        hole = (good < .5) & (share > .05)
        paint[hole], good = fill[hole], np.maximum(good, hole)
        trust[hole] = 1 if size == 2 else .6
    grey = paint @ np.float32(GREY)
    return np.clip(trust, 0, 1).astype(np.float32), np.clip(paint, -1.6, 1.1).astype(np.float32), (grey - blur(grey, 3)).astype(np.float32)


def photographs(pictures):
    """Which of these pictures were painted over a photograph look.py --to-paint took, lying beside them: {picture: (photograph, its cameras)}."""
    found = {}
    for p in pictures:
        folder, art, near = os.path.dirname(os.path.abspath(p)), None, []
        for name in sorted(os.listdir(folder)):
            full = os.path.join(folder, name)
            if not name.lower().endswith(".png") or os.path.samefile(full, p):
                continue
            with open(full, "rb") as f:
                head = f.read(40000)
            at = head.find(b"look.camera.v1\0", 33, 70)
            if at < 0:
                continue
            taken = json.loads(head[at + 15:41 + int.from_bytes(head[33:37], "big")]).get("taken")       # a PNG piece: its length, its kind, then what it holds
            if not taken:
                continue
            art = look.load(p)[..., :3] if art is None else art
            photo = look.load(full)[..., :3]
            if abs(math.log(art.shape[1] / art.shape[0] * photo.shape[0] / photo.shape[1])) < .03:
                a, b = (look.resize(x, (96, 64)) for x in (art, photo))
                near.append((float(np.abs(a - b).mean()), full, taken))
        if near and min(near)[0] < .2:
            found[p] = min(near)[1:]
    return found


class Shot(Sight):
    """What one camera of a photograph look.py --to-paint took sees of the model."""

    def __init__(self, taken, corners):
        left, top, w, h = taken["box"]
        D, eye, way = (np.array(taken[k]) for k in ("to_dots", "eye", "toward"))
        self.box, self.parallel = (slice(top, top + h), slice(left, left + w)), taken["parallel"]

        def at(q):
            v = q @ D[:, :3].T + D[:, 3]
            deep = np.where(np.abs(v[:, 2]) < 1e-9, 1e-9, v[:, 2])
            return v[:, 0] / deep, v[:, 1] / deep, v[:, 3]

        def toward(q):
            if self.parallel:
                return np.tile(way, (len(q), 1))
            d = eye - q
            return d / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        super().__init__(w, h, at, toward, corners, self.parallel)
        near = self.near[np.isfinite(self.near)]
        self.rate = float(np.linalg.norm(D[0, :3]))                          # dots to a metre, a metre away
        self.dot = (1. if self.parallel or not len(near) else float(np.median(near))) / self.rate

    def look(self, p, N, part, stands):
        """sees() for points of many parts, each where it stands when this camera sees it best. part: which part each belongs to. stands: for each part, the moves from where it is
        to every place it stands in."""
        q, M = p.copy(), N.copy()
        order = np.argsort(part, kind="stable")
        cuts = np.searchsorted(part[order], np.arange(len(stands) + 1))
        for k, ways in enumerate(stands):
            mine = order[cuts[k]:cuts[k + 1]]
            if len(ways) > 1 and len(mine):
                some = mine[np.linspace(0, len(mine) - 1, min(len(mine), 60)).astype(int)]
                much = [self.sees(p[some] @ T[:3, :3].T + T[:3, 3], N[some] @ T[:3, :3].T, self.dot)[2].sum() for T in ways]
                T = ways[int(np.argmax(much))]
                q[mine], M[mine] = p[mine] @ T[:3, :3].T + T[:3, 3], N[mine] @ T[:3, :3].T
        M /= np.maximum(np.linalg.norm(M, axis=1), 1e-9)[:, None]
        return self.sees(q, M, self.dot) + (1 if self.parallel else self.at(q)[2],)


def losses(*arts):
    """What pictures of the same size would lose at a half, a quarter and an eighth of it, at each of their dots."""
    blur = Swatch._blur
    return [np.maximum.reduce([np.abs(a - np.stack([blur(a[..., c], r) for c in range(a.shape[2])], -1)).max(2) for a in arts]) for r in (.8, 1.6, 3.2)]


def halves(lost, dots, k, n, even=.012):
    """How often groups of dots could be halved in size before anybody saw it, from 0 to 2, and below 0 where the dots are too coarse already. lost: from losses(), dots: where (rows, columns),
    k: the group each is in, n: how many there are of each."""
    a, b, c = np.maximum.accumulate([np.sqrt(np.bincount(k, l[dots] ** 2, len(n)) / np.maximum(n, 1)) for l in lost])     # squared, or a plain average would lose a few thin marks on a calm ground
    less = np.where(b >= even, (even - a) / np.maximum(b - a, 1e-9), 1 + np.clip((even - b) / np.maximum(c - b, 1e-9), 0, 1))
    return np.where(a >= even, -np.clip(np.log2(np.maximum(a, 1e-9) / (3 * even)), 0, 1.5), less)


def needs(found, pieces, stands):
    """How finely to print each patch of the model, in dots to a metre: as finely as the painting shows it, coarser where the painting is even, coarser still where no photograph looks.
    found: {picture: its Shots}. pieces: for each part its triangles (n, 3, 3) and the patch each lies in. Returns one array for each part."""
    rng = np.random.default_rng(1)
    p, N, part, patch, first = [], [], [], [], [0]
    for k, (t, lab) in enumerate(pieces):
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        area = np.linalg.norm(n, axis=1)
        many = np.clip(np.ceil(area / max(area.sum(), 1e-12) * 600), 1, 200).astype(int)
        i = np.repeat(np.arange(len(t)), many)
        a, b = rng.random((2, len(i), 1))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        p.append(t[i, 0] + (t[i, 1] - t[i, 0]) * a + (t[i, 2] - t[i, 0]) * b)
        N.append(n[i] / np.maximum(area[i], 1e-12)[:, None])
        part.append(np.full(len(i), k))
        patch.append(lab[i] + first[-1])
        first.append(first[-1] + int(lab.max()) + 1)
    p, N, part, patch = (np.concatenate(x) for x in (p, N, part, patch))
    whole, fine = np.bincount(patch, minlength=first[-1]), np.zeros(first[-1])
    for picture, shots in found.items():
        lost = losses(look.load(picture)[..., :3])
        for s in shots:
            x, y, square, far = s.look(p, N, part, stands)
            hit = square > 0
            k = patch[hit]
            n = np.bincount(k, minlength=len(whole))
            less = np.maximum(halves([l[s.box] for l in lost], (y[hit].astype(int), x[hit].astype(int)), k, n), 0)     # it can't be finer than it was painted
            rate = s.rate / np.maximum(np.bincount(k, (np.ones(len(x)) * far)[hit], len(whole)) / np.maximum(n, 1), 1e-9)
            share = np.cbrt(n / np.maximum(whole, 1))               # dots on the part of a patch nobody sees are lost, so the less of it shows the fewer it gets
            fine = np.where(n > 2, np.maximum(fine, rate * .5 ** less * share), fine)
    if not fine.any():
        return None
    usual = np.median(fine[fine > 0])
    top = np.percentile(fine[fine > 0], 95)
    rest = .7 if sum(len(s) for s in found.values()) > 2 else .35         # photographed from all round, what they miss is little and close by. From one place it's most of the model
    out = []
    for i, j in zip(first, first[1:]):
        mine = fine[i:j]
        out.append(np.clip(np.where(mine > 0, mine, rest * (np.median(mine[mine > 0]) if mine.any() else usual)), top * .1, top))
    return out


def over(found, place, facing, worn, part, stands, which, colours):
    """The paint a painter put on photographs of this very model: (how much of it to use, the paint as a factor, how deep it lies) for every dot of the sheet, where in each picture
    each colour of the model lies, for find(), and metres to a dot of each picture. found: {picture: (photograph, its Shots)}. part: which part each dot of the sheet belongs to."""
    p, N, own, part = place[worn].astype(np.float64), facing[worn].astype(np.float64), which[worn], part[worn]
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    total, paint, rise, rest = np.zeros(len(p), np.float32), np.zeros((len(p), 3), np.float32), np.zeros(len(p), np.float32), np.ones(len(p), np.float32)
    blur, lies, metres = Swatch._blur, {}, {}
    for picture, (photo, shots) in found.items():
        trust, add, fine = added(look.load(photo)[..., :3], look.load(picture)[..., :3])
        whole = np.dstack([trust, add, fine])
        lie = lies[picture] = {c: np.zeros(trust.shape, np.float32) for c in range(len(colours))}
        for s in shots:
            h, w = s.h, s.w
            x, y, square, _ = s.look(p, N, part, stands)
            mine = np.flatnonzero(square > 0)
            v = _pick(whole[s.box], y[mine] - .5, x[mine] - .5)
            dots_at = y[mine].astype(np.int64) * w + x[mine].astype(np.int64)
            share = v[:, 0] * square[mine].astype(np.float32)
            weight = share ** 4                     # whichever looks at it most squarely has the say
            total[mine] += weight
            paint[mine] += v[:, 1:4] * weight[:, None]
            rise[mine] += v[:, 4] * weight * s.dot
            rest[mine] *= 1 - share
            n = np.maximum(blur(np.bincount(dots_at, minlength=w * h).astype(np.float64).reshape(h, w), 2), 1e-3)
            for c in lie:
                here = own[mine] == c
                if here.sum() > 100:
                    lie[c][s.box] = blur(np.bincount(dots_at[here], minlength=w * h).astype(np.float64).reshape(h, w), 2) / n * (n > .05)
        metres[picture] = float(np.median([s.dot for s in shots]))
        print("  %s was painted over %s" % (os.path.basename(picture), os.path.basename(photo)))
    W, R, T = np.zeros(worn.shape, np.float32), np.ones(worn.shape + (3,), np.float32), np.zeros(worn.shape, np.float32)
    whole = np.maximum(total, 1e-9)
    W[worn], R[worn], T[worn] = np.clip((1 - rest) * 1.6, 0, 1), np.exp(paint / whole[:, None]), rise / whole
    print("  %.0f%% of the sheet has its paint straight from there" % (100 * W[worn].mean()))
    return (W, R, T), lies, metres


def straight(sources, corners, which, colours, place, facing, height):
    """The pictures' own paint, where what one shows and what the model has there are the same stuff: (how much of it to use, the paint as a factor, how deep it lies), for every dot
    of the sheet, or None if no camera sees what its picture shows. And where in each picture each stuff of the model lies, for find(). sources: from cameras()."""
    at = which >= 0
    p, own = place[at].astype(np.float64), which[at]
    N = facing[at] / np.maximum(np.linalg.norm(facing[at], axis=1), 1e-9)[:, None]
    flip, back = p * (-1, 1, 1), N * (-1, 1, 1)
    total, paint, rise = np.zeros(len(p), np.float32), np.zeros((len(p), 3), np.float32), np.zeros(len(p), np.float32)
    rest = np.ones(len(p), np.float32)
    known, even, lies = {}, Swatch._blur, {}
    for picture, name, camera in sources:
        if picture not in known:
            art = look.load(picture)[..., :3]
            k = max(1, round(max(art.shape[:2]) / 1500))
            small = art[:art.shape[0] // k * k, :art.shape[1] // k * k].reshape(art.shape[0] // k, k, art.shape[1] // k, k, 3).mean((1, 3))
            lin = _linear(small).astype(np.float32)
            spots = find(art, dict(enumerate(colours)))
            mids = np.array([np.median(_linear(art[int(b[1]):int(b[1] + b[3]), int(b[0]):int(b[0] + b[2])]).reshape(-1, 3), 0) if (b := spots.get(i)) else c for i, c in enumerate(colours)])
            ratio = np.log(np.maximum(lin, 2e-3))[:, :, None] - np.log(np.maximum(mids, 2e-3))[None, None]
            light = ratio.mean(-1)
            off = np.sqrt((light * .3) ** 2 + ((ratio - light[..., None]) ** 2).sum(-1)).astype(np.float32)
            kin = (off < off.min(-1, keepdims=True) + .2) & (off < .55)     # as good as the nearest one, or nearly: one stuff in light and in shade can look like two
            known[picture] = k, lin, mids, kin, {}
        k, lin, mids, kin, made = known[picture]
        h, w = lin.shape[:2]
        eye = Sight(w, h, *(_through(camera, w, h) if name is None else _measured(camera, k)), corners, name is None and camera.data.type == "ORTHO")
        where = np.flatnonzero(np.isfinite(eye.near))
        if len(where) < 400:
            continue
        x, y, far = eye.at(p)
        body = float(np.clip(np.ptp(y), 20, 4 * h))
        x, y, square = eye.sees(p, N, height / body)
        i, j = np.clip(y, 0, h - 1).astype(np.int64), np.clip(x, 0, w - 1).astype(np.int64)
        seen = square > .3
        if seen.sum() < 2000:
            continue
        fits = kin[i, j, own][seen].mean()
        luck = np.mean([kin[i, (j + w * q // 4) % w, own][seen].mean() for q in (1, 2, 3)] + [kin[i, w - 1 - j, own][seen].mean()])
        said = "%s%s" % (os.path.basename(picture), " (%s)" % name if name else "")
        if fits < .35 or fits < 1.15 * luck:
            print("  %s shows something else than the model from there: %.0f%% of it fits, %.0f%% would by chance" % (said, 100 * fits, 100 * luck))
            continue
        print("  %.0f%% of what can be seen from there is where %s has it" % (100 * fits, said))
        xm, ym, mirrored = eye.sees(flip, back, height / body)
        # where the two disagree all around, the picture's shapes lie somewhere else than the model's, and even the right colour there would bring the wrong edges along
        dots = (i * w + j)[seen]
        n = np.bincount(dots, minlength=w * h).astype(np.float64)
        good = (np.bincount(dots, kin[i, j, own][seen], w * h) / np.maximum(n, 1)).reshape(h, w)
        there = (n > 0).reshape(h, w).astype(np.float64)
        trust = np.clip((even(good, body * .025) / np.maximum(even(there, body * .025), 1e-3) - .78) / .17, 0, 1).astype(np.float32)
        lie = lies.setdefault(picture, {})
        for c in range(len(colours)):
            if (n > 0).any() and (here := seen & (own == c)).sum() > 200:
                count = even(np.bincount((i * w + j)[here], minlength=w * h).astype(np.float64).reshape(h, w), 2)
                share = (count / np.maximum(even(n.reshape(h, w), 2), 1e-3) * (even(there, 2) > .3)).astype(np.float32)
                lie[c] = np.maximum(lie.get(c, 0), share)
            mask = kin[..., c].astype(np.float64)
            if mask.mean() < .0005:
                continue
            if (c, round(body)) not in made:
                inner = np.clip(even(mask, 2.5) * 2.2 - 1.1, 0, 1)          # away from the rim, where the next thing begins
                grey = np.log(np.maximum(lin @ GREY, 1e-3))
                wide = even(grey * mask, body * .08) / np.maximum(even(mask, body * .08), 1e-3)
                fine = even(grey * mask, 3) / np.maximum(even(mask, 3), 1e-3)
                bent = np.clip(np.log(np.maximum(lin, 1e-3)) - np.log(np.maximum(mids[c], 1e-3)) - (wide - math.log(max(mids[c] @ GREY, 1e-3)))[..., None], -1.2, 1.2)
                made[c, round(body)] = np.dstack([inner, bent, grey - fine]).astype(np.float32)
            m = made[c, round(body)]
            for px, py, sq, much in ((x, y, square, 1.), (xm, ym, mirrored, .6)):
                mine = np.flatnonzero((own == c) & (sq > 0))
                a, b = np.clip(py[mine] - .5, 0, h - 1.001), np.clip(px[mine] - .5, 0, w - 1.001)
                i0, j0 = a.astype(np.int64), b.astype(np.int64)
                fa, fb = (a - i0).astype(np.float32)[:, None], (b - j0).astype(np.float32)[:, None]
                i1, j1 = np.minimum(i0 + 1, h - 1), np.minimum(j0 + 1, w - 1)
                v = (m[i0, j0] * (1 - fb) + m[i0, j1] * fb) * (1 - fa) + (m[i1, j0] * (1 - fb) + m[i1, j1] * fb) * fa
                share = v[:, 0] * trust[i0, j0] * (sq[mine] * much).astype(np.float32)
                weight = share ** 3                                         # whichever looks at it most squarely has the say
                total[mine] += weight
                paint[mine] += v[:, 1:4] * weight[:, None]
                rise[mine] += v[:, 4] * weight * (height / body)
                rest[mine] *= 1 - share
    if not (rest < .5).any():
        return None, lies
    W, R, T = np.zeros(which.shape, np.float32), np.ones(which.shape + (3,), np.float32), np.zeros(which.shape, np.float32)
    whole = np.maximum(total, 1e-9)
    W[at], R[at], T[at] = 1 - rest, np.exp(paint / whole[:, None]), rise / whole
    print("  took %.0f%% of the paint straight from the pictures" % (100 * (1 - rest).mean()))
    return (W, R, T), lies


def lay(maps, which, colours, place, facing, spots, height, dot, camera=None, direct=None, size=None):
    """Paint the sheet: every dot of a colour in spots gets the surface that spot shows. dot: from spacing(). direct: what straight() found. size: {picture: metres to a dot of it}, where that's known. Returns how deep the paint lies, in metres."""
    tall, arts = np.zeros(which.shape, np.float32), {p: look.load(p) for p, _ in spots.values()}
    kinds, kind = np.unique((np.clip(maps["color"][..., :3], 0, 1) ** (1 / 2.2) * 63 + .5).astype(np.int32) @ (4096, 64, 1), return_inverse=True)     # alike colours shift alike
    lab, mids = _lab((np.stack([kinds // 4096, kinds // 64 % 64, kinds % 64], 1) / 63) ** 2.2).astype(np.float32), _lab(colours)
    shift, total = np.zeros((len(kinds), 3), np.float32), np.full(len(kinds), 1e-6, np.float32)
    for i, c in enumerate(colours):         # the picture says which colour, both say how light. Where one runs into the next, so does the change
        w = np.exp(-(((lab - mids[i]) * (.6, 1, 1)) ** 2).sum(1) / 150)
        shift += w[:, None] * (meet(c, arts[spots[i][0]], spots[i][1]) / np.maximum(c, 1e-3) if i in spots else 1)
        total += w
    shift = np.where((which >= 0)[..., None], (shift / total[:, None]).astype(np.float32)[kind.reshape(which.shape)], np.float32(1))
    for i, (picture, box) in spots.items():
        at = which == i
        metres = (size or {}).get(picture) or measure(arts[picture], box, height, camera)
        N = facing[at]
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
        rel = grow(Swatch(arts[picture], box, float(np.median(dot[at])) / metres, height / metres * .025), place[at], N.astype(np.float32), metres, i)
        if direct:
            share = direct[0][at][:, None]
            rel[:, :3] = np.exp(np.log(np.maximum(rel[:, :3], 1e-3)) * (1 - share) + np.log(np.maximum(direct[1][at], 1e-3)) * share)
            rel[:, 3] = rel[:, 3] * (1 - share[:, 0]) + direct[2][at] / metres * share[:, 0]
        shift[at] *= rel[:, :3]
        tall[at] = rel[:, 3] * metres
        maps["rough"][at, 0] = np.clip(maps["rough"][at, 0] - np.clip(rel[:, 3], -.5, .5) * .3, .05, 1)
        print("  painted %s from %s at %s, %.2g m across" % (tag(colours[i]), os.path.basename(picture), ",".join(map(str, box)), box[2] * metres))
    if direct:                              # a colour with no clean spot can still be seen
        for i in set(range(len(colours))) - set(spots):
            at = which == i
            shift[at] *= direct[1][at] ** direct[0][at][:, None]
            tall[at] = direct[2][at] * direct[0][at]
    maps["color"][..., :3] = np.clip(maps["color"][..., :3] * shift, 0, 1)
    return tall


def spacing(place, usual):
    """Metres between neighbouring dots of the sheet, along each of its two directions. usual: about what it is, for where it can't be told."""
    gap = np.stack([np.linalg.norm(np.roll(place, 1, axis) - np.roll(place, -1, axis), axis=2) / 2 for axis in (1, 0)], -1)
    return np.where((gap > usual / 20) & (gap < usual * 20), gap, usual).astype(np.float32)


def relief(tall, which, dot, strength=1.2):
    """How the painted detail tips the surface, as slopes along the sheet's two directions. Never across the rim of a patch. dot: from spacing()."""
    out = np.zeros(tall.shape + (2,), np.float32)
    for axis, k in ((1, 0), (0, 1)):
        a, b = np.roll(tall, 1, axis), np.roll(tall, -1, axis)
        ok = (np.roll(which, 1, axis) == which) & (np.roll(which, -1, axis) == which) & (which >= 0)
        out[..., k] = np.where(ok, (a - b) / (2 * dot[..., k]) * strength, 0)
    return np.clip(out, -.6, .6)


def show(path, spots):
    """The pictures with each spot marked, so a wrong one can be put right. spots: {colour: (picture, box)}."""
    tiles = []
    for picture in dict.fromkeys(p for p, _ in spots.values()):
        a = look.load(picture)
        for name, (p, (x, y, w, h)) in spots.items():
            if p != picture:
                continue
            for q, r in (((x, y), (x + w, y)), ((x + w, y), (x + w, y + h)), ((x + w, y + h), (x, y + h)), ((x, y + h), (x, y))):
                look.line(a, q, r, (0, 0, 0), 5)
                look.line(a, q, r, (1, 1, 1), 2)
            look.write(a, x, y + h + 3, name.lstrip("#"), k=max(1, a.shape[1] // 700))
        tiles.append(a)
    look.save(path, look.grid(tiles, 1))
