"""What it is under its colours: proof that it's a solid thing, and the best view of its form. Or the same view in any coats and shapes somebody asks for."""
from paper import Band
from photo import coats

from . import figure
from .dressed import Seen, several
from .kit import Gap, Grid, Stack, Words, heading, lost
from .swept import Swept

UNDER = (
    ("depth", "How deep it is", ""),
    ("wire", "Its triangles", ""),
    ("bare", "Its shape alone", "no paint, and no bumps that are only painted on"),
    ("own", "Finished", ""),
)

MOST = 2  # models that stand beside each other in strips. More of them are compared coat by coat


@figure("layers", "Under the surface", "one large picture in four strips: how deep it is, its triangles, its bare shape and finished. Or whole, in the coats and shapes that --skins names", reads=("photo.stages:body",), needs=lambda ask, models: lost(ask, models, "layers"), numbers=(), settings=dict(
    lean=(11.0, "how many degrees the cuts between the strips lean"),
    apart=(26, "how far the strips stand apart, in units of a page that is 1600 wide"),
    tall=(1180, "how tall the picture may get"),
))
def layers(ask, models):
    chosen = [(skin, skin.replace("-", " ").capitalize(), coats.says(skin)) for skin in ask.skins]
    if chosen or len(models) > MOST:
        return Stack(heading("Under the surface"), Gap(12), several(models, lambda model: [Seen(ask, model, *one) for one in chosen or UNDER[::-1]], 560))
    told = ask.of("layers")

    def cut(model):
        strips = [(name, dict(skin=skin, note=told_of(model, skin) or note)) for skin, name, note in UNDER]
        return Swept(ask, model, lambda few: strips, told.lean, told.tall, "figure", told.apart)

    shown = cut(models[0]) if len(models) == 1 else Grid([Stack(cut(model), Gap(18), Words(model.name, "label", align="middle")) for model in models], least=560, gap=40, down="foot")
    return shown if ask.stage else Band(Stack(heading("Under the surface"), Gap(20), shown), "deep")


def told_of(model, skin):
    """What's known in numbers of what a strip shows."""
    if skin == "wire":
        return next((number["said"] + " of them" for number in model.numbers if number["name"] == "triangles" and number["state"] == "known"), "")
    return "light is near, dark is far" if skin == "depth" else ""
