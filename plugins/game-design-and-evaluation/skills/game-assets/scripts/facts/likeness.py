"""How close a model is to another one that stands in the same place, such as its original or an earlier version, and to a drawing of its sides. Nothing is moved or turned to
make them fit, because a model that stands somewhere else is different too."""
from copy import copy
import re

from .fact import Known, Nothing, Unsure, fact, not_yet, np
from .say import listing, share

AROUND = {"the front": (0, 0), "its front left": (45, 10), "its left": (90, 0), "its back left": (135, 10), "the back": (180, 0), "its back right": (225, 10), "its right": (270, 0),
          "its front right": (315, 10), "above": (0, 90)}


class Cast:
    """The model the others are held against, in plain numbers, which last when Blender opens the next file. What it couldn't give raises when somebody asks for it."""

    def __init__(self, model):
        self.path, self.kept = model.path, {}
        for name, find in dict(
            size=lambda: model.size, low=lambda: model.low, high=lambda: model.high, at=lambda: model.at, tree=lambda: model.surface.tree, spots=lambda: model.spots(4000),
            colour=lambda: _painted(model.paint.at(self.spots)), light=lambda: _lit(model, self.spots), parts=lambda: [part.name for part in model.parts], clips=lambda: model.lasts,
        ).items():
            try:
                self.kept[name] = find(), None
            except Exception as why:
                self.kept[name] = None, copy(why)

    def __getattr__(self, name):
        if name.startswith("__") or name not in self.__dict__.get("kept", {}):
            raise AttributeError(name)
        value, why = self.kept[name]
        if why:
            raise copy(why)
        return value


def _painted(seen):
    """The colour some places show, nan where a picture cuts them away."""
    return np.where((seen.there > 0.02)[:, None], seen.colour, np.nan)


def _lit(model, spots):
    """The way light takes some places to face. A sculpt of millions of triangles is as good as its faces."""
    try:
        return model.lit(spots)
    except Unsure:
        return spots.facing


def facing_places(m):
    """Where the places on the other model lie on this one, if it has a surface there that faces the same way: which of them do, and the Corners and points of those."""
    from .paint import Corners

    def find():
        other, s = m.given["against"], m.surface
        hits = [s.tree.find_nearest(point, 0.01 * other.size) for point in other.spots.points.tolist()]
        good = np.array([hit[0] is not None and np.dot(hit[1], way) > 0.3 for hit, way in zip(hits, other.spots.facing)])
        where, triangle = np.array([hit[0] for hit, ok in zip(hits, good) if ok]).reshape(-1, 3), s.kept[[hit[2] for hit, ok in zip(hits, good) if ok]]
        return good, Corners(triangle, _shares(m.at[triangle], where)), where

    return m.keep("facing_places", find)


def _gaps(m):
    """How far many places on the other model are from this one, and the other way round."""

    def find():
        other, mine = m.given["against"], m.spots(4000)
        far = lambda tree, points: np.array([tree.find_nearest(point)[3] for point in points.tolist()])
        return far(m.surface.tree, other.spots.points), far(other.tree, mine.points)

    return m.keep("gaps", find)


@fact("likeness", "Strays from it", "how far apart their surfaces are, on average over both", "metres", "sampled", takes="against", better="less", first=True)
def strays_from_it(m):
    there, here = _gaps(m)
    both = np.r_[there, here]
    from measure import spot

    points = np.r_[m.given["against"].spots.points, m.spots(4000).points]
    note = f"19 of 20 places are within {m.length(float(np.percentile(both, 95)))}, and the furthest is {m.length(float(both.max()))} off near {spot(points[both.argmax()])}"
    return Known(float(both.mean()), note=note if both.max() > 1e-4 * m.size else "")


@fact("likeness", "Missing here", "share of the other's surface that has nothing of this one near it", "share", "sampled", takes="against", better="less", first=True,
      beware="Within a hundredth of its size. Faces nobody can see are left out of a game copy on purpose")
def missing_here(m):
    return float((_gaps(m)[0] > 0.01 * m.given["against"].size).mean())


@fact("likeness", "New here", "share of its surface that has nothing of the other one near it", "share", "sampled", takes="against", beware="Within a hundredth of its size")
def new_here(m):
    return float((_gaps(m)[1] > 0.01 * m.given["against"].size).mean())


