"""A red ball that starts on the ground and rises to five times its own height, on one clip, and the same ball with two."""

from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 12
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0, 0, 0.5))
ball = bpy.context.object
red = bpy.data.materials.new("Red")
red.use_nodes = True
red.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.8, 0.01, 0.01, 1)
ball.data.materials.append(red)
for frame, height in (0, 0.5), (6, 5.5), (12, 0.5):
    ball.location.z = height
    ball.keyframe_insert("location", frame=frame)
ball.animation_data.action.name = "Leap"
bpy.ops.export_scene.gltf(filepath=str(out / "Ball.glb"), export_format="GLB")
data = ball.animation_data
leap, data.action = data.action, None
roll = leap.copy()
roll.name = "Roll"
for action in leap, roll:
    track = data.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, 0, action)
bpy.ops.export_scene.gltf(filepath=str(out / "Two.glb"), export_format="GLB", export_animation_mode="NLA_TRACKS")

# A scene kept for a cropped video on a graphics card.
scene = bpy.context.scene
scene.render.use_border = scene.render.use_crop_to_border = True
scene.render.border_max_x = scene.render.border_max_y = .5
if hasattr(scene.render.image_settings, "media_type"):
    scene.render.image_settings.media_type = "VIDEO"
scene.render.image_settings.file_format = "FFMPEG"
scene.cycles.device = "GPU"
scene.cycles.keyframe_insert("device", frame=1)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Video.blend"))
