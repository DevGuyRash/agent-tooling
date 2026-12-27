"""Films the same moment twice into the same folder, as film.py does when the graphics have failed halfway and it goes on without them."""

import json
import sys
import tempfile

from gde import door, movie

door.open_any(sys.argv[-1])
with tempfile.TemporaryDirectory() as work:
    for slow in False, True:
        movie.film(work, json.dumps(dict(out=f"{work}/film.mp4", kind=".mp4", pixels=None, colours=64, size=[32, 32], view="front", clip=None, time=None, turn=False, fps=4, slow=slow)))
print("FILMED TWICE")
