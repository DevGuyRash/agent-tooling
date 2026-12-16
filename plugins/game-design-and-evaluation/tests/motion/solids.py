"""Plain boxes for the other test models."""

import math

import bpy


def block(size, at=(0, 0, 0), turned=(0, 0, 0), name="Box", mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.location, ob.rotation_euler = at, [math.radians(a) for a in turned]
    if mat:
        ob.data.materials.append(mat)
    return ob
