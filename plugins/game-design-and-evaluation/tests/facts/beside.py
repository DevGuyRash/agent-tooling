"""Read the finished sheet through Blender. Locate the long cyan outline in each model row."""
import sys

import numpy as np

import picture

page = picture.load(sys.argv[-1])
r, g, b = page[..., :3].transpose(2, 0, 1)
cyan = (r < .1) & (g > .9) & (b > .95)
rows = np.flatnonzero(cyan.any(1))
for band in np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1):
    if len(band) > 400:
        print("EDGES", *np.flatnonzero(cyan[band].all(0)))
