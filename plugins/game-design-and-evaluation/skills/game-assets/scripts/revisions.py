"""A program that builds a model, as it was at another moment: chair.py@HEAD~1 is the one of the commit before. Whoever works in code can so look at what a change did to the model without keeping
copies, and every command takes it wherever it takes a model. What's after the @ is anything Git calls a commit: a branch, a tag, a hash, HEAD~3.

The whole commit is laid out for it in a folder that goes again, where the program keeps its own name and place. It runs in there from the place where the command was given, so whatever it takes in or
reads is as old as it is. Nothing in the repository is touched. A commit holds only what was committed, and a path that's written out whole leads to the files as they are now.

What was laid out, and where it's from, is written down in one place, GDE_THEN, which Blender's part of a command gets as well. Whoever wants to know what moment a file belongs to asks here. Plain
Python."""
import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote

KNOWN = "GDE_THEN"  # {words: {what was typed: the file for it, with the name that was given before it}, folders: {a folder that something is laid out in: where that's from}}
LINKS = "core.symlinks=true"  # or Git may write a link as a file that holds the way to somewhere, which would then be run
laid = None  # the folder of them all, which goes when the command ends that made it


class Missing(argparse.ArgumentTypeError, ValueError):
    """There's no such program at that moment. Every command says so as it says what else is wrong with what was typed."""


def _known():
    return _read(os.environ.get(KNOWN) or '{"words": {}, "folders": {}}')


@lru_cache(1)
def _read(told):
    return json.loads(told)


def _ways(word):
    """Every way to take a word for a model with a name of its own before it, the one without a name first."""
    return [("", word), *((word[: at.start()], word[at.end():]) for at in re.finditer("=", word))]


def apart(word):
    """The name that somebody gave a model and its file, from NAME=FILE. Each of them can have an = in it too, so what there is decides."""
    return next((way for way in _ways(word) if os.path.exists(way[1])), tuple(word.rpartition("=")[::2]))


def model(word):
    """A model as somebody typed it after the name of a command, with or without a name of its own before it, and with a file in place of a program that's wanted as it was. Any other stays as it is."""
    if "@" not in word or os.path.exists(word):
        return word
    done = _known()["words"].get(word, "")
    if done and os.path.exists(apart(done)[1]):
        return done
    why = ""
    for name, rest in _ways(word):
        if os.path.exists(rest):
            return word
        for at in re.finditer(r"\.py@(?=.)", rest, re.IGNORECASE):
            try:
                file = _program(rest[: at.end() - 1], rest[at.end():])
            except LookupError as error:
                why = str(error.args[0])
                continue
            done = f"{name}={file}" if name else str(file)
            known = _known()
            os.environ[KNOWN] = json.dumps(dict(known, words={**known["words"], word: done}))
            return done
    if why:
        raise Missing(why)
    return word


def _program(file, revision):
    """The file that there was at that moment."""
    path, why = Path(os.path.abspath(file)), ""
    there = next((one for one in path.parents if one.is_dir()), None)  # one that's no longer there can still be had as it was
    if not there:
        raise LookupError(f"{file}: there's no such folder")
    # A folder of then can be a link by now, to somewhere else in the repository or out of it. So the repository that such a link stands in comes before the one that it leads to.
    for place in [*(one.parent for one in reversed(path.parents) if one.is_symlink()), there]:
        try:
            top = Path(os.path.realpath(_git(place, "rev-parse", "--show-toplevel", why=why or f"{file} isn't in a Git repository, so there's no {revision} of it").rstrip("\n")))
            commit = _git(top, "rev-parse", "--verify", "--quiet", "--end-of-options", revision + "^{commit}", why=f"{file}@{revision}: this repository has no commit called {revision}").strip()
            at = Path(os.path.realpath(place), path.relative_to(place)).relative_to(top)
            folder = _laid_out(top, commit, revision)  # where the links of then lead to what they led to then
            if (folder / at).is_file() and folder in Path(os.path.realpath(folder / at)).parents:
                return folder / at
            way = next((one for one in [*reversed((folder / at).parents), folder / at] if folder in one.parents and one.is_symlink()), None)
            why = f"{way.relative_to(folder).as_posix()} is a link in that commit, and what it leads to isn't in there" if way else f"{at.as_posix()} isn't a file in that commit"
            raise LookupError(f"{file}@{revision}: {why}")
        except LookupError as error:
            why = str(error)
    raise LookupError(why)


