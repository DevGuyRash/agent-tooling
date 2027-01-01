"""Direct export without proof pictures still selects a device before baking in a new scene."""
from pathlib import Path
import tempfile
from unittest.mock import patch

import bpy
from gde import game, look

bpy.context.window.scene = bpy.data.scenes.new("Box")
bpy.ops.mesh.primitive_cube_add()
material = bpy.data.materials.new("noise")
if material.node_tree is None:
    material.use_nodes = True
tree = material.node_tree
tree.links.new(tree.nodes.new("ShaderNodeTexNoise").outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
bpy.context.object.data.materials.append(material)

with tempfile.TemporaryDirectory() as folder, patch.object(look, "device", wraps=look.device) as choose:
    game.ship(folder, "Box", tex=128, check=False)
    choose.assert_called_once()
    assert Path(folder, "Box.glb").read_bytes()[:4] == b"glTF"
    print("FOUND true")
