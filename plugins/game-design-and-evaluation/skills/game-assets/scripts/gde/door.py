"""Open whatever somebody built, however they built it."""
import fnmatch
import json
import os
import re
import sys
import bpy
import numpy as np
from mathutils import Vector
import belongings
import scene
import wants
from . import look

GLTF = (".glb", ".gltf")
KINDS = {".fbx": "import_scene.fbx", ".obj": "wm.obj_import", ".ply": "wm.ply_import",
         ".stl": "wm.stl_import", ".usd": "wm.usd_import", ".usda": "wm.usd_import", ".usdc": "wm.usd_import", ".usdz": "wm.usd_import"}

opened = ""         # what it was asked to open last


@bpy.app.handlers.persistent
def _choose_device(file="", *_):
    """Apply the device default after a reset or file load, leaving a saved scene's engine alone."""
    look.device(keep_engine=bool(file))


@bpy.app.handlers.persistent
def _baking(*_):
    look.processor(bpy.context.scene, baking=True)


def open_any(path, only=None):
    """The scene in a .blend, a game file or any common 3D format, or the one a .py script builds, in metres. only: names of parts that are wanted, however much one looks like a backdrop."""
    global opened
    opened = path = os.path.abspath(path)
    kind = os.path.splitext(path)[1].lower()
    if kind == ".blend":
        with belongings.only_its_own(path):
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        if _choose_device not in bpy.app.handlers.load_post:
            _choose_device(path)
    elif kind == ".py":
        handlers = bpy.app.handlers
        hooks = [(handlers.load_post, _choose_device), (handlers.render_pre, look.processor), (handlers.object_bake_pre, _baking)]
        added = [(group, hook) for group, hook in hooks if hook not in group]
        for group, hook in added:
            group.append(hook)
        try:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            sys.path.insert(0, os.path.dirname(path))
            with open(path, encoding="utf-8") as f:
                exec(compile(f.read(), path, "exec"), {"__name__": "__main__", "__file__": path})
        finally:
            for group, hook in added:
                if hook in group:
                    group.remove(hook)
    elif kind in GLTF or kind in KINDS:

        def read(rate=None):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            if rate:
                bpy.context.scene.render.fps = rate
            try:
                with belongings.only_its_own(path):
                    if kind in GLTF:
                        scene.import_gltf(path)
                    else:
                        group, name = KINDS[kind].split(".")
                        getattr(getattr(bpy.ops, group), name)(filepath=path)
            except belongings.Stranger as error:
                raise SystemExit("error: %s" % error)
        read()
        if kind in GLTF:
            if (rate := _pace()) != bpy.context.scene.render.fps:
                read(rate)
            for curve in _curves():
                at = _keys(curve)
                at[::2] = _whole(at[::2])
                curve.keyframe_points.foreach_set("co", at)
                curve.update()
            for strip in _strips():
                start, end = _whole(np.array([strip.action_frame_start, strip.action_frame_end]))
                strip.action_frame_start, strip.action_frame_end = start, end
                strip.frame_start_ui = start            # the importer files each clip a frame late, which isn't how anybody meant it
        for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere") and not o.users_scene]:
            bpy.data.objects.remove(o)          # the importer's own picture of a bone
        _choose_device()
    else:
        raise SystemExit("%s: not a 3D file this can open. It takes .blend .py %s" % (path, " ".join((*GLTF, *KINDS))))
    if kind != ".py" and belongings.strangers:
        print(wants.STRANGERS.format(names=", ".join(belongings.strangers)))
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    _in_metres()
    aside = [o for o in stage() if not named(o, only or ())] if kind in (".blend", ".py") else []        # nobody exports their studio
    for o in aside:
        o["stage"] = True
    if aside:
        print("set aside as the backdrop it was photographed on: %s. If it belongs to the model, name it: --only %s --only ..." % (
            ", ".join(o.name for o in aside[:6]), repr(aside[0].name)))


