"""A mirrored pair with different viewport and render levels, a pattern or a changing shape."""
from pathlib import Path
import sys

import bpy

import studio

folder = Path(sys.argv[-1])
(folder / "engine").write_text("quick" if studio.auto_engine(Path(bpy.app.tempdir)) == "eevee" else "cpu")
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.object
ob.name = "Rounded"
ob.data.vertices[0].co.y += 0.8
for vertex in ob.data.vertices:
    vertex.co.x += 1.5
ob.modifiers.new("Pair", "MIRROR")
mod = ob.modifiers.new("Smooth", "SUBSURF")
mod.levels, mod.render_levels = 1, 2

# An unrelated curve and a weighted-normal mesh must not stop the pair in the public commands.
bpy.ops.curve.primitive_bezier_circle_add(location=(0, 0, -1.5))
bpy.context.object.data.bevel_depth = 0.05
bpy.ops.mesh.primitive_cube_add(size=0.2)
bpy.context.object.modifiers.new("Normals", "WEIGHTED_NORMAL")
bpy.context.object.parent = ob
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "still.blend"))
material = bpy.data.materials.new("Pattern")
material.use_nodes = True
ob.data.materials.append(material)
tree = material.node_tree
noise = tree.nodes.new("ShaderNodeTexNoise")
coords = tree.nodes.new("ShaderNodeTexCoord")
tree.links.new(noise.outputs["Color"], next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Base Color"])
tree.links.new(coords.outputs["Generated"], noise.inputs["Vector"])
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "pattern.blend"))
scale = tree.nodes.new("ShaderNodeVectorMath")
scale.operation = "SCALE"
tree.links.new(coords.outputs["Object"], scale.inputs[0])
tree.links.new(scale.outputs[0], noise.inputs["Vector"])
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "paint.blend"))
mod.keyframe_insert("render_levels", frame=1)
mod.render_levels = 1
mod.keyframe_insert("render_levels", frame=2)
bpy.ops.wm.save_as_mainfile(filepath=str(folder / "moving.blend"))
