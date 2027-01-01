"""The look of a relief map: a model is an island, and several are an archipelago. How high a place lies is how far it comes toward whoever looks."""
from looks import Style

# What the ground is coloured in, from the shore to the highest summit.
BANDS = "#74a884", "#9dbf87", "#c6d394", "#e9e2a4", "#eccb8c", "#dba873", "#bd8a63", "#b7a99d", "#fbf8f4"

LOOK = dict(
    ground="#f5efdf", type="#1f4c5c", says="a relief map: the model is an island, and how high a place lies is how far it comes toward you", lit=[],
    letters={
        "name": Style("map", 300, 0.95, 0.10, "type"), "title": Style("mapitalic", 60, 1.1, 0.0, "type"), "lead": Style("mapitalic", 42, 1.22, 0.0, "ink"),
        "number": Style("map", 56, 1.05, 0.0, "ink"), "figure": Style("map", 38, 1.10, 0.0, "ink"), "body": Style("map", 26, 1.42, 0.0, "ink"), "label": Style("mapbold", 25, 1.30, 0.0, "ink"),
        "note": Style("mapitalic", 24, 1.36, 0.0, "soft"),
    },
    colours=dict(paper="#f6f1e1", land="#4b3a2c", route="#b8452c", town="#fffdf6", deep="#2f7f98", scale="#a9cfc4"),
    parts=("cover", "match", "scene", "around", "numbers"),
    covers={"size": "cover", "ring": "around", "closest": "cover", "layers": "around", "moved": "pairs"},  # the grid is in true metres and every island says how tall it is, and one of the small maps shows how deep it is
)

from . import sheet  # noqa: E402, F401, its parts of the page
