"""Names the colour that fills the middle of the large picture on each half of a page."""

import sys

import numpy as np

import picture

page = picture.load(sys.argv[-1])[..., :3]
middle = page[400:700]
found = []
for half in np.split(middle[:, : middle.shape[1] // 2 * 2], 2, 1):
    strong = half[np.ptp(half, 2) > 0.3]
    found.append("red" if (strong.argmax(1) == 0).mean() > 0.9 else "blue" if (strong.argmax(1) == 2).mean() > 0.9 else "neither")
print("FOUND", "|".join(found))
