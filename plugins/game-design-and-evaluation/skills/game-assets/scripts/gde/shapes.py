"""Shapes a surface can take on, such as a blink or a smile. While its light copy is made, each is a number on every point: how far it goes. At the end they're shape keys again."""
import bpy
import numpy as np

NAME = "gde shape %d"


def _read(data, what):
    a = np.empty(len(data) * 3, np.float32)
    data.foreach_get(what, a)
    return a.reshape(-1, 3)


def solid(obs):
    """A plain copy of each of these meshes as it's built, with how far its points go for every shape it has."""
    was = [(o.show_only_shape_key, o.active_shape_key_index) for o in obs]
    made, seen = {}, {o: [] for o in obs}
    for i in range(max((len(o.data.shape_keys.key_blocks) for o in obs), default=0)):
        now = [o for o in obs if i < len(o.data.shape_keys.key_blocks)]
        for o in now:                       # pinned, a shape shows in full, whatever its value or its movement says
            o.show_only_shape_key, o.active_shape_key_index = True, i
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for o in now:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            seen[o].append(_read(me.vertices, "co"))
            if i:
                bpy.data.meshes.remove(me)
            else:
                made[o] = me
    for o, (only, index) in zip(obs, was):
        o.show_only_shape_key, o.active_shape_key_index = only, index
        blocks = o.data.shape_keys.key_blocks
        for i, k in enumerate(blocks):
            rest = seen[o][blocks.find(k.relative_key.name)]
            if i and len(seen[o][i]) == len(seen[o][0]) == len(rest):
                made[o].attributes.new(NAME % i, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", (seen[o][i] - rest).ravel())
    bpy.context.view_layer.update()
    return made


def read(me):
    """{which shape: how far each point goes}"""
    return {a.name: _read(a.data, "vector") for a in me.attributes if a.name.startswith(NAME[:-2]) and a.name[len(NAME) - 2:].isdigit()}


def lips(P, ways):
    """Which points share their place with one that goes another way, as two closed lips do."""
    place = np.unique(P + 0., axis=0, return_inverse=True)[1].ravel()
    apart = np.zeros(len(P), bool)
    for way in ways:
        low, high = np.full((len(P), 3), np.inf), np.full((len(P), 3), -np.inf)
        np.minimum.at(low, place, way)
        np.maximum.at(high, place, way)
        apart |= (high - low).max(1)[place] > 1e-6
    return apart


def trim(me, least):
    """Forget the shapes that don't touch this mesh, where no point goes further than least. Returns whether any is left."""
    kept = False
    for name, way in read(me).items():
        if np.abs(way).max(initial=0) > least:
            kept = True
        else:
            me.attributes.remove(me.attributes[name])
    return kept


def turn(me, M):
    """Turn and scale them as the mesh is about to be."""
    M = np.array(M)[:3, :3]
    for name, way in read(me).items():
        me.attributes[name].data.foreach_set("vector", (way @ M.T).astype(np.float32).ravel())


def give(ob, src):
    """Make shape keys of them again, by the names and with the movement they had."""
    P, ways, keys = _read(ob.data.vertices, "co"), read(ob.data), src.data.shape_keys
    for i, old in enumerate(keys.key_blocks):
        k = ob.shape_key_add(name=old.name, from_mix=False)
        k.data.foreach_set("co", (P + ways.get(NAME % i, 0)).ravel())
        k.slider_min, k.slider_max, k.value, k.mute = old.slider_min, old.slider_max, old.value, old.mute
    replay(keys, ob.data.shape_keys)


def replay(src, to):
    """Let one thing move as another does: its action, its drivers, and the clips that wait on its tracks."""
    was = src.animation_data
    if not was:
        return
    now = to.animation_data_create()
    if was.action:
        now.action = was.action
        if getattr(was, "action_slot", None):
            now.action_slot = was.action_slot
    for d in was.drivers:
        now.drivers.from_existing(src_driver=d)
    for t in was.nla_tracks:
        row = now.nla_tracks.new()
        row.name, row.mute = t.name, t.mute
        for x in t.strips:
            if x.action:
                y = row.strips.new(x.name, int(x.frame_start), x.action)
                if getattr(x, "action_slot", None):
                    y.action_slot = x.action_slot
