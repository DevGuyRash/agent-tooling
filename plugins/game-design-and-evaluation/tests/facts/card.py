"""The shifted card in centimetres, saved partway through a slide."""
import sys

import bpy

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = .01
mesh = bpy.data.meshes.new("Card")
mesh.from_pydata([(-25, 0, -40), (55, 0, -40), (55, 0, 30), (-25, 0, 30)], [], [(0, 1, 2, 3)])
card = bpy.data.objects.new("Card", mesh)
scene.collection.objects.link(card)
card.keyframe_insert(data_path="location", frame=1)
card.location.x = 30
card.keyframe_insert(data_path="location", frame=20)
scene.frame_set(10)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
