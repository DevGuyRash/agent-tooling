"""Flatten any model onto one texture sheet, in as few whole patches as its shape allows."""
import heapq
import math
import bpy
import numpy as np
from .coat import halves, losses


def patches(me, bend=.37, crisp=True):
    """Which patch each face belongs to. Patches grow across the surface, calmest borders first, until one would bend too far to lie flat:
    .37 lets half a pipe be one strip. crisp: never grow across an edge that is shaded hard."""
    nf = len(me.polygons)
    N, A = np.empty(nf * 3, np.float32), np.empty(nf, np.float32)
    me.polygons.foreach_get("normal", N)
    me.polygons.foreach_get("area", A)
    start, count = np.empty(nf, np.int32), np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", count)
    edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edge)
    face = np.repeat(np.arange(nf), count)[np.argsort(np.repeat(start, count) + _count_up(count), kind="stable")]
    order = np.argsort(edge, kind="stable")
    e, f = edge[order], face[order]
    first = np.flatnonzero(np.r_[True, e[1:] != e[:-1]])
    n = np.diff(np.r_[first, len(e)])
    two = first[n == 2]
    ends = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ends)
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3)
    long = np.linalg.norm(P[ends[::2]] - P[ends[1::2]], axis=1)
    a, b, l, which = f[two], f[two + 1], long[e[two]], e[two]
    keep = a != b
    if crisp:
        hard = np.zeros(len(me.edges), bool)
        me.edges.foreach_get("use_edge_sharp", hard)
        keep &= ~hard[which]
    a, b, l = a[keep], b[keep], l[keep]
    A = np.maximum(A.astype(float), 1e-14)
    V = (N.reshape(-1, 3).astype(float) * A[:, None]).tolist()
    A = A.tolist()
    near = [{} for _ in range(nf)]
    for x, y, w in zip(a.tolist(), b.tolist(), l.tolist()):
        near[x][y] = near[x].get(y, 0.) + w
        near[y][x] = near[y].get(x, 0.) + w
    rim = [0.] * nf
    for i, w in zip(face.tolist(), long[edge].tolist()):
        rim[i] += w
    alive, age, boss = [True] * nf, [0] * nf, list(range(nf))

    def cost(x, y):
        p, q, t = V[x], V[y], A[x] + A[y]
        spread = 1 - math.sqrt((p[0] + q[0]) ** 2 + (p[1] + q[1]) ** 2 + (p[2] + q[2]) ** 2) / t
        if spread > bend:
            return None
        r = rim[x] + rim[y] - 2 * near[x][y]
        return spread + .01 * math.log(max(r * r / (12.6 * t), 1.))         # between equals, the rounder patch
    heap = []
    for x in range(nf):
        for y in near[x]:
            if x < y:
                c = cost(x, y)
                if c is not None:
                    heap.append((c, x, y, 0, 0))
    heapq.heapify(heap)
    while heap:
        _, x, y, i, j = heapq.heappop(heap)
        if not (alive[x] and alive[y]) or age[x] != i or age[y] != j:
            continue
        if len(near[x]) < len(near[y]):
            x, y = y, x
        rim[x] += rim[y] - 2 * near[x].pop(y)
        alive[y], boss[y] = False, x
        p, q = V[x], V[y]
        V[x] = [p[0] + q[0], p[1] + q[1], p[2] + q[2]]
        A[x] += A[y]
        for z, w in near[y].items():
            if z != x:
                near[x][z] = near[x].get(z, 0.) + w
                near[z].pop(y)
                near[z][x] = near[x][z]
        near[y] = {}
        age[x] += 1
        for z in near[x]:
            c = cost(x, z)
            if c is not None:
                heapq.heappush(heap, (c, x, z, age[x], age[z]) if x < z else (c, z, x, age[z], age[x]))

    def top(i):
        while boss[i] != i:
            boss[i] = boss[boss[i]]
            i = boss[i]
        return i
    return np.unique([top(i) for i in range(nf)], return_inverse=True)[1].ravel()


def _count_up(n):
    """0, 1, 2 ... for each entry of n."""
    e = np.cumsum(n)
    return np.arange(e[-1] if len(e) else 0) - np.repeat(e - n, n)


def flatten(obs, tex=2048, gap=2.5, soft=(), floor=0., labs=None, dense=None):
    """One sheet for all of obs. soft: parts whose hard edges need no cut, because nothing is printed across them. floor: the share of the sheet's height to
    leave free at the bottom. labs: the patch of each face of each part, if patches() has run. dense: how finely to print each patch, against the others. Returns how
    much of the sheet is used."""
    for i, o in enumerate(obs):
        me = o.data
        for u in list(me.uv_layers):
            me.uv_layers.remove(u)
        me.uv_layers.new(name="UVMap")
        _cut(me, labs[i] if labs else patches(me, crisp=o not in soft))
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="CONFORMAL", margin=0, correct_aspect=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in obs:
        _mend(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for o, lab, fine in zip(obs, labs or (), dense or ()):
        uv, _, count = _loops(o.data)
        o.data.uv_layers[0].data.foreach_set("uv", (uv * fine[np.repeat(lab, count)][:, None]).astype(np.float32).ravel())
    size = math.sqrt(.55 / max(sum(float(np.abs(_flat_area(o.data)).sum()) for o in obs), 1e-12))       # about as large as they will end up, so the gap between
    for o in obs:                                                                                       # them holds as given. Told to find both, the packer takes ten times as long
        o.data.uv_layers[0].data.foreach_set("uv", (_loops(o.data)[0] * size).astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    few = sum(len(o.data.polygons) for o in obs) < 3000          # fitting the true outlines together takes minutes on more, for a twentieth more sheet
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="ADD", margin=gap / tex, shape_method="CONCAVE" if few else "CONVEX")
    bpy.ops.object.mode_set(mode="OBJECT")
    if floor:
        for o in obs:
            uv = _loops(o.data)[0] * (1, 1 - floor) + (0, floor)
            o.data.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())
    return sum(float(np.abs(_flat_area(o.data)).sum()) for o in obs)


