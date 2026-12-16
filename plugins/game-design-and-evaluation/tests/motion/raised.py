"""The same pieces with one foot held nine centimetres off the ground."""

from pathlib import Path
import runpy

import bpy

runpy.run_path(str(Path(__file__).with_name("pieces.py")))
bpy.data.objects["Leg2"].location.z += 0.09
