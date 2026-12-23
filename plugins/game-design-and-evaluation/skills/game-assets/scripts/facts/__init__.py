"""What can be known about a model, or about any number of them side by side, at every stage from the first picture to the running game.

Every fact has a name, a stage and words that say what it means. Pick them by name, by stage, by phase, by a pattern such as "clips*", or take them all.

    python3 facts                                         their names, by stage
    python3 facts uv                                      what those of one stage mean
    python3 facts Fox.glb                                 what to look at first
    python3 facts Fox.glb --pick uv shape                 one stage, and all four of a phase
    python3 facts old.glb new.glb --pick all              everything, side by side

From Python, for a script of your own or a page that shows them:

    import facts
    facts.choose(["uv", "triangles"])                     their names
    found = facts.measure(["a.glb", "b.glb"], ["shape"])  starts Blender. One Found for each file
    found[0].known["triangles"].said                      "10,933", and .value, .note, .word and more: see Known
    facts.FACTS["triangles"].means                        "flat pieces its surface is made of", and more: see Fact

and inside Blender, for a scene.Subject that is open already:

    from facts.model import Model
    facts.known(Model(path, subject=subject), ["triangles"])

One more fact is one more function with its words over it: see fact.py. The stages are in stages.py and nowhere else. Plain Python can list them all. Measuring takes Blender.
"""
from difflib import get_close_matches
from fnmatch import fnmatchcase
import math
import time

from .fact import FACTS, HOW, Fact, Known, Nothing, Unsure  # noqa: F401
from .say import UNITS
from .stages import ALSO, PHASE, PHASES, STAGES, titled  # noqa: F401
from . import picture, measuring, shape, uv, surface, maps, movement, effects, light, showing, game, file, sound, delivery, likeness, making  # noqa: F401, each puts its own on the list
from .ask import Found, measure  # noqa: F401
from .compare import differ, side_by_side  # noqa: F401


def choose(asked=(), of=None):
    """The names of the facts that are asked for, in the order of the stages. asked: names, stages, phases, patterns with *, "slow" for those that take long, or "all", and with a
    - in front whatever to leave out again. Nothing means the first ones to look at. of: only those that can be asked of a "model" or of a "picture"."""
    order, taken = sorted(FACTS, key=lambda name: list(STAGES).index(FACTS[name].stage)), set()
    asked = list(asked)
    if all(word.startswith("-") for word in asked):
        taken = {name for name, fact in FACTS.items() if fact.first}
    for word in asked:
        out, plain = word.startswith("-"), word.lstrip("-").strip().lower().replace(" ", "_").replace("-", "_")
        plain = plain if plain in FACTS else ALSO.get(plain, plain)
        hits = order if plain == "all" else [name for name, fact in FACTS.items() if plain in (fact.stage, PHASE[fact.stage]) or fnmatchcase(name, plain) or fact.slow and plain == "slow"]
        if not hits and plain not in STAGES:
            near = get_close_matches(plain, [*FACTS, *STAGES, *PHASES], 5, 0.5)
            raise ValueError(f"no fact and no stage is called {word!r}. " + (f"Did you mean {', '.join(near)}? " if near else "") + f"The stages are {', '.join(STAGES)}")
        taken = taken - set(hits) if out else taken | set(hits)
    return [name for name in order if name in taken and (of is None or of in FACTS[name].of)]


def known(model, names, within=math.inf):
    """What these facts are for a model that is open. One that can't be worked out says so and leaves the others alone. within: after how many seconds to begin no other."""
    found, before = {}, model.until
    model.until = min(before, time.monotonic() + within)
    try:
        for name in names:
            began = time.monotonic()
            if began > model.until:
                found[name] = Known(said="?", note="not looked at, because those before it took all the time there was. Ask for it by itself", state="unknown")
                continue
            found[name] = _worked_out(FACTS[name], model)
            model.took[name] = time.monotonic() - began
    finally:
        model.until = before
    return found


def _worked_out(fact, model):
    if model.kind not in fact.of:
        return Known(said="–", note=f"only for a {' or a '.join(fact.of)}", state="none")
    if not fact.find:
        return Known(said="?", note=fact.yet, state="unknown")
    if fact.takes and not model.given.get(fact.takes):
        return Known(said="–", note=f"it takes {NEEDS[fact.takes]}", state="none")
    try:
        found = fact.find(model)
        found = found if isinstance(found, Known) else Known(found)
        value = plain(found.value)
        if isinstance(value, float) and not math.isfinite(value):
            raise ArithmeticError("the sum has no result")
        weight, word = model.graded(fact.name, value)
        return found._replace(value=value, said=found.said or UNITS[fact.unit](value, model.imperial), each=plain(found.each), load=found.load if weight is None else weight, word=word or found.word, wrong=bool(fact.wrong and fact.wrong(value)))
    except Nothing as lacks:
        return Known(said="–", note=str(lacks), state="none", skipped=str(lacks) if lacks.skipped else "")
    except Unsure as why:
        return Known(said="?", note=str(why), state="unknown")
    except MemoryError:
        return Known(said="?", note="it takes more memory than the half of this computer's that this may use", state="unknown")
    except Exception as error:  # whatever is odd about one model must not take the other facts along
        cannot = type(error).__name__ == "Problem"  # what these commands raise for somebody to read
        import own

        line = own.line_in(error)
        return Known(said="?", note=(str(error) if cannot else f"couldn't be worked out: {type(error).__name__} {error}")[:300] + f" ({line})" * bool(line), state="unknown")


def left_out(known):
    """The stages this model went without, and how one can tell, as {stage: why}. known: {name: Known}, of which only the facts that tell such things count."""
    return {FACTS[name].stage: one.skipped for name, one in known.items() if one.skipped}


NEEDS = {
    "against": "another model to hold it against",
    "design": "the picture it's made from",
    "measured": "what sight.py measured in that picture",
    "timed": "a list of how long each picture took while the game ran",
}


def plain(value):
    """The same with ordinary numbers in it, so that it can be written down."""
    if isinstance(value, dict):
        return {str(key): plain(one) for key, one in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(one) for one in value]
    return value.item() if hasattr(value, "item") else value
