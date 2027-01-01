"""Models that nobody made: boxes with known sizes and names, and what Blender would have said of them, so that pages can be laid out in no time. Plain Python."""

import base64
import collections
import math

import asking
from photo import axes, bounds

SHAPES = {"Mug": (0.1, 0.1, 0.12), "Horse": (0.7, 2.4, 1.7), "Tower": (8, 8, 30), "Sword": (0.12, 0.03, 1.1)}
WORDS, MAKER = "make me a kettle that sulks", "Somebody"


def number(name, title, said, value, stage="modelling"):
    return dict(name=name, title=title, means="", stage=stage, said=said, note="", value=value, amount=value, wrong=False, state="known")


def sides(size):
    """Places all over the sides of a box that stands on the ground."""
    steps = [k / 12 - 0.5 for k in range(13)]
    return [(a * size[0], b * size[1], (c + 0.5) * size[2]) for a in steps for b in steps for c in steps if 0.5 in (abs(a), abs(b), abs(c))]


def model(name, size, pieces=40):
    """A box of that size in metres, which walks."""
    x, y, z = size
    corners = [(a * x / 2, b * y / 2, c * z) for a in (-1, 1) for b in (-1, 1) for c in (0, 1)]
    clip = dict(name="Walk", seconds=1.0, closes=True, along=[i / 24 for i in range(25)], moves=0.5, most=0.5, outline=corners)
    one = asking.Model(f"/made up/{name}.glb", name, by=MAKER, words=WORDS)
    one.meet(
        dict(
            file=one.file, size=size, foot=(0, 0, 0), reach=math.dist(corners[0], corners[-1]), outline=corners, body=sides(size), closeup=[], triangles=5000, bones=0, missing=[], beside=[], plays=[], clips=[clip],
            side=[-30.0, 10.0], colours=[["#c0703a", 0.6], ["#3a6fc0", 0.4]], pictured=[], face=[[-x / 9, -y / 2, z / 2], [x / 9, 0, z]], maps=dict(materials=[], has=collections.defaultdict(bool)),
            much=collections.defaultdict(float), weave=0.05, levels=[z * (k + 0.5) / 8 for k in range(8)], acting=dict(Walk=dict(at=0.5, whole=True, box=[[-x / 2, -y / 2, 0], [x / 2, y / 2, z]])),
            castings=dict(many=pieces, shown=min(pieces, 34), steps=[min(pieces, n) for n in (1, 5, 12)]),
            facts=[number("size", "Real size", f"{z} m", [x, y, z]), number("triangles", "Triangles", "5,000", 5000), number("draws", "Draw calls", "1", 1)],
        )
    )
    return one


class Works:
    """Answers for Blender what a page asks before it's laid out: a box, seen from there."""

    engine = "cpu"

    def __init__(self, models):
        self.models = {one.file: one for one in models}

    def call(self, by, files, kept):
        if by.endswith(":turned"):
            return [0] * (len(files) - 1)
        if by.endswith(":finest"):  # a box has nothing fine on it
            return []
        return [[self.land(self.models[file], *view) for view in kept["views"]] for file in files]

    @staticmethod
    def land(one, around, up):
        frame, back = bounds(one.outline, around, up), axes(around, up)[2]
        deep = [sum(a * b for a, b in zip(point, back)) for point in one.outline]
        top = max(deep) - min(deep)
        return dict(low=min(deep), top=top, frame=list(frame), shares=[top * k / 40 for k in range(41)], places=getattr(one, "places", []), grid=dict(across=90, down=90, heights=base64.b64encode(b"\1\1" * 90 * 90).decode()))
