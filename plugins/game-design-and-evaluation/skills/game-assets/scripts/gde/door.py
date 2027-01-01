"""Open whatever somebody built, however they built it."""
from contextlib import contextmanager, nullcontext
import fnmatch
from functools import lru_cache
import hashlib
import json
import os
import re
import runpy
import sys
import tempfile
import traceback
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
import belongings
import measure
import revisions
import scene
import wants
from . import look, origins

GLTF = belongings.GLTF
KINDS = {".fbx": "import_scene.fbx", ".obj": "wm.obj_import", ".ply": "wm.ply_import",
         ".stl": "wm.stl_import", ".usd": "wm.usd_import", ".usda": "wm.usd_import", ".usdc": "wm.usd_import", ".usdz": "wm.usd_import"}

opened = ""         # what it was asked to open last
LISTENS = False     # whether it notes which line of a program made what: see origins.py
KEEPS = False       # whether what a model was photographed on counts as part of it: see set_aside()


@bpy.app.handlers.persistent
def _choose_device(file="", *_):
    """Apply the device default after a reset or file load, leaving a saved scene's engine alone."""
    look.device(keep_engine=bool(file))


@bpy.app.handlers.persistent
def _baking(*_):
    look.processor(bpy.context.scene, baking=True)


@contextmanager
def _beside(path, argv):
    """Give each build its own imports, including when two versions use the same helper names."""
    cwd, search, args = os.getcwd(), sys.path[:], sys.argv
    prefix, disabled = sys.pycache_prefix, sys.dont_write_bytecode
    # A local scene.py or look.py must win even if the command already imported its own.
    root = Path(__file__).resolve().parents[1]
    shadowed = {name for name, module in sys.modules.copy().items()
              if "." not in name and (file := getattr(module, "__file__", None)) and root in Path(file).parents
              and ((path.parent / (name + ".py")).is_file() or (path.parent / name / "__init__.py").is_file())}
    hidden = {name: module for name, module in sys.modules.copy().items() if name.partition(".")[0] in shadowed}
    for name in hidden:
        del sys.modules[name]
    modules = set(sys.modules)
    try:
        # Ignore even existing bytecode. A same-size edit in the same second can look current.
        with tempfile.TemporaryDirectory() as cache:
            sys.pycache_prefix, sys.dont_write_bytecode = cache, True
            sys.path.insert(0, str(path.parent))
            if begun := revisions.begun_in(path) or (os.environ.get("GDE_FROM") if argv is None else None):  # look, facts and show start their workers in scratch
                os.chdir(begun)
            sys.argv = argv if argv is not None else [str(path), "--"]
            yield
    finally:
        sys.pycache_prefix, sys.dont_write_bytecode = prefix, disabled
        sys.path[:], sys.argv = search, args
        os.chdir(cwd)
        known, then = [Path(os.path.abspath(folder)) for folder in search if folder], revisions.source(path)[0]
        # Before any of them goes, since a package without a file of its own asks the one around it where it lies.
        come = {name: [Path(one).absolute() for one in (getattr(module, "__file__", None), *getattr(module, "__path__", ())) if one] for name, module in sys.modules.copy().items() if name not in modules}
        for name, places in come.items():
            # What the program brought along goes, wherever it lies, or the next version would be built with it. What's installed stays, since much of that can't be taken in twice.
            if any(path.parent in one.parents or then in one.parents or not (any(folder in one.parents for folder in known) or _installed(one)) for one in places):
                sys.modules.pop(name, None)
        sys.modules.update(hidden)


def _installed(file):
    """Whether a package manager put this file where it is, which keeps a list of what it put there. In dist-packages, which only some systems have, all of it is theirs."""
    return any(folder.name == "dist-packages" or folder.name == "site-packages" and file.relative_to(folder).as_posix() in _put_in(folder) for folder in file.parents)


@lru_cache(None)
def _put_in(folder):
    """What package managers put in there, its folders too."""
    with_ = [line.rpartition(",")[0].rpartition(",")[0].strip('"') for told in folder.glob("*.dist-info/RECORD") for line in told.read_text(encoding="utf-8", errors="replace").splitlines()]
    return {name for file in with_ for name in (file, *(one.as_posix() for one in Path(file).parents))}


