"""A shape key is the only animated owner, with no skeleton in the scene."""

import sys

import bpy
from solids import block

bpy.ops.wm.read_factory_settings(use_empty=True)
o = block((1, 1, 1), name="Pump")
o.shape_key_add(name="Base")
k = o.shape_key_add(name="Pulse")
for p in k.data:
    p.co.z *= 1.3
k.keyframe_insert("value", frame=1)
k.value = 1
k.keyframe_insert("value", frame=25)
scene = bpy.context.scene
scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, 25
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
