"""The same pieces in a scene that counts in centimetres."""

from pathlib import Path
import runpy

import bpy
from mathutils import Matrix

runpy.run_path(str(Path(__file__).with_name("pieces.py")))
bpy.context.view_layer.update()
for ob in bpy.context.scene.objects:
    if ob.parent is None:
        ob.matrix_world = Matrix.Scale(100, 4) @ ob.matrix_world
bpy.context.scene.unit_settings.scale_length = 0.01
