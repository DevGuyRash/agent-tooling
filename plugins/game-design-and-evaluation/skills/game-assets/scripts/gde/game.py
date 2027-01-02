"""Game: turn a rich master into a light model that looks the same, and prove it.

Each part gets a light copy. Its shape, colour, roughness, metal, glow and fine surface are baked from the
master into one set of textures. Faces nobody can ever see are cut. The result is exported, loaded back
from the file, and photographed beside the master from the same cameras.

Parts are moved apart while baking, so no part ever prints onto its neighbour, and copies of one mesh are
baked once and stay copies.
"""
import json
import math
import os
import re
import shlex
import struct
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from belongings import drawn_on, mark, near
from facts import limits, raw
import measure
import revisions
import scene
import wants
from look import unharmed
from rigs.taking import bake
from .unfold import _loops
from . import coat, door, look, parts, proof, samples, shapes, shipped, unfold

PLACE = ("location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location", "delta_rotation_euler", "delta_rotation_quaternion", "delta_scale")   # what says where a thing is


def tris(ob):
    ob.data.calc_loop_triangles()
    return len(ob.data.loop_triangles)


def _solids(obs):
    """Plain copies of the finished models: modifiers applied, the skeleton's left out. All at once, because the whole scene is worked out again for every time of asking."""
    plain = [all(m.type == "ARMATURE" for m in o.modifiers) for o in obs]
    if timed := [o.name for o in obs if o.data.shape_keys and not o.data.shape_keys.use_relative]:
        print("  %s: shapes that follow one another by time have no place in a game file, so it keeps the one it starts with" % ", ".join(timed))
    off = [m for o, p in zip(obs, plain) if not p or o.data.shape_keys for m in o.modifiers if m.type == "ARMATURE" and m.show_viewport]
    for m in off:
        m.show_viewport = False
    shaped = shapes.solid([o for o in obs if o.data.shape_keys and o.name not in timed])
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    made = [shaped.get(o) or (o.data.copy() if p and not o.data.shape_keys else bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)) for o, p in zip(obs, plain)]
    for m in off:
        m.show_viewport = True
    out = []
    for ob, me in zip(obs, made):
        o = bpy.data.objects.new(ob.name + " solid", me)
        bpy.context.scene.collection.objects.link(o)
        for g in ob.vertex_groups:
            if g.name not in o.vertex_groups:
                o.vertex_groups.new(name=g.name)
        out.append(o)
    return out


def _remember(me):
    """Keep where every point sat in its own object, so that patterns stay put when the part is moved or joined to others."""
    if "gde rest" not in me.attributes:
        P = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", P)
        me.attributes.new("gde rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", P)
    if me.uv_layers:            # one name for the sheet that counts, or joining scatters them
        u = next((u for u in me.uv_layers if u.active_render), me.uv_layers[0]).name
        for x in [x.name for x in me.uv_layers if x.name != u]:
            me.uv_layers.remove(me.uv_layers[x])
        me.uv_layers[0].name = "UVMap"
    for nm in ("Col", "Surf"):  # and one way of storing colour
        a = me.color_attributes.get(nm)
        if a and a.domain == "POINT":
            v, L = np.empty(len(a.data) * 4, np.float32), np.empty(len(me.loops), np.int32)
            a.data.foreach_get("color", v)
            me.loops.foreach_get("vertex_index", L)
            me.color_attributes.remove(a)
            me.color_attributes.new(nm, "FLOAT_COLOR", "CORNER").data.foreach_set("color", v.reshape(-1, 4)[L].ravel())


def _sewn(ob):
    """Join again what a file took apart: it keeps a point once for every face that shades it differently, and then each side of a crate is a piece of its own.
    Only where two open borders run along each other, so crates that merely touch stay two."""
    from .basics import islands
    me = ob.data
    if not len(me.polygons):
        return
    ends, of = np.empty(len(me.edges) * 2, np.int32), np.empty(len(me.loops), np.int32)
    me.edges.foreach_get("vertices", ends)
    me.loops.foreach_get("edge_index", of)
    ends = ends.reshape(-1, 2)[np.bincount(of, minlength=len(me.edges)) == 1]
    if not len(ends):
        return
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", P)
    P = np.concatenate([P.reshape(-1, 3), *shapes.read(me).values()], 1)        # closed lips touch, and yet part ways
    place = np.unique(P + 0., axis=0, return_inverse=True)[1].ravel()       # + 0 makes -0 the same as 0
    ends = np.where((place[ends[:, 0]] <= place[ends[:, 1]])[:, None], ends, ends[:, ::-1])
    key = place[ends[:, 0]].astype(np.int64) * len(P) + place[ends[:, 1]]
    by = np.argsort(key, kind="stable")
    _, first, n = np.unique(key[by], return_index=True, return_counts=True)
    first = first[(n == 2) & (place[ends[by[first], 0]] != place[ends[by[first], 1]])]
    if not len(first):
        return
    one, two = ends[by[first]], ends[by[first + 1]]
    goes = islands(len(me.vertices), np.c_[np.r_[one[:, 0], one[:, 1]], np.r_[two[:, 0], two[:, 1]]])
    moved = np.flatnonzero(goes != np.arange(len(goes)))
    if not len(moved):
        return

    def weld(bm):
        bm.verts.ensure_lookup_table()
        bmesh.ops.weld_verts(bm, targetmap={bm.verts[i]: bm.verts[goes[i]] for i in moved.tolist()})
    _reworked(me, weld)


def _by_rest(mats):
    """Patterns read the remembered place instead of the object's own. Returns the way back."""
    done = []
    for m in mats:
        t = m.node_tree
        for n in [n for n in t.nodes if n.type == "TEX_COORD" and n.outputs["Object"].links]:
            a = t.nodes.new("ShaderNodeAttribute")
            a.attribute_name = "gde rest"
            to = [k.to_socket for k in n.outputs["Object"].links]
            for k in to:
                t.links.new(a.outputs["Vector"], k)
            done.append((t, n, a, to))

    def undo():
        for t, n, a, to in done:
            for k in to:
                t.links.new(n.outputs["Object"], k)
            t.nodes.remove(a)
    return undo


_KIND = {"FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool), "INT8": ("value", 1, np.int32), "FLOAT_VECTOR": ("vector", 3, np.float32),
         "FLOAT2": ("vector", 2, np.float32), "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32), "INT16_2D": ("value", 2, np.int32),
         "INT32_2D": ("value", 2, np.int32), "QUATERNION": ("value", 4, np.float32)}


def _kind(m):
    """"solid" shares the sheet. What light goes through can't, so it keeps a material of its "own"."""
    kind, b = look.shows(m)[:2]
    if kind != "lit":
        return "solid"
    a, t = b.inputs["Alpha"], b.inputs["Transmission Weight"]
    if not a.is_linked:
        return "own" if a.default_value < .999 or not t.is_linked and t.default_value > .5 else "solid"
    n = a.links[0].from_node
    return "solid" if n.type == "TEX_IMAGE" and n.image and n.image.has_data and (n.image.channels < 4 or _px(n.image)[:, :, 3].min() > .99) else "own"


def _by_kind(ob):
    """[(kind, object)]: what light goes through apart from the rest, wherever one mesh holds both."""
    slot = np.empty(len(ob.data.polygons), np.int32)
    ob.data.polygons.foreach_get("material_index", slot)
    kinds = [_kind(m) for m in ob.data.materials] or ["solid"]
    of = np.array([kinds[min(i, len(kinds) - 1)] for i in slot.tolist()])
    found = np.unique(of).tolist()
    out = [(found[0] if found else "solid", ob)]
    for kind in found[1:]:
        o = ob.copy()
        o.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(o)
        out.append((kind, o))
    for kind, o in out if len(out) > 1 else ():
        def others(bm, kind=kind):
            bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, of) if k != kind], context="FACES")
        _reworked(o.data, others)
    return out


def _reworked(me, change):
    """Change a mesh with bmesh and keep the shading every corner had."""
    N = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", N)
    me.attributes.new("was shaded", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", N)
    bm = bmesh.new()
    bm.from_mesh(me)
    change(bm)
    bm.to_mesh(me)
    bm.free()
    N = np.empty(len(me.loops) * 3, np.float32)
    me.attributes["was shaded"].data.foreach_get("vector", N)
    me.attributes.remove(me.attributes["was shaded"])
    me.normals_split_custom_set(N.reshape(-1, 3))


def _pieces(ob, most=1500):
    """One object for each connected piece of a finished copy. People join things that only lie beside each other, and each deserves its own care."""
    from .basics import islands
    me = ob.data
    lab = islands(len(me.vertices), _tris(ob)) if len(me.polygons) else np.zeros(0, int)
    used = np.zeros(len(me.vertices), bool)
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    used[corner] = True
    ids, inv = np.unique(lab[used], return_inverse=True) if len(lab) else ([], None)
    if len(ids) < 2 or len(ids) > most or me.shape_keys or len(ids) > 200 and len(me.polygons) < 24 * len(ids):     # raindrops, shingles and grass are one thing
        return [ob]
    part = np.full(len(me.vertices), -1)
    part[used] = inv.ravel()
    ends = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", ends)
    start, count = np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", count)
    of = dict(POINT=part, EDGE=part[ends[::2]], CORNER=part[corner], FACE=part[corner[start]])
    rows = {k: np.split(np.argsort(v, kind="stable"), np.searchsorted(np.sort(v), np.arange(1, len(ids)))) for k, v in of.items()}
    for k in rows:                      # whatever belongs to no face is left behind
        rows[k][0] = rows[k][0][of[k][rows[k][0]] == 0]
    held = {}
    for a in me.attributes:
        if a.data_type in _KIND and a.domain in rows and a.name not in (".edge_verts", ".corner_vert", ".corner_edge"):
            key, n, t = _KIND[a.data_type]
            x = np.empty(len(a.data) * n, t)
            a.data.foreach_get(key, x)
            held[a.name] = (a.data_type, a.domain, key, x.reshape(-1, n))
    weights = [[(g.group, g.weight) for g in v.groups] for v in me.vertices] if ob.vertex_groups else None
    colour, new_at, out = me.color_attributes.render_color_index, np.empty(len(me.vertices), np.int32), []
    for i in range(len(ids)):
        p, e, c, f = (rows[k][i] for k in ("POINT", "EDGE", "CORNER", "FACE"))
        new_at[p] = np.arange(len(p))
        m = bpy.data.meshes.new("%s piece" % ob.name)
        m.vertices.add(len(p))
        m.edges.add(len(e))
        m.loops.add(len(c))
        m.polygons.add(len(f))
        m.edges.foreach_set("vertices", new_at[ends.reshape(-1, 2)[e]].ravel())
        m.loops.foreach_set("vertex_index", new_at[corner[c]])
        m.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(count[f])[:-1]].astype(np.int32))
        for mat in me.materials:
            m.materials.append(mat)
        for name, (kind, domain, key, x) in held.items():
            a = m.attributes.get(name) or m.attributes.new(name, kind, domain)
            a.data.foreach_set(key, x[rows[domain][i]].ravel())
        m.update(calc_edges=True, calc_edges_loose=False)
        if 0 <= colour < len(m.color_attributes):
            m.color_attributes.render_color_index = m.color_attributes.active_color_index = colour
        o = bpy.data.objects.new("%s piece %d" % (ob.name, i), m)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = ob.matrix_world.copy()
        if weights:
            gs = [o.vertex_groups.new(name=g.name) for g in ob.vertex_groups]
            for j, k in enumerate(p):
                for g, w in weights[k]:
                    gs[g].add([j], w, "REPLACE")
        out.append(o)
    return out


def _once(groups, R):
    """Only collapse confirmed coincident static duplicates."""
    # An equal bounding box can't tell the two bars of an X apart. Keep moving
    # copies independent even if they coincide at rest.
    sets, extra = {}, []
    for g in groups:
        o = g["hi"]
        if any(g["movers"]) or g["shaped"] or o.vertex_groups or len(g.get("at", ())) > 1:
            continue
        pos = parts.points(o)
        key = (g["n"], *np.round(np.r_[pos.min(0), pos.max(0)] / (R * 2e-4)).astype(int))
        matches = sets.setdefault(key, [])
        if any(tuple(o.data.materials) == tuple(peer.data.materials) and np.array_equal(pos, parts.points(peer))
               and np.array_equal(_tris(o), _tris(peer)) for peer in matches):
            extra.append(g)
        else:
            matches.append(o)
    for g in extra:
        groups.remove(g)
    if extra:
        bpy.data.batch_remove([g["hi"] for g in extra])
        print("  %d parts stood twice in the same place, such as %s. One of each stays" % (len(extra), ", ".join(sorted({g["src"].name for g in extra})[:4])))


def _outward(groups, R):
    """Turn whatever faces the wrong way: games draw only the front of a surface, though Blender shows both. Returns whether some sheet is seen from both."""
    if not groups:
        return False
    P, F = _world([g["hi"] for g in groups])
    each, F = [len(t) for t in F], np.concatenate(F)
    v = P[F]
    n, a = _normals(v)
    k, turned, sheets = 0, [], []
    for g, m in zip(groups, each):
        at, me = np.arange(k, k + m), g["hi"].data
        k += m
        if len(_edges(me)[0]) * 2 == len(me.loops):             # closed all round
            x = v[at] - v[at].mean((0, 1))
            if np.einsum("ij,ij->i", x[:, 0], np.cross(x[:, 1], x[:, 2])).sum() < 0:
                turned.append(g)
                F[at] = F[at][:, ::-1]
        elif a[at].sum() > 0:
            sheets.append((g, at))
    eyes, both = _Eyes(P, F, R, 24), False
    rng = np.random.default_rng(0)
    for g, at in sheets:
        pick = rng.choice(at, 24, p=a[at] / a[at].sum())
        mid = v[pick].mean(1)
        front, back = (sum(eyes.see(mid[i:i + 1], n[f] * s) for i, f in enumerate(pick)) for s in (1, -1))
        if back > front:
            turned.append(g)
        both |= min(front, back) > 2
    for g in turned:
        g["hi"].data.flip_normals()
    if turned:
        print("  %d parts faced inward, such as %s. They are turned round, or a game would not draw them" % (len(turned), ", ".join(sorted({g["src"].name for g in turned})[:4])))
    return both


def _drawn(me):
    """What lies on a mesh besides its materials: the picture coordinates, where a material reads them, and any painted colour."""
    out = []
    if me.uv_layers and any(n.type in ("TEX_IMAGE", "UVMAP", "TEX_COORD", "ATTRIBUTE") for m in me.materials if m and m.node_tree for n in m.node_tree.nodes):
        out.append(_loops(me)[0].ravel())
    for c in me.color_attributes:
        x = np.empty(len(c.data) * 4, np.float32)
        c.data.foreach_get("color", x)
        out.append(x)
    return out


