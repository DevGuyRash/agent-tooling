"""Save a box of 200 mm on a floor 18 m wide, as somebody would who took its picture there."""
import sys

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=0.2)
bpy.context.object.name = "Thing"
bpy.ops.mesh.primitive_plane_add(size=18, location=(0, 0, -0.1))
bpy.context.object.name = "Floor"
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
