"""The model in a place, or by the light of a set-up."""
import joined
import rigs

from . import figure
from .alone import scene_of
from .kit import Drawing, Gap, Grid, Picture, Stack, heading


@figure("scene", "Out in the world", "the model in one background or in several, with the light and the weather that belong there, or by the light of a set-up", stages=("lighting", "placing"), numbers=(),
        needs=lambda ask, models: "" if ask.worlds or ask.light else "nobody named a background. Give one with --world" if joined.backgrounds() else "there are no backgrounds here")
def scene(ask, models):
    known, rows = joined.backgrounds(), []
    lit = (ask.light.capitalize(), rigs.SETUPS[ask.light].words) if ask.light in rigs.SETUPS else (f"The one that suits {'it' if len(models) == 1 else 'them'} best", "")
    for world in ask.worlds or [""]:  # without a place it's the set-up's own room
        title, says = (known[world]["title"], known[world]["says"]) if world else lit
        pictures = [Stack(Picture(scene_of(ask, model, world), 16 / 9, says=f"{model.name} in {title}"), Drawing(44, named(model.name)) if len(models) > 1 else None) for model in models]
        rows.append(Stack(Grid(pictures, columns=min(len(models), ask.columns or 2), gap=18), Drawing(56, named(title, says))))
    return Stack(heading("Out in the world", "The light in each comes from the place itself.") if ask.worlds else heading("In another light", "Any set-up can be asked for with --light."), Gap(26), *rows, gap=26)


def named(title, says=""):
    def draw(page, x, y, wide, tall):
        across = page.words(title, x, y + 38, "label")
        if says and wide > 900:
            page.words(says, x + across + 18, y + 38, "note")

    return draw
