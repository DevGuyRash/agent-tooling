"""Things of somebody's own beside those that come with these commands: a background, a look, a part of the page or a number. Each is one file, written just as ours are, and stands in every list like them.
Plain Python.

    show.py --new place cellar.py                      makes a beginning that works
    show.py fox.glb --with cellar.py --world cellar
    show.py --check cellar.py                          whether it fulfils all that ours have to

Such a file is a program and can do whatever the person can who starts it. So it's only ever run when they name it in that very command, or have put it into home(), a folder that's for nothing
else. Nothing else brings one in: not lying beside a model, not a .show folder or a .json, and not lying beside these commands either, which may be where downloads go.
"""
import ast
from contextlib import contextmanager, nullcontext
import hashlib
import importlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from typing import NamedTuple

from belongings import near

HERE = "SHOW_WITH"  # says to every program that these commands start where the copies lie that this run goes by


class Kind(NamedTuple):
    listed: str  # what --list calls them
    package: str  # where ours of that kind lie, whose __init__.py says what one of them has to have
    has: str  # what makes a file one of them
    tools: tuple  # what there is to make one with
    told: str = ""  # the file that says what one of them has to have, where that isn't __init__.py
    words: tuple = ()  # lists of names that it takes, as "facts.say:UNITS"


KINDS = {
    "place": Kind("worlds", "worlds.places", "ABOUT and build(place)", ("worlds/place.py", "worlds/nodes.py", "worlds/shape.py", "worlds/floor.py", "worlds/air.py", "worlds/moves.py", "worlds/paints.py", "worlds/plants.py",
                                                              "worlds/pieces/craft/sculpt.py", "worlds/pieces/__init__.py")),
    "look": Kind("looks", "looks", "LOOK", ("looks/colour.py",)),
    "part": Kind("parts", "figures", "a function under @figure", ("figures/kit.py", "figures/numbers.py", "paper/__init__.py")),
    "number": Kind("numbers", "facts", "a function under @fact", ("facts/model.py",), "facts/fact.py", ("facts:STAGES", "facts.say:UNITS", "facts.fact:HOW")),
}
ROOT = Path(__file__).resolve().parent
MISSED = "One of your own is only there with --with and its file"  # for whoever asks for something that isn't here, as with a page that was made with it


def home():
    """The folder for whatever should be there every time: the one that SHOW_OWN names, or one for this user."""
    if named := os.environ.get("SHOW_OWN"):
        return Path(named)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "show-own"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "show-own"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "show-own"


def kind_of(file):
    """What such a file holds, by one of KINDS. It's read and not run."""
    try:
        tree = ast.parse(file.read_text(encoding="utf-8"), file.name)
    except (SyntaxError, UnicodeDecodeError) as error:
        raise ValueError(f"{file.name}{f', line {error.lineno}' if getattr(error, 'lineno', None) else ''}: this isn't Python: {getattr(error, 'msg', error)}") from None
    names = {target.id for line in tree.body if isinstance(line, ast.Assign) for target in line.targets if isinstance(target, ast.Name)}
    makes = {line.name: [getattr(one.func, "id", getattr(one.func, "attr", "")) for one in line.decorator_list if isinstance(one, ast.Call)] for line in tree.body if isinstance(line, ast.FunctionDef)}
    if "ABOUT" in names and "build" in makes:
        return "place"
    if "LOOK" in names:
        return "look"
    for by, kind in ("figure", "part"), ("fact", "number"):
        if any(by in over for over in makes.values()):
            return kind
    raise ValueError(f"{file.name} is none of these: " + ", ".join(f"a {kind}, which has {one.has}" for kind, one in KINDS.items()) + ". --new makes one to begin with")


def named(file, kind):
    """What the thing in a file is asked for by, and what it's called as a part of these commands. For a number that's the same."""
    if not re.fullmatch(r"[a-z][a-z0-9]*([_-][a-z0-9]+)*\.py", file.name):
        raise ValueError(f"{file.name}: what's in it is asked for by its name, so call it something like claw_machine.py, in small letters, digits and _")
    module = file.stem.replace("-", "_")
    return module if kind == "number" else module.replace("_", "-"), module


def free(file, kind, others=()):
    """The same, or an end with a word on it where something is called that already."""
    import menu  # which has to know of all there is

    name, module = named(file, kind)
    if name in others or name in menu.kinds()[KINDS[kind].listed] or importlib.util.find_spec(f"{KINDS[kind].package}.{module}"):
        raise ValueError(f"{file.name}: there's something called {name} already, so give yours another name")
    return name, module


@contextmanager
def brought(files):
    """Has these files, and those in home(), stand beside ours for as long as this lasts. Copies are taken, so what's read, what's run and what a picture goes by are the same."""
    before, files = os.environ.pop(HERE, None), [Path(file).absolute() for file in files]
    for file in files:
        if file.suffix != ".py" or not file.is_file():
            raise ValueError(f"--with {file.name}: there's no such file" if not file.is_file() else f"--with takes files that end in .py, and not {file.name}")
    files += [file for file in sorted(home().glob("*.py")) if file.is_file() and not any(file.samefile(one) for one in files)]
    with tempfile.TemporaryDirectory(prefix="show-") if files else nullcontext() as folder:
        try:
            yield _laid(files, folder) if files else {}
        finally:
            if files:
                leave(folder)
            if before is not None:
                os.environ[HERE] = before


def _laid(files, folder):
    """Copies them into a folder that's laid out as this one is, and has them found there. Gives back {the name of each: (its kind, its file)}."""
    there = {}
    for file in files:
        try:
            name, module = free(file, kind := kind_of(file), there)
            copy = Path(folder, *KINDS[kind].package.split("."), module + ".py")
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, copy)
            there[name] = (kind, file)
            os.environ[HERE] = folder
            _found(folder)
            _tried(name, kind, file)
        except ValueError as error:
            raise ValueError(f"{error}" + f" (it lies in {home()}, from where it's there every time)" * (file.parent == home())) from error
    return there


