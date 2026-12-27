"""A toy whose every value is known, for the pictures of the stages: two blocks a metre wide with half a metre between them. One picture colours both. The left one lies on its lower left
quarter, which is red, rough 0.25 and no metal, and the right one on its upper right quarter, which is blue, rough 0.75 and metal. Each hangs on a bone of its own, and a lamp stands before the left one. toy.py DIRECTORY saves
it there as Toy.blend, with what players bump into beside it."""
from pathlib import Path
import sys

import bpy
import numpy as np


def picture(name, lower_left, upper_right, stored):
    """An image of four quarters, two of which are used."""
    image = bpy.data.images.new(name, 16, 16)
    image.colorspace_settings.name = "Non-Color" if stored else "sRGB"
    dots = np.zeros((16, 16, 4), np.float32)
    dots[..., 3] = 1
    dots[:8, :8, :3], dots[8:, 8:, :3] = lower_left, upper_right
    image.pixels.foreach_set(dots.ravel())
    image.pack()
    return image


def toy(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    material = bpy.data.materials.new("Paint")
    material.use_nodes = True
    tree = material.node_tree
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    end = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL")
    for name, socket, *quarters in (("colour", "Base Color", (0.9, 0.1, 0.1), (0.1, 0.2, 0.9)), ("rough", "Roughness", (0.25,) * 3, (0.75,) * 3), ("metal", "Metallic", (0.0,) * 3, (1.0,) * 3)):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image, node.interpolation = picture(name, *quarters, stored=name != "colour"), "Closest"
        tree.links.new(node.outputs["Color"], shader.inputs[socket])
    lift, high = tree.nodes.new("ShaderNodeDisplacement"), tree.nodes.new("ShaderNodeValue")
    high.outputs[0].default_value = 0.7
    tree.links.new(high.outputs[0], lift.inputs["Height"])
    tree.links.new(lift.outputs[0], end.inputs["Displacement"])
    material.displacement_method = "BUMP"
    material.use_backface_culling = True  # as most of what comes out of a game file

    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    rig = bpy.context.object
    bones = rig.data.edit_bones
    bones[0].name, bones[0].head, bones[0].tail = "Left", (-0.75, 0, 0), (-0.75, 0, 1)
    other = bones.new("Right")
    other.head, other.tail = (0.75, 0, 0), (0.75, 0, 1)
    bpy.ops.object.mode_set(mode="OBJECT")
    for name, x, corner in ("Left", -0.75, 0.0), ("Right", 0.75, 0.5):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0.5))
        block = bpy.context.object
        block.name = block.data.name = f"{name} block"
        bpy.ops.object.transform_apply(location=True)
        for loop in block.data.uv_layers.active.uv:  # each side of a cube lies on a square of its own, and here all of them on one quarter. The right one lies there the wrong way round
            across, up = loop.vector
            loop.vector = corner + 0.1 + 0.3 * (1 - across if corner else across), corner + 0.1 + 0.3 * up
        block.data.materials.append(material)
        block.vertex_groups.new(name=name).add(range(8), 1.0, "REPLACE")
        block.parent = rig
        block.modifiers.new("rig", "ARMATURE").object = rig
        block.shape_key_add(name="Basis")
    puff = bpy.data.objects["Left block"].shape_key_add(name="Puff")
    puff.value = 0.0
    for i, spot in enumerate(puff.data):
        if spot.co.z > 0.5:
            puff.data[i].co.z += 0.3
    bone = rig.pose.bones["Right"]
    for frame, size in (1, 1.0), (11, 0.5):
        bone.scale = (size,) * 3
        bone.keyframe_insert("scale", frame=frame)
    rig.animation_data.action.name = "Shrink"
    lamp = bpy.data.objects.new("Candle", bpy.data.lights.new("Candle", "POINT"))
    lamp.data.energy, lamp.location = 40.0, (-0.75, -1.4, 0.6)  # before the left one
    bpy.context.scene.collection.objects.link(lamp)
    solid = bpy.data.objects.new("solid", bpy.data.objects["Right block"].data.copy())  # what players bump into, which a game keeps in a file of its own
    bpy.context.scene.collection.objects.link(solid)
    bpy.ops.object.select_all(action="DESELECT")
    solid.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path.with_name(path.stem + "_collision.glb")), use_selection=True, export_animations=False)
    bpy.data.objects.remove(solid)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


if __name__ == "__main__":
    toy(Path(sys.argv[-1], "Toy.blend"))
