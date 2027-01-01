"""No Cycles card, even after a reset. Discovery alone doesn't mean anybody drew."""
import bpy
from gde import look

choose = look.device
look.device = lambda **kwargs: choose(("UNKNOWN",), **kwargs)
bpy.ops.wm.read_factory_settings(use_empty=False)
scene = bpy.context.scene
scene.cycles.samples = 1
scene.render.resolution_x = scene.render.resolution_y = 32
assert scene.cycles.device == "CPU"
print("ABOUT TO DRAW")
for _ in range(2):
    assert "FINISHED" in bpy.ops.render.render()
