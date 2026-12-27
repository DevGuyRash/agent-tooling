"""Says which strong colours a page shows, how much of the page each covers, and how far across and down the page there's most of it. And how much of it is white."""

import sys

import numpy as np

from paper.paint import load

page = load(sys.argv[-1])[..., :3]
r, g, b = (page[..., k] for k in range(3))
strong = {
    "red": (r > 0.35) & (g < 0.45 * r) & (b < 0.45 * r), "blue": (b > 0.35) & (r < 0.45 * b) & (g < 0.5 * b), "green": (g > 0.3) & (r < 0.6 * g) & (b < 0.6 * g),
    "yellow": (r > 0.45) & (g > 0.6 * r) & (b < 0.4 * r), "magenta": (r > 0.35) & (b > 0.6 * r) & (g < 0.4 * r), "cyan": (b > 0.35) & (g > 0.6 * b) & (r < 0.45 * b),
}
for hue, there in strong.items():
    if there.sum() > 30:
        columns = there.sum(0) >= 0.8 * there.sum(0).max()
        rows = there[:, columns].sum(1)
        print("SEEN", hue, round(float(there.mean()), 5), *(round(float(np.flatnonzero(lines).mean()) / len(lines), 3) for lines in (columns, rows >= 0.8 * rows.max())))
print("WHITE", round(float((page.min(-1) > 0.6).mean()), 5))
