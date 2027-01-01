"""Where on a picture of lines.py each of its colours is, as the middle of its dots from the top left, for the first so many lines."""
import json
import sys

import numpy as np

from looks.drawing import dots
from looks.survey import WASHES
from paper.paint import load

path, many = sys.argv[-2:]
page = load(path)[..., :3]
hue = lambda colour: colour - colour.mean(-1, keepdims=True)
washes = hue(np.array([dots.tint(one) for one in [*WASHES[1:], WASHES[0]][: int(many)]]))
on = hue(page)
strong = np.linalg.norm(on, axis=2)
alike = (on @ washes.T) / np.maximum(strong[..., None] * np.linalg.norm(washes, axis=1), 1e-6)
found = []
for k in range(int(many)):
    down, along = np.nonzero((strong > 0.1) & (alike.argmax(2) == k) & (alike[..., k] > 0.97) & (np.arange(page.shape[1]) < page.shape[1] * 0.6))
    found.append([float(np.median(along)), float(np.median(down))] if len(along) > 200 else None)
print("SEEN " + json.dumps(found))
