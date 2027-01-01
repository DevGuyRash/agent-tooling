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
WASHES = "#5c707e", "#3f8c86", "#a8794f", "#8a5f7d", "#6f8f5b", "#7a83b5", "#b77d8a", "#b3a878"
OTHERS = "#b4bfc4"  # all that are left
AMONG = "#b4bfc4", "#c6c0b4", "#a3b3b6", "#c3b9c3", "#b3bda9"  # and the same where they're still to be told from what's beside them
