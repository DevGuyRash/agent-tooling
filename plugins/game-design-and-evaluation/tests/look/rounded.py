"""Same asymmetric model at frame one. Only the second changes at frame two."""
from pathlib import Path
import sys

import bpy

folder = Path(sys.argv[-1])
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.object
ob.name = "Rounded"
ob.data.vertices[0].co.y += 0.8
mod = ob.modifiers.new("Smooth", "SUBSURF")
mod.levels, mod.render_levels = 1, 2
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "still.blend"))
mod.keyframe_insert("render_levels", frame=1)
mod.render_levels = 1
mod.keyframe_insert("render_levels", frame=2)
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "moving.blend"))
