"""Clay: solid forms that melt into each other, built from strokes, in NumPy.

A stroke is a ball, a limb, a slab, a body, a box, a ring, or your own distance
function. Strokes join with a soft blend, so a neck grows out of a chest and
nothing is pushed through anything else. Every stroke also carries its colour,
its surface and the bone it follows, so one description gives the shape, the
paint and the skin weights.

    c = Clay(blend=0.04)
    c.limb([(0,.6,.9),(0,0,1.0),(0,-.6,1.1)], [(.28,.3),(.34,.42),(.2,.24)], color="#5b4636", bone="spine")
    c.limb([(.2,-.4,.9),(.24,-.42,.5),(.22,-.4,.05)], [.13,.08,.07], bones=["arm.L","fore.L"], parent="spine", mirror=True)
    s = c.sculpt(detail=240)            # arrays you can push and paint
    s.push(.006*fbm(s.P, .08))
    s.paint("#d8c9a8", s.up(.3,.9))
    body = s.finish("body")             # a Blender object

Units are metres, Z is up, the front faces -Y, and +X is the model's own left.
"""
import json
import math
import numpy as np

BIG = 1e3


# ---------------------------------------------------------------- colour
def rgb(c):
    """'#rrggbb', (r,g,b) as seen on screen, or an array already linear -> linear rgb."""
    if c is None:
        return None
    if isinstance(c, str):
        c = c.lstrip("#")
        if len(c) == 3:
            c = "".join(x * 2 for x in c)
        s = np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
        return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)
    if isinstance(c, np.ndarray):
        return c[:3] if c.ndim == 1 else c
    s = np.array(c[:3], float)
    return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)


def mix(a, b, t):
    t = np.clip(t, 0, 1)
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.ndim(t) == 1 and max(a.ndim, b.ndim) >= 1 and (a.shape[-1:] == (3,) or b.shape[-1:] == (3,)):
        t = t[:, None]
    return a + (b - a) * t


def ramp(x, lo, hi):
    """0 at lo, 1 at hi, smooth between. Give lo > hi to run it the other way."""
    t = np.clip((np.asarray(x, float) - lo) / ((hi - lo) or 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- noise
def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return (h ^ (h >> 15)) & 0xFFFFFFFF


def noise(P, size=1.0, seed=0):
    """Smooth noise, about -1..1, with blobs `size` metres across. `size` may be (x,y,z) to stretch it."""
    Q = np.asarray(P, float) / np.asarray(size, float)
    I = np.floor(Q)
    f = Q - I
    u = f * f * f * (f * (f * 6 - 15) + 10)
    I = I.astype(np.int64)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
                g = (h & 1023) / 511.5 - 1, ((h >> 10) & 1023) / 511.5 - 1, ((h >> 20) & 1023) / 511.5 - 1
                d = g[0] * (f[:, 0] - dx) + g[1] * (f[:, 1] - dy) + g[2] * (f[:, 2] - dz)
                w = ((u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1])
                     * (u[:, 2] if dz else 1 - u[:, 2]))
                out = out + w * d
    return out * 1.5


def fbm(P, size=1.0, octaves=5, seed=0, gain=.5):
    """Layered noise, about -1..1: broad shapes with finer ones on top."""
    out, amp, tot = 0, 1.0, 0
    size = np.asarray(size, float)
    for i in range(octaves):
        out = out + amp * noise(P, size / 2 ** i, seed + i * 17)
        tot += amp
        amp *= gain
    return out / tot * 1.6


def ridged(P, size=1.0, octaves=4, seed=0):
    """0..1 with sharp crests: bark, rock, folds, veins."""
    out, amp, tot = 0, 1.0, 0
    size = np.asarray(size, float)
    for i in range(octaves):
        out = out + amp * (1 - np.abs(noise(P, size / 2 ** i, seed + i * 31))) ** 3
        tot += amp
        amp *= .5
    return out / tot


def cells(P, size=1.0, seed=0, jitter=.9):
    """Cells `size` across. Returns (edge, middle, id): edge is 0 on a border and grows inward,
    middle is 0 at a cell's centre, id is a random 0..1 for each cell.
    Cracks: ramp(edge,.06,0). Scales or pebbles: 1-middle. A colour for each cell: id."""
    Q = np.asarray(P, float) / np.asarray(size, float)
    I = np.floor(Q).astype(np.int64)
    n = len(Q)
    d1, d2, ident = np.full(n, 9.0), np.full(n, 9.0), np.zeros(n)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                J = I + (dx, dy, dz)
                h = _hash(J[:, 0], J[:, 1], J[:, 2], seed)
                o = np.stack([(h & 1023) / 1023, ((h >> 10) & 1023) / 1023, ((h >> 20) & 1023) / 1023], 1)
                d = np.sqrt((((J + .5 + (o - .5) * jitter) - Q) ** 2).sum(1))
                near = d < d1
                d2 = np.where(near, d1, np.minimum(d2, d))
                ident = np.where(near, (_hash(J[:, 0], J[:, 1], J[:, 2], seed + 99) & 65535) / 65535, ident)
                d1 = np.where(near, d, d1)
    return d2 - d1, d1, ident


# ---------------------------------------------------------------- curves and outlines
def spline(pts, n=8, closed=False, extra=None):
    """A smooth line through every point. Write a point twice to keep a hard corner there."""
    pts = [np.asarray(p, float) for p in pts]
    runs, cur = [], [0]
    for i in range(1, len(pts)):
        if np.allclose(pts[i], pts[i - 1]):
            runs.append(cur)
            cur = [i]
        else:
            cur.append(i)
    runs.append(cur)
    X = np.array(pts)
    E = None if extra is None else np.asarray(extra, float).reshape(len(pts), -1)
    if closed and len(runs) == 1:
        idx = runs[0] + runs[0][:1]
        runs = [idx]
    elif closed:
        runs[-1] = runs[-1] + runs[0]
        runs = runs[1:]
    out, oute = [], []
    for run in runs:
        Y = X[run]
        Z = None if E is None else E[run]
        m = len(Y)
        if m == 1:
            continue
        loop = closed and len(runs) == 1
        for i in range(m - 1):
            p1, p2 = Y[i], Y[i + 1]
            p0 = Y[i - 1] if i else (Y[-2] if loop else 2 * p1 - p2)
            p3 = Y[i + 2] if i + 2 < m else (Y[1] if loop else 2 * p2 - p1)
            t = [max(np.linalg.norm(q - p), 1e-9) ** .5 for p, q in ((p0, p1), (p1, p2), (p2, p3))]
            m1 = (p1 - p0) / t[0] - (p2 - p0) / (t[0] + t[1]) + (p2 - p1) / t[1]
            m2 = (p2 - p1) / t[1] - (p3 - p1) / (t[1] + t[2]) + (p3 - p2) / t[2]
            m1, m2 = m1 * t[1], m2 * t[1]
            u = np.linspace(0, 1, n, endpoint=False)[:, None]
            out.append((2 * u ** 3 - 3 * u ** 2 + 1) * p1 + (u ** 3 - 2 * u ** 2 + u) * m1
                       + (-2 * u ** 3 + 3 * u ** 2) * p2 + (u ** 3 - u ** 2) * m2)
            if Z is not None:
                s = u * u * (3 - 2 * u) * .35 + u * .65
                oute.append(Z[i] + (Z[i + 1] - Z[i]) * s)
        if not closed:
            out.append(Y[-1:])
            if Z is not None:
                oute.append(Z[-1:])
    C = np.concatenate(out)
    return C if E is None else (C, np.concatenate(oute))


def svg(path, n=10):
    """The points of an SVG path string, as a list of outlines, with Y turned to point up."""
    import re
    tok = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?", path)
    i, cur, start, outs, pts, cmd, last = 0, np.zeros(2), np.zeros(2), [], [], None, None
    need = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)
    while i < len(tok):
        if tok[i].isalpha():
            cmd = tok[i]
            i += 1
        k = need[cmd.upper()]
        a = [float(x) for x in tok[i:i + k]]
        i += k
        rel = cur if cmd.islower() else np.zeros(2)
        C = cmd.upper()
        if C == "M":
            if len(pts) > 2:
                outs.append(pts)
            cur = rel + a
            start, pts, cmd = cur, [cur], "l" if cmd == "m" else "L"
        elif C in "LHV":
            cur = (rel + a if C == "L" else np.array([rel[0] + a[0], cur[1]]) if C == "H"
                   else np.array([cur[0], rel[1] + a[0]]))
            pts.append(cur)
        elif C in "CSQT":
            q = [rel + a[j:j + 2] for j in range(0, k, 2)]
            refl = 2 * cur - last if last is not None else cur
            if C == "S":
                q = [refl] + q
            if C == "T":
                q = [refl] + q
            if C in "QT":
                last = q[0]
                q = [cur + 2 / 3 * (q[0] - cur), q[1] + 2 / 3 * (q[0] - q[1]), q[1]]
            else:
                last = q[1]
            for u in np.linspace(0, 1, n + 1)[1:]:
                pts.append((1 - u) ** 3 * cur + 3 * u * (1 - u) ** 2 * q[0] + 3 * u * u * (1 - u) * q[1] + u ** 3 * q[2])
            cur = q[2]
        elif C == "A":
            rx, ry, phi, big, sweep = abs(a[0]), abs(a[1]), math.radians(a[2]), a[3], a[4]
            end = rel + a[5:7]
            R = np.array([[math.cos(phi), math.sin(phi)], [-math.sin(phi), math.cos(phi)]])
            p = R @ ((cur - end) / 2)
            g = max(1, (p[0] / rx) ** 2 + (p[1] / ry) ** 2) ** .5
            rx, ry = rx * g, ry * g
            v = max(0, (rx * ry) ** 2 - (rx * p[1]) ** 2 - (ry * p[0]) ** 2) / max((rx * p[1]) ** 2 + (ry * p[0]) ** 2, 1e-12)
            cc = v ** .5 * (1 if big != sweep else -1) * np.array([rx * p[1] / ry, -ry * p[0] / rx])
            t0 = math.atan2((p[1] - cc[1]) / ry, (p[0] - cc[0]) / rx)
            t1 = math.atan2((-p[1] - cc[1]) / ry, (-p[0] - cc[0]) / rx)
            dt = (t1 - t0) % (2 * math.pi) - (0 if sweep else 2 * math.pi)
            for u in np.linspace(0, 1, n * 2 + 1)[1:]:
                pts.append(R.T @ (cc + [rx * math.cos(t0 + dt * u), ry * math.sin(t0 + dt * u)]) + (cur + end) / 2)
            cur = end
        else:
            cur = start
        if C not in "CSQT":
            last = None
    if len(pts) > 2:
        outs.append(pts)
    return [np.array(o) * (1, -1) for o in outs]


