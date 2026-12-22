"""What a fact is, and how one more is added: write a function in the module of its stage and put @fact over it, with its words. That is the only place it's written down."""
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


def fact(stage, title, means, unit="", how="measured", beware="", of=("model",), takes="", better="", wrong=None, first=False, slow=False, tells=False):
    """Puts a function on the list under its own name. It gets the open model and gives back a value, or a Known where there's more to say."""
    if stage not in STAGES or unit not in UNITS or how not in HOW:
        raise ValueError(f"{title}: no such stage, unit or way of knowing")

    def listed(find):
        add(Fact(find.__name__, stage, title, means, unit, how, beware, of, takes, better, wrong, first, slow, tells, find, ""))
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
