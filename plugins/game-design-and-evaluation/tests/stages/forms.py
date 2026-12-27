"""Lays plain solids of a known size down in blocks and melts them, and prints what comes of each as JSON: {the solid: {kinds, half: what the blocks are and how far each reaches from its
middle, steps: how many of them come at once, alike: how much of the space the two fill they fill together, long: how much of its longest side is left once it's melted down to its large
forms, front, pieces: how far its middle ones reach to the front, and how many separate pieces they are}}. Takes no pictures."""
import json
import sys

import numpy as np

sys.path.insert(0, sys.argv[-1])
from photo import solids  # noqa: E402

A = np.linspace(0, 2 * np.pi, 49)[:-1]


def box(size, middle=(0, 0, 0)):
    points = np.array([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]) * size + middle
    sides = (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)
    return points, np.array([three for a, b, c, d in sides for three in ((a, b, c), (a, c, d))])


def drum(radius, tall):
    ring = np.stack([radius * np.cos(A), radius * np.sin(A)], 1)
    points = np.concatenate([np.c_[ring, np.full(48, -tall / 2)], np.c_[ring, np.full(48, tall / 2)], [(0, 0, -tall / 2), (0, 0, tall / 2)]])
    i, j = np.arange(48), (np.arange(48) + 1) % 48
    return points, np.concatenate([np.stack([i, j, j + 48], 1), np.stack([i, j + 48, i + 48], 1), np.stack([j, i, np.full(48, 96)], 1), np.stack([i + 48, j + 48, np.full(48, 97)], 1)])


def ball(radius):
    up = np.linspace(0, np.pi, 25)
    points = np.array([(radius * np.sin(u) * np.cos(a), radius * np.sin(u) * np.sin(a), -radius * np.cos(u)) for u in up for a in A])
    i, j = np.meshgrid(np.arange(24), np.arange(48), indexing="ij")
    a, b, c, d = i * 48 + j, i * 48 + (j + 1) % 48, (i + 1) * 48 + (j + 1) % 48, (i + 1) * 48 + j
    return points, np.concatenate([np.stack([a, b, c], 2).reshape(-1, 3), np.stack([a, c, d], 2).reshape(-1, 3)])


def moved(thing, by):
    return thing[0] + by, thing[1]


def together(*some):
    first = np.cumsum([0] + [len(points) for points, _ in some])
    return np.concatenate([points for points, _ in some]), np.concatenate([corners + start for (_, corners), start in zip(some, first)])


def apart(faces):
    """How many pieces some faces make that share no point."""
    root = list(range(int(faces.max()) + 1))

    def top(i):
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i

    for face in faces.tolist():
        for i in face[1:]:
            root[top(i)] = top(face[0])
    return len({top(i) for i in np.unique(faces).tolist()})


THINGS = dict(
    cube=box((1, 1, 1)), barrel=drum(0.3, 0.9), ball=ball(0.5),
    table=together(box((1.6, 0.9, 0.08), (0, 0, 0.76)), *(box((0.08, 0.08, 0.72), (x, y, 0.36)) for x in (-0.7, 0.7) for y in (-0.38, 0.38))),
    spectacles=together(ball(0.5), *(box((0.2, 0.012, 0.012), (0, -0.525, up)) for up in (-0.1, 0.1)), *(box((0.012, 0.012, 0.2), (side, -0.525, 0)) for side in (-0.1, 0.1))),  # a frame of wire a little before it
    hairpin=together(ball(0.5), moved(drum(0.005, 0.08), (0, 0, 0.53)), moved(ball(0.02), (0, 0, 0.57))),  # with a knob at its end
    sword=together(box((0.03, 0.006, 0.8), (0, 0, 0.6)), box((0.12, 0.05, 0.015), (0, 0, 0.2)), box((0.03, 0.03, 0.2), (0, 0, 0.1))),
)
out = {}
for name, (points, corners) in THINGS.items():
    grid = solids.filled(points, corners)
    steps = solids.blocks(grid)
    found = [one for some in steps for one in some]
    held = np.zeros(grid.full.shape, bool)
    for one in found:
        place, inside = solids.within(held.shape, one._replace(middle=(one.middle - grid.low) / grid.cell, half=one.half / grid.cell + 0.5))
        held[place] |= inside
    (left, _), (middle, faces) = (solids.melted(solids.filled(points, corners, 140), much * float(np.linalg.norm(np.ptp(points, axis=0)))) for much in (0.022, 0.009))
    longest = int(np.ptp(points, axis=0).argmax())
    out[name] = dict(kinds=[one.kind for one in found], half=[sorted(np.round(one.half, 3).tolist()) for one in found], alike=round(float((held & grid.full).sum() / (held | grid.full).sum()), 3),
                     long=round(float(np.ptp(left[:, longest]) / np.ptp(points[:, longest])), 3), front=round(float(-middle[:, 1].min()), 3), pieces=apart(faces), steps=[len(some) for some in steps])
print("FORMS" + json.dumps(out))
