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
fail = os.environ.get("FAIL_EEVEE") == "yes"
scene.cycles.device = "CPU"
scene.cycles.keyframe_insert("device", frame=1)
calls = []


def probe(work):
    (work / "gpu").touch()
    return "eevee"


def device(*args, **kwargs):
    scene = bpy.context.scene
    scene.cycles.device = "GPU" if fail and not look.CPU_ONLY else "CPU"
    return "HIP" if scene.cycles.device == "GPU" else "CPU"


def draw(**kwargs):
    scene = bpy.context.scene
    render = scene.render
    calls.append(render.engine)
    print("DREW", render.engine, scene.cycles.device)
    if fail and render.engine.startswith("BLENDER_EEVEE"):
        raise RuntimeError("EEVEE failed")
    dots = np.ones((render.resolution_y, render.resolution_x, 3))
    if len(calls) > 1:
        dots[10:-10, 10:-10] = 0
    look.save(render.filepath, dots)
    return {"FINISHED"}


studio.auto_engine, look.device = probe, device
bpy.ops.render = SimpleNamespace(render=draw)
