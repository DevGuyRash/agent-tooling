"""Change Pad0 to rigid parenting with the same rest geometry and an offset on frame one."""

import bpy
import sys

src, dst, variant = sys.argv[-3:]
bpy.ops.wm.open_mainfile(filepath=src, load_ui=False, use_scripts=False)
scene = bpy.context.scene
arm = next(o for o in scene.objects if o.type == "ARMATURE")
if variant == "rigid":
    o = bpy.data.objects["Leg0"]
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    matrix = o.matrix_world.copy()
    o.modifiers.clear()
    o.vertex_groups.clear()
    o.parent_type = "BONE"
    o.parent_bone = "Pad0"
    bpy.context.view_layer.update()
    o.matrix_world = matrix
    arm.data.pose_position = "POSE"
    scene.frame_set(1)
elif variant == "travel":
    arm.keyframe_insert("location", frame=1)
    arm.location.x += 1
    arm.keyframe_insert("location", frame=25)
bpy.ops.wm.save_as_mainfile(filepath=dst)
