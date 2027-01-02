"""Read a finished sheet through Blender: the long cyan outline in each row of models on a bare one, or how wide the red is in each row of the full one.
Or, of one picture, how much of it is blue, red, black and white, or what colour its middle has."""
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
elif what == "shares":
    print("SHARES", *(int(one.sum()) for one in ((b > .6) & (r < .3), (r > .7) & (g < .35) & (b < .35), page[..., :3].max(2) < .06, page[..., :3].min(2) > .97)))
elif what == "middle":
    print("MIDDLE", *(int(255 * one + .5) for one in page[page.shape[0] // 2, page.shape[1] // 2, :3]))
else:
    red = (r > .8) & (g < .3) & (b < .25)
    for band in bands(red.sum(1) > 60):
        print("RED", int(np.median(red[band].sum(1))), int(np.median(red[band][:, :page.shape[1] // 2].sum(1))))
