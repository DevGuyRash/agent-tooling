"""Build a skeleton and tie parts to it."""
import json
import bpy
import numpy as np
from mathutils import Vector
from . import look, parts


def skeleton(name="rig", extra=None, obs=None, bind_now=True):
    """Build the armature from the bones the parts name in their "bones" and "bone". extra={name: (head, tail, parent)} adds more."""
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
                    from .basics import islands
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


