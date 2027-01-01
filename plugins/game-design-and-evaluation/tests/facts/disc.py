"""A white board with a red disc on it, both flat and facing front. Takes how far right and up the disc's middle lies and how wide it is from there, in metres, then any of: lid, for a bar in front of its left half, and bare, for no disc."""
import math
import os

import bpy

right, up, wide, *more = os.environ["DISC"].split()


def sheet(name, colour, corners, near):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x, -near, z) for x, z in corners], [], [range(len(corners))])
    paint = bpy.data.materials.new(name)
    paint.use_nodes = True
    paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
    mesh.materials.append(paint)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))


sheet("Board", (0.8, 0.8, 0.8), [(-0.8, -0.6), (0.8, -0.6), (0.8, 0.6), (-0.8, 0.6)], 0)
if "bare" not in more:
    sheet("Disc", (0.5, 0.02, 0.01), [(float(right) + float(wide) * math.cos(i * math.tau / 180), float(up) + float(wide) * math.sin(i * math.tau / 180)) for i in range(180)], 0.002)
if "lid" in more:
    sheet("Lid", (0.02, 0.1, 0.5), [(-0.5, -0.5), (0.0, -0.5), (0.0, 0.5), (-0.5, 0.5)], 0.004)
