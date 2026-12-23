"""Lets the notes beside this folder into a Blender. BLENDER_SYSTEM_SCRIPTS leads here."""
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parents[2]
if "sitecustomize" not in sys.modules or getattr(sys.modules["sitecustomize"], "NOTES", None) is None:
    sys.path.insert(0, str(HOME))
    sys.modules.pop("sitecustomize", None)
    __import__("sitecustomize")
    sys.path.remove(str(HOME))


def register():
    """Blender asks every file here for one."""