def outline(shape, smooth=True, n=8):
    """Points, or an SVG path string, as one dense closed outline."""
    if isinstance(shape, str):
        return svg(shape)[0]
    shape = np.asarray(shape, float)[:, :2]
    if not smooth or len(shape) > 120:
        return shape
    return spline(shape, n=n, closed=True)


def turn(deg):
    """Rotation matrix from degrees about X, then Y, then Z."""
    if deg is None:
        return np.eye(3)
    if np.ndim(deg) == 2:
        return np.asarray(deg, float)[:3, :3]
    x, y, z = np.radians(np.asarray(deg, float))
    cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


PLANES = {  # columns: the outline's right, the outline's up, the thickness direction
    "front": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float),   # x, z; thickness runs along y
    "side": np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float),     # y, z; thickness runs along x
    "top": np.eye(3),                                               # x, y; thickness runs along z
}


def _outline_field(poly, pad, res=320):
    """Signed distance to a closed outline on a grid, and a function that reads it."""
    poly = np.asarray(poly, float)
    lo, hi = poly.min(0) - pad, poly.max(0) + pad
    step = (hi - lo).max() / res
    nx, ny = (np.ceil((hi - lo) / step).astype(int) + 2)
    gx, gy = np.meshgrid(lo[0] + np.arange(nx) * step, lo[1] + np.arange(ny) * step, indexing="ij")
    Q = np.stack([gx.ravel(), gy.ravel()], 1)
    A, B = poly, np.roll(poly, -1, 0)
    best, inside = np.full(len(Q), 1e18), np.zeros(len(Q), bool)
    for a, b in zip(A, B):
        e = b - a
        w = Q - a
        t = np.clip((w @ e) / max(e @ e, 1e-18), 0, 1)
        best = np.minimum(best, ((w - t[:, None] * e) ** 2).sum(1))
        if a[1] != b[1]:
            hit = (a[1] > Q[:, 1]) != (b[1] > Q[:, 1])
            inside ^= hit & (Q[:, 0] < e[0] * (Q[:, 1] - a[1]) / e[1] + a[0])
    D = np.sqrt(best)
    D = np.where(inside, -D, D).reshape(nx, ny)

    def read(u, v):
        x = np.clip((u - lo[0]) / step, 0, nx - 1.001)
        y = np.clip((v - lo[1]) / step, 0, ny - 1.001)
        i, j = x.astype(int), y.astype(int)
        fx, fy = x - i, y - j
        fx, fy = fx * fx * (3 - 2 * fx) * .5 + fx * .5, fy * fy * (3 - 2 * fy) * .5 + fy * .5
        return ((D[i, j] * (1 - fx) + D[i + 1, j] * fx) * (1 - fy)
                + (D[i, j + 1] * (1 - fx) + D[i + 1, j + 1] * fx) * fy)
    return read, -D.min(), poly.min(0), poly.max(0)


# ---------------------------------------------------------------- strokes
class _Stroke:
    __slots__ = ("parts", "k", "op", "color", "rough", "metal", "glow", "bones", "tag", "joint", "along", "flip", "quiet", "late")

    def box(self):
        return np.min([p[0] for p in self.parts], 0), np.max([p[1] for p in self.parts], 0)


def _swap(name):
    for a, b in ((".L", ".R"), ("_L", "_R"), ("_l", "_r"), ("Left", "Right"), ("left", "right")):
        if a in name:
            return name.replace(a, b)
        if b in name:
            return name.replace(b, a)
    return name


def _seg(a, b, ra, rb, side, up, clay, taper):
    """Distance to one piece of a limb. ra and rb are radii, or (across, along-up) pairs.
    No piece gets thinner than the grid can hold, so a tip ends cleanly instead of breaking into beads."""
    ab = b - a
    L2 = max(ab @ ab, 1e-18)
    T = ab / math.sqrt(L2)
    flat = abs(ra[0] - ra[1]) + abs(rb[0] - rb[1]) > 1e-6

    ma, mb = max(ra), max(rb)

    def f(P):
        w = P - a
        if taper and max(ma, mb) < clay.thin:       # past the point where a tapering end is too thin to hold
            return np.full(len(P), BIG), np.zeros(len(P))
        lo = (clay.thin - ma) / (mb - ma) if taper and ma < clay.thin < mb else 0.
        hi = (ma - clay.thin) / (ma - mb) if taper and mb < clay.thin < ma else 1.
        t = np.clip((w @ ab) / L2, lo, hi)
        d = w - t[:, None] * ab
        if not flat:
            return np.sqrt((d * d).sum(1)) - np.maximum(ra[0] + (rb[0] - ra[0]) * t, clay.thin), t
        rw = np.maximum(ra[0] + (rb[0] - ra[0]) * t, clay.thin)
        rh = np.maximum(ra[1] + (rb[1] - ra[1]) * t, clay.thin)
        m = np.minimum(rw, rh)
        x, y, z = d @ side, d @ up, d @ T
        k0 = np.sqrt((x / rw) ** 2 + (y / rh) ** 2 + (z / m) ** 2)
        k1 = np.sqrt((x / rw ** 2) ** 2 + (y / rh ** 2) ** 2 + (z / m ** 2) ** 2)
        return np.where(k0 < 1e-3, -m, k0 * (k0 - 1) / np.maximum(k1, 1e-9)), t
    return f


