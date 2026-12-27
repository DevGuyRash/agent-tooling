"""What every number that's told of a model has to fulfil: see facts/fact.py, which says it to whoever adds one. Plain Python, but for what it has Blender find out."""
import re
import sys

from facts import FACTS

from . import systems

LARGER = {"metres": 2, "square metres": 4, "cubic metres": 8, "metres a second": 2, "dots a metre": 0.5, "metres wide, deep and tall": 2}  # times as much of it for a model twice as large
FILES = {"toy": "a toy with a bit of everything", "ball": "a ball without a layout or a material", "rug": "a flat rug", "nothing": "an empty file"}


def number(name, works):
    """Everything about one of them, the quick things first, each as (what holds, what's against it)."""
    one = FACTS[name]
    yield "it says what it is", said(one)
    if one.find:
        yield "it works on every system", list(systems.alone(sys.modules[one.find.__module__].__file__))
    if tried(one):
        yield from worked_out(one, works.call("checks._counted:counted", (), dict(names=[name]))[name])


def tried(one):
    """Whether it can be worked out for a model by itself, and doesn't need anything besides."""
    return bool(one.find and "model" in one.of and not one.takes)


def said(one):
    out = [f"{what} is empty" for what in ("title", "means") if not getattr(one, what).strip()]
    out += ["title is a name and no sentence, so it's shorter than that"] * (len(one.title) > 40)
    out += ["means goes on after the number and a dot, so it begins small and has no full stop"] * bool(re.match("[A-Z][a-z]", one.means) or one.means.endswith("."))
    return out + [f"goes_by: there's no {what!r}, only place and size" for what in one.goes_by if what not in ("place", "size")]


def worked_out(one, seen):
    """The rest, by what came of it, as checks._counted has it: {a model: [its value, its state, what it says with it, what's different in the scene afterwards]}."""
    yield "it leaves the model as it was", list(dict.fromkeys(f"{FILES[model]}: {one}. Whatever comes after it, the picture too, gets the model like that" for model in FILES for one in seen[model][3]))[:4]
    out = [f"{says}: {note or 'it has none and says nothing of why'}" for model, says in FILES.items() for value, state, note, _ in [seen[model]]
           if "couldn't be worked out" in note or (value is None if state == "known" else not note)]
    yield "it comes out for a model with everything and for one with next to nothing, or says what they lack", out
    value, state, *_ = seen["toy"]
    if out or state != "known":
        return
    much = LARGER.get(one.unit, 1)
    yield "it's the same the second time", differs(one, value, seen["again"][0], 1, "the second time")
    if "place" not in one.goes_by:
        yield "it's the same wherever the model stands", differs(one, value, seen["elsewhere"][0], 1, "3 m away and turned round. If that's what it's about, say goes_by=(\"place\",)")
    if "size" not in one.goes_by:
        yield "it grows with the model as its unit has it", differs(one, value, seen["large"][0], much, "for the same model twice as large. If it holds the model against something of a size of its own, say goes_by=(\"size\",)")


def differs(one, value, other, much, says):
    """What's wrong where a number comes out otherwise than it should. much: how many times as large it has to be."""
    if isinstance(value, list) and isinstance(other, list) and len(value) != len(other):
        return [f"it's a list of {len(value)}, and of {len(other)} {says}"]
    for a, b in zip(value, other) if isinstance(value, list) and isinstance(other, list) else [(value, other)]:
        if isinstance(a, (int, float)) and not (isinstance(b, (int, float)) and abs(b - a * much) <= max(0.02 * abs(a * much), 0.005 if one.unit == "share" else 1e-6)):
            return [f"it's {a:g} {one.unit}, and {b if b is None else f'{b:g}'} where it should be {a * much:g}: {says}"]
    return []
