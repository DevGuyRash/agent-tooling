"""The look of a printed comic: ink, flat colours and dots, in panels that each show the model from another place."""
from looks import Style

HAND = lambda size, colour="ink", leading=1.16: Style("hand", size, leading, 0.0, colour)

LOOK = dict(
    ground="#f7edd3", type="#d8321f", says="a printed comic: ink and dots, every shot in a panel of its own, and movements with their sound", lit=[],
    letters={
        "name": Style("black", 400, 0.90, -0.02, "type"), "title": Style("black", 58, 1.05, -0.02, "type"), "lead": HAND(40), "number": Style("black", 60, 1.0, -0.02, "ink"), "figure": Style("black", 40, 1.0, -0.02, "ink"),
        "body": HAND(28), "label": HAND(28), "note": HAND(25, "ink"), "small": Style("text", 24, 1.3, 0.0, "ink"),
    },
    colours=dict(black="#17121c", caption="#ffe27a", balloon="#fffdf4"),
    parts=("cover", "match", "scene", "around", "moves", "layers", "size", "numbers"),
    covers={"ring": "around", "closest": "around", "moved": "crowd"},  # under each pair on its seesaw stands what became of it
)

from . import panels  # noqa: E402, F401, its parts of the page
