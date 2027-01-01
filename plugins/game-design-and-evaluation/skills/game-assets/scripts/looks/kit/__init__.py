"""The look of a plastic kit: a model's real pieces, cast on one frame."""
from looks import Style


def jar(many):
    """How large the jars are when so many stand side by side, as a share of how wide their picture is."""
    return min(0.80 / many, 0.15)


BOX = lambda size, colour="ink", leading=1.24: Style("box", size, leading, 0.0, colour)

LOOK = dict(
    ground="#f3f0e8", type="#d8412a", says="a plastic kit: its real pieces on one frame, how they go together, and its paints", lit=[],
    letters={
        "name": Style("cast", 400, 0.90, 0.0, "type"), "title": Style("cast", 66, 1.0, 0.0, "type"), "lead": BOX(40, leading=1.12), "number": Style("cast", 72, 1.0, 0.0, "ink"),
        "figure": Style("cast", 44, 1.0, 0.0, "ink"), "body": BOX(26), "label": BOX(27), "note": BOX(23, "soft"),
    },
    colours={},
    parts=("cover", "match", "scene", "table", "paints", "numbers"),
    covers={"around": "table", "ring": "table", "closest": "table", "layers": "table", "paints": "table", "moved": "pairs"},  # the instructions turn it by a quarter at every step and show what it's built of, and the jars stand beside them
)

from . import boxed  # noqa: E402, F401, its parts of the page
