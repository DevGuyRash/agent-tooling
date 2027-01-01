from pathlib import Path
import bpy
import sys

assert bpy.context.scene.cycles.device == "GPU"
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.context.scene.cycles.device == "GPU"
bpy.ops.wm.open_mainfile(filepath=str(Path(sys.argv[-1]).with_name("processor.blend")), load_ui=False, use_scripts=False)
assert bpy.context.scene.render.engine == "BLENDER_WORKBENCH" and bpy.context.scene.cycles.device == "GPU"
bpy.context.scene.cycles.device = "CPU"
