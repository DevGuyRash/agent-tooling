"""Ways of comparing any number of models. Each is a part of a page like those in figures/, a file of its own that is found by lying here. Plain Python.

What somebody wants to know changes with how many there are, and with it the page they get unless they name its parts:

    two versions of one thing     what changed, and where
    up to six models              which one to take, or for versions, what each of them lost
    up to sixteen answers         the same, for one request: what they come to together doesn't matter, since nobody takes them all
    up to forty                   whether they belong together, and which to do something about
    more                          what there is, what's usual, and what stands out
    several things in the same versions   what became of each, and of all of them together

What was said of a model, such as who made it and what it was asked for, is on the page whatever their number.

Whatever it is, all of them are seen from the same places, in the same light and at sizes that say what they claim to, and what's the same for all is said once.
"""
import math
import re
import statistics

import revisions

FEW, MANY = 6, 40  # up to so many stand side by side with everything there is to see of them, and up to so many have a line each
TRIES = 16  # up to so many answers to one request get everything too
ALIKE = 0.035  # versions of one thing have outlines that lie no farther apart than this, as a share of how long it is. Copies with less detail come out below 0.003, and different
# answers to one request at 0.04 and more
NAMED = re.compile(r"\b(before|after|old|new|earlier|later|original|master|copy|game|lod ?\d*|v ?\d+|version ?\d*|draft|first|second|last|final|far|half|now|then)\b", re.IGNORECASE)
APART, SHAPED = 1.1, 0.045  # how many times as large as another a version is before the two are held against each other at the same size, and how far apart their outlines may lie then. A thing that was made
# again lies 0.02 to 0.04 from the first one, and one by itself 0.09 from a whole scene with it in the middle
WAYS = 90  # directions in which outlines are held against each other
RENAMED = 0.25  # where their names say that they're versions, they may have changed so much


def page(ask):
    """The parts of a page about several models, by their names."""
    solid = [model for model in ask.models if not model.flat]
    many = len(ask.models)
    if sets(solid):
        return "crowd", "moved", "pairs", *(["index"] if many > MANY else []), "numbers"
    if len(solid) == many <= FEW and versions(solid):
        return ("halves" if many == 2 else "cover"), "match", "changed", "scene", "layers", "moves", "numbers"
    if many <= FEW or tries(ask):
        return "cover", "match", "closest", "scene", "around", "layers", "size", "moves", "numbers"
    if many <= MANY:
        return "crowd", "match", "index", "size", "budget", "numbers"
    return "crowd", "match", "index", "spread", "size", "budget", "numbers"


def tries(ask):
    """Whether these are answers to one request, of which somebody wants to take one: all were asked for in the same words or after the same picture, or it's said who made each."""
    solid = [model for model in ask.models if not model.flat]
    asked = ask.words or len({model.picture for model in solid}) == 1 and solid[0].picture or all(model.by for model in solid)
    return 1 < len(solid) <= TRIES and bool(asked) and not sets(solid)


def left_out(ask):
    """What a page about a few models has and one about so many doesn't, as [(which parts, why)], for whoever wants to know what they're not seeing."""
    solid = [model for model in ask.models if not model.flat]
    if ask.parts != ["page"] or len(solid) <= FEW or tries(ask):
        return []
    gone = ["around", "layers"] + ["moves"] * any(model.clips for model in solid)
    return [(", ".join(gone[:-1]) + " and " + gone[-1], f"because there are {len(solid)} models. --parts {' '.join(gone)} shows them")]


def sets(models):
    """Several things in the same versions, as {a thing: {a version: the model}}, where all of their names say so: "Lantern / Before", "Lantern / After", "Chest / Before" and so on."""
    out = {}
    for model in models:
        thing, slash, version = (part.strip() for part in model.name.rpartition("/"))
        if not slash or not thing or not version or version in out.setdefault(thing, {}):
            return {}
        out[thing][version] = model
    return out if len(out) > 1 and len({version for some in out.values() for version in some}) < len(models) and any(len(some) > 1 for some in out.values()) else {}


def called(models):
    """What stands across a page of several things in the same versions: those versions, such as "Before & After". Nothing where it isn't such a page."""
    things = sets(models)
    each = list(dict.fromkeys(version for some in things.values() for version in some))
    if not each:
        return ""
    return ", ".join(each[:-1]) + " & " + each[-1] if sum(map(len, each)) < 44 else f"{len(things)} things in {len(each)} versions"


def versions(models):
    """Whether these are the same thing in several versions, so that they can be laid over each other. Their outlines tell, and their names can say so where much has changed. Before
    they're read nobody can know."""
    if len(models) < 2 or not all(model.told for model in models):
        return False
    if any(revisions.moment(model.file) for model in models) and len({revisions.today(model.file) for model in models}) == 1:  # one program at several moments
        return True
    named = all(NAMED.search(model.name) for model in models)
    return all(laid_over(models[0], model)[0] < (RENAMED if named else ALIKE) or named and grown(models[0], model) != 1 for model in models[1:])


def grown(first, other):
    """How many times as large another version has to be to be held against the first one. That's once, unless it came out in another size altogether and has the same shape for all that, as when a scale went
    wrong. Then nearly all of it lies elsewhere, and only at the same size can anybody see what changed."""
    long = [[max(along) - min(along) for along in ([x * a + y * b + z * c for a, b, c in model.outline] for x, y, z in around())] for model in (first, other)]
    times = statistics.median(one / max(two, 1e-12) for one, two in zip(*long))  # whatever was added sticks out in some directions only
    return times if max(times, 1 / max(times, 1e-12)) > APART and laid_over(first, other, times)[0] < SHAPED else 1.0


def laid_over(first, other, times=1.0):
    """How far apart the outlines of two models lie once one is laid over the other, as a share of how long they are, and how far the middle of the other one's floor lies from that
    of the first then, in metres. Versions mostly lie at the same place in their files. Where they don't, they're laid with the middles of their floors together. times: how many times as large the other
    one is made for that."""
    apart = tuple(b * times - a for a, b in zip(first.foot, other.foot))
    return min((gap(first, other, moved, times), moved) for moved in ((0.0, 0.0, 0.0), apart))


def gap(first, other, moved=(0.0, 0.0, 0.0), times=1.0):
    """How far apart two outlines lie, on average over many directions."""
    whole = 0.0
    for x, y, z in around():
        reach = [max(x * a + y * b + z * c for a, b, c in model.outline) for model in (first, other)]
        whole += abs(reach[0] - reach[1] * times - (x * moved[0] + y * moved[1] + z * moved[2]))
    return whole / WAYS / max(first.reach, other.reach * times)


def around():
    """Directions that lie equally far apart, all round."""
    for i in range(WAYS):
        up, turn = 1 - 2 * (i + 0.5) / WAYS, math.pi * (1 + 5**0.5) * (i + 0.5)
        flat = math.sqrt(1 - up * up)
        yield flat * math.cos(turn), flat * math.sin(turn), up


# What there is to know about each of more models than fit side by side, unless somebody asks for other numbers: the few that are read in no time and that tell models apart. All that
# the statistics put first take seconds each, and with two hundred models that's an hour.
NUMBERS = "size", "triangles", "draws", "memory", "materials", "bones", "clips", "file", "missing_files"
