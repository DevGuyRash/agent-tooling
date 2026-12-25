"""Where a page meets the libraries that know nothing of it: facts, and worlds, which can be missing. Plain Python, but for what says that it runs inside Blender. photo/ meets the rigs."""
import importlib

import facts
from typed import hint

LONG = 90  # seconds after which no more numbers are begun for one model, so that a page doesn't wait for ever on a heavy one


def library(name):
    """One that may be missing, or nothing where it isn't here. What's wrong inside it is still said."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as error:
        if error.name != name:
            raise
        return None


def stages_of(asked):
    """The stages of making a model that some words stand for, in the order they come: their names, their phase, another word of the trade such as ao, or all."""
    found = set()
    for word in asked:
        plain = word.strip().lower().replace(" ", "_").replace("-", "_")
        plain = facts.ALSO.get(plain, plain)
        hits = [stage for stage in facts.STAGES if plain in (stage, facts.PHASE[stage], "all")]
        if not hits:
            raise ValueError(f"no stage is called {word!r}.{hint(plain, [*facts.STAGES, *facts.PHASES, *facts.ALSO])} There are " + ". ".join(f"{phase}: {', '.join(some)}" for phase, (_, some) in facts.PHASES.items()))
        found.update(hits)
    return [stage for stage in facts.STAGES if stage in found]


def named(stage):
    """What a stage is called where people read it."""
    return {"uv": "UV", "lods": "LODs"}.get(stage, stage.replace("_", " ").capitalize())


def measured(model, names, imperial=False, picture=""):
    """Inside Blender: these numbers of a model that is open, a photo.reading.Opened. Each is a dict of name, title, means, stage, said, note, value, whether it's wrong whatever the
    model is for, and state, which is known, none or unknown. How heavy they are is settled later, for a whole page at once: see asking.Page.judge(). picture: what it's made from."""
    asked = importlib.import_module("facts.model").Model(model.path, imperial=imperial, subject=model.subject, design=picture)
    known = facts.known(asked, sorted(names, key=lambda name: facts.FACTS[name].slow), LONG)  # the slow ones last, so that whatever there's no time for is one of them
    return [
        dict(name=name, title=facts.FACTS[name].title, means=facts.FACTS[name].means, stage=facts.FACTS[name].stage, wrong=one.wrong, said=one.said, note=one.note, value=one.value, state=one.state)
        for name, one in ((name, known[name]) for name in names)
    ]


def backgrounds(endings=True):
    """The places a model can stand in, as {name: what it says about itself}. endings: also those that only end another way than one that's there already."""
    worlds = library("worlds")
    return {name: worlds.about(name) for name in worlds.names(endings)} if worlds else {}