def _painted(groups):
    """How finely each of these is painted already, in dots to a metre: as fine as its own pictures are, less where they're even. 0 where it has none."""
    rng, uses = np.random.default_rng(1), {}
    for k, g in enumerate(groups):
        me = g["hi"].data
        me.calc_loop_triangles()
        loops, slot = np.empty(len(me.loop_triangles) * 3, np.int32), np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("loops", loops)
        me.loop_triangles.foreach_get("material_index", slot)
        t = parts.points(g["hi"])[_tris(g["hi"])]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        for i, m in enumerate(me.materials):
            mine = np.flatnonzero((slot == i) & (area > 0))
            if not m or not m.node_tree or not len(mine):
                continue
            for n in m.node_tree.nodes:
                if n.type != "TEX_IMAGE" or not n.image or not n.image.size[0]:
                    continue
                link = n.inputs[0].links
                named = link[0].from_node.uv_map if link and link[0].from_node.type == "UVMAP" else ""
                layer = me.uv_layers.get(named) or next((x for x in me.uv_layers if x.active_render), None)
                if not layer:
                    continue
                uv = np.empty(len(me.loops) * 2, np.float32)
                layer.uv.foreach_get("vector", uv)
                dots = uv.reshape(-1, 2)[loops.reshape(-1, 3)[mine]] * n.image.size
                flat = np.abs(np.linalg.det(dots[:, 1:] - dots[:, :1]))
                w = rng.dirichlet((1, 1, 1), 400)
                spots = np.einsum("ij,ijk->ik", w, dots[rng.choice(len(mine), 400, p=area[mine] / area[mine].sum())])
                uses.setdefault(n.image, []).append((k, spots, math.sqrt(flat.sum() / area[mine].sum())))
    fine = np.zeros(len(groups))
    for im, found in uses.items():
        lost = coat.losses(_px(im)[:, :, :3])
        x, y = np.concatenate([spots for _, spots, _ in found]).astype(int).T
        of = np.repeat(np.arange(len(found)), 400)
        less = np.clip(coat.halves(lost, (y % im.size[1], x % im.size[0]), of, np.full(len(found), 400)), 0, 2)
        for (k, _, rate), l in zip(found, less):
            fine[k] = max(fine[k], rate * .5 ** l)
    return fine


def _alike(groups):
    """Pieces that are the same thing made again, whether or not anybody said so, become one that stands in many places.
    They share one patch of the sheet, so each gets a sharper one."""
    out, sets, again = [], {}, []
    for g in groups:
        if g["shaped"]:
            out.append(g)
            continue
        me = g["hi"].data
        L, slot = np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32)
        me.loops.foreach_get("vertex_index", L)
        me.polygons.foreach_get("material_index", slot)
        g["points"] = parts.points(g["hi"])
        far = np.linalg.norm(g["points"] - g["points"].mean(0), axis=1)     # how far each point lies from the middle stays the same however a thing is turned
        g["far"] = far / max(far.max(), 1e-12)
        key = (len(g["points"]), L.tobytes(), tuple(me.materials[i].name if me.materials[i] else "" for i in np.unique(slot) if i < len(me.materials)))
        same = sets.setdefault(key, [])
        near = np.flatnonzero(np.abs(np.array([x["far"] for x in same]) - g["far"]).max(1) < .02) if same and len(L) > 8 else ()
        for first in [same[i] for i in near]:
            T = _turned(first["points"], g["points"])
            if T is not None:
                one, two = _drawn(first["hi"].data), _drawn(me)         # windows of one shape can hold different people
                if len(one) != len(two) or any(len(x) != len(y) or abs(x - y).max() > .004 for x, y in zip(one, two)):
                    continue
            if T is not None:           # from the first's own place to this one, then on to wherever this one was placed
                home = g["hi"].matrix_world.inverted()
                first["at"] += [M @ home @ Matrix(T.tolist()) @ first["hi"].matrix_world for M in g["at"]]
                first["movers"] += g["movers"]
                first["names"] += g["names"]
                again.append(g["hi"])
                break
        else:
            same.append(g)
            out.append(g)
    bpy.data.batch_remove(again)
    for g in out:
        g.pop("points", None), g.pop("far", None)
    return out


def _turned(A, B):
    """The move, turn and even scaling that lays points A onto B, or None if they aren't the same shape."""
    a, b = A.mean(0), B.mean(0)
    X, Y = A - a, B - b
    size = np.sqrt((X ** 2).sum()), np.sqrt((Y ** 2).sum())
    if min(size) <= 0:
        return None
    U, _, W = np.linalg.svd(X.T @ Y)
    R = (U @ W).T
    if np.linalg.det(R) < 0:
        R = (U @ np.diag((1, 1, -1)) @ W).T         # flat things may be turned over, others fail the test below
    k = size[1] / size[0]
    if np.abs(X @ R.T * k - Y).max() > 2e-3 * np.linalg.norm(np.ptp(Y, 0)):
        return None
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R * k, b - R @ a * k
    return T


def _closed(ob):
    L = np.empty(len(ob.data.loops), np.int32)
    ob.data.loops.foreach_get("edge_index", L)
    return bool((np.bincount(L, minlength=len(ob.data.edges)) == 2).all())


def lighten(ob, budget, quads=False):
    """Fewer triangles, same outline. quads=True lays new even loops, which bend better."""
    n = tris(ob)
    me = ob.data
    if n <= budget:
        return ob
    parts.only(ob)
    if quads and budget > 300:
        keep = me.copy()
        tall = np.ptp(parts.points(ob), 0).max()
        big = 100. / max(tall, 1e-9)            # the remesher calls any edge under a tenth of a millimetre broken, so work a hundred metres tall
        M = ob.matrix_world.copy()
        ob.matrix_world = Matrix()
        me.transform(Matrix.Scale(big, 4) @ M)
        for again in (not _closed(ob), True):
            if again:
                me.remesh_voxel_size, me.remesh_voxel_adaptivity = 100. / 260, 0
                me.use_remesh_fix_poles = me.use_remesh_preserve_volume = False
            try:
                if again:
                    bpy.ops.object.voxel_remesh()
                    me = ob.data
                ok = bpy.ops.object.quadriflow_remesh(target_faces=int(budget / 2), use_preserve_sharp=False, seed=1) == {"FINISHED"}
            except RuntimeError:
                ok = False
            if ok or again:
                break
        ob.data.transform(M.inverted() @ Matrix.Scale(1 / big, 4))
        ob.matrix_world = M
        bpy.context.view_layer.update()
        if ok and tris(ob) < n and abs(np.ptp(parts.points(ob), 0).max() - tall) < tall * .08:
            ref = bpy.data.objects.new("ref", keep)
            bpy.context.scene.collection.objects.link(ref)
            ref.matrix_world = M
            bpy.context.view_layer.update()
            m = ob.modifiers.new("s", "SHRINKWRAP")
            m.target, m.wrap_method = ref, "NEAREST_SURFACEPOINT"
            bpy.ops.object.modifier_apply(modifier="s")
            bpy.data.objects.remove(ref)
            return ob
        ob.data = keep
        me = keep
    thin([(ob, budget)])
    return ob


def thin(todo):
    """Simplify many parts in one go, each to its own budget: [(object, triangles)]. Blender works them out side by side, where one after another takes minutes."""
    def settle(obs):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = [(o, bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)) for o in obs]
        for o, me in new:
            old, o.data = o.data, me
            o.modifiers.clear()
            me.name = old.name
            if not old.users:
                bpy.data.meshes.remove(old)
    todo = [(o, b) for o, b in todo if tris(o) > b]
    first = []
    for o, b in todo:
        if tris(o) < 200000:
            m = o.modifiers.new("flat bits", "DECIMATE")       # merge what is already flat, which costs nothing to the eye
            m.decimate_type, m.angle_limit = "DISSOLVE", math.radians(1.5)
            m.delimit = {"SHARP", "MATERIAL"} if all(p.use_smooth for p in list(o.data.polygons)[:50]) else {"MATERIAL"}
            first.append(o)
    settle(first)
    last = []
    for o, b in todo:
        n = tris(o)
        if n > b:
            m = o.modifiers.new("fewer", "DECIMATE")
            m.ratio, m.use_collapse_triangulate = b / n, True
            last.append(o)
    settle(last)


SMALL = 24                                              # a box has nothing to give, and nothing is to become less than one
CULL_LIMIT = 120000
STEPS = (.6, .4, .27, .18, .12, .08, .05, .032, .02, .012)


def _bends(arm):
    """Two ways to bend a skeleton, as {bone: how it carries what's on it}: each bone turned about its own first axis, then about its third. Every other one turns back, so that a tail doesn't curl up."""
    world = np.array(arm.matrix_world)
    out = []
    for axis in "XZ":
        posed, carry = {}, {}
        for b in arm.data.bones:                # parents come first
            rest, up = np.array(b.matrix_local), b.parent
            turn = np.array(Matrix.Rotation(math.radians(40 if len(b.parent_recursive) % 2 else -40), 4, axis))
            posed[b.name] = posed[up.name] @ np.linalg.inv(np.array(up.matrix_local)) @ rest @ turn if up else rest
            carry[b.name] = world @ posed[b.name] @ np.linalg.inv(world @ rest)
        out.append(carry)
    return out


def _posed(o, bends):
    """[(how much it counts, where a part's points are)]: at rest, then in each of those bends, then in every shape of its own.
    A bend counts a third, because no eye rests on a limb in motion. What one bone carries whole stays stiff and has none."""
    P, me = parts.points(o), o.data
    out, M = [(1, P)], np.array(o.matrix_world)[:3, :3]
    names = {g.index: g.name for g in o.vertex_groups if bends and g.name in bends[0]}
    held = [(v.index, names[g.group], g.weight) for v in me.vertices for g in v.groups if g.group in names and g.weight > 0]
    if held:
        row, bone, pull = (np.array(x) for x in zip(*held))
        pull = pull / np.bincount(row, pull, len(P))[row]
        H = np.c_[P, np.ones(len(P))]
        stiff = any((np.bincount(row[bone == name], pull[bone == name], len(P)) > .98).all() for name in np.unique(bone))
        for carry in () if stiff else bends:
            Q = np.where(np.bincount(row, minlength=len(P))[:, None] > 0, 0., P)
            for name in np.unique(bone):
                mine = bone == name
                np.add.at(Q, row[mine], (H[row[mine]] @ carry[name][:3].T) * pull[mine, None])
            out.append((1 / 3, Q))
    return out + [(1, P + way @ M.T) for way in shapes.read(me).values()]


def _bend(o, stood):
    """Leave a part in its first bend, and in all its shapes at once, while it's thinned. At rest the rings an arm bends at look like waste. Its points remember where else they've stood."""
    if len(stood) < 2:
        return
    P, bent, ways = stood[0][1], [Q for share, Q in stood if share < 1], [Q - stood[0][1] for share, Q in stood[1:] if share == 1]
    now = (bent or [P])[0]
    if ways:                                # each by another share, or a smile would undo a frown
        sign = np.random.default_rng(0).uniform(.3, 1, len(ways)) * np.resize((1, -1), len(ways))
        many = sum(np.abs(w).max(1) > 1e-6 for w in ways)
        now = now + sum(s * w for s, w in zip(sign, ways)) / np.sqrt(np.maximum(many, 1))[:, None]
    back = np.linalg.inv(np.array(o.matrix_world))
    for name, Q in [("gde stood now", now), *(("gde stood %d" % k, Q) for k, Q in enumerate([P] + bent))]:
        Q = (Q @ back[:3, :3].T + back[:3, 3]).astype(np.float32).ravel()
        o.data.attributes.new(name, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", Q)
        if name == "gde stood now":
            o.data.vertices.foreach_set("co", Q)
    o.data.update()
    lips = shapes.lips(np.round(P / max(np.ptp(P, 0).max(), 1e-12), 6), ways)
    if lips.any():                          # thinned one by one, two lips would no longer close
        o.vertex_groups.new(name="gde free").add(np.flatnonzero(~lips).tolist(), 1., "REPLACE")


def _stood(me):
    """Where a mesh's points are, in its own space, as _posed has it. For one that _bend has left somewhere else, everywhere its points remember."""
    def read(data, name):
        a = np.empty(len(me.vertices) * 3, np.float32)
        data.foreach_get(name, a)
        return a.reshape(-1, 3)
    P = read(me.vertices, "co")
    if "gde stood now" not in me.attributes:
        return [(1, P)]
    T = _corners(me)

    def outward(Q):
        N, v = np.zeros_like(Q), Q[T]
        for k in range(3):
            np.add.at(N, T[:, k], np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]))
        return N / np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
    lift = ((P - read(me.attributes["gde stood now"].data, "vector")) * outward(P)).sum(1)[:, None]      # a merged point remembers a place on the line between the two it was, and stands a little off it
    was = [read(me.attributes["gde stood %d" % k].data, "vector") for k in range(3) if "gde stood %d" % k in me.attributes]
    out = [(1 / 3 if k else 1, Q + outward(Q) * lift) for k, Q in enumerate(was)]
    return out + [(1, out[0][1] + way) for way in shapes.read(me).values()]


def _unbend(o):
    me = o.data
    if "gde stood now" in me.attributes:
        me.vertices.foreach_set("co", _stood(me)[0][1].ravel())
        for name in [a.name for a in me.attributes if a.name.startswith("gde stood ")]:
            me.attributes.remove(me.attributes[name])
        me.update()
    if "gde free" in o.vertex_groups:
        o.vertex_groups.remove(o.vertex_groups["gde free"])


