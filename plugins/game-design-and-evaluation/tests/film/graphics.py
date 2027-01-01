"""A machine with EEVEE but no Cycles card, or with both and failing EEVEE."""
import os
import sys
from types import SimpleNamespace

import bpy
import numpy as np

if "KIT" in os.environ:
    sys.path.insert(0, os.environ["KIT"])
import studio
from gde import look

bpy.ops.mesh.primitive_cube_add()
scene = bpy.context.scene
mode = os.environ.get("FAIL_EEVEE")
fail = mode == "yes"
scene.cycles.device = "CPU"
scene.cycles.keyframe_insert("device", frame=1)
calls = []


def probe(work):
    if mode in ("crash", "both", "none", "fade"):
        return "cpu"
    (work / "gpu").touch()
    return "eevee"


def device(*args, **kwargs):
    scene = bpy.context.scene
    if mode in ("crash", "both"):
        os._exit(23)  # simulate the driver ending Blender before discovery returns
    scene.cycles.device = "GPU" if (fail or mode == "fade") and not look.CPU_ONLY else "CPU"
    return "HIP" if scene.cycles.device == "GPU" else "CPU"


def draw(**kwargs):
    scene = bpy.context.scene
    render = scene.render
    calls.append(render.engine)
    print("DREW", render.engine, scene.cycles.device)
    if mode == "both":
        raise RuntimeError("the camera is missing")
    if fail and render.engine.startswith("BLENDER_EEVEE"):
        raise RuntimeError("EEVEE failed")
    dots = np.ones((render.resolution_y, render.resolution_x, 3))
    if mode == "black" or mode == "fade" and len(calls) <= 2:
        dots.fill(0)
    elif len(calls) > 1:
        dots[10:-10, 10:-10] = 0
    look.save(render.filepath, dots)
    return {"FINISHED"}


studio.auto_engine, look.device = probe, device
bpy.ops.render = SimpleNamespace(render=draw)
