"""Each picture of a page as a file of its own: the model on the page's ground, as large as somebody asks for and without a word on it. Plain Python.

A page says which pictures there are, from where they're taken and what lies under them. So a picture by itself shows just what it shows there, with two versions cut into one where the page has that. Only how many
dots it has goes by --dots and not by how much room the page gives it."""
from fnmatch import fnmatchcase
import re
from typing import NamedTuple

from asking import Trouble, slug
from facts.say import listing
import laying
from paper import Mark
from photo import Art, Shade, Shot
from rigs import SIDES
from typed import hint

USUAL, SMALLEST, MOST = 2048, 64, 8192  # dots along the longer side of a picture
ROOM = 0.06  # how much more than a model that stands on a floor its picture holds on every side, as a share of its longer side
LONGEST = 80  # letters in the name of a file
THIN = 0.002  # how thick a line in a picture may be, as a share of its longer side. On the page, where the picture is small, it has to be thicker to be seen
BLURRED = 1.5  # how many dots of a picture may fall on one of the paint before somebody should know


class Single(NamedTuple):
    name: str  # of its file, without the ending
    place: str  # the same without the name of its model, which all pictures of one thing have in common
    part: str  # of the page
    marks: list  # what's painted, from the left and the top of the picture on
    wide: float  # in units of the page
    tall: float


def found(models, page):
    """Every picture of a page that's taken of a model, as Singles in the order of the page. models: all of those it's about."""
    return [Single(name, place, group[0].part, *alone(page, group)) for name, place, group in named(models, page)]


def named(models, page):
    """The same pictures by name, without laying each out on its own ground for --explain."""
    names, counts = set(), {}
    for group in together([mark for mark in page.marks if taken(mark)]):
        place, whose = called(models, group)
        while True:  # what there are several of gets a number, the same one in every model
            again = counts[place, whose] = counts.get((place, whose), 0) + 1
            name = "-".join(filter(None, [place, whose, str(again) * (again > 1)]))
            if name not in names:  # as it is where a model is called just like another one with a number behind it
                break
        names.add(name)
        yield name, place, group


def taken(mark):
    """Whether a mark is a picture of a model, and not its shade or something that's only drawn round one, which nobody has any words for."""
    return mark.kind == "picture" and isinstance(mark.source, laying.TAKEN) and not isinstance(mark.source, Shade) and (bool(mark.says) or not isinstance(mark.source, Art))


def together(pictures):
    """These marks in groups, each of which is one picture to whoever looks: those in the same place, and the two halves of something that's cut in two."""
    out = []
    for mark in pictures:
        same = lambda other: other.part == mark.part and (max(abs(a - b) for a, b in zip(mark.box(), other.box())) < 1 or bool(mark.within and other.within) and abs(other.within[0] + other.within[2] - mark.within[0]) < 1
                                                          and other.within[1::2] == mark.within[1::2])
        group = next((group for group in out if same(group[-1])), None)
        group.append(mark) if group else out.append([mark])
    return out


def called(models, group):
    """What the file of a picture is called, as (what it shows, the model where there are several). That's by what somebody named, or else by its part of the page and what's special about it."""
    first = group[0]
    if first.called:
        return tuple(map(filed, first.called)) if filed(first.called[0]) else (first.part, filed(first.called[1]))  # nothing is left of a name such as *
    shot, words = first.source, [first.part]
    whose = next((model.name for model in models if model.file == shot.model), "") if len(models) > 1 and len(group) == 1 else ""
    words.append(next((name for name, view in SIDES.items() if view == (getattr(shot, "around", None), getattr(shot, "up", None))), ""))
    words += [getattr(shot, "skin", "own").replace("own", ""), getattr(shot, "clip", ""), getattr(shot, "world", ""), getattr(shot, "light", "") or ""]
    return filed(" ".join(words)), filed(whose)


def filed(text):
    """The name of a file out of a text. head@-40,5 and head@40,5 are two pictures."""
    return slug(re.sub(r"(?<![^\W_])-(?=\d)", "minus ", text))[:LONGEST].strip("-")


def alone(page, group):
    """What to paint for one of them, and how wide and tall it is: (marks, wide, tall). Under it lies what lies under it on the page, with the light of the ground falling on it as it does on the whole of that."""
    boxes = [seen(page, mark) for mark in group]
    left, top, right, foot = (edge(side) for edge, side in zip((min, min, max, max), zip(*boxes)))
    framed = next((mark for mark in page.marks if mark.kind == "shape" and mark.form and mark.form[0] in ("panel", "disc") and mark.part == group[0].part and near(mark.box(), (left, top, right, foot))), None)
    if not framed and any(getattr(mark.source, "floor", "") == "shade" for mark in group):  # one that ends where its model does
        room = ROOM * max(right - left, foot - top)
        left, top, right, foot = left - room, top - room, right + room, foot + room
    wide, tall, middle = right - left, foot - top, ((left + right) / 2, (top + foot) / 2)
    grounds = [mark for mark in page.marks if mark.kind == "ground" and mark.z <= group[0].z and holds(mark.box(), (*middle, *middle))]
    under = max(reversed(grounds), key=lambda mark: mark.z)
    words = [((mark.box()[0] + mark.box()[2]) / 2, mark.y - mark.size * 0.3) for mark in page.marks if mark.kind == "words"]
    label = lambda mark: mark.z > group[0].z and not holds(mark.box(), (left, top, right, foot)) and any(holds(mark.box(), (*at, *at)) for at in words)  # what words stand on, which are left out
    out = [Mark("ground", -10, x=0, y=0, wide=wide, tall=tall, layers=under.layers, within=None, part="")]
    for mark in page.marks:
        if mark in group or mark.kind == "picture" and belongs(mark, group, (left, top, right, foot)) or mark.kind == "shape" and mark.part == group[0].part and crosses(mark.box(), (left, top, right, foot)) and not label(mark):
            if mark is framed:  # a round picture gets its corners as well
                mark = mark.but(form=("panel", left, top, wide, tall, 0))
            elif mark.kind == "shape" and near(mark.box(), (left, top, right, foot)):  # and nothing drawn round it
                continue
            mark = mark.moved(-left, -top)
            if mark.kind == "picture":
                mark.corner = 0
            elif mark.form and mark.form[0] == "line":
                mark.form = (*mark.form[:2], min(mark.form[2], THIN * max(wide, tall)), *mark.form[3:])
            out.append(mark)
    return out, wide, tall


