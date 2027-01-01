"""The look of a dark room in a hospital: what a model is like inside, on films that light shines through."""
from looks import Style

TYPED = lambda size, colour="ink", leading=1.42: Style("typed", size, leading, 0.0, colour)

LOOK = dict(
    ground="#0c1318", type="#dcf0fa", says="radiographs on light boxes in a dark room: what's inside, the skeleton, and cuts through the body", lit=[],
    letters={
        "name": Style("lead", 400, 0.90, -0.02, "type"), "title": Style("lead", 50, 1.1, -0.012, "type"), "lead": TYPED(40, leading=1.3), "number": Style("lead", 56, 1.05, -0.01, "ink"),
        "figure": Style("lead", 36, 1.10, -0.005, "ink"), "body": TYPED(25), "label": TYPED(25), "note": TYPED(22, "soft", 1.36),
    },
    colours={},
    parts=("cover", "outside", "match", "scene", "around", "slices", "moves", "numbers"),
    covers={"size": "outside", "ring": "around", "closest": "slices", "layers": "slices", "moved": "pairs"},  # that says how large the films are that it took, and what lies under the surface is what all of them show
)

from . import films  # noqa: E402, F401, its parts of the page
