"""One model in everything there is to choose from, to choose by eye."""
from asking import picture_size
import joined
import looks
from paper import Tile
import rigs

from . import figure
from .alone import scene_of
from .cover import small
from .kit import Drawing, Gap, Grid, Picture, Stack, Words, heading


@figure("looks", "Every look", "your model in every look, each under the name to ask for it by", alone=True, numbers=())
def every_look(ask, models):
    drawn = [Stack(Picture(str(file), (size := picture_size(file))[0] / size[1], corner=6), Gap(12), named_as(name, looks.known()[name]["says"])) for name, file in ask.covers.items()]
    palettes = [[tuple(pair) for pair in models[0].told["colours"]]]
    worn = {looks.AUTO: looks.dress(palettes, ask.letters, ask.title), **{name: looks.named(name, ask.letters) for name in looks.known() if name not in ask.covers}}
    tiles = [Tile(Drawing(lambda wide: wide / 0.79, small(ask, models[0], under=f"--look {name}")), wears, 0.79) for name, wears in worn.items()]
    return Stack(heading("Every look", "Name one with --look, or give a colour of your own such as --look #24403f."), Gap(30), Grid(tiles, columns=4, gap=18),
                 *([Gap(70), heading("Drawn from the model", "These draw whole pages in a way of their own."), Gap(30), Grid(drawn, columns=2, gap=30, below=50)] if drawn else []))


@figure("lights", "Every light", "your model by the light of every set-up, each under the name to ask for it by", alone=True, numbers=())
def every_light(ask, models):
    shots = {name: (scene_of(ask, models[0], "", name), one.words) for name, one in rigs.SETUPS.items()}
    return Stack(heading("Every light", "Name one with --light, for a finished picture or a film."), Gap(30), named(shots))


@figure("worlds", "Every background", "your model in every background, each under the name to ask for it by", alone=True, numbers=(),
        needs=lambda ask, models: "" if joined.backgrounds() else "there are no backgrounds here")
def every_world(ask, models):
    shots = {name: (scene_of(ask, models[0], name), told["says"]) for name, told in joined.backgrounds(endings=False).items()}
    return Stack(heading("Every background", "Name one or more with --world."), Gap(30), named(shots, 2))


def named(shots, columns=3):
    """Pictures side by side, each with its name and what it's good for. shots: {name: (what it shows, a few words)}."""
    return Grid([Stack(Picture(shot, 1.6, corner=6), Gap(10), named_as(name, says)) for name, (shot, says) in shots.items()], columns=columns, gap=26, below=40)


def named_as(name, says):
    """The name to ask for something by, and what it is."""
    return Stack(Words(name, "label"), Words(says[:1].upper() + says[1:] + ".", "note", most=3))
