"""Exercise run.py through a factory reset and real renders."""
from pathlib import Path
import tempfile
import time

import bpy

from gde import look


def state():
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    return scene.render.engine, scene.cycles.device, prefs.compute_device_type, sorted((d.type, d.name) for d in prefs.devices if d.use)


def picture():
    scene = bpy.context.scene
    scene.cycles.samples, scene.cycles.use_denoising = 64, False
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    start, cpu = time.perf_counter(), time.process_time()
    result = bpy.ops.render.render()
    assert "FINISHED" in result
    print("render", state(), "seconds %.2f, CPU seconds %.2f" % (time.perf_counter() - start, time.process_time() - cpu))


initial = state()
print("script", initial)
assert initial[0] == "CYCLES"
look.device()
assert state() == initial, state()
assert bpy.context.scene.cycles.denoising_use_gpu == (initial[1] == "GPU")  # the card takes the grain out too
if initial[1] == "GPU":
    assert initial[2] != "NONE" and initial[3] and all(kind == initial[2] for kind, _ in initial[3])

bpy.ops.wm.read_factory_settings(use_empty=False)
assert state() == initial, state()
with tempfile.TemporaryDirectory() as folder:
    model = str(Path(folder, "cpu.blend"))
    bpy.context.scene.cycles.device = "CPU"
    bpy.ops.wm.save_as_mainfile(filepath=model)
    bpy.ops.wm.open_mainfile(filepath=model, load_ui=False, use_scripts=False)
    assert state() == initial, state()
    assert bpy.context.scene.cycles.denoising_use_gpu == (initial[1] == "GPU")
    picture()
scene = bpy.context.scene
scene.cycles.device = "CPU"
picture()
assert scene.cycles.device == "CPU"

print("DEVICE CHECKED")
