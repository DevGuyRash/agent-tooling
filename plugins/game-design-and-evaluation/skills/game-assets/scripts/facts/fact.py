"""What a number that's told of a model is, and how one more is added: as a function in the file of its stage here, or in a file of somebody's own, with @fact over it. Nothing else has to know of it.

    from facts.fact import Known, Nothing, fact

    @fact("texturing", "Materials on one piece", "the most materials that a single piece of it wears", "count", "counted", first=True, wrong=lambda many: many > 4)
    def materials_on_one_piece(m):
        return max(len(piece.materials) for piece in m.parts)

It's asked for by the function's name, which in a file of one's own is that of the file. In @fact stand, in this order:
    stage       the step in making a model that it belongs to
    title       its name for people, in a few words
    means       what it says, for somebody who has never heard the word: begins small and has no full stop
    unit        what its value counts. With "" it's no number and can be anything, and said has to say it
    how         how it came about, which is how far it can be trusted
and by name, where it applies:
    first       True for one of the few to look at first. One of somebody's own is then on every page with numbers, without being asked for
    wrong       says of a value whether that's a fault, whatever the model is for, such as lambda many: many > 4
    better      "less" or "more", where that's so whatever the model is for
    beware      what it can't tell, or takes for granted
    slow        True where it takes seconds for an ordinary model
    goes_by     what else it depends on than the model's form: ("place",) on where it stands in its file, ("size",) on how large it is although it counts no metres

The function gets the model as it's open in Blender, a facts.model.Model. All lengths are in metres. x is across, y is deep with its front at the lower end, and z is up:
    m.low, m.high               its lowest and its highest corner, each as (x, y, z). So wide, deep, tall = m.high - m.low
    m.size                      one number: how far those two corners are apart
    m.parts                     its pieces as a game shows them, each with a name, its points (many, 3), its corners (triangles, 3) as numbers of points, its materials, and paint, which says for each
                                triangle which of those it wears. .owner is the Blender object
    m.at, m.wide                the three corners of every triangle (triangles, 3, 3), and how large each is
    m.bones, m.clips.entries    how many bones it has, and its movements by name
    m.path                      its file
and all that's named below. What takes long is worked out once and kept, whoever asks.

It gives back a value, or Known(value, note="on its lid") where there's more to say. It raises Nothing("it has no lid") for a model that has nothing of the kind, and Unsure("...") where it can't be
trusted. None is better than a wrong one.

For that it stands in every list and in facts, can be asked for on any page, and is told beside any number of other models. And it's checked without anybody writing a test, by itself with show.py --check NAME:
    - It uses nothing that only one of Linux, a Mac and Windows has. Blender is imported inside the function, since the lists are made without it.
    - It comes out for a toy that has a bit of everything, for a ball without a layout or a material, for a flat rug and for an empty file, or says what they lack.
    - It leaves the scene as it was, or the pictures would show what it left.
    - It's the same the second time, and wherever the model stands, unless it goes by the place.
    - Of a model twice as large it has twice as many metres, four times as many square metres and just as many of what counts no lengths, unless it goes by the size.
"""
from typing import Callable, NamedTuple

from .say import UNITS
from .stages import PHASES, STAGES

try:
    import numpy as np  # noqa: F401, the stages take it from here
except ImportError:  # only Blender is sure to bring it, and the facts can be listed without it
    np = None

# How a number came about, which is how far it can be trusted.
HOW = {
    "read": "it stands in the file",
    "counted": "every one was counted",
    "measured": "taken from the whole of it",
    "sampled": "taken from many places all over it, so the last digit can be off",
    "worked out": "follows from other numbers and from what is assumed",
}

# How many triangles are followed through a clip, how many looked at one by one and in how they lie to each other, and how many only for their size and their outline. A master of
# ten million would take hours, and all the memory of an ordinary computer, so facts that would need more than this say so instead.
MOVING, CLOSELY, ROUGHLY = 1_000_000, 2_000_000, 15_000_000

FACTS = {}


class Fact(NamedTuple):
    name: str
    stage: str
    title: str
    means: str  # for somebody who has never heard the word
    unit: str  # what its value counts, one of say.UNITS
    how: str  # one of HOW
    beware: str  # what it can't tell, or takes for granted
    of: tuple  # what it can be asked about: a "model", a "picture"
    takes: str  # what else it needs, one of the things a model can be opened with, such as "against"
    better: str  # "less" or "more", where that's so whatever the model is for
    wrong: "Callable | None"  # says of a value whether it's a fault, whatever the model is for
    first: bool  # one of the few to look at first
    slow: bool  # takes seconds on a model of ordinary size, and longer on a heavy one or one with many clips
    tells: bool  # shows whether its stage was gone through at all. No more than one of a stage does
    find: "Callable | None"  # works it out for a model that is open, and is None where nothing can yet
    yet: str  # why not, and what it would take
    goes_by: tuple = ()  # what else it depends on than the model's form: "place", "size"


class Known(NamedTuple):
    """What came out for one model."""

    value: object = None  # in the unit of its fact, always metric. None where there is none, or nobody can tell
    said: str = ""  # as people read it
    note: str = ""  # what else to know: on which part, in which clip, how it is elsewhere
    each: "dict | None" = None  # the same for each part, clip or picture, where there are several
    state: str = "known"  # or "none", where the model has nothing of the kind, or "unknown", where it couldn't be told. note says why
    load: "float | None" = None  # from 0, light, to 1, heavy, where somebody has published what's light
    word: str = ""  # good, fair or heavy
    wrong: bool = False  # it's a fault, whatever the model is for
    skipped: str = ""  # its stage was left out, and this is how one can tell, such as "no lighter copies lie beside it"


class Nothing(Exception):
    """The model has nothing this fact could be about. The text says what it lacks. skipped: that's because the stage was left out."""

    def __init__(self, lacks, skipped=False):
        super().__init__(lacks, skipped)
        self.skipped = skipped

    def __str__(self):
        return self.args[0]


class Unsure(Exception):
    """There is an answer, and this way of looking for it can't be trusted here. The text says why. No number is better than a wrong one."""


def fact(stage, title, means, unit="", how="measured", beware="", of=("model",), takes="", better="", wrong=None, first=False, slow=False, tells=False, goes_by=()):
    """Puts a function on the list under its own name. It gets the open model and gives back a value, or a Known where there's more to say."""
    for what, given, there in ("stage", stage, STAGES), ("unit", unit, UNITS), ("how", how, HOW):
        if given not in there:
            raise ValueError(f"{title}: {what} {given!r} is none of these: {', '.join(filter(None, there))}")

    def listed(find):
        add(Fact(find.__name__, stage, title, means, unit, how, beware, of, takes, better, wrong, first, slow, tells, find, "", tuple(goes_by)))
        return find

    return listed


def not_yet(name, stage, title, means, yet, unit=""):
    """Something worth knowing that nothing here can tell so far."""
    add(Fact(name, stage, title, means, unit, "measured", "", ("model",), "", "", None, False, False, False, None, yet))


def add(one):
    if one.name in (*FACTS, *STAGES, *PHASES):
        raise ValueError(f"something else is called {one.name} already")
    if one.tells and any(other.tells and other.stage == one.stage for other in FACTS.values()):
        raise ValueError(f"another fact tells already whether {one.stage} was gone through")
    FACTS[one.name] = one
