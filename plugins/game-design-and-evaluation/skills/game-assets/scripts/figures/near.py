"""Places that somebody names, from close by, in every model that's shown. Of two versions of one thing each stands whole on its side, and between them the two are cut into one."""
from fnmatch import fnmatchcase
import math
import re

from facts.say import listing
import joined
from photo import bounds, landed, Shot

from . import figure
from .kit import Drawing, Gap, Grid, Row, Stack, Words, heading
from .numbers import shortened, straight

ROOM = 1.18  # how much more than a place a picture of it holds
CENTRAL = 0.3  # a place that lies nearer to the middle than this, as a share of the way out, is seen from the front and not from its own side
LISTED = 24  # how many names --explain tells of one kind


def needs(ask, models):
    return "" if ask.near else "nobody has named a place. --near NAME does, and --explain tells their names"


@figure("near", "Close up", "places that --near names, such as a hand or everything that begins with gold, from close by in every model. Two versions are also cut into one there", needs=needs,
        reads=("photo.stages:named", "photo.stages:closeup"), numbers=())
def near(ask, models):
    ways = joined.library("compare")
    same = bool(ways) and len(models) <= ways.FEW and ways.versions(models)
    times = [1.0] + [ways.grown(models[0], model) if same else 1.0 for model in models[1:]]
    moved = [(0.0, 0.0, 0.0)] + [ways.laid_over(models[0], model, much)[1] if same else (0.0, 0.0, 0.0) for model, much in zip(models[1:], times[1:])]
    rows = [place(ask, models, text, same, times, moved) for text in ask.near]
    return Stack(heading("Close up"), Gap(24), *[box for row in rows for box in (row, Gap(46))][:-1])


def place(ask, models, text, same, times, moved):
    """One of them, in every model."""
    title, boxes = chosen(text, models)
    view = seen_from(ask, models, boxes)
    if same:  # all of them show the same piece of the world, so that nothing seems to have grown or moved that hasn't
        held = [box and tuple(tuple(value * much + by for value, by in zip(corner, off)) for corner in box) for box, much, off in zip(boxes, times, moved)]
        frame = framed([box for box in held if box], view)
        shots = [Shot(model.file, *view, tuple(round((value - by) / much, 6) for value, by in zip(frame, landed([off], *view)[0] * 2)), floor="") for model, much, off in zip(models, times, moved)]
    else:
        shots = [box and Shot(model.file, *view, framed([box], view), floor="") for model, box in zip(models, boxes)]
    note = lambda box: "" if box else "Nothing here has that name. This is the same place." if same else "Nothing here has that name."
    tiles = [seen(model.name if len(models) > 1 else "", note(box), [(shot, f"{model.name}, {title} close up")]) for model, box, shot in zip(models, boxes, shots)]
    if same and len(models) == 2:
        both = seen("Half of each", "", [(shot, f"{model.name}, {title} close up, {side} half") for model, shot, side in zip(models, shots, ("left", "right"))])
        body = Row(tiles[0], both, tiles[1], gap=22)
    else:
        body = Grid(tiles, least=300, gap=22, below=30) if len(models) > 1 else Row(tiles[0], Gap(0), Gap(0), gap=22, shares=(2, 1, 1))
    return Stack(Words(title.capitalize() if title.isalpha() and title.islower() else title, "label"), Gap(12), body)


def seen(name, note, shots):
    """A square picture of a place with the name of its model under it. Two pictures are cut into one."""

    def draw(page, x, y, wide, tall):
        page.panel(x, y, wide, wide, "ink", corner=18, fade=0.07, z=0.5)
        before = page.within
        for k, (shot, says) in enumerate(shots):
            if len(shots) == 2:
                page.within = x + k * wide / 2, y, wide / 2, wide, before[4] if before else 0
            if shot:
                page.picture(shot, x, y, wide, wide, corner=18, says=says)
        page.within = before
        if len(shots) == 2:
            page.line([(x + wide / 2, y), (x + wide / 2, y + wide)], 2.5, "ink", z=3)

    return Stack(Square(draw), name and Gap(12), name and Under(name), note and Words(note, "note"))


class Square(Drawing):
    def __init__(self, draw):
        super().__init__(lambda wide: wide, draw)


class Under(Drawing):
    """The name of a model under its picture, on as many lines as it takes to keep both of its ends."""

    def __init__(self, name):
        super().__init__(34, lambda page, x, y, wide, tall: page.words(shortened(page, name, "note", wide, 1)[0], x, y + 22, "note", "ink"))


