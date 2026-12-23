"""Puts the first picture of a film into a file of its own: lifted.py FILM PICTURE."""

import sys

import bpy

film, picture = sys.argv[-2:]
scene = bpy.data.scenes.new("lifted")
strip = scene.sequence_editor_create().strips.new_movie("film", film, 1, 1, fit_method="ORIGINAL")
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = strip.elements[0].orig_width, strip.elements[0].orig_height, 100
scene.view_settings.view_transform = "Standard"
if hasattr(scene.render.image_settings, "media_type"):
    scene.render.image_settings.media_type = "IMAGE"
scene.render.image_settings.file_format, scene.render.filepath = "PNG", picture
scene.frame_set(1)
bpy.ops.render.render(write_still=True, scene=scene.name)
