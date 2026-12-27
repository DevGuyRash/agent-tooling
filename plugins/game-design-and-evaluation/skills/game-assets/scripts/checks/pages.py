"""What every part of a page has to fulfil, and every look. Pages are laid out for models that nobody made, which takes hundredths of a second each. Plain Python."""
from pathlib import Path
import re
import sys

import asking
from figures import FIGURES, every
import joined
import laying
import looks
from looks import colour
import own
from paper import type as letters
from photo.work import Trouble
import singles

from . import invented, laid, systems

AMOUNTS = 2, 3, 7, 12, 40
SHORT = 12  # models up to which a page is laid out in every look. More take long
ASKED = dict(light="hero", words="Make me something that nobody has ever seen, and make it quickly")  # what somebody may ask for besides, and what some parts only show then


def drawn():
    """The looks that draw parts of a page their own way."""
    return [name for name, told in looks.known().items() if "parts" in told]


def crowds():
    """The models for one page after another, each with what they are: one of every awkward shape by itself, then so many different ones, and one thing in versions of itself."""
    for k, (says, size) in enumerate(invented.AWKWARD.items()):
        yield says, [invented.model(k, size=size)]
    for many in AMOUNTS:
        yield f"{many} models", [invented.model(i) for i in range(many)]
    yield "a picture to match", [invented.model(4, picture="/nowhere/drawing.png")]
    yield "two versions", [invented.model(3, name=f"Lantern / {name}", triangles=triangles) for name, triangles in (("Before", 9000), ("After the second try", 4000))]
    yield "four things in two versions", [invented.model(i, name=f"{invented.NAMES[i]} / {name}") for i in (0, 1, 9, 10) for name in ("Before", "After")]


def lay(parts, models, look="auto", wide=1600, **asked):
    """One page, or a laying.Cannot that says why there's none."""
    near = dict(near=["Head", "gold*", "hand.L"]) if "near" in parts else {}
    ask, works = invented.page(models, parts, wide, look=look, **{**ASKED, **near, **asked}), invented.Works(models)
    ask.inspected = [dict(number=12 * k + 1, at=k / 2, name="its face", why="that's where anybody looks first", pictures=[f"/nowhere/{i}.png" for i in range(len(models))]) for k in range(5)]
    for part, some in laying.every_part(ask):
        if part.first:
            part.first(ask, some, works, dict.fromkeys(works.models, ""))
    ask.window = dict(asking.WINDOWS)[wide]
    return laying.lay(ask)


def apart(models, page):
    """What's wrong with the pictures of a page where each of them becomes a file of its own, one text for each fault."""
    some, names = singles.found(models, page), set()
    if not some and any(map(singles.taken, page.marks)):
        yield "none of its pictures can be a file of its own"
    for one in some:
        if not one.name or one.name in names:
            yield f"two of its pictures would be called {one.name!r}" if one.name else "one of its pictures has no name"
        names.add(one.name)
        shown = [mark.box() for mark in one.marks if singles.taken(mark)]
        if not shown or not one.wide > 0 < one.tall or any(box[2] <= 0 or box[3] <= 0 or box[0] >= one.wide or box[1] >= one.tall for box in shown):
            yield f"the picture {one.name} by itself doesn't show what it shows on the page"
        if any(mark.kind == "words" for mark in one.marks):
            yield f"the picture {one.name} by itself has words on it"


def over(parts, look, **asked):
    """Lays the same out for all of those, on a wide page and on a phone's. Gives each page with what it's of and what's wrong with it, or nothing where it says why there's none."""
    for says, models in crowds():
        if len(models) > SHORT and look != "auto":
            continue
        for wide, _ in asking.WINDOWS:
            of = f"with {says}, {wide} wide" + (f", in {look}" if look != "auto" else "")
            try:
                page = lay(parts, models, look, wide, **asked)
                yield of, page, [*laid.wrong(page, len(models)), *apart(models, page)]
            except (Trouble, laying.Cannot) as why:
                yield of, None, [] if str(why).strip() else ["it can't be shown and doesn't say why"]
            except Exception as error:
                where = error.__traceback__
                while where.tb_next:
                    where = where.tb_next
                yield of, None, [f"{type(error).__name__}: {error} ({where.tb_frame.f_code.co_filename.replace(chr(92), '/').rpartition('/')[2]}, line {where.tb_lineno})"]


def part(name, works):
    """Everything about one part, the quick things first, each as (what holds, what's against it)."""
    one = next(figures[name] for figures in map(every, ["", *drawn()]) if name in figures)
    yield "it says what it is", said(one)
    yield "it works on every system", list(systems.alone(sys.modules[one.draw.__module__].__file__))
    seen, against = 0, []
    for wears in ["auto", *drawn()]:
        if name in every(wears):
            for of, page, wrong in over([name], wears):
                seen += page is not None
                against += [f"{of}: {fault}" for fault in wrong]
    yield "it comes out with any model and any number of them, on a wide page and on a phone's, in every look", some(against)
    yield "there's something to see for at least one of them", [] if seen else ["it says for every model there is that it has nothing to show"]
    yield "each of its settings changes something", list(idle(one))
    first, again = (list(prints(name)) for _ in range(2))
    yield "it's the same each time", [] if first == again else ["the same models gave another page the second time"]
    if own.theirs(sys.modules[one.draw.__module__].__file__):
        yield "it comes out when it's drawn", drawn_once([name], one.look or "auto", works)