def tell_saves(mark):
    """Tell of every .blend that is saved from now on, each in a line that begins with this mark, as its path and whether there was none before, for whoever wants to know what a script of somebody's own has made."""
    new = {}

    @bpy.app.handlers.persistent
    def saves(file, *_):
        new.setdefault(file, not os.path.exists(file))

    @bpy.app.handlers.persistent
    def saved(file, *_):
        if file:        # Blender's own start-up file has no name
            sys.__stdout__.write("\n%s%s\n" % (mark, json.dumps((os.path.abspath(file), new.get(file, False)))))      # at once, since Blender writes there too
            sys.__stdout__.flush()
    bpy.app.handlers.save_pre.append(saves)
    bpy.app.handlers.save_post.append(saved)


def _strips():
    return [s for o in (*bpy.data.objects, *bpy.data.shape_keys) if o.animation_data for t in o.animation_data.nla_tracks for s in t.strips]


def _curves():
    return [c for a in bpy.data.actions for layer in a.layers for part in layer.strips for bag in part.channelbags for c in bag.fcurves]


def _keys(curve):
    """Frame and value of every key, one after the other."""
    keys = np.empty(len(curve.keyframe_points) * 2, np.float32)
    curve.keyframe_points.foreach_get("co", keys)
    return keys


def _whole(frames):
    """Frames that miss a whole one by no more than seconds lose when they're rounded, put right. A clip that ends at 124.99999 would go out as 124."""
    return np.where(np.abs(frames - np.round(frames)) < .05, np.round(frames), frames)


def _pace():
    """The rate at which every key of a game file falls on a frame. The file only tells seconds, and opened at another rate its clips lose their ends as soon as they're written in whole frames."""
    at = [0., *(x for curve in _curves() for x in np.unique(_keys(curve)[::2]))]
    at = np.unique(np.round(at, 3)) / bpy.context.scene.render.fps
    off = {rate: np.abs(at - np.round(at * rate) / rate).max() for rate in range(24, 241)}
    return next((rate for rate in off if off[rate] < max(.0005, .001 * at[-1])), min(off, key=off.get))


def named(o, names):
    """Whether any of these fits its name, with * for anything."""
    return any(fnmatch.fnmatch(o.name, n) for n in names)


def _in_metres():
    """A scene can count in centimetres or feet. Everything here, and every game file, counts in metres."""
    s = bpy.context.scene
    unit = s.unit_settings.scale_length if s.unit_settings.system != "NONE" else 1
    if abs(unit - 1) < 1e-6:
        return
    whole = bpy.data.objects.new("in metres", None)
    s.collection.objects.link(whole)
    whole.scale = (unit,) * 3
    for o in [o for o in s.objects if o.parent is None and o != whole]:
        o.matrix_parent_inverse.identity()
        o.parent = whole
    s.unit_settings.scale_length = 1
    bpy.context.view_layer.update()
    print("the scene counts %g m as 1, so everything now hangs on one empty, 'in metres', that makes it true to size" % unit)


def stage(obs=None):
    """The studio floor or backdrop around a model: a few big plain surfaces, several times the size of everything else together. A door is also far larger than its knob,
    so it takes a bare sheet, or something that's called a studio or a backdrop."""
    obs = look.shown(obs)
    dg = bpy.context.evaluated_depsgraph_get()
    box = {o: np.array([o.matrix_world @ Vector(c) for c in o.evaluated_get(dg).bound_box]) for o in obs}
    size = {o: float(np.linalg.norm(np.ptp(b, 0))) for o, b in box.items()}
    big = sorted(obs, key=size.get, reverse=True)

    def bare(o):
        if re.search("studio|backdrop|seamless|cyclorama|infinity", o.name, re.I):
            return True
        me = o.evaluated_get(dg).data if o.type == "MESH" else None
        if me is None or not 0 < len(me.polygons) < 300:
            return False
        edge = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("edge_index", edge)
        return bool((np.bincount(edge) == 1).any())         # a sheet has a rim, a solid has none
    for k in range(min(6, len(big) - 1), 0, -1):        # the largest few that all dwarf the rest
        rest = np.concatenate([box[o] for o in big[k:]])
        if size[big[k - 1]] > 3 * np.linalg.norm(np.ptp(rest, 0)) and all(bare(o) for o in big[:k]):
            return big[:k]
    return []
