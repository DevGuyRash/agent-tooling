"""Meshes: make one from points, join many into one, and read what they hold."""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Matrix
from mathutils.bvhtree import BVHTree
from .basics import rgb, turn


def only(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    return ob


def put(verts, faces, name="part", at=(0, 0, 0), turned=None, mat=None, bevel=0, seg=2, angle=40, bone=None, smooth=True, color=None):
    """Points and faces to an object. angle: edges sharper than this stay crisp. Everything below takes these too: mat (a material from
    make), or color alone for plain paint; bone, the bone it moves with; bevel; at and turned."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return _finish(ob, at, turned, mat, bevel, seg, angle, bone, smooth, color)


def _finish(ob, at=(0, 0, 0), turned=None, mat=None, bevel=0, seg=2, angle=40, bone=None, smooth=True, color=None):
    if bevel:
        bm = bmesh.new()            # straight on the mesh: going through the scene costs more with every object in it
        bm.from_mesh(ob.data)
        bm.normal_update()
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)]
        bmesh.ops.bevel(bm, geom=sharp, offset=bevel, offset_type="OFFSET", segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
        bm.to_mesh(ob.data)
        bm.free()
    me = ob.data
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), bool(smooth)))
    if smooth:
        me.set_sharp_from_angle(angle=math.radians(angle))
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = turn(turned), at
    me.transform(Matrix(M.tolist()))
    if color is not None and mat is None:
        from . import matter
        mat = bpy.data.materials.get("painted") or matter.painted()
    if mat:
        me.materials.clear()
        me.materials.append(mat)
        if mat.get("painted"):      # a material that shows painted colour needs some to show
            paint_points(ob, color if color is not None else "#9a958c")
    if bone:
        ob["bone"] = bone
    me.update()
    return ob


def points(ob):
    v = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", v)
    M = np.array(ob.matrix_world)
    return v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def hull(pts, name="hull", **kw):
    """The tightest solid round some points: rocks, gems, shards, quick housings."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
    bm.verts.index_update()
    v, f = [tuple(x.co) for x in bm.verts], [[x.index for x in y.verts] for y in bm.faces]
    bm.free()
    return put(v, f, name, **kw)


def paint_points(ob, C, rough=.5, metal=0., glow=0.):
    """Colour each point of a mesh, for use with a painted() material: one colour, or one for each point."""
    n = len(ob.data.vertices)
    C = rgb(C) if isinstance(C, str) else C
    for nm, v in (("Col", np.broadcast_to(C, (n, 3))), ("Surf", np.stack([np.broadcast_to(np.asarray(x, float), n) for x in (rough, metal, glow)], 1))):
        a = ob.data.color_attributes.get(nm) or ob.data.color_attributes.new(nm, "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.hstack([v, np.ones((n, 1))]).astype(np.float32).ravel())
    return ob


def placed(ob):
    """Where an object is now. Blender's own matrix_world lags until the scene updates; this does not."""
    return ob.matrix_world if ob.parent else ob.matrix_basis


FIELD = {"FLOAT": ("value", 1, "f4"), "INT": ("value", 1, "i4"), "INT8": ("value", 1, "i4"), "BOOLEAN": ("value", 1, "?"), "FLOAT2": ("vector", 2, "f4"), "FLOAT_VECTOR": ("vector", 3, "f4"),
         "BYTE_COLOR": ("color_srgb", 4, "f4"), "FLOAT_COLOR": ("color", 4, "f4"), "INT16_2D": ("value", 2, "i4"), "INT32_2D": ("value", 2, "i4"), "QUATERNION": ("value", 4, "f4"), "FLOAT4X4": ("value", 16, "f4")}


def _read(rows, what, wide=1, kind="i4"):
    a = np.empty(len(rows) * wide, kind)
    rows.foreach_get(what, a)
    return a


def _pour(obs):
    """What Blender's own join does, for a crowd: that one goes over the whole scene again for every object it takes in. False if these don't go together this way."""
    all_, kinds = [o.data for o in obs], {}
    for me in all_:
        for a in me.attributes:
            if not a.is_internal and a.name not in ("position", "material_index") and kinds.setdefault(a.name, (a.data_type, a.domain)) != (a.data_type, a.domain):
                return False
    if any(m.shape_keys for m in all_) or any(o.modifiers for o in obs) or any(t not in FIELD for t, _ in kinds.values()):
        return False
    parts = {"POINT": "vertices", "EDGE": "edges", "CORNER": "loops", "FACE": "polygons"}
    size = {k: [len(getattr(m, v)) for m in all_] for k, v in parts.items()}
    before = {k: np.r_[0, np.cumsum(v)] for k, v in size.items()}
    new = bpy.data.meshes.new(all_[0].name)
    for k, v in parts.items():
        getattr(new, v).add(int(before[k][-1]))

    def lay(rows, what, got, shift=None):
        a = np.concatenate([x + shift[i] if shift is not None else x for i, x in enumerate(got)])
        rows.foreach_set(what, a)
    lay(new.vertices, "co", [_read(m.vertices, "co", 3, "f4") for m in all_])
    lay(new.edges, "vertices", [_read(m.edges, "vertices", 2) for m in all_], before["POINT"])
    lay(new.polygons, "loop_start", [_read(m.polygons, "loop_start") for m in all_], before["CORNER"])
    lay(new.loops, "vertex_index", [_read(m.loops, "vertex_index") for m in all_], before["POINT"])
    lay(new.loops, "edge_index", [_read(m.loops, "edge_index") for m in all_], before["EDGE"])
    mats = list(dict.fromkeys(m for me in all_ for m in me.materials))
    for m in mats:
        new.materials.append(m)
    lay(new.polygons, "material_index", [np.array([mats.index(m) for m in me.materials] or [0])[_read(me.polygons, "material_index").clip(0, max(len(me.materials) - 1, 0))].astype("i4") for me in all_])
    for name, (kind, where) in kinds.items():
        what, wide, held = FIELD[kind]
        got = [(m.attributes.get(name), n) for m, n in zip(all_, size[where])]
        lay((new.attributes.get(name) or new.attributes.new(name, kind, where)).data, what, [_read(a.data, what, wide, held) if a else np.zeros(n * wide, held) for a, n in got])
    if all_[0].uv_layers.active:
        new.uv_layers.active = new.uv_layers[all_[0].uv_layers.active.name]
        for u in all_[0].uv_layers:
            new.uv_layers[u.name].active_render = u.active_render
    if all_[0].color_attributes.active_color_name:
        new.color_attributes.active_color_name = all_[0].color_attributes.active_color_name
    held = {}
    for o, first in zip(obs, before["POINT"]):
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices if names else ():
            for g in v.groups:
                if g.group in names:
                    held.setdefault((names[g.group], g.weight), []).append(int(first) + v.index)
    ob, named = obs[0], list(dict.fromkeys(g.name for o in obs for g in o.vertex_groups))
    ob.data, old = new, ob.data
    for name in named:                      # the names live on the mesh, so they come after it
        if name not in ob.vertex_groups:
            ob.vertex_groups.new(name=name)
    for (name, w), points in held.items():
        ob.vertex_groups[name].add(points, w, "REPLACE")
    new.update()
    bpy.data.batch_remove(obs[1:])
    if not old.users:
        bpy.data.meshes.remove(old)
    return True


def join(obs, name=None):
    """Several objects into one, keeping their materials."""
    obs = [o for o in obs if o]
    for o in obs:
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.transform(placed(o))
        o.matrix_world = Matrix()
    only(obs[0])
    if len(obs) > 1 and not (len(obs) > 40 and _pour(obs)):
        for o in obs:
            o.select_set(True)
        bpy.ops.object.join()
    if name:
        obs[0].name = name
    return obs[0]


def tree(ob):
    """A fast lookup of an object's finished surface, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    me = e.to_mesh()
    M = ob.matrix_world
    t = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    e.to_mesh_clear()
    return t


