"""Backgrounds: named places that a model can stand in, each with its own light, weather and movement, and a few things hidden in it.

    import worlds
    worlds.names()                                        every one there is, and worlds.names(endings=False) those that look different from each other
    worlds.find("wet metal at night")                     the best for what somebody wants to see, with what each is good for
    place = worlds.build("sand-sea", low, high, [camera]) inside Blender: puts it round the model that stands between those two corners, for that camera to see

A model stands on the floor at the middle of the scene, at its true size in metres, with its front toward Blender's front view. Everything about a place
is told by its own file in places/, which can be read without Blender. Nothing here needs a picture, a download or any other file. Some places are richer with
scanned plants and grounds out of an extra pack (pack.py), and lacking() says what of it isn't there.
"""
import re

from . import pack, places
from . import told as files


def names(endings=True):
    """Every background there is. One that comes in another light too has a name for that as well, as sand-sea-by-night, and so has one that can be asked to end in a certain way.
    endings: whether those are wanted as well, whose best picture is the same as without."""
    found = []
    for name in files.names(places.__path__):
        found += [name, *(f"{name}-{other}" for other, told in files.about(places.__path__, name).get("also", {}).items() if endings or not told.get("ending"))]
    return found


def about(name):
    """What a background says about itself. It's read from its file without running it, so this works outside Blender too."""
    file, other = _found(name)
    told = files.about(places.__path__, file)
    return {**told, **told.get("also", {}).get(other, {})}


def file(name):
    """The file that a background is written in."""
    return files.file(places.__path__, _found(name)[0])


def _found(name):
    """The place that a name means, and which of its other lights, if that isn't its own."""
    for file in files.names(places.__path__):
        if name == file or name.startswith(file + "-") and name[len(file) + 1 :] in files.about(places.__path__, file).get("also", {}):
            return file, name[len(file) + 1 :]
    raise KeyError(f"no background called {name}. There are: {', '.join(names())}")


def lacking(name):
    """What a background would be richer with, out of an extra pack, that isn't on this machine."""
    return pack.missing(about(name).get("pack", ()))


def find(wanted, most=5):
    """The backgrounds that suit what somebody wants to see, the best first, as (name, the words that matched)."""
    words = [stem(word) for word in re.findall(r"[a-z]+", wanted.lower()) if word not in COMMON]
    scored = []
    for name in names():
        told = about(name)
        strong = {stem(word) for word in re.findall(r"[a-z]+", " ".join([name, told["title"], *told["words"]]).lower())}
        weak = {stem(word) for word in re.findall(r"[a-z]+", " ".join([told["says"], told["light"], *told["shows"]]).lower())}
        hits = [word for word in words if word in strong | weak]
        scored.append((-sum(3 if word in strong else 1 for word in hits), name, hits))
    return [(name, hits) for score, name, hits in sorted(scored)[:most] if score]


COMMON = set("a an the in on at of for with and or to my me i it its is are be how does do what looks look see test show want some something model background place under".split())


def stem(word):
    """A word without its ending, so that 'reflections' finds 'reflecting'."""
    return re.sub(r"(ing|ions?|ed|es|s|y|e)$", "", word) if len(word) > 4 else word


def build(name, low, high, views=(), models=(), seen_from=None, loop=None, fps=24, hidden=True, detail=1.0, seed=0, held=(), others=()):
    """Puts a background round what stands between two corners, in the scene that's open in Blender. Gives back the Place, which says what it did.

    low, high: one box round everything that will stand there, whether at once or one after the other. Versions of one model only get the same place if they're given the same box.
    views: every view it will be seen through, the most important first. Each is a camera in Blender, or anything that has `at` and `lens`, or a position with a lens after it.
    The place turns its best side to the first, stays out of the way of all of them and lights the model for them. Without any it's built for one of its own, best_view(), from
    `seen_from`: so many degrees round from the model's front toward its left.
    models: where several stand there at once, (low, high, touches) for each, so that what's at their feet suits each of them. touches: the spots (x, y) where it touches the floor,
    close enough together to show its footprints. Left out, they're found from what stands in the scene.
    loop, fps: how many seconds the film takes and how many pictures a second it has. Everything that moves is back where it began after exactly that long, which is as long
    as what happens in the place needs unless you say.
    hidden: whether the things this place hides are there, all, none or only those named. place.secrets() says what and where they are.
    detail: how much of the small stuff there is, as leaves, grass and rain, from 1 down to 0.1 for a machine with little memory. about() says what a place costs.
    seed: what's left to chance goes by it.
    held: what all of the model hangs on, one object or several, standing as it will be drawn. A place that carries the model takes hold of it there, and no other place touches it.
    others: more models, for a place that does something with them, each as (its name, what all of it hangs on, its two corners), as scene.beside() gives them. They have to stay until the place leaves."""
    import importlib

    from .place import Place

    (file, other), told = _found(name), about(name)
    place = Place(name, told, low, high, other, views, models, seen_from, loop or told["seconds"], fps, hidden, detail, seed, held, others if told.get("others") else ())
    try:
        importlib.import_module(f".{file.replace('-', '_')}", places.__name__).build(place)
    except BaseException:
        place.leave()  # nobody else knows of what it has made so far
        raise
    place.done()
    return place


def best_view(name, low, high, shape=16 / 9, **asked):
    """The view that shows a background at its best with a model of that box in it, to be given to build() with any others. asked: round, up, lens or fill, where they should differ."""
    from .view import best

    return best(about(name), low, high, shape, **asked)