def _seams(o, weld=False):
    """Look for an edge shared by two pieces. After cutting, thin the halves together, except sheets laid back to back."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    same = bmesh.ops.find_doubles(bm, verts=bm.verts[:], dist=max(o.dimensions) * 1e-6)["targetmap"]
    if not weld:
        shared = any(a in same and b in same and same[a] != same[b] and bm.edges.get((same[a], same[b])) for a, b in (e.verts for e in bm.edges))
        bm.free()
        return shared
    met = {*same, *same.values()}
    flat = {v for f in bm.faces if all(v in met for v in f.verts) for v in f.verts}
    same = {v: to for v, to in same.items() if v not in flat and to not in flat}
    if same:
        bmesh.ops.weld_verts(bm, targetmap=same)
        bm.to_mesh(o.data)
    bm.free()


def _fewer(o, ratio):
    m = o.modifiers.new("fewer", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = ratio, True
    if "gde free" in o.vertex_groups:
        m.vertex_group, m.vertex_group_factor = "gde free", 1000
    return m


def _shape(stood, T):
    """A shape as points spread over it, its outermost tips among them, and as a surface to measure from, once for each way it stood."""
    rest = stood[0][1]
    v = rest[T]
    area = np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
    rng = np.random.default_rng(0)
    pick = rng.choice(len(T), 300, p=area / area.sum()) if area.sum() > 0 else np.zeros(300, int)
    far, where = np.unique(np.argmax(rest @ _WAYS.T, 0)), rng.dirichlet((1, 1, 1), 300)
    return [(share, np.concatenate([np.einsum("ij,ijk->ik", where, P[T][pick]), P[far]]), BVHTree.FromPolygons(P.tolist(), T.tolist())) for share, P in stood]


def _drift(shape, stood, T):
    """How far a lighter version strays from a shape: what it lost, and any spike that was never there. T: its triangles."""
    worst = 0.
    for (share, P, was), (_, V) in zip(shape, stood):
        now = BVHTree.FromPolygons(V.tolist(), T.tolist())
        d = [now.find_nearest(Vector(p))[3] or 0 for p in P]
        q = V[T].mean(1)
        q = q[np.random.default_rng(0).permutation(len(q))[:300]]
        worst = max(worst, share * np.percentile(d, 98), share * np.percentile([was.find_nearest(Vector(p))[3] or 0 for p in q], 98))
    return float(worst)


def fewest(obs, uses, budget, pixel, weight):
    """Lighten many parts so that none strays further than any other from the shape it had, as the eye would see it.
    One that bends is thinned where _bend left it and measured at rest too. Each is tried at ten weights and its drift measured. Then one drift is chosen for all: pixel if the budget allows it, else the
    smallest that fits. Returns (the drift, how many triangles a pixel would take)."""
    def settle(todo):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        return [bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg) for o in todo]

    def world(o, me):
        M = np.array(o.matrix_world)
        return [(share, P @ M[:3, :3].T + M[:3, 3]) for share, P in _stood(me)]

    spent = []

    def swap(o, me):
        old, o.data = o.data, me
        o.modifiers.clear()
        me.name = old.name
        if not old.users:
            spent.append(old)
    loose = budget >= 100000
    shape = [_shape(world(o, o.data), _tris(o)) if tris(o) > SMALL else None for o in obs]      # what each was
    flat = [o for o in obs if tris(o) < 200000 and tris(o) > 12 and not shapes.read(o.data)]      # what's flat now may bulge in one of its shapes
    for o in flat:
        m = o.modifiers.new("flat bits", "DECIMATE")    # merge what is already flat, which costs nothing to the eye
        m.decimate_type, m.angle_limit = "DISSOLVE", math.radians(1.5)
        m.delimit = {"SHARP", "MATERIAL"} if all(p.use_smooth for p in list(o.data.polygons)[:50]) else {"MATERIAL"}
    for o, me in zip(flat, settle(flat)):
        swap(o, me)
    table = [[(tris(o), 0., None)] for o in obs]
    for k in STEPS:
        todo = [i for i, o in enumerate(obs) if shape[i] and tris(o) * k >= 4 and not (len(table[i]) > 2 and table[i][-1][1] * weight[i] > pixel * (6 if loose else 40))]
        for i in todo:
            _fewer(obs[i], k)
        for i, me in zip(todo, settle([obs[i] for i in todo])):
            obs[i].modifiers.clear()
            T = _corners(me)
            if not len(T) or len(T) >= table[i][-1][0]:
                bpy.data.meshes.remove(me)
                continue
            table[i].append((len(T), _drift(shape[i], world(obs[i], me), T), me))

    def choose(drift):
        out = []
        for i, row in enumerate(table):
            ok = [r for r in row if r[1] * weight[i] <= drift]
            out.append(min(ok, key=lambda r: r[0]))
        return out
    total = lambda rows: sum(r[0] * u for r, u in zip(rows, uses))
    rows = choose(pixel)
    need, drift = total(rows), pixel
    if need > budget:
        lo, hi = pixel, pixel * 400
        for _ in range(40):
            drift = math.sqrt(lo * hi)
            lo, hi = (drift, hi) if total(choose(drift)) > budget else (lo, drift)
        rows, drift = choose(hi), hi
    for o, row, pick in zip(obs, table, rows):
        if pick[2]:
            swap(o, pick[2])
        spent += [r[2] for r in row if r[2] and r is not pick]
        _unbend(o)
    bpy.data.batch_remove(spent)
    return drift, need


_WAYS = np.random.default_rng(1).normal(size=(40, 3))


def _corners(me):
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    return T.reshape(-1, 3)


def _tris(o):
    return _corners(o.data)


class _Eyes:
    """Can anybody ever see this spot? Yes if a straight line from it leaves the model, or crosses open space a person could look from, such as a room.
    Never if it lies inside something solid, or in a gap too narrow for an eye."""

    def __init__(self, P, F, reach, rays):
        self.bvh, self.bit = BVHTree.FromPolygons(P.tolist(), F.tolist()), reach * 1e-4
        self.wide = min(.5, reach * .5)
        self.distant = False
        d = np.random.default_rng(0).normal(size=(rays, 3))
        self.ways = d / np.linalg.norm(d, axis=1)[:, None]
        self.pairs = [(Vector(x), Vector(-x)) for x in self.ways]
        self.last = 0

    def see(self, spots, n, many=None):
        """Whether any of these spots, on a face looking along n, can be seen."""
        up = self.ways @ n > 0
        cast, wide = self.bvh.ray_cast, self.wide
        turn = [self.last] + [i for i in range(many or len(self.pairs)) if i != self.last]     # neighbours are mostly seen from the same side
        for p in spots + n * self.bit:
            p = Vector(p)
            for j in turn:
                d = self.pairs[j][0 if up[j] else 1]
                _, side, hit, far = cast(p, d)
                if hit is None or far > wide and side.dot(d) < 0:
                    # A long slanting ray can run between close layers. From afar, count a room only where there is space across the gap too.
                    if self.distant and hit is not None and self.bvh.find_nearest(p + d * (far / 2), wide / 2)[0] is not None:
                        continue
                    self.last = j
                    return True
        return False


def _world(obs):
    P, F, off = [], [], 0
    for o in obs:
        p = parts.points(o)
        P.append(p)
        F.append(_tris(o) + off)
        off += len(p)
    return np.concatenate(P), F


def _normals(v):
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-15)[:, None], a


def _places(g):
    """A part's points, once for every place it stands in."""
    P, home = parts.points(g["hi"]), g["at"][0].inverted()
    return [P @ T[:3, :3].T + T[:3, 3] for T in (np.array(M @ home) for M in g["at"])]


def _around(groups, reach, pixel, spots=80, most=60):
    """For each part: how much of it can be seen, from 0 to 1, in each place it stands in (or None in one of so many that only some were looked at),
    and how far it may drift before it loses its own shape or pokes through a part lying just over or under it."""
    P, F, whose, off = [], [], [], 0
    for i, g in enumerate(groups):
        t = _tris(g["hi"])
        ways = _places(g)
        for k in np.unique(np.linspace(0, len(ways) - 1, min(len(ways), most)).round().astype(int)).tolist():
            P.append(ways[k])
            F.append(t + off)
            whose.append((i, k))
            off += len(ways[k])
    P = np.concatenate(P)
    walls = [j for j, (i, _) in enumerate(whose) if groups[i]["kind"] == "solid" and not groups[i]["open"]]      # glass hides nothing, nor does a lid that lifts or a mouth that opens
    eyes = _Eyes(P, np.concatenate([F[j] for j in walls] or [np.zeros((0, 3), int)]), reach, 24)
    owner = np.repeat(walls, [len(F[j]) for j in walls])
    rng, seen, rooms = np.random.default_rng(0), [[None] * len(g["at"]) for g in groups], [[] for _ in groups]
    for j, (i, place) in enumerate(whose):
        v = P[F[j]]
        n, a = _normals(v)
        if a.sum() <= 0:
            seen[i][place] = 0.
            rooms[i].append(pixel)
            continue
        few = max(16, spots * 4 // max(4, len(groups[i]["at"])))
        for many in (few, spots):
            k = rng.choice(len(v), many, p=a / a.sum())
            c, m_ = np.einsum("ij,ijk->ik", rng.dirichlet((1, 1, 1), many), v[k]), n[k]
            seen[i][place] = sum(eyes.see(p[None], m) for p, m in zip(c, m_)) / many
            if seen[i][place]:
                break
        gaps = []
        for p, m in zip(c, m_):
            for way in (m, -m):
                _, _, hit, far = eyes.bvh.ray_cast(Vector(p + way * eyes.bit), Vector(way), pixel * 4)
                if hit is not None and owner[hit] != j:
                    gaps.append(far)
        thick = 4 * abs(np.einsum("ij,ij->i", v[:, 0] - v[0, 0], np.cross(v[:, 1] - v[0, 0], v[:, 2] - v[0, 0])).sum() / 6) / (a.sum() / 2)
        own = min(pixel, max(.04 * thick, pixel * .25))         # a bolt must stay a bolt when somebody comes close
        free = float(np.median(gaps)) * .4 if len(gaps) > len(c) * .3 else own
        rooms[i].append(min(own, free if free > pixel * .04 else pixel * .12))      # what lies closer than that is touching
    return seen, [min(r) for r in rooms]


def _unseen(lows, reach, pixel, both, distant=False):
    """Which faces of each light part nobody could ever see. both: an open one shows its back as well."""
    P, F = _world(lows)
    each, F = [len(t) for t in F], np.concatenate(F)
    eyes = _Eyes(P, F, reach, 40)
    eyes.distant = distant
    v = P[F]
    n, _ = _normals(v)
    ways = np.repeat([2 if both and len(_edges(o.data)[0]) * 2 != len(o.data.loops) else 1 for o in lows], each)

    def see(spots, i, *rays):
        return any(eyes.see(spots @ v[i], n[i] * way, *rays) for way in (1, -1)[:ways[i]])
    middle, corners = np.full((1, 3), 1 / 3), np.full((3, 3), .1) + np.eye(3) * .7
    hid = np.array([not (see(middle, i) or see(corners, i, 14)) for i in range(len(F))], bool)
    # A large one may show through a slit, and one beside a seen one may show a sliver. Those are searched more closely.
    long = np.linalg.norm(v - np.roll(v, 1, 1), axis=2).max(1)
    fine = {k: np.array([((a + 1 / 3) / k, (b + 1 / 3) / k, 1 - (a + b + 2 / 3) / k) for a in range(k) for b in range(k - a)]) for k in range(2, 8)}
    side = np.array((.02, .2, .4, .6, .8, .98))
    k = 0
    for m in each:
        seen = np.zeros(len(P), bool)
        seen[F[k:k + m][~hid[k:k + m]]] = True
        for i in k + np.flatnonzero(hid[k:k + m]):
            spots = []
            for a, b, c in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
                if seen[F[i, a]] and seen[F[i, b]]:
                    w = np.full((len(side), 3), .03)
                    w[:, a], w[:, b] = .97 * (1 - side), .97 * side
                    spots.append(w)
                elif seen[F[i, a]]:
                    w = np.full((1, 3), .015)
                    w[0, a] = .97
                    spots.append(w)
            if long[i] > 12 * pixel:
                spots.append(fine[int(min(7, max(2, long[i] / (6 * pixel))))])
            if spots and see(np.concatenate(spots), i, None if seen[F[i]].any() else 12):       # deep inside, a dozen ways out are enough to try
                hid[i] = False
        k += m
    out, k = [], 0
    for o, m in zip(lows, each):
        h = hid[k:k + m]
        k += m
        poly = np.empty(m, np.int32)
        o.data.loop_triangles.foreach_get("polygon_index", poly)
        out.append(np.setdiff1d(np.unique(poly[h]), poly[~h]))
    return out


def _drop(ob, faces):
    import bmesh
    if not len(faces):
        return
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def _edges(me):
    """For every corner of a mesh of triangles: its edge, and for every edge its two faces' corners where exactly two faces meet."""
    edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edge)
    order = np.argsort(edge, kind="stable")
    e = edge[order]
    first = np.flatnonzero(np.r_[True, e[1:] != e[:-1]]) if len(e) else np.zeros(0, int)
    two = first[np.diff(np.r_[first, len(e)]) == 2]
    return e[two], order[two], order[two + 1]


def _strayed(lo, hi):
    """For every point of a light copy, how far the faces around it lie from the original. The middle of a large face can stray though its corners don't."""
    P, T = parts.points(lo), _tris(lo)
    bvh = BVHTree.FromPolygons(parts.points(hi).tolist(), _tris(hi).tolist())
    far = np.zeros(len(P))
    for w in np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4), (0, 1, 1), (1, 0, 1), (1, 1, 0)], float):
        d = np.array([bvh.find_nearest(Vector(p))[3] for p in np.einsum("j,ijk->ik", w / w.sum(), P[T]).tolist()])
        for k in range(3):
            np.maximum.at(far, T[:, k], d)
    return far


def _shade(lo, hi, crease=20):
    """Give a light copy the smoothness of the one it came from, so that few triangles catch the light like many. Returns how far, in degrees, its
    shading still is from the original's where it fits badly."""
    from .basics import islands
    me, rich = lo.data, hi.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)       # relief is only well defined on triangles: a face with more sides gets cut differently by every program
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    P, Q = parts.points(lo), parts.points(hi)
    T = _tris(hi)
    L = np.empty(len(T) * 3, np.int32)
    rich.loop_triangles.foreach_get("loops", L)
    C = np.empty(len(rich.loops) * 3, np.float32)
    rich.corner_normals.foreach_get("vector", C)
    turn = np.array(hi.matrix_world.to_3x3().inverted().transposed())
    C = (C.reshape(-1, 3) @ turn.T)[L.reshape(-1, 3)]
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    v = P[corner].reshape(-1, 3, 3)
    n, _ = _normals(v)
    mid = v.mean(1)
    bvh = BVHTree.FromPolygons(Q.tolist(), T.tolist())

    def read(spots, want):
        """The original's smooth direction next to each spot, on the side that faces the same way."""
        hit = [bvh.find_nearest(Vector(p)) for p in spots.tolist()]
        near = np.array([h[2] for h in hit])
        a, b, c = (Q[T[near, i]] for i in range(3))
        p = np.array([h[0] for h in hit])
        e, f, g = b - a, c - a, p - a
        ee, ff, ef, ge, gf = (np.einsum("ij,ij->i", x, y) for x, y in ((e, e), (f, f), (e, f), (g, e), (g, f)))
        d = np.maximum(ee * ff - ef * ef, 1e-30)
        s, t = np.clip((ff * ge - ef * gf) / d, 0, 1), np.clip((ee * gf - ef * ge) / d, 0, 1)
        N = C[near, 0] * (1 - s - t)[:, None] + C[near, 1] * s[:, None] + C[near, 2] * t[:, None]
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        N[np.einsum("ij,ij->i", N, want) < .2] = 0          # it found the far side of something thin
        return N
    face = np.repeat(n, 3, 0)
    N = read((v + (mid[:, None] - v) * .12).reshape(-1, 3), face)       # a little inside its own face, so a crease is read from the right side
    none = ~N.any(1)
    N[none] = face[none]
    e, a, b = _edges(me)
    nxt = lambda i: i // 3 * 3 + (i + 1) % 3
    same = corner[a] == corner[b]               # two faces run along their shared edge in opposite directions, unless one is inside out
    a2, b1, b2 = nxt(a), np.where(same, b, nxt(b)), np.where(same, nxt(b), b)
    calm = math.cos(math.radians(crease))
    soft = (np.einsum("ij,ij->i", N[a], N[b1]) > calm) & (np.einsum("ij,ij->i", N[a2], N[b2]) > calm)
    hard = np.ones(len(me.edges), bool)
    hard[e[soft]] = False
    me.edges.foreach_set("use_edge_sharp", hard)
    pairs = np.r_[np.c_[a, b1][soft], np.c_[a2, b2][soft]]
    fan = np.unique(islands(len(corner), np.c_[pairs, pairs[:, 1]]) if len(pairs) else np.arange(len(corner)), return_inverse=True)[1].ravel()
    S = np.stack([np.bincount(fan, N[:, k]) for k in range(3)], 1)[fan]
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-12)
    back = np.array(lo.matrix_world.to_3x3().transposed())
    own = S @ back.T
    me.normals_split_custom_set((own / np.maximum(np.linalg.norm(own, axis=1, keepdims=True), 1e-12)).tolist())
    pick = np.random.default_rng(0).integers(0, len(v), 300)
    w = np.random.default_rng(1).dirichlet((1, 1, 1), 300)
    shown = np.einsum("ij,ijk->ik", w, S.reshape(-1, 3, 3)[pick])
    true = read(np.einsum("ij,ijk->ik", w, v[pick]), n[pick])
    ok = true.any(1)
    if not ok.any():
        return 90.
    off = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", shown, true) / np.maximum(np.linalg.norm(shown, axis=1), 1e-12), -1, 1)))[ok]
    return float(np.percentile(off, 85))