def join():
    """Has these commands find what was brought. Every program that they start says this once, before it looks for anything."""
    if folder := os.environ.get(HERE):
        _found(folder)
        for name in numbers():  # the others are looked for when somebody asks for one
            importlib.import_module(f"facts.{name}")


def _found(folder):
    for kind in KINDS.values():
        path = str(Path(folder, *kind.package.split(".")))
        if os.path.isdir(path) and path not in (paths := importlib.import_module(kind.package).__path__):
            paths.append(path)
    importlib.invalidate_caches()
    importlib.import_module("looks").known.cache_clear()


def leave(folder):
    """And has them forget it again."""
    os.environ.pop(HERE, None)
    for kind in KINDS.values():
        paths = importlib.import_module(kind.package).__path__
        paths[:] = [path for path in paths if not path.startswith(folder)]


def _tried(name, kind, file):
    """Whether it can be used at all, said the way whoever wrote it can act on it."""
    package, module = KINDS[kind].package, file.stem.replace("-", "_")
    try:
        if kind == "place":  # the rest of it needs Blender
            importlib.import_module("worlds").about(name)
        else:
            importlib.import_module(f"{package}.{module}")
        if kind == "part" and name not in importlib.import_module(package).FIGURES:
            raise ValueError(f"@figure has to give it the name of its file, which is {name!r}")
        if kind == "number" and name not in importlib.import_module(package).FACTS:
            raise ValueError(f"the function under @fact has to have the name of its file, which is {name!r}")
    except Exception as error:
        inside, line = error.__traceback__, ""
        while inside:
            line = f", line {inside.tb_lineno}" if Path(inside.tb_frame.f_code.co_filename).name == module + ".py" else line
            inside = inside.tb_next
        raise ValueError(f"{file.name}{line}: {type(error).__name__}: {error}") from error


def numbers(first=False):
    """The names of the numbers that were brought. first: only of those that are to be looked at first, which are on every page then."""
    folder = os.environ.get(HERE)
    names = [file.stem for file in sorted(Path(folder, "facts").glob("*.py"))] if folder else []
    return [name for name in names if importlib.import_module("facts").FACTS[name].first] if first else names


def mark():
    """A mark for all that was brought, so that no picture is kept for longer than what it was made with."""
    if not (folder := os.environ.get(HERE)):
        return ""
    return hashlib.sha256(b"".join(path.name.encode() + path.read_bytes() for path in sorted(Path(folder).rglob("*.py")))).hexdigest()[:16]


# --- making one --------------------------------------------------------------------------------------------------------------------------


def begun(kind, file):
    """Writes the beginning of one, which works as it stands. Gives back what to do with it."""
    name, _ = free(file, kind)
    if file.exists():
        raise ValueError(f"{near(file)} is there already, and stays as it is")
    text = (ROOT / "begin" / f"{kind}.py").read_text(encoding="utf-8")
    file.write_text(text.replace("NAME", name).replace("FILE", near(file)), encoding="utf-8")
    return "\n".join([f"{near(file)}: a {kind} that works as it stands. Its first lines say how to look at it and how to have it checked.",
                      f"--new {kind} says what may stand in it. A copy in {home()} is there every time, without --with"])


def guide(kind):
    """What somebody has to know who writes one: what it has to have, and what there is to make it with, out of the files themselves."""
    one = KINDS[kind]
    lines = [ast.get_docstring(ast.parse((ROOT / (one.told or f"{one.package.replace('.', '/')}/__init__.py")).read_text(encoding="utf-8")))]
    for words in one.words:
        module, _, name = words.partition(":")
        there = getattr(importlib.import_module(module), name)
        lines += ["", f"{name}: " + ", ".join(f"{word} ({says})" if isinstance(says := there[word], str) else word for word in filter(None, there))]
    lines += ["", f"What there is to make a {kind} with:"]
    for file in map(ROOT.joinpath, one.tools):
        if not file.is_file():
            continue
        tree, module = ast.parse(file.read_text(encoding="utf-8")), ".".join(file.relative_to(ROOT).with_suffix("").parts).removesuffix(".__init__")
        lines += ["", f"{module}: {ast.get_docstring(tree) or ''}"]
        for within in [tree, *(line for line in tree.body if isinstance(line, ast.ClassDef) and line.name[0] != "_")]:
            before = f"{within.name}." if within is not tree else ""
            if before and (says := ast.get_docstring(within)):
                lines += [f"    {within.name}{taken(within)}", *(f"        {line}" for line in says.splitlines())]
            for line in within.body:
                if isinstance(line, ast.FunctionDef) and line.name[0] != "_" and (says := ast.get_docstring(line)):
                    plain = any(ast.unparse(by) in ("once", "property", "cached_property") for by in line.decorator_list)  # it's asked for without brackets
                    lines += [f"    {before}{line.name}{'' if plain else taken(line)}", f"        {' '.join(says.split())}"]
    return "\n".join(lines)


def taken(what):
    """What a function takes, or what one of a class is made from, as it's written."""
    if isinstance(what, ast.ClassDef):
        made = next((line for line in what.body if isinstance(line, ast.FunctionDef) and line.name == "__init__"), None)
        fields = [line.target.id + (f"={ast.unparse(line.value)}" if line.value else "") for line in what.body if isinstance(line, ast.AnnAssign)]
        return taken(made) if made else f"({', '.join(fields)})" * bool(fields)
    return f"({ast.unparse(what.args).removeprefix('self, ').removeprefix('self')})"