@fact("likeness", "Same outline", "how much of their outlines is the same, on average from nine sides", "share", "measured", takes="against", better="more", first=True)
def same_outline(m):
    from .eye import Eye

    other, each = m.given["against"], {}
    low, high = np.minimum(m.low, other.low), np.maximum(m.high, other.high)
    for name, side in AROUND.items():  # both in one frame that has room for the two
        mine, theirs = (Eye(at, *side, (low + high) / 2, np.linalg.norm(high - low) / 2, 384).covered() for at in (m.at, other.at))
        each[name] = float((mine & theirs).sum() / max((mine | theirs).sum(), 1))
    worst = min(each, key=each.get)
    return Known(float(np.mean(list(each.values()))), note=f"least from {worst}, {share(each[worst])}", each=each)


@fact("likeness", "Colour apart", "how different their paint is where both have a surface. Under 1 nobody can tell, 10 is seen at a glance", "", "sampled", takes="against", better="less", first=True,
      beware="Before any light falls on it")
def colour_apart(m):
    from .colour import apart, lab

    other, (good, corners, _) = m.given["against"], facing_places(m)
    if good.sum() < 200:
        raise Nothing("they have too little surface in the same place")
    gap = apart(lab(_painted(m.paint.at(corners))), lab(other.colour[good]))
    if np.isfinite(gap).mean() < 0.5:
        raise Unsure("most of the colour of one of them is made by nodes in Blender, which can't be read")
    gap = gap[np.isfinite(gap)]
    return Known(round(float(gap.mean()), 2), f"{gap.mean():.1f}", f"over 10 on {share(float((gap > 10).mean()))} of it")


def _shares(three, points):
    """How much each corner of a triangle counts at a point on it."""
    e, f, g = three[:, 1] - three[:, 0], three[:, 2] - three[:, 0], points - three[:, 0]
    ee, ff, ef, ge, gf = (np.einsum("ij,ij->i", a, b) for a, b in ((e, e), (f, f), (e, f), (g, e), (g, f)))
    whole = np.maximum(ee * ff - ef * ef, 1e-30)
    b, c = np.clip((ff * ge - ef * gf) / whole, 0, 1), np.clip((ee * gf - ef * ge) / whole, 0, 1)
    return np.stack([1 - b - c, b, c], 1).clip(0, 1)


@fact("likeness", "Height against it", "how tall it is against the other one. 1 is just as tall", "times", "measured", takes="against")
def height_against_it(m):
    other = m.given["against"]
    return float((m.high - m.low)[2] / max((other.high - other.low)[2], 1e-12))


@fact("likeness", "Stands beside it", "how far the middle of it is from the middle of the other one", "metres", "measured", takes="against", better="less")
def stands_beside_it(m):
    other = m.given["against"]
    return float(np.linalg.norm((m.low + m.high) / 2 - (other.low + other.high) / 2))


@fact("likeness", "Triangles against it", "how many triangles it has for each one of the other", "times", "counted", takes="against")
def triangles_against_it(m):
    return len(m.at) / len(m.given["against"].at)


@fact("likeness", "Parts lost", "parts of the other one that it has none of the same name for", "count", "counted", takes="against",
      beware="A game copy joins them on purpose, and one that was only renamed counts as lost")
def parts_lost(m):
    plain = lambda name: re.sub(r"\.\d{3}$", "", name)
    theirs, mine = ({plain(name): name for name in names} for names in (m.given["against"].parts, [part.name for part in m.parts]))
    lost, new = [theirs[name] for name in theirs if name not in mine], [mine[name] for name in mine if name not in theirs]
    return Known(len(lost), note=". ".join(filter(None, (listing(lost, 5), "New: " + listing(new, 3) if new else ""))))


@fact("likeness", "Movements lost", "clips of the other one that it doesn't have", "count", "counted", takes="against", better="less", first=True)
def movements_lost(m):
    theirs = m.given["against"].clips
    if not theirs:
        raise Nothing("the other one has no movements")
    mine = {name.lower(): seconds for name, seconds in m.lasts.items()}
    if len(theirs) == len(mine) == 1:  # then it's clear which is which, whatever they're called
        mine = {next(iter(theirs)).lower(): next(iter(mine.values()))}
    lost = [name for name in theirs if name.lower() not in mine]
    odd = [f"{name} lasts {mine[name.lower()]:.2f} s and was {seconds:.2f} s" for name, seconds in theirs.items() if name.lower() in mine and abs(mine[name.lower()] - seconds) > 0.002 + 0.002 * seconds]
    return Known(len(lost), note=". ".join(filter(None, (listing(lost, 5), listing(odd, 3)))))


