"""Asks for the graphics renderer by name, which needs no graphics yet. And which engine is taken on a machine with a graphics card but without the library that opens it, where Blender ends as
soon as it's asked about the card."""

import ctypes
from pathlib import Path
import tempfile
from unittest import mock

import bpy

import studio

studio.graphics(bpy.context.scene, 1)
print("chosen:", bpy.context.scene.render.engine)
with tempfile.TemporaryDirectory() as work, mock.patch.object(Path, "glob", lambda *_: [Path("/dev/null")]), mock.patch.object(ctypes, "CDLL", side_effect=OSError("it isn't here")):
    print("without the library:", studio.auto_engine(Path(work)))
