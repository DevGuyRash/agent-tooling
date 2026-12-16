"""Mend: take in a model that already exists, say plainly what is wrong with it, and make it workable.

    old = adopt("ugly.glb", height=1.8)          # loads, cleans, stands it on the floor, prints what is wrong
    c = Clay(); c.mesh(old["body"]); c.ball(...)  # the old body is now a stroke like any other
    new = c.sculpt(240); new.chisel(...)          # ...and everything clay can do works on it

Keep what is right about a model (its idea, its proportions), and make the rest again.
"""
import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from . import parts


def _load(path):
    ext = os.path.splitext(path)[1].lower()
    had = set(bpy.data.objects)
    if ext in (".glb", ".gltf", ".vrm"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        op = getattr(bpy.ops.wm, "fbx_import", None)
        try:
            op(filepath=path)
        except Exception:
            bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=path)
    elif ext == ".blend":
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o and not o.users_collection:
                bpy.context.scene.collection.objects.link(o)
    else:
        raise ValueError("cannot read %s files" % ext)
    return [o for o in bpy.data.objects if o not in had]


def _maps(m, key):
    """The picture that drives one input of a material, the channel it uses, and the plain value behind it."""
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None
    plain = dict([("Base Color", (.5, .5, .5, 1)), ("Roughness", .6), ("Metallic", 0.)])[key]
    if not b:
        t = next((n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None) if m and m.node_tree else None
        return (t.image if t and key == "Base Color" else None), None, plain
    s, ch = b.inputs[key], None
    plain = s.default_value[:] if hasattr(s.default_value, "__len__") else s.default_value
    seen = 0
    while s.links and seen < 8:
        n, o = s.links[0].from_node, s.links[0].from_socket
        seen += 1
        if n.type == "TEX_IMAGE":
            return n.image, ch, plain
        if n.type in ("SEPARATE_COLOR", "SEPRGB"):
            ch = list(n.outputs).index(o)
        s = next((i for i in n.inputs if i.links and i.type in ("RGBA", "VALUE")), None)
        if s is None:
            break
    return None, None, plain


def adopt(source, height=None, turned=None, weld=None, quiet=False):
    """Take in an existing model: a file (glb, gltf, fbx, obj, stl, ply, usd, blend) or objects already here. Stands it upright on the
    floor at the origin, makes it `height` metres tall if given (turned, in degrees, sets it right if it lies down or faces away),
    welds split points, drops loose bits, turns faces outward, and prints what is wrong with it. Returns {name: object}. Its rig, if any, stays
    at rest under the key "arm"."""
    new = _load(os.path.abspath(source)) if isinstance(source, str) else list(source)
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    if arm:
        arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    obs = []
    for o in new:
        if o.type in ("CURVE", "SURFACE", "FONT", "META"):
            parts.only(o)
            bpy.ops.object.convert(target="MESH")
            o = bpy.context.view_layer.objects.active
        if o.type != "MESH" or any(c.name.startswith("glTF_not") for c in o.users_collection) or not len(o.data.polygons):
            continue
        obs.append(o)
    if not obs:
        raise ValueError("no mesh in it")
    deps = bpy.context.evaluated_depsgraph_get()
    notes, out = [], {}
    for o in obs:
        M = o.matrix_world.copy()
        keep = [m for m in o.modifiers if m.type == "ARMATURE"]
        for m in keep:
            m.show_viewport = False
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps) if len(o.modifiers) > len(keep) else o.data.copy()
        o.parent = None
        o.modifiers.clear()
        o.data = me
        o.matrix_world = Matrix()
        me.transform(M)
        if M.determinant() < 0:
            me.flip_normals()
    T = Matrix(parts.turn(turned).tolist()).to_4x4() if turned is not None else Matrix()
    for o in obs:
        o.data.transform(T)
    A = np.concatenate([parts.points(o) for o in obs])
    lo, hi = A.min(0), A.max(0)
    k = height / max(hi[2] - lo[2], 1e-9) if height else 1.
    T = Matrix.Scale(k, 4) @ Matrix.Translation(-Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])))
    size = (hi - lo) * k
    total = 0
    for o in obs:
        o.data.transform(T)
        out[o.name] = o
        r = _clean(o, (weld if weld is not None else float(size.max()) * 2e-5))
        total += r["tris"]
        notes.append((o, r))
    if arm:
        arm.matrix_world = T @ arm.matrix_world
        out["arm"] = arm
    if not quiet:
        _tell(notes, size, total, arm)
    bpy.context.view_layer.update()
    return out


