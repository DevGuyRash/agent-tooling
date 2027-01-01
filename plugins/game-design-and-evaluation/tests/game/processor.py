"""Build from a saved scene, with small proof pictures, and report what reaches Cycles."""
from pathlib import Path

import bpy
import cycles

from gde import look

bpy.ops.wm.open_mainfile(filepath=str(Path("Stall.blend").absolute()), load_ui=False, use_scripts=False)
scene = bpy.context.scene
scene.cycles.device, scene.cycles.denoising_use_gpu = "GPU", True
scene.render.use_border = scene.render.use_crop_to_border = True
scene.render.border_max_x = .5
if hasattr(scene.render.image_settings, "media_type"):
    scene.render.image_settings.media_type = "VIDEO"
scene.render.image_settings.file_format = "FFMPEG"
tiles = look.tiles


def small(*args, **kwargs):
    pictures = tiles(*args, **dict(kwargs, size=96))
    assert all(tile.shape[:2] == (96, 96) for tile in pictures)
    return pictures


def heard(work):
    def run(engine, depsgraph, *args):
        prefs = bpy.context.preferences.addons["cycles"].preferences
        print("DEVICE", work.__name__, depsgraph.scene_eval.cycles.device, prefs.compute_device_type, depsgraph.scene_eval.cycles.denoising_use_gpu)
        return work(engine, depsgraph, *args)

    return run


look.tiles = small
cycles.engine.render = heard(cycles.engine.render)
cycles.engine.bake = heard(cycles.engine.bake)
