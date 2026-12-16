"""Parts: made things with true edges: housings, pipes, bolts, plates, ropes, crystals, fur.

Every maker returns a Blender object and takes at=, turned=(degrees x,y,z), mat=, name= and bone=.
Edges come rounded, because a knife-sharp edge catches no light.
"""
import math
import random
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from .clay import PLANES, mix, outline, rgb, spline, turn, ramp


# ---------------------------------------------------------------- basics
def only(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    return ob


def apply(ob):
    """Make the object's modifiers real."""
    only(ob)
    for m in list(ob.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except RuntimeError as e:
            print("could not apply", m.name, "on", ob.name, e)
            ob.modifiers.remove(m)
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


def fillet(pts, r, n=4, closed=True):
    """Round every corner of a 2D outline by r."""
    P = [np.asarray(p, float)[:2] for p in pts]
    out = []
    for i, p in enumerate(P):
        if not closed and i in (0, len(P) - 1):
            out.append(p)
            continue
        a, b = P[i - 1] - p, P[(i + 1) % len(P)] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if min(la, lb) < 1e-9:
            continue
        k = min(r, la * .48, lb * .48)
        p0, p1 = p + a / la * k, p + b / lb * k
        if abs(np.cross(np.append(a / la, 0), np.append(b / lb, 0))[2]) < .02:
            out.append(p)
            continue
        for t in np.linspace(0, 1, n + 1):
            out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * p + t * t * p1)
    return np.array(out)


# ---------------------------------------------------------------- makers
def block(size, at=(0, 0, 0), turned=None, bevel=None, taper=(1, 1), name="block", **kw):
    """A box with rounded edges. taper scales its top in x and y."""
    x, y, z = np.asarray(np.broadcast_to(size, 3), float) / 2
    v = [(sx * x * (taper[0] if s else 1), sy * y * (taper[1] if s else 1), z if s else -z) for s in (0, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    return put(v, f, name, at, turned, bevel=min(x, y, z) * .16 if bevel is None else bevel, **kw)


def lathe(profile, at=(0, 0, 0), turned=None, seg=64, soft=0, smooth=False, axis=None, name="lathe", **kw):
    """Spin a list of (radius, height) about Z: bottles, wheels, knobs, barrels, flanges.
    soft rounds the profile's corners; smooth=True runs a curve through the points.
    axis points it somewhere other than up."""
    p = np.maximum(np.asarray(profile, float), (0, -1e9))
    if soft:
        p = fillet(p, soft, closed=False)
    if smooth:
        p = np.maximum(spline(p, 8), (0, -1e9))
    v, rings = [], []
    for r, z in p:
        if r < 1e-7:
            rings.append([len(v)] * seg)
            v.append((0, 0, z))
        else:
            rings.append(list(range(len(v), len(v) + seg)))
            v += [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    f = []
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            q = [a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]]
            q = [x for j, x in enumerate(q) if x != q[j - 1]]
            if len(q) > 2:
                f.append(q)
    loop = np.allclose(p[0], p[-1])
    if not loop:
        for r in (rings[0][::-1], rings[-1]):
            if len(set(r)) > 2:
                f.append(r)
    ob = put(v, f, name, at, turned if axis is None else aim(axis), **kw)
    if loop:
        weld(ob)
    return ob


def aim(d, up=(0, 0, 1)):
    """The turn that points an object's Z along d."""
    z = np.asarray(d, float) / np.linalg.norm(d)
    u = np.asarray(up, float)
    if abs(z @ u) > .999:
        u = np.array([0, 1., 0])
    x = np.cross(u, z)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], 1)


def weld(ob, d=1e-5):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def plate(shape, thick, plane="front", at=(0, 0, 0), turned=None, holes=(), bevel=None, seg=3, smooth=False, name="plate", **kw):
    """An outline cut from sheet, with holes and rounded rims: panels, brackets, gears, letters, blades.
    shape and holes are lists of points or SVG path strings."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    bevel = thick * .12 if bevel is None else bevel
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = max(thick / 2 - bevel, 0), bevel, seg - 1, -bevel
    for s in [shape, *holes]:
        pts = outline(s, smooth)
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        sp.points.foreach_set("co", np.hstack([pts, np.zeros((len(pts), 1)), np.ones((len(pts), 1))]).ravel())
        sp.use_cyclic_u = True
    tmp = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    weld(ob, thick * 1e-3)
    return _finish(ob, at, turn(turned) @ (PLANES[plane] if isinstance(plane, str) else np.asarray(plane, float)), **kw)


def sweep(path, r=.01, section=None, smooth=True, steps=6, seg=14, up=None, twist=0, closed=False, caps=True, name="sweep", **kw):
    """Run a section along a path: pipes, cables, straps, rails, frames, tentacles.
    r is one radius or one for each point. section is an outline in (across, up) units multiplied by r."""
    P = np.asarray(path, float)
    R = np.broadcast_to(np.asarray(r, float), len(P)) if np.ndim(r) == 0 or len(r) == len(P) else np.interp(np.linspace(0, 1, len(P)), np.linspace(0, 1, len(r)), r)
    if smooth and len(P) > 2:
        P, R = spline(P, steps, closed=closed, extra=list(R) if not closed else None) if not closed else (spline(P, steps, closed=True), np.full(len(P) * steps, R[0]))
        R = np.asarray(R).ravel()[:len(P)]
    if section is None:
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        sec = np.stack([np.cos(a), np.sin(a)], 1)
    else:
        sec = outline(section, False)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1), 1e-12)[:, None]
    u = np.asarray(up, float) if up is not None else np.array([0, 0, 1.]) if abs(T[0][2]) < .9 else np.array([0, -1., 0])
    V, f, k = [], [], len(sec)
    side = None
    for i, (p, t) in enumerate(zip(P, T)):
        if up is not None or side is None:
            s = np.cross(t, u)
            s = s if np.linalg.norm(s) > 1e-6 else np.cross(t, u[[1, 2, 0]])
        else:
            s = side - t * (side @ t)
        side = s / np.linalg.norm(s)
        v = np.cross(side, t)
        a = math.radians(twist) * i / max(len(P) - 1, 1)
        c, d = math.cos(a), math.sin(a)
        q = sec @ np.array([[c, d], [-d, c]]) * R[i]
        V.append(p + q[:, :1] * side + q[:, 1:] * v)
    n = len(P)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        f += [(i * k + a, i * k + (a + 1) % k, j * k + (a + 1) % k, j * k + a) for a in range(k)]
    if caps and not closed:
        f += [tuple(range(k))[::-1], tuple(range((n - 1) * k, n * k))]
    return put(np.concatenate(V), f, name, **kw)


def helix(r, height, turns, n=24, at=(0, 0, 0), axis=(0, 0, 1)):
    """The path of a spring, a thread or a winding."""
    t = np.linspace(0, 1, int(abs(turns) * n) + 1)
    a = t * turns * 2 * math.pi
    return np.stack([r * np.cos(a), r * np.sin(a), (t - .5) * height], 1) @ aim(axis).T + at


def hang(a, b, sag, n=16):
    """The path of a cable or cloth edge hanging from a to b."""
    a, b, t = np.asarray(a, float), np.asarray(b, float), np.linspace(0, 1, n)[:, None]
    return a + (b - a) * t - np.array([0, 0, 1.]) * 4 * sag * t * (1 - t)


def rope(path, r, strands=3, pitch=None, smooth=True, **kw):
    """A laid rope: strands wound round each other."""
    P = spline(path, 10) if smooth and len(path) > 2 else np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    pitch = pitch or r * 7
    n = max(8, int(L[-1] / pitch * 10))
    s = np.linspace(0, L[-1], n)
    P = np.stack([np.interp(s, L, P[:, i]) for i in range(3)], 1)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    side, frames = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < .9 else (0, 1, 0)), []
    for t in T:
        side = side - t * (side @ t)
        side /= np.linalg.norm(side)
        frames.append((side, np.cross(t, side)))
    obs = []
    for k in range(strands):
        a = s / pitch * 2 * math.pi + k * 2 * math.pi / strands
        Q = P + np.array([(f[0] * math.cos(x) + f[1] * math.sin(x)) * r * .5 for f, x in zip(frames, a)])
        obs.append(sweep(Q, r * .54, smooth=False, seg=7, **kw))
    return join(obs, kw.get("name", "rope"))


def bolt(at, normal=(0, 0, 1), r=.01, kind="hex", sink=.15, **kw):
    """A fastener: "hex", "dome", "flat" or "socket". It sits a little into the surface, so it never floats."""
    h = r * {"hex": .8, "dome": .7, "flat": .3, "socket": .9}[kind]
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    at = np.asarray(at, float) - n * h * sink
    if kind == "hex":
        hx = put([(r * math.cos(a), r * math.sin(a), z) for z in (0, h) for a in np.arange(6) * math.pi / 3],
                 [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)], "bolt", at, aim(n), bevel=r * .12, **kw)
        return join([hx, lathe([(0, 0), (r * 1.35, 0), (r * 1.35, h * .25), (0, h * .25)], at, aim(n), seg=20, **kw)], "bolt")
    if kind == "socket":
        return lathe([(0, 0), (r, 0), (r, h), (r * .55, h), (r * .5, h * .5), (0, h * .5)], at, aim(n), seg=20, soft=r * .08, name="bolt", **kw)
    if kind == "flat":
        return lathe([(0, 0), (r, 0), (r, h), (0, h)], at, aim(n), seg=20, soft=r * .1, name="bolt", **kw)
    return lathe([(r, 0), (r * .95, h * .35), (r * .7, h * .75), (r * .35, h * .95), (0, h)], at, aim(n), seg=20, name="bolt", **kw)


def rock(size=1., at=(0, 0, 0), seed=0, points_=26, chips=.0, name="rock", **kw):
    """A stone with flat broken faces. size may be (x,y,z)."""
    rnd = np.random.default_rng(seed)
    p = rnd.normal(size=(points_, 3))
    p /= np.linalg.norm(p, axis=1)[:, None]
    p = p * rnd.uniform(.8, 1.05, (points_, 1)) * np.broadcast_to(size, 3) / 2
    return hull(p, at=at, name=name, bevel=chips, seg=1, angle=12, **kw)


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


def crystal(base, tip, r, sides=6, seed=0, shoulder=.72, name="crystal", **kw):
    """A pointed crystal from base to tip."""
    rnd = random.Random(seed)
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    L, pts = np.linalg.norm(tip - base), []
    for z, k in ((0, .78), (L * .3, 1), (L * shoulder, .8)):
        for i in range(sides):
            a = (i + rnd.uniform(-.2, .2)) / sides * 2 * math.pi
            pts.append((r * k * math.cos(a), r * k * math.sin(a), z + rnd.uniform(-.06, .06) * L * (z > 0)))
    pts.append((rnd.uniform(-.2, .2) * r, rnd.uniform(-.2, .2) * r, L))
    return hull(pts, name, at=base, turned=aim(tip - base), angle=8, **kw)


def shard(base, tip, width, thick=.4, face=(0, -1, 0), belly=.35, color=None, tip_color=None, name="shard", mat=None, **kw):
    """A flat jagged splinter: fur drawn as spikes, icicles, feathers, torn cloth, leaves, flames.
    face is the way its broad side looks. belly is where along it is widest."""
    base, tip = np.asarray(base, float), np.asarray(tip, float)
    z = (tip - base) / np.linalg.norm(tip - base)
    x = np.cross(np.asarray(face, float), z)
    x /= np.linalg.norm(x)
    y, w, t, L = np.cross(z, x), width / 2, width * thick / 2, np.linalg.norm(tip - base)
    P = [base + x * a * w * .75 + y * b * t * .8 for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    P += [base + z * L * belly + x * a * w + y * b * t for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))] + [tip]
    ob = put(P, [(3, 2, 1, 0)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)] + [(i + 4, (i + 1) % 4 + 4, 8) for i in range(4)], name, smooth=False, mat=mat, **kw)
    if color is not None:
        from . import matter
        c0, c1 = rgb(color), rgb(tip_color if tip_color is not None else color)
        paint_points(ob, mix(np.tile(c0, (len(ob.data.vertices), 1)), c1, np.clip((points(ob) - base) @ z / L, 0, 1)), rough=.6)
        if not mat:
            ob.data.materials.append(matter.painted("shards", bump=0, vary=0, rough=(.5, .65)))
    return ob


def fringe(path, length, width, n, face=None, down=(0, 0, -1), color="#cccccc", tip_color=None, lean=0., rows=1, jitter=.3, seed=0, name="fringe", smooth=True, **kw):
    """A ragged row of shards along a line: a cuff of fur, a beard of ice, a torn hem, a mane.
    face(p) -> outward direction at a point, or one direction; without it they face away from the line's middle."""
    rnd = np.random.default_rng(seed)
    P = spline(path, 10) if smooth and len(path) > 2 else np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    mid, obs, down = P.mean(0), [], np.asarray(down, float)
    for r in range(rows):
        for i in range(n):
            s = (i + .5 * (r % 2) + rnd.uniform(-.25, .25)) / max(n - 1, 1) * L[-1]
            p = np.array([np.interp(s, L, P[:, j]) for j in range(3)]) - down * length * .35 * r
            f = np.asarray(face(p) if callable(face) else face if face is not None else (p - mid) * (1, 1, 0), float)
            f = f / max(np.linalg.norm(f), 1e-9)
            d = down + f * (lean + .12 * r) + rnd.normal(0, .12, 3)
            l = length * rnd.uniform(1 - jitter, 1 + jitter)
            obs.append(shard(p - down * l * .12, p + d / np.linalg.norm(d) * l, width * rnd.uniform(.85, 1.25), .45, f, color=color, tip_color=tip_color, **kw))
    ob = join(obs, name)
    ob["clumps"] = True
    return ob


def eye(at, r, look=(0, -1, 0), iris="#7a4a1a", pupil="round", iris_size=.55, white="#e9e2d6", glow=0, name="eye", bone=None,
        lids=None, lid_color="#8a5a44"):
    """A living eye: white, sunken iris with depth, pupil ("round", "slit", "bar" or "none") and a wet clear front.
    Set it into a socket and give it lids: a bare ball stares.
    lids=(upper, lower, tilt): how far each lid closes, 0 hidden .. 1 meeting the middle, and degrees the opening leans:
    above 0 the inner end drops (anger), below 0 the outer end drops (sorrow). (.35, .1, 0) calm; (.6, .25, 22) furious;
    (.05, 0, 0) startled. The two lids come back as one object that turns about the eye, so it can blink."""
    from . import matter
    me_ring = np.linspace(0, math.pi, 49)
    V, F, n = [], [], 64
    for a in me_ring:
        rr = r * .96
        x, z = math.sin(a) * rr, math.cos(a) * rr
        ia = iris_size * 1.0
        if a < ia:      # the iris is a shallow dish
            z = math.cos(ia) * rr - (1 - a / ia) * r * .06
        V += [(x * math.cos(t), x * math.sin(t), z) for t in np.arange(n) * 2 * math.pi / n]
    for i in range(48):
        F += [(i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n) for j in range(n)]
    ball = put(V, F, name, at, aim(look), bone=bone)
    weld(ball, r * 1e-4)
    L = np.empty(len(ball.data.vertices) * 3, np.float32)
    ball.data.vertices.foreach_get("co", L)
    q = (L.reshape(-1, 3) - np.asarray(at, float)) @ aim(look)
    rad, ang = np.hypot(q[:, 0], q[:, 1]) / (math.sin(iris_size) * r * .96), np.arctan2(q[:, 1], q[:, 0])
    front = q[:, 2] > 0
    ic, C = rgb(iris), np.tile(rgb(white), (len(q), 1))
    C = mix(C, rgb("#b0705c") * .8 + rgb(white) * .2, np.clip(rad - 1.4, 0, 1) * .6)
    fib = .75 + .35 * np.sin(ang * 23 + np.sin(ang * 7) * 2) * np.clip(rad, 0, 1)
    I = ic * fib[:, None] * (1.5 - .9 * rad ** 2)[:, None]
    I = np.where((rad > .86)[:, None], I * .25, I)
    C = np.where(((rad < 1) & front)[:, None], np.clip(I, 0, 1), C)
    pu = {"round": rad < .42, "slit": (np.abs(np.cos(ang) * rad) < .16 * np.sqrt(np.clip(1 - (np.sin(ang) * rad / .85) ** 2, 0, 1))),
          "bar": (np.abs(np.sin(ang) * rad) < .2) & (np.abs(np.cos(ang) * rad) < .62), "none": rad < 0}[pupil]
    C = np.where((pu & front)[:, None], .003, C)
    g = np.where((rad < 1) & front & ~pu, glow, 0.)
    paint_points(ball, C, rough=.35, glow=g)
    ball.data.materials.append(matter.painted("eye", rough=(.3, .4), bump=0, vary=0))
    lens = lathe([(0, r * 1.02)] + [(math.sin(a) * r * (1 + .05 * max(0, 1 - a / iris_size)), math.cos(a) * r * (1 + .05 * max(0, 1 - a / iris_size)))
                                    for a in np.linspace(.04, 1.35, 22)] + [(r * .9, r * .18)], at, aim(look), seg=48, name=name + " wet", bone=bone)
    lens.data.materials.append(bpy.data.materials.get("wet") or matter.glass("wet", rough=.02, ior=1.34))
    lens["extra"] = "wet"
    if not lids:
        return [ball, lens]
    up, low, tilt = lids
    M, t = aim(look), math.radians(tilt) * (-1 if at[0] < -1e-6 else 1)
    sx, sy, sz = M[:, 0] * math.cos(t) + M[:, 1] * math.sin(t), M[:, 1] * math.cos(t) - M[:, 0] * math.sin(t), M[:, 2]
    V, F, nu, nv = [], [], 25, 13
    for sign, much in ((1, up), (-1, low)):
        base = len(V)
        for i in range(nu):
            a = math.pi * (.5 + (i / (nu - 1) - .5) * .98)
            edge = math.radians(80) * (1 - much) * math.sin(a) ** .5
            ths = np.r_[edge, np.linspace(edge, math.radians(165), nv - 1)]
            for j, th in enumerate(ths):
                rr = r * (1.06 if j == 0 else 1.10 + .10 * math.exp(-((j - 2) / 2.) ** 2))        # the rim is the thickest
                V.append(np.asarray(at, float) + rr * (math.cos(a) * sx + math.sin(a) * (math.cos(th) * sz + sign * math.sin(th) * sy)))
        for i in range(nu - 1):
            for j in range(nv - 1):
                q = (base + i * nv + j, base + (i + 1) * nv + j, base + (i + 1) * nv + j + 1, base + i * nv + j + 1)
                F.append(q if sign < 0 else q[::-1])
    lid = put(V, F, name + " lids", bone=bone)
    so = lid.modifiers.new("thick", "SOLIDIFY")
    so.thickness, so.offset = r * .06, 0
    apply(lid)
    paint_points(lid, rgb(lid_color), rough=.6)
    lid.data.materials.append(matter.painted("lids", bump=0, vary=.05, rough=(.5, .65)))
    return [ball, lens, lid]


def meet(a, b, smooth=3, least=None):
    """The lines where two parts' surfaces cross, as paths in space (closed ones end where they began).
    Sweep something along them: a weld bead, a gasket, stitching, a drawn line, moss. It is what makes a join look made."""
    from .audit import arrays
    (Va, Ta, *_), (Vb, Tb, *_) = arrays(a), arrays(b)
    pairs = np.array(BVHTree.FromPolygons(Va.tolist(), Ta.tolist()).overlap(BVHTree.FromPolygons(Vb.tolist(), Tb.tolist())))
    if not len(pairs):
        return []
    links = {}
    for V1, T1, V2, T2, i, j, tag in ((Va, Ta, Vb, Tb, 0, 1, 0), (Vb, Tb, Va, Ta, 1, 0, 1)):      # every edge of one against the faces of the other
        t1, t2 = T1[pairs[:, i]], T2[pairs[:, j]]
        o, e1, e2 = V2[t2[:, 0]], V2[t2[:, 1]] - V2[t2[:, 0]], V2[t2[:, 2]] - V2[t2[:, 0]]
        for k in range(3):
            lo, hi = np.minimum(t1[:, k], t1[:, (k + 1) % 3]), np.maximum(t1[:, k], t1[:, (k + 1) % 3])
            p, d = V1[lo], V1[hi] - V1[lo]
            h = np.cross(d, e2)
            det = np.einsum("ij,ij->i", e1, h)
            ok = np.abs(det) > 1e-18
            f = np.where(ok, 1 / np.where(ok, det, 1), 0)
            s_ = p - o
            u = f * np.einsum("ij,ij->i", s_, h)
            q = np.cross(s_, e1)
            v, t = f * np.einsum("ij,ij->i", d, q), f * np.einsum("ij,ij->i", e2, q)
            hit_ = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)
            for m in np.flatnonzero(hit_):
                links.setdefault(tuple(pairs[m]), []).append(((tag, int(lo[m]), int(hi[m]), int(pairs[m, j])), p[m] + d[m] * t[m]))
    at, nb = {}, {}
    for pts in links.values():
        if len(pts) >= 2 and pts[0][0] != pts[1][0]:
            (x, px), (y, py) = pts[0], pts[1]
            at[x], at[y] = px, py
            nb.setdefault(x, set()).add(y)
            nb.setdefault(y, set()).add(x)
    out, left = [], set(nb)
    while left:
        x = next((x for x in left if len(nb[x]) == 1), None) or next(iter(left))
        line = [x]
        left.discard(x)
        while True:
            nxt = [y for y in nb[line[-1]] if y in left]
            if not nxt:
                break
            line.append(nxt[0])
            left.discard(nxt[0])
        closed = len(line) > 3 and line[0] in nb[line[-1]]
        out.append((np.array([at[x] for x in line]), closed))
    span, done = max(max(a.dimensions), max(b.dimensions)), []
    for P, closed in out:
        L = np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        if len(P) < 4 or L < (least or span * .03):
            continue
        n = max(8, int(np.clip(L / span * 60, 12, 160)))        # even steps, then iron out the little teeth of the meshes
        Q = np.concatenate([P, P[:1]]) if closed else P
        s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        Q = np.stack([np.interp(np.linspace(0, s_[-1], n, endpoint=not closed), s_, Q[:, j]) for j in range(3)], 1)
        for _ in range(smooth):
            R = (np.roll(Q, 1, 0) + np.roll(Q, -1, 0)) / 2
            if not closed:
                R[0], R[-1] = Q[0], Q[-1]
            Q = Q * .5 + R * .5
        done.append(np.concatenate([Q, Q[:1]]) if closed else Q)
    return done


