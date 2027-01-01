"""The best of it from close by, as large as the page is wide. Nobody has to name a place for that: a face is known by its form, and the others are found by looking at the model."""
import math

from photo import Shot, bounds, landed

from . import figure
from .kit import HERO, Box, feel

FIRST, OTHERS = 0.60, 0.92  # how tall the large picture is, and the ones under it, beside their widths
ROOM, MOST = 1.3, 0.27  # how much more than a face its picture holds from its foot to its top, and how far that goes up and down at most, as a share of the model's longest side: some are nearly all face
STEEP = 20  # degrees from above or below that a face is seen from at most
PLAIN = 0.006  # how much there has to be to see at the best place, or else a page has no such part: see _finest.py
REACH = 0.13  # how far each of the others goes to either side at most, as a share of the model's longest side
APART = 10  # units between two pictures, or else two views of one thing run together into a thing that there isn't
TURNS = 0, 62, 180, -118  # how far round from the first view it's looked at for those


def lacking(ask, models):
    """Why it isn't on a page that nobody asked to have it on. Until somebody has looked, it may be."""
    plain = all(hasattr(model, "finest") and not face_of(model) and not any(place["worth"] >= PLAIN for place in model.finest) for model in models)
    return "nothing on it is finer than the whole of it shows" if plain and "closest" not in ask.chosen else ""


def look(ask, models, works, prints):
    """Has the places found that aren't a face. Where several models share the row, each needs only one."""
    many = max(1, ask.of("closest").many) if len(models) == 1 else 1
    for model in models:
        (around, up), face = ask.view or HERO, face_of(model)
        views = [(around + turn, up, tuple(round(value, 6) for value in bounds(model.outline, around + turn, up))) for turn in TURNS]
        model.finest = [] if many == 1 and face else works.call("figures._finest:finest", [model.file], dict(
            views=views, half=round(REACH * max(model.size), 6), taken=[[*face["at"], near(model, face)]] if face else [], many=many - bool(face), engine=works.engine))


@figure("closest", "From close by", "the places on it that are worth seeing most, its face first if it has one, from edge to edge of the page", reads=("photo.stages:closeup",), numbers=(), edge=True, needs=lacking, first=look, settings=dict(
    many=(3, "how many places there are: the first is large, and the others share the row under it"),
    closer=(1.0, "how many times as close as usual"),
))
def closest(ask, models):
    plates = [[plate for plate in places(ask, model)] for model in models]
    return Plates(plates[0], True) if len(models) == 1 else Plates([one for some in plates for one in some[:1]], False)


def face_of(model):
    """Its face, or what stands where one would be: see photo.stages:closeup."""
    return next((spot for spot in model.told["closeup"] if "face" in spot["name"]), None)


def near(model, face):
    """How far the picture of a face goes up and down from its middle."""
    return min(face["reach"] * ROOM, MOST * max(model.size))


def places(ask, model):
    """Each place as (its model, its name, a function that gives the picture of it for a shape: how wide that is for each unit it's tall)."""
    closer = max(ask.of("closest").closer, 0.05)
    if face := face_of(model):
        yield model, "face" if face["name"] == "face" else "front", lambda shape: portrait(ask, model, face, shape, closer)
    fine = [place for place in model.finest if place["worth"] >= PLAIN] or ([] if face else model.finest[:1])
    for k, place in enumerate(fine, 1):
        yield model, f"detail {k}", lambda shape, place=place: detail(model, place, shape, closer)
    if not face and not fine:  # such as a thing that nothing shows of but its outline
        yield model, "detail 1", lambda shape: somewhere(ask, model, model.told["closeup"][0], shape, closer)


def portrait(ask, model, spot, shape, closer):
    """A face from a little beside the way it looks, which shows more of its form than straight on. In a wide picture it stands to one side and looks into the free space."""
    x, y, z = spot["toward"]
    around = (math.degrees(math.atan2(x, -y)) if math.hypot(x, y) > 0.2 else (ask.view or HERO)[0]) - 24
    up, far = max(-STEEP / 4, min(STEEP, math.degrees(math.asin(max(-1, min(1, z)))) + 4)), feel(model, 0.8)
    ((x, y),) = landed([spot["at"]], around, up, far)
    top = bounds(model.outline, around, up, far)[3]
    high = near(model, spot) / closer
    y = min(y, top - 0.85 * high)  # a picture isn't for what's over its head
    return framed(model, round(around, 1), round(up, 1), x - (0.22 * high * shape if shape > 1.2 else 0), y, high, shape, far)


def somewhere(ask, model, spot, shape, closer):
    around, up = ask.view or HERO
    ((x, y),) = landed([spot["at"]], around, up)
    return framed(model, around, up, x, y, spot["reach"] / closer, shape)


def detail(model, place, shape, closer):
    return framed(model, *place["view"], place["across"], place["high"], place["reach"] * (0.85 if shape > 1.2 else 1) / closer, shape)


def framed(model, around, up, x, y, high, shape, far=0.0):
    return Shot(model.file, around, up, tuple(round(value, 6) for value in (x - high * shape, y - high, x + high * shape, y + high)), round(far, 6), floor="")


class Plates(Box):
    """Pictures of places with hardly any room between them. leads: whether the first has a row of its own."""

    def __init__(self, places, leads):
        self.places, self.leads = places, leads

    def rows(self, wide):
        """Each row as how tall it is and its places."""
        broad, first, others = wide > 1000, self.places[: self.leads], self.places[self.leads :]
        most = (3 if broad else 1) if self.leads else 4 if broad else 2
        each = max(1, min(len(others), most))
        out = [(wide * (FIRST if broad else 0.95), first)] if first else []
        return out + [((wide - APART * (len(row) - 1)) / len(row) * (OTHERS if len(row) > 1 else 0.6), row) for row in (others[at : at + each] for at in range(0, len(others), each))]

    def tall(self, page, wide):
        rows = self.rows(wide)
        return sum(tall for tall, _ in rows) + APART * (len(rows) - 1)

    def put(self, page, x, y, wide):
        before, page.wears = page.wears, page.wears.on("deep")
        page.ground(x, y, wide, self.tall(page, wide), page.wears.ground, z=-9)
        top = y
        for tall, row in self.rows(wide):
            each = (wide - APART * (len(row) - 1)) / len(row)
            for i, (model, name, shot) in enumerate(row):
                page.picture(shot(each / tall), x + i * (each + APART), top, each, tall, z=1, says=f"{model.name}, {name} close up", called=(f"{name} close up", model.name))
            top += tall + APART
        page.wears = before
