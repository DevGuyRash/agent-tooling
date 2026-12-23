"""Puts a set-up of camera, light and ground round things of awkward sizes, and prints what came of each as JSON: {the thing: {out: how far it sticks out of the picture where all of it should be in it,
as a share of that, dark: the darkest of the picture and most: the brightest, as somebody sees them, where it was drawn, jump: how far the camera goes from the last picture of a film to the first, and
step: how far it goes at most between any two others, stays: what's different once it's taken away}}."""
import json
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rigs"))
import models  # noqa: E402

import rigs  # noqa: E402

THINGS = {"a coin": (0.024, 0.024, 0.002), "a sword": (0.12, 0.03, 1.1), "a crate": (1.0, 1.0, 1.0), "a train": (4.0, 26.0, 5.0)}
NAME = sys.argv[-1]


def one(things, drawn=False):
    scene, told = bpy.context.scene, dict(out=0.0)
    if drawn:  # as models.picture() leaves it, or that would count as something that stays
        scene.render.filepath, scene.render.image_settings.file_format, scene.render.image_settings.color_mode = str(Path(bpy.app.tempdir, "seen.exr")), "OPEN_EXR", "RGBA"
    before = models.state()
    with rigs.set_up(things, NAME, (160, 100), gain=None if drawn else 1) as made:
        if drawn:
            told["dark"], told["most"] = (float(np.clip(value, 0, 1) ** (1 / 2.2)) for value in np.percentile(models.picture().mean(2), (2, 98)))
        for view, how in zip(made.views, rigs.CAMERAS[rigs.SETUPS[NAME].camera]):
            made.look(view)
            if how.on == "all":
                spots = np.array([world_to_camera_view(scene, scene.camera, ob.matrix_world @ Vector(corner)) for ob in things for corner in ob.bound_box])
                told["out"] = max(told["out"], float(-spots[:, :2].min()), float(spots[:, :2].max() - 1))
        made.film(seconds=3)
        now, size, stood = scene.frame_current, max(max(ob.dimensions) for ob in things), []
        for frame in range(scene.frame_start, scene.frame_end + 1):
            scene.frame_set(frame)
            stood.append(np.array(scene.camera.matrix_world)[:3] / [1, 1, 1, size])
        scene.frame_set(now)
        told["jump"], told["step"] = float(np.abs(stood[-1] - stood[0]).max()), float(np.abs(np.diff(stood, axis=0)).max())
    now = models.state()
    return dict(told, stays=[key for key in {*before, *now} if before.get(key) != now.get(key)])


found = {}
for says, size in THINGS.items():
    models.fresh()
    found[says] = one([models.box("Thing", size)], drawn=says == "a crate")
models.fresh()
found["a lamp"] = one([models.box("Foot", (0.3, 0.3, 0.1)), models.box("Flame", (0.2, 0.2, 0.3), (0, 0, 0.1), models.paint("flame", (1, 0.6, 0.2), glow=4))], drawn=True)
print("LIT " + json.dumps(found))
