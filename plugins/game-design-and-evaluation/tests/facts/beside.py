"""Read a finished sheet through Blender: the long cyan outline in each row of models on a bare one, or how wide the red is in each row of the full one."""
import sys

import numpy as np

import picture

what, path = sys.argv[-2:]
page = picture.load(path)
r, g, b = page[..., :3].transpose(2, 0, 1)


def bands(rows):
    rows = np.flatnonzero(rows)
    return [band for band in np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1) if len(band) > 400]


if what == "edges":
    cyan = (r < .1) & (g > .9) & (b > .95)
    for band in bands(cyan.any(1)):
        print("EDGES", *np.flatnonzero(cyan[band].all(0)))
else:
    red = (r > .8) & (g < .3) & (b < .25)
    for band in bands(red.sum(1) > 60):
        print("RED", int(np.median(red[band].sum(1))), int(np.median(red[band][:, :page.shape[1] // 2].sum(1))))