def _smeared(lo, hi, tones, spots=2000):
    """How much of a part took on another of its colours when it was thinned. Triangles that are merged across a pattern can't keep its edges. tones: {slot: colour}"""
    (P, T), (Q, S) = ((parts.points(o), _tris(o)) for o in (hi, lo))
    n, a = _normals(P[T])
    m, _ = _normals(Q[S])
    rng = np.random.default_rng(0)
    k = rng.choice(len(T), spots, p=a / a.sum())
    worn = []
    for o in (hi, lo):
        of, slot = np.empty(len(o.data.loop_triangles), np.int32), np.empty(len(o.data.polygons), np.int32)
        o.data.loop_triangles.foreach_get("polygon_index", of)
        o.data.polygons.foreach_get("material_index", slot)
        worn.append(slot[of])
    tree = BVHTree.FromPolygons(Q.tolist(), S.tolist())
    near = np.array([tree.find_nearest(p)[2] for p in np.einsum("ij,ijk->ik", rng.dirichlet((1, 1, 1), spots), P[T[k]]).tolist()])
    same_side = np.einsum("ij,ij->i", n[k], m[near]) > .3       # or it found the back of something thin
    return np.mean([tones[x] != tones[y] for x, y in zip(worn[0][k][same_side].tolist(), worn[1][near][same_side].tolist())] or [0])


def _varnish(b):
    """How much smoother a coat of varnish makes a surface look. The coat itself can't travel on a shared sheet."""
    coat_ = b.inputs["Coat Weight"]
    return 1 - .62 * (0 if coat_.is_linked else min(1, coat_.default_value))


def _even(s):
    """The value of a socket if it's the same all over, or None. One that leads out of a picture or a pattern has none."""
    if s.links and not s.is_output:
        s = s.links[0].from_socket
    if s.is_output and s.node.type not in ("RGB", "VALUE"):
        return None
    v = s.default_value
    return tuple(v)[:3] if hasattr(v, "__len__") else (float(v),) * 3


