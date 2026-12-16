"""Open whatever somebody built, however they built it."""
import os
import sys
import bpy
import numpy as np
from mathutils import Vector
from . import look

KINDS = {".glb": "import_scene.gltf", ".gltf": "import_scene.gltf", ".fbx": "import_scene.fbx", ".obj": "wm.obj_import", ".ply": "wm.ply_import",
         ".stl": "wm.stl_import", ".usd": "wm.usd_import", ".usda": "wm.usd_import", ".usdc": "wm.usd_import", ".usdz": "wm.usd_import"}


def open_any(path):
    """The scene in a .blend, a game file or any common 3D format, or the one a .py script builds."""
    path = os.path.abspath(path)
    kind = os.path.splitext(path)[1].lower()
    if kind == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    elif kind == ".py":
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sys.path.insert(0, os.path.dirname(path))
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), {"__name__": "__main__", "__file__": path})
    elif kind in KINDS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        group, name = KINDS[kind].split(".")
        getattr(getattr(bpy.ops, group), name)(filepath=path)
        for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere") and not o.users_scene]:
            bpy.data.objects.remove(o)          # the importer's own picture of a bone
    else:
        raise SystemExit("%s: not a 3D file this can open. It takes .blend .py %s" % (path, " ".join(KINDS)))
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    aside = stage()
    for o in aside:
        o["stage"] = True
    if aside:
        print("set aside as the photo stage: %s" % ", ".join(o.name for o in aside[:6]))


def stage(obs=None):
    """The studio floor, backdrop or sky around a model: a few big plain surfaces, several times the size of everything else together."""
    obs = look.shown(obs)
    dg = bpy.context.evaluated_depsgraph_get()
    box = {o: np.array([o.matrix_world @ Vector(c) for c in o.evaluated_get(dg).bound_box]) for o in obs}
    size = {o: float(np.linalg.norm(np.ptp(b, 0))) for o, b in box.items()}
    big = sorted(obs, key=size.get, reverse=True)
    for k in range(min(6, len(big) - 1), 0, -1):        # the largest few that all dwarf the rest
        rest = np.concatenate([box[o] for o in big[k:]])
        if size[big[k - 1]] > 3 * np.linalg.norm(np.ptp(rest, 0)) and all(len(o.evaluated_get(dg).data.polygons) < 3000 for o in big[:k] if o.type == "MESH"):
            return big[:k]
    return []