def build(path, *, command=False, argv=None):
    """Build a scene in place. Relative filenames start in the caller's working directory."""
    path = Path(path).absolute()
    handlers = bpy.app.handlers
    hooks = [(handlers.load_post, _choose_device), (handlers.render_pre, look.processor), (handlers.object_bake_pre, _baking)]
    added = [(group, hook) for group, hook in hooks if hook not in group]
    for group, hook in added:
        group.append(hook)
    try:
        belongings.strangers.clear()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with _beside(path, argv):
            try:
                with origins.listening(path) if LISTENS else nullcontext():
                    runpy.run_path(str(path), run_name="__main__")
            except SystemExit as error:
                if command or error.code not in (None, 0):
                    raise
            if not command:
                _keep_resources(path)
                bpy.context.view_layer.update()
    except (Exception, SystemExit) as error:
        if command or isinstance(error, scene.Problem):  # which says all there is to say
            raise
        frames = traceback.extract_tb(error.__traceback__)
        frame = next((f for f in reversed(frames) if path.parent in Path(f.filename).parents), frames[-1])
        file, line = (error.filename, error.lineno) if isinstance(error, SyntaxError) and error.filename else (frame.filename, frame.lineno)
        raise scene.Problem(f"{revisions.name(file)}, line {line}: {type(error).__name__}: {error}") from None
    finally:
        for group, hook in added:
            if hook in group:
                group.remove(hook)


def _keep_resources(path):
    """Blender may read a file long after the script and in another working directory. What a program of another moment reads is gone by then, so the scene takes that along."""
    base = os.path.dirname(bpy.data.filepath) or os.getcwd()

    def absolute(name):
        return os.path.abspath(bpy.path.abspath(name, start=base))

    for library in bpy.data.libraries:
        if not library.parent:
            library.filepath = absolute(library.filepath)
    for blocks in (bpy.data.fonts, bpy.data.volumes, bpy.data.cache_files, bpy.data.sounds, bpy.data.movieclips):
        for block in blocks:
            if block.filepath and block.filepath != "<builtin>" and not block.library and not getattr(block, "packed_file", None):
                block.filepath = absolute(block.filepath)
    for tree in bpy.data.node_groups:
        if not tree.library:
            for node in tree.nodes:
                if node.bl_idname.startswith(belongings.READS):
                    source = node.inputs.get("Path")
                    if source and not source.is_linked and source.default_value:
                        source.default_value = absolute(source.default_value)
    for image in bpy.data.images:
        if image.filepath and not image.library and not image.packed_file:
            image.filepath_raw = absolute(image.filepath)
        if image.users and image.is_dirty and not image.library and image.source in ("GENERATED", "FILE", "TILED"):
            image.pack()
            if not image.packed_file:
                raise RuntimeError(f"could not pack painted image {image.name}")
    if revisions.moment(path):
        for block in (*bpy.data.images, *bpy.data.fonts, *bpy.data.sounds):
            if block.filepath and block.filepath != "<builtin>" and not block.library and not block.packed_file and os.path.isfile(block.filepath):
                block.pack()
        if left := sorted({os.path.basename(file) for file in belongings.drawn_on(path) if revisions.moment(file)}):
            print(f"{revisions.name(path)}: a .blend that's saved of it can't hold {', '.join(left)}, and lacks what's made of that. A .glb has all of it")


def snapshot(path, folder):
    """Private scene shared by all workers reading this script during one command."""
    return folder / (hashlib.sha256(os.fsencode(path)).hexdigest() + ".blend")


def built(path, folder, reopen=False):
    """Measure and draw one build. Only a named program can create this private copy."""
    if not folder:
        return build(path)
    saved = snapshot(path, folder)
    if not saved.exists():
        with saved.with_suffix(".lock").open("a+b") as lock:
            _exclusive(lock)
            if not saved.exists():
                failure = saved.with_suffix(".error")
                if failure.exists():
                    raise scene.Problem(failure.read_text(encoding="utf-8"))
                try:
                    before = _callbacks()
                    build(path)
                    if extra := _callbacks() - before:
                        raise scene.Problem(f"{path.name}: a Blender scene cannot store {next(iter(extra))[0]} callbacks. Bake the animation to keyframes")
                    _save(saved, path)
                except scene.Problem as error:
                    failure.write_text(str(error), encoding="utf-8")
                    raise
                if not reopen:
                    return
    # A script's nodes can read its inputs. The import rules for unsolicited files
    # would instead judge these paths against the temporary folder.
    belongings.strangers.clear()
    if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(saved), load_ui=False, use_scripts=False):
        raise scene.Problem(f"Blender could not reopen the scene built by {path.name}")
    bpy.context.view_layer.update()
    _drivers(path)


def _exclusive(lock):
    """Two readings of one model can start together. Closing the file or losing the worker releases the lock."""
    if os.name == "nt":
        import errno
        import msvcrt
        import time

        while True:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError as error:
                if error.errno != errno.EACCES:
                    raise
                time.sleep(.1)
    else:
        import fcntl

        fcntl.flock(lock, fcntl.LOCK_EX)


def _callbacks():
    return {(name, id(callback)) for name in ("frame_change_pre", "frame_change_post", "depsgraph_update_pre", "depsgraph_update_post")
            for callback in getattr(bpy.app.handlers, name)}


def _drivers(path):
    """Blender evaluates some Python expressions even with auto-execution disabled."""
    for block in bpy.data.user_map():
        for owner in (block, getattr(block, "node_tree", None), getattr(block, "compositing_node_group", None)):
            animation = getattr(owner, "animation_data", None)
            for curve in animation.drivers if animation else ():
                driver = curve.driver
                if driver.type == "SCRIPTED" and not driver.is_valid:
                    raise scene.Problem(f"{path.name}: cannot restore Python driver {driver.expression!r} on {block.name}. Bake it to keyframes before reopening the scene")