class Clay:
    def __init__(self, blend=.03):
        self.blend = blend
        self.strokes = []
        self.bones = {}     # name: (head, tail, parent)
        self.thin = 1e-5

    # ---- placing
    def _add(self, parts, blend=None, cut=False, color=None, rough=None, metal=None, glow=None,
             bone=None, bones=None, tag=None, mirror=False, joint=None, along=None):
        s = _Stroke()
        s.parts, s.k, s.op = parts, max(self.blend if blend is None else blend, 1e-5), "cut" if cut else "add"
        s.color, s.rough, s.metal, s.glow = (color if callable(color) else rgb(color)), rough, metal, glow
        s.bones = bones or ([bone] if bone else None)
        s.tag, s.joint, s.along, s.flip, s.quiet, s.late = tag, joint, along, False, False, False
        self.strokes.append(s)
        if mirror:
            m = _Stroke()
            F = np.array([-1., 1, 1])
            m.parts = [(np.array([-hi[0], lo[1], lo[2]]), np.array([-lo[0], hi[1], hi[2]]),
                        (lambda f: lambda P: f(P * F))(f)) for lo, hi, f in parts]
            for a in ("k", "op", "color", "rough", "metal", "glow", "tag", "joint", "along"):
                setattr(m, a, getattr(s, a))
            m.bones = [_swap(b) for b in s.bones] if s.bones else None
            m.flip, m.quiet, m.late = True, False, False
            self.strokes.append(m)
        return self

    def bone(self, name, head, tail, parent=None, mirror=False):
        """A bone for strokes and parts to follow."""
        self.bones[name] = (np.asarray(head, float), np.asarray(tail, float), parent)
        if mirror:
            F = (-1, 1, 1)
            self.bones[_swap(name)] = (np.multiply(head, F), np.multiply(tail, F), _swap(parent) if parent else None)
        return name

    def ball(self, at, r, turned=None, **kw):
        """A ball, or an egg when r is (x,y,z)."""
        at, R = np.asarray(at, float), turn(turned)
        r = np.broadcast_to(np.asarray(r, float), 3).astype(float)
        ext = np.sqrt(((R * r) ** 2).sum(1))

        def f(P):
            q = (P - at) @ R
            k0 = np.sqrt(((q / r) ** 2).sum(1))
            k1 = np.sqrt(((q / r ** 2) ** 2).sum(1))
            return np.where(k0 < 1e-3, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-9)), None
        return self._add([(at - ext, at + ext, f)], **kw)

    def limb(self, path, r, up=None, smooth=True, steps=6, bones=None, parent=None, **kw):
        """A shape along a line: limb, neck, torso, tail, root, horn, finger, fold.
        r is one radius, one for each point, or an (across, up) pair for each point; 0 makes a tip.
        `up` says which way the second number of a pair points (default: up, or forward on an upright limb).
        bones=[...] makes one bone for each span of the path and weights the skin along them."""
        P = np.asarray(path, float)
        rr = list(r) if hasattr(r, "__len__") else [r] * len(P)
        if len(rr) != len(P):
            q = np.linspace(0, len(rr) - 1, len(P))
            arr = np.array([np.broadcast_to(np.asarray(x, float), 2) for x in rr])
            rr = [np.array([np.interp(v, range(len(arr)), arr[:, j]) for j in (0, 1)]) for v in q]
        Rr = np.array([np.broadcast_to(np.asarray(x, float), 2) for x in rr])
        knots = np.arange(len(P), dtype=float)[:, None]
        if smooth and len(P) > 2:
            C, E = spline(P, steps, extra=np.hstack([Rr, knots]))
            Rs, K = E[:, :2], E[:, 2]
        else:
            C, Rs, K = P, Rr, knots[:, 0]
        if up is None:
            d = np.abs(C[-1] - C[0])
            up = (0, -1, 0) if d[2] > max(d[0], d[1]) else (0, 0, 1)
        up = np.asarray(up, float)
        parts, side = [], None
        for i in range(len(C) - 1):
            a, b = C[i], C[i + 1]
            T = b - a
            if T @ T < 1e-16:
                continue
            s = np.cross(T, up)
            if np.linalg.norm(s) > 1e-3 * np.linalg.norm(T):
                side = s / np.linalg.norm(s)
            elif side is None:
                s = np.cross(T, up[[1, 2, 0]])
                side = s / np.linalg.norm(s)
            v = np.cross(side, T)
            v /= np.linalg.norm(v)
            m = max(Rs[i].max(), Rs[i + 1].max())
            seg = _seg(a, b, Rs[i], Rs[i + 1], side, v, self, Rs.min() < 1e-6)
            parts.append((np.minimum(a, b) - m, np.maximum(a, b) + m,
                          (lambda seg, k0, k1: lambda Q: (lambda d, t: (d, k0 + (k1 - k0) * t))(*seg(Q)))(seg, K[i], K[i + 1])))
        if bones:
            mir = kw.get("mirror", False)
            names = list(bones)
            idx = np.linspace(0, len(P) - 1, len(names) + 1)
            at = [np.array([np.interp(t, range(len(P)), P[:, j]) for j in range(3)]) for t in idx]
            for j, b in enumerate(names):
                self.bone(b, at[j], at[j + 1], parent if j == 0 else names[j - 1], mirror=mir)
            kw["along"] = idx
        kw.setdefault("joint", float(np.median(Rs)) * 1.0)
        return self._add(parts, bones=list(bones) if bones else None, **kw)

    def slab(self, shape, thick, plane="front", at=(0, 0, 0), turned=None, edge=None, puff=False, smooth=True, **kw):
        """An outline given thickness. plane: "front" draws in x,z; "side" in y,z; "top" in x,y.
        edge rounds the rim. puff=True swells it from the rim like a cushion, so what you drew is
        exactly its silhouette and its thickest point is `thick`. A number for puff is how far in
        from the rim the swelling stops. thick may be a function of the outline's own two axes."""
        poly = outline(shape, smooth)
        M = turn(turned) @ (PLANES[plane] if isinstance(plane, str) else np.asarray(plane, float))
        at = np.asarray(at, float)
        tmax = float(np.max(thick(*poly.T))) * 1.6 if callable(thick) else float(thick)
        read, deep, lo2, hi2 = _outline_field(poly, pad=max(self.blend * 2, tmax * .3) + (poly.max() - poly.min()) * .05)
        R = deep if puff is True else float(puff or 0)
        edge = min(thick * .45 if not callable(thick) else 1e9, deep * .5) if edge is None else edge

        def f(P):
            q = (P - at) @ M
            d2 = read(q[:, 0], q[:, 1])
            # outside the table's reach, keep growing
            over = np.sqrt((np.maximum(np.maximum(lo2 - q[:, :2], q[:, :2] - hi2), 0) ** 2).sum(1))
            d2 = np.where(over > 0, np.maximum(d2, over), d2)
            H = (np.maximum(thick(q[:, 0], q[:, 1]), 1e-4) if callable(thick) else thick) / 2
            w = np.abs(q[:, 2])
            if puff:
                e = np.maximum(1 + d2 / R, 0)
                F = (w / H) ** 2 + e ** 2 - 1
                g = 2 * np.sqrt((w / H ** 2) ** 2 + (e / R) ** 2)
                return np.where(g * R < .05, -np.minimum(H, R), F / np.maximum(g, 1e-6)), None
            a, b = d2 + edge, w - H + edge
            return np.minimum(np.maximum(a, b), 0) + np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2) - edge, None
        cs = np.array([[x, y, z] for x in (lo2[0], hi2[0]) for y in (lo2[1], hi2[1]) for z in (-tmax / 2, tmax / 2)]) @ M.T + at
        return self._add([(cs.min(0), cs.max(0), f)], **kw)

    def body(self, front, side, square=2.0, at=(0, 0, 0), turned=None, smooth=True, edge=None, **kw):
        """A solid that is exactly `front` (x,z) seen from the front and exactly `side` (y,z) from the side.
        At each height its section is an oval of those two widths; square=3..6 makes it boxier.
        edge rounds the rim of a flat top or bottom, in metres."""
        F, S = outline(front, smooth, 40), outline(side, smooth, 40)
        z0, z1 = max(F[:, 1].min(), S[:, 1].min()), min(F[:, 1].max(), S[:, 1].max())
        zs = np.linspace(z0, z1, 240)

        def spans(poly):
            A, B = poly, np.roll(poly, -1, 0)
            lo, hi = np.full(len(zs), np.inf), np.full(len(zs), -np.inf)
            for a, b in zip(A, B):
                if a[1] == b[1]:
                    continue
                m = (zs >= min(a[1], b[1])) & (zs <= max(a[1], b[1]))
                x = a[0] + (b[0] - a[0]) * (zs[m] - a[1]) / (b[1] - a[1])
                lo[m], hi[m] = np.minimum(lo[m], x), np.maximum(hi[m], x)
            bad = ~np.isfinite(lo)
            if bad.any():
                good = np.flatnonzero(~bad)
                near = good[np.argmin(np.abs(np.flatnonzero(bad)[:, None] - good[None]), 1)]
                lo[bad], hi[bad] = lo[near], hi[near]
            return (lo + hi) / 2, np.maximum((hi - lo) / 2, (z1 - z0) * 2e-3)
        cx, wx = spans(F)
        cy, wy = spans(S)
        M, at = turn(turned), np.asarray(at, float)
        n = float(square)
        cap = (z1 - z0) / 239
        slope = [np.gradient(w, zs) for w in (wx, wy, cx, cy)]      # how fast the section changes with height

        def f(P):
            q = (P - at) @ M
            z = np.clip(q[:, 2], z0, z1)
            a, b = np.interp(z, zs, wx), np.interp(z, zs, wy)
            u, v = q[:, 0] - np.interp(z, zs, cx), q[:, 1] - np.interp(z, zs, cy)
            x, y = np.abs(u) / a, np.abs(v) / b
            s = np.maximum(x ** n + y ** n, 1e-12)
            rad = s ** (1 / n)
            da, db, dx, dy = (np.interp(z, zs, w) for w in slope)
            gz = x ** (n - 1) * (np.sign(u) * dx + x * da) / a + y ** (n - 1) * (np.sign(v) * dy + y * db) / b
            flat = (x ** (n - 1) / a) ** 2 + (y ** (n - 1) / b) ** 2
            g = np.sqrt(flat + np.minimum(gz ** 2, flat * 5)) * s ** (1 / n - 1)     # capped: beside a flat top the slope runs away
            d = np.where(rad < .05, -np.minimum(a, b), (rad - 1) / np.maximum(g, 1e-6))
            dz = np.maximum(z0 - q[:, 2], q[:, 2] - z1)
            e = edge if edge is not None else cap
            u, v = np.maximum(d + e, 0), np.maximum(dz + e, 0)
            return np.minimum(np.maximum(d + e, dz + e), 0) + np.sqrt(u * u + v * v) - e, None
        lo = np.array([(cx - wx).min(), (cy - wy).min(), z0])
        hi = np.array([(cx + wx).max(), (cy + wy).max(), z1])
        cs = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ M.T + at
        return self._add([(cs.min(0), cs.max(0), f)], **kw)

    def box(self, at, size, edge=.01, turned=None, **kw):
        at, R, h = np.asarray(at, float), turn(turned), np.asarray(size, float) / 2
        edge = min(edge, h.min() * .99)
        ext = np.abs(R) @ h

        def f(P):
            q = np.abs((P - at) @ R) - h + edge
            return np.minimum(q.max(1), 0) + np.sqrt((np.maximum(q, 0) ** 2).sum(1)) - edge, None
        return self._add([(at - ext, at + ext, f)], **kw)

    def ring(self, at, big, r, axis=(0, 0, 1), **kw):
        at, ax = np.asarray(at, float), np.asarray(axis, float)
        ax = ax / np.linalg.norm(ax)

        def f(P):
            w = P - at
            z = w @ ax
            rr = np.sqrt(np.maximum((w * w).sum(1) - z * z, 0))
            return np.sqrt((rr - big) ** 2 + z * z) - r, None
        return self._add([(at - big - r, at + big + r, f)], **kw)

    def socket(self, at, r, look=(0, -1, 0), collar=.34, inside="#2a1418", mirror=False, **kw):
        """Where an eye, a lens or a lamp sits: a bed carved to fit a ball of radius r, and a collar of flesh raised round it, so that
        it lies in the head and not on it. Give eye() the same at, r and look. collar is the flesh's thickness as a part of r."""
        d = np.asarray(look, float) / np.linalg.norm(look)
        at = np.asarray(at, float)
        kw.setdefault("blend", r * .55)
        self.ring(at + d * r * .16, r * (1.10 + collar * .4), r * collar, axis=d, mirror=mirror, **kw)
        return self.ball(at, r * 1.05, cut=True, blend=r * .12, mirror=mirror, color=inside)

    def groove(self, path, width, depth=None, lip=0., tip=.5, smooth=True, mirror=False, **kw):
        """A line pressed into what is made so far: a mouth, a seam, a gill, a wrinkle, the edge of a nail or a panel. Give a rough path:
        it is first drawn onto the surface, so it can't wander under or off it, and it thins to nothing at both ends. width may be a
        list along the path. lip raises soft flesh beside it, as a part of width. tip is how much of the line the thinning takes,
        0 for blunt ends. Call it after the forms it runs across."""
        C = np.asarray(path, float)
        if smooth and len(C) > 2:
            C = spline(C, 10)
        else:
            C = np.concatenate([np.linspace(a, b, 10, endpoint=False) for a, b in zip(C[:-1], C[1:])] + [C[-1:]])
        w = np.max(width)
        pad = np.ptp(C, 0).max() * .3 + w * 4

        def down(C, times):
            for _ in range(times):
                C = C - self._slope(C, w * .25, pad, late=False) * self.at(C, pad, late=False)[:, None]
            return C
        C = down(C, 14)
        for _ in range(60):             # where the line still cuts through the form, let it slide round the outside
            mid = (C[1:] + C[:-1]) / 2
            far = np.abs(self.at(mid, pad, late=False)) > w * .3
            if not far.any():
                break
            long = np.linalg.norm(np.diff(C, axis=0), axis=1) > w
            m = np.flatnonzero(far & long) if len(C) < 600 else np.zeros(0, int)
            C = np.insert(C, m + 1, mid[m], 0)
            loose = np.zeros(len(C))
            loose[1:-1] = .5
            C = C + loose[:, None] * ((np.roll(C, 1, 0) + np.roll(C, -1, 0)) / 2 - C)
            C = down(C, 3)
        N = self._slope(C, w * .25, pad, late=False)
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        u /= max(u[-1], 1e-9)
        W = np.interp(u, np.linspace(0, 1, np.size(width)), np.ravel(width)) / 2
        if tip:
            W = W * np.sqrt(np.clip(np.minimum(u, 1 - u) / (tip / 2), 0, 1))
        deep = W * 2 * (.7 if depth is None else depth / w)
        W = np.maximum(W, 1e-6)
        if lip:
            r, up = W * (1 + 2 * lip), W * lip * 1.2
            self.limb(C - N * (r - up)[:, None], list(r), smooth=False, mirror=mirror, blend=w * 1.2)
            for x in self.strokes[-2 if mirror else -1:]:
                x.quiet = True          # it takes the colour and the bones of the flesh it lifts
        kw.setdefault("blend", w * .35)
        kw.setdefault("color", "#2a1418")
        self.limb(C + N * (W - deep)[:, None], list(W), smooth=False, cut=True, mirror=mirror, **kw)
        for x in self.strokes[-2 if mirror else -1:]:
            x.late = w                  # pressed in after the skin is made, where the skin is split finer for it
        return self

    def field(self, fn, lo, hi, **kw):
        """Your own shape: fn(points) -> distance, negative inside, within the box lo..hi."""
        return self._add([(np.asarray(lo, float), np.asarray(hi, float), lambda P: (fn(P), None))], **kw)

    def mesh(self, ob, sheet=None, **kw):
        """An existing mesh as a stroke, however broken: holes are closed, inner walls dropped, and its own colours, roughness
        and metal come along. Melt new strokes into it, cut it, chisel it, paint it. sheet: the thickness in metres that
        open sheets in it are given."""
        from . import mend
        f, lo, hi, look = mend.solid_field(ob, sheet)
        for k in ("color", "rough", "metal"):
            kw.setdefault(k, look[k])
        return self._add([(lo, hi, f)], **kw)

    def over(self, base, thick, most=None, **kw):
        """A layer that lies on another clay: snow, moss, icing, a saddle, armour, a tight garment, a cap of hair.
        thick(P) -> metres at each place, 0 or less where the layer stops. It grows out of the form itself, so there is
        never a gap or a poke-through, and a steep fall in thick makes a rounded lip. most: the thickest it gets."""
        lo, hi = base.bounds()
        if most is None:
            Q = lo + np.random.default_rng(0).random((4000, 3)) * (hi - lo)
            most = float(np.max(thick(Q)))
        return self._add([(lo - most, hi + most, lambda P: (base.at(P, pad=most * 1.5 + base.blend) - np.maximum(thick(P), -most), None))], **kw)

    # ---- reading the field
    @staticmethod
    def _join(D, d, s):
        k = s.k
        if s.op == "cut":
            h = np.maximum(k - np.abs(D + d), 0) / k
            return np.maximum(D, -d) + h * h * k * .25
        h = np.maximum(k - np.abs(D - d), 0) / k
        return np.minimum(D, d) - h * h * k * .25

    def _stroke_at(self, s, P, pad):
        """Distance and place along one stroke, at points; BIG where the stroke is out of reach."""
        d, t = np.full(len(P), BIG), np.zeros(len(P))
        a, b = s.box()
        own = np.flatnonzero(((P > a - pad) & (P < b + pad)).all(1))
        if not len(own):
            return d, t
        Q = P[own]
        for lo, hi, f in s.parts:
            m = slice(None) if len(s.parts) == 1 else np.flatnonzero(((Q > lo - pad) & (Q < hi + pad)).all(1))
            q = Q[m]
            if len(q):
                a, b = f(q)
                k = own[m]
                near = a < d[k]
                d[k] = np.where(near, a, d[k])
                if b is not None:
                    t[k] = np.where(near, b, t[k])
        return d, t

    def at(self, P, pad=None, late=True):
        """The distance from each point to the finished surface, negative inside."""
        P = np.asarray(P, float)
        D = np.full(len(P), BIG)
        for s in self.strokes:
            if s.late and not late:
                continue
            d, _ = self._stroke_at(s, P, s.k * 1.5 + (pad or 0))
            m = d < BIG / 2
            D[m] = self._join(D[m], d[m], s)
        return D

    def bounds(self):
        b = [s.box() for s in self.strokes if s.op == "add"]
        return np.min([x[0] for x in b], 0), np.max([x[1] for x in b], 0)

    def _grid(self, h):
        lo, hi = self.bounds()
        pad = 3 * h + self.blend * .3
        lo = lo - pad
        n = np.ceil((hi + pad - lo) / h).astype(int) + 1
        G = np.full(n, BIG, np.float32)
        ax = [lo[i] + np.arange(n[i]) * h for i in range(3)]
        for s in self.strokes:
            if s.late:
                continue
            reach = s.k + 3 * h
            a, b = s.box()
            i0 = np.clip(np.floor((a - reach - lo) / h).astype(int), 0, n - 1)
            i1 = np.clip(np.ceil((b + reach - lo) / h).astype(int) + 1, 1, n)
            if (i1 <= i0).any():
                continue
            B = np.full(i1 - i0, BIG, np.float32)
            for plo, phi, f in s.parts:
                j0 = np.clip(np.floor((plo - reach - lo) / h).astype(int), i0, i1 - 1)
                j1 = np.clip(np.ceil((phi + reach - lo) / h).astype(int) + 1, j0 + 1, i1)
                slabs = max(1, int(np.prod(j1 - j0) // 3_000_000))
                for xs in np.array_split(np.arange(j0[0], j1[0]), min(slabs, j1[0] - j0[0])):
                    X, Y, Z = np.meshgrid(ax[0][xs], ax[1][j0[1]:j1[1]], ax[2][j0[2]:j1[2]], indexing="ij")
                    d, _ = f(np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1))
                    v = (slice(xs[0] - i0[0], xs[-1] + 1 - i0[0]), slice(j0[1] - i0[1], j1[1] - i0[1]), slice(j0[2] - i0[2], j1[2] - i0[2]))
                    B[v] = np.minimum(B[v], d.reshape(X.shape))
            v = tuple(slice(i0[i], i1[i]) for i in range(3))
            G[v] = self._join(G[v], B, s)
        return G, lo

    def sculpt(self, detail=220, size=None, settle=2, fine=()):
        """Turn the strokes into a surface. detail = cells along the longest side (100 to sketch, 240 to
        finish, 400 for skin folds); or give size, one cell in metres. fine=[(at, radius), ...] makes the skin three times finer
        there, for a face, a hand, a lock: the form is exact, so crisp detail costs only where people look. Grooves get it by themselves."""
        lo, hi = self.bounds()
        h = size or (hi - lo).max() / detail
        self.thin = h * .8
        G, o = self._grid(h)
        P, F = surface_nets(G, o, h)
        del G
        P = self._settle(P, h, settle, late=False)
        P, F = _crumbs(P, F)
        cell = np.full(len(P), h)
        spots = [(np.asarray(a, float), float(r)) for a, r in fine]
        if spots:
            hit = np.zeros(len(P), bool)
            for a, r in spots:
                hit |= ((P - a) ** 2).sum(1) < r * r
            P, F, cell = _split(P, F, cell, hit)
            m = np.flatnonzero(cell < h * .8)
            P[m] = self._settle(P[m], h / 3, 2, late=False)
        late = [s for s in self.strokes if s.late]
        if late:
            for level in range(2):
                hit = np.zeros(len(P), bool)
                for s in late:
                    d, _ = self._stroke_at(s, P, s.late * 1.5 + 2 * h)
                    hit |= (d < s.late * .8 + cell * .5) & (cell > s.late * .16)
                if not hit.any():
                    break
                P, F, cell = _split(P, F, cell, hit)
                m = np.flatnonzero(cell < h * .8)
                P[m] = self._settle(P[m], h / 3 ** (level + 1), 1, late=False)
            for s in late:                      # press: straight down into the skin as far as the line goes
                d, _ = self._stroke_at(s, P, s.late + h)
                m = np.flatnonzero(d < 0)
                if not len(m):
                    continue
                Q, N = P[m], self._slope(P[m], s.late * .25, s.late * 3, late=False)
                for _ in range(14):
                    d, _ = self._stroke_at(s, Q, s.late * 2)
                    Q = Q + N * np.minimum(d, 0)[:, None]
                P[m] = Q
            m = np.zeros(len(P), bool)
            for s in late:
                d, _ = self._stroke_at(s, P, s.late * 2 + s.k)
                m |= d < s.late + s.k
            m = np.flatnonzero(m)
            P[m] = self._settle(P[m], float(np.median(cell[m])) if len(m) else h, 4, most=.35)
        return Skin(self, P, F, h, cell)

    def _settle(self, P, h, times, late=True, most=1.):
        """Walk every point onto the true surface, not the grid's guess."""
        for _ in range(times):
            D = self.at(P, pad=2 * h, late=late)
            g = self._slope(P, h * .5, 2 * h, late=late)
            g2 = np.maximum((g * g).sum(1), .05)
            step = np.clip(-D / g2, -h * most, h * most)
            step[np.abs(D) > BIG / 2] = 0
            P = P + g * step[:, None]
        return P

    def _slope(self, P, e, pad, late=True):
        g = 0
        for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)):
            v = np.array(v, float)
            g = g + np.minimum(self.at(P + v * e, pad=pad, late=late), 1)[:, None] * v
        return g / (4 * e)


