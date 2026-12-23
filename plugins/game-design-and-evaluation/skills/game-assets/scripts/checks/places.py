"""What every background has to fulfil: see worlds/places/__init__.py, which says it to whoever makes one. Plain Python, but for what it has Blender find out."""
from concurrent.futures import ThreadPoolExecutor

import packs
import worlds

from . import systems

AWKWARD = {  # what a model can be like, as (metres wide, deep, tall), and how much of the small stuff is put round it
    "a thing in one hand": ((0.05, 0.03, 0.08), 1.0), "a person": ((0.6, 0.4, 1.8), 1.0), "a train": ((4.0, 26.0, 5.0), 0.3), "a plate": ((1.0, 1.0, 0.02), 0.3), "a pole": ((0.05, 0.05, 3.0), 0.3),
}
SAYS = dict(title=str, says=str, light=str, shows=list, words=list, sizes=tuple, view=dict, seconds=(int, float), costs=dict, hides=dict)
VIEW, COSTS = {"round", "up", "lens", "fill"}, {"memory", "build", "picture"}


def place(name, works):
    """Everything about one of them, the quick things first, each as (what holds, what's against it)."""
    yield "it says what it is", said(name)
    yield "it works on every system", list(systems.alone(worlds.file(name)))
    told = worlds.about(name)
    if "ending" in told:  # it's the same as the place itself until near its end
        return
    with ThreadPoolExecutor(works.at_once) as pool:
        call = lambda by, **kept: pool.submit(works.call, f"checks._standing:{by}", (), dict(kept, name=name))
        rounds = {what: call("stood", size=size, detail=detail) for what, (size, detail) in AWKWARD.items()}
        chances, row = call("chances"), None if told.get("carries") else call("row")
        for what, one in rounds.items():
            yield f"round {what} it's seen, lit, moves, ends where it began and goes away again", list(against(name, told, one.result()))
        chances = chances.result()
        yield "the same seed gives the same place, and one that breaks off leaves nothing behind", [*["the same seed gave two different places"] * (not chances["same"]), *chances["left"]]
        if others := chances["others"]:
            yield "other models make a difference, and stay as they are", [*["nothing is different with them there, although ABOUT says so"] * others["ignored"],
                                                                         *["it has changed them. place.copy_of() gives one that may be changed"] * (not others["kept"])]
        if row:
            yield "a thing in one hand and a person both stand on its ground", [f"the ground lies {high:.0%} of its size above the feet of one of them" for high in row.result() if high > 0.06]


def said(name):
    """What's missing or can't be in what it says about itself."""
    told, out = worlds.about(name), []
    for key, kind in SAYS.items():
        if not isinstance(told.get(key), kind) or not told[key] and key != "hides":
            out.append(f"ABOUT says nothing under {key!r} that could be used: {told.get(key)!r}")
    if out:
        return out
    small, large = told["sizes"]
    if not 0 < small <= large:
        out.append(f"sizes: {told['sizes']} isn't from something small to something large")
    if not 12 <= told["seconds"] <= 30:
        out.append(f"seconds: a loop takes from 12 to 30, and not {told['seconds']}")
    out += [f"{what}: {key!r} is missing" for what, keys in (("view", VIEW), ("costs", COSTS)) for key in sorted(keys - set(told[what]))]
    known = {thing for one in packs.known().values() for thing in one.get("things", {})}
    return out + [f"pack: no pack has {thing}" for thing in told.get("pack", ()) if thing not in known]


def against(name, told, one):
    """What was wrong with one build of it, as checks._standing:stood tells it."""
    if abs(one["seen from"] - 90) > 0.5:
        yield f"asked for the model's left side, it shows it from {one['seen from']:.0f} degrees round"
    for eye, (share, met) in one["seen"].items():
        if share <= 0.85:
            yield f"seen from {eye}, only {share:.0%} of the model shows. In front of it: {', '.join(met) or 'nothing'}"
    for engine, bright in one["light"].items():
        if not 0.1 < bright < 0.9:
            yield f"a grey ball in the model's place is {bright:.2f} bright in {engine}, where 0 is black and 1 is white"
    yield from (f"the best view cuts the model off: {how} of the picture" for how in one["cut off"])
    if one.get("floor", 0) >= 0.03:
        yield f"the ground is {one['floor']:.1%} of the model's size away from its feet"
    if abs(one["loop"] - 182 / 25) > 1e-6:  # 7.3 seconds, to the nearest whole picture
        yield f"asked for a loop of 7.3 s, it makes one of {one['loop']:g}"
    if not 0 <= one["best"] < one["loop"]:
        yield f"place.best, {one['best']:g}, isn't a second of its loop"
    if one["jump"] >= 2e-3:
        yield f"at the end of the loop something is {one['jump']:.3g} of the model's size away from where it began"
    if one["moves"] <= 1e-2:
        yield "nothing in it moves"
    for name_, there, wanted in ("hidden", set(one["hidden"]), set(told["hides"])), ("out of the pack", set(one["took"]), set(told.get("pack", ())) - set(worlds.lacking(name))):
        yield from (f"{thing} is wanted, {name_}, and isn't there" for thing in sorted(wanted - there))
        yield from (f"{thing} is there, {name_}, and ABOUT doesn't say so" for thing in sorted(there - wanted))
    yield from (f"{thing} is there although nothing hidden was wanted" for thing in one["bare"])
    yield from (f"{thing} doesn't say that it's part of the stage. Make it with place.thing() or place.stand()" for thing in one["unmarked"][:5])
    yield from (f"{thing} stays behind when the place is taken away. Everything it makes has to go through place.keep()" for thing in one["left behind"][:5])
    if not one["put back"]:
        yield "the scene isn't as it was once the place is gone"
