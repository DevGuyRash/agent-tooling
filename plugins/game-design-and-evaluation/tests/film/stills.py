"""Use the file names Blender gives a still picture, even when they differ from the configured path."""
from pathlib import Path
import tempfile

import bpy
import rigs

bpy.ops.wm.read_factory_settings(use_empty=False)
scene = bpy.context.scene
scene.render.resolution_x = scene.render.resolution_y = 32
scene.cycles.samples = 1
scene.render.use_file_extension = True
with tempfile.TemporaryDirectory() as folder:
    for name, kind, expected in (("c.jpeg", "JPEG", "c.jpeg"), ("d.png", "JPEG", "d.jpg"), ("e.tiff", "TIFF", "e.tiff"),
                                 ("f_{blend_name}", "PNG", "f_*.png"), ("g_####", "PNG", "g_####.png")):
        scene.render.image_settings.file_format = kind
        scene.render.filepath = str(Path(folder, name))
        assert not rigs.take()
        assert any(path.stat().st_size for path in Path(folder).glob(expected)), name
print("STILLS")
