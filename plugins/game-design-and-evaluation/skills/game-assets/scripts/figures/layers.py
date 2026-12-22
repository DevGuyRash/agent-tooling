"""What it is under its colours: proof that it's a solid thing, and the best view of its form. Or the same view in any coats and shapes somebody asks for."""
from photo import coats

from . import figure
from .dressed import Seen, several
from .kit import Gap, Stack, heading

UNDER = (
    ("own", "Finished", ""),
    ("bare", "Its shape alone", "no paint, and no bumps that are only painted on"),
    ("wire", "Its triangles", ""),
    ("depth", "How deep it is", ""),
)


@figure("layers", "Under the surface", "the same view finished, as the bare shape, as its triangles and by how deep it is. Or in the coats and shapes that --skins names", numbers=())
def layers(ask, models):
    chosen = [(skin, skin.replace("-", " ").capitalize(), coats.says(skin)) for skin in ask.skins] or UNDER
    return Stack(heading("Under the surface"), Gap(12), several(models, lambda model: [Seen(ask, model, *one) for one in chosen], 560))
