"""Says how large each picture in a game file is, and its colour and alpha on average."""

import json
import sys

import bpy
import numpy as np

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
found = {image.name: [*image.size, *np.array(image.pixels[:]).reshape(-1, 4).mean(0).round(3).tolist()] for image in bpy.data.images if image.size[0]}
print("FOUND", json.dumps(found))
