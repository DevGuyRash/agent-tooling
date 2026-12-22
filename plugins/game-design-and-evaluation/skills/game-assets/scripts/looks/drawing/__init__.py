"""What the looks that draw a model share, and no look itself.

    bench.py   a camera that measures: for each dot of a picture how near the model is, which way it faces, how the light falls on it and what it's painted with
    boxes.py   parts of a page: margins that reach its edges, and facts in columns
    dots.py    work on whole pictures with numpy alone
    fitting.py how much of a picture a model fills, and how large it gets in its place
    exr.py     reads the file Blender writes all of that into
    acting.py  the moment that tells a movement, and where to look then
    lines.py   letters and curves as shapes, for a page

Only bench.py and acting.py need Blender, and only dots.py and exr.py need numpy besides them.
"""
import hashlib
import random


def chance(*words):
    """Luck that's the same every time for the same words, on any computer."""
    return random.Random(int(hashlib.sha256(" ".join(map(str, words)).encode()).hexdigest()[:12], 16))
