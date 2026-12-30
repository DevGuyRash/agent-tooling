"""Names the colours in the pictures at the top of a sheet, two large ones in its first row and four in each after it."""

import sys

import numpy as np

import picture

COLOURS = dict(blue=(0, 0, 1), green=(0, 1, 0), purple=(1, 0, 1), red=(1, 0, 0), yellow=(1, 1, 0))

sheet = picture.load(sys.argv[-2])[..., :3]
top = int((sheet[:, :4].max((1, 2)) > 0.2).argmax())  # what to do next stands over them, on black
for row in range(int(sys.argv[-1])):
    found, across = [], 4 if row else 2
    side = sheet.shape[1] // across
    for tile in np.split(sheet[top : top + side, : side * across], across, 1):
        strong = tile[np.ptp(tile, 2) > 0.3]
        on = strong > strong.max(1, keepdims=True) / 2
        found.append(" ".join(name for name, color in COLOURS.items() if (on == np.array(color, bool)).all(1).sum() > 0.005 * side**2))
    print("FOUND", "|".join(found))
    top += side
