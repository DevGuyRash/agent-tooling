"""Ask for facts from outside Blender: start it, have it open each file, and collect what it says. Plain Python."""
from argparse import Namespace
import json
from pathlib import Path
import re
import tempfile
from typing import NamedTuple

from belongings import near
import revisions
from .fact import FACTS, Known


class Found(NamedTuple):
    """What came out for one file."""

    file: str
    kind: str  # "model" or "picture"
    role: str  # what it was judged as, one of limits.ROLES, or nothing
    known: dict  # {the name of a fact: Known}, and nothing where Blender stopped over it
    seconds: float  # how long that took
    slow: dict  # {the name of a fact: seconds} for those that took more than one
    error: str = ""  # why Blender couldn't open it. What stands in the file itself is known all the same
    aside: dict = {}  # {it, or what it was held against: the names of what that was photographed on}, which none of this counts


def measure(files, asked=(), roles=(), target="pc", imperial=False, against=None, design=None, measured=None, timed=None, within=300, ground=False):
    """One Found for each file, in their order. asked: as choose() takes it. roles: what the models are for, one for all or one for each. target: the machine they have to
    run on. against: a model to hold each of them against. design: the picture they are made from. measured: what sight.py worked out from it. timed: a file with
    how long each picture took while the game ran, in thousandths of a second, one to a line. within: how many seconds each file may take before no other fact is
    begun. Ten minutes after that it is given up. ground: whether what a model was photographed on counts as part of it. A file that is, or that stops Blender altogether, says so, and the others go on."""
    from . import choose
    import look

    files = [str(Path(file).absolute()) for file in files]
    roles = list(roles) * (len(files) if len(roles) == 1 else 1) or [""] * len(files)
    if len(roles) != len(files):
        raise ValueError(f"give one role for all of them or one for each, so 1 or {len(files)}")
    request = Namespace(names=choose(asked), target=target, imperial=imperial, within=within, ground=ground,
                        **{name: str(Path(given).absolute()) if given else None for name, given in dict(against=against, design=design, measured=measured, timed=timed).items()})
    found = [None] * len(files)
    while None in found:
        left = [i for i, one in enumerate(found) if one is None]
        request.files, request.roles = [files[i] for i in left], [roles[i] for i in left]
        with tempfile.TemporaryDirectory(prefix="facts-") as scratch:
            stopped, told = "", Path(scratch, "found.jsonl")
            try:
                look.run_blender(request, Path(scratch), "measure.py")
            except RuntimeError as error:
                if not told.is_file():  # it never got as far as the first file
                    raise
                stopped = str(error)
            lines = [json.loads(line) for line in told.read_text(encoding="utf-8").split("\n")[:-1]]  # but for one it was in the middle of
        if "Timeout (" in stopped:
            over = next((name for name in re.findall(r" in (\w+)", stopped) if name in FACTS), "opening it")
            stopped = f"given up over {over}, which took longer than {within + 600:g} s"
        for i, line in zip(left, lines):
            line["known"] = {name: Known(**known) for name, known in line["known"].items()}
            line["aside"] = {revisions.shown(file): names for file, names in line["aside"].items()}
            found[i] = Found(revisions.shown(files[i]), **line)
        if stopped and len(lines) < len(left):
            found[left[len(lines)]] = Found(revisions.shown(files[left[len(lines)]]), "", "", {}, 0.0, {}, stopped)
    return found


def as_json(found):
    """All of it for a program to read: what every fact means once, and then what it is for each file."""
    names = dict.fromkeys(name for one in found for name in one.known)
    about = {name: {key: getattr(FACTS[name], key) for key in ("stage", "title", "means", "unit", "how", "beware", "better")} for name in names}
    models = [{**one._asdict(), "known": {name: {key: value for key, value in known._asdict().items() if key == "value" or not (value is None or value is False or value == "")}
                                          for name, known in one.known.items()}} for one in found]
    return json.dumps(dict(facts=about, models=models), ensure_ascii=False, separators=(",", ":"))


def shorter(path):
    """A file's name as somebody would type it from here."""
    return min(near(path), path, key=len)
