"""Places that somebody names, from close by, in every model that's shown. Of two versions of one thing each stands whole on its side, and between them the two are cut into one."""
from fnmatch import fnmatchcase
import math
import re
from typing import NamedTuple

from asking import Trouble, view_of
from facts.say import listing
import joined
from photo import bounds, landed, Shot
from rigs import SIDES
from typed import hint

from . import figure
from .kit import Drawing, Gap, Grid, Row, Stack, Words, heading
from .numbers import shortened, straight

ROOM = 1.18  # how much more than a place a picture of it holds
CENTRAL = 0.3  # a place that lies nearer to the middle than this, as a share of the way out, is seen from the front and not from its own side
LISTED = 40  # how many names --explain tells of one kind
CLOSEST = 50  # how many times as close as all of a place somebody can go, and how many times as far off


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
    spot = asked(text)
    title, boxes = chosen(spot.what, models)
    view, title, called = spot.view or seen_from(ask, models, boxes), ", ".join([title, *spot.how]), f"{title} {text[len(spot.what):]}"
    if same:  # all of them show the same piece of the world, so that nothing seems to have grown or moved that hasn't
        held = [box and tuple(tuple(value * much + by for value, by in zip(corner, off)) for corner in box) for box, much, off in zip(boxes, times, moved)]
        frame = framed([box for box in held if box], view, spot.closer)
        shots = [Shot(model.file, *view, tuple(round((value - by) / much, 6) for value, by in zip(frame, landed([off], *view)[0] * 2)), floor="") for model, much, off in zip(models, times, moved)]
    else:
        shots = [box and Shot(model.file, *view, framed([box], view, spot.closer), floor="") for model, box in zip(models, boxes)]
    note = lambda box: "" if box else "Nothing here has that name. This is the same place." if same else "Nothing here has that name."
    fine = [painted(hits) for hits in wanted(spot.what, models)]
    tiles = [seen(called, model.name if len(models) > 1 else "", note(box), [(shot, f"{model.name}, {title} close up", much)]) for model, box, shot, much in zip(models, boxes, shots, fine)]
    if same and len(models) == 2:
        both = seen(called, "Half of each", "", [(shot, f"{model.name}, {title} close up, {side} half", much) for model, shot, side, much in zip(models, shots, ("left", "right"), fine)])
        body = Row(tiles[0], both, tiles[1], gap=22)
    else:
        body = Grid(tiles, least=300, gap=22, below=30) if len(models) > 1 else Row(tiles[0], Gap(0), Gap(0), gap=22, shares=(2, 1, 1))
    first = title.partition(",")[0]
    return Stack(Words(title[:1].upper() + title[1:] if first.isalpha() and first.islower() else title, "label"), Gap(12), body)


def seen(called, name, note, shots):
    """A square picture of a place with the name of its model under it. Two pictures are cut into one. called: what the place is asked for by. shots: each with what it shows in words, and how finely that's
    painted."""

    def draw(page, x, y, wide, tall):
        page.panel(x, y, wide, wide, "ink", corner=18, fade=0.07, z=0.5)
        before = page.within
        for k, (shot, says, fine) in enumerate(shots):
            if len(shots) == 2:
                page.within = x + k * wide / 2, y, wide / 2, wide, before[4] if before else 0
            if shot:
                page.picture(shot, x, y, wide, wide, corner=18, says=says, called=(called, name), fine=fine)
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


