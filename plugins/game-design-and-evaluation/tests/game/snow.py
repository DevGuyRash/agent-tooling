"""How much of the dark ball shows through the middle of its white cover, looking straight down."""

import json
from pathlib import Path
import sys

import bpy

found = {}
for path in Path(sys.argv[-1]).glob("Snow*.glb"):
    if "collision" in path.stem:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    ball = next(o for o in bpy.context.scene.objects if o.type == "MESH")

    def cell(x, y, z):
        hit, _, _, face = ball.ray_cast((5 * x, 5 * y, 5 * z), (0, 0, -z))
        assert hit
        return tuple(ball.data.uv_layers.active.data[ball.data.polygons[face].loop_start].uv)

    # Each solid colour has a single spot on the texture. The underside is all body.
    dark = cell(0.1, 0.1, -2)
    found[path.name] = sum(cell((i + 0.5) / 100, (j + 0.5) / 100, 2) == dark for i in range(-50, 50) for j in range(-50, 50))
print("FOUND", json.dumps(found))
