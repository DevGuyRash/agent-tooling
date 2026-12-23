"""Takes a toy that has everything, and a ball that has neither a layout nor a material, in every coat there is, one after another, and then the toy in all of them again from the last to the first. Prints
JSON for each {the coat: {the model: [how much of the picture it covers, how far the second picture is from the first]}}, or what went wrong. A coat stays on until the next, so what one of them left
behind would show in another."""
import json
from pathlib import Path
import tempfile

import bpy
import numpy as np

from checks.toy import toy
from photo import Shot, coats
from photo.reading import Opened
from photo.taking import Set, blurred


def dots(path):
    """What's seen of a picture, each dot as the mean of those around it, since no two are the same to the last one along an edge."""
    image = bpy.data.images.load(str(path))
    found = np.array(image.pixels[:], np.float32).reshape(image.size[1], image.size[0], 4)
    bpy.data.images.remove(image)
    found[..., :3] *= found[..., 3:]
    return blurred(found, 2)


found = {}
with tempfile.TemporaryDirectory() as folder:
    toy(Path(folder, "Toy.blend"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=(0, 0, 1), calc_uvs=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder, "Ball.blend")))
    for name, frame in ("Toy", (-1.6, -0.1, 1.6, 1.5)), ("Ball", (-1.6, 0.0, 1.6, 2.0)):
        file = str(Path(folder, f"{name}.blend"))
        taken, first = Set(Opened(file), "draft", "cpu"), {}
        for skin in [*coats.SKINS, *reversed(coats.SKINS)] if name == "Toy" else coats.SKINS:
            try:
                taken.take(Shot(file, frame=frame, skin=skin), (128, 64), str(Path(folder, "seen.png")))
                seen = dots(Path(folder, "seen.png"))
                found.setdefault(skin, {})[name] = [float((seen[..., 3] > 0.1).mean()), float(np.abs(first.setdefault(skin, seen) - seen).max())]
            except Exception as error:
                found.setdefault(skin, {})[name] = f"{type(error).__name__}: {error}"
print("WORN " + json.dumps(found))