def _split(P, F, cell, hit):
    """Quads near marked points become three times finer, and everything stays quads: a marked corner pulls
    the cuts on its edges toward itself, so neighbours always agree on where an edge is cut."""
    hit = hit.copy()
    while True:             # opposite corners, or three of them, ask for the fourth
        k = hit[F]
        more = (k.sum(1) == 3) | ((k.sum(1) == 2) & (k[:, 0] == k[:, 2]))
        if not more.any():
            break
        hit[F[more].ravel()] = True
    k, n = hit[F], len(P)
    c = k.sum(1)
    if not c.any():
        return P, F, cell
    A, B = F[c > 0], np.roll(F[c > 0], -1, 1)
    E = np.unique(np.concatenate([(A[hit[A]] * n + B[hit[A]]), (B[hit[B]] * n + A[hit[B]])]))      # (marked end, other end)
    new = [P, P[E // n] * 2 / 3 + P[E % n] / 3]
    cut = lambda a, b: n + np.searchsorted(E, a * n + b)         # the point a third of the way from a to b
    top, out = n + len(E), [F[c == 0]]

    def inner(f, u, v):
        nonlocal top
        w = np.stack([(1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v])
        new.append((P[f] * w[None, :, None]).sum(1))
        top += len(f)
        return np.arange(top - len(f), top)
    t = 1 / 3
    f, m = F[c == 1], k[c == 1]
    if len(f):
        f = f[np.arange(len(f))[:, None], (np.argmax(m, 1)[:, None] + np.arange(4)) % 4]
        a, b, d, e = f.T                # a is marked; around go a b d e
        x = inner(f, t, t)
        out += [np.stack(q, 1) for q in ((a, cut(a, b), x, cut(a, e)), (cut(a, b), b, d, x), (cut(a, e), x, d, e))]
    f, m = F[c == 2], k[c == 2]
    if len(f):
        first = np.argmax(m & np.roll(m, -1, 1), 1)
        f = f[np.arange(len(f))[:, None], (first[:, None] + np.arange(4)) % 4]
        a, b, d, e = f.T                # a and b are marked
        x, y = inner(f, t, t), inner(f, 2 * t, t)
        z, w = inner(f, t, 2 * t), inner(f, 2 * t, 2 * t)
        out += [np.stack(q, 1) for q in ((a, cut(a, b), x, cut(a, e)), (cut(a, b), cut(b, a), y, x), (cut(b, a), b, cut(b, d), y),
                                         (cut(a, e), x, z, e), (x, y, w, z), (y, cut(b, d), d, w), (z, w, d, e))]
    f = F[c == 4]
    if len(f):
        a, b, d, e = f.T
        x, y, w, z = inner(f, t, t), inner(f, 2 * t, t), inner(f, 2 * t, 2 * t), inner(f, t, 2 * t)
        out += [np.stack(q, 1) for q in ((a, cut(a, b), x, cut(a, e)), (cut(a, b), cut(b, a), y, x), (cut(b, a), b, cut(b, d), y),
                                         (cut(a, e), x, z, cut(e, a)), (x, y, w, z), (y, cut(b, d), cut(d, b), w),
                                         (cut(e, a), z, cut(e, d), e), (z, w, cut(d, e), cut(e, d)), (w, cut(d, b), d, cut(d, e)))]
    P2, F2 = np.concatenate(new), np.concatenate(out)
    e = np.concatenate([F2[:, [i, (i + 1) % 4]] for i in range(4)])
    l = np.linalg.norm(P2[e[:, 0]] - P2[e[:, 1]], axis=1)
    cell2 = np.bincount(e.ravel(), np.repeat(l, 2), len(P2)) / np.maximum(np.bincount(e.ravel(), minlength=len(P2)), 1)
    return P2, F2, cell2


def surface_nets(G, o, h):
    """Quads around the zero level of a grid."""
    S = G < 0
    c = np.zeros(np.array(G.shape) - 1, np.uint8)
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for i, j, k in corners:
        c += S[i:S.shape[0] - 1 + i, j:S.shape[1] - 1 + j, k:S.shape[2] - 1 + k]
    flat = np.flatnonzero(((c > 0) & (c < 8)).ravel())
    if not len(flat):
        raise ValueError("no surface: the clay is empty or the cells are larger than the shape")
    I = np.stack(np.unravel_index(flat, c.shape), 1)
    V = np.stack([G[I[:, 0] + a, I[:, 1] + b, I[:, 2] + d] for a, b, d in corners], 1).astype(float)
    V = np.clip(V, -2 * h, 2 * h)
    acc, cnt = np.zeros((len(I), 3)), np.zeros(len(I))
    for x in range(8):
        for y in range(x + 1, 8):
            a, b = np.array(corners[x]), np.array(corners[y])
            if np.abs(a - b).sum() != 1:
                continue
            va, vb = V[:, x], V[:, y]
            m = (va < 0) != (vb < 0)
            t = np.where(m, va / np.where(m, va - vb, 1), 0)
            acc += np.where(m[:, None], a + (b - a) * t[:, None], 0)
            cnt += m
    P = o + (I + acc / cnt[:, None]) * h
    faces = []
    st = np.array([c.shape[1] * c.shape[2], c.shape[2], 1])
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        s0 = [slice(1, n - 1) for n in G.shape]
        s1 = list(s0)
        s0[ax], s1[ax] = slice(0, G.shape[ax] - 1), slice(1, G.shape[ax])
        A, B = S[tuple(s0)], S[tuple(s1)]
        E = np.argwhere(A != B)
        out = A[tuple(E.T)]
        off = np.ones(3, int)
        off[ax] = 0
        E = E + off
        base = E @ st
        q = np.stack([base - st[u] - st[v], base - st[v], base, base - st[u]], 1)
        q[~out] = q[~out][:, ::-1]
        faces.append(q)
    F = np.concatenate(faces)
    return P, np.searchsorted(flat, F)


def islands(n, F):
    """A number for each point: which separate piece it belongs to."""
    lab = np.arange(n)
    a, b = np.concatenate([F[:, i] for i in range(F.shape[1])]), np.concatenate([F[:, (i + 1) % F.shape[1]] for i in range(F.shape[1])])
    while True:
        m = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, m)
        np.minimum.at(new, b, m)
        new = new[new]
        if (new == lab).all():
            return lab
        lab = new


def _crumbs(P, F, least=40):
    """Drop specks smaller than any real part."""
    lab = islands(len(P), F)
    keep = np.bincount(lab, minlength=len(P))[lab] >= least
    if keep.all():
        return P, F
    new = np.cumsum(keep) - 1
    return P[keep], new[F[keep[F].all(1)]]


# ---------------------------------------------------------------- the surface, as arrays
class Skin:
    """P points, N normals, C colour, and rough, metal and glow for each point. Edit them freely."""

    def __init__(self, clay, P, F, h, cell=None):
        self.clay, self.P, self.F, self.h = clay, P, F, h
        self.cell = np.full(len(P), h) if cell is None else cell        # how fine the skin is at each point
        self.rest = P.copy()        # where each point sits on the plain clay, before any pushing
        self._edges()
        self.normals()
        self._paint_from_strokes()

    def _edges(self):
        F = self.F
        E = np.concatenate([F[:, [i, (i + 1) % F.shape[1]]] for i in range(F.shape[1])])
        E.sort(1)
        key = np.unique(E[:, 0].astype(np.int64) * len(self.P) + E[:, 1])
        self.E = np.stack([key // len(self.P), key % len(self.P)], 1)
        self.deg = np.maximum(np.bincount(self.E.ravel(), minlength=len(self.P)), 1)

    def normals(self):
        P, F = self.P, self.F
        n = np.cross(P[F[:, 2]] - P[F[:, 0]], P[F[:, 3]] - P[F[:, 1]]) if F.shape[1] == 4 else \
            np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        N = np.zeros_like(P)
        for a in range(3):
            N[:, a] = sum(np.bincount(F[:, i], n[:, a], len(P)) for i in range(F.shape[1]))
        self.N = N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
        return self.N

    def blur(self, x, times=5):
        """Average a value over neighbouring points."""
        x = np.asarray(x, float)
        a, b = self.E.T
        for _ in range(times):
            if x.ndim == 1:
                s = np.bincount(a, x[b], len(x)) + np.bincount(b, x[a], len(x))
                x = .5 * x + .5 * s / self.deg
            else:
                x = np.stack([.5 * x[:, i] + .5 * (np.bincount(a, x[b, i], len(x)) + np.bincount(b, x[a, i], len(x))) / self.deg
                              for i in range(x.shape[1])], 1)
        return x

    # ---- where things are, each 0..1 for every point
    def up(self, lo=.2, hi=.8):
        """Faces the sky: snow, dust, sunlight, wet tops."""
        return ramp(self.N[:, 2], lo, hi)

    def ridges(self, reach=8):
        """Above 0 on ridges and below 0 in creases, mostly -1..1. reach is how broad a fold it feels."""
        d = ((self.P - self.blur(self.P, reach)) * self.N).sum(1)
        return np.clip(d / (np.percentile(np.abs(d), 97) + 1e-12), -1.5, 1.5)

    def shade(self, reach=None):
        """1 deep in corners, 0 in the open."""
        reach = reach or np.ptp(self.P, 0).max() * .08
        occ = 0
        for i, f in enumerate((.12, .3, .6, 1)):
            occ = occ + np.clip(1 - np.minimum(self.clay.at(self.rest + self.N * reach * f, pad=reach * f), reach) / (reach * f), 0, 1) * (.4, .3, .2, .1)[i]
        return np.clip(occ * 1.6, 0, 1)

    def near(self, path, r, soft=.5, smooth=True):
        """1 along a line drawn through space, fading out at r. Draw stripes, scars, seams and gums with it."""
        path = np.atleast_2d(np.asarray(path, float))
        if len(path) > 2 and smooth:
            path = spline(path, 6)
        d = np.full(len(self.P), BIG)
        if len(path) == 1:
            d = np.linalg.norm(self.rest - path[0], axis=1)
        for a, b in zip(path[:-1], path[1:]):
            e = b - a
            w = self.rest - a
            t = np.clip(w @ e / max(e @ e, 1e-18), 0, 1)
            d = np.minimum(d, np.sqrt(((w - t[:, None] * e) ** 2).sum(1)))
        return ramp(d, r, r * (1 - soft))

    def on(self, tag, soft=None):
        """1 on the strokes with this tag."""
        own, oth = np.full(len(self.P), BIG), np.full(len(self.P), BIG)
        for s in self.clay.strokes:
            d, _ = self.clay._stroke_at(s, self.rest, s.k * 2)
            if s.op == "cut":
                if s.tag == tag:
                    own = np.minimum(own, np.abs(d))
                continue
            if s.tag == tag:
                own = np.minimum(own, d)
            else:
                oth = np.minimum(oth, d)
        soft = soft or self.h * 1.5
        return ramp(oth - own, -soft, soft)

    # ---- changing it
    def push(self, amount, along=None):
        """Move each point out along its normal by an amount in metres, or along a direction you give."""
        a = np.broadcast_to(np.asarray(amount, float), len(self.P))[:, None]
        self.P = self.P + a * (self.N if along is None else np.asarray(along, float))
        self.normals()
        return self

    def chisel(self, planes=400, mask=None, keep=.0, tone=.12, edge=.35, uneven=.5, seed=0):
        """Cut the form into flat planes that meet in straight crisp edges, as a chisel or a confident painter would.
        Faces that nearly share a plane are gathered into one, then the skin settles until each gathering is flat.
        uneven tilts and crowds the planes: 0 is a football, 1 is broken rock. tone varies each plane's value;
        edge lightens the ridges. mask limits where; keep=.3 leaves 30% of the softness.
        About 15 grid cells across a plane is plenty: sculpt chiselled things at modest detail, it is crisper and far quicker.
        Returns (a number for each point's plane, 0..1 nearness to a ridge) to paint with."""
        F, n, rnd = self.F, len(self.P), np.random.default_rng(seed)
        P = self.P.copy()

        def faces(X):
            c = X[F].mean(1)
            w = np.cross(X[F[:, 2]] - X[F[:, 0]], X[F[:, 3]] - X[F[:, 1]]) / 2
            a = np.linalg.norm(w, axis=1)
            return c, w / np.maximum(a, 1e-12)[:, None], a
        soft = self.blur(self.N, 5)
        fc, fn, fa = faces(P)
        fn = soft[F].mean(1)
        fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
        span = math.sqrt(fa.sum() / planes)
        # seeds: crowded here, sparse there
        take = rnd.permutation(len(F))[:planes * 12]
        gap = rnd.uniform(1 - .8 * uneven, 1, len(take))
        X = np.c_[fc / span, fn * .9]
        pick, d = [0], np.linalg.norm(X[take] - X[take[0]], axis=1)
        for _ in range(min(planes, len(take)) - 1):
            i = int(np.argmax(d * gap))
            pick.append(i)
            d = np.minimum(d, np.linalg.norm(X[take] - X[take[i]], axis=1))
        cm, cn = fc[take[pick]], fn[take[pick]]
        k = len(cm)
        reach = rnd.uniform(-.45, .45, k) * uneven              # some planes win ground from their neighbours
        m, blocks = min(14, k), np.array_split(np.arange(len(F)), max(1, len(F) // 20000))
        own = np.zeros(len(F), int)
        table = None
        for turn_ in range(7):                                  # every face joins the plane it nearly lies in; every plane settles on its faces
            q = np.c_[cm / span, cn * .9].astype(np.float32)
            if turn_ in (0, 3):                                 # who is near hardly changes, so look it up only twice
                table = [np.argpartition((q * q).sum(1)[None] - 2 * X[part].astype(np.float32) @ q.T, m - 1, 1)[:, :m] for part in blocks]
            for part, near in zip(blocks, table):
                off = np.einsum("imj,imj->im", fc[part][:, None] - cm[near], cn[near]) / span
                bend = ((fn[part][:, None] - cn[near]) ** 2).sum(2)
                d2 = ((X[part].astype(np.float32)[:, None] - q[near]) ** 2).sum(2)
                cost = d2 * .35 + 1.6 * bend + 14 * off ** 2 - reach[near]
                own[part] = np.take_along_axis(near, np.argmin(cost, 1)[:, None], 1)[:, 0]
            w = np.maximum(np.bincount(own, fa, k), 1e-12)
            live = np.bincount(own, minlength=k) > 0
            for j in range(3):
                cm[live, j] = (np.bincount(own, fa * fc[:, j], k) / w)[live]
                cn[live, j] = np.bincount(own, fa * fn[:, j], k)[live]
            cn /= np.maximum(np.linalg.norm(cn, axis=1), 1e-9)[:, None]
        cn = cn + rnd.normal(0, .11 * uneven, (k, 3))
        cn /= np.linalg.norm(cn, axis=1)[:, None]
        aim = cn[own]
        # Points settle until every face looks the way its plane does. They only ever move by averages shared with their
        # neighbours, so the skin cannot tear, and a hollow is treated exactly like a ridge.
        deg = np.maximum(np.bincount(F.ravel(), minlength=n), 1)
        g = (1 - keep) * (np.ones(n) if mask is None else np.clip(mask, 0, 1))

        def share(v):
            return np.stack([np.bincount(F.ravel(), np.repeat(v[:, j], 4), n) for j in range(3)], 1) / deg[:, None]
        order = np.argsort(F.ravel(), kind="stable")             # the faces round each point, as a padded table
        row = F.ravel()[order]
        slot = np.arange(len(row)) - np.r_[0, np.cumsum(np.bincount(row, minlength=n))][row]
        round_ = np.full((n, int(slot.max()) + 1), len(F))
        round_[row, slot] = order // 4

        def settle(Y, steps):
            A = np.r_[aim, np.zeros((1, 3))].astype(np.float32)
            own_pull = np.einsum("ij,ik->ijk", A, A)[round_].sum(1)
            Y, P0, dg = Y.astype(np.float32), P.astype(np.float32), (1 / deg[:, None]).astype(np.float32)
            last, e, cols = Y, np.zeros((len(F) + 1, 3), np.float32), round_.T
            for i in range(steps):
                Z = Y + (Y - last) * np.float32(i / (i + 3) * .9)
                last = Y
                mid = Z[F[:, 0]] + Z[F[:, 1]] + Z[F[:, 2]] + Z[F[:, 3]]
                e[:-1] = aim32 * (np.einsum("ij,ij->i", mid, aim32) * np.float32(.25))[:, None]
                got = e[cols[0]]
                for col in cols[1:]:
                    got += e[col]
                Y = Z + (got - np.einsum("ijk,ik->ij", own_pull, Z)) * dg + (P0 - Z) * np.float32(.002)
            return Y.astype(float)
        aim32 = aim.astype(np.float32)
        lift = np.clip(((cm[own] - fc) * aim).sum(1) / np.maximum((fn * aim).sum(1), .4), -span * .3, span * .3)
        Y = settle(P + share(fn * lift[:, None]), 16)
        # Now draw each border where its two planes truly cross: over a ridge the lower plane wins, in a hollow the higher.
        ea, eb = self.E.T
        tag = np.zeros(n, int)
        tag[F.ravel()] = np.repeat(own, 4)
        touch = np.zeros((k, k), bool)
        touch[tag[ea], tag[eb]] = touch[tag[eb], tag[ea]] = True
        most = int(touch.sum(1).max())
        ring = np.full((k, most), -1)
        for c in range(k):
            t = np.flatnonzero(touch[c])
            ring[c, :len(t)] = t
        for _ in range(2):
            w = np.maximum(np.bincount(own, fa, k), 1e-12)
            yc = Y[F].mean(1)
            cm = np.stack([np.bincount(own, fa * yc[:, j], k) / w for j in range(3)], 1)
            D = cm[None] - cm[:, None]                          # D[a, b] = from a to b
            ridge = (np.einsum("abj,aj->ab", D, cn) - np.einsum("abj,bj->ab", D, cn)) < 0
            tag[F.ravel()] = np.repeat(own, 4)                  # only faces within reach of a border can change hands
            rim = np.zeros(n)
            rim[ea[tag[ea] != tag[eb]]] = 1
            rim = self.blur(rim, int(np.clip(.25 * span / self.h, 4, 30)) * 2)
            edgy = np.flatnonzero(rim[F].max(1) > 1e-4)
            for part in np.array_split(edgy, max(1, len(edgy) // 8000)):
                a = own[part]
                near = np.where(ring[a] < 0, a[:, None], ring[a])
                far = np.linalg.norm(fc[part][:, None] - cm[near], axis=2) / span
                few = np.argsort(far, 1)[:, :7]
                near, far = np.take_along_axis(near, few, 1), np.take_along_axis(far, few, 1)
                f = np.einsum("ij,imj->im", fn[part], cn[near])
                h = np.einsum("imj,imj->im", cm[near] - fc[part][:, None], cn[near]) / np.maximum(f, .25)
                sign = np.where(ridge[near[:, :, None], near[:, None, :]], 1., -1.)
                rival = touch[near[:, :, None], near[:, None, :]] & (near[:, :, None] != near[:, None, :]) & (far[:, None, :] < 1.3)
                worst = np.where(rival, (h[:, :, None] - h[:, None, :]) * sign, -span).max(2)
                cost = np.maximum(worst, -.004 * span) + span * (.05 * far ** 2 + np.clip(.45 - f, 0, 1))
                own[part] = np.take_along_axis(near, np.argmin(cost, 1)[:, None], 1)[:, 0]
            for _ in range(2):                                  # and no stray flakes along it
                tag[F.ravel()] = np.repeat(own, 4)
                votes = np.sort(tag[F], 1)
                same = (votes[:, 1] == votes[:, 2])
                own = np.where(same, votes[:, 1], own)
            aim = cn[own]
            aim32 = aim.astype(np.float32)
            yc = Y[F].mean(1)                                   # start on the new planes, so only the borders are left to settle
            lift = np.clip(((cm[own] - yc) * aim).sum(1) / np.maximum((fn * aim).sum(1), .4), -span * .3, span * .3)
            Y = settle(Y + share(fn * lift[:, None]), int(np.clip(2.2 * span / self.h, 30, 80)))
        for _ in range(4):                                      # iron out any face that folded over
            c, w, _a = faces(Y)
            bad = (w * aim).sum(1) < .55
            if not bad.any():
                break
            m_ = np.zeros(n)
            m_[F[bad].ravel()] = 1
            m_ = np.clip(self.blur(m_, 2) * 2, 0, 1)[:, None]
            Y = Y * (1 - m_) + self.blur(Y, 3) * m_
        self.P = P + (Y - P) * g[:, None]
        self.normals()
        lo, hi = np.full(n, k), np.zeros(n, int)
        np.minimum.at(lo, F.ravel(), np.repeat(own, 4))
        np.maximum.at(hi, F.ravel(), np.repeat(own, 4))
        fold = ramp(1 - (cn[np.minimum(lo, k - 1)] * cn[hi]).sum(1), .01, .12)
        line = np.clip(self.blur((lo != hi) * fold, 1) * 1.3, 0, 1) * g
        if tone:
            val = np.bincount(F.ravel(), np.repeat(rnd.uniform(-tone, tone, k)[own], 4), n) / deg
            self.C = self.C * (1 + val * g)[:, None]
        if edge:
            proud = ramp(((self.P - self.blur(self.P, 3)) * self.N).sum(1) / self.h, .0, .12)      # light catches ridges, not creases
            self.C = mix(self.C, np.clip(self.C * 1.8 + .06, 0, 1), line * edge * proud)
        mine = np.zeros(n, int)
        mine[F.ravel()] = np.repeat(own, 4)
        return mine, line

    def paint(self, color, mask=1.0, rough=None, metal=None, glow=None):
        m = np.clip(np.broadcast_to(np.asarray(mask, float), len(self.P)), 0, 1)
        if color is not None:
            self.C = mix(self.C, rgb(color), m)
        for k, v in (("rough", rough), ("metal", metal), ("glow", glow)):
            if v is not None:
                setattr(self, k, getattr(self, k) * (1 - m) + np.asarray(v, float) * m)
        return self

    def _paint_from_strokes(self):
        n = len(self.P)
        self.C = np.full((n, 3), .4)
        self.rough, self.metal, self.glow = np.full(n, .6), np.zeros(n), np.zeros(n)
        tot, acc = np.zeros(n), np.zeros((n, 6))
        best = np.full(n, BIG)
        rows = []
        for s in self.clay.strokes:
            d, _ = self.clay._stroke_at(s, self.P, s.k * 2)
            rows.append(d)
            if s.op == "add" and not s.quiet:
                best = np.minimum(best, d)
        for s, d in zip(self.clay.strokes, rows):
            col = s.color(self.P, self.N) if callable(s.color) else s.color
            if s.op == "cut" or s.quiet:
                continue
            w = np.maximum(0, 1 - (d - best) / (s.k * .6 + self.h)) ** 2
            v = [np.broadcast_to(np.full(3, .4) if col is None else col, (n, 3))] + [
                np.broadcast_to(np.reshape(x(self.P, self.N) if callable(x) else other if x is None else x, (-1, 1)), (n, 1))
                for x, other in ((s.rough, .6), (s.metal, 0), (s.glow, 0))]
            acc += w[:, None] * np.hstack(v)
            tot += w
        ok = tot > 0
        acc[ok] /= tot[ok][:, None]
        self.C[ok], self.rough[ok], self.metal[ok], self.glow[ok] = acc[ok, :3], acc[ok, 3], acc[ok, 4], acc[ok, 5]
        for s, d in zip(self.clay.strokes, rows):
            if s.op == "cut" and s.color is not None:
                col = s.color(self.P, self.N) if callable(s.color) else s.color
                m = np.clip((s.k * .5 + self.cell * 1.5 - np.abs(d)) / (s.k * .5 + self.cell), 0, 1)
                self.paint(np.asarray(col), m, s.rough, s.metal, s.glow)

    def weights(self):
        """Bone name -> weight for each point, from the same strokes that made the shape."""
        n = len(self.P)
        best, rows = np.full(n, BIG), []
        for s in self.clay.strokes:
            if s.op == "cut" or not s.bones:
                continue
            soft = max(s.k, (s.joint or 0) * .7, self.h * 2)
            d, t = self.clay._stroke_at(s, self.rest, soft + s.k)
            rows.append((s, d, t, soft))
            best = np.minimum(best, d)
        W = {}
        for s, d, t, soft in rows:
            w = np.maximum(0, 1 - (d - best) / soft) ** 2
            if not w.any():
                continue
            if len(s.bones) == 1:
                W[s.bones[0]] = W.get(s.bones[0], 0) + w
                continue
            idx = np.asarray(s.along)
            span = np.diff(idx).min()
            for j, b in enumerate(s.bones):     # hand over smoothly around each joint
                a0 = ramp(t, idx[j] - .22 * span, idx[j] + .22 * span) if j else np.ones(n)
                a1 = ramp(t, idx[j + 1] + .22 * span, idx[j + 1] - .22 * span) if j < len(s.bones) - 1 else np.ones(n)
                W[b] = W.get(b, 0) + w * a0 * a1
        if not W:
            return {}
        tot = sum(W.values())
        lost = tot <= 1e-9
        if lost.any():
            heads = {b: (self.clay.bones[b][0] + self.clay.bones[b][1]) / 2 for b in W if b in self.clay.bones} or {next(iter(W)): np.zeros(3)}
            names = list(heads)
            q = np.argmin([np.linalg.norm(self.rest[lost] - heads[b], axis=1) for b in names], 0)
            for j, b in enumerate(names):
                x = np.zeros(lost.sum())
                x[q == j] = 1
                W[b][lost] = x
            tot = sum(W.values())
        # where two spans of one limb are equally near, the choice between them jumps; even it out along the skin or it creases
        W = {b: self.blur(w / tot, 14) for b, w in W.items()}
        tot = sum(W.values())
        return {b: w / tot for b, w in W.items()}

    def finish(self, name, material=None, facets=None, smooth=True):
        """Make the Blender object. facets=1500 cuts it into about that many flat planes, for a chiselled look."""
        from . import matter, parts
        import bpy
        me = bpy.data.meshes.new(name)
        F = self.F
        me.vertices.add(len(self.P))
        me.vertices.foreach_set("co", self.P.astype(np.float32).ravel())
        me.loops.add(F.size)
        me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
        me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", np.arange(0, F.size, F.shape[1], dtype=np.int32))
        me.update(calc_edges=True)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        C, S = self.C, np.stack([self.rough, self.metal, self.glow], 1)
        W = self.weights() if any(s.bones for s in self.clay.strokes) else {}
        if facets:
            parts.only(ob)
            m = ob.modifiers.new("facets", "DECIMATE")
            m.ratio = min(1, facets / (len(F) * 2))
            m.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier="facets")
            me = ob.data
            V = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", V)
            near = _nearest(self.P, V.reshape(-1, 3))
            C, S = C[near], S[near]
            W = {b: w[near] for b, w in W.items()}
            tri = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", tri)
            tri = tri.reshape(-1, 3)
            for nm, val in (("Col", C), ("Surf", S)):       # one flat colour for each plane
                a = me.color_attributes.new(nm, "FLOAT_COLOR", "CORNER")
                x = np.repeat(val[tri].mean(1), 3, 0)
                a.data.foreach_set("color", np.hstack([x, np.ones((len(x), 1))]).astype(np.float32).ravel())
            smooth = False
        else:
            for nm, val in (("Col", C), ("Surf", S)):
                a = me.color_attributes.new(nm, "FLOAT_COLOR", "POINT")
                a.data.foreach_set("color", np.hstack([val, np.ones((len(val), 1))]).astype(np.float32).ravel())
        me.color_attributes.active_color_index = 0
        me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), bool(smooth)))
        for b, w in W.items():
            g = ob.vertex_groups.new(name=b)
            q = np.round(w * 64).astype(int)
            for lv in np.unique(q[q > 0]):
                g.add(np.flatnonzero(q == lv).tolist(), lv / 64, "REPLACE")
        if self.clay.bones:
            ob["bones"] = json.dumps({b: [list(map(float, h)), list(map(float, t)), p] for b, (h, t, p) in self.clay.bones.items()})
        ob.data.materials.append(material or matter.painted())
        return ob


def _rounder(ob, corner=40):
    import bmesh
    import bpy
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max(ob.dimensions) * 1e-5)
    crease = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    for e in bm.edges:
        e[crease] = float(not e.is_manifold or e.calc_face_angle(0) > math.radians(corner))
    bm.to_mesh(ob.data)
    bm.free()
    s = ob.modifiers.new("rounder", "SUBSURF")
    s.levels = s.render_levels = 2
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.clear()
    ob.data = new


def melt(obs, blend=None, detail=200, name=None, fine=(), keep=False):
    """Make one living skin out of ordinary objects that touch or overlap: balls, tubes, cones, boxes, anything however it was made. Seams and creases
    between them fill in as if they had grown that way, each keeps its own colour, and the bones they follow become smooth weights. Leave out what
    should stay crisp: eyes, claws, buckles. blend is how wide a join fills in, in metres; small parts get less by themselves. detail and fine as in
    Clay.sculpt. It returns the new object. Call melt(..., keep="skin") for the Skin instead, to push, chisel or paint it before .finish(name)."""
    import bpy
    from mathutils import Vector
    obs = [o for o in obs if o and o.type in ("MESH", "CURVE", "SURFACE", "META", "FONT")]
    if not obs:
        raise ValueError("melt() got no objects with a surface")
    whole = [np.array(o.matrix_world @ Vector(c)) for o in obs for c in o.bound_box]
    size = np.ptp(whole, 0).max()
    blend = blend or size * .03
    c = Clay(blend)
    for o in obs:
        dg = bpy.context.evaluated_depsgraph_get()      # what it looks like, not what it is stored as
        m = bpy.data.objects.new(o.name + " solid", bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg))
        m.matrix_world = o.matrix_world.copy()
        bpy.context.scene.collection.objects.link(m)
        if len(m.data.polygons) < 4000:                 # a ball of 24 sides was meant to be round, so only true corners stay
            _rounder(m)
        c.bones.update({b: (np.array(h), np.array(t), p) for b, (h, t, p) in json.loads(o.get("bones", "{}")).items()})
        thick = np.sort(np.array(m.dimensions))[0]
        c.mesh(m, blend=min(blend, max(thick, size / detail) * .45), bone=o.get("bone"), tag=o.name)
        bpy.data.objects.remove(m)
    skin = c.sculpt(detail, fine=fine)
    if keep == "skin":
        return skin
    out = skin.finish(name or obs[0].name)
    if not keep:
        name, out.name = out.name, "melted"
        for o in obs:
            bpy.data.objects.remove(o)
        out.name = name
    return out


def _nearest(A, B):
    from mathutils.kdtree import KDTree
    k = KDTree(len(A))
    for i, p in enumerate(A):
        k.insert(p, i)
    k.balance()
    return np.array([k.find(p)[1] for p in B])
