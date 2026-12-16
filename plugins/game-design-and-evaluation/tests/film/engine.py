"""Asks for the graphics renderer by name, which needs no graphics yet."""

import bpy

import studio

studio.graphics(bpy.context.scene, 1)
print("chosen:", bpy.context.scene.render.engine)
