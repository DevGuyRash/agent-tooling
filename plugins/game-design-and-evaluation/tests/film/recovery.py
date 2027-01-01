"""Failed operations, genuine black emission and a proof in an already lit scene."""
from types import SimpleNamespace
from unittest.mock import patch

import bpy
import numpy as np

from gde import look, movie
from rigs import taking

scene = bpy.context.scene
bpy.ops.mesh.primitive_cube_add()
box = bpy.context.object
material = bpy.data.materials.new("unlit")
if material.node_tree is None:
    material.use_nodes = True
box.data.materials.append(material)
image = bpy.data.images.new("black emission", 32, 32, alpha=True, float_buffer=True)
target = material.node_tree.nodes.new("ShaderNodeTexImage")
target.image = image
material.node_tree.nodes.active = target
scene.cycles.samples = 1
taking.bake(image, type="EMIT")
dots = np.array(image.pixels[:]).reshape(-1, 4)
assert dots[:, 3].max() == 1 and dots[:, :3].max() == 0

scene.cycles.device = "CPU"
for result in ({"CANCELLED"}, {"FINISHED"}):
    with patch.object(bpy.ops, "object", SimpleNamespace(bake=lambda **kw: result)):
        try:
            taking.bake(image, type="EMIT", use_clear=False)
        except RuntimeError as error:
            assert ("CANCELLED" if "CANCELLED" in result else "not produced") in str(error), error
        else:
            raise AssertionError("accepted an untouched target")

centre, radius, _, _ = look.extent()
camera = look.camera("front", centre, radius)
movie._lit([box], camera, centre, radius)
lamps = [ob for ob in scene.objects if ob.type == "LIGHT"]
assert lamps
with patch.object(look, "device", side_effect=AssertionError("overrode the processor")):
    look.tiles(views=["front"], size=48)
assert all(not lamp.hide_render for lamp in lamps)

scene.cycles.device = "GPU"
heard = []
actual = bpy.ops.render.render


def fail_once(**kwargs):
    heard.append((scene.cycles.device, scene.render.use_persistent_data, scene.cycles.denoising_use_gpu))
    if len(heard) == 1:
        raise RuntimeError("unexpected failure")
    assert bpy.context.preferences.addons["cycles"].preferences.compute_device_type == "NONE"
    return actual(**kwargs)


with patch.object(bpy.ops, "render", SimpleNamespace(render=fail_once)):
    look.tiles(views=["front", "left"], size=48)
assert heard == [("GPU", True, True), ("CPU", False, False), ("CPU", True, False)], heard
assert all(not lamp.hide_render for lamp in lamps)
print("RECOVERED")
