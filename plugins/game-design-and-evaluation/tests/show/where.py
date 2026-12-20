"""Says how much of a page's green picture can be seen, the box it fills and how light the page's corner is, and, given a second page, the box in which the two differ."""

import sys

import numpy as np

import picture

first, *second = (picture.load(path)[..., :3] for path in sys.argv if path.endswith(".png"))
green = (first.argmax(2) == 1) & (np.ptp(first, 2) > 0.5)
if green.any():
    down, across = np.nonzero(green)
    print("GREEN", green[down.min() : down.max() + 1, across.min() : across.max() + 1].mean())
    print("BOX", across.min(), down.min(), across.max(), down.max())
print("CORNER", round(float(first[6, 6].mean()), 2))
for other in second:
    down, across = np.nonzero(np.abs(first - other).max(2) > 0.1)
    if not down.size:
        print("SAME")
        continue
    print("APART", across.min(), down.min(), across.max(), down.max())
