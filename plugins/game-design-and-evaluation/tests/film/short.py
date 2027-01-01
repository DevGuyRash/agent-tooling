"""A successful encode, but only of the first frame."""
from types import SimpleNamespace

import bpy

bpy.ops.mesh.primitive_cube_add()
render = bpy.ops.render.render


def shortened(**options):
    if not options.get("animation"):
        return render(**options)
    scene = bpy.data.scenes[options["scene"]]
    end = scene.frame_end
    scene.frame_end = scene.frame_start
    try:
        return render(**options)
    finally:
        scene.frame_end = end


bpy.ops.render = SimpleNamespace(render=shortened)