def _clean(o, weld):
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    r = dict(tris=sum(len(f.verts) - 2 for f in bm.faces), points=len(bm.verts))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    r["split"] = r["points"] - len(bm.verts)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=weld)
    seen, twice = set(), []
    for f in bm.faces:
        key = tuple(sorted(v.index for v in f.verts))
        if key in seen:
            twice.append(f)
        seen.add(key)
    bmesh.ops.delete(bm, geom=twice, context="FACES")
    r["twice"] = len(twice)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    was = {f: f.normal.copy() for f in bm.faces}
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    r["flipped"] = sum(1 for f, n in was.items() if f.is_valid and f.normal.dot(n) < 0)
    if r["flipped"] > len(bm.faces) * .98:
        r["flipped"] = len(bm.faces)
    r["open"] = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    r["knot"] = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.to_mesh(me)
    bm.free()
    me.update()
    P = parts.points(o)
    me.calc_loop_triangles()
    F = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", F)
    F = F.reshape(-1, 3)
    from .clay import islands
    r["pieces"] = len(np.unique(islands(len(P), F)))
    v = P[F]
    e = np.stack([np.linalg.norm(v[:, i] - v[:, i - 1], axis=1) for i in range(3)], 1)
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    r["needles"] = int((e.max(1) ** 2 > 24 * np.maximum(a, 1e-15)).sum())
    n = n / np.maximum(a * 2, 1e-15)[:, None]
    E = np.sort(np.concatenate([F[:, [i, (i + 1) % 3]] for i in range(3)]), 1)
    key = E[:, 0].astype(np.int64) * len(P) + E[:, 1]
    order = np.argsort(key, kind="stable")
    same = np.flatnonzero(key[order][1:] == key[order][:-1])
    f = np.tile(np.arange(len(F)), 3)
    r["flat"] = int(((n[f[order[same]]] * n[f[order[same + 1]]]).sum(1) > .9998).sum())   # edges that shape nothing
    r["edges"] = max(len(same), 1)
    r["mats"] = [m.name for m in me.materials if m]
    r["uv"] = bool(me.uv_layers)
    r["size"] = np.ptp(P, 0)
    return r


