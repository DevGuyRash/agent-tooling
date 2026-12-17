"""How much of each picture isn't background."""

import sys

import picture

for path in sys.argv[-2:]:
    print("COVERED", (~picture.paper(picture.load(path)[..., :3])).mean())
