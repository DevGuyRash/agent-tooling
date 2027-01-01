"""No Cycles card, and a sheet that one flat-to-nothing piece cannot add anything to."""
from pathlib import Path
import tempfile
from unittest.mock import patch

import bpy

from gde import look
from photo import handing, taking
from photo.reading import Opened

bpy.ops.mesh.primitive_cube_add()
wall = bpy.context.object
mixed = bpy.data.materials.new("mixed")
if mixed.node_tree is None:
    mixed.use_nodes = True
tree = mixed.node_tree
tree.links.new(tree.nodes.new("ShaderNodeTexNoise").outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
wall.data.materials.append(mixed)
mesh = bpy.data.meshes.new("line")
mesh.from_pydata([(0, -2, i) for i in range(3)], [], [(0, 1, 2)])
mesh.materials.append(mixed)
bpy.context.scene.collection.objects.link(bpy.data.objects.new("line", mesh))
with tempfile.TemporaryDirectory() as folder:
    model, out = Path(folder, "wall.blend"), Path(folder, "wall.glb")
    bpy.ops.wm.save_as_mainfile(filepath=str(model))
    opened = Opened(model)
    with patch.object(look, "device", return_value="CPU"), patch.object(handing, "SHEET", 64):
        assert taking.renderer("gpu") == "cpu"
        print("BEGIN PRINT")
        handing.hand(opened, str(out))
    assert out.read_bytes()[:4] == b"glTF"
    print("PRINTED")
