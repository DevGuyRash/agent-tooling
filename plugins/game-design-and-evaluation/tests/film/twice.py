"""Films the same moment twice into the same folder, as film.py does when the graphics have failed halfway and it goes on without them."""

import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import bpy
import studio

from gde import door, movie

door.open_any(sys.argv[-1])
# Cycles can still have a card where EEVEE cannot open a graphics context.
with tempfile.TemporaryDirectory() as work, patch.object(studio, "auto_engine", return_value="cpu"):
    bpy.context.scene.cycles.device = "GPU"
    for slow in False, True:
        if slow:
            assert (Path(work) / "gpu").exists()
            bpy.context.scene.cycles.denoising_use_gpu = True
        movie.film(work, json.dumps(dict(out=f"{work}/film.mp4", kind=".mp4", pixels=None, colours=64, size=[32, 32], view="front", clip="Leap", time=None, turn=False, fps=4, slow=slow)))
assert bpy.context.scene.cycles.device == "CPU" and not bpy.context.scene.cycles.denoising_use_gpu
print("FILMED TWICE")
