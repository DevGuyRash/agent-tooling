"""Audit: find what the eye slides past, and photograph each place it is suspicious of.

    audit("look/suspects.png")

It lists pieces that touch nothing, surfaces that share a plane and will flicker, parts turned inside out,
holes, and things hanging above or sunk below the floor. The page then shows each one close up, so you can
decide: a moon may float, a coat button may not.
"""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from . import look
from .clay import islands


def arrays(ob, dg=None):
    """World points and triangles of the finished shape, and how many of its edges are open."""
    dg = dg or bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    me = e.to_mesh()
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    L = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", L)
    n = np.bincount(L, minlength=len(me.edges))
    E = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", E)
    open_ = E.reshape(-1, 2)[n == 1]
    over = E.reshape(-1, 2)[n > 2, 0]
    e.to_mesh_clear()
    M = np.array(ob.matrix_world)
    return V.reshape(-1, 3).astype(float) @ M[:3, :3].T + M[:3, 3], T.reshape(-1, 3), open_, over, np.linalg.det(M[:3, :3]) < 0


def audit(path=None, obs=None, floor=0., most=12, quiet=False):
    """Returns a list of (what, where, how big, object name), worst first."""
    hulls = [m for o in look.shown(obs) for m in o.modifiers if m.name == "ink" and m.show_viewport]
    for m in hulls:             # a drawn outline is inside out on purpose: judge what is beneath it
        m.show_viewport = False
    bpy.context.view_layer.update()
    try:
        return _audit(path, obs, floor, most, quiet)
    finally:
        for m in hulls:
            m.show_viewport = True
        bpy.context.view_layer.update()


