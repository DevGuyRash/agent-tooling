"""A builder whose second frame is cancelled after the first was actually written."""
from types import SimpleNamespace

import bpy
import studio

bpy.ops.mesh.primitive_cube_add()
scene = bpy.context.scene
scene.cycles.device = "CPU"
studio.auto_engine = lambda work: "cpu"
render = bpy.ops.render.render
calls = []


def interrupted(**options):
    calls.append(scene.frame_current)
    assert scene.cycles.device == "CPU"
    if len(calls) == 2:
        print("second frame cancelled")
        return {"CANCELLED"}
    return render(**options)


bpy.ops.render = SimpleNamespace(render=interrupted)
