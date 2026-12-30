"""Asks for hands in a Blender without a window."""

import bpy

import hands

bpy.ops.mesh.primitive_uv_sphere_add()
hands.on(bpy.context.object.name)
