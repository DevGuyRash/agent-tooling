"""Rig: bones, skin, poses and movement for anything with limbs, hinges, tails or wheels.

Clay already knows its bones: every limb(bones=[...]) and every bone= made them, with skin weights from the
same strokes that made the shape. Parts follow the bone named in ob["bone"].

    arm = skeleton()                                   # bones, and everything bound to them
    bends("look/bends.png", arm)                       # every joint bent and photographed, torn skin measured
    pose(arm, {"head": (0, 0, 25), "jaw": (20, 0, 0)}) # degrees about the world's x, y, z
    walk(arm, feet={"foot.L": .0, "foot.R": .5}, stride=.6, lift=.12, frames=32)
    wave(arm, ["tail1","tail2","tail3"], axis="z", degrees=12, lag=.12, frames=32)
    slide(arm, ...)                                    # printed by walk: how far a planted foot drifts
"""
import json
import math
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from . import look, parts


def skeleton(name="rig", extra=None, obs=None, bind_now=True):
    """Build the armature from the bones the clay and parts declared. extra={name: (head, tail, parent)} adds more."""
    obs = look.shown(obs)
    bones = {}
    for o in obs:
        if "bones" in o:
            bones.update(json.loads(o["bones"]))
    for k, v in (extra or {}).items():
        bones[k] = (v[0], v[1], v[2] if len(v) > 2 else None)
    used = {o["bone"] for o in obs if "bone" in o} | {g.name for o in obs for g in o.vertex_groups}
    missing = used - set(bones)
    if missing:
        print("these bones are followed but were never placed:", sorted(missing))
    a = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, a)
    bpy.context.scene.collection.objects.link(arm)
    parts.only(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    for k, (h, t, p) in bones.items():
        b = a.edit_bones.new(k)
        b.head, b.tail = h, t
        if b.length < 1e-4:
            b.tail = Vector(h) + Vector((0, 0, .01))
    for k, (h, t, p) in bones.items():
        if p:
            if p not in a.edit_bones:
                print("bone", k, "names a parent that does not exist:", p)
                continue
            a.edit_bones[k].parent = a.edit_bones[p]
            a.edit_bones[k].use_connect = (a.edit_bones[p].tail - a.edit_bones[k].head).length < 1e-4
    tops = [b for b in a.edit_bones if b.parent is None]
    if len(tops) > 1 and "root" not in a.edit_bones:        # one root carries everything
        r = a.edit_bones.new("root")
        r.head, r.tail = (0, 0, 0), (0, max(.1, sum(b.length for b in tops) / len(tops)), 0)
        for b in tops:
            b.parent = r
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    if bind_now:
        bind(arm, obs)
        print("rig: %d bones, %d parts bound" % (len(a.bones), sum(o.parent == arm for o in obs)))
    return arm


def bind(arm, obs=None, auto=False):
    """Attach objects: painted weights where they have them, one bone where they name one, else the skin they touch.
    auto=True lets Blender work the weights out from the bones, for a mesh that came from elsewhere."""
    from mathutils.kdtree import KDTree
    obs = [o for o in look.shown(obs) if o.type == "MESH"]
    if auto:
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        return
    names = {b.name for b in arm.data.bones}
    skins = [o for o in obs if any(g.name in names for g in o.vertex_groups)]
    trees = {}

    def grown_on(which):
        """A finder over one skin, or over all of them: place -> (distance, {bone: weight})."""
        key = which.name if which else ""
        if key not in trees:
            rows = [(o, i, p) for o in ([which] if which else skins) for i, p in enumerate(parts.points(o))]
            k = KDTree(len(rows))
            for i, (_, _, p) in enumerate(rows):
                k.insert(p, i)
            k.balance()
            trees[key] = k, rows

        def find(p):
            k, rows = trees[key]
            _, i, d = k.find(p)
            o, i, _ = rows[i]
            return d, {o.vertex_groups[g.group].name: g.weight for g in o.data.vertices[i].groups if g.weight > .02 and o.vertex_groups[g.group].name in names}
        return find
    top = next(b.name for b in arm.data.bones if b.parent is None)
    everything = np.concatenate([parts.points(o) for o in obs])
    whole = np.ptp(everything, 0).max() * .12
    for o in obs:
        if o not in skins:
            if o.data.users > 1:
                o.data = o.data.copy()
            b = o.get("bone")
            n = len(o.data.vertices)

            def give(ix, w):
                for name, x in w.items():
                    (o.vertex_groups.get(name) or o.vertex_groups.new(name=name)).add([int(i) for i in ix], x, "REPLACE")
            if b in names:
                give(range(n), {b: 1.})
            elif skins:
                src = bpy.data.objects.get(o.get("follow", ""))
                find = grown_on(src if src in skins else None)
                P = parts.points(o)
                if o.get("web"):                 # a membrane shares its weights between the two ribs it hangs from
                    cols, steps, across = o["web"]
                    W = {(c, i): find(P[c * steps + i])[1] for c in range(0, cols, across) for i in range(steps)}
                    for c in range(cols):
                        a, t = c // across * across, c % across / across
                        for i in range(steps):
                            w = {x: y * (1 - t) for x, y in W[a, i].items()}
                            for x, y in (W[a + across, i] if t else {}).items():
                                w[x] = w.get(x, 0) + y * t
                            give([c * steps + i, (c + cols) * steps + i], w)
                else:
                    from .clay import islands
                    F = np.array([e.vertices[:] for e in o.data.edges])
                    lab = islands(n, F) if len(F) else np.arange(n)
                    order = np.argsort(lab, kind="stable")
                    for ix in np.split(order, np.flatnonzero(np.diff(lab[order])) + 1):
                        if o.get("clumps") or not o.get("thin") and np.ptp(P[ix], 0).max() < whole:
                            # a spike, a button, a tuft: it moves whole, with the skin where it touches
                            give(ix, min((find(P[i]) for i in ix[::max(1, len(ix) // 40)]), key=lambda x: x[0])[1])
                        else:                    # a strap, a stripe, a coat: it bends point by point
                            for i in ix:
                                give([i], find(P[i])[1])
            else:
                give(range(n), {top: 1.})
        M = o.matrix_world.copy()
        o.parent = arm
        o.matrix_world = M
        m = o.modifiers.new("rig", "ARMATURE")
        m.object = arm
        ink = o.modifiers.find("ink")
        if ink >= 0:
            o.modifiers.move(len(o.modifiers) - 1, ink)


# ---------------------------------------------------------------- posing, in world directions
def _turn(pb, q):
    """Turn a bone by a world-space rotation about its own head."""
    R = pb.bone.matrix_local.to_quaternion()
    pb.rotation_quaternion = R.inverted() @ q @ R
    return pb


def pose(arm, turns, frame=None):
    """turns={bone: (x,y,z) degrees about the world's axes, as if the parent had not moved}. With frame, keys it."""
    for b, t in turns.items():
        pb = arm.pose.bones[b]
        q = Quaternion((0, 0, 1), math.radians(t[2])) @ Quaternion((0, 1, 0), math.radians(t[1])) @ Quaternion((1, 0, 0), math.radians(t[0]))
        _turn(pb, q)
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    bpy.context.view_layer.update()


def reach(arm, bone, to, hint=None, links=2, frame=None, turned=None, point=None):
    """Put the start of a bone (a hand, a foot) at a place by bending the `links` bones above it.
    hint: a direction the elbow or knee points toward. point: the direction the hand itself then points, or turned: its turn from rest in world degrees.
    Says so when the place is out of reach. With frame, keys every bone it moved."""
    b = arm.pose.bones[bone]
    chain = _above(arm, bone, links)[::-1] if links == 2 else None
    to = np.asarray(to, float)
    if links != 2:
        raise ValueError("reach bends exactly two bones")
    a, c = chain                                            # upper, lower
    bpy.context.view_layer.update()
    A, M0 = np.array(arm.matrix_world @ a.head), np.array(arm.matrix_world @ b.head)
    E = np.array(arm.matrix_world @ c.head)
    l1, l2 = np.linalg.norm(E - A), np.linalg.norm(M0 - E)
    d = to - A
    D = np.linalg.norm(d)
    if D > (l1 + l2) * .999:
        print("reach: %s stops %.3f m short of the place asked for" % (bone, D - (l1 + l2) * .999))
        D = (l1 + l2) * .999
    D = max(D, abs(l1 - l2) * 1.01 + 1e-6)
    d /= np.linalg.norm(d)
    h = np.asarray(hint, float) if hint is not None else (E - A)
    h = h - d * (h @ d)
    if np.linalg.norm(h) < 1e-6:
        h = np.cross(d, (1, 0, 0))
    h /= np.linalg.norm(h)
    k = (l1 ** 2 - l2 ** 2 + D ** 2) / (2 * D)
    elbow = A + d * k + h * math.sqrt(max(l1 ** 2 - k ** 2, 0))
    for pb, was, want in ((a, E - A, elbow - A), (c, None, None)):
        if was is None:
            bpy.context.view_layer.update()
            H = np.array(arm.matrix_world @ pb.head)
            was, want = np.array(arm.matrix_world @ b.head) - H, A + d * D - H
        q = Vector(was).rotation_difference(Vector(want))
        M = pb.matrix.copy()
        pb.matrix = Matrix.Translation(M.translation) @ (q @ M.to_quaternion()).to_matrix().to_4x4()
        bpy.context.view_layer.update()
    if turned is not None or point is not None:
        M = b.matrix.copy()
        if point is not None:
            q = (b.bone.tail_local - b.bone.head_local).rotation_difference(Vector(point))
        else:
            t = [math.radians(v) for v in turned]
            q = Quaternion((0, 0, 1), t[2]) @ Quaternion((0, 1, 0), t[1]) @ Quaternion((1, 0, 0), t[0])
        b.matrix = Matrix.Translation(M.translation) @ (q @ b.bone.matrix_local.to_quaternion()).to_matrix().to_4x4()
        bpy.context.view_layer.update()
    if frame is not None:
        for pb in (a, c, b):
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    return elbow


def rest(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def _stretch(arm, obs):
    """The worst edge stretch between rest and the present pose: (ratio, where, object)."""
    dg = bpy.context.evaluated_depsgraph_get()
    worst = (1., None, "")
    for o in obs:
        m = o.modifiers.get("rig")
        if not m or len(o.vertex_groups) < 2:
            continue
        E = np.empty(len(o.data.edges) * 2, np.int32)
        o.data.edges.foreach_get("vertices", E)
        E = E.reshape(-1, 2)
        A = parts.points(o)
        e = o.evaluated_get(dg)
        if len(e.data.vertices) != len(A):
            continue
        B = np.empty(len(A) * 3, np.float32)
        e.data.vertices.foreach_get("co", B)
        M = np.array(o.matrix_world)
        B = B.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        a, b = np.linalg.norm(A[E[:, 0]] - A[E[:, 1]], axis=1), np.linalg.norm(B[E[:, 0]] - B[E[:, 1]], axis=1)
        k = b / np.maximum(a, np.median(a) * .5)
        i = int(np.argsort(k)[-max(1, len(k) // 2000)])      # ignore a few stray edges
        if k[i] > worst[0]:
            worst = (float(k[i]), B[E[i, 0]], o.name)
    return worst


def bends(path, arm, obs=None, degrees=45, only=None, view="front-left", most=20, size=340):
    """Bend every joint in turn and photograph it. Prints where skin is pulled more than twice its length."""
    obs = look.shown(obs)
    names = only or [b.name for b in arm.data.bones if b.parent and not _swap_seen(b.name, arm)][:most]
    saved = {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}
    mid, r, _, _ = look.extent(obs)
    out = []
    for n in names:
        rest(arm)
        d = arm.data.bones[n].vector.normalized()
        ax = Vector((1, 0, 0)) if abs(d.x) < .8 else Vector((0, 1, 0))
        _turn(arm.pose.bones[n], Quaternion(ax, math.radians(degrees)))
        bpy.context.view_layer.update()
        k, at, ob = _stretch(arm, obs)
        if k > 2.2:
            print("  %s: skin of %s stretched %.1f times near (%.2f, %.2f, %.2f)" % (n, ob, k, *at))
        out += look.tiles(obs, [view], size=size, focus=mid, r=r * 1.02, label="%s %.1fx" % (n, k), samples=10)
    for pb in arm.pose.bones:
        pb.matrix_basis = saved[pb.name]
    bpy.context.view_layer.update()
    return look.save(path, look.grid(out, min(5, len(out))))


def _swap_seen(n, arm):
    """Skip the right side when the left has the same bone."""
    from .clay import _swap
    return any(n.endswith(s) for s in (".R", "_R", "_r")) and _swap(n) in arm.data.bones


# ---------------------------------------------------------------- movement
def action(arm, name):
    """Start a new named movement. Each one exports as its own clip."""
    rest(arm)
    arm.animation_data_create()
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    arm.animation_data.action = a
    return a


def wave(arm, chain, axis="z", degrees=10, lag=.12, frames=32, cycles=1, phase=0., offset=0.):
    """A ripple down a chain of bones that loops: tails, tentacles, ears, wings, banners, breathing."""
    ax = dict(x=(1, 0, 0), y=(0, 1, 0), z=(0, 0, 1))[axis] if isinstance(axis, str) else axis
    for f in range(0, frames + 1):
        for i, b in enumerate(chain):
            a = degrees * math.sin(2 * math.pi * (f / frames * cycles - i * lag + phase)) + offset
            pb = arm.pose.bones[b]
            _turn(pb, Quaternion(ax, math.radians(a)))
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)


def spin(arm, bone, axis=(0, 1, 0), turns=1, frames=32):
    """A wheel, fan or rotor."""
    pb = arm.pose.bones[bone]
    for f in range(0, frames + 1):
        _turn(pb, Quaternion(axis, 2 * math.pi * turns * f / frames))
        pb.keyframe_insert("rotation_quaternion", frame=f + 1)


GAITS = {2: (0, .5), 4: (.0, .5, .75, .25), 6: (0, .5, .5, 0, 0, .5), 8: (0, .5, .5, 0, 0, .5, .5, 0)}


def walk(arm, feet, stride=.5, lift=.1, frames=32, grounded=.62, bob=.02, body=None, sway=2., links=2, hint=None, forward=(0, -1, 0)):
    """Walk on the spot, looping. feet={last bone of each leg: when in the cycle it lands, 0..1}, or a list in
    the order front left, front right, hind left, hind right, which picks a natural gait.
    links is how many bones above each foot bend. Prints how far planted feet slide: near 0 is right."""
    if not isinstance(feet, dict):
        g = GAITS.get(len(feet)) or [i * .5 % 1 for i in range(len(feet))]
        feet = dict(zip(feet, g))
    fw = np.asarray(forward, float)
    s = bpy.context.scene
    tips, ctl = {}, {}
    for b in feet:
        e = bpy.data.objects.new("ik " + b, None)
        s.collection.objects.link(e)
        e["stage"] = True
        ctl[b] = e
        tips[b] = np.array(arm.matrix_world @ arm.data.bones[b].head_local)
        up = arm.pose.bones[b].parent
        c = up.constraints.new("IK")
        c.target, c.chain_count, c.name = e, links, "walk"
        for i in range(links):      # a joint that starts dead straight cannot tell which way to bend
            q = up
            for _ in range(i):
                q = q.parent
            q.ik_stretch = 0
    body = body or next(b.name for b in arm.pose.bones if b.parent is None)
    crouch = 0.
    for b in feet:          # a straight leg cannot reach forward: sink the body until every step is in reach
        chain = _above(arm, b, links)
        L = sum(q.bone.length for q in chain[:-1]) + (chain[-1].bone.tail_local - chain[-1].bone.head_local).length
        hip = np.array(arm.matrix_world @ chain[-1].bone.head_local)
        for e in (.5, -.5):
            d = tips[b] + fw * stride * e - hip
            crouch = max(crouch, -d[2] - math.sqrt(max((L * .985) ** 2 - d[0] ** 2 - d[1] ** 2, 0)))
    bp = arm.pose.bones[body]
    R = bp.bone.matrix_local.to_quaternion()
    flat = {b: arm.data.bones[b].matrix_local.to_quaternion() for b in feet}
    rows = []
    for f in range(0, frames + 1):
        t = f / frames
        for b, ph in feet.items():
            u = (t - ph) % 1
            if u < grounded:        # planted: moves straight back at the speed of the ground
                x, z = stride * (.5 - u / grounded), 0
            else:
                w = (u - grounded) / (1 - grounded)
                x, z = stride * (-.5 + w * w * (3 - 2 * w)), lift * math.sin(math.pi * w) ** 1
            ctl[b].location = tips[b] + fw * x + np.array([0, 0, z])
        n = max(1, len(feet) // 2)
        bp.location = R.inverted() @ Vector((0, 0, -crouch - bob * .5 + bob * .5 * math.cos(4 * math.pi * t)))
        _turn(bp, Quaternion((0, 1, 0), math.radians(sway * math.sin(2 * math.pi * t))))
        s.frame_set(f + 1)
        bpy.context.view_layer.update()
        rows.append({pb.name: pb.matrix.copy() for pb in arm.pose.bones})
    for b in feet:
        up = arm.pose.bones[b].parent
        up.constraints.remove(up.constraints["walk"])
        bpy.data.objects.remove(ctl[b])
    order, row_fix = [b.name for b in arm.data.bones], {}       # parents come before children
    for f, row in enumerate(rows):
        for n in order:
            pb = arm.pose.bones[n]
            M = row[n]
            if n in feet:           # the foot stays level with the floor
                u = (f / frames - feet[n]) % 1
                tilt = 0 if u < grounded else -25 * math.sin(math.pi * (u - grounded) / (1 - grounded))
                ax = Vector(np.cross((0, 0, 1), fw))
                q = Quaternion(ax, math.radians(-tilt)) @ flat[n]
                M = Matrix.Translation(M.translation) @ q.to_matrix().to_4x4()
            P = pb.parent
            loc = (P.bone.matrix_local.inverted() @ pb.bone.matrix_local) if P else pb.bone.matrix_local
            base = loc.inverted() @ ((row_fix[P.name].inverted() if P else Matrix()) @ M)
            pb.matrix_basis = base
            if P is None:
                row_fix = {}
            row_fix[n] = (row_fix[P.name] if P else Matrix()) @ loc @ base
            if n in feet or any(n == q.name for b in feet for q in _above(arm, b, links)) or n == body:
                pb.keyframe_insert("rotation_quaternion", frame=f + 1)
            if n == body:
                pb.keyframe_insert("location", frame=f + 1)
    s.frame_start, s.frame_end = 1, frames + 1
    drift = 0
    for b, ph in feet.items():      # measured on the finished clip, not on the plan
        last = None
        for f in range(frames + 1):
            u = (f / frames - ph) % 1
            s.frame_set(f + 1)
            h = np.array(arm.matrix_world @ arm.pose.bones[b].head)
            want = -stride / grounded / frames
            if last is not None and u < grounded and lu < u:
                drift = max(drift, np.linalg.norm((h - last) - fw * want) * 1000)
            last, lu = h, u
    print("walk: %d frames, ground speed %.2f m per cycle, body lowered %.3f m, planted feet slide at most %.1f mm a frame" % (frames, stride / grounded, crouch, drift))
    return stride / grounded


def _above(arm, b, links):
    q, out = arm.pose.bones[b].parent, []
    for _ in range(links):
        if q:
            out.append(q)
            q = q.parent
    return out
