"""Shot: measure a picture instead of guessing from it, then hold the model up against it.

A symmetrical subject seen from an angle is its own stereo pair: its left eye and its right eye are the
same point seen by two cameras. From a few such pairs, the solver finds the camera and the true depth of
each point. Where a foot touches the ground, where one thing hides another, and lengths you know add more.

    s = Shot("ref.png", view=(40, 10), size=2.0)          # seen from 40 degrees round to its left, 10 up; about 2 m
    s.ruler("look/ruler.png")                             # the picture with numbered lines: read positions off it
    s.pair("eye", (835,655), (705,655))                   # the same feature on both sides, in either order
    s.point("nose", (760,790), on="mid")                  # on the line of symmetry
    s.point("hoof FL", (1015,960), on="ground")
    s.before("horn.L", "hump")                            # nearer the camera than
    s.solve()                                             # prints each point in metres, and how surely its depth is known
    s["eye.L"]                                            # -> array([x, y, z]); s.still["eye.L"] before its group was turned
    s.compare("look/compare.png")                         # picture, model, one laid over the other, and depth

Pixels are measured from the picture's top left.
"""
import math
import os
import bpy
import numpy as np
from mathutils import Matrix
from . import look
from .clay import turn


class Shot:
    def __init__(self, path, view=(35, 10), size=2., lens=50, lens_known=False):
        self.path, self.img = path, look.load(path)
        self.h, self.w = self.img.shape[:2]
        self.view, self.size, self.lens, self.lens_known = view, float(size), float(lens), lens_known
        self.pts, self.rules, self.groups = {}, [], {}
        self.x = None

    # ---------------------------------------------------------------- reading the picture
    def ruler(self, path, box=None, step=None, width=1500):
        """The picture, or the part inside box=(left, top, right, bottom), enlarged and ruled with pixel numbers."""
        l, t, r, b = [int(v) for v in (box or (0, 0, self.w, self.h))]
        a = look.resize(self.img[t:b, l:r], (width, width))
        k = a.shape[1] / (r - l)
        step = step or next(s for s in (5, 10, 20, 25, 50, 100, 200, 250, 500) if s * k >= 70)
        for u in range(math.ceil(l / step) * step, r, step):
            x = int((u - l) * k)
            a[:, x] = a[:, x] * .45 + (.55, .5, 0)
            look.write(a, x + 2, 0, u, (1, .9, .2))
        for v in range(math.ceil(t / step) * step, b, step):
            y = int((v - t) * k)
            a[y] = a[y] * .45 + np.array((0, .5, .55))
            look.write(a, 0, y + 2, v, (.3, 1, 1))
        return look.save(path, a)

    def pick(self, u, v, r=4):
        """The colour at a spot, as '#rrggbb'."""
        c = np.median(self.img[max(0, int(v) - r):int(v) + r + 1, max(0, int(u) - r):int(u) + r + 1].reshape(-1, 3), 0)
        return "#%02x%02x%02x" % tuple(int(x * 255 + .5) for x in c)

    def palette(self, box=None, n=8, mask=None):
        """The main colours and how much of the area each covers."""
        l, t, r, b = [int(v) for v in (box or (0, 0, self.w, self.h))]
        a = self.img[t:b, l:r]
        a = a[mask[t:b, l:r]] if mask is not None else a.reshape(-1, 3)
        a = a[np.random.default_rng(0).permutation(len(a))[:20000]]
        c = a[:1]
        for _ in range(n - 1):
            c = np.vstack([c, a[np.argmax(np.min(((a[:, None] - c[None]) ** 2).sum(2), 1) * np.random.default_rng(len(c)).random(len(a)))]])
        for _ in range(15):
            k = np.argmin(((a[:, None] - c[None]) ** 2).sum(2), 1)
            c = np.array([a[k == i].mean(0) if (k == i).any() else c[i] for i in range(n)])
        s = np.bincount(k, minlength=n) / len(a)
        out = [("#%02x%02x%02x" % tuple(int(v * 255 + .5) for v in c[i]), round(float(s[i]), 3)) for i in np.argsort(-s)]
        print("palette:", out)
        return out

    def subject(self, box=None, tol=.09, seeds=()):
        """A mask of whatever stands out from the plain background that touches the edge of the box.
        For a busy background, trace the outline yourself on the ruler and use inside()."""
        l, t, r, b = [int(v) for v in (box or (0, 0, self.w, self.h))]
        a = self.img[t:b, l:r]
        edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
        mid = np.median(edge, 0)
        like = np.abs(a - mid).max(2) < tol * 2
        soft = np.ones(a.shape[:2], bool)
        soft[1:] &= np.abs(a[1:] - a[:-1]).max(2) < tol
        soft[:, 1:] &= np.abs(a[:, 1:] - a[:, :-1]).max(2) < tol
        ok = like & soft
        out = np.zeros_like(ok)
        out[0], out[-1], out[:, 0], out[:, -1] = ok[0], ok[-1], ok[:, 0], ok[:, -1]
        for u, v in seeds:          # spots of background enclosed by the subject
            out[int(v) - t, int(u) - l] = True
        while True:                 # sweep the background inward in all four directions until nothing changes
            n0 = out.sum()
            for ax, rev in ((0, 0), (0, 1), (1, 0), (1, 1)):
                o, k = (np.flip(out, ax), np.flip(ok, ax)) if rev else (out, ok)
                o, k = (o, k) if ax == 0 else (o.T, k.T)
                for i in range(1, len(o)):
                    o[i] |= o[i - 1] & k[i]
            if out.sum() == n0:
                break
        m = np.zeros((self.h, self.w), bool)
        m[t:b, l:r] = ~out
        return m

    def inside(self, poly):
        """A mask of everything within an outline you traced."""
        y, x = np.mgrid[0:self.h, 0:self.w] + .5
        m = np.zeros((self.h, self.w), bool)
        P = np.asarray(poly, float)
        for a, b in zip(P, np.roll(P, -1, 0)):
            if a[1] != b[1]:
                m ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])
        return m

    def trace(self, mask, detail=1.5, height=None, foot=None, middle=None):
        """The outline of the largest shape in a mask. With height= (metres) it comes back in metres,
        feet at 0 and centred, ready to be the front= or side= of Clay.body, or the shape of a slab."""
        S = np.pad(mask, 1)
        E = {}
        for y, x in np.argwhere(S):     # walk the pixel edges, subject on the right
            for dy, dx, p, q in ((-1, 0, (x, y), (x + 1, y)), (0, 1, (x + 1, y), (x + 1, y + 1)), (1, 0, (x + 1, y + 1), (x, y + 1)), (0, -1, (x, y + 1), (x, y))):
                if not S[y + dy, x + dx]:
                    E.setdefault(p, []).append(q)
        best = []
        while E:
            p = next(iter(E))
            loop = [p]
            while True:
                q = E[p].pop()
                if not E[p]:
                    del E[p]
                p = q
                if p == loop[0] or p not in E:
                    break
                loop.append(p)
            if len(loop) > len(best):
                best = loop
        P = np.array(best, float) - 1
        P = (P + np.roll(P, 1, 0) + np.roll(P, -1, 0)) / 3

        def thin(a):
            if len(a) < 3:
                return a
            e = a[-1] - a[0]
            L = np.hypot(*e)
            d = np.abs(e[0] * (a[:, 1] - a[0, 1]) - e[1] * (a[:, 0] - a[0, 0])) / L if L > 1e-9 else np.hypot(*(a - a[0]).T)
            i = int(np.argmax(d))
            return np.vstack([thin(a[:i + 1])[:-1], thin(a[i:])]) if d[i] > detail else a[[0, -1]]
        k = len(P) // 2
        P = np.vstack([thin(P[:k + 1])[:-1], thin(np.vstack([P[k:], P[:1]]))[:-1]])
        if height:
            lo, hi = P[:, 1].min(), P[:, 1].max()
            m = height / (hi - lo)
            P = np.stack([(P[:, 0] - (middle if middle is not None else (P[:, 0].min() + P[:, 0].max()) / 2)) * m, ((foot if foot is not None else hi) - P[:, 1]) * m], 1)
        return P

    # ---------------------------------------------------------------- what you can see
    def point(self, name, uv, on=None, at=None, group=None, sure=1.):
        """A feature. on="mid" lies on the line of symmetry, on="ground" touches the floor, on="axis" is on the upright line
        through the middle: the top of a bottle, a lamp, a tower. at=(x,y,z) if you know it, with None for what you do not."""
        if on == "axis":
            on, at = None, (0, 0, None)
        self.pts[name] = dict(uv=[np.asarray(uv, float)], on=on, at=at, group=group, pair=False, sure=sure)
        return self

    def pair(self, name, a, b, on=None, at=None, group=None, sure=1.):
        """The same feature on the left and right. It becomes "name.L" and "name.R"."""
        if math.cos(math.radians(self.view[0])) * (a[0] - b[0]) < 0:    # the model's left is the picture's right when it faces us
            a, b = b, a
        self.pts[name] = dict(uv=[np.asarray(a, float), np.asarray(b, float)], on=on, at=at, group=group, pair=True, sure=sure)
        return self

    def group(self, name, turned=(0, 0, 0), about=(0, 0, 0)):
        """Points that turn together, such as a head turned on its neck. Give your guess of the turn, in degrees,
        and the point they turn about: the name of a point on the line of symmetry, or (x,y,z)."""
        self.groups[name] = (np.radians(np.asarray(turned, float)), about)
        return self

    def opposite(self, a, b, loose=.04):
        """Two points about equally far from the middle but not level, such as the feet of a walking animal.
        a is the one on the model's own left."""
        self.rules.append(("opposite", a, b, loose))
        return self

    def length(self, a, b, metres):
        self.rules.append(("length", a, b, float(metres)))
        return self

    def same_length(self, a, b, c, d):
        """a to b is as long in life as c to d: two paws, two wheels, two windows."""
        self.rules.append(("same", a, b, (c, d)))
        return self

    def before(self, a, b, by=None):
        """a is nearer the camera than b, as seen wherever a covers b."""
        self.rules.append(("before", a, b, self.size * .03 if by is None else by))
        return self

    def above(self, a, b, axis="z"):
        """a is straight above b: a post, a hanging lamp, a wall's edge."""
        self.rules.append(("above", a, b, None))
        return self

    # ---------------------------------------------------------------- solving
    def _cam(self, x):
        az, el, roll, lf, sx, sy, ld = x[:7]
        e = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
        right = np.array([math.cos(az), math.sin(az), 0])
        up = np.cross(e, right)
        c, s = math.cos(roll), math.sin(roll)
        right, up = right * c + up * s, up * c - right * s
        dist = math.exp(ld)
        return right, up, e, e * dist + right * sx + up * sy, math.exp(lf)

    def project(self, P, x=None):
        """World points to pixels, with their distance from the camera."""
        r, u, e, C, f = self._cam(self.x if x is None else x)
        q = np.atleast_2d(P) - C
        z = np.maximum(-(q @ e), 1e-6)
        k = f / 36 * max(self.w, self.h)
        return np.stack([self.w / 2 + q @ r / z * k, self.h / 2 - q @ u / z * k], 1), z

    def _index(self):
        """Lay the points out as arrays, so one try costs microseconds."""
        self.names, idx, flip, uv, sure, grp = [], [], [], [], [], []
        gs = list(self.groups)
        for i, (k, d) in enumerate(self.pts.items()):
            for j, q in enumerate(d["uv"]):
                self.names.append(k + (".L", ".R")[j] if d["pair"] else k)
                idx.append(i)
                flip.append(-1. if j else 1.)
                uv.append(q)
                sure.append(d["sure"])
                grp.append(gs.index(d["group"]) if d["group"] else -1)
        self.at_ = {n: i for i, n in enumerate(self.names)}
        self.frame = math.log(max(self.w, self.h) / 36 / max(np.linalg.norm(np.ptp(np.array(uv), 0)) * .85, 30))
        self.I = dict(idx=np.array(idx), flip=np.array(flip), uv=np.array(uv), sure=np.array(sure), grp=np.array(grp))
        D = list(self.pts.values())
        self.mid = np.array([i for i, d in enumerate(D) if d["on"] == "mid"], int)
        self.floor = np.array([j for j, i in enumerate(idx) if D[i]["on"] == "ground"], int)
        self.given = [(j, a, v) for j, i in enumerate(idx) if flip[j] > 0 and D[i]["at"] is not None for a, v in enumerate(D[i]["at"]) if v is not None]
        self.loose = np.array([j for j, i in enumerate(idx) if D[i]["on"] is None and not D[i]["pair"] and D[i]["at"] is None], int)

    def _place(self, x):
        n = len(self.pts)
        X = x[7:7 + 3 * n].reshape(-1, 3) * self.size
        W = X[self.I["idx"]].copy()
        W[:, 0] *= self.I["flip"]
        for i, (g, (_, about)) in enumerate(self.groups.items()):
            m = self.I["grp"] == i
            p = X[list(self.pts).index(about)] if isinstance(about, str) else np.asarray(about, float)
            W[m] = (W[m] - p) @ turn(np.degrees(x[7 + 3 * n + 3 * i:][:3])).T + p
        return W

    def _world(self, x):
        self._index()
        return dict(zip(self.names, self._place(x)))

    def _cost(self, x):
        W, S, e, D = self._place(x), self.size, self._cam(x)[2], self.at_
        uv, _ = self.project(W, x)
        mid = W.mean(0)
        px = np.linalg.norm(uv - self.I["uv"], axis=1) / (max(self.w, self.h) * .003) * self.I["sure"]
        soft = np.where(px > 2.5, np.sqrt(np.maximum(5 * px - 6.25, 0)) / np.maximum(px, 1e-9), 1.)      # one misread point must not bend the rest
        spread = max(math.sqrt(((W - mid) ** 2).sum(1).mean()) / S, 1e-9)
        far = np.linalg.norm(W - mid, axis=1) / S / (spread / .36)
        res = [((uv - self.I["uv"]) / (max(self.w, self.h) * .003) * (self.I["sure"] * soft)[:, None]).ravel(),
               ((W - mid) / S / .8).ravel(),                        # everything belongs to one subject about this big
               np.maximum(0, far - .7) / .03,
               mid / S / 2.,
               x[7 + 3 * self.mid] / .004, W[self.floor, 2] / S / .004,
               np.array([(W[j, a] - v) / S / .004 for j, a, v in self.given])]
        sized = self.given or any(r[0] == "length" for r in self.rules)
        one = [math.log(spread / .36) / (.6 if sized else .05)]
        z = -((W - self._cam(x)[3]) @ e) / S / (spread / .36)                        # a subject this size, through this lens, filling this much
        one.append((math.log(max(z.mean(), 1e-9)) - x[3] - self.frame) / .25)     # of the frame, stands about so far away
        for i, (_, about) in enumerate(self.groups.values()):       # what turns together hangs together
            m = self.I["grp"] == i
            p = W[self.at_[about]] if isinstance(about, str) else np.asarray(about, float)
            one += list(((W[m] - p) / S / .5).ravel())
        for kind, a, b, v in self.rules:
            A, B = W[D[a]], W[D[b]]
            if kind == "length":
                one.append((np.linalg.norm(A - B) - v) / (v * .01))
            elif kind == "same":
                one.append(math.log(max(np.linalg.norm(A - B), 1e-6) / max(np.linalg.norm(W[D[v[0]]] - W[D[v[1]]]), 1e-6)) / .03)
            elif kind == "before":
                one.append(max(0, v - (A - B) @ e) / S / .02)
            elif kind == "opposite":
                one += [(A[0] + B[0]) / S / v, min(0, A[0] - B[0] - .03 * S) / S / .03]
            else:
                one += list((A - B)[:2] / S / .006)
        if len(self.floor):
            one.append(np.minimum(W[:, 2], 0).sum() / S / .01)      # nothing is under the floor
        one += [(x[0] - math.radians(self.view[0])) / .2, (x[1] - math.radians(self.view[1])) / .1, x[2] / .03,
                (x[3] - math.log(self.lens)) / (.01 if self.lens_known else .3)]
        j = 7 + 3 * len(self.pts)
        for g, (t, _) in self.groups.items():
            one += list((x[j:j + 3] - t) / (.12, .03, .3))      # heads nod and turn; they seldom tip sideways
            j += 3
        return np.concatenate(res + [np.array(one)])

    def _jac(self, x, r0):
        J = np.empty((len(r0), len(x)))
        for i in range(len(x)):
            y = x.copy()
            y[i] += 1e-6
            J[:, i] = (self._cost(y) - r0) / 1e-6
        return J

    def _fit(self, warm=None):
        """Least squares from a few starting cameras, or from one earlier answer."""
        self._index()
        uv, n = self.I["uv"], len(self.pts)
        span = max(np.ptp(uv, 0).max(), 30)
        best = None
        for daz, lf in [(0, 1), (-.3, 1), (.3, 1), (0, 1.6)] if warm is None else [(0, 1)]:
            f = self.lens * lf
            dist = f / 36 * max(self.w, self.h) * self.size / span
            x = np.zeros(7 + 3 * n + 3 * len(self.groups))
            x[:4] = math.radians(self.view[0]) + daz, math.radians(self.view[1]), 0, math.log(f)
            x[6] = math.log(dist)
            c = (uv.min(0) + uv.max(0)) / 2
            k = f / 36 * max(self.w, self.h)
            x[4], x[5] = -(c[0] - self.w / 2) * dist / k, (c[1] - self.h / 2) * dist / k
            r, u, e, C, _ = self._cam(x)
            for i, d in enumerate(self.pts.values()):
                q = np.mean(d["uv"], 0)
                p = C + (-e + r * (q[0] - self.w / 2) / k - u * (q[1] - self.h / 2) / k) * dist
                if d["pair"]:
                    p[0] = np.hypot(*(d["uv"][0] - d["uv"][1])) / k * dist / 2
                if d["on"] == "mid":
                    p[0] = 0
                x[7 + 3 * i:10 + 3 * i] = p / self.size
            for i, g in enumerate(self.groups):
                x[7 + 3 * n + 3 * i:][:3] = self.groups[g][0]
            if warm is not None:
                x = warm.copy()
            lam, r0 = 1e-2, self._cost(x)
            for _ in range(60):
                J = self._jac(x, r0)
                H, g = J.T @ J, J.T @ r0
                for _ in range(8):
                    dx = -np.linalg.solve(H + lam * np.diag(np.diag(H) + 1e-9), g)
                    r1 = self._cost(x + dx)
                    if r1 @ r1 < r0 @ r0:
                        break
                    lam *= 4
                else:
                    break
                gain = r0 @ r0 - r1 @ r1
                x, r0, lam = x + dx, r1, max(lam * .3, 1e-9)
                if gain < 1e-5 * (r0 @ r0 + 1e-9):
                    break
            if best is None or r0 @ r0 < best[0]:
                best = (r0 @ r0, x, self._jac(x, r0))
        return best

    def _doubt(self, x):
        """Above 1 when the answer strains against the points or against the view you gave."""
        off = np.abs([(x[0] - math.radians(self.view[0])) / .2, (x[1] - math.radians(self.view[1])) / .1, x[2] / .03, (x[3] - math.log(self.lens)) / .3]).max() / 2.2
        miss = np.linalg.norm(self.project(self._place(x), x)[0] - self.I["uv"], axis=1)
        return max(off, miss.max() / (max(self.w, self.h) * .008)), miss

    def solve(self, quiet=False):
        """Find the camera and every point at once. A point that contradicts all the others is set aside and named."""
        best = self._fit()
        aside = []
        held = {a for k, a, *_ in self.rules} | {b for k, a, b, *_ in self.rules} | {g[1] for g in self.groups.values() if isinstance(g[1], str)}
        for _ in range(3):
            doubt, miss = self._doubt(best[1])
            if doubt < 1 or len(self.pts) < 7:
                break
            order = [list(self.pts)[i] for i in dict.fromkeys(self.I["idx"][np.argsort(-miss)])]
            tries = []
            for k in [k for k in order if k not in held and not {k + ".L", k + ".R"} & held][:5]:
                d, keep = self.pts[k], dict(self.pts)
                del self.pts[k]
                b = self._fit()
                tries.append((b[0], k, b))
                self.pts = keep
            tries.sort(key=lambda t: t[0])
            if not tries or tries[0][0] > best[0] * .75:
                break
            _, k, best = tries[0]
            aside.append(k)
            self.pts = {n: d for n, d in self.pts.items() if n != k}
            self._index()
        self.aside = aside
        _, self.x, J = best
        self._index()
        self.world = self._world(self.x)
        n = len(self.pts)
        X = self.x[7:7 + 3 * n].reshape(-1, 3) * self.size
        self.still = {k: X[i] * ((self.I["flip"][j], 1, 1)) for j, (k, i) in enumerate(zip(self.names, self.I["idx"]))}
        self.turned = {g: np.degrees(self.x[7 + 3 * n + 3 * i:][:3]).round(1).tolist() for i, g in enumerate(self.groups)}
        # how surely each depth is known: the spread the measurements leave along the line of sight
        cov = np.linalg.pinv(J.T @ J + 1e-9 * np.eye(len(self.x)))
        r, u, e, C, f = self._cam(self.x)
        self.unsure = {}
        for i, k in enumerate(self.pts):
            a = np.zeros(len(self.x))
            a[7 + 3 * i:10 + 3 * i] = e
            for j in range(len(self.pts)):      # relative to the subject as a whole
                a[7 + 3 * j:10 + 3 * j] -= e / len(self.pts)
            self.unsure[k] = float(math.sqrt(max(a @ cov @ a, 0)) * self.size)
        if not quiet:
            az, el, roll = np.degrees(self.x[:3])
            print("camera: %.0f round, %.0f up, roll %.1f, lens %.0f mm, %.2f m away" % (az, el, roll, f, np.linalg.norm(C)))
            print("%-18s %8s %8s %8s   %s" % ("point", "x", "y", "z", "miss    depth"))
            for k, d in self.pts.items():
                names = [k + ".L", k + ".R"] if d["pair"] else [k]
                for n, uv_ in zip(names, d["uv"]):
                    q, _ = self.project(self.world[n])
                    g = self.unsure[k]
                    print("%-18s %8.3f %8.3f %8.3f   %4.1fpx  %s +-%.2f m" % (n, *self.world[n], np.hypot(*(q[0] - uv_)), "measured" if g < .06 * self.size else "rough" if g < .2 * self.size else "GUESSED", g))
            doubt, miss = self._doubt(self.x)
            if aside:
                print("SET ASIDE, because the rest agree without it:", ", ".join(aside), "(the outline of a round form is not one point seen twice; use corners, eyes, nostrils, tips)")
            if doubt > 1:
                print("DOUBTFUL: the points disagree with each other or with your view. Look again at", ", ".join(dict.fromkeys(self.names[i] for i in np.argsort(-miss)[:3])), "and at which are really on the middle or the ground.")
            for g, t in self.turned.items():
                print("%s is turned (%.0f, %.0f, %.0f) degrees. Build it straight, from .still[name], then pose it:" % (g, *t),
                      {k: [round(float(v), 3) for v in self.still[k]] for k in self.still if self.pts[k.rsplit(".", 1)[0] if k not in self.pts else k]["group"] == g})
            for kind, a, b, v in self.rules:
                if kind == "before" and (self.world[a] - self.world[b]) @ e < 0:
                    print("CANNOT SATISFY:", a, "in front of", b)
        return self

    def __getitem__(self, name):
        return self.world[name].copy()

    # ---------------------------------------------------------------- from a pixel to a place
    def ray(self, u, v):
        """(camera position, direction) through a pixel."""
        r, up, e, C, f = self._cam(self.x)
        k = f / 36 * max(self.w, self.h)
        d = -e + r * (u - self.w / 2) / k - up * (v - self.h / 2) / k
        return C, d / np.linalg.norm(d)

    def on_plane(self, uv, through, normal):
        """Where the line of sight through a pixel meets a plane."""
        C, d = self.ray(*uv)
        n = np.asarray(normal, float)
        return C + d * ((np.asarray(through, float) - C) @ n) / (d @ n)

    def on_ground(self, uv, z=0.):
        """Where something stands: read the pixel where it meets the floor."""
        return self.on_plane(uv, (0, 0, z), (0, 0, 1))

    def on_mid(self, uv):
        """The place on the model's line of symmetry behind this pixel."""
        return self.on_plane(uv, (0, 0, 0), (1, 0, 0))

    def level_with(self, uv, name):
        """The place behind this pixel that is as far away as a known point (a name or x,y,z)."""
        p = self.world[name] if isinstance(name, str) else np.asarray(name, float)
        return self.on_plane(uv, p, self._cam(self.x)[2])

    def tall(self, foot_uv, top_uv):
        """(where it stands, its height) for an upright thing: a tree, a post, a person."""
        p = self.on_ground(foot_uv)
        C, d = self.ray(*top_uv)
        n = C - p
        n[2] = 0
        q = C + d * ((p - C) @ n) / (d @ n)
        return p, float(q[2])

    def hit(self, uv, obs=None):
        """Where the line of sight through a pixel meets the model: (point, normal, object name) or None.
        Put a mark on the skin exactly where the picture shows it."""
        C, d = self.ray(*uv)
        dg = bpy.context.evaluated_depsgraph_get()
        ok, p, n, _, ob, _ = bpy.context.scene.ray_cast(dg, C.tolist(), d.tolist())
        return (np.array(p), np.array(n), ob.name) if ok else None

    # ---------------------------------------------------------------- holding the model up to it
    def camera(self):
        """Put the scene's camera where the picture was taken from."""
        r, u, e, C, f = self._cam(self.x)
        c = bpy.data.objects.get("shot cam") or bpy.data.objects.new("shot cam", bpy.data.cameras.new("shot cam"))
        if c.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(c)
        c["stage"] = True
        M = np.eye(4)
        M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = r, u, e, C
        c.matrix_world = Matrix(M.tolist())
        c.data.lens, c.data.sensor_width, c.data.sensor_fit = f, 36, "AUTO"
        d = np.linalg.norm(C)
        c.data.clip_start, c.data.clip_end = d * .005, d * 50 + 1000
        bpy.context.scene.camera = c
        return c

    def render(self, obs=None, mode="color", width=900, samples=32, own_light=False):
        """The model from the picture's camera: (colours, coverage)."""
        obs = look.shown(obs)
        q = look._Quiet(obs, own_light)
        s = bpy.context.scene
        try:
            cam = self.camera()
            bpy.context.view_layer.update()
            flat = look.is_flat(obs)
            mid, rad, _, _ = look.extent(obs)
            if mode == "depth":
                _, z = self.project(look.cloud(obs))
                bpy.context.view_layer.material_override = _depth(*np.percentile(z, (1, 99)))
            elif mode != "color":
                bpy.context.view_layer.material_override = look._mode(mode)
            s.view_settings.view_transform = "Standard" if flat or mode in ("depth", "shape") else look.TONE
            if not own_light:
                s.world = bpy.data.worlds.get("look world") or bpy.data.worlds.new("look world")
                look._world((.62, .68, .78), (.35, .32, .3), .7)
                look._lamp("look key", cam, (-1.2, 1.9, 1.7), 1.5, 1.3, (1, .96, .9), mid, rad)
                look._lamp("look rim", cam, (1.9, 1.2, -1.8), 1.2, 1.2, (.85, .93, 1), mid, rad)
            a = look_rgba((width, round(width * self.h / self.w)), samples)
            return a[:, :, :3], a[:, :, 3]
        finally:
            q.back()

    def compare(self, path, obs=None, crops=(), mask=None, width=900, own_light=False):
        """One page: the picture, the model, the model's edges drawn on the picture, and the model's depth (warm near, blue far).
        Give mask (from subject or inside) to see and measure where the outlines differ: red is model that
        should not be there, blue is missing. crops=[(left,top,right,bottom)] sets details side by side, large."""
        a, al = self.render(obs, width=width, own_light=own_light)
        d, _ = self.render(obs, "depth", width=width, samples=4)
        ref = look.resize(self.img, width)[:a.shape[0], :a.shape[1]]
        a, al, d = a[:ref.shape[0], :ref.shape[1]], al[:ref.shape[0], :ref.shape[1]], d[:ref.shape[0], :ref.shape[1]]
        pre = a * al[:, :, None] + .5 * (1 - al[:, :, None])
        over = ref * .75 + .12
        lum = a.mean(2)
        ed = np.zeros(lum.shape, bool)
        for g, t in ((lum * (al > .5), .1), (al, .4), (d.mean(2) * (al > .5) + d[:, :, 0], .12)):
            ed[1:, 1:] |= (np.abs(g[1:, 1:] - g[:-1, 1:]) > t) | (np.abs(g[1:, 1:] - g[1:, :-1]) > t)
        over[ed] = (1, .1, .1)
        if mask is not None:
            m = look.resize(mask[:, :, None].astype(np.float32), width)[:ref.shape[0], :ref.shape[1], 0] > .5
            b = al > .5
            over[b & ~m] = over[b & ~m] * .4 + np.array((.6, 0, 0))
            over[m & ~b] = over[m & ~b] * .4 + np.array((0, .1, .6))
            iou = (m & b).sum() / max((m | b).sum(), 1)
            print("outline agreement: %.1f%%   extra %.1f%%   missing %.1f%%" % (100 * iou, 100 * (b & ~m).sum() / m.sum(), 100 * (m & ~b).sum() / m.sum()))
        for p, uv in [(self.world[n], uv) for k, v in self.pts.items() for n, uv in zip(([k + ".L", k + ".R"] if v["pair"] else [k]), v["uv"])]:
            q = np.asarray(uv) * width / self.w
            look.line(over, q - (6, 0), q + (6, 0), (0, 1, 0))
            look.line(over, q - (0, 6), q + (0, 6), (0, 1, 0))
        page = [look.write(ref.copy(), 0, 0, "picture"), look.write(pre, 0, 0, "model"), look.write(over, 0, 0, "model edges on picture"),
                look.write(d * al[:, :, None], 0, 0, "depth: warm near, blue far")]
        out = look.save(path, look.grid(page, 2))
        if crops:
            big, _ = self.render(obs, width=min(self.w * 2, 2400), own_light=own_light)
            row, k = [], big.shape[1] / self.w
            for l, t, r, b in crops:
                A, B = look.resize(self.img[int(t):int(b), int(l):int(r)], (640, 640)), look.resize(big[int(t * k):int(b * k), int(l * k):int(r * k)], (640, 640))
                row += [look.write(A, 0, 0, "picture"), look.write(B, 0, 0, "model")]
            look.save(os.path.splitext(path)[0] + "-crops.png", look.grid(row, 4 if len(crops) > 1 else 2))
        return out