def _audit(path, obs, floor, most, quiet):
    obs = [o for o in look.shown(obs) if o.type == "MESH" and not (o.active_material and o.active_material.get("ink"))]
    dg = bpy.context.evaluated_depsgraph_get()
    _, R, lo, hi = look.extent(obs)
    near = R * .004
    P, found = [], []       # pieces
    for o in obs:
        V, T, op, over, neg = arrays(o, dg)
        if not len(T):
            continue
        lab = islands(len(V), T)
        ids, inv, cnt = np.unique(lab, return_inverse=True, return_counts=True)
        many = len(ids) > 60
        clear = bool(o.get("extra") or o.get("thin"))
        tl = inv[T[:, 0]]
        order = np.argsort(tl, kind="stable")
        cuts = np.searchsorted(tl[order], np.arange(len(ids) + 1))
        pick = range(len(ids)) if not many else np.random.default_rng(0).permutation(len(ids))[:60]
        for i in pick:
            t = T[order[cuts[i]:cuts[i + 1]]]
            if not len(t):
                continue
            u, j = np.unique(t, return_inverse=True)
            v = V[u]
            t = j.reshape(-1, 3)
            vol = np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum() / 6 * (-1 if neg else 1)
            P.append(dict(ob=o, v=v, t=t, lo=v.min(0), hi=v.max(0), vol=vol, clear=clear, many=many))
        if len(op) and not clear:
            found.append(("hole: %d open edges" % len(op), V[op[0, 0]], np.ptp(V[op.ravel()], 0).max(), o.name, .3))
        if len(over) > 4:
            found.append(("edges shared by 3 or more faces: %d" % len(over), V[over[0]], np.ptp(V, 0).max() / 6, o.name, .1))
    if not P:
        return []
    for p in P:
        p["bvh"] = BVHTree.FromPolygons(p["v"].tolist(), p["t"].tolist())
        box = np.prod(p["hi"] - p["lo"] + 1e-9)
        if p["vol"] < -.02 * box and not p["clear"]:
            found.append(("inside out", (p["lo"] + p["hi"]) / 2, np.linalg.norm(p["hi"] - p["lo"]) / 2, p["ob"].name, .8))
    # which pieces touch: grow outward from the floor, or from the biggest piece
    n = len(P)
    LO, HI = np.array([p["lo"] for p in P]), np.array([p["hi"] for p in P])
    link = [[] for _ in range(n)]
    for i in range(n):
        c = np.flatnonzero(((LO < HI[i] + near) & (HI > LO[i] - near)).all(1))
        for j in c[c > i]:
            a, b = (P[i], P[j]) if len(P[i]["v"]) < len(P[j]["v"]) else (P[j], P[i])
            touch = bool(a["bvh"].overlap(b["bvh"]))
            if not touch:
                s = a["v"][np.random.default_rng(0).permutation(len(a["v"]))[:400]]
                for q in s:
                    h = b["bvh"].find_nearest(Vector(q), near)
                    if h[0] is not None:
                        touch = True
                        break
                else:       # wholly inside counts as held
                    q, hits, d = Vector(a["v"][0]), 0, Vector((.3, .5, .81)).normalized()
                    for _ in range(40):
                        h = b["bvh"].ray_cast(q, d)
                        if h[0] is None:
                            break
                        hits += 1
                        q = h[0] + d * near * .01
                    touch = hits % 2 == 1
            if touch:
                link[i].append(j)
                link[j].append(i)
    size = [np.linalg.norm(p["hi"] - p["lo"]) for p in P]
    big = int(np.argmax(size))
    seen, todo = set(), [big] + [i for i in range(n) if LO[i][2] < floor + near]
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += link[i]
    loose = {}
    for i in range(n):
        if i not in seen:
            loose.setdefault(P[i]["ob"].name, []).append(i)
    for name, ix in loose.items():
        i = max(ix, key=lambda k: size[k])
        gap, way = min(((h[3], np.array(h[0]) - q) for j in seen if not P[j]["many"] for q in P[i]["v"][::max(1, len(P[i]["v"]) // 40)]
                        for h in [P[j]["bvh"].find_nearest(Vector(q))] if h[0] is not None), key=lambda x: x[0], default=(0, np.zeros(3)))
        found.append(("touches nothing, %d of its pieces, gap %.3f m" % (len(ix), gap), (LO[i] + HI[i]) / 2 + way * .5, max(size[i] / 2, gap * .6), name, 1., way))
    # faces lying in the same plane: they flicker in a game
    for i in range(n):
        if P[i]["many"] or P[i]["clear"]:
            continue
        for j in link[i]:
            if j < i or P[j]["many"] or P[j]["clear"]:
                continue
            a, b = (i, j) if len(P[i]["t"]) < len(P[j]["t"]) else (j, i)
            t = P[a]["t"]
            v = P[a]["v"][t]
            ar = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
            k = np.argsort(-ar)[:200]
            bad, where = 0, None
            for q, nn, s in zip(v[k].mean(1), np.cross(v[k, 1] - v[k, 0], v[k, 2] - v[k, 0]), ar[k]):
                h = P[b]["bvh"].find_nearest(Vector(q), R * 2e-5)
                if h[0] is not None and s > 0 and (np.array(h[1]) @ nn) / s > .999:
                    bad += s / 2
                    where = q
            if bad > (R * .02) ** 2:
                found.append(("same plane as %s, will flicker" % P[b]["ob"].name, where, math.sqrt(bad), P[a]["ob"].name, .6))
    if lo[2] > floor + R * .01:
        found.append(("the whole model hangs %.3f m above the floor" % (lo[2] - floor), np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), R * .5, "", .9))
    elif lo[2] < floor - R * .02:
        found.append(("reaches %.3f m below the floor" % (floor - lo[2]), np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]), R * .5, "", .5))
    bare = [o.name for o in obs if not any(o.data.materials)]
    if bare:
        found.append(("no material: " + ", ".join(bare[:6]), np.zeros(3), R, bare[0], .7))
    found.sort(key=lambda f: -f[4])
    tri = sum(len(p["t"]) for p in P)
    if not quiet:
        print("audit: %d objects, %d pieces, %.2f x %.2f x %.2f m, %d suspects" % (len(obs), n, *(hi - lo), len(found)))
        for i, f in enumerate(found):
            print("  %2d. %s: %s at (%.2f, %.2f, %.2f)" % (i + 1, f[3] or "model", f[0], *f[1]))
    if path and found:
        out = []
        for i, (what, at, r, name, _, *way) in enumerate(found[:most]):
            r = float(np.clip(r * 2.2, R * .06, R))
            c = (look.extent()[0])
            d = np.asarray(at) - c
            az = math.degrees(math.atan2(d[0], -d[1])) if np.hypot(d[0], d[1]) > R * .05 else 35
            el = -25 if d[2] < -R * .3 else 20
            if way and np.linalg.norm(way[0]) > 1e-6:       # stand where the gap is seen side-on
                el = 4
                if np.hypot(*way[0][:2]) > .3 * np.linalg.norm(way[0]):
                    az = math.degrees(math.atan2(way[0][0], -way[0][1])) + 90
            out += look.tiles(obs, [(az, el)], "color", 380, focus=at, r=r, label="%d. %s" % (i + 1, name), samples=12)
            out += look.tiles(obs, [(az, el)], "parts", 380, focus=at, r=r, label=what[:38], samples=8)
        look.save(path, look.grid(out, 4))
    return [f[:4] for f in found]
