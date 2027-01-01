"""Which of our numbers a saved scene still has: run.py kept.py SCENE.blend"""
import sys

import bpy

bpy.ops.wm.open_mainfile(filepath=sys.argv[-1])
print("KEPT", sorted({one.name for mesh in bpy.data.meshes for one in mesh.attributes if "made" in one.name}))
