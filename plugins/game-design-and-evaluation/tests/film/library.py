"""A black proof in a new scene and on an explicitly requested processor."""
from unittest.mock import patch

import bpy

from gde import look

scene = bpy.data.scenes.new("Ink")
bpy.context.window.scene = scene
bpy.ops.mesh.primitive_plane_add(size=20, rotation=(1.5708, 0, 0))
ink = bpy.data.materials.new("ink")
if ink.node_tree is None:
    ink.use_nodes = True
tree = ink.node_tree
tree.nodes.clear()
emission = tree.nodes.new("ShaderNodeEmission")
emission.inputs[0].default_value = (0, 0, 0, 1)
tree.links.new(emission.outputs[0], tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
bpy.context.object.data.materials.append(ink)
scene.render.dither_intensity = 0
choose = look.device


def card():
    choose()
    scene.cycles.device = "GPU"


with patch.object(look, "device", side_effect=card) as selected:
    look.tiles(views=["front"], size=48, focus=(0, 0, 0), r=1, samples=1)
    selected.assert_called_once()
    assert scene.cycles.device == "GPU"
    scene.cycles.device = "CPU"
    look.tiles(views=["front"], size=48, focus=(0, 0, 0), r=1)
    selected.assert_called_once()
print("BLACK PROOFS")
