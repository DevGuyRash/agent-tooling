"""The picture it was made from, beside the thing itself."""
from . import figure
from .kit import SIDES, Drawing, Gap, Stack, feel, heading, stand
from photo import bounds


@figure("match", "Beside its picture", "the picture it was made from and the model from the same side, equally large. A sheet of several sides gets all of them", stages=("reference", "likeness"), numbers=(),
        needs=lambda ask, models: "" if any(model.picture for model in models) else "there's no picture to hold it against. Give one with --match")
def match(ask, models):
    pairs = [model for model in models if model.picture]
    return Stack(heading("Beside its picture", "What it was to look like, and what it is."), Gap(34), Stack(*[pair(ask, model) for model in pairs], gap=60))


def figures_of(ask, model):
    """What its picture shows, as (its place in it as shares of the picture, degrees round, degrees up). Where nobody can tell from which side that is, it's taken for the front."""
    found = model.told.get("pictured", [])
    if ask.match_view or not found:
        return [((0.0, 0.0, 1.0, 1.0) if not found else found[0]["box"], *(ask.match_view or SIDES["front"]))]
    return [(one["box"], one["around"], one["up"]) for one in found]


def pair(ask, model):
    """The picture, and the same picture again with the model in the place of what it shows: beside it, or under it where a sheet is wider than it's tall."""
    shown, far = figures_of(ask, model), feel(model)
    art_wide, art_tall = model.picture_size
    shape, gap, under = art_wide / art_tall, 70, 60

    def lay(wide):
        """How wide and tall each of the two is, and whether they lie one under the other."""
        stacked = shape > 1.25 and len(shown) > 1 or wide < 800 and shape > 0.9
        room = wide if stacked else (wide - gap) / 2
        tall = min(room / shape, 860)
        return tall * shape, tall, stacked

    def height(wide):
        _, tall, stacked = lay(wide)
        return (2 * tall + 40 if stacked else tall) + under * (1 + stacked)

    def draw(page, x, y, wide, _):
        across, tall, stacked = lay(wide)
        room = wide if stacked else (wide - gap) / 2
        left = x + (room - across) / 2
        page.picture(model.picture, left, y, across, tall, corner=10, says="the picture to match")
        page.words("The picture", x + room / 2, y + tall + 42, "label", align="middle")
        x, y = (left, y + tall + under + 40) if stacked else (x + room + gap + (room - across) / 2, y)
        for (start, top, end, foot), around, up in shown:  # each as large as it's drawn, on the line it's drawn on
            box = bounds(model.outline, around, up, far)
            unit = min((foot - top) * tall / (box[3] - box[1]), 1.15 * (end - start) * across / (box[2] - box[0]))
            stand(page, model, x + (start + end) / 2 * across - (box[0] + box[2]) / 2 * unit, y + foot * tall + box[1] * unit, unit, around, up, far)
        page.words(model.name, x + across / 2, y + tall + 42, "label", align="middle")

    return Drawing(height, draw)