def _plain(mat, flat):
    """(colour, roughness, metal, glow) of a material that is the same all over, or None. flat: the whole model is drawn, so what would glow is its colour."""
    kind, b, *power = look.shows(mat)
    out = kind and next(n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    if not out or out.inputs["Displacement"].links:
        return None
    if kind == "drawn":
        c, k = _even(b), _even(power[0]) if power[0] else (1.,)
        if not c or not k:
            return None
        return (c, 1., 0., (0., 0., 0.)) if flat else ((0., 0., 0.), 1., 0., tuple(x * k[0] for x in c))
    if any(b.inputs[k].links for k in ("Normal", "Coat Normal", "Alpha")) or b.inputs["Alpha"].default_value < .999:
        return None
    c, r, m, g, k = (_even(b.inputs[x]) for x in ("Base Color", "Roughness", "Metallic", "Emission Color", "Emission Strength"))
    if None in (c, r, m, g, k):
        return None
    return c, r[0] * _varnish(b), m[0], tuple(x * k[0] for x in g)


def _wire(mat, channel, flat):
    """Make a master material shine out one of its channels, and return how to undo it. "shine" is dullness in red and metal in green. flat: see _plain."""
    t = mat.node_tree
    out = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    old = out.inputs[0].links[0].from_socket if out.inputs[0].links else None
    kind, b, *power = look.shows(mat)
    made = [t.nodes.new("ShaderNodeEmission")]
    e = made[0]

    def feed(source, sink):
        if source.is_output or source.links:
            t.links.new(source if source.is_output else source.links[0].from_socket, sink)
        else:
            v, many = source.default_value, hasattr(sink.default_value, "__len__")
            sink.default_value = v if hasattr(v, "__len__") == many else (v, v, v, 1)
    if kind != "lit":
        if kind and channel == ("color" if flat else "glow"):
            feed(b, e.inputs[0])
            if power[0]:
                feed(power[0], e.inputs[1])
        else:
            e.inputs[0].default_value = (1, 0, 0, 1) if channel == "shine" else (0, 0, 0, 1)
    elif channel == "shine":
        both, polish = t.nodes.new("ShaderNodeCombineXYZ"), t.nodes.new("ShaderNodeMath")
        made += [both, polish]
        polish.operation = "MULTIPLY"       # a wet or varnished layer on one part only cannot travel as itself: let it polish the part instead
        polish.inputs[1].default_value = _varnish(b)
        feed(b.inputs["Roughness"], polish.inputs[0])
        t.links.new(polish.outputs[0], both.inputs[0])
        feed(b.inputs["Metallic"], both.inputs[1])
        t.links.new(both.outputs[0], e.inputs[0])
    else:
        feed(b.inputs["Base Color" if channel == "color" else "Emission Color"], e.inputs[0])
        if channel == "glow":
            feed(b.inputs["Emission Strength"], e.inputs[1])
    t.links.new(e.outputs[0], out.inputs[0])

    def undo():
        t.links.remove(out.inputs[0].links[0])
        if old:
            t.links.new(old, out.inputs[0])
        for n in made:
            t.nodes.remove(n)
    return undo


def _store(im, path, quality):
    """Write a picture small without smearing one channel into the next, which is what Blender's own JPEG does: a shiny rim comes out up to 24 degrees off."""
    a, done = _px(im)[::-1], False
    if a[:, :, 3].min() > .999:             # a JPEG has no see-through
        try:
            import OpenImageIO as oiio
            spec = oiio.ImageSpec(a.shape[1], a.shape[0], 3, "uint8")
            spec["Compression"], spec["jpeg:subsampling"] = "jpeg:%d" % quality, "4:4:4"
            out = oiio.ImageOutput.create(path + ".jpg")
            done = out.open(path + ".jpg", spec) and out.write_image((np.clip(a[:, :, :3], 0, 1) * 255 + .5).astype(np.uint8).copy()) and out.close()
        except (ImportError, AttributeError):       # a Blender without it
            pass
    im.filepath_raw, im.file_format = path + (".jpg" if done else ".png"), "JPEG" if done else "PNG"
    if not done:
        im.save()
    im.source = "FILE"
    im.reload()


def _texels(lows, tex, spill=3):
    """For every dot of the sheet: where on the model it lies, which way it faces and which of lows it is on, nothing where no part lies. spill: how many dots to go on past the rim of a patch."""
    uv, val = [], []
    for o in lows:
        me = o.data
        t = _tris(o)
        loops, N = np.empty(len(me.loop_triangles) * 3, np.int32), np.empty(len(me.loops) * 3, np.float32)
        me.loop_triangles.foreach_get("loops", loops)
        me.corner_normals.foreach_get("vector", N)
        M = np.array(o.matrix_world)[:3, :3]
        N = N.reshape(-1, 3)[loops] @ np.linalg.inv(M)
        uv.append(_loops(me)[0][loops].reshape(-1, 3, 2) * tex)
        val.append(np.concatenate([parts.points(o)[t], N.reshape(-1, 3, 3)], 2))
    part = np.repeat(np.arange(len(lows)), [len(x) for x in uv]).astype(np.int32)
    uv, val = np.concatenate(uv).astype(np.float32), np.concatenate(val).astype(np.float32)
    whole, of = np.zeros((tex * tex, 6), np.float32), np.full(tex * tex, -1, np.int32)
    a, b, c = uv[:, 0], uv[:, 1], uv[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    lo, hi = np.clip(np.floor(uv.min(1) - spill), 0, tex - 1).astype(np.int64), np.clip(np.ceil(uv.max(1) + spill), 1, tex).astype(np.int64)
    size = np.maximum(hi - lo, 1)
    n = np.where(np.abs(area) > 1e-9, size.prod(1), 0)
    ends = np.cumsum(n)
    cuts = [0] + [int(i) for i in np.searchsorted(ends, np.arange(2e6, ends[-1], 2e6))] + [len(n)]

    def fill(i, j, rim):
        k = np.repeat(np.arange(i, j), n[i:j])
        run = np.arange(len(k)) - np.repeat(np.cumsum(n[i:j]) - n[i:j], n[i:j])
        x, y = lo[k, 0] + run % size[k, 0], lo[k, 1] + run // size[k, 0]
        p = np.c_[x, y].astype(np.float32) + .5
        w = np.stack([((v[k] - u[k])[:, 0] * (p - u[k])[:, 1] - (v[k] - u[k])[:, 1] * (p - u[k])[:, 0]) / area[k] for u, v in ((b, c), (c, a), (a, b))], 1)
        ok = (w >= -1e-4).all(1)
        if rim:
            far = np.stack([np.linalg.norm((v - u)[k], axis=1) / np.abs(area[k]) for u, v in ((b, c), (c, a), (a, b))], 1)
            ok = ~ok & (w > -spill * far).all(1)
        return y[ok] * tex + x[ok], np.einsum("ij,ijk->ik", w[ok], val[k[ok]]), part[k[ok]]
    with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        for rim in (True, False):           # first what spills over, then what really lies there
            for at, what, which in pool.map(lambda ends: fill(*ends, rim), [c for c in zip(cuts, cuts[1:]) if n[c[0]:c[1]].any()]):
                whole[at], of[at] = what, which
    whole = whole.reshape(tex, tex, 6)
    return whole[:, :, :3], whole[:, :, 3:], of.reshape(tex, tex)


def _image(name, size, fill=(0, 0, 0, 1), data=True, deep=False):
    im = bpy.data.images.new(name, size, size, alpha=fill[3] == 0, float_buffer=deep, is_data=data)       # never look for that name first: it may be the original's own picture
    im.generated_color = fill
    return im


def _smaller(im, by, path):
    """A copy of a picture with every by x by dots averaged into one."""
    a, (w, h), power = _px(im), im.size, 1 if im.colorspace_settings.is_data else 2        # light adds up, and a colour is stored as about its square root
    a = a[:h // by * by, :w // by * by].reshape(h // by, by, w // by, by, 4)
    solid = a[..., 3:] + 1e-4                                   # what can't be seen doesn't colour what can
    a = np.concatenate([((a[..., :3] ** power * solid).mean((1, 3)) / solid.mean((1, 3))) ** (1 / power), a[..., 3:].mean((1, 3))], 2)
    c = bpy.data.images.new(im.name, w // by, h // by, alpha=True, is_data=power == 1)
    _px(c, a)
    _store(c, path, 95)
    return c


def _px(im, a=None):
    if a is None:
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(im.size[1], im.size[0], 4)
    im.pixels.foreach_set(a.astype(np.float32).ravel())
    im.update()


def _gltf_occlusion(nt):
    g = bpy.data.node_groups.get("glTF Material Output")
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    n = nt.nodes.new("ShaderNodeGroup")
    n.node_tree = g
    return n


def ship(folder, name, tris=None, tex=None, obs=None, arm=None, quads=None, lods=..., cull=None, solid=True, views=("front-left", "left", "back", "front"), check=True, movers=None, paint=None, stood=None):
    """Make the game version. tris is how many triangles to aim for; without it, as few as keep every part looking round in a 1000-pixel picture. tex is the texture size; without it, about one dot for each pixel of that picture.
    Leaves <name>.glb, its lighter LODs, a collision shape, the textures, the .blend and before-after.png in folder.
    lods: shares of the full triangle count. By default keep 45% and 15%, raising the latter to 30% where covered faces come off before thinning.
    quads: new even topology for skin that bends (the default when there is a rig). cull: cut hidden faces (the default without one).
    movers: {object name: the carrier that moves it}, for parts that swing or turn by themselves without bones.
    paint: (pictures, {"#rrggbb": (x, y, width, height) or None}), pictures whose surfaces to grow over every plain colour, and where the person says to take them."""
    movers, whose, stood = movers or {}, {}, stood or {}
    stands = lambda o: stood.get(o.name, o.matrix_world).copy()
    budget, count = tris, globals()["tris"]
    t0 = [time.time()]

    def stage(what):
        print("  %s: %.0f s" % (what, time.time() - t0[0]))
        t0[0] = time.time()
    folder = os.path.abspath(folder)
    os.makedirs(os.path.join(folder, "textures"), exist_ok=True)
    s = bpy.context.scene
    masters = [o for o in look.shown(obs)]
    if curves := [o for o in masters if o.type != "MESH"]:
        parts.only(curves[0])
        for o in curves:
            o.select_set(True)
        bpy.ops.object.convert(target="MESH")
    masters = [bpy.data.objects[o.name] for o in masters]
    slots, images = measure.surfaces([p for p in measure.collect() if p.owner in set(masters)])
    heavy = dict(draws=len(slots), materials=len(set(slots)), memory=round(measure.megabytes(images), 3), images=[list(i.size) for i in images])
    quads = bool(arm) if quads is None else quads
    cull = not arm if cull is None else cull
    old_pose = arm.data.pose_position if arm else None
    if arm:
        arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    fit = look.cloud(masters)       # both rows of the proof are framed by this
    sided = [_one_sided(m) for m in {m for o in masters for m in o.data.materials} if m and m.use_backface_culling and (seen := look.outline(m)) and _even(seen[0])]
    master_tiles = _proof(masters, views, fit) if check else []
    for undo in sided:
        undo()
    stage("photographed the master")
    _, R, _, _ = look.extent(masters)

    # ---- one light copy for each different mesh
    over, laid = coat.photographs(paint[0]) if paint else {}, False
    linked, groups = {}, []
    for o in masters:
        linked.setdefault(o.data.name if o.data.users > 1 and not o.modifiers and not arm else o.name, []).append(o)
    spent = []
    for same, hi in zip(linked.values(), _solids([same[0] for same in linked.values()])):
        src = same[0]
        if arm and src.parent == arm and src.parent_type == "BONE":     # carried by one bone, so say so on its points. The copy is at rest, and the skin moves it once
            hi.vertex_groups.clear()
            hi.vertex_groups.new(name=src.parent_bone).add(list(range(len(hi.data.vertices))), 1., "REPLACE")
        _remember(hi.data)
        _sewn(hi)
        hi.matrix_world = stands(src)
        for kind, half in _by_kind(hi):
            split = _pieces(half)
            if half not in split:
                spent.append(half)
            for piece in split:
                line = _outline(piece)
                groups.append(dict(src=src, at=[stands(o) for o in same], hi=piece, kind="line" if line else kind, line=line, n=count(piece), movers=[movers.get(o.name) for o in same], names=[o.name for o in same],
                                   shaped=shapes.trim(piece.data, R * 1e-4 / max(1e-9, *piece.matrix_world.to_scale()))))
    bpy.data.batch_remove(spent)
    found = len(groups)
    if own := sorted({g["src"].name for g in groups if g["kind"] == "own"}):
        print("  see-through, so it keeps its own material and stays a part of its own: %s. Colour and alpha reach the game as plain values or pictures only" % ", ".join(own[:6]))
    master_tris, sheet = sum(g["n"] * len(g["at"]) for g in groups), None
    _once(groups, R)
    both = _outward([g for g in groups if not g["line"]], R)
    if not arm:
        groups = _alike(groups)
    stage("found %d pieces, %d of them different" % (found, len(groups)))

    # ---- what no eye can reach goes, then every part is thinned until it would start to show
    pixel = R * .002
    gone = []
    for g in groups:
        g["open"] = g["shaped"] or any(g["movers"])
    for g, seen, room in zip(groups, *_around(groups, R, pixel)):
        g["show"], g["room"] = max(x or 0 for x in seen) if cull and not g["line"] and not g["open"] else 1., room
        if cull and not g["line"] and not g["open"] and len(groups) > 1:
            here = [x != 0 for x in seen]
            gone += [n for n, x in zip(g["names"], here) if not x]
            for k in ("names", "movers") + (("at",) if any(here) else ()):
                g[k] = [v for v, x in zip(g[k], here) if x]
            g["hi"].matrix_world = g["at"][0]
    if gone:
        print("  %d parts are sealed inside the model where nobody can see them, so they stay out of the game file: %s" % (len(gone), ", ".join(sorted(set(gone))[:8])))
        bpy.data.batch_remove([g["hi"] for g in groups if not g["names"]])
        groups = [g for g in groups if g["names"]]
    lows = []
    for g in groups:
        lo = g["hi"].copy()
        lo.data = g["hi"].data.copy()
        lo.name = g["src"].name + " light"
        s.collection.objects.link(lo)
        lows.append(lo)
    bends = _bends(arm) if arm else []
    for g, lo in zip(groups, lows):
        _bend(lo, _posed(lo, bends))
    each = [len(g["at"]) for g in groups]
    most, round_ = budget or 160000, pixel * .3         # a wheel within a pixel of round still shows its corners. From about a third of one the eye takes it for round
    drift, need = fewest(lows, each, most, round_, [max(1, round_ / g["room"]) * (.35 + .65 * min(1, g["show"] / .3)) for g in groups])
    if drift > round_ * 1.05:
        print("  within %d triangles parts stray by up to %.1f pixels of a 1000-pixel picture. It would take %d for every one to look round" % (most, drift / pixel, need))
    if arm:
        for g, lo in zip(groups, lows):
            _weights(lo, g["hi"], arm)
    if quads:
        for g, lo in zip(groups, lows):
            if count(lo) > 300 and count(lo) < g["n"] and len(g["src"].vertex_groups) > 1 and not g["shaped"]:
                n, plain = count(lo), lo.data
                lo.data = g["hi"].data.copy()
                lighten(lo, int(n * 1.2), True)
                if arm:
                    _weights(lo, g["hi"], arm)
                if _drift(_shape(_posed(g["hi"], bends), _tris(g["hi"])), _posed(lo, bends), _tris(lo)) > max(drift, pixel) * 1.5:      # even loops are worth nothing where they eat a hem or a fingertip
                    lo.data = plain
    # A few small copies are cheaper melted into the rest, many big ones as one mesh placed many times. Each is one more thing to draw, which pays in a place, where most are out of sight
    role = limits.guess(np.ptp(np.concatenate([parts.points(o) for o in masters]), 0), len(arm.data.bones) if arm else 0)
    most = 4000 if role == "place" else 100000
    for g, lo in zip(groups, lows):
        g["many"] = len(g["at"]) > 3 and count(lo) * len(g["at"]) > most and not arm and not any(g["movers"]) and not g["shaped"]
    apart = sorted((g for g in groups if g["many"]), key=lambda g: len(g["at"]))
    while apart and sum(len(g["at"]) for g in apart) + sum(g["kind"] != "solid" for g in groups) + 1 > heavy["draws"]:       # never more to draw than it came with
        apart.pop()["many"] = False
    stage("made light copies")
    if cull:
        op = [lo for lo, g in zip(lows, groups) if g["kind"] == "solid" and len(g["at"]) == 1 and not g["open"]]
        before = sum(count(o) for o in op)
        if op and before < CULL_LIMIT:
            for o, h in zip(op, _unseen(op, R, pixel, both)):
                _drop(o, h)
            after = sum(count(o) for o in op)
            print("  cut %d triangles nobody could see (%d%%)" % (before - after, 100 * (before - after) / max(before, 1)))
    for lo, g in zip(lows, groups):
        g["lo"] = lo
    stage("cleared the insides")
    empty = [g for g in groups if not len(g["lo"].data.polygons)]
    groups = [g for g in groups if g not in empty]
    bpy.data.batch_remove([g[k] for g in empty for k in ("hi", "lo")])
    baked = [g for g in groups if g["kind"] == "solid"]

    # ---- few triangles that shade like the original's many. A part that is one colour all over needs no printing at all, only a cell of the sheet
    cells, soft, flat = {}, [], look.is_flat(masters)
    for g in groups:
        me, rich_ = g["lo"].data, g["hi"].data
        smooth, area, slot = np.empty(len(rich_.polygons), bool), np.empty(len(rich_.polygons), np.float32), np.empty(len(rich_.polygons), np.int32)
        rich_.polygons.foreach_get("use_smooth", smooth)
        rich_.polygons.foreach_get("area", area)
        rich_.polygons.foreach_get("material_index", slot)
        faceted = area[~smooth].sum() > area.sum() / 2      # planes that meet in hard edges stay so: printed into a picture, such an edge turns to stairs
        off = _shade(g["lo"], g["hi"], 3 if faceted else 20)
        if faceted:
            soft.append(g["lo"])                            # its planes are true as they stand, so no edge needs a cut
        if g["kind"] == "solid":
            look_ = {int(i): _plain(rich_.materials[i], flat) if i < len(rich_.materials) else None for i in np.unique(slot)}
            large = paint and max(g["hi"].dimensions) > R * (.012 if over else .04)         # paint needs a place of its own
            if all(look_.values()) and (flat or off < 9) and not large and (len(set(look_.values())) < 2 or _smeared(g["lo"], g["hi"], look_) < .004):
                slot = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get("material_index", slot)
                g["cells"] = [cells.setdefault(look_.get(i) or next(iter(look_.values())), len(cells)) for i in slot.tolist()]
            me.materials.clear()
        else:
            keep = next((u.name for u in me.uv_layers if u.active_render), None) if g["kind"] == "own" else None
            for name_ in [u.name for u in me.uv_layers if u.name != keep]:
                me.uv_layers.remove(me.uv_layers[name_])
            if keep:
                me.uv_layers[keep].name = "UVMap"
            else:
                me.uv_layers.new(name="UVMap")
    stage("shaded like the original")

    # ---- flatten what has a pattern onto one sheet, and keep a strip of cells for what has none
    printed, side, asked = [g for g in baked if "cells" not in g], 16, tex
    if not tex or not printed:
        skin = sum(float(_normals(parts.points(g["lo"])[_tris(g["lo"])])[1].sum()) / 2 for g in printed)
        tex = int(min(4096, max(512, 2 ** round(math.log2(max(math.sqrt(skin / .55) / pixel, 1)))))) if printed else 2 ** math.ceil(math.log2(side * max(2, math.ceil(math.sqrt(len(cells))))))
    stands = [[np.array(M @ g["at"][0].inverted()) for M in g["at"]] for g in groups]
    labs, dense, lows_ = [unfold.patches(g["lo"].data, crisp=g["lo"] not in soft) for g in printed], None, [g["lo"] for g in printed]

    def lay_out(tex, dense):
        """Share the sheet out: so many dots to a metre for each patch."""
        strip = math.ceil(len(cells) / (tex // side)) * side
        return unfold.flatten(lows_, tex, soft=soft, floor=strip / tex, labs=labs, dense=dense) if printed else 1.

    def room_for(dense):
        """The size of sheet that gives every patch what it asks for."""
        want = 0
        for o, lab, fine in zip(lows_, labs, dense):
            area = np.empty(len(o.data.polygons), np.float32)
            o.data.polygons.foreach_get("area", area)
            want += float((area * fine[lab] ** 2).sum())
        return int(min(4096, max(512, 2 ** round(math.log2(math.sqrt(want / .6))))))
    if over and printed:                    # a photograph of it was painted over: print each patch as finely as it was painted
        every = np.concatenate([parts.points(g["lo"])[_tris(g["lo"])] @ T[:3, :3].T + T[:3, 3] for g, ways in zip(groups, stands) for T in ways])
        over = {p: (photo, [coat.Shot(t, every) for t in taken]) for p, (photo, taken) in over.items()}
        pieces = []
        for lo, lab in zip(lows_, labs):
            t = _tris(lo)
            of = np.empty(len(t), np.int32)
            lo.data.loop_triangles.foreach_get("polygon_index", of)
            pieces.append((parts.points(lo)[t].astype(float), lab[of]))
        dense = coat.needs({p: shots for p, (_, shots) in over.items()}, pieces, [w for g, w in zip(groups, stands) if "cells" not in g and g["kind"] == "solid"])
        if dense and not asked:
            tex = max(tex, room_for(dense))
        stage("saw how finely it was painted")
    used = lay_out(tex, dense)
    print("  %d parts are one colour all over and take %d cells, %d are printed" % (len(baked) - len(printed), len(cells), len(printed)))
    stage("flattened")
    # ---- move the pairs apart and print every channel
    ims, slopes = {}, None
    if printed:
        own = _painted(printed)
        look.prepare_cycles()
        step = 2.2 * max(max(g["hi"].dimensions) for g in printed) + R * .2
        w = math.ceil(math.sqrt(len(printed)))
        temp, gap, corners = [], 0, 0
        for i, g in enumerate(printed):
            d = Vector(((i % w) * step, (i // w) * step, 0))
            reach = _strayed(g["lo"], g["hi"]) * 2 + R * .0003
            gap = max(gap, float(reach.max()))
            g["hi"].matrix_world = Matrix.Translation(d) @ g["hi"].matrix_world
            t = g["lo"].copy()
            t.data = g["lo"].data.copy()
            s.collection.objects.link(t)
            t.matrix_world = Matrix.Translation(d) @ t.matrix_world
            a = t.data.attributes.new("gde reach", "FLOAT", "POINT")
            a.data.foreach_set("value", reach.astype(np.float32))
            t.data.attributes.new("gde corner", "INT", "CORNER").data.foreach_set("value", np.arange(corners, corners + len(t.data.loops), dtype=np.int32))
            corners += len(t.data.loops)
            temp.append(t)
        target = parts.join(temp, "bake target")
        cage = target.copy()                # the same points, each pushed out just past the original there. One distance for all starts inside a thin wall, or beyond a tight bend
        cage.data = target.data.copy()
        s.collection.objects.link(cage)
        P, N, far = (np.empty(len(cage.data.vertices) * k, np.float32) for k in (3, 3, 1))
        cage.data.vertices.foreach_get("co", P)
        cage.data.vertices.foreach_get("normal", N)
        cage.data.attributes["gde reach"].data.foreach_get("value", far)
        cage.data.vertices.foreach_set("co", P + N * np.repeat(far, 3))         # joined parts stand in the world's own measure
        cage.data.update()
        cage.hide_render = True
        bm = bpy.data.materials.new("bake")
        if bm.node_tree is None:
            bm.use_nodes = True
        tn = bm.node_tree.nodes.new("ShaderNodeTexImage")
        bm.node_tree.nodes.active = tn
        target.data.materials.clear()
        target.data.materials.append(bm)
        target.data.polygons.foreach_set("material_index", np.zeros(len(target.data.polygons), np.int32))
        hidden = [o for o in s.objects if o.type in ("MESH", "LIGHT") and o is not target and o not in [g["hi"] for g in printed] and not o.hide_render]
        for o in hidden:
            o.hide_render = True
        bk = s.render.bake
        bk.use_selected_to_active, bk.use_clear, bk.margin_type = True, True, "EXTEND"
        bk.use_cage, bk.cage_object, bk.max_ray_distance = True, cage, gap * 2.5
        mats, bare = {m for g in printed for m in g["hi"].data.materials if m and m.node_tree}, None
        for g in printed:
            if not any(g["hi"].data.materials):
                if not bare:
                    bare = bpy.data.materials.new("bare")       # a new one is plain grey
                    if bare.node_tree is None:
                        bare.use_nodes = True
                    mats.add(bare)
                g["hi"].data.materials.clear()
                g["hi"].data.materials.append(bare)
        stays = _by_rest(mats)
        rich = [g["hi"] for g in printed]     # as one mesh: a bake searches every rich object for every texel, so fifty of them take fifty times as long
        for o in rich:
            if not o.data.users == 1:
                o.data = o.data.copy()
        rich = parts.join(rich, "rich") if len(rich) > 1 else rich[0]
        s.cycles.use_denoising = False
        s.render.use_persistent_data = True

        def sheets(tex, fine, channels, looks=4):
            """Print these channels onto the sheet as it's laid out now. fine: printed that much larger, then evened out: what is finer than a dot must average, not turn to noise."""
            out, bk.margin = {}, max(4, tex // 128)
            for ch in channels:
                im = _image("%s_%s" % (name, ch), tex * fine, (0, 0, 0, 0), data=ch != "color", deep=True)
                tn.image = im
                undo = [] if ch == "normal" else [_wire(m, ch, flat) for m in mats]
                s.cycles.samples = looks
                parts.only(target)
                rich.select_set(True)
                bpy.context.view_layer.objects.active = target
                look.processor(s, baking=True)
                bake(im, type="NORMAL" if ch == "normal" else "EMIT")
                for u in undo:
                    u()
                out[ch] = _px(im).reshape(tex, fine, tex, fine, 4).mean((1, 3))
                bpy.data.images.remove(im)
            return out
        # A proof first. A weave needs a fine print, a plain panel hardly any, and nobody can tell which is which before seeing them.
        # One look for each dot: a weave finer than the proof then shows up as noise, where an average of several would hide it
        corner = np.empty(len(target.data.loops), np.int32)
        target.data.attributes["gde corner"].data.foreach_get("value", corner)

        def spread(tex, dense):
            """Share the sheet out anew, on what gets printed as well."""
            used = lay_out(tex, dense)
            target.data.uv_layers[0].data.foreach_set("uv", np.concatenate([_loops(o.data)[0] for o in lows_])[corner].astype(np.float32).ravel())
            target.data.update()
            return used
        painted = dense
        for again in (True, False):
            draft = sheets(tex // (4 if again else 2), 1, ("normal", "color", "shine"), looks=1)
            asks, noise = unfold.worth(lows_, labs, [np.clip(draft[ch][..., :3], 0, 1) ** (1 / 2.2 if ch == "color" else 1) for ch in draft], 0 if paint and not over else 2)
            dense = [np.maximum(a, b) for a, b in zip(asks, painted)] if painted else asks
            dense = [np.maximum(d, fine) for d, fine in zip(dense, own)]        # a proof can only guess at what a finished picture already tells
            top = min(max(float(d.max()) for d in dense), 1.4 / pixel)
            dense = [np.clip(d, top / 12, top) for d in dense]
            if not again or noise < .002:
                break
            spread(tex, dense)              # the plain parts make room, so what was noise gets a finer look
        # A finished picture keeps its size, unless that was finer than anybody could see.
        kept = max((2 ** int(math.log2(max(size))) for size in heavy["images"] if min(size)), default=0)
        tex = asked or max(room_for(dense), min(kept, room_for([np.full_like(d, 1.4 / pixel) for d in dense])))
        pictures = 3 + any(_glows(m, flat) for m in mats)
        while not asked and tex > 1024 and pictures * tex ** 2 * 4 / 3e6 > max(heavy["memory"], limits.LIMITS["pc"][role][0]["memory"][0]):       # a sheet heavier than the original's, or than is light for such a thing, shows nothing more
            tex //= 2
        used = spread(tex, dense)
        stage("gave each part as much of a sheet of %d pixels as it needs" % tex)
        for ch, a in sheets(tex, 2 if tex <= 2048 else 1, ["normal", "color", "shine"] + ["glow"] * any(_glows(m, flat) for m in mats)).items():
            if ch == "shine":
                ims["rough"], ims["metal"] = (np.repeat(a[:, :, i:i + 1], 4, 2) for i in (0, 1))
            else:
                ims[ch] = a
        stage("printed " + ", ".join(ims))
        if paint:
            place, facing, part = _texels([g["lo"] for g in printed], tex)
            worn = np.abs(facing).sum(2) > .1
            skin = sum(float(_normals(parts.points(g["lo"])[_tris(g["lo"])])[1].sum()) / 2 for g in printed)
            dot = coat.spacing(place, math.sqrt(skin / max(worn.sum(), 1)))
            cam = s.camera and s.camera.data.type == "PERSP" and 2 * math.tan(s.camera.data.angle_x / 2) * (s.camera.matrix_world.translation - Vector(fit.mean(0))).length or None
            which, colours = coat.stuffs(ims, worn)
            tall, direct, lies, size = float(np.ptp(fit[:, 2])), None, None, None
            if over:
                straight, lies, size = coat.over(over, place, facing, worn, part, [w for g, w in zip(groups, stands) if "cells" not in g and g["kind"] == "solid"], which, colours)
            elif len(colours):
                every = np.concatenate([parts.points(g["lo"])[_tris(g["lo"])] @ T[:3, :3].T + T[:3, 3] for g, ways in zip(groups, stands) for T in ways])
                direct, lies = coat.straight(coat.cameras(paint[0], s.camera), every, which, colours, place, facing, tall)
            spots, lost = coat.plan(colours, *paint, lies=lies, only=bool(over))
            lost = [] if over else lost
            for i in lost:
                print('  %s, %d%% of it, shows nowhere clean in the picture, so it stays plain. Say where with --paint "%s=x,y,width,height"' % (
                    coat.tag(colours[i]), 100 * (which == i).sum() / worn.sum(), coat.tag(colours[i])))
            if spots:
                samples.show(os.path.join(folder, "paint.png"), {coat.tag(colours[i]): v for i, v in spots.items()})
            laid = bool(spots or direct or over)
            if laid:
                plain = ims["color"][..., :3].copy()
                deep = coat.lay(ims, which, colours, place, facing, spots, tall, dot, cam, direct, size)
                if over:                    # what the painter did with this very spot goes before anything grown
                    W, how, T = straight
                    ims["color"][..., :3] = np.clip(np.maximum(ims["color"][..., :3], 1e-4) ** (1 - W[..., None]) * np.maximum(plain * how, 1e-4) ** W[..., None], 0, 1)
                    deep = deep * (1 - W) + T * W
                    which = np.where(W > .05, np.maximum(which, 0), which)
                slopes = None if flat else coat.relief(deep, which, dot)
            stage("grew the paint")
        s.render.use_persistent_data = False
        stays()
        bk.use_cage, bk.cage_object = False, None
        bpy.data.objects.remove(cage)
        bpy.data.objects.remove(target)
        bpy.data.objects.remove(rich)
        if flat:
            ims.pop("normal", None)
        for o in hidden:
            o.hide_render = False
    bpy.data.batch_remove([g["hi"] for g in groups if g["kind"] != "solid" or "cells" in g])
    for g in groups:
        if "gde rest" in g["lo"].data.attributes:
            g["lo"].data.attributes.remove(g["lo"].data.attributes["gde rest"])

    across = tex // side
    strip = math.ceil(len(cells) / across) * side
    for g in [g for g in baked if "cells" in g]:
        me, at_ = g["lo"].data, np.repeat(np.array(g["cells"]), 3)
        for u in list(me.uv_layers):
            me.uv_layers.remove(u)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", (np.c_[at_ % across + .5, at_ // across + .5] * side / tex).astype(np.float32).ravel())
    if cells:                               # what is the same all over is written straight into its cell
        tone = np.array([(*c, r, m, *e) for c, r, m, e in cells], np.float32)
        for ch, v in dict(color=tone[:, :3], rough=tone[:, 3:4], metal=tone[:, 4:5], glow=tone[:, 5:8], normal=np.tile(np.float32([.5, .5, 1]), (len(cells), 1))).items():
            if ch not in ims:
                if ch in ("normal", "glow") and (ch == "normal" or not v.any()) or ch == "metal" and not v.any():
                    continue
                ims[ch] = np.zeros((tex, tex, 4), np.float32)
            for i in range(len(cells)):
                y, x = i // across * side, i % across * side
                ims[ch][y:y + side, x:x + side, :3] = v[i]

    # ---- put the light parts together
    body = bpy.data.materials.new(name)
    game, spare, faces = [], [], {}
    for g in groups:
        lo, src = g["lo"], g["src"]
        if g["kind"] != "own":
            coat_ = body
            if g["line"]:
                coat_ = _ink(g["line"])
            lo.data.materials.clear()
            lo.data.materials.append(coat_)
            lo.data.polygons.foreach_set("material_index", np.zeros(len(lo.data.polygons), np.int32))
        if g["many"] and not arm:
            lo.data.name = src.name
            for M in g["at"]:
                c = lo.copy()
                s.collection.objects.link(c)
                c.matrix_world = M
                game.append(c)
            spare.append(lo)
            g["lo"] = None
        else:
            extra = []
            for M in g["at"][1:]:
                c = lo.copy()
                c.data = lo.data.copy()
                s.collection.objects.link(c)
                c.matrix_world = M
                extra.append(c)
            g["copies"] = [lo] + extra
            whose.update({c.name: m for c, m in zip(g["copies"], g["movers"]) if m})
            faces.update({c.name: src for c in g["copies"] if g["shaped"]})
    bpy.data.batch_remove(spare)
    for kind in ("solid", "own", "line"):
        sets = {}
        for o in [o for g in groups if g["lo"] and g["kind"] == kind for o in g["copies"]]:
            sets.setdefault((whose.get(o.name), faces.get(o.name)), []).append(o)
        for (mover, face), one in sorted(sets.items(), key=lambda x: [y.name if y else "" for y in x[0]]):     # a face stays apart, so that only it pays for its shapes
            for o in one if face else ():
                shapes.turn(o.data, parts.placed(o))
            o = parts.join(one, (("" if face.name == name else name + " ") + face.name if face else mover["part"] if mover else name) + {"solid": "", "own": " see-through", "line": " outline"}[kind])
            o.data.name = o.name
            _ride(o, mover, stood)
            game.append(o)
            faces[o.name] = face
    main = next((o for o in game if o.name.startswith(name) and body in list(o.data.materials)), game[0])

    # ---- corner shadow, taken on the light model in place
    if baked:
        nt = body.node_tree or (setattr(body, "use_nodes", True) or body.node_tree)
        orm = np.ones((tex, tex, 4), np.float32)
        if printed and not flat:
            half = min(tex, max(tex // 2, 256))       # soft by nature: half the size is plenty, and four times as quick
            ao = _image(name + "_ao", half, (0, 0, 0, 0))
            nt.nodes.clear()
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image, nt.nodes.active = ao, tn
            hidden = [o for o in s.objects if o.type == "MESH" and o not in game and not o.hide_render]
            for o in hidden:
                o.hide_render = True
            s.render.bake.use_selected_to_active, s.cycles.samples = False, 32
            if s.world is None:
                s.world = bpy.data.worlds.new("World")
            s.world.light_settings.distance = R * .25
            bpy.context.view_layer.update()
            own, twins = {}, []             # one of each kind, poured together where they stand: every bake starts by taking in the whole scene
            for o in [main] + game:
                if body in list(o.data.materials) and o.data.name not in own:
                    own[o.data.name] = o
                    c = o.copy()
                    c.data, c.parent = o.data.copy(), None
                    c.modifiers.clear()
                    s.collection.objects.link(c)
                    c.matrix_world = o.matrix_world.copy()
                    twins.append(c)
                    o.hide_render = True
            bpy.context.view_layer.update()
            whole = parts.join(twins, "in place")
            parts.only(whole)
            s.render.bake.use_clear = True
            bake(ao, type="AO")
            bpy.data.objects.remove(whole)
            for o in hidden + list(own.values()):
                o.hide_render = False
            orm[:, :, 0] = np.kron(np.clip(_px(ao)[:, :, 0], 0, 1) ** .8, np.ones((tex // half, tex // half)))
            orm[:strip, :, 0] = 1
        if "normal" in ims:
            way = ims["normal"][:, :, :3] * 2 - 1
            bump = np.linalg.norm(way, axis=2, keepdims=True)
            ims["normal"][:, :, :3] = way / np.maximum(bump, 1e-6) / 2 + .5
            bump = bump[:, :, 0].clip(.3, 1)
            if slopes is not None:
                way = ims["normal"][:, :, :3] * 2 - 1
                way[:, :, :2] += slopes
                ims["normal"][:, :, :3] = way / np.linalg.norm(way, axis=2, keepdims=True) / 2 + .5
        else:
            bump = np.ones((tex, tex), np.float32)
        orm[:, :, 1] = np.clip(np.clip(ims["rough"][:, :, 0], .04, 1) ** 4 + 2 * (1 - bump) / bump, 0, 1) ** .25       # relief too fine for the sheet scatters light, so it becomes dullness
        orm[:, :, 2] = np.clip(ims["metal"][:, :, 0], 0, 1) if "metal" in ims else 0
        out = {}
        for k, data in (("color", False),) if flat else (("color", False), ("normal", True), ("orm", True), ("glow", False)):
            if k == "orm":
                a = orm
            elif k in ims:
                a = ims[k].copy()
            else:
                continue
            power = 1.
            if k == "color" and slopes is not None:         # a painter deepens the creases, and deeper is also richer
                deep = 1 - orm[:, :, :1]
                a[:, :, :3] = np.where(which[..., None] >= 0, np.maximum(a[:, :, :3], 1e-4) ** (1 + .45 * deep) * (1 - .12 * deep), a[:, :, :3])
            if k == "glow":
                power = float(max(1, a[:, :, :3].max()))
                a[:, :, :3] /= power
                if a[:, :, :3].max() < .01:
                    continue
                out["power"] = power
            a[:, :, 3] = 1
            im = _image("%s_%s_out" % (name, k), tex, data=data)
            if not data:        # the bake is linear light; a colour picture is stored as the eye sees it
                c = np.clip(a[:, :, :3], 0, 1)
                a[:, :, :3] = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
            _px(im, a)
            _store(im, os.path.join(folder, "textures", "%s_%s" % (name, k)), 95 if k == "normal" else 90)      # relief shows every blemish, the others don't
            out[k] = im
            if k == "color" and (printed or laid):      # a few plain cells show nothing
                sheet = im.filepath_raw
        body["both"] = both                 # thin sheets seen from behind too: cloth, leaves, hair
        _material(body, out, flat, masters)
        stage("printed corner shadow")
    for o in game:
        o["game"] = True
    if arm:
        arm.data.pose_position = old_pose or "POSE"
        for o in game:
            M = o.matrix_world.copy()
            o.parent = arm
            o.matrix_world = M
            m = o.modifiers.new("rig", "ARMATURE")
            m.object = arm

    # ---- export, lighter versions, collision
    path = os.path.join(folder, name + ".glb")
    rides = []
    for m in movers.values():               # each carrier with whatever carries it
        while m and m not in rides:
            rides.append(m)
            m = m.parent
    fittings = _fittings(masters, rides + ([arm] if arm else []))
    if fittings:
        print("  goes along: " + ", ".join(o.name.rsplit(".", 1)[0] if o.name[-3:].isdigit() else o.name for o in fittings[:12]))
    for o in game:
        if faces.get(o.name):
            shapes.give(o, faces[o.name])
    played = _export(path, game + rides + fittings + ([arm] if arm else []))
    n0 = sum(count(o) for o in game)
    sizes = [(os.path.basename(path), n0, os.path.getsize(path))]
    hidden = ()
    # What lies hidden uses up triangles that its cover needs, and a cover with few sinks into it. Only on the one fixed opaque mesh: a moving part, an instance or a room may be seen from somewhere else.
    fixed = len(game) == 1 and len(groups) > 1 and all(g["kind"] == "solid" and not g["open"] and not g["many"] for g in groups)
    if lods and cull and fixed and not arm and role != "place" and SMALL < n0 < CULL_LIMIT:
        hidden, = _unseen(game, R, pixel, both, distant=True)
        if len(hidden) < n0 / 10 and not _seams(game[0]):
            hidden = ()                         # too little to matter, and nothing to join
    if lods is ...:
        lods = (.45, .30 if len(hidden) else .15)
        if len(hidden):
            print("  something lies close under its surface, so the copy for far away keeps 30% of the triangles and not 15%, or it would show through")
    for i, k in enumerate(lods or ()):
        small, done, thinned = [], {}, []
        for o in game:
            c = o.copy()
            s.collection.objects.link(c)
            small.append(c)
            if o.data.name in done:         # copies stay copies
                c.data = done[o.data.name]
                continue
            c.data = done[o.data.name] = o.data.copy()
            if c.data.shape_keys:
                c.shape_key_clear()
            if count(c) > SMALL:
                thinned.append((c, o, [m for m in c.modifiers if m.show_viewport]))
                for m in thinned[-1][2]:
                    m.show_viewport = False
                target = max(k * count(c), SMALL)       # the share is of the full mesh, before any cuts
                if len(hidden) and n0 - len(hidden) >= target:
                    _drop(c, hidden)
                    _seams(c, weld=True)
                _bend(c, _posed(c, bends))
                _fewer(c, target / count(c))
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        new = [bpy.data.meshes.new_from_object(c.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg) for c, _, _ in thinned]
        for (c, o, others), me in zip(thinned, new):
            for x in [x for x in small if x.data == c.data]:
                x.data = me
            c.modifiers.remove(c.modifiers["fewer"])
            _unbend(c)
            for m in others:
                m.show_viewport = True
            _shade(c, o)
        for c, o in zip(small, game):
            if faces.get(o.name):
                shapes.give(c, faces[o.name])
        p = os.path.join(folder, "%s_lod%d.glb" % (name, i + 1))
        _export(p, small + rides + fittings + ([arm] if arm else []), shrink=2 ** (i + 1))
        sizes.append((os.path.basename(p), sum(count(o) for o in small), os.path.getsize(p)))
        bpy.data.batch_remove(small)
    if solid:
        pts = np.concatenate([parts.points(o) for o in game])
        hull = parts.hull(pts[np.random.default_rng(0).permutation(len(pts))[:4000]].tolist(), "UCX_" + name)
        lighten(hull, 60)
        _export(os.path.join(folder, name + "_collision.glb"), [hull])
        bpy.data.objects.remove(hull)

    stage("exported")
    # ---- keep both in one file, then judge the export itself
    for o in [o for o in masters]:
        _file(o, "master")
    for o in game:
        _file(o, "game")
    report = dict(name=name, master=dict(triangles=int(master_tris), **heavy), game_triangles=int(n0), texture=tex, sheet_used=round(float(used), 2),
                  materials=len({m for o in game for m in o.data.materials}), draws=sum(len({p.material_index for p in o.data.polygons}) for o in game), bones=len(arm.data.bones) if arm else 0,
                  clips=played, files=[dict(file=a, triangles=b, megabytes=round(c / 1e6, 2)) for a, b, c in sizes])
    for o in game:
        o.hide_render = True
        o.hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name + ".blend"), compress=True)      # before the check, which loads more
    if check:
        report.update(_check(folder, report, views, master_tiles, fit, sheet, laid))
    area = [float(_normals(parts.points(o)[_tris(o)])[1].sum()) for o in masters]
    bare = [(a, o.name) for a, o in zip(area, masters) if o.data.materials and all(_plain(m, flat) for m in o.data.materials)]
    todo = [] if report["clips"] else [wants.STILL]
    if not laid and (report.get("difference_percent", 0) > 2 or report.get("worst_percent", 0) > 25):
        todo.insert(0, wants.UNLIKE.format(share=report["difference_percent"], worst=report["worst_percent"], file=wants.typed(os.path.join(folder, "before-after.png"))))
    if not laid and not flat and sum(a for a, _ in bare) > .5 * sum(area):
        todo.append(wants.PLAIN.format(share=sum(a for a, _ in bare) / sum(area), names="one flat colour each, most of all " + ", ".join(n for _, n in sorted(bare, reverse=True)[:3]), file=wants.typed(door.opened)))
    return report, todo, {o.name for o in masters} - {n for g in groups for n in g["names"]}


def _ride(o, mover, stood):
    """Hang a part on what carries it, without moving it."""
    if mover:
        o.parent, o.matrix_parent_inverse = mover, stood.get(mover.name, mover.matrix_world).inverted()


def _grown(obs, movers):
    """A spark before it lights has no size, and nothing can be printed on it. Such things are taken from the moment they're largest: {name of the thing or of its carrier: where it stood}."""
    s, sets, stood = bpy.context.scene, {}, {}
    least = lambda *o: min(abs(v) for x in o for v in x.matrix_world.to_scale())
    for o in obs:
        c = movers.get(o.name)
        sets.setdefault(c.name if c else o.name, [c] if c else []).append(o)
    gone = {k: v for k, v in sets.items() if least(*v) < 1e-5}
    best = dict.fromkeys(gone, 1e-5)
    now, first, last = s.frame_current, s.frame_start, s.frame_end
    for f in np.unique(np.linspace(first, last, 25).round().astype(int)) if gone else ():
        s.frame_set(int(f))
        for k, v in gone.items():
            if (size := least(*v)) > best[k]:
                best[k] = size
                stood.update({o.name: o.matrix_world.copy() for o in v})
    if gone:
        s.frame_set(now)
    never = {o.name for v in gone.values() for o in v if o.name not in stood}
    if never:
        print("  %d parts never have any size, such as %s, so they stay out" % (len(never), ", ".join(sorted(never)[:4])))
    return stood, [o for o in obs if o.name not in never]


def _moves(o):
    a = o.animation_data
    return bool(a and (a.action or a.drivers or any(x.action for t in a.nla_tracks for x in t.strips)))      # several clips often wait on muted tracks


def _fittings(obs, keep):
    """What a game needs besides surfaces: the lamps that stand in the model, and the named points that things get attached to. Each stays with whatever carries it."""
    P = np.concatenate([parts.points(o) for o in obs if o.type == "MESH"])
    lo, hi = P.min(0), P.max(0)
    out = []
    for e in list(bpy.context.scene.objects):
        lamp = e.type == "LIGHT" and e.data.type in ("POINT", "SPOT")
        if e.get("stage") or e in keep or not (lamp or e.type == "EMPTY" and not e.children and e.instance_type == "NONE" and e.empty_display_type != "IMAGE"):
            continue
        at = np.array(e.matrix_world.translation)
        if (at < lo - (hi - lo) * .02).any() or (at > hi + (hi - lo) * .02).any():       # a photographer's lamp stands outside
            continue
        c, M, up = e.copy(), e.matrix_world.copy(), e.parent
        bpy.context.scene.collection.objects.link(c)
        while up and up not in keep:
            up = up.parent
        if up != e.parent:
            c.parent = up
            bpy.context.view_layer.update()
            c.matrix_world = M
        out.append(c)
    return out


def _carriers(obs):
    """What swings or turns by itself, without bones, keeps its own place to turn about. Returns {object name: an empty that moves as it did}."""
    made, out = {}, {}

    def stand_in(o):
        """An empty with the same place, parents and movement. A bone's own skeleton goes along itself."""
        if o not in made and o.type == "ARMATURE":
            made[o] = o
        if o not in made:
            e = made[o] = bpy.data.objects.new(o.name + " turns", None)
            bpy.context.scene.collection.objects.link(e)
            e["part"], e["stage"] = o.name, True
            if o.parent:
                e.parent = stand_in(o.parent)
                if e.parent == o.parent:
                    e.parent_type, e.parent_bone = o.parent_type, o.parent_bone
                e.matrix_parent_inverse = o.matrix_parent_inverse
            e.rotation_mode = o.rotation_mode
            for k in PLACE:
                setattr(e, k, getattr(o, k))
            if _moves(o):
                shapes.replay(o, e)
        return made[o]

    def carrier(o):
        while o and not (_moves(o) and o.type != "ARMATURE"):
            o = o.parent if o.parent_type != "BONE" else None
        return o and stand_in(o)
    for o in obs:
        c = carrier(o)
        if c:
            out[o.name] = c
    bpy.context.view_layer.update()
    return out


def _as_played(owners):
    """A game file takes whole actions. A strip that plays its own slower, later, backwards, again or only in part gets one that holds just what it plays, frame by frame."""
    curves = lambda action: [c for layer in action.layers for part in layer.strips for bag in part.channelbags for c in bag.fcurves]
    made = {}
    for strip, alone in [(s, len(t.strips) == 1) for o in owners for t in o.animation_data.nla_tracks for s in t.strips if s.action]:
        was, slot, first, last = strip.action, strip.action_slot, strip.action_frame_start, strip.action_frame_end
        start, long = strip.frame_start if alone else first, last - first
        how = first, last, start, strip.scale, strip.repeat, strip.use_reverse
        if long <= 0 or np.allclose(how, (*was.frame_range, first, 1, 1, False), atol=1e-4):
            continue
        if (was.name, how) not in made:
            after = np.r_[np.arange(0, long * strip.scale * strip.repeat - 1e-3), long * strip.scale * strip.repeat]
            at = after / strip.scale % long
            at[-1] = (strip.repeat % 1 or 1) * long
            at = last - at if strip.use_reverse else first + at
            now = made[was.name, how] = was.copy()
            now.use_frame_range = False
            for old, new in zip(curves(was), curves(now)):
                while new.modifiers:
                    new.modifiers.remove(new.modifiers[0])
                new.keyframe_points.clear()
                new.keyframe_points.add(len(at))
                new.keyframe_points.foreach_set("co", np.c_[start + after, [old.evaluate(x) for x in at]].astype(np.float32).ravel())
                new.keyframe_points.foreach_set("interpolation", np.ones(len(at), np.int32))        # straight from one to the next
                new.update()
        now = made[was.name, how]
        strip.action, strip.scale, strip.repeat, strip.use_reverse = now, 1, 1, False
        strip.action_slot = next((s for s in now.slots if slot and s.identifier == slot.identifier), strip.action_slot)
        strip.action_frame_start, strip.action_frame_end = now.frame_range
        if alone:
            strip.frame_start_ui = start
    for name in {name for name, _ in made}:
        was = bpy.data.actions[name]
        if was.users == was.use_fake_user:      # nothing plays it as it was, and left here it would go out as one more movement
            bpy.data.actions.remove(was)
            next(now for (old, _), now in made.items() if old == name).name = name


def _made_from(folder, asked):
    """What a copy in this folder comes from, for telling later whether it's still true: the model, every file that holds some of it, each with its fingerprint, and what was asked for.
    They're named from the folder, so that all of it can move together and nobody's own folders are named."""
    files = {near(revisions.shown(p), folder): mark(p) for p, opens in {door.opened: True, **drawn_on(door.opened)}.items() if opens}
    return dict(model=near(revisions.shown(door.opened), folder), files={p: known for p, known in files.items() if known}, asked=sorted(k for k, v in asked.items() if v))


def _credits(by, licence):
    """Who made it and what it may be used for, the way a game file says that: what the game file it's made from says of itself, and what somebody told. Nothing, where nobody said."""
    about = raw.File(Path(door.opened)).told.get("asset", {}) if door.opened.lower().endswith(door.GLTF) else {}
    more = about["extras"] if isinstance(about.get("extras"), dict) else {}
    said = {k: v for k, v in dict(more, copyright=about.get("copyright")).items() if v and isinstance(v, str)}
    under = said.get("license") or said.get("licence")
    if licence and under and licence != under:
        raise SystemExit("error: %s says it's under %s, and that stays with whatever is made of it. Leave out --licence, or change it in that file if it's wrong" % (os.path.basename(door.opened), under))
    who = said.get("author", "").split(", ") + [by]         # whoever made what this comes from stays its maker too
    said.update(author=", ".join(dict.fromkeys(filter(None, who))), license=under or licence)
    line = said.get("copyright") or ", ".join(filter(None, (said["author"], said["license"])))
    if not line:
        return {}
    print("goes into every file: " + line)
    return dict(copyright=line, extras={k: said[k] for k in ("author", "license", "source", "title") if said.get(k)})


def hand_over(folder, name, only=None, tris=None, tex=None, paint=None, writes=(), by=None, licence=None):
    """ship() for a file somebody else built: finds the model, its skeleton and whatever moves by itself. paint: pictures to take surfaces from, and "#rrggbb=x,y,width,height"
    where the search for a colour goes wrong, or "#rrggbb=none" to leave it plain. writes: every file this may write. by, licence: who made it and what it may be used for."""
    try:
        unharmed([bpy.path.abspath(x.filepath, library=x.library) for x in (*bpy.data.images, *bpy.data.libraries) if x.filepath], writes)        # packed or not, it may be the only one they have
    except RuntimeError as error:
        raise SystemExit("error: %s" % error)
    origin = _made_from(folder, dict(only=only, tris=tris, tex=tex, paint=paint))
    pictures, said = [p for p in paint or () if "=" not in p], dict(p.rsplit("=", 1) for p in paint or () if "=" in p)
    if said and not pictures:
        raise SystemExit("--paint needs the picture too: --paint design.png")
    obs = look.shown()
    if only:
        obs = [o for o in obs if door.named(o, only)]
    if not obs:
        raise SystemExit("nothing to make a game file from%s. It holds: %s" % (" among " + ", ".join(only) if only else "", ", ".join(o.name for o in bpy.data.objects)[:600]))
    credits = _credits(by, licence)
    arms = {}
    for o in obs:
        a = next((m.object for m in o.modifiers if m.type == "ARMATURE" and m.object), None) or (o.parent if o.parent and o.parent.type == "ARMATURE" else None)
        if a:
            arms.setdefault(a, []).append(o)
    if len(arms) > 1:
        raise SystemExit("it has %d skeletons, and a game file holds one. Run this once for each, with --only: %s" % (
            len(arms), "; ".join("%s carries %s" % (a.name, ", ".join(o.name for o in os_[:4])) for a, os_ in arms.items())))
    look.pictures(bpy.context.scene)
    door._choose_device()  # a builder may have chosen its own device after loading
    _as_played([o for o in (*bpy.context.scene.objects, *bpy.data.shape_keys) if o.animation_data])
    bpy.context.scene.frame_set(bpy.context.scene.frame_start)      # before that, a movement may not have begun, and whatever it carries is nowhere
    said = {n: None if box == "none" else tuple(int(float(v)) for v in box.split(",")) for n, box in said.items()}
    moving = any(_moves(o) for o in (*obs, *arms)) or bool(bpy.data.actions)
    with tempfile.TemporaryDirectory() as work:
        original = door.opened
        if moving and not original.lower().endswith((".blend", ".glb", ".gltf")):
            original = os.path.join(work, "original.blend")
            bpy.ops.wm.save_as_mainfile(filepath=original, copy=True)
        movers = _carriers(obs)
        stood, obs = _grown(obs, movers)
        report, todo, hidden = ship(folder, name, tris=tris, tex=tex, obs=obs, arm=next(iter(arms), None), movers=movers, paint=(pictures, said) if pictures else None, stood=stood)
        for made in writes:
            if credits and made.endswith(".glb"):
                _retell(made, lambda told: told["asset"].update(credits))
        if moving:
            saw = proof.played(original, os.path.join(folder, name + ".glb"), {o.name for o in obs} - hidden)
            if saw.gone and not only:
                todo.append(wants.GONE.format(names=", ".join(saw.gone)))
            if saw.paced:
                todo.append(wants.TIMING.format(names=", ".join("%s lasts %.3f s and was %.3f s" % (n, now, was) for n, was, now in saw.paced)))
            if saw.changing:
                todo.append(wants.CHANGING.format(names=", ".join(saw.changing[:5])))
            if saw.behind:
                clip, at, _, far = saw.behind[0]
                todo.append(wants.BEHIND.format(names=", ".join(f[2] for f in saw.behind[:5]), far="%.2g" % (far * 100), clip=clip, at=at, name=shlex.quote(clip)))
            elif saw.compared:
                print("played it beside the original: %d movement%s, and everything %sstays where it belongs" % (saw.compared, "s" * (saw.compared > 1), "else " * bool(saw.changing)))
            if saw.apart:
                print("not compared: the original plays everything at once, and the game file has movements that play one at a time, %s. Parts that belong to one movement need tracks of the same name" % ", ".join(saw.apart))
    more = ["%s %s where the original has %s" % (format(now, ","), what, format(was, ",")) for what, now, was in (
        ("triangles", report["game_triangles"], report["master"]["triangles"]), ("draws", report["draws"], report["master"]["draws"])) if now > was]
    if more:
        todo.insert(0, wants.HEAVIER.format(what=" and ".join(more)))
    report["faults"] = [x for x in todo if not x.startswith((wants.STILL[:30], "PAINT."))]        # what it lost, not what it never had
    with open(os.path.join(folder, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(dict(report, made_from=origin), f, indent=1)
    print("shipped:", json.dumps(report))
    print("\n".join(wants.left(todo)))


def _glows(m, flat):
    """Whether a material gives off light of its own. flat: see _plain."""
    kind, b, *_ = look.shows(m)
    if kind == "lit":
        return bool(b.inputs["Emission Strength"].links) or b.inputs["Emission Strength"].default_value > 0
    return kind == "drawn" and not flat


def _file(o, cname):
    c = bpy.data.collections.get(cname)
    if not c:
        c = bpy.data.collections.new(cname)
        bpy.context.scene.collection.children.link(c)
    for x in list(o.users_collection):
        x.objects.unlink(o)
    c.objects.link(o)


def _weights(lo, src, arm):
    """Give a light part its master's skin weights, at most four bones to a point."""
    from mathutils.kdtree import KDTree
    names = {b.name for b in arm.data.bones}
    vs = src.data.vertices
    if (len(vs) == len(lo.data.vertices) and [g.name for g in lo.vertex_groups] == [g.name for g in src.vertex_groups]
            and np.array_equal(parts.points(lo), parts.points(src))):
        return  # Identity correspondence. Don't dilute a rigid assignment at a touching joint.
    gi = {g.index: g.name for g in src.vertex_groups if g.name in names}
    lo.vertex_groups.clear()
    if not gi:
        return
    k = KDTree(len(vs))
    for i, v in enumerate(vs):
        k.insert(src.matrix_world @ v.co, i)
    k.balance()
    gs = {n: lo.vertex_groups.new(name=n) for n in gi.values()}
    for i, p in enumerate(parts.points(lo)):
        w = {}
        for _, j, d in k.find_n(Vector(p), 4):
            f = 1 / (d + 1e-5)
            for g in vs[j].groups:
                if g.group in gi:
                    w[gi[g.group]] = w.get(gi[g.group], 0) + g.weight * f
        top = sorted(w.items(), key=lambda x: -x[1])[:4]
        t = sum(x for _, x in top) or 1
        for n, x in top:
            if x / t > .01:
                gs[n].add([i], x / t, "REPLACE")


def _material(m, ims, flat, masters):
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out = N("ShaderNodeOutputMaterial")

    def tex(im):
        t = N("ShaderNodeTexImage")
        t.image = im
        return t
    c = tex(ims["color"])
    if flat:
        nt.links.new(c.outputs[0], out.inputs[0])       # drawn looks stay unlit
        return
    b = N("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    nt.links.new(c.outputs[0], b.inputs["Base Color"])
    sp = N("ShaderNodeSeparateColor")
    nt.links.new(tex(ims["orm"]).outputs[0], sp.inputs[0])
    nt.links.new(sp.outputs[1], b.inputs["Roughness"])
    nt.links.new(sp.outputs[2], b.inputs["Metallic"])
    nt.links.new(sp.outputs[0], _gltf_occlusion(nt).inputs[0])
    if "normal" in ims:
        nm = N("ShaderNodeNormalMap")
        nt.links.new(tex(ims["normal"]).outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if "glow" in ims:
        nt.links.new(tex(ims["glow"]).outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = ims["power"]


def _ink(tone):
    """Plain unlit colour, seen from one side only: what a game engine needs for an outline."""
    name = "ink %02x%02x%02x" % tuple(round(255 * min(max(c, 0), 1) ** (1 / 2.2)) for c in tone)
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        if m.node_tree is None:
            m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        c, o = nt.nodes.new("ShaderNodeRGB"), nt.nodes.new("ShaderNodeOutputMaterial")
        c.outputs[0].default_value = (*tone, 1)
        nt.links.new(c.outputs[0], o.inputs[0])
        m.use_backface_culling = True
    return m


def _outline(o):
    """The colour a part draws a cartoon's outline in, or None. Such a line is a shell in one plain colour around the model, of which only what faces away from you shows. Leaves it inside out, as games need it."""
    slots = np.empty(len(o.data.polygons), np.int32)
    o.data.polygons.foreach_get("material_index", slots)
    lines = {look.outline(o.data.materials[i]) if i < len(o.data.materials) else None for i in np.unique(slots).tolist()}
    tones = {x and _even(x[0]) for x in lines}
    if None in tones or len(tones) != 1:
        return None
    v, back = parts.points(o)[_tris(o)], next(iter(lines))[1]
    v = v - v.mean((0, 1))
    n, area = _normals(v)
    round_ = (np.einsum("ij,ij->i", v.mean(1), n) * area).sum() / max((np.linalg.norm(v.mean(1), axis=1) * area).sum(), 1e-30)      # 1 for a ball, -1 for one turned inside out, about 0 for a sheet
    closed = len(_edges(o.data)[0]) * 2 == len(o.data.loops)
    if (round_ < 0) == back or not closed and abs(round_) < .3:
        return None
    if back:
        o.data.flip_normals()
    return tones.pop()


def _one_sided(m):
    """Cycles draws both sides of everything; a game engine does not. Make it behave like the engine for the check. Returns the way back."""
    nt = m.node_tree
    o = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if not o or not o.inputs[0].links:
        return lambda: None
    s = o.inputs[0].links[0].from_socket
    mx, tr, ge = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(ge.outputs["Backfacing"], mx.inputs[0])
    nt.links.new(s, mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])

    def undo():
        nt.links.new(s, o.inputs[0])
        for n in (mx, tr, ge):
            nt.nodes.remove(n)
    return undo


def _standing(obs):
    """The way back to how these stand now. To save a game file Blender plays every clip they have, one after another. Afterwards whatever no clip in use holds is as the last one left it, such as a number that a
    smile follows or a flash that has gone out, and a part that hangs on another moving part is put where it was while that one still stood at the end of its own clip. Every file would be further off than the one before."""
    s = bpy.context.scene
    frame, subframe = s.frame_current, s.frame_subframe
    things = [x for o in obs for x in (o, *(o.pose.bones if o.pose else ()))]
    held = [(x, k, tuple(getattr(x, k))) for x in things for k in PLACE if hasattr(x, k)] + [(o, k, getattr(o, k)) for o in obs for k in ("hide_viewport", "hide_render")]
    held += [(k, "value", k.value) for o in obs if getattr(o.data, "shape_keys", None) for k in o.data.shape_keys.key_blocks]
    own = [(x, k, v) for x in things for k, v in x.items() if isinstance(v, (int, float))]

    def back():
        for x, k, v in held:
            setattr(x, k, v)
        for x, k, v in own:
            x[k] = v
        s.frame_set(frame, subframe=subframe)
    return back


def _export(path, obs, clips=True, shrink=1, colors="NONE"):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.hide_set(False)
        o.select_set(True)
    ims = {n.image for o in obs if o.type == "MESH" for m in o.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    with tempfile.TemporaryDirectory() as work:
        small = [(im, _smaller(im, shrink, os.path.join(work, str(i)))) for i, im in enumerate(ims) if shrink > 1 and min(im.size) >= 64 * shrink]      # a smaller one weighs nothing, and its colours would run together
        for im, c in small:
            im.user_remap(c)
        back = _standing(obs)
        try:
            bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_format="GLB", export_apply=False, export_yup=True, export_tangents=False,
                                      export_animations=clips, export_animation_mode="ACTIONS", export_current_frame=True, export_anim_slide_to_zero=True, export_skins=True, export_influence_nb=4, export_vertex_color=colors,
                                      export_image_format="AUTO", export_lights=True, export_import_convert_lighting_mode=scene.GLTF_LIGHTING, export_cameras=False)
        finally:
            for im, c in small:
                c.user_remap(im)
                bpy.data.images.remove(c)
            back()
    tracks = [(strip.action.name, t.name) for o in obs for block in (o, getattr(o.data, "shape_keys", None)) if block and block.animation_data
              for t in block.animation_data.nla_tracks for strip in t.strips if strip.action and len(t.strips) == 1 and not re.match(r"\[Action Stash\]|NlaTrack", t.name)]
    told = {action: name for action, name in tracks if len({n for a, n in tracks if a == action}) == 1}
    return _join_clips(path, told) if clips else []


def _retell(path, change, to=None):
    """Change what a GLB says about itself, and leave its data alone. change: takes the file's JSON, and returns False to leave the file as it is."""
    with open(path, "rb") as f:
        data = f.read()
    size = struct.unpack_from("<I", data, 12)[0]
    told = json.loads(data[20:20 + size])
    if change(told) is False:
        return told
    text = json.dumps(told, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = data[20 + size:]
    with open(to or path, "wb") as f:
        f.write(struct.pack("<4sIIII", b"glTF", 2, 20 + len(text) + len(rest), len(text), 0x4e4f534a) + text + rest)
    return told


def _join_clips(path, tracks, name="Play"):
    """Each part's share of a movement is an action with a name Blender made up. Shares on tracks of one name are one clip, and so are those nobody named, which play together in the scene.
    tracks: {action: track}. Returns what the clips are called."""
    def join(told):
        sets = {}
        for c in told.get("animations", []):
            said = c.get("name", "")
            sets.setdefault(tracks.get(said) or (None if re.fullmatch(r".*Action(\.\d{3})?", said) else said), []).append(c)
        out, loose = [], sets.pop(None, [])
        if loose:
            sets.setdefault(name if len(loose) > 1 or name in sets else loose[0]["name"], []).extend(loose)
        for said, clips in sets.items():
            moved = [(c["target"].get("node"), c["target"]["path"]) for a in clips for c in a["channels"]]
            if len(set(moved)) < len(moved):        # two ways to move one part can't play at once
                out += clips
                continue
            whole = dict(name=said, channels=[], samplers=[])
            for a in clips:
                n = len(whole["samplers"])
                whole["channels"] += [dict(c, sampler=c["sampler"] + n) for c in a["channels"]]
                whole["samplers"] += a["samplers"]
            out.append(whole)
        if out:
            told["animations"] = out
    return [c.get("name", "") for c in _retell(path, join).get("animations", [])]


def _still(path, to):
    """A copy that can't move."""
    _retell(path, lambda told: told.pop("animations", None), to)
    return to


@contextmanager
def _shipped(path):
    """The meshes of an exported file as it stands by itself, with everything else out of sight meanwhile."""
    was = {o: o.hide_render for o in bpy.context.scene.objects}
    for o in was:
        o.hide_render = True
    had, acts = set(bpy.data.objects), set(bpy.data.actions)
    ours = bpy.data.node_groups.get("glTF Material Output")     # the importer expects its own fuller group by this name
    if ours:
        ours.name = "ours"
    with tempfile.TemporaryDirectory() as work:         # without its clips it stands as the master stood, whatever it can do
        scene.import_gltf(_still(path, os.path.join(work, "still.glb")))
    theirs = bpy.data.node_groups.get("glTF Material Output")
    if theirs and ours:
        theirs.name = "theirs"
    if ours:
        ours.name = "glTF Material Output"
    new = [o for o in bpy.data.objects if o not in had]
    for o in new:
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    meshes = [o for o in new if o.type == "MESH" and not any(o.name in c.objects for c in bpy.data.collections if c.name.startswith("glTF_not"))]
    for m in {x for o in meshes for x in o.data.materials if x and x.node_tree}:
        if m.use_backface_culling:
            _one_sided(m)
    try:
        yield meshes
    finally:
        for o in new:
            bpy.data.objects.remove(o)
        for a in set(bpy.data.actions) - acts:
            bpy.data.actions.remove(a)
        for o, h in was.items():
            o.hide_render = h


def _proof(obs, views, fit, mode="color", size=None):
    """Pictures for the page that holds the two against each other. fit: the points that fill them, so that both are framed alike."""
    return look.tiles(obs, list(views), mode=mode, size=size or shipped.large(), samples=48 if mode == "color" else 12, clear=True, fit=fit)


def _check(folder, report, views, before, fit, sheet, newly):
    """Load the exported files, photograph them as the master was, and lay it all on a page."""
    full, *others = (os.path.join(folder, file["file"]) for file in report["files"])
    with _shipped(full) as meshes:
        after, mesh = _proof(meshes, views, fit), _proof(meshes, views, fit, "wires")
    lighter = []
    for path in others:
        with _shipped(path) as meshes:
            lighter.append([_proof(meshes, views[:1], fit, mode, shipped.middling())[0] for mode in ("color", "wires")])
    diff, worst = shipped.apart(before, after)
    spot = shipped.apart(shipped.outlines(before), shipped.outlines(after))[1] if newly else worst

    def sized(dots, wide):
        dots = look.resize(np.concatenate([dots[..., :3] * dots[..., 3:], dots[..., 3:]], 2), wide)
        return np.concatenate([dots[..., :3] / np.maximum(dots[..., 3:], 1e-4), dots[..., 3:]], 2).astype(np.float32)

    names = [v.capitalize() if isinstance(v, str) else "%g degrees round and %g up" % tuple(v) for v in views]
    page = os.path.join(folder, "before-after.png")
    shipped.page(page, report, names, before, after, mesh, spot, lighter, look.load(sheet, clear=True) if sheet else None, sized, newly)
    where = ", framed in the view " + names[spot[1]].lower() if spot[0] >= shipped.SEEN else ""
    print("the exported file differs from the master by %.1f%% on average across %d views, and by %.0f%% at its worst%s" % (diff * 100, len(views), worst[0] * 100, ". It has a new paint. Its outline differs by %.0f%% at its worst%s" % (spot[0] * 100, where) if newly else where))
    print("picture:", page)
    return dict(difference_percent=round(diff * 100, 2), worst_percent=round(worst[0] * 100, 1))
