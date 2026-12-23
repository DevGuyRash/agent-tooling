"""Set pieces: the few large or living things that carry a place. Each is built by its own file here, so nothing has to come with them.

    from worlds import pieces
    pieces.names()                                          every one there is
    pieces.about("whale")                                   what it is, how large, where it stands, what it can do and how much room it needs for that. Needs no Blender
    whale = pieces.build(place, "whale", at=(0, 20, 6), turn=1.2)      inside Blender, in a place that's being built
    whale.swim(5)                                           what about() lists under "does". Movements add up, and end where they began after one loop
    whale.root, whale.joints["head"], whale.parts["skin"]   to move or change yourself
    pieces.kinds(place, "old-trunk", 4)                     four of a kind that keeps still, each as one object, to make copies of

A piece keeps its name, its size and the spot it stands on whatever it looks like, so a better one can take its place. Its front is toward y minus, as with every model here.
"""
from .. import told


def names():
    """Every piece there is."""
    return told.names(__path__)


def about(name):
    """What a piece says about itself, read from its file without running it."""
    if name not in names():
        raise KeyError(f"no piece called {name}. There are: {', '.join(names())}")
    return told.about(__path__, name)


def build(place, name, at=(0, 0, 0), turn=0.0, size=1.0, group=None, detail=1.0, seed=0, **asked):
    """Puts a piece into a place that's being built. at, turn, size: where it stands, its turn round z or round all three axes, in radians, and how much larger it is than about()
    says. group: what it hangs on, if that isn't the place. detail: how fine it is, from 1 down to 0.1, where the place's own detail counts too. What is seen from afar can do with
    less, and is built sooner. seed: another number, another one of its kind. asked: what this one piece can be asked for besides, which about() lists under "asks"."""
    import importlib

    about(name)
    root = place.group(name, group=group, at=at, turn=turn if hasattr(turn, "__len__") else (0, 0, turn), size=size)
    return importlib.import_module(f".{name.replace('-', '_')}", __name__).build(place, name, root, max(detail * place.detail, 0.1), seed, **asked)


def kinds(place, name, many, detail=1.0, **asked):
    """So many that aren't alike of a piece that keeps still, each as one object that stands at 0, 0, 0. They're for making copies of, as
    floor.strew(place, floor.kinds(place, pieces.kinds(place, "old-trunk", 4)), spots)."""
    if about(name)["does"]:
        raise ValueError(f"{name} moves, so its copies would come apart. Build each with pieces.build()")
    return [build(place, name, detail=detail, seed=seed, **asked).parts["skin"] for seed in range(many)]
