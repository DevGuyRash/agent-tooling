"""Every part a page can be made of. Each is a file of its own in this folder, and one more file is one more part, here or somewhere of your own from where --with brings it. Plain Python.

    from . import figure
    from .around import Fair
    from .kit import SIDES, Gap, Line, Place, Stack, heading

    @figure("corners", "From its corners", "all four corners on one floor, where a side hides less", stages=("modelling",))
    def corners(ask, models):  # gives back a box (see paper), for one model or for several
        row = lambda model: Fair(lambda some, most=430: Line([Place(model, *SIDES[side], words=side.capitalize()) for side in some], most=most), ("front left", "back left", "back right", "front right"))
        return Stack(heading("From its corners", "All at one scale."), Gap(26), *map(row, models))

That's a whole part: show.py fox.glb --parts corners shows it, and --list names it. The tests hold it to what every part has to fulfil, which is in checks/pages.py. How the ways of comparing many models are laid out goes in compare/ beside this folder, which
is found the same way.

models are the ones the part is to show, each an asking.Model that was read before anything is laid out:
    file, name, credit (who made it and how long it took), words, picture (the one it was to match, or "") and picture_size
    size (metres across, deep and tall), reach (from corner to corner), tall (its height as people say it), outline, outline_of(clip)
    clips, each {name, seconds, closes, along, moves, most}: whether it ends as it began, how much of its way is done at each of its moments, how far it goes, and when it's
    farthest from standing still
    numbers, each {name, title, means, said, note, load, word, value, state}
    told, everything that was read of it: triangles, bones, colours and more
    earlier, how it looked before: {a stage of making it: another Model}, for what somebody handed over with --earlier
ask is the page that was asked for, an asking.Page: title, words, sides, clips, skins, columns, rows(how many) and target. view is from where the large pictures are taken, as degrees
round and up: the side that says most about the first model, unless somebody asked for another, or None where there's nothing to go by. While a part is laid out, ask.paper is the page itself, for what has to be measured first.

A part never opens a file and never waits for a picture. kit.stand() and kit.Line put a model on the page's floor from any side, in any skin of photo.coats and at any moment of a
movement, and have its picture taken at just the size it's shown. Whatever else a part draws, it draws with the page: see paper. It gets as wide as the page has room for, which is
1408 units on a wide page and 668 on a phone's, and has to look right at both, with one model and with forty.

What a part can have besides, in @figure(...):
    needs(ask, models)   why it has nothing to show for these models, or "" where it has. A part that somebody asked for by name and that can't be shown says so. One that a
                         ready-made page brings is left out, and the page says which and why. asking.PAGES holds those pages
    reads                what has to be read of each model for it, as names of functions such as "photo.stages:pieces". Each gets the opened model, a photo.reading.Opened, while it's
                         being read anyway, and gives back plain values. They're in model.told["pieces"], and are kept with the rest of what was read
    first(ask, models, works, prints)   is called once every model has been read and before anything is laid out, for what has to be found out by looking at several at once. It can
                         have a function run inside Blender with works.call, and leaves what it learns on ask
    live(ask, models)    gives a browser something to answer with, as a Live: a script that lies beside the part, and what that has to know. Whatever the part drew is marked data-part
                         with its name in there
    stages               the stages of making a model that it has something to show for, or whole phases of them: see facts.PHASES. A page of those stages brings it, and while one of
                         them is drawn ask.stage is its name. The page writes the heading then, and the numbers of that stage, so heading() comes out small
    edge                 whether it reaches the edges of the page
    alone                whether it's a page by itself, which no page of stages brings
    look                 the name of a look, for a part that this look draws its own way in place of the one that everybody else sees
    settings             what somebody may want otherwise about it, as {a name: (what it is unless told, what that does)}. show.py --set moves.many=12 changes one, --list moves tells
                         them all, and the part finds them as ask.of("moves").many. The kind of the usual value settles what's taken: a number, a text, or True and False

    numbers              the names of the numbers it shows, as facts has them. A part that doesn't say gets all that were asked for, and those take a while to work out
    flat                 whether it can show models that are only pictures as well

A picture that isn't a photograph of a model is an Art, out of photo, wherever a page takes a Shot: a function of your own draws it inside Blender. So a model can be shown any way there is, as a print in two
inks or a mosaic. Art("figures.corners:printed", model.file, dict(ink="#c0392b")) has printed(opened, path, dots, quality, engine, ink) write such a picture to that path, so many dots wide and tall.
photo.taking.Set(opened, quality, engine).take(Shot(model.file, around, up, frame, skin="clay"), dots, path) photographs the model first, for whatever is made out of that.

A module in here that only Blender can open has a name that begins with an underscore.
"""
import importlib
import pkgutil
from typing import Callable, NamedTuple

import joined
import looks

ALL = "all"
FIGURES = {}  # {the name of a part: {a look, or "" for every other one: the Figure}}
READS = {}  # {the name of a function that reads something of a model: all of its name}


class Live(NamedTuple):
    """What a browser gets with a part. It finds it as JSON in script[data-part=name]: told as it is, pictures by the ids they have in the page, and places, which is where the part lies on
    each layout of the page as [x, y, wide, tall]."""

    files: tuple  # the .js and .css files that make it answer, by their paths
    told: object = None
    pictures: dict = {}  # pictures that it needs besides those on the page, as {a name: (what it shows, (dots across, dots down))}


class Figure(NamedTuple):
    name: str
    title: str
    says: str  # one line for the list of parts
    stages: tuple
    needs: "Callable | None"
    draw: Callable
    first: "Callable | None" = None
    live: "Callable | None" = None
    reads: tuple = ()
    edge: bool = False
    alone: bool = False
    look: str = ""
    settings: dict = {}
    numbers: tuple = (ALL,)
    flat: bool = False


def figure(name, title, says, stages=(), needs=None, first=None, live=None, reads=(), edge=False, alone=False, look="", settings=None, numbers=(ALL,), flat=False):
    def listed(draw):
        if look in FIGURES.setdefault(name, {}):
            raise ValueError(f"two parts are called {name}" + (f" in the look {look}" if look else ""))
        for by in reads:  # what they give is kept under the last part of their names
            if READS.setdefault(by.partition(":")[2], by) != by:
                raise ValueError(f"{by} and {READS[by.partition(':')[2]]} have to have different names")
        FIGURES[name][look] = Figure(name, title, says, tuple(joined.stages_of(stages)), needs, draw, first, live, tuple(reads), edge, alone, look, settings or {}, tuple(numbers), flat)
        return draw

    return listed


def every(look=""):
    """All of them by name, each the way that look draws it, or else the way everybody sees it. They're found by lying in this folder, in compare/, which is where the ways of comparing
    many models are, or with a look."""
    for package in ("figures", "compare"):
        try:
            home = importlib.import_module(package)
        except ModuleNotFoundError as error:
            if error.name != package:
                raise
            continue
        for found in sorted(pkgutil.iter_modules(home.__path__), key=lambda found: found.name):
            if not found.name.startswith("_"):
                importlib.import_module(f"{package}.{found.name}")
    looks.known()
    return {name: drawn.get(look) or drawn[""] for name, drawn in FIGURES.items() if look in drawn or "" in drawn}
