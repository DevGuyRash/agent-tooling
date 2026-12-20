"""Says how much of a page's green picture can be seen, the box it fills, how light the page's corner is and how many of its dots are magenta. Given a box as
left,top,right,bottom, says its mean colour and what share of it is red and what share blue. Given a second page, says the box in which the two differ."""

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
red, green_, blue = (first[..., k] for k in range(3))
print("MAGENTA", int(((red > 0.35) & (blue > 0.35) & (green_ < 0.6 * np.minimum(red, blue))).sum()))
for box in (name for name in (arg.rsplit("/", 1)[-1] for arg in sys.argv) if name.count(",") == 3 and name.replace(",", "").isdigit()):  # the test hands everything over as a path
    left, top, right, bottom = map(int, box.split(","))
    r, g, b = (first[top:bottom, left:right, k] for k in range(3))
    print("IN", *(round(float(v.mean()), 3) for v in (r, g, b)), round(float(((r > 0.5) & (r > g + 0.2) & (r > b + 0.2)).mean()), 3), round(float(((b > 0.5) & (b > r + 0.25)).mean()), 3))
for other in second:
    down, across = np.nonzero(np.abs(first - other).max(2) > 0.1)
    if not down.size:
        print("SAME")
        continue
    print("APART", across.min(), down.min(), across.max(), down.max())
