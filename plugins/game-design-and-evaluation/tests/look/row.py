"""Names the colours in the first pictures of a sheet, with what's said under each, how much of it isn't its backdrop and how much its middle differs from top to bottom."""

from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiles import tiles

COLOURS = dict(blue=(0, 0, 1), green=(0, 1, 0), purple=(1, 0, 1), red=(1, 0, 0), yellow=(1, 1, 0))

for says, tile in tiles(sys.argv[-2])[: int(sys.argv[-1])]:
    strong = tile[np.ptp(tile, 2) > 0.3]
    on = strong > strong.max(1, keepdims=True) / 2
    middle = tile[len(tile) * 2 // 5 : len(tile) * 3 // 5, tile.shape[1] // 2].mean(1)
    print(f"DOTS {says}: {(np.abs(tile - tile[2, 2]).max(2) > 0.04).mean():.3f} {np.ptp(middle):.3f}")
    print(f"FOUND {says}:", " ".join(name for name, colour in COLOURS.items() if (on == np.array(colour, bool)).all(1).sum() > 0.005 * tile.shape[0] * tile.shape[1]))
