"""What a game file's own .blend holds: its pictures and materials by name, and how large it would be drawn."""

import json
import sys

import bpy

bpy.ops.wm.open_mainfile(filepath=sys.argv[-1])
render = bpy.context.scene.render
print("FOUND", json.dumps({"materials": sorted(bpy.data.materials.keys()), "images": sorted(image.name for image in bpy.data.images if image.source == "FILE"), "size": [render.resolution_x, render.resolution_y]}))
