"""The finished picture by itself, on the page's own ground, in the light of a set-up or in a background."""
import joined
from photo import Scene, Shot, bounds

from . import figure
from .kit import HERO, Drawing, feel


@figure("photo", "", "the finished picture by itself, from edge to edge and without a word on it", edge=True, alone=True, numbers=(), settings=dict(
    share=(0.74, "how much of the picture's width the model may take"),
    floor=("mirror", "what it stands on: mirror is its shadow and a soft reflection, shade only its shadow, none is no floor"),
))
def photo(ask, models):
    """As large as it goes in the picture, on a floor that holds its shadow and a little of its reflection."""
    around, up = ask.view or HERO
    told = ask.of("photo")
    shape = ask.shape or (16 / 9 if ask.worlds else 1.5)

    def staged(page, x, y, wide, tall):
        """Each model in the first background or light that was asked for, one under the other."""
        each = tall / len(models)
        for i, model in enumerate(models):
            page.picture(scene_of(ask, model), x, y + i * each, wide, each, says=f"{model.name}, finished")

    if ask.worlds or ask.light:
        return Drawing(lambda wide: wide / shape * len(models), staged)

    def draw(page, x, y, wide, tall):
        each = wide / len(models)
        for i, model in enumerate(models):
            far = feel(model, 1.15)
            left, foot, right, top = bounds(model.outline, around, up, far)
            unit = min(each * told.share / (right - left), tall * told.share * 0.95 / (top - foot))
            floor = y + tall * 0.86 + foot * unit  # its lowest point, which lies in front of the middle of its floor
            middle = x + each * (i + 0.5) - (left + right) / 2 * unit
            frame = tuple(round(value, 6) for value in ((x - middle) / unit, (floor - y - tall) / unit, (x + wide - middle) / unit, (floor - y) / unit))
            page.picture(Shot(model.file, around, up, frame, round(far, 6), floor={"none": ""}.get(told.floor, told.floor)), x, y, wide, tall, says=f"{model.name}, finished")

    return Drawing(lambda wide: wide / shape, draw)


def scene_of(ask, model, world=None, light=None):
    """The picture of a model in a background or by the light of a set-up. A background is built once for all the models of the page that are about as large, and one set-up chosen for all of
    those, so versions of one stand in the same place and light and are seen from the same spot, and what's of another size isn't lost there. Unless somebody asks for a light, a place where
    several stand has no other than its own."""
    world = world if world is not None else ask.worlds[0] if ask.worlds else ""
    light = light if light is not None else ask.light or (None if world and len(ask.models) > 1 else "")
    around, up = ask.asked_view or (None, None)
    clip = next((clip for clip in model.clips if clip["name"].lower() in ask.clips), None)
    alike = [one for one in ask.models if not one.flat and 0.5 < one.reach / model.reach < 2]
    return Scene(model.file, world, light and light.replace("auto", ""), around, up, box_of(alike) if world else (), clip["name"] if clip else "", clip["most"] if clip else 0.0, hidden=ask.hidden,
                 others=others(ask, model, world), among=tuple(one.file for one in alike) if light is not None and len(alike) > 1 else ())


OTHERS = 12  # models that a background gets besides the one it's built round, since each picture has to hold all of them in memory


def others(ask, model, world):
    """The other models of a page for a background that does something with them, each as (its name, its file)."""
    takes = world and joined.library("worlds").about(world).get("others")
    return tuple((one.name, one.file) for one in ask.models if one is not model and not one.flat)[:OTHERS] if takes else ()


def box_of(models, clip=""):
    """The two corners that hold all of these, low and high."""
    points = [point for model in models if not model.flat for point in model.outline_of(clip)]
    return tuple(tuple(round(edge(axis), 5) for axis in zip(*points)) for edge in (min, max))
