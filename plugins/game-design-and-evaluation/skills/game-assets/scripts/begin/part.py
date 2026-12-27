"""NAME: a model from its corners.

A part of a page of show.py that works as it stands. Change one thing after another, and look each time:

    python3 show.py fox.glb --with FILE --parts NAME --quality draft      a page with it
    python3 show.py --check FILE                                          whether it comes out with any model, any number of them, on a wide page and on a phone's
    python3 show.py --new part                                            what may stand in here, and what there is to draw with
"""
from figures import figure
from figures.around import Fair
from figures.kit import SIDES, Gap, Line, Place, Stack, Words, heading

CORNERS = "front left", "back left", "back right", "front right"


@figure("NAME", "From its corners", "the corners on one floor, where a side hides less", stages=("modelling",), settings=dict(many=(4, "how many of its corners are shown, up to four")))
def corners(ask, models):
    sides, rows = CORNERS[: max(1, ask.of("NAME").many)], []
    for model in models:
        line = lambda some, most=430, model=model: Line([Place(model, *SIDES[side], words=side.capitalize()) for side in some], most=most)
        rows += [Words(model.name, "label") if len(models) > 1 else None, Fair(line, sides)]  # in one row, or in two where the names need more room
    return Stack(heading("From its corners", "Every corner of a model at one scale."), Gap(26), *rows)
