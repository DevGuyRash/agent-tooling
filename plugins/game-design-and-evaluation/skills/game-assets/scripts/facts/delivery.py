"""Whether it's right, and whether somebody else could go on with it: what is wrong whatever it's for, which stages were left out, who may use it and where its sources are."""
from collections import Counter
import re

from record import stem

from .fact import FACTS, Known, Nothing, fact, not_yet
from .say import listing, share

SOURCES = {".blend", ".ma", ".mb", ".max", ".c4d", ".lwo", ".ztl", ".zpr", ".hip", ".spp", ".3dm", ".step", ".fcstd", ".usda", ".vox", ".kra", ".psd"}  # what people go on working in


# ---- testing
@fact("testing", "Opens", "whether Blender opens it without a complaint", "", "measured", wrong=lambda opens: not opens, first=True, beware="Engines read files their own way, and some are stricter")
def opens(m):
    try:
        m.subject
    except Exception as why:
        return Known(False, "no", str(why)[:200])
    return Known(True, "yes")


def _answers(m, which):
    """What is known of each fact on the list that which() picks, but for those that ask this themselves."""
    from . import known

    return known(m, [name for name, one in FACTS.items() if one.find and name not in ("faults", "stages_left_out") and which(one) and (not one.takes or m.given.get(one.takes))])


@fact("testing", "Faults", "things about it that are wrong whatever it's for", "count", "counted", better="less", wrong=bool, first=True, beware="Whether it's any good is another matter")
def faults(m):
    found = {name: one for name, one in _answers(m, lambda one: one.wrong).items() if one.wrong}
    return Known(len(found), note=listing([f"{FACTS[name].title.lower()} {one.said}" for name, one in found.items()], 5), each={name: one.said for name, one in found.items()})


@fact("testing", "Stages left out", "stages of its making that left no trace in it", "count", "counted", first=True, beware="Many models do well without some of them. A stage that leaves no trace, such as testing it in a game, can't be told")
def stages_left_out(m):
    from . import left_out

    found = left_out(_answers(m, lambda one: one.tells))
    return Known(len(found), note=listing([stage.replace("_", " ") for stage in found], 12), each=found)


@fact("testing", "Held against its master", "how different its pictures are from those of the heavier model it was made from, by the proof game.py leaves beside it", "share", "read", better="less", tells=True)
def held_against_its_master(m):
    told = m.record
    if told.get("difference_percent") is None:
        raise Nothing("no proof beside it says that it was ever held against its original", skipped=True)
    faults_ = told.get("faults") or []
    worst = f"{share(told['worst_percent'] / 100)} in the worst place" if told.get("worst_percent") is not None else ""
    return Known(told["difference_percent"] / 100, note=". ".join(filter(None, (worst, listing([str(one) for one in faults_], 2)))))


not_yet("seen_in_a_game", "testing", "Seen in a game", "whether it was ever looked at in the engine it's for, under the light and at the size a player sees it",
        "a record of the making can say so, and nothing in the file can")


# ---- handing it over
@fact("handover", "Licence", "who made it and what it may be used for, by what the file or a note beside it says", "", "read", tells=True, first=True, beware="What a file says about itself may be out of date or wrong")
def licence(m):
    told = []
    if m.gltf:
        about = m.stored.told.get("asset", {})
        more = about.get("extras") if isinstance(about.get("extras"), dict) else {}
        told = [str(one) for one in (about.get("copyright"), more.get("author"), more.get("license"), more.get("licence")) if one]
        told = [one for i, one in enumerate(told) if not any(one in other for other in told[:i])]  # the first often says all of it in one line
    beside = sorted(file.name for file in m.path.parent.iterdir() if re.match(r"(licen[cs]e|copying|copyright|credits|attribution)", file.name, re.I) and file.is_file())
    if not told and not beside:
        raise Nothing("neither the file nor a note beside it says who made it or what it may be used for", skipped=True)
    return Known("; ".join(told) or "see beside it", note=f"{listing(beside, 3)} beside it" if beside else "")


@fact("handover", "Can be changed", "whether a file of its name that one can go on working in lies beside it, or it is one", "", "read", beware="Whether that is the latest version nobody can tell from here")
def can_be_changed(m):
    if m.native or m.path.suffix.lower() in SOURCES:
        return Known(True, "yes", "it is such a file itself")
    name = stem(m.path).lower()
    near = [file for place in (m.path.parent, m.path.parent.parent) for file in place.iterdir() if file.suffix.lower() in SOURCES and file.is_file() and file.stem.lower().startswith(name)]
    made_from = m.path.parent / str((m.record.get("made_from") or {}).get("model", ""))
    if made_from.suffix.lower() in SOURCES and made_from.is_file():
        near.insert(0, made_from)
    return Known(bool(near), "yes" if near else "no", listing([file.name for file in dict.fromkeys(near)], 3))


def _names(m):
    """Every name it gives something, by what that is."""
    if m.gltf:
        return {what: [str(one["name"]) for one in m.raw.all(key) if one.get("name")] for what, key in (("part", "nodes"), ("material", "materials"), ("movement", "animations"), ("picture", "images"))}
    from measure import called

    return dict(part=[part.name for part in m.parts], material=[called(material) for material in m.materials if material], movement=list(m.clips.entries), picture=[image.name for image in m.images])


@fact("handover", "Names nobody gave", "share of its parts and materials that still have the name a program made up, such as Cube.001", "share", "read",
      beware="A plane somebody called Plane counts too")
def names_nobody_gave(m):
    from measure import called

    made_up = re.compile(r"(cube|cuboid|sphere|icosphere|uv ?sphere|cylinder|cone|plane|circle|torus|grid|suzanne|mesh|object|material|text|curve|surface|node|empty|default|new|untitled|geometry|primitive)?([ ._-]*\d+)*", re.I)
    names = list(dict.fromkeys([part.name for part in m.parts] + [called(material) for material in m.materials if material]))
    found = [name for name in names if made_up.fullmatch(name)]
    return Known(len(found) / len(names), note=listing(found, 5))


@fact("handover", "Names tools trip over", "names with a slash, a colon, letters from outside English, a space at an end, or more than 60 characters. Some tools change them without a word, and then nothing finds them", "count", "counted", better="less")
def names_tools_trip_over(m):
    odd = [name for names in _names(m).values() for name in names if not re.fullmatch(r"[A-Za-z0-9_.()+=,;@#$%&!'~\[\]{} -]{1,60}", name) or name != name.strip()]
    return Known(len(odd), note=listing(list(dict.fromkeys(odd)), 4))


@fact("handover", "Same name twice", "names that more than one part, material or movement has, so a script can't tell which is meant", "count", "counted", better="less", beware="In a .blend Blender numbers them, so it finds none there")
def same_name_twice(m):
    twice = [f"{name} ({what})" for what, names in _names(m).items() if what != "picture" for name, n in Counter(names).items() if n > 1]
    return Known(len(twice), note=listing(twice, 4))


@fact("handover", "Made with", "the program that wrote the file", "", "read")
def made_with(m):
    if not m.gltf:
        import bpy

        if m.path.suffix.lower() == ".py":
            return f"Blender {bpy.app.version_string}"
        return f"Blender {'.'.join(map(str, bpy.data.version))}" if m.native else m.path.suffix[1:].upper()
    about = m.stored.told.get("asset", {})
    return Known(about.get("generator") or "it doesn't say", note=". ".join(filter(None, (about.get("copyright"), about.get("extras", {}).get("license") if isinstance(about.get("extras"), dict) else None))))
