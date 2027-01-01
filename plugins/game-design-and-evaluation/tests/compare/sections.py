"""Read the actual section sheet of three known squares. The maps must agree with the ruler in the file."""
import sys

import numpy as np

from paper.paint import load

page = load(sys.argv[-1])[..., :3]
# The front view spans the three squares. In the first one the cut is 10 mm above the floor,
# putting it about 11 pixels below the middle at 0.27 pixels per mm.
# Locate the three rows by the uninterrupted margin of each front view.
margin = np.all(abs(page[:, 60] * 255 - [22, 38, 57]) < 1, axis=1)
begins = np.flatnonzero(margin & ~np.roll(margin, 1))
locator, before, after = [i for i in begins if margin[i:i+376].all()]
front = page[locator:locator+376, 56:432]
white = front.min(2) > .85
assert white[196:203, 23:45].any(), "missing cut across the first square"
assert not white[160:183, 23:45].any(), "cut drawn above the middle"


# Compare the front views below the section. The small move is green, the large one
# red and the remaining one amber. None may carry over to a different step.
def colours(y):
    red, green, blue = page[y-24:y+24, 56:432].transpose(2, 0, 1)
    return [(mask.sum(0) > 2).nonzero()[0] for mask in (
        (green > .85) & (blue < .45) & (red < .85),
        (red > .9) & (green < .5),
        (red > .9) & (green > .5) & (green < .8) & (blue < .4),
    )]


small, large, medium = colours(before + 188)
assert len(small) and small.mean() < 60 and not len(large) and not len(medium)
small, large, medium = colours(after + 188)
assert not len(small) and len(large) and 170 < large.mean() < 210 and len(medium) and medium.mean() > 320
