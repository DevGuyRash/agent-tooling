"""How many dots of a picture of cuts.py are what stayed, new and gone, how far along the width and down the height of the picture their middle is, and how large it is."""
import json
import sys

import numpy as np

import looks
from looks.drawing import dots
from paper.paint import load

page = load(sys.argv[-1])[..., :3]
colours = looks.named("survey").colours
found = {"size": page.shape[:2][::-1]}
for name in "kept", "new", "gone", "newline", "goneline":
    down, along = np.nonzero(abs(page - dots.tint(colours[name])).max(2) < (.08 if name.endswith("line") else .012))  # a line is narrow, so what lies under it shows through
    found[name] = [len(along), *(float(one.mean()) / side if len(one) else None for one, side in ((along, page.shape[1]), (down, page.shape[0])))]
print("SEEN " + json.dumps(found))
