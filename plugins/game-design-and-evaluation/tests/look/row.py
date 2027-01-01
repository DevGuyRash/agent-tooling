"""Names the colours in the first pictures of a sheet, with what's said under each."""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiles import tiles

COLOURS = dict(blue=(0, 0, 1), green=(0, 1, 0), purple=(1, 0, 1), red=(1, 0, 0), yellow=(1, 1, 0))

for says, tile in tiles(sys.argv[-2])[: int(sys.argv[-1])]:
    strong = tile[np.ptp(tile, 2) > 0.3]
    on = strong > strong.max(1, keepdims=True) / 2
    print(f"FOUND {says}:", " ".join(name for name, colour in COLOURS.items() if (on == np.array(colour, bool)).all(1).sum() > 0.005 * tile.shape[0] * tile.shape[1]))
