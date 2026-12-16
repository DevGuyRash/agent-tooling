"""A plain ball, light enough for a game and as heavy as an original, one with a real normal map, one with a picture in its place and one whose picture is gone."""

from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])
for name, around, relief in ("Light", 32, None), ("Heavy", 320, None), ("Dented", 32, (0.5, 0.5, 1)), ("Bumped", 32, (0.5, 0.25, 0.13)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=around, ring_count=around // 2, radius=0.5, location=(0, 0, 0.5))
    ob = bpy.context.object
    ob.name = name
    bpy.ops.object.shade_smooth()
    grey = bpy.data.materials.new("Grey")
    grey.use_nodes = True
    ob.data.materials.append(grey)
    if relief:
        picture, look, turn = bpy.data.images.new(name, 32, 32), grey.node_tree.nodes.new("ShaderNodeTexImage"), grey.node_tree.nodes.new("ShaderNodeNormalMap")
        picture.pixels = [*relief, 1] * 32 * 32
        look.image = picture
        grey.node_tree.links.new(look.outputs["Color"], turn.inputs["Color"])
        grey.node_tree.links.new(turn.outputs["Normal"], next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Normal"])
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")

lost = out / "lost.png"
picture = bpy.data.images.new("gone", 32, 32)
picture.filepath_raw, picture.file_format = str(lost), "PNG"
picture.save()
look = grey.node_tree.nodes.new("ShaderNodeTexImage")
look.image = bpy.data.images.load(str(lost))
grey.node_tree.links.new(look.outputs["Color"], next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"])
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Lost.blend"))
lost.unlink()
