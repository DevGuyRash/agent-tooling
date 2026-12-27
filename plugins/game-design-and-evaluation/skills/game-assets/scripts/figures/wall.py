"""Any number of models, each on a small cover of its own."""
import looks
from paper import Tile

from . import figure
from .cover import small
from .kit import Drawing, Grid


@figure("wall", "", "every model on a small cover in its own colours, for a collection of any size", alone=True, numbers=())
def wall(ask, models):
    across = ask.columns or min(len(models), 2 if len(models) == 4 else 3 if len(models) < 10 else 4 if len(models) < 25 else 6)
    if ask.wide < 1000:  # on a phone, where a name on one of six across would be a few dots high
        across = min(across, 2 if len(models) < 25 else 3)
    room = {1: 1.3, 2: 0.9}.get(across, 0.79)
    tiles = []
    for model in models:
        wears = looks.dress([[tuple(pair) for pair in model.told["colours"]]], ask.letters, model.name) if ask.look == looks.AUTO else ask.paper.wears
        tiles.append(Tile(Drawing(lambda wide: wide / room, small(ask, model, under=model.credit or model.tall)), wears, room))
    return Grid(tiles, columns=across, gap=18)
