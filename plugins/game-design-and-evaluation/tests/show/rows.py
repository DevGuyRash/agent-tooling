"""Check every dot across PNG filter batches and across two strips of different lengths."""
import sys

import numpy as np

from paper.paint import Png, load

# Nearly identical neighbours make a filter that needs the preceding row the best choice.
row = np.random.default_rng(9).integers(0, 190, (1, 73, 3), dtype=np.uint8)
dots = row + np.arange(53, dtype=np.uint8)[:, None, None]
page = Png(sys.argv[-1], 73, 53)
page.rows(dots[:35])
page.rows(dots[35:])
page.close()
np.testing.assert_array_equal(np.rint(load(sys.argv[-1])[..., :3] * 255), dots)
