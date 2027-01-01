"""The look of a measured survey: cool white paper, dark ink, and frames that are themselves the ruler. On plans of buildings grey is what stays, red what's new and yellow what goes, and drawings that
wear this say it the same way."""
from looks import VOICES

LOOK = dict(
    ground="#f1f4f4", type="#17212a", letters=VOICES["serif"], lit=[], says="a measured drawing on white paper: grey for what stays, red for what's new, yellow for what goes",
    colours={
        "ink": "#17212a", "soft": "#4f606b", "line": "#b4c0c6", "field": "#e1e8ea", "paper": "#ffffff",
        "kept": "#5c707e", "new": "#d8322a", "gone": "#f4b41a", "newline": "#a81d16", "goneline": "#946400",
    },
)
# What the parts of a single model are washed in, one after the other, when there's nothing to compare it with.
WASHES = "#5c707e", "#c4553b", "#d6a13a", "#6f8f5b", "#8a5f7d", "#3f7f8c", "#a8794f", "#7a83b5"
