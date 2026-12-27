"""Says how far two pictures are apart: the largest difference of any dot, and the mean over all of them, in steps of 255."""

import sys

import numpy as np

from paper.paint import load

one, other = (load(path)[..., :3] for path in sys.argv[-2:])
apart = np.abs(one - other) * 255 if one.shape == other.shape else np.array([255.0])
print("ALIKE", round(float(apart.max()), 2), round(float(apart.mean()), 5))