def said(one):
    out = [] if one.says.strip() else ["@figure doesn't say what it shows"]
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", one.name):
        out.append(f"{one.name!r} is asked for by name, so it has to be one word in small letters")
    if len(one.says) > 180 or one.says[:1].isupper() or one.says.endswith("."):
        out.append("what it says of itself stands in a list, so it's one line that begins small and has no full stop")
    return out + [f"stages: there's none called {stage}" for stage in one.stages if stage not in joined.library("facts").STAGES]


def prints(name, **asked):
    """What a few of its pages hold, as text, with what somebody may ask for besides and without."""
    for many in 1, 2, 6:
        for look in ["night", *drawn()]:
            for more in ({}, dict.fromkeys(ASKED, "")) if name in every(look) else ():
                try:
                    yield str([vars(mark) for mark in lay([name], [invented.model(i) for i in range(many)], look, **more, **asked).marks])
                except (Trouble, laying.Cannot):
                    yield ""


def idle(one):
    """The settings that make no difference, whatever they're set to."""
    usual = list(prints(one.name))
    for name, (value, _) in one.settings.items():
        others = [not value] if isinstance(value, bool) else [1, 0, value + 1, value * 2.5, value * 0.4] if isinstance(value, (int, float)) else []  # what words it takes only it knows
        if others and all(list(prints(one.name, settings={(one.name, name): type(value)(other)})) == usual for other in others):
            yield f"--set {one.name}.{name} changes nothing"


def look(name, works):
    """Everything about one look."""
    told, wears = looks.known()[name], looks.named(name)
    yield "it says what it is", [f"LOOK has no {key}" for key in ("ground", "type") if not looks.is_colour(str(told.get(key, "")))] + ["LOOK says nothing for the list"] * ("parts" in told and not told.get("says"))
    files = [file for home in looks.__path__ for file in Path(home).rglob("*.py") if file.relative_to(home).parts[0].removesuffix(".py").replace("_", "-") == name]
    yield "it works on every system", [f"{file.name}, {one}" for file in files for one in systems.alone(file)]
    yield "everything can be read on it", [f"{what} stands out {contrast:.1f} times from {where}, and it takes {least}" for where, one in (("the page", wears), ("the sheet with the numbers", wears.on("numbers")))
                                           for what, least in (("ink", 4.5), ("soft", 4.5), ("type", 3.0)) if (contrast := colour.contrast(one.colours[what], one.colours["ground"])) < least]
    yield "its letters are there", [f"there's no face called {style.face}" for style in wears.styles.values() if not (letters.FACES / f"{style.face}.ttf").is_file()]
    if "parts" in told:
        yield "its parts are there", [f"there's no part called {one}" for one in told["parts"] if one not in every(name)] \
            + [f"covers: {one} isn't drawn by {name}" for one in told.get("covers", {}).values() if every(name)[one].look != name] + ["its page has to begin with the cover"] * (told["parts"][0] != "cover")
    against = [f"{of}: {fault}" for of, page, wrong in over(["page"], name) for fault in wrong]
    yield "a page comes out with any model and any number of them, on a wide page and on a phone's", some(against)
    if any(map(own.theirs, files)):
        mine = [part for part, drawn in FIGURES.items() if name in drawn and own.theirs(sys.modules[drawn[name].draw.__module__].__file__)]
        yield "it comes out when it's drawn", [f"{part}: {fault}" for part in mine or ["cover"] for fault in drawn_once([part], name, works)]


def drawn_once(parts, look, works):
    """What goes wrong when a page of these is made for real, small and roughly, of a toy with a bit of everything. Whatever of it is drawn by a function inside Blender only shows its faults there."""
    import making  # which comes to use all of this

    toy, options = works.scratch / "Toy.blend", {**asking.USUAL, "parts": parts, "look": look, "tall": 0}
    works.call("checks._counted:made", (), dict(path=str(toy)))
    try:
        ask = asking.asked([dict(file=str(toy))], options)
        ask.names = laying.counted(ask)
        page = making.Making(ask, works, options, lambda *_, **__: "", lambda text: None)
        page.meet()
        page.picture(page.page(), 320, works.scratch / f"once-{parts[0]}-{look}.png")
    except laying.Cannot:  # it has nothing to show of a toy, and says so
        return []
    except (Trouble, OSError, ValueError, KeyError, TypeError, AttributeError) as why:
        return [str(why) if isinstance(why, Trouble) else f"{type(why).__name__}: {why}"]
    return []


def some(against, most=12):
    return against[:most] + [f"and {len(against) - most} more"] * (len(against) > most)
