"""The record of how a model came about, which every command adds to as it goes. It's a file beside the model that carries its name: Fox.making.jsonl for Fox.blend, for Fox.glb and for whatever else
comes out of them. It begins where the making does: with what sight.py measures, with the first .blend that a script saves, or with what somebody notes by hand. A record that began later would say that
a model took the two minutes of its export. Each line is one thing that was done:

    at        when that began, such as 2031-05-04T09:30:00Z
    stage     which stage it belongs to, by its name in facts/stages.py, or the whole phase where nobody says more
    seconds   how long it took. Without it the line says that work on that stage begins now
    what      what was done, in a few words, or the command that did it
    file      what came out of it, as seen from the record, and sum, which tells one version of that file from the next
    by        who did it, a person or a model, and effort, how hard that one was set to think. Whoever leaves them out is taken to be whoever came before
    tokens    what it used up, and cost, in dollars
    failed    true, where nothing came of it

A command does its work inside timed(). People and agents add their own lines as they go from one stage to the next:

    python3 facts Fox.blend --log sculpting by="Ada" what="folds of the coat"

What can be told from it is in facts/making.py. This file loads nothing of the other commands, since every one of them takes it along."""
from contextlib import contextmanager, suppress
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time

import revisions

END = ".making.jsonl"
KEYS = "stage", "seconds", "what", "file", "by", "effort", "tokens", "cost", "failed", "note"


# ---- writing it
@contextmanager
def timed(model, stage, what, **more):
    """Do some work on a model and note how long it took, also when it ends in an error, which goes on its way. What this gives stays open to the end, so that whoever does the work can still say
    that it failed, which file came out, or which model it was, where nobody can know that before. Of several models each gets its share of the time. more: see note()."""
    more.update(model=model, failed=False)
    began, clock = time.time(), time.monotonic()
    try:
        yield more
    except BaseException:
        more["failed"] = True
        raise
    finally:
        took, models = time.monotonic() - clock, more.pop("model")
        models = models if isinstance(models, (list, tuple)) else [models]
        if more["failed"]:  # nothing came of it, and that's nothing to begin a record with
            more.update(file=None, begin=False)
        with suppress(OSError):  # somebody may have taken away the very folder this runs in
            for one in models:
                note(one, stage, what=what, at=began, seconds=round(took / len(models), 2), **more)


def note(model, stage, begin=True, **more):
    """Add a line to the record of a model, and say whether that worked. It never stands in the way of the work, which goes on without a record where none can be written. begin: whether to begin one
    where there's none, for whatever begins a model. more: any of KEYS, and at, when it began, on time.time()."""
    if set(more) - {*KEYS, "at"}:
        raise ValueError(f"nothing to note under {', '.join(sorted(set(more) - {*KEYS, 'at'}))}. There is {', '.join(KEYS[1:])}")
    if revisions.moment(model):  # looking back at something is no work on it
        return False
    began = datetime.fromtimestamp(more.pop("at", time.time() - float(more.get("seconds") or 0)), timezone.utc)
    line = dict(at=began.isoformat(timespec="milliseconds").replace("+00:00", "Z"), stage=stage, **{key: more[key] for key in KEYS if more.get(key) not in (None, "", False)})
    try:
        place = place_of(model) or line.get("file") and place_of(line["file"]) or begin and beside(model)
        if not place or place.is_symlink():  # what that leads to is something else of somebody's
            return False
        with place.open("ab+") as record:  # before anything else, since where that fails there's nothing left to do
            if line.get("file"):
                made = Path(os.path.abspath(line["file"]))
                line["file"] = made.relative_to(place.parent).as_posix() if place.parent in made.parents else made.name
                with suppress(OSError):
                    line["sum"] = fingerprint(made)[:12]
            text = json.dumps(line, ensure_ascii=False).encode("utf-8", "replace") + b"\n"
            if record.seek(0, os.SEEK_END):  # whoever wrote a line by hand may have left it open
                record.seek(-1, os.SEEK_END)
                text = text if record.read(1) == b"\n" else b"\n" + text
            record.write(text)
    except OSError:
        return False
    return True


def fingerprint(path):
    """Tells one version of a file from the next."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


# ---- finding it
def stem(model):
    """A model's name without what game.py adds for a lighter copy or a shape to bump into."""
    return re.sub(r"(_lod\d+|_collision)$", "", Path(model).stem)


def beside(model):
    """Where the record of a model goes."""
    return Path(os.path.abspath(model)).with_name(stem(model) + END)


def place_of(model):
    """Where the record of a model is, if there's one."""
    return next(filter(None, map(near, way(model))), None)


def way(model):
    """The way a model came, back from where it is: the model, what game.py made it from by what that wrote down, and so on. What was made under another name had that name before, perhaps."""
    path = Path(os.path.abspath(model))
    for _ in range(9):
        yield path
        try:
            source = json.loads(path.with_name(stem(path) + ".json").read_text(encoding="utf-8"))["made_from"]["model"]
            source = Path(os.path.abspath(path.parent / source))
        except (OSError, ValueError, KeyError, TypeError):
            return
        if stem(source) != stem(path):
            yield source.with_name(stem(path) + source.suffix)
        path = source


def near(path):
    """The record that carries the name of a file and lies beside it, or else one there or a folder up that tells how the file came about."""
    if beside(path).is_file() and not beside(path).is_symlink():
        return beside(path)
    whole = path.with_name(stem(path) + path.suffix)
    for place in (place for folder in (path.parent, path.parent.parent) for place in sorted(folder.glob("*" + END)) if not place.is_symlink()):
        try:
            if any(place.parent / str(line.get("file")) == whole or line.get("what") == f"run.py {path.name}" and place.parent == path.parent for line in lines_in(place)):
                return place
        except OSError:  # it's about something else, or nobody can tell
            continue
    return None


def lines_in(place):
    """Every line of a record, and none of those that nobody can read."""
    lines = []
    for row in place.read_text(encoding="utf-8", errors="replace").split("\n"):
        try:
            lines.append(json.loads(row))
        except ValueError:
            continue
    return [line for line in lines if isinstance(line, dict)]