def decal(shape, on, at=(0, 0, 0), view="front", lift=.001, color="#000000", line=0., line_color="#000000", smooth=True, holes=(),
          turned=0., step=None, mat=None, bone=None, name="decal", round_=None):
    """A crisp flat shape laid onto a curved surface: a cartoon eye, a number, a logo, a stripe, a label, a window.
    shape: an outline of (right, up) metres about `at`, as seen from `view` ("front", "left" or (degrees round, degrees up)), so
    positions read off a picture can be used as they are. It is pushed straight onto `on` and stands `lift` proud of it.
    line draws a border of that width round it, just beneath. round_=(centre): push toward that point instead, to wrap a ball.
    It has clean edges at any size and few triangles, where paint on points would blur. mat: lit material instead of flat colour."""
    from mathutils.geometry import delaunay_2d_cdt
    from . import matter
    sides = {"front": (0, 0), "left": (90, 0), "back": (180, 0), "right": (270, 0), "top": (0, 90), "below": (0, -90)}
    az, el = [math.radians(v) for v in (sides[view] if isinstance(view, str) else view)]
    out = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    right = np.array([math.cos(az), math.sin(az), 0])
    up, at = np.cross(out, right), np.asarray(at, float)
    base = outline(shape, smooth, 10)
    if turned:
        t = math.radians(turned)
        base = base @ np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]])
    bvh = tree(on) if not isinstance(on, (list, tuple)) else None
    bvhs = [bvh] if bvh else [tree(o) for o in on]
    far = 4 * max(max(o.dimensions) for o in (on if isinstance(on, (list, tuple)) else [on])) + np.abs(at).max()

    def drop(Q, lift):
        P = []
        for u, v in Q:
            p = at + right * u + up * v
            if round_ is not None:
                d = p - np.asarray(round_, float)
                d /= np.linalg.norm(d)
                o_, d = np.asarray(round_, float) + d * far, -d
            else:
                o_, d = p + out * far, -out
            best = None
            for b in bvhs:
                h = b.ray_cast(Vector(o_), Vector(d))
                if h[0] is not None and (best is None or h[3] < best[3]):
                    best = h
            if best is None:                                    # past the edge: hug the nearest skin
                best = min((b.find_nearest(Vector(p)) for b in bvhs), key=lambda h: h[3])
            n = np.array(best[1])
            P.append(np.array(best[0]) + (n if n @ -np.asarray(d) > -.2 else -n) * lift)
        return np.array(P)

    def grow(Q, w):
        a = (Q * np.roll(Q[:, ::-1], -1, 0) * (1, -1)).sum()
        e = np.roll(Q, -1, 0) - Q
        e /= np.maximum(np.linalg.norm(e, axis=1), 1e-12)[:, None]
        n = np.stack([e[:, 1], -e[:, 0]], 1) * (1 if a > 0 else -1)
        m = n + np.roll(n, 1, 0)
        m /= np.maximum((m * n).sum(1), .35)[:, None]
        return Q + m * w
    size = np.ptp(base, 0).max()
    area = abs((base * np.roll(base[:, ::-1], -1, 0) * (1, -1)).sum()) / 2
    step = step or min(size / 12, max(area / size * .3, size / 60))        # fine enough to follow the skin across its narrow way too
    layers = ([(grow(base, line), line_color, .5, name + " line")] if line else []) + [(base, color, 1., name)]
    obs = []
    for Q, col, high, nm in layers:
        lo, hi = Q.min(0), Q.max(0)
        gx, gy = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
        G = np.stack([gx.ravel(), gy.ravel()], 1)
        ins = np.zeros(len(G), bool)
        clear = np.full(len(G), 1e9)
        for a, b in zip(Q, np.roll(Q, -1, 0)):
            if a[1] != b[1]:
                ins ^= ((a[1] > G[:, 1]) != (b[1] > G[:, 1])) & (G[:, 0] < (b[0] - a[0]) * (G[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
            e = b - a
            t = np.clip((G - a) @ e / max(e @ e, 1e-18), 0, 1)
            clear = np.minimum(clear, np.linalg.norm(G - a - t[:, None] * e, axis=1))
        G = G[ins & (clear > step * .3)]
        V = np.concatenate([Q, G])
        loops = [list(range(len(Q)))]
        for hole in holes:
            H = grow(outline(hole, smooth, 10), -line if nm.endswith("line") else 0)
            loops.append([len(V) + i for i in range(len(H))][::-1])
            V = np.concatenate([V, H])
        co, _e, tris_, *_ = delaunay_2d_cdt([Vector(v) for v in V], [], loops, 3 if holes else 1, size * 1e-6)
        co = np.array([tuple(c) for c in co])
        P = drop(co, lift * high)
        ob = put(P, [tuple(f) for f in tris_], nm, mat=mat if (mat and nm == name) else matter.flat("flat " + (col if isinstance(col, str) else nm), col), bone=bone)
        N = np.zeros(3)
        for p in ob.data.polygons:
            N += np.array(p.normal) * p.area
        if N @ out < 0:
            ob.data.flip_normals()
        ob["thin"] = True
        obs.append(ob)
    return join(obs[::-1], name) if len(obs) > 1 else obs[0]


def ribbon(path, on, width, color="#000000", lift=.0015, bands=None, smooth=True, mat=None, bone=None, name="ribbon", step=None):
    """A crisp strip that follows a line over a surface and hugs it all the way: a stripe, a strap, tape, piping, a road, a seam.
    path runs near the surface in space. bands=[(from, to, colour)] in metres across, for several stripes at once, the later ones on top.
    mat: a lit material instead of flat colour."""
    from . import matter
    P = spline(path, 12) if smooth and len(path) > 2 else np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    step = step or max(width / 4, L[-1] / 80)
    s = np.linspace(0, L[-1], max(3, int(L[-1] / step) + 1))
    P = np.stack([np.interp(s, L, P[:, j]) for j in range(3)], 1)
    bvh, obs = tree(on), []
    hits = [bvh.find_nearest(Vector(p)) for p in P]
    C, N = np.array([h[0] for h in hits]), np.array([h[1] for h in hits])
    T = np.gradient(C, axis=0)
    X = np.cross(T, N)
    X /= np.maximum(np.linalg.norm(X, axis=1), 1e-12)[:, None]
    for i, (a, b, col) in enumerate(bands or [(-width / 2, width / 2, color)]):
        m = max(2, int((b - a) / max(width / 8, 1e-9)) + 2)
        V = []
        for c, x in zip(C, X):
            for w in np.linspace(a, b, m):
                h = bvh.find_nearest(Vector(c + x * w))
                V.append(np.array(h[0]) + np.array(h[1]) * lift * (i + 1))
        F = [(r * m + j, r * m + j + 1, (r + 1) * m + j + 1, (r + 1) * m + j) for r in range(len(C) - 1) for j in range(m - 1)]
        o = put(V, F, name, mat=mat or matter.flat("flat " + (col if isinstance(col, str) else name), col), bone=bone)
        nr = np.array(o.data.polygons[len(F) // 2].normal)
        if nr @ N[len(N) // 2] < 0:
            o.data.flip_normals()
        obs.append(o)
    ob = join(obs, name)
    ob["thin"] = True
    if bone is None:
        ob["follow"] = on.name
    return ob


def web(ribs, thick=.004, sag=.12, scallop=.25, across=8, steps=22, color="#7a4a8a", edge_color=None, name="web", smooth=True, **kw):
    """A skin stretched between ribs: a wing, a fin, a sail, a tent, an umbrella, a webbed foot. ribs: paths in order, each running from
    the root outward. sag: how far it bellies between two ribs, as a part of the gap (below 0 for the other side). scallop: how deep the
    free edge curves in between rib ends. It is closed and has thickness, so it casts, bakes and exports."""
    from . import matter
    R = []
    for r in ribs:
        p = spline(r, 12) if smooth and len(r) > 2 else np.asarray(r, float)
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        R.append((p, d / d[-1]))
    at = lambda r, t: np.stack([np.interp(t, r[1], r[0][:, i]) for i in range(3)], 1)
    t0 = np.linspace(0, 1, steps)
    cols, free = [], []
    for i in range(len(R) - 1):
        for u in np.linspace(0, 1, across + 1)[:None if i == len(R) - 2 else -1]:
            b = 4 * u * (1 - u)
            t = t0 * (1 - scallop * b)
            A, B = at(R[i], t), at(R[i + 1], t)
            g = B - A
            n = np.cross(g, np.gradient(A * (1 - u) + B * u, axis=0))
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
            cols.append(A * (1 - u) + B * u + n * (sag * b * np.linalg.norm(g, axis=1) * t0 ** .7)[:, None])
            free.append(b)
    G = np.stack(cols)
    n = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2), 1e-9)[:, :, None]
    a, b = G.shape[:2]
    V = np.concatenate([(G + n * thick / 2).reshape(-1, 3), (G - n * thick / 2).reshape(-1, 3)])
    I = np.arange(a * b).reshape(a, b)
    q = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4)
    rim = np.concatenate([I[:, 0], I[-1, 1:], I[-2::-1, -1], I[0, -2:0:-1]])
    m, k = a * b, len(rim)
    F = q.tolist() + (q[:, ::-1] + m).tolist() + [(int(rim[i]), int(rim[i] + m), int(rim[(i + 1) % k] + m), int(rim[(i + 1) % k])) for i in range(k)]
    bone = kw.pop("bone", None)
    mat = kw.pop("mat", None) or matter.painted("web", rough=(.45, .6), bump=.1, vary=.15)
    ob = put(V, F, name, mat=mat, angle=180, bone=bone, **kw)
    t = np.tile(t0, a)
    f = np.repeat(free, b)
    c = mix(np.tile(rgb(color), (m, 1)), rgb(edge_color or color), ramp(t, .45, 1.))
    c = c * (1 - .28 * (1 - ramp(f, 0, .35)))[:, None]      # darker where it meets the ribs
    paint_points(ob, np.concatenate([c, c]), rough=.5)
    ob["web"] = [a, b, across]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def paint_points(ob, C, rough=.5, metal=0., glow=0.):
    """Colour each point of a mesh, for use with a painted() material: one colour, or one for each point."""
    n = len(ob.data.vertices)
    C = rgb(C) if isinstance(C, str) else C
    for nm, v in (("Col", np.broadcast_to(C, (n, 3))), ("Surf", np.stack([np.broadcast_to(np.asarray(x, float), n) for x in (rough, metal, glow)], 1))):
        a = ob.data.color_attributes.get(nm) or ob.data.color_attributes.new(nm, "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.hstack([v, np.ones((n, 1))]).astype(np.float32).ravel())
    return ob


# ---------------------------------------------------------------- arranging
def placed(ob):
    """Where an object is now. Blender's own matrix_world lags until the scene updates; this does not."""
    return ob.matrix_world if ob.parent else ob.matrix_basis


def carry(things, at=(0, 0, 0), turned=None, about=(0, 0, 0), size=1.):
    """Build an assembly upright at the origin, then carry it all to its place: a window to its wall, a boat to its mooring,
    a whole tower leaned a little. things may be nested lists. turned is in degrees, about a point given before the move."""
    out = []

    def flat(x):
        for o in x if isinstance(x, (list, tuple)) else [x]:
            if isinstance(o, (list, tuple)):
                flat(o)
            elif o is not None and o not in out:
                out.append(o)
    flat(things)
    M = (Matrix.Translation(Vector(np.asarray(at, float) + np.asarray(about, float))) @ Matrix(turn(turned).tolist()).to_4x4()
         @ Matrix.Scale(size, 4) @ Matrix.Translation(-Vector(about)))
    for o in out:
        o.matrix_world = M @ placed(o)
    return out


def copy(ob, at=None, M=None):
    """Another of the same: it shares its mesh, so a thousand cost little."""
    o = ob.copy()
    bpy.context.scene.collection.objects.link(o)
    if M is not None:
        o.matrix_world = Matrix(np.asarray(M, float).tolist()) @ placed(ob)
    if at is not None:
        o.location = at
    return o


def around(ob, n, at=(0, 0, 0), axis=(0, 0, 1), arc=360):
    """n of it in a ring about a line, the first one included."""
    out = [ob]
    for i in range(1, n):
        a = math.radians(arc) * i / (n if arc == 360 else n - 1)
        out.append(copy(ob, M=Matrix.Translation(at) @ Matrix.Rotation(a, 4, Vector(axis)) @ Matrix.Translation(-Vector(at))))
    return out


def along(ob, path, step, turn_with=True, smooth=True, spin=0):
    """Copies of it every `step` metres along a path, its Z following the line: chain, track, fence, beads."""
    P = spline(path, 12) if smooth and len(path) > 2 else np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    out = []
    for k, s in enumerate(np.arange(0, L[-1] + 1e-9, step)):
        p = [np.interp(s, L, P[:, i]) for i in range(3)]
        q = [np.interp(min(s + step * .1, L[-1]), L, P[:, i]) - np.interp(max(s - step * .1, 0), L, P[:, i]) for i in range(3)]
        M = np.eye(4)
        M[:3, 3] = p
        if turn_with:
            M[:3, :3] = aim(q) @ turn((0, 0, spin * k))
        out.append(copy(ob, M=M))
    bpy.data.objects.remove(ob)
    return out


def flip(ob, axis="x"):
    """A mirrored twin across the middle, with its bone and name changed to the other side."""
    from .clay import _swap
    o = bpy.data.objects.new(_swap(ob.name), ob.data.copy())
    bpy.context.scene.collection.objects.link(o)
    S = Matrix.Diagonal([-1 if a == axis else 1 for a in "xyz"] + [1])
    o.data.transform(S @ placed(ob))
    o.data.flip_normals()
    for k in ob.keys():
        if k in ("bone", "extra"):
            o[k] = _swap(ob[k])
    return o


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


def cut(ob, cutters, how="DIFFERENCE", bevel=0, seg=2, keep=False):
    """Cut holes, slots and seams (or how="UNION", "INTERSECT"), then round the new edges."""
    for c in cutters if isinstance(cutters, (list, tuple)) else [cutters]:
        m = ob.modifiers.new("cut", "BOOLEAN")
        m.object, m.operation, m.solver = c, how, "EXACT"
        apply(ob)
        if not keep:
            bpy.data.objects.remove(c)
    return _finish(ob, bevel=bevel, seg=seg)


def tree(ob):
    """A fast lookup of an object's finished surface, in world space."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    me = e.to_mesh()
    M = ob.matrix_world
    t = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    e.to_mesh_clear()
    return t


def hit(target, start, direction):
    """Where a line from start first meets an object: (point, normal), or None. Use it to place things on curved skin."""
    t = target if isinstance(target, BVHTree) else tree(target)
    p, n, _, _ = t.ray_cast(Vector(start), Vector(direction).normalized())
    return None if p is None else (np.array(p), np.array(n))


def seat(ob, target, direction=(0, 0, -1), sink=0.):
    """Slide an object along a direction until it meets the target, then `sink` metres further.
    This is how parts come to touch: nothing is left to a guessed coordinate."""
    bpy.context.view_layer.update()
    t = target if isinstance(target, BVHTree) else tree(target)
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    P = points(ob)
    P = P[np.random.default_rng(0).permutation(len(P))[:4000]]
    far = 1e3
    gap = []
    for p in P:
        h = t.ray_cast(Vector(p - d * far), Vector(d))
        if h[0] is not None:
            gap.append(h[3] - far)
    if not gap:
        print("seat:", ob.name, "is not facing the target along", direction)
        return ob
    ob.matrix_world = Matrix.Translation(Vector(d * (min(gap) + sink))) @ ob.matrix_world
    return ob


def _samples(ob, n, mask, seed):
    """Random points spread evenly over a surface, with normals and painted colour."""
    me = ob.data
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", T)
    T = T.reshape(-1, 3)
    V = points(ob)
    N = np.empty(len(V) * 3, np.float32)
    me.vertices.foreach_get("normal", N)
    N = N.reshape(-1, 3)
    A = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
    rnd = np.random.default_rng(seed)
    if mask is not None:
        m = mask(V, N) if callable(mask) else np.asarray(mask, float)
        A = A * np.clip(m[T].mean(1), 0, 1)
    k = rnd.choice(len(T), n * 6, p=A / A.sum())
    w = rnd.dirichlet((1, 1, 1), n * 6)[:, :, None]
    P, Nn = (V[T[k]] * w).sum(1), (N[T[k]] * w).sum(1)
    C = None
    ca = me.color_attributes.get("Col")
    if ca and ca.domain == "POINT":
        c = np.empty(len(V) * 4, np.float32)
        ca.data.foreach_get("color", c)
        C = (c.reshape(-1, 4)[:, :3][T[k]] * w).sum(1)
    space = math.sqrt(A.sum() / 2 / n) * .72        # thin out points that fell too close together
    cell, keep = {}, []
    for i, p in enumerate(P):
        q = tuple((p // space).astype(int))
        if all(np.sum((P[j] - p) ** 2) > space * space for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for j in cell.get((q[0] + a, q[1] + b, q[2] + c), ())):
            cell.setdefault(q, []).append(i)
            keep.append(i)
            if len(keep) >= n:
                break
    keep = np.array(keep)
    return P[keep], Nn[keep] / np.linalg.norm(Nn[keep], axis=1)[:, None], (C[keep] if C is not None else None), space


def scatter(ob, things, n, mask=None, size=(.8, 1.2), upright=0., sink=0., seed=0, spin=True):
    """Place copies over a surface, evenly, their Z along its normal: leaves, barnacles, rivets, stones, coral.
    mask(P, N) -> 0..1 says where. upright=1 makes them all stand straight up."""
    things = things if isinstance(things, (list, tuple)) else [things]
    P, N, _, _ = _samples(ob, n, mask, seed)
    rnd, out = np.random.default_rng(seed + 1), []
    for p, nn in zip(P, N):
        z = nn * (1 - upright) + np.array([0, 0, 1.]) * upright
        M = np.eye(4)
        s = rnd.uniform(*size)
        M[:3, :3] = aim(z) @ turn((0, 0, rnd.uniform(0, 360) if spin else 0)) * s
        M[:3, 3] = p - nn * sink
        o = copy(things[rnd.integers(len(things))])
        o.matrix_world = Matrix(M.tolist())
        out.append(o)
    for t in things:
        bpy.data.objects.remove(t)
    return out


def locks(ob, n, length, width, flow, mask=None, lift=.25, curl=.0, droop=.0, root=None, tip=None, thick=.35, steps=5, jitter=.25, seed=0,
          shape=(.75, 1., .8, .5, 0.), name="locks", bone=None, mat=None):
    """A coat of tapered clumps: fur, hair, feathers, thatch, grass, shaggy snow, overlapping plates.
    flow(P, N) -> the direction hair runs (or one direction). lift 0 lies flat, 1 stands out. droop pulls it down.
    length and width are metres, a number or fn(P, N). root and tip are colours; without them it takes the skin's.
    shape is how wide a clump is from root to tip. Each clump is one closed shape, so it bakes and exports."""
    P, N, C, space = _samples(ob, n, mask, seed)
    rnd = np.random.default_rng(seed + 5)
    k = len(P)
    F = np.asarray(flow(P, N) if callable(flow) else np.broadcast_to(flow, (k, 3)), float)
    F = F - N * (F * N).sum(1)[:, None]
    F /= np.maximum(np.linalg.norm(F, axis=1), 1e-6)[:, None]
    S = np.cross(F, N)
    F = F + S * rnd.normal(0, jitter, (k, 1))
    F /= np.linalg.norm(F, axis=1)[:, None]
    S = np.cross(F, N)
    L = (length(P, N) if callable(length) else np.full(k, float(length))) * rnd.uniform(.75, 1.25, k)
    W = (width(P, N) if callable(width) else np.full(k, float(width))) * rnd.uniform(.8, 1.2, k) / 2
    V, cols = [], []
    cr = C if root is None and C is not None else np.tile(rgb(root if root is not None else "#665544"), (k, 1))
    ct = np.tile(rgb(tip), (k, 1)) if tip is not None else np.clip(cr * 1.35, 0, 1)
    tone = rnd.uniform(.82, 1.15, (k, 1))
    sh = np.interp(np.linspace(0, 1, steps), np.linspace(0, 1, len(shape)), shape)
    p = P - N * (W * thick * 1.2)[:, None]
    swirl = rnd.choice([-1, 1], k) * curl
    for i in range(steps):
        t = i / (steps - 1)
        w = (W * max(sh[i], .02))[:, None]
        lift_dir = N
        V += [p + S * w, p + lift_dir * w * thick, p - S * w, p - lift_dir * w * thick]
        cols += [cr * tone * (1 - t) + ct * tone * t] * 4
        a = lift * (1 - t * .9) + .05
        d = F * math.cos(a * 1.4) + N * math.sin(a * 1.4) + np.array([0, 0, -1.]) * droop * t + S * (swirl * t)[:, None]
        p = p + d / np.linalg.norm(d, axis=1)[:, None] * (L / (steps - 1))[:, None]
    V = np.stack(V, 1).reshape(-1, 3)
    cols = np.stack(cols, 1).reshape(-1, 3)
    f1 = [(i * 4 + a, i * 4 + (a + 1) % 4, i * 4 + 4 + (a + 1) % 4, i * 4 + 4 + a) for i in range(steps - 1) for a in range(4)]
    m = steps * 4
    quads = (np.array(f1 + [(3, 2, 1, 0), (m - 4, m - 3, m - 2, m - 1)])[None] + np.arange(k)[:, None, None] * m).reshape(-1, 4)
    from . import matter
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", quads.astype(np.int32).ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(quads), bool))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    paint_points(o, cols, rough=.75)
    me.materials.append(mat or matter.painted("coat", rough=(.65, .8), bump=0, vary=.1))
    o["clumps"] = True
    if bone:
        o["bone"] = bone
    else:
        o["follow"] = ob.name       # the rig copies weights from the skin it grows on
    return o