def framed(boxes, view, closer=1.0):
    """The square of a picture from there that holds all of these boxes: left, foot, right, top, in metres. closer: how many times as close as that somebody wants to be, to the middle of it."""
    corners = [(x, y, z) for low, high in boxes for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
    left, foot, right, top = bounds(corners, *view)
    reach, x, y = max(right - left, top - foot, 1e-4) / 2 * ROOM / closer, (left + right) / 2, (foot + top) / 2
    return tuple(round(value, 6) for value in (x - reach, y - reach, x + reach, y + reach))


# --- what somebody means by a name -------------------------------------------------------------------------------------------------------


class Spot(NamedTuple):
    """What --near asks for: a place by its name, from where it's to be seen if somebody said so, and how many times as close as all of it."""

    what: str
    view: "tuple | None" = None
    closer: float = 1.0

    @property
    def how(self):
        """The last two in words, as far as somebody said them."""
        side = [next((name for name, view in SIDES.items() if view == self.view), f"{self.view[0]:g}° round and {self.view[1]:g}° up")] if self.view else []
        return side + [f"{self.closer:g} times as close"] * (self.closer != 1)


def asked(text):
    """A Spot out of 'head', 'head@left', 'head@40,5@x2' or 'Before=Head,After=face_head@x2'. What follows an @ and is neither of the two belongs to the name."""
    what, view, closer, side = text, None, None, ""
    while "@" in what:
        rest, _, last = what.rpartition("@")
        last = last.strip()
        if found := view_of(last):
            if view:
                raise Trouble(f"--near {text}: a picture is taken from one side, so name the place once for each, as '{rest}@{last}' '{rest}@{side}'")
            view, side = found, last
        elif re.fullmatch(r"x(\d+\.?\d*|\.\d+)", last) and closer is None:
            closer = float(last[1:])
            if not 1 / CLOSEST <= closer <= CLOSEST:
                raise Trouble(f"--near {text}: how much closer goes from x{1 / CLOSEST:g} to x{CLOSEST}")
        else:
            break
        what = rest
    return Spot(what, view, closer or 1.0)


def chosen(text, models):
    """What a place is called on the page, and the box it fills in each model, as (low, high), or None where a model has nothing of that name."""
    said, found = told(text, models), wanted(text, models)
    boxes = [(tuple(min(one["low"][i] for one in hits) for i in range(3)), tuple(max(one["high"][i] for one in hits) for i in range(3))) if hits else None for hits in found]
    return said[0].strip("*?_.- ") or text, boxes


def painted(places):
    """How many dots of paint lie along a metre of the finest of these places, or None where they wear no picture."""
    return max((one["fine"] for one in places if one.get("fine")), default=None)


def told(text, models):
    """What a place is called in each model: the same in all of them, or for each what somebody said, as in Before=Head,After=face_head."""
    if "=" not in text:
        return [text] * len(models)
    said = {}
    for pair in text.split(","):
        who, _, what = pair.partition("=")
        at = next((i for i, model in enumerate(models) if model.name.casefold() == who.strip().casefold()), None)
        if at is None or at in said or not what.strip():
            said = {}
            break
        said[at] = what.strip()
    if len(said) != len(models):
        raise Trouble(f"--near {text}: give it once for each model, as {','.join(f'{model.name}=PLACE' for model in models)}")
    return [said[i] for i in range(len(models))]


def wanted(text, models):
    """The places that are meant in each model. Where they have one name for it, it's enough that one of them has it."""
    found = [meant(what, model, text) for what, model in zip(told(text, models), models)]
    if not all(found) if "=" in text else not any(found):
        lacks = [model for model, hits in zip(models, found) if not hits][:2]
        what = told(text, models)[models.index(lacks[0])].partition("@")[0]
        says = hint(what, [one["name"] for one in lacks[0].told["named"]])
        if gone := [name for name in lacks[0].told.get("guessed", ()) if what.casefold() in name.casefold()]:
            says = f" {listing(gone, 3)} {'was' if len(gone) == 1 else 'were'} left out as what it was photographed on, and --ground keeps it."
        says += " After an @ stands a side such as left, degrees round and up such as 40,5, or how much closer, such as x2." if "@" in text else ""
        raise Trouble(f"--near {text}: nothing has that name" + (f" in {lacks[0].name}" if any(found) else "") + f".{says} There are " + "; ".join((f"in {model.name} " if len(models) > 1 else "") + names(model) for model in lacks))
    return found


def meant(what, model, text):
    """The places somebody means. Its parts come first, and whatever is painted gold isn't meant where some are called so."""
    hits = matching(what, model, text)
    return [one for one in hits if one["kind"] == hits[0]["kind"]]


def matching(what, model, text):
    """All that go by a name: the one of exactly that name, all that a pattern such as gold* takes in, all that begin with that word, or the only one that has it anywhere in its name. Only a game file says
    what it calls its parts itself. Those of others can have a number behind their name that Blender gave them, so what's called just so without that comes before what's only spelled alike."""
    named, low = model.told["named"], what.casefold()
    either = lambda name: (name, name.rpartition(":")[2])  # a skeleton from elsewhere may have the name of its maker before each of its bones
    ways = (
        lambda name: name == what,
        lambda name: re.sub(r"\.\d{3,}$", "", name) == what,
        lambda name: low in [one.casefold() for one in either(name)],
        lambda name: ("*" in what or "?" in what) and any(fnmatchcase(one.casefold(), low) for one in either(name)),
        lambda name: beginning(name).casefold() == low,
    )
    for way in ways:
        if hits := [one for one in named if way(one["name"])]:
            return hits
    hits = [one for one in named if low in one["name"].casefold()]
    if len(hits) > 1:
        raise Trouble(f"--near {text}: {model.name} has {len(hits)} places like that: {listing([one['name'] for one in hits], 12)}. Name one, or '*{what}*' for all of them together")
    return hits


WORDS = re.compile(r"[^\W\d_a-z]+(?![a-z])|[^\W\d_][^\W\d_A-Z]*")  # ABC, Abc and abc, and other scripts


def beginning(name):
    """What a name begins with, by which the parts of one thing mostly belong together: gold for gold_chain_L, cape for capeC2, LeftHand for mixamorig:LeftHandIndex1."""
    name = name.rpartition(":")[2]
    words = [*WORDS.finditer(name)]
    if not words:
        return ""
    last = words[1] if len(words) > 1 and words[0].group().casefold() in ("left", "right", "l", "r") else words[0]
    return name[: last.end()]


def names(model, but=()):
    """The places one can name on a model, by what they are. Three or more that begin the same are told as one. but: those that needn't be told."""
    return by_kind([one for one in model.told["named"] if one["name"] not in but]) or ("nothing else" if but else "nothing with a name")


def by_kind(places):
    """The names of these places in a line, those of each kind together."""
    out = []
    for kind in dict.fromkeys(one["kind"] for one in places):
        groups, said = {}, []
        for one in places:
            if one["kind"] == kind:
                groups.setdefault(beginning(one["name"]).casefold(), []).append(one["name"])
        for low, them in groups.items():
            said += [f"{beginning(them[0])}* ({len(them)})"] if low and len(them) > 2 else them
        out.append(f"{kind} {listing(said, LISTED)}")
    return ", ".join(out)


def explained(text, models):
    """What --near finds under a name, every one of them, and what else goes by it and isn't shown."""
    name, out = asked(text).what, []
    wanted(name, models)  # says so itself where that's nothing
    for what, model in zip(told(name, models), models):
        hits, said = matching(what, model, text), []
        for kind in dict.fromkeys(one["kind"] for one in hits):
            said.append(f"{kind} " + ", ".join(one["name"] for one in hits if one["kind"] == kind))
        out.append((f"in {model.name} " if len(models) > 1 else "") + (said[0] + (f" (and not {', '.join(said[1:])})" if said[1:] else "") if said else "nothing"))
    return f"--near {text}: " + "; ".join(out)