def _tell(notes, size, total, arm):
    print("adopted: %d objects, %d triangles, %.2f x %.2f x %.2f m%s" % (len(notes), total, *size, ", with a rig of %d bones" % len(arm.data.bones) if arm else ""))
    ims, mats = set(), set()
    notes = sorted(notes, key=lambda x: -x[1]["tris"])
    if len(notes) > 24:
        print("  (the 24 heaviest)")
    for o, r in notes[:24]:
        say = []
        if r["pieces"] > 1:
            say.append("%d loose pieces" % r["pieces"])
        if r["flipped"]:
            say.append("%d faces were inside out" % r["flipped"])
        if r["twice"]:
            say.append("%d faces were doubled" % r["twice"])
        if r["open"]:
            say.append("%d open edges" % r["open"])
        if r["knot"]:
            say.append("%d edges shared by 3 or more faces" % r["knot"])
        if r["needles"] > r["tris"] * .05:
            say.append("%d%% needle triangles" % (100 * r["needles"] / max(r["tris"], 1)))
        if r["flat"] > r["edges"] * .25:
            say.append("%d%% of its edges shape nothing" % (100 * r["flat"] / r["edges"]))
        if not r["uv"]:
            say.append("no UVs")
        print("  %-24s %7d triangles  %.2f x %.2f x %.2f m  %s" % (o.name[:24], r["tris"], *r["size"], "; ".join(say) or "sound"))
    for o, r in notes:
        for m in o.data.materials:
            if m and m.node_tree:
                mats.add(m.name)
                ims |= {(n.image.name, n.image.size[0], n.image.size[1]) for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    print("  %d materials (each costs a draw call)%s" % (len(mats), "; pictures: " + ", ".join("%s %dx%d" % i for i in sorted(ims)) if ims else "; no pictures"))


def _tris(ob):
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    F, L, Q = np.empty(n * 3, np.int32), np.empty(n * 3, np.int32), np.empty(n, np.int32)
    me.loop_triangles.foreach_get("vertices", F)
    me.loop_triangles.foreach_get("loops", L)
    me.loop_triangles.foreach_get("polygon_index", Q)
    return parts.points(ob), F.reshape(-1, 3), L.reshape(-1, 3), Q


def _inside(P, A, B, C):
    """How much of each corner a point in a triangle is."""
    a, b, p = B - A, C - A, P - A
    aa, ab, bb, pa, pb = (a * a).sum(1), (a * b).sum(1), (b * b).sum(1), (p * a).sum(1), (p * b).sum(1)
    d = np.maximum(aa * bb - ab * ab, 1e-20)
    v, w = np.clip((bb * pa - ab * pb) / d, 0, 1), np.clip((aa * pb - ab * pa) / d, 0, 1)
    k = np.maximum(v + w, 1)
    return np.stack([1 - v / k - w / k, v / k, w / k], 1)


def surface(ob):
    """What an existing mesh looks like, readable at any place near it: fn(points) -> (colour, rough, metal), through its own pictures."""
    V, F, L, Q = _tris(ob)
    me = ob.data
    bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
    slot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", slot)
    slot = slot[Q]
    uv = None
    if me.uv_layers:
        uv = np.empty(len(me.loops) * 2, np.float32)
        (me.uv_layers.active or me.uv_layers[0]).data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
    col = None
    if me.color_attributes:
        a = me.color_attributes.active_color or me.color_attributes[0]
        col = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color", col)
        col = col.reshape(-1, 4)[:, :3]
        col = col[L] if a.domain == "CORNER" else col[F]
    px, rows = {}, []

    def pic(im):
        if im.name not in px:
            a = np.empty(im.size[0] * im.size[1] * im.channels, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(im.size[1], im.size[0], im.channels)[:, :, :3] if im.channels >= 3 else np.repeat(a.reshape(im.size[1], im.size[0], im.channels)[:, :, :1], 3, 2)
            if im.colorspace_settings.name.startswith("sRGB") and not im.is_float:
                a = np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4)
            px[im.name] = a
        return px[im.name]
    for m in list(me.materials) or [None]:
        rows.append([_maps(m, k) if m else (None, None, d) for k, d in (("Base Color", (.5, .5, .5, 1)), ("Roughness", .6), ("Metallic", 0.))])
    last = {}

    def read(P):
        key = (len(P), float(P[:64].sum()), float(P[-64:].sum()))
        if key in last:
            return last[key]
        hit = np.array([(*h[0], h[2]) if (h := bvh.find_nearest(Vector(p)))[0] is not None else (*p, 0) for p in P])
        t = hit[:, 3].astype(int)
        b = _inside(hit[:, :3], V[F[t, 0]], V[F[t, 1]], V[F[t, 2]])
        C, R, M = np.zeros((len(P), 3)), np.zeros(len(P)), np.zeros(len(P))
        st = (uv[L[t]] * b[:, :, None]).sum(1) if uv is not None else np.zeros((len(P), 2))
        for s in np.unique(slot[t]):
            on = slot[t] == s
            for i, (im, ch, plain) in enumerate(rows[min(s, len(rows) - 1)]):
                if im is not None and im.size[0] and uv is not None:
                    a = pic(im)
                    x = np.mod(st[on, 0], 1) * a.shape[1] - .5
                    y = np.mod(st[on, 1], 1) * a.shape[0] - .5
                    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
                    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
                    g = lambda yy, xx: a[np.mod(yy, a.shape[0]), np.mod(xx, a.shape[1])]
                    v = (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy
                    v = v if i == 0 else v[:, ch if ch is not None else 1]
                else:
                    v = np.asarray(plain)[:3] if i == 0 else plain
                    if i == 0 and col is not None and np.ptp(col) > .01:
                        v = (col[t[on]] * b[on][:, :, None]).sum(1)
                (C, R, M)[i][on] = v
        last.clear()
        last[key] = (C, R, M)
        return last[key]
    return read


def _sound(V, F):
    """One closed piece that faces outward and does not run through itself."""
    from .clay import islands
    E = np.sort(np.concatenate([F[:, [i, (i + 1) % 3]] for i in range(3)]), 1)
    if (np.unique(E[:, 0].astype(np.int64) * len(V) + E[:, 1], return_counts=True)[1] != 2).any() or np.ptp(islands(len(V), F)):
        return False
    if (V[F[:, 0]] * np.cross(V[F[:, 1]], V[F[:, 2]])).sum() <= 0:
        return False
    t = BVHTree.FromPolygons(V.tolist(), F.tolist())
    f = F.tolist()
    return not any(a < b and not set(f[a]) & set(f[b]) for a, b in t.overlap(t))


def _shut(ob, sheet, cells=200):
    """One closed skin round an object: holes filled, sheets thickened, inner walls and overlaps gone."""
    o = bpy.data.objects.new("shut", ob.data.copy())
    bpy.context.scene.collection.objects.link(o)
    o.matrix_world = parts.placed(ob)
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix()
    size = float(np.ptp(parts.points(o), 0).max())
    voxel = size / cells
    thick = sheet or voxel * 2.5
    V, F, _, _ = _tris(o)
    if len(F) < 60000 and _sound(V, F):
        bpy.data.objects.remove(o)
        return V, F, voxel
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=size * 1e-5)
    # a hole that a small patch can close is a hole; an edge that runs round most of a piece is the rim of a sheet
    bm.faces.index_update()
    left, sheets = set(bm.faces), []
    while left:
        piece, todo = [], [left.pop()]
        while todo:
            f = todo.pop()
            piece.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g in left:
                        left.discard(g)
                        todo.append(g)
        rim = [e for f in piece for e in f.edges if len(e.link_faces) == 1]
        if rim:
            area, length = sum(f.calc_area() for f in piece), sum(e.calc_length() for e in rim)
            if length ** 2 / (4 * math.pi) > area * .45:
                sheets += piece
            else:
                bmesh.ops.holes_fill(bm, edges=rim, sides=0)
    if sheets:
        sheets = [f for f in sheets if f.is_valid]
        bmesh.ops.solidify(bm, geom=sheets, thickness=thick)
        print("  %s: %d faces were thin sheets; given %.1f mm" % (ob.name, len(sheets), thick * 1000))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    parts.only(o)
    o.data.remesh_voxel_size, o.data.remesh_voxel_adaptivity = voxel, 0
    o.data.use_remesh_fix_poles = o.data.use_remesh_preserve_volume = False      # both can fold faces over at a sharp corner
    bpy.ops.object.voxel_remesh()
    P, F, _, _ = _tris(o)
    bpy.data.objects.remove(o)
    if not len(F):
        raise ValueError("%s has no inside to fill" % ob.name)
    return P, F, voxel


def solid_field(ob, sheet=None):
    """(distance function, low corner, high corner, looks) for an existing mesh. Clay.mesh uses it."""
    V, F, h = _shut(ob, sheet)
    bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for i in range(3):
        a, b = V[F[:, (i + 1) % 3]] - V[F[:, i]], V[F[:, (i + 2) % 3]] - V[F[:, i]]
        ang = np.arccos(np.clip((a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-20), -1, 1))
        w = n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None] * ang[:, None]
        for x in range(3):
            N[:, x] += np.bincount(F[:, i], w[:, x], len(V))

    # which side of the skin a point is on is only certain when the normal suits the place it is nearest to:
    # the face's own inside a face, both faces' on an edge, all of them, by angle, at a corner
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None]
    ed = np.sort(np.concatenate([F[:, [(i + 1) % 3, (i + 2) % 3]] for i in range(3)]), 1)      # the edge across from corner i
    _, ed = np.unique(ed[:, 0].astype(np.int64) * len(V) + ed[:, 1], return_inverse=True)
    ed = ed.reshape(-1)
    EN = np.stack([np.bincount(ed, np.tile(n[:, x], 3)) for x in range(3)], 1)
    ed = ed.reshape(3, -1).T

    def exact(P):
        r = [bvh.find_nearest(Vector(p)) for p in P]
        q = np.array([x[0] for x in r])
        t = np.array([x[2] for x in r])
        b = _inside(q, V[F[t, 0]], V[F[t, 1]], V[F[t, 2]])
        none = b < 1e-3
        k = none.sum(1)
        M = n[t].copy()
        e, c = k == 1, k >= 2
        M[e] = EN[ed[t[e], none[e].argmax(1)]]
        M[c] = N[F[t[c], b[c].argmax(1)]]
        return np.linalg.norm(P - q, axis=1) * np.where(((P - q) * M).sum(1) < 0, -1, 1)
    rays = [Vector(v).normalized() for v in ((.13, .21, .97), (.9, -.3, .2), (-.4, .8, -.3))]
    lo, hi = V.min(0), V.max(0)
    size = (hi - lo).max()
    grids = []

    def sure(X, G):
        """A fold in a broken mesh can fool the normals; a point that is truly inside also crosses the skin an odd number of times."""
        for i in np.flatnonzero(G < 0):
            votes = 0
            for d in rays:
                p, c = Vector(X[i]), 0
                while c < 64:
                    h = bvh.ray_cast(p, d)[0]
                    if h is None:
                        break
                    c, p = c + 1, h + d * float(size) * 1e-6
                votes += c % 2
            if votes < 2:
                G[i] = -G[i]
        return G

    def look(P, upto):
        d = np.empty(len(P))
        todo = np.ones(len(P), bool)
        for G, o, H in grids[:upto][::-1]:
            g = np.clip((P[todo] - o) / H, 0, np.array(G.shape) - 1.001)
            i = g.astype(int)
            f = g - i
            v = 0
            for c in range(8):
                c = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
                v = v + G[tuple((i + c).T)] * np.prod(np.where(c, f, 1 - f), 1)
            d[todo] = v
            break
        return d
    for H in (size / 26, size / 80):       # coarse everywhere, then finer only near the skin
        o = lo - 3 * H - size * .06
        k = np.ceil((hi + 3 * H + size * .06 - o) / H).astype(int) + 1
        X = o + np.stack(np.meshgrid(*[np.arange(x) for x in k], indexing="ij"), -1).reshape(-1, 3) * H
        if not grids:
            G = sure(X, exact(X))
        else:
            G = look(X, 1)
            near = np.abs(G) < grids[0][2] * 1.6
            G[near] = exact(X[near])
        grids.append((G.reshape(k), o, H))

    def field(P):
        d = look(P, 2)
        near = np.abs(d) < grids[1][2] * 1.4
        if near.any():
            d[near] = exact(P[near])
        return d, None
    read = surface(ob)
    looks = dict(color=lambda P, N: read(P)[0], rough=lambda P, N: read(P)[1], metal=lambda P, N: read(P)[2])
    return field, lo, hi, looks


def inherit(new, old, arm):
    """Give a remade part the skin weights of the old one it replaces, so an adopted rig and its clips still drive it."""
    from .game import _weights
    _weights(new, old, arm)
    M = new.matrix_world.copy()
    new.parent = arm
    new.matrix_world = M
    m = new.modifiers.new("rig", "ARMATURE")
    m.object = arm
    return new