def _lone(m, img, tol):
    """The one biggest figure in a mask, with patches of background it encloses taken out."""
    from .clay import islands

    def biggest(a, least=0):
        n = np.full(a.shape, -1)
        n[a] = np.arange(a.sum())
        F = np.concatenate([np.stack([n[:, :-1].ravel(), n[:, 1:].ravel()], 1), np.stack([n[:-1].ravel(), n[1:].ravel()], 1)])
        F = F[(F >= 0).all(1)]
        lab = islands(int(a.sum()), F)
        c = np.bincount(lab)
        keep = c[lab] >= (least or c.max())
        out = np.zeros(a.shape, bool)
        out[a] = keep
        return out
    if not m.any():
        return m
    back = np.median(img[~m], 0)
    m = biggest(m)
    shut = m & (np.abs(img - back).max(2) < tol * .35)
    return m & ~biggest(shut, max(40, int(m.sum() * .006))) if shut.any() else m


def turnaround(path, picture, views, height, obs=None, size=520, before=None, tol=.09):
    """Hold the model up against a sheet that shows it from several sides at once.
    views: {(degrees round, degrees up): (left, top, right, bottom) of that drawing on the sheet}. height: metres from its lowest to its
    highest point. Each drawing is cut from its plain background, the model is seen from the same side without perspective, the two are
    laid over each other where they fit best, and the agreement is printed. Red is model that should not be there, blue is missing.
    before(view): called first for each view, to strike the pose that drawing shows."""
    s, shot, rows = bpy.context.scene, Shot(picture), []
    for view, box in views.items():
        if before:
            before(view)
            bpy.context.view_layer.update()
        l, t, r, b = [int(v) for v in box]
        m = _lone(shot.subject(box, tol=tol)[t:b, l:r], shot.img[t:b, l:r], tol)
        ys, xs = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
        px = height / (ys[-1] + 1 - ys[0])                      # metres a pixel
        k = size / max(b - t, r - l)
        o_ = look.shown(obs)
        q = look._Quiet(o_, False)
        try:
            cam = look.camera(view, (0, 0, 0), 1)
            mid, rad, lo, hi = look.extent(o_)
            cam.data.type, cam.data.ortho_scale = "ORTHO", max(b - t, r - l) * px
            M = np.array(cam.matrix_world)
            zmid = lo[2] + ((ys[-1] + 1) - (b - t) / 2) * px
            C = np.array([mid[0], mid[1], 0]) + M[:3, 1] * zmid / max(abs(M[2, 1]), .2) + M[:3, 2] * rad * 6
            cam.location = C.tolist()
            cam.data.clip_start, cam.data.clip_end = rad * .01, rad * 30
            bpy.context.view_layer.update()
            flat_ = look.is_flat(o_)
            s.view_settings.view_transform = "Standard" if flat_ else look.TONE
            s.world = bpy.data.worlds.get("look world") or bpy.data.worlds.new("look world")
            look._world((.62, .68, .78), (.35, .32, .3), .7)
            if not flat_:
                look._lamp("look key", cam, (-1.2, 1.9, 1.7), 1.5, 1.3, (1, .96, .9), mid, rad)
            a = look_rgba((round((r - l) * k), round((b - t) * k)), 32)
        finally:
            bpy.data.objects["look cam"].data.type = "PERSP"
            q.back()
        ref = look.resize(shot.img[t:b, l:r], (a.shape[1], a.shape[0]))[:a.shape[0], :a.shape[1]]
        M2 = look.resize(m[:, :, None].astype(np.float32), (a.shape[1], a.shape[0]))[:, :, 0] > .5
        h, w = min(M2.shape[0], a.shape[0]), min(M2.shape[1], a.shape[1])
        a, ref, M2 = a[:h, :w], ref[:h, :w], M2[:h, :w]
        B = a[:, :, 3] > .5
        best = max(((np.roll(np.roll(B, dx, 1), dy, 0) & M2).sum(), -abs(dx) - abs(dy), dx, dy) for dx in range(-w // 5, w // 5, 2) for dy in range(-h // 50, h // 50 + 1, 2))
        a = np.roll(np.roll(a, best[2], 1), best[3], 0)
        B = a[:, :, 3] > .5
        iou = (B & M2).sum() / max((B | M2).sum(), 1)
        print("view %s: outlines agree %.1f%%, extra %.1f%%, missing %.1f%%" % (tuple(view), 100 * iou, 100 * (B & ~M2).sum() / M2.sum(), 100 * (M2 & ~B).sum() / M2.sum()))
        back = np.median(np.concatenate([ref[0], ref[-1]]), 0)
        pic = a[:, :, :3] * a[:, :, 3:] + back * (1 - a[:, :, 3:])
        over = (ref * .5 + pic * .5) * .6 + .4
        over[B & ~M2] = (.9, .1, .1)
        over[M2 & ~B] = (.1, .3, 1)
        rows += [look.write(ref.copy(), 0, 0, "picture"), look.write(pic, 0, 0, "model %g %g" % tuple(view)), look.write(over, 0, 0, "%d%% agree" % (100 * iou))]
    H, W = max(x.shape[0] for x in rows), max(x.shape[1] for x in rows)
    rows = [np.pad(x, ((0, H - x.shape[0]), (0, W - x.shape[1]), (0, 0)), constant_values=.12) for x in rows]
    return look.save(path, look.grid(rows, 6 if len(rows) > 3 else 3))


def look_rgba(size, samples):
    """Render the scene's camera to straight colour and coverage."""
    import tempfile
    s = bpy.context.scene
    f = os.path.join(tempfile.gettempdir(), "gde_s%d.png" % os.getpid())
    look.device()
    s.render.film_transparent = True
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *size, 100
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
    s.render.filepath, s.render.use_file_extension = f, False
    look.steady(lambda: bpy.ops.render.render(write_still=True), again=2, seen=look._something(f))
    s.render.image_settings.color_mode = "RGB"
    im = bpy.data.images.load(f, check_existing=False)
    im.alpha_mode = "STRAIGHT"
    a = np.empty(size[0] * size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    os.remove(f)
    return a.reshape(size[1], size[0], 4)[::-1]


def _depth(near, far):
    from .matter import Nodes
    m = bpy.data.materials.get("look depth") or bpy.data.materials.new("look depth")
    n = Nodes(m)
    z = n.ramp(n.add("CameraData").outputs["View Z Depth"], near, far)
    c = n.add("CombineColor", dict(mode="HSV"), i0=n.math("MULTIPLY", z, .66), i1=.9, i2=n.math("SUBTRACT", 1, n.math("MULTIPLY", z, .5))).outputs[0]
    n.t.links.new(n.add("Emission", Color=c).outputs[0], n.add("OutputMaterial").inputs[0])
    return m
