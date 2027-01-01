"""A black card render in a film made of layers. Follow the retry through to the worker's reply."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import bpy
import numpy as np

from gde import look
from photo import Shot, worker


def draw(**options):
    scene = bpy.context.scene
    print("DRAW", scene.cycles.device)
    look.save(scene.render.filepath, np.full((48, 48, 3), float(scene.cycles.device == "CPU")))
    return {"FINISHED"}


look.device = lambda **kwargs: "HIP"
bpy.ops.render = SimpleNamespace(render=draw)
model = sys.argv[-1]
layer = dict(place=[0, 0, 48, 48], shot=Shot(model, frame=(-1, 0, 1, 2)), shade=False, fade=1, part="")
film = dict(model=model, moments=[dict(line=None, grounds=[0, 0], layers=[layer])], grounds=[[]], page=[48, 48], dots=[48, 48], scale=1)
with tempfile.TemporaryDirectory() as folder:
    worker.film(dict(film=film, frames=[0], folder=folder, quality="good", engine="gpu"))
    assert Path(folder, "00000.png").is_file()