# --- from where, and how much of it ------------------------------------------------------------------------------------------------------


def seen_from(ask, models, boxes):
    """The side a place is seen from, for all of them alike: what somebody asked for, or else from outside, wherever on the model it lies. What's in the middle is seen the way its face is, or like the rest of the page."""
    if ask.asked_view:
        return tuple(ask.asked_view)
    model, (low, high) = next((model, box) for model, box in zip(models, boxes) if box)
    x, y = ((a + b) / 2 for a, b in zip(low[:2], high[:2]))
    across, deep = (max(side / 2, 1e-9) for side in model.size[:2])
    if math.hypot(x / across, y / deep) < CENTRAL:
        return straight(model) or tuple(ask.view or (30, 10))
    return round(math.degrees(math.atan2(x, -y)) / 15) * 15, 10


def framed(boxes, view):
    """The square of a picture from there that holds all of these boxes: left, foot, right, top, in metres."""
    corners = [(x, y, z) for low, high in boxes for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
    left, foot, right, top = bounds(corners, *view)
    reach, x, y = max(right - left, top - foot, 1e-4) / 2 * ROOM, (left + right) / 2, (foot + top) / 2
    return tuple(round(value, 6) for value in (x - reach, y - reach, x + reach, y + reach))


# --- what somebody means by a name -------------------------------------------------------------------------------------------------------


def chosen(text, models):
    """What a place is called on the page, and the box it fills in each model, as (low, high), or None where a model has nothing of that name."""
    from asking import Trouble

    said = {id(model): text for model in models}
    if "=" in text:  # each has a name of its own for it
        said = {}
        for pair in text.split(","):
            who, _, what = pair.partition("=")
            model = next((model for model in models if model.name.casefold() == who.strip().casefold()), None)
            if model is None or not what.strip():
                raise Trouble(f"--near {text}: give it as MODEL=PLACE, one for each with a comma between them. The models here are {', '.join(model.name for model in models)}")
            said[id(model)] = what.strip()
    boxes = []
    for model in models:
        hits = meant(said[id(model)], model.told["named"], model, text) if id(model) in said else []
        boxes.append((tuple(min(one["low"][i] for one in hits) for i in range(3)), tuple(max(one["high"][i] for one in hits) for i in range(3))) if hits else None)
    if not any(boxes) or "=" in text and not all(box for model, box in zip(models, boxes) if id(model) in said):
        raise Trouble(f"--near {text}: nothing has that name. There are " + "; ".join(names(model) if len(models) == 1 else f"{model.name}: {names(model)}" for model in models[:2]))
    return next(iter(said.values())).strip("*?_.- ") or text, boxes


def meant(what, named, model, text):
    """The places somebody means: the one of exactly that name, all that a pattern such as gold* takes in, all that begin with that word, or the only one that has it anywhere in its name."""
    from asking import Trouble

    low = what.casefold()
    ways = (lambda name: name == what, lambda name: name.casefold() == low, lambda name: ("*" in what or "?" in what) and fnmatchcase(name.casefold(), low), lambda name: word(name) == low)
    for way in ways:
        if hits := [one for one in named if way(one["name"])]:
            return [one for one in hits if one["kind"] == hits[0]["kind"]]  # its parts come first, and whatever is painted gold isn't meant where some are called so
    hits = [one for one in named if low in one["name"].casefold()]
    if len(hits) > 1:
        raise Trouble(f"--near {text}: {model.name} has {len(hits)} places like that: {listing([one['name'] for one in hits], 12)}. Name one, or '*{what}*' for all of them together")
    return hits


def word(name):
    """The word a name begins with, by which the parts of one thing mostly belong together: gold for gold_chain_L, cape for capeC2."""
    return re.split(r"[\W\d_]+|(?<=[a-z])(?=[A-Z])", name.strip("_. "))[0].casefold()


def names(model, but=()):
    """The places one can name on a model, by what they are. Three or more that begin with the same word are told as one. but: those that needn't be told."""
    out = []
    for kind in dict.fromkeys(one["kind"] for one in model.told["named"]):
        some, groups = [one["name"] for one in model.told["named"] if one["kind"] == kind and one["name"] not in but], {}
        for name in some:
            groups.setdefault(word(name), []).append(name)
        told = []
        for begins, them in groups.items():
            together = begins and len(them) > 2 and all(name.casefold().startswith(begins) for name in them)
            told += [f"{begins}* ({len(them)})"] if together else them
        out += [f"{kind} {listing(told, LISTED)}"] * bool(told)
    return ", ".join(out) or ("nothing else" if but else "nothing with a name")