def _save(saved, path):
    for tree in bpy.data.node_groups:
        for node in tree.nodes:
            if node.bl_idname.startswith(belongings.READS) and (source := node.inputs.get("Path")) and source.is_linked:
                raise scene.Problem(f"{path.name}: cannot preserve a computed file path on {node.name}. Set the path directly before reopening the scene")
    with tempfile.TemporaryDirectory(dir=saved.parent) as folder:
        copy = Path(folder, saved.name)
        if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(copy), copy=True, relative_remap=False):
            raise scene.Problem(f"Blender could not keep the scene built by {path.name}")
        copy.replace(saved)


def open_any(path, only=None, *, command=False):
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
        try:
            build(path, command=command, argv=sys.argv[:])
        except scene.Problem as error:
            raise SystemExit(f"error: {error}") from None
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
    aside = [o for o in stage() if not named(o, only or ())] if kind in belongings.SCENES else []        # nobody exports their studio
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


def stage(obs=None, floor=False):
    """The studio floor or backdrop around a model: a few big plain surfaces, several times the size of everything else together. A door is also far larger than its knob,
    so it takes a bare sheet, a slab nearly as thin as one, if the rest stands on it, or something that's called a studio or a backdrop. floor: whether a sheet has to lie under the rest as well."""
    obs = look.shown(obs)
    dg = bpy.context.evaluated_depsgraph_get()
    box = {o: np.array([o.matrix_world @ Vector(c) for c in o.evaluated_get(dg).bound_box]) for o in obs}
    size = {o: float(np.linalg.norm(np.ptp(b, 0))) for o, b in box.items()}
    big = sorted(obs, key=size.get, reverse=True)

    def bare(o, rest):
        if re.search("studio|backdrop|seamless|cyclorama|infinity", o.name, re.I):
            return True
        low, high, foot, top = box[o].min(0), box[o].max(0), rest.min(0), rest.max(0)
        under = high[2] - low[2] <= max(high[:2] - low[:2]) / 50 and (low[2] + high[2]) / 2 <= foot[2] + (top[2] - foot[2]) / 20 and (low[:2] <= foot[:2]).all() and (high[:2] >= top[:2]).all()
        if floor and not under:
            return False
        me = o.evaluated_get(dg).data if o.type == "MESH" else None
        if me is None or not 0 < len(me.polygons) < 300:
            return False
        thin, across, _ = sorted(o.dimensions)
        if under and thin < across / 100:         # a slab that's no thicker than that is a floor too
            return True
        at, edge, ends = np.empty(len(me.vertices) * 3), np.empty(len(me.loops), np.int32), np.empty(len(me.edges) * 2, np.int32)
        me.vertices.foreach_get("co", at)
        me.loops.foreach_get("edge_index", edge)
        me.edges.foreach_get("vertices", ends)
        at = at.reshape(-1, 3)
        # By where its corners are, since a game file has a corner of its own for each face that meets there, and a box would be six sheets.
        _, spot = np.unique(np.round((at - at.min(0)) / max(np.ptp(at, 0).max(), 1e-12) * 1e5), axis=0, return_inverse=True)
        _, many = np.unique(np.sort(spot.reshape(-1)[ends.reshape(-1, 2)[edge]], 1), axis=0, return_counts=True)
        return bool((many == 1).any())         # a sheet has a rim, a solid has none
    for k in range(min(6, len(big) - 1), 0, -1):        # the largest few that all dwarf the rest
        rest = np.concatenate([box[o] for o in big[k:]])
        if size[big[k - 1]] > 3 * np.linalg.norm(np.ptp(rest, 0)) and all(bare(o, rest) for o in big[:k]):
            return big[:k]
    return []


def set_aside(path, guess=True):
    """Hides what the scene that's open was photographed on, as long as nobody counts it as part of the model, and gives those objects. A game file can hold that as well: whoever writes one
    with all that's in a scene has the ground in it, and a thing on a sheet two hundred metres wide is a dot in every picture. Nobody exports their studio, though, so there a wall with a switch on it
    is the model, and so are wings: only what lies under the foot of all the rest and reaches out past it on every side counts. path: the file that the scene came from. guess: whether to look for that as well, or to go by what says of itself that it's a stage."""
    some = [] if KEEPS else [ob for ob in bpy.context.scene.objects if ob.type in measure.SOLID and ob.get("stage") is True]
    for ob in some:
        ob.hide_render = True
    more = stage(floor=Path(path).suffix.lower() not in belongings.SCENES) if guess and not KEEPS else []
    for ob in more:
        ob.hide_render = True
    measure.ASIDE[:] = [ob.name for ob in some + more]
    return some + more
