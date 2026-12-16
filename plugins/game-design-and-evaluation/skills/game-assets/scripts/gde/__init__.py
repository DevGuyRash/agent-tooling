"""gde: make, look at, measure, mend, rig and ship 3D models with Blender and NumPy.

Run a build script with:  python3 <this skill>/scripts/run.py build.py
and begin it with:        from gde import *
"""
import math
import os
import sys
import bpy
import numpy as np
from .clay import *
from .clay import Clay, Skin
from . import audit as _a, clay, finish as _f, game, look, matter, mend, parts, rig, shot
from .parts import *
from .matter import make, cover, painted, glass, glow, flat, toon, ink, ink_joints
from .shot import Shot, turnaround
from .audit import audit
from .rig import skeleton, bind, pose, reach, rest, bends, action, wave, spin, walk
from .game import ship
from .mend import adopt, inherit
from .look import sheet, closeup, photo, strip, film, versus
from .finish import finish


def fresh():
    """An empty scene. Call it first."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    look.device()