def seen(page, mark):
    """What shows of a picture on its page, whose tile or whose frame can end before it does."""
    left, top, right, foot = mark.box()
    frames = [(0, 0, page.wide, page.tall)]
    if mark.within:
        x, y, wide, tall = mark.within
        frames.append((x, y, x + wide, y + tall))
    if mark.cut:
        across, down = zip(*mark.cut)
        frames.append((min(across), min(down), max(across), max(down)))
    for frame in frames:
        left, top, right, foot = max(left, frame[0]), max(top, frame[1]), min(right, frame[2]), min(foot, frame[3])
    return left, top, right, foot


def belongs(mark, group, box):
    """Whether something that nobody would call a picture is part of one: the shade that its model throws, or what's drawn under all of it."""
    if taken(mark):
        return False
    if isinstance(mark.source, Shade):
        at = lambda shot: (shot.model, shot.around, shot.up, shot.clip, shot.at)
        return any(isinstance(one.source, laying.Shot) and at(mark.source.of) == at(one.source) and one.within == mark.within and one.box()[0] >= mark.box()[0] and one.box()[2] <= mark.box()[2] for one in group)
    return mark.z <= group[0].z and holds(mark.box(), box)


def near(one, other):
    return max(abs(a - b) for a, b in zip(one, other)) < 6


def holds(one, other):
    """Whether the first box has all of the second in it."""
    return one[0] <= other[0] + 0.5 and one[1] <= other[1] + 0.5 and one[2] >= other[2] - 0.5 and one[3] >= other[3] - 0.5


def crosses(one, other):
    """Whether a shape lies in a picture or runs right through it, and isn't something beside it that only reaches in."""
    if one[2] <= other[0] or one[0] >= other[2] or one[3] <= other[1] or one[1] >= other[3]:
        return False
    return all(one[k] >= other[k] - 0.5 and one[k + 2] <= other[k + 2] + 0.5 or one[k] <= other[k] + 0.5 and one[k + 2] >= other[k + 2] - 0.5 for k in (0, 1))


# --- how large each is -------------------------------------------------------------------------------------------------------------------


def asked(words, usual=USUAL):
    """What --dots says, as (how large all of them are, [(for whose names, how large)]). usual: what they are unless somebody says."""
    each = []
    for word in words:
        name, there, many = word.rpartition("=")
        if not (many.isascii() and many.isdigit()) or there and not name.strip():
            raise Trouble(f"--dots {word}: give a number of dots such as {USUAL}, or NAME=DOTS for some of the pictures, as 'gold*=4096'")
        if not SMALLEST <= int(many) <= MOST:
            raise Trouble(f"--dots {word}: a picture has {SMALLEST} to {MOST} dots along its longer side")
        if there:
            each.append((name.strip(), int(many)))
        else:
            usual = int(many)
    return usual, each


def meant(name, some):
    """Those of these pictures that a name means: all from the part of the page that's called so, or else the one whose file is, all that show this place, all that a pattern such as eye* takes in, or all whose
    names begin so."""
    low = "*".join(map(filed, name.split("*")))
    ways = (lambda one: one.part == name.casefold(), lambda one: one.name == low, lambda one: one.place == low, lambda one: "*" in low and fnmatchcase(one.name, low), lambda one: low and one.name.startswith(low + "-"))
    return next(filter(None, ([one for one in some if way(one)] for way in ways)), [])


def sized(some, told):
    """How many dots each of these gets, wide and tall. told: as asked() gives it. What's said last goes."""
    usual, each = told
    many = {one.name: usual for one in some}
    for name, dots in each:
        many.update({one.name: dots for one in meant(name, some)})
        if not meant(name, some):
            raise Trouble(f"--dots {name}=: no picture is called that.{hint(filed(name), [one.name for one in some])} There are {listing([one.name for one in some], 40)}")
    out = []
    for one in some:
        scale = many[one.name] / max(one.wide, one.tall)
        out.append((max(1, round(one.wide * scale)), max(1, round(one.tall * scale)), scale))
    return out


def blurred(models, one, scale):
    """How many dots of paint go across the longer side of a picture, where it has so many more that they show as a blur, or 0. It goes by the paint of the place it shows, or else by that of the whole model."""
    most = 0
    for mark in one.marks:
        if taken(mark) and isinstance(mark.source, Shot) and mark.source.skin == "own":
            fine = mark.fine or next((model.told.get("painted") for model in models if model.file == mark.source.model), None) or 0
            left, _, right, _ = mark.source.frame
            most = max(most, fine * (right - left) / mark.wide * max(one.wide, one.tall))
    return round(most) if most and max(one.wide, one.tall) * scale > BLURRED * most else 0