def worth(obs, labs, sheets, most=2.):
    """How finely each patch should be printed, in dots to a metre, going by a proof: sheets are its channels, (n, n, 3). As coarse as it can be without losing anything anybody would
    see, at most most halvings, and finer where the proof has lost something already. Also the share of the surface that was still noise: a finer proof has to tell what that needs."""
    n, lost, rng, out, noise, whole_ = len(sheets[0]), losses(*sheets), np.random.default_rng(1), [], 0., 0.
    for o, lab in zip(obs, labs):
        me = o.data
        me.calc_loop_triangles()
        t, of, true = np.empty(len(me.loop_triangles) * 3, np.int32), np.empty(len(me.loop_triangles), np.int32), np.empty(len(me.loop_triangles), np.float32)
        me.loop_triangles.foreach_get("loops", t)
        me.loop_triangles.foreach_get("polygon_index", of)
        me.loop_triangles.foreach_get("area", true)
        uv, of, true = _loops(me)[0][t].reshape(-1, 3, 2) * n, lab[of], np.maximum(true, 1e-14)
        flat = np.abs((uv[:, 1, 0] - uv[:, 0, 0]) * (uv[:, 2, 1] - uv[:, 0, 1]) - (uv[:, 1, 1] - uv[:, 0, 1]) * (uv[:, 2, 0] - uv[:, 0, 0])) / 2
        whole = lab.max() + 1
        i = np.repeat(np.arange(len(uv)), np.clip(np.ceil(flat / 12), 1, 400).astype(int))
        at = np.einsum("ij,ijk->ik", rng.dirichlet((1, 1, 1), len(i)), uv[i]).astype(int).clip(0, n - 1)
        less = halves(lost, (at[:, 1], at[:, 0]), of[i], np.bincount(of[i], minlength=whole))
        size = np.bincount(of, true, whole)
        noise, whole_ = noise + size[less <= -1.45].sum(), whole_ + size.sum()
        out.append(np.sqrt(np.bincount(of, flat, whole) / np.maximum(size, 1e-14)) * .5 ** np.minimum(less, most))
    return out, noise / max(whole_, 1e-14)


def _cut(me, lab):
    """A seam wherever two patches meet. The patch of each face is kept for later."""
    edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edge)
    count = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", count)
    of = np.repeat(lab, count)
    lo, hi = np.full(len(me.edges), 1 << 30), np.full(len(me.edges), -1)
    np.minimum.at(lo, edge, of)
    np.maximum.at(hi, edge, of)
    me.edges.foreach_set("use_seam", lo != hi)
    a = me.attributes.get("patch") or me.attributes.new("patch", "INT", "FACE")
    a.data.foreach_set("value", lab.astype(np.int32))


def _loops(me):
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    start, count = np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", count)
    return uv.reshape(-1, 2).astype(float), start, count


def _flat_area(me):
    """Signed area of every face on the sheet."""
    uv, start, count = _loops(me)
    i = np.arange(len(uv))
    last = np.repeat(start + count - 1, count)
    nxt = np.where(i == last, np.repeat(start, count), i + 1)
    x = uv[:, 0] * uv[nxt, 1] - uv[nxt, 0] * uv[:, 1]
    return np.add.reduceat(x, start) / 2 if len(start) else np.zeros(0)


def _mend(o):
    """A patch that folded over itself, or was stretched out of shape, is laid out by its shadow instead."""
    me = o.data
    uv, start, count = _loops(me)
    lab = np.empty(len(me.polygons), np.int32)
    me.attributes["patch"].data.foreach_get("value", lab)
    flat, true = _flat_area(me), np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get("area", true)
    n = lab.max() + 1
    plus, minus = np.bincount(lab, np.maximum(flat, 0), n), np.bincount(lab, np.maximum(-flat, 0), n)
    whole = np.bincount(lab, true, n)
    rate = np.abs(flat) / np.maximum(true, 1e-15) * (whole / np.maximum(plus + minus, 1e-15))[lab]
    odd = np.bincount(lab, true * ((rate > 5) | (rate < .2)), n)
    bad = (np.minimum(plus, minus) > .01 * (plus + minus)) | (odd > .1 * whole) | (plus + minus <= 0)
    if bad.any():
        N, P = np.empty(len(me.polygons) * 3, np.float32), np.empty(len(me.vertices) * 3, np.float32)
        me.polygons.foreach_get("normal", N)
        me.vertices.foreach_get("co", P)
        v = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", v)
        N, P, of = N.reshape(-1, 3), P.reshape(-1, 3)[v], np.repeat(lab, count)
        for k in np.flatnonzero(bad):
            d = (N[lab == k] * true[lab == k, None]).sum(0)
            d = d / np.linalg.norm(d) if np.linalg.norm(d) > 1e-12 else np.array([0., 0., 1.])     # as much of it faces one way as the other
            x = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
            x /= np.linalg.norm(x)
            at = of == k
            uv[at] = np.c_[P[at] @ x, P[at] @ np.cross(d, x)]
        me.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.attributes.remove(me.attributes["patch"])
