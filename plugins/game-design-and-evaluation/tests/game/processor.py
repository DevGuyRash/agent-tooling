"""Build from a saved scene, with small proof pictures, and report what reaches Cycles."""
from pathlib import Path

import bpy
import cycles

from gde import look

bpy.ops.wm.open_mainfile(filepath=str(Path("Stall.blend").absolute()), load_ui=False, use_scripts=False)
tiles = look.tiles


def small(*args, **kwargs):
    return tiles(*args, **dict(kwargs, size=96))


def heard(work):
    def run(engine, depsgraph, *args):
        prefs = bpy.context.preferences.addons["cycles"].preferences
        print("DEVICE", work.__name__, depsgraph.scene_eval.cycles.device, prefs.compute_device_type)
        return work(engine, depsgraph, *args)

    return run


look.tiles = small
cycles.engine.render = heard(cycles.engine.render)
cycles.engine.bake = heard(cycles.engine.bake)
