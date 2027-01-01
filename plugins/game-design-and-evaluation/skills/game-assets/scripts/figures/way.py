"""The whole way from the first rough blocks to the finished picture, on one model."""
from pathlib import Path

from . import Live
from .dressed import Seen, Strip, by_model, drawn, figure, heavy
from .kit import Box, Gap, Stack, Words, heading
from .swept import Swept

FEW = "Blocks", "Shape", "Triangles", "Colour", "Finished"  # the steps that a phone's page has room for


def steps(ask, model, few=False):
    """What each strip shows, as (what it's called, how it's asked for), and only what this model has. few: those that tell the most, for a narrow page."""
    has, rough, master = model.told["maps"]["has"], model.earlier.get("blocking"), heavy(model)
    out = [
        ("Blocks", dict(skin="clay", file=rough.file) if rough else dict(skin="blocks", much=ask.of("way").blocks)),
        ("Forms", dict(skin="melted", much=0.012)),
        ("Shape", dict(skin="bare", file=master.file if master else "")),
        ("Triangles", dict(skin="wire")),
        model.told["maps"]["seams"] and ("UVs", dict(skin="islands")),
        has["relief"] and ("Normals", dict(skin="normal")),
        ("Occlusion", dict(skin="open")),
        has["rough"] and ("Roughness", dict(skin="rough")),
        not drawn(model) and ("Colour", dict(skin="flat")),  # what's drawn looks like that when it's finished
        ("Finished", dict(skin="own")),
    ]
    return [one for one in out if one and (not few or one[0] in FEW)]


def numbered(shown):
    """The same with a number before each name."""
    return [(f"{i}  {name}", how) for i, (name, how) in enumerate(shown, 1)]


def alive(ask, models):
    """In a browser each strip shows its whole stage while somebody points at it. For that it has to know how many strips each model has on the wide page and on the narrow one."""
    return Live((Path(__file__).with_suffix(".js"),), [[len(steps(ask, model, few)) for model in models] for few in (False, True)])


@figure("way", "From blocks to light", "one model cut into strips, each at another step of being made, and every step by itself below", reads=("photo.stages:maps", "photo.stages:body"), live=alive,
        settings=dict(lean=(13.0, "how many degrees the cuts lean"), blocks=(14, "how many blocks the first strip is made of")))
def way(ask, models):
    back = "Forms are" if all("blocking" in model.earlier for model in models) else "Blocks and forms are"
    return Stack(heading("From blocks to light"), Words(f"{back} worked back from the finished model.", "note"), Gap(24), by_model(models, lambda model: Stack(Swept(ask, model, lambda few: numbered(steps(ask, model, few)), ask.of("way").lean), Gap(20), Every(ask, model)), 36))


class Every(Box):
    """Every step whole, in a row."""

    def __init__(self, ask, model):
        self.ask, self.model = ask, model

    def strip(self, wide):
        return Strip([Seen(self.ask, self.model, words=name, **how) for name, how in steps(self.ask, self.model, wide < 900)], 260, 90, 12, "note")

    def tall(self, page, wide):
        return self.strip(wide).tall(page, wide)

    def put(self, page, x, y, wide):
        self.strip(wide).put(page, x, y, wide)
