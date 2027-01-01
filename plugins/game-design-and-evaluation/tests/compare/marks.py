"""What a measured drawing is read by: the numbers on a ruler, stretches that only cross a frame, the name of a part that came or went, and how narrow a strip of colour may be."""
from types import SimpleNamespace

import numpy as np

from gde import held, sheets
from gde.changes import Step
from gde.sections import Model
from looks.survey.gauge import Window, told

for near, values, expected in ((2.5, (-7.5, 2.5, 10), ("\u22127.5", "2.5", "10.0")), (25, (75,), ("75",)), (0.25, (0.25,), ("0.25",)), (5, (5,), ("5",)), (0.000025, (0.000075,), ("0.000075",))):
    assert tuple(told(one, near) for one in values) == expected, (near, [told(one, near) for one in values])

window = Window((0, 0), (10, 10), 0, 0, 100, exact=True)
for line, inside, middle in (((-40, 4), (40, 4)), True, (5, 4)), (((-40, 14), (40, 14)), False, None), (((3, -9), (3, 90)), True, (3, 5)), (((-5, 7), (7, 19)), False, None), (((2, 2), (4, 4)), True, (3, 3)):
    on, at = window.within(np.array(line, float))
    assert on[0] == inside and (middle is None or np.allclose(at[0], middle)), (line, on, at)

corners = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
faces = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
base = Model("Plain", corners * 1000, faces, np.zeros(12, int), ["Base"], None)
more = Model("More", np.concatenate([corners * 1000, corners * 250 + [0, 0, 625]]), np.concatenate([faces, faces + 8]), np.repeat([0, 1], 12), ["Base", "Button"], None)
for pair in [base, more], [more, base]:
    step = Step(pair, 0, SimpleNamespace(above=None, stats=["cut"], all_places=False))
    assert abs(step.peak.far - 250) < 1e-6 and step.count == 1, step.peak
    name = sheets.Drawer.named(SimpleNamespace(pair=pair, step=step), step.places[0])
    assert name in ("Button", ""), name  # a model of one part has no name for it
    place = step.places[0]
    assert step.sides[1 - place.side].other.hides([0, 0, 500 + 1], [0, 0, 1]), "the button stands over that"
    assert pair[place.side] is more, place

for wide, seen in (1, False), (2, True), (5, True):
    mask = np.zeros((20, 20), bool)
    mask[4:16, 4:4 + wide] = True
    assert (held.solid(mask).max() > 0.5) == seen, (wide, held.solid(mask).max())
print("MARKS")