@fact("likeness", "Stays behind", "parts that end up somewhere else than the other one has them while it plays, such as an eye that doesn't turn with the head", "count", "sampled", takes="against", better="less",
      slow=True)
def stays_behind(m):
    from gde.proof import played

    other = m.given["against"]
    if not other.clips or not m.clips.entries:
        raise Nothing("one of them has no movements")
    saw = played(other.path, m.path, set(other.parts))
    m.forget()  # that opened both files again, one after the other
    if saw.apart or not saw.compared:
        raise Unsure("their movements can't be told apart, so there's no saying which belong together")
    return Known(len(saw.behind), note=listing([f"{part} by {m.length(far)}, {at:.2f} s into {clip}" for clip, at, part, far in saw.behind], 3))


# ---- held against a drawing
def _drawn(m):
    """How much of its outline is the same as a drawn sheet of its sides has it, and the drawing."""

    def find():
        import bare
        import picture
        from .eye import Eye

        figures, three = picture.sides(picture.artwork(m.given["design"]))
        if not three:
            raise Nothing("the picture doesn't show a front, a side and a back equally tall on plain ground")
        tall, size = float(m.high[2] - m.low[2]), 400
        if tall < 0.02 * m.size:
            raise Nothing("it lies flat on the ground, so there's no height to fit it by")
        sheet, places = bare.Sheet([figures[i][1:] for i in three], tall), bare.Places(m.subject, size)
        middle, radius = places.middle, float(max(m.high - m.low)) / 2 * 1.06
        solids = {turn: Eye(m.at, turn, 0, middle, radius * 1.04, size).covered() for turn in (0, 90, 180, 270)}
        first, same = bare.turned(sheet, solids, places, middle, radius)
        return first, dict(zip(("front", "side", "back"), same)), figures[three[0]]

    return m.keep("drawn", find)


@fact("likeness", "Like its drawn sides", "how much of its outline is where a drawing of its front, side and back has it, on average", "share", "measured", takes="design", better="more", first=True,
      beware="Drawings of one thing from three sides seldom agree with each other by more than 97%")
def like_its_drawn_sides(m):
    turn, each, _ = _drawn(m)
    worst = min(each, key=each.get)
    note = f"least from the {worst}, {share(each[worst])}" + (f", once it's turned {turn}° round" if turn else "")
    return Known(float(np.mean(list(each.values()))), note=note, each=each)


@fact("likeness", "Wider than drawn", "how wide it is for its height from the front, against how wide it was drawn. 1 is just as drawn", "times", "measured", takes="design")
def wider_than_drawn(m):
    turn, _, (_, _, ink) = _drawn(m)
    wide, deep, tall = m.high - m.low
    return float((deep if turn % 180 else wide) / tall / (ink.shape[1] / ink.shape[0]))


@fact("likeness", "Colours off the design", "how far the main colours of the design are from the nearest one on the model. Under 5 it's the same paint, over 20 a colour is missing", "", "sampled", takes="design",
      better="less", first=True, beware="Lightness counts for less, since a picture has light and shade in it")
def colours_off_the_design(m):
    from .colour import apart, lab, main_colours
    from .picture import Picture

    light = lambda names: np.array([[((int(name[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)] for name in names])
    theirs, mine = main_colours(Picture(m.given["design"]).colours_of_it), main_colours(m.colours_of_it)
    one, other = (lab(light([name for name, _ in some])) * (0.5, 1, 1) for some in (theirs, mine))
    gap = apart(one[:, None], other[None]).min(1)
    weight = np.array([part for _, part in theirs])
    far = int((gap * weight).argmax())
    return Known(round(float((gap * weight).sum() / weight.sum()), 1), note=f"most of all {theirs[far][0]}, {share(round(theirs[far][1], 3))} of the picture, which is {gap[far]:.0f} off", each={name: float(g) for (name, _), g in zip(theirs, gap)})


not_yet("like_the_design_from_its_camera", "likeness", "Like the design from its camera", "how much of its outline is where a single picture has it, seen from where that picture was taken",
        "it takes the camera that sight.py finds and a picture on plain ground. look.py --view camera --beside shows the two over each other", "share")
