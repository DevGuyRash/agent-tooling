"""What the commands do inside Blender. Each module opens with what it's for."""
import bpy


def fresh():
    """An empty scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from . import look
    look.device()