def _laid_out(top, commit, revision):
    """The folder with all that was in this commit."""
    global laid
    known = _known()
    for folder, told in known["folders"].items():
        if (told["top"], told["revision"]) == (str(top), revision) and os.path.isdir(folder):
            return Path(folder)
    if not laid:
        import look

        look.unwind()
        laid = tempfile.TemporaryDirectory(prefix="gde-then-")
    home = Path(os.path.realpath(laid.name))
    folder = home / str(len(list(home.iterdir())) // 2 + 1)
    folder.mkdir()
    # Git takes that folder for the one somebody works in, so that neither the rules for files that hold today count nor any hook runs, and the index is another one too.
    begin = "-c", f"core.hooksPath={home / 'none'}", "-c", "core.fsmonitor=false", "-c", LINKS, f"--git-dir={_git(top, 'rev-parse', '--absolute-git-dir').rstrip()}", f"--work-tree={folder}"
    index = {"GIT_INDEX_FILE": f"{folder}.index"}
    _git(folder, *begin, "read-tree", commit, env=index)
    _git(folder, *begin, "checkout-index", "--all", env=index)
    here = Path(os.path.realpath(os.getcwd()))
    told = dict(top=str(top), revision=revision, here=here.relative_to(top).as_posix() if here == top or top in here.parents else None)
    os.environ[KNOWN] = json.dumps(dict(known, folders={**known["folders"], str(folder): told}))
    return folder


def _git(folder, *words, why="", env=None):
    around = {name: value for name, value in os.environ.items() if name not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR")}  # which a hook hands on
    try:
        done = subprocess.run(["git", "-C", str(folder), *words], capture_output=True, env={**around, **(env or {})})
    except FileNotFoundError:
        raise LookupError("FILE.py@COMMIT needs Git, which isn't on PATH") from None
    if done.returncode:
        raise LookupError(why or f"git {words[-2]}: {done.stderr.decode(errors='replace').strip()[-300:]}")
    return done.stdout.decode("utf-8", "surrogateescape")


def source(path):
    """The folder that a file of another moment is laid out in and where that's from, or two times nothing for any other file."""
    if folders := _known()["folders"]:
        for folder in Path(path).parents:
            if told := folders.get(str(folder)):
                return folder, told
    return None, None


def moment(path):
    """What somebody called the moment that a file is from, or nothing for one of today."""
    return (source(path)[1] or {}).get("revision", "")


def today(path):
    """The place where a file is to be found today, for one of another moment too."""
    folder, told = source(path)
    return Path(told["top"], Path(path).relative_to(folder)) if folder else Path(path)


def shown(path):
    """A file as somebody would type it, so that two moments of one program are told apart."""
    return f"{today(path)}@{then}" if (then := moment(path)) else str(path)


def name(path):
    """What to call a file in a sentence."""
    return f"{Path(path).name}@{then}" if (then := moment(path)) else Path(path).name


def beside(path):
    """What to call a model where something is to lie beside it and be named after it. A program of another moment lies where today's does, and its name says which one it is, in letters that a file's name
    can have."""
    import look

    place, then, at = today(path), quote(moment(path), safe="~^@{}+=,!"), "@"
    while then and any(os.path.exists(place.with_name(f"{place.stem}{at}{then}{kind}")) for kind in look.FORMATS.split()):  # a model that's really called that has the name for itself
        at += "@"
    return place.with_name(f"{place.stem}{at}{then}{place.suffix}") if then else place


def begun_in(path):
    """The folder that a program of another moment is to run in, or nothing for one of today. It's the same place among the files of its time, or else it would read those of today. Where there was none
    it's made, and where a file or a way out of there stood in its place, the folder around that has to do."""
    folder, told = source(path)
    if not folder or told["here"] is None:
        return None
    place = folder
    for part in Path(told["here"]).parts:
        deeper = place / part
        if not os.path.lexists(deeper):
            deeper.mkdir()
        if not deeper.is_dir() or not (inside := Path(os.path.realpath(deeper))) == folder and folder not in inside.parents:
            break
        place = deeper
    return place
