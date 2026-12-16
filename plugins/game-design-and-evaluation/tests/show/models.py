"""Two boxes of a known size: one red all over, one blue on the side it calls its front."""

import math
from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])


def paint(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    return m


def box(name, size, turned=0, clip=None):
    """Twelve triangles standing on the ground, with a blue front so that it's clear which way it faces. clip: the name of a hop to give it."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2))
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    for color in (paint("Red", (0.8, 0.02, 0.02)), paint("Blue", (0.02, 0.05, 0.9))):
        ob.data.materials.append(color)
    for face in ob.data.polygons:
        face.material_index = int(face.normal.y < -0.5)
    ob.rotation_euler.z = math.radians(turned)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if clip:
        for frame, height in (1, 0), (12, 0.5), (24, 0):
            ob.location.z = size[2] / 2 + height
            ob.keyframe_insert("location", frame=frame)
        ob.animation_data.action.name = clip
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")


box("Crate", (0.8, 1.2, 1.5))
box("Turned", (0.8, 1.2, 1.5), 90)
box("Hopper", (0.8, 1.2, 1.5), clip="Hop")
box("Jumper", (0.8, 1.2, 1.5), clip="Hop")
