"""Let Blender keep the render graph for successive views of a still model."""
from pathlib import Path
import tempfile

import bpy

from . import taking


def _hooks():
    return {(name, id(fn)) for name in dir(bpy.app.handlers) if name.startswith(("render_", "frame_change_", "depsgraph_update_"))
            for fn in getattr(bpy.app.handlers, name)}


STARTUP = _hooks()  # before a model script can install code that changes the scene between pictures


def fixed():
    """Only the studio camera and lights may change when we use frame numbers for views."""
    scene = bpy.context.scene
    if not scene.render.engine.startswith("BLENDER_EEVEE") or _hooks() - STARTUP:
        return False
    mods = [mod for ob in scene.objects for mod in ob.modifiers]
    if not mods or not all(mod.type == "SUBSURF" and mod.show_render and mod.render_levels and not getattr(mod, "use_adaptive_subdivision", False) for mod in mods):
        return False
    if bpy.data.shape_keys or scene.background_set or scene.rigidbody_world or scene.timeline_markers or scene.render.use_motion_blur or scene.render.use_stamp:
        return False
    if any(ob.is_instancer or ob.particle_systems or ob.constraints or ob.type not in {"MESH", "EMPTY", "LIGHT", "CAMERA"} for ob in scene.objects):
        return False
    if any(image.source in {"MOVIE", "SEQUENCE"} for image in bpy.data.images):
        return False
    return not any(getattr(block, "animation_data", None) or getattr(getattr(block, "node_tree", None), "animation_data", None) for block in bpy.data.user_map())


def _run(folder, count, pose):
    """One camera position per frame. Check the files too, since Blender can finish without producing all of them."""
    scene = bpy.context.scene
    render = scene.render
    render.filepath = str(folder / "####.png")
    paths = [folder / f"{i:04}.png" for i in range(1, count + 1)]
    taken = []

    def aim(scene, *_):
        if len(taken) < count and scene.frame_current == len(taken) + 1:
            pose(len(taken))
            taken.append(scene.frame_current)

    def draw():
        taking.finished(bpy.ops.render.render(animation=True))

    bpy.app.handlers.frame_change_pre.append(aim)
    try:
        trouble = taking._tried(draw, seen=lambda: len(taken) == count and all(path.is_file() for path in paths))
        return [] if trouble else paths
    finally:
        bpy.app.handlers.frame_change_pre.remove(aim)


def series(paths, pose, notes=None):
    """For a fixed model and one picture size. On any doubt use the usual individual stills, including their retries and reports."""
    if len(paths) < 2:
        return False
    scene = bpy.context.scene
    before = scene.frame_start, scene.frame_end, scene.frame_step, scene.frame_current, scene.frame_subframe, scene.render.filepath
    try:
        scene.frame_start, scene.frame_end, scene.frame_step = 1, len(paths), 1
        with tempfile.TemporaryDirectory(prefix="views-", dir=paths[0].parent) as work:
            made = _run(Path(work), len(paths), pose)
            if not made or any(taking.broken(path) not in ("", taking.BLACK) for path in made):
                return False
            if notes is not None:
                with taking.small(4 * taking.BLOCKS, 4) as small:
                    checks = _run(small.parent, len(paths), pose)
                    if not checks:
                        return False
                    blocks = [taking._blocks(path) for path in checks]
                for i, (path, check) in enumerate(zip(made, blocks)):
                    pose(i)
                    scene.render.filepath = str(path)
                    note = taking._all_there(taking._still, path, check)
                    if note and note not in notes:
                        notes.append(note)
            for source, path in zip(made, paths):
                source.replace(path)
            return True
    finally:
        scene.frame_start, scene.frame_end, scene.frame_step, frame, subframe, scene.render.filepath = before
        scene.frame_set(frame, subframe=subframe)
