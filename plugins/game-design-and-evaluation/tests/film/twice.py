"""Films the same moment twice into the same folder, as film.py does when the graphics have failed halfway and it goes on without them."""

import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import bpy
import studio

from gde import door, look, movie

choose = look.device


def card(*args, **kwargs):
    # Exercise the same choice even on a machine without a card.
    kind = choose(*args, **kwargs)
    if kind == "CPU" and not args:
        bpy.context.scene.cycles.device = "GPU"
        return "HIP"
    return kind


door.open_any(sys.argv[-1])
with tempfile.TemporaryDirectory() as work, patch.object(studio, "auto_engine", return_value="cpu"):
    scene = bpy.context.scene
    scene.cycles.device = "CPU"
    scene.cycles.keyframe_insert("device", frame=1)
    saved = str(Path(work, "animated.blend"))
    bpy.ops.wm.save_as_mainfile(filepath=saved)
    door.open_any(saved)
    bpy.context.scene.frame_set(1)
    look.device = card
    for engine in "auto", "cpu":
        if engine == "cpu":
            assert (Path(work) / "gpu").exists()
            bpy.context.scene.cycles.denoising_use_gpu = True
        movie.film(work, json.dumps(dict(out=f"{work}/film.mp4", kind=".mp4", pixels=None, colours=64, size=[32, 32], view="front", clip="Leap", time=None, turn=False, fps=4, engine=engine)))
assert bpy.context.scene.cycles.device == "CPU" and not bpy.context.scene.cycles.denoising_use_gpu
print("FILMED TWICE")
