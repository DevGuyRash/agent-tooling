"""A card even on a builder with only a processor. Start outside run.py to check imports without a script's handlers."""
from pathlib import Path
import sys
from unittest.mock import patch

import bpy

sys.path.insert(0, sys.argv[-2])
from gde import door, look


def card(*, keep_engine=False):
    bpy.context.scene.cycles.device = "GPU"
    return "HIP"


model = Path(sys.argv[-1])
saved = str(model.with_name("processor.blend"))
scene = bpy.context.scene
scene.render.engine, scene.cycles.device = "BLENDER_WORKBENCH", "CPU"
bpy.ops.wm.save_as_mainfile(filepath=saved)
with patch.object(look, "device", card):
    door.open_any(model)
    assert bpy.context.scene.cycles.device == "GPU"
    door.open_any(saved)
    assert bpy.context.scene.render.engine == "BLENDER_WORKBENCH" and bpy.context.scene.cycles.device == "GPU"
    door.open_any(Path(__file__).with_name("start.py"))
    assert bpy.context.scene.cycles.device == "CPU"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.context.scene.cycles.device == "CPU"
