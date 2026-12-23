"""Puts everything show.py needs into one file, for somebody who has nothing but Blender. Plain Python.

What goes in is found by following the imports, so nothing here has to be kept up. Whatever is found by lying in a folder goes in with its whole folder.
"""
import ast
import base64
import io
from pathlib import Path
import tempfile
import textwrap
import zipfile

import signing

HERE = Path(__file__).resolve().parent
WHOLE = "figures", "compare", "facts", "rigs", "worlds", "looks", "paper", "photo", "packs", "checks", "begin"  # folders whose every file counts, by being there
NOT = "subset.py", "lettering.py"  # these made the fonts, once, and need more than Blender brings
START = "show.py", "photo/worker.py"  # what's run

FIRST = '''#!/usr/bin/env python3
r"""Shows 3D models at their best, on one page: python3 {name} model.glb

Under Windows it's py instead of python3. This one file is all of it. It needs Blender (https://www.blender.org/download/), where its installer puts it, on PATH or named in BLENDER, and
nothing else. Without a Python of your own, Blender runs it too, by its whole path where it isn't on PATH:

    blender -b -P {name} -- model.glb
    & "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b -P {name} -- model.glb        in the PowerShell of Windows
    /Applications/Blender.app/Contents/MacOS/Blender -b -P {name} -- model.glb                      on a Mac

{name} --help says what it can do, --list what there is to choose from, and --check whether everything is here. It unpacks itself for as long as it runs and
leaves nothing behind. The fonts in it are under the SIL Open Font License 1.1 and the GUST Font License, whose texts are in it, and the rest is under the license that begins the packed part.
"""
# {mark}
import sys

# Python looks for whatever is taken in where this file lies first of all, and that may be where downloads go. So before anything else, that place is left out, for as long as this runs.
beside, sys.path[:1] = sys.path[:1], []
import os  # noqa: E402

LIES = {os.path.realpath(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.realpath(__file__))}
sys.path[:] = [place for place in beside + sys.path if os.path.realpath(place or os.curdir) not in LIES]
import base64  # noqa: E402
import io  # noqa: E402
import tempfile  # noqa: E402
import zipfile  # noqa: E402

if sys.version_info < (3, 9):
    sys.exit("error: this needs Python 3.9 or newer. Blender brings one: blender -b -P {name} -- model.glb")
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    with open(__file__, encoding="utf-8") as mine, tempfile.TemporaryDirectory(prefix="show-") as home:
        packed = "".join(line[1:].strip() for line in mine.read().rsplit("\\n#PACKED\\n", 1)[1].splitlines())
        zipfile.ZipFile(io.BytesIO(base64.b85decode(packed))).extractall(home)
        sys.path.insert(0, home)
        os.environ["SHOW_CALLED"] = os.path.basename(__file__)
        import show

        show.run()
#PACKED
'''


def needed():
    """Every file that show.py can come to use, from the folder these commands are in."""
    whole = [path for folder in WHOLE for path in sorted((HERE / folder).rglob("*")) if path.is_file() and "__pycache__" not in path.parts and path.name not in NOT]
    return sorted(used([*(HERE / name for name in START), *whole]))


def used(files):
    """These files and all the others here that they import, and so on."""
    found, todo = set(), list(files)
    while todo:
        path = todo.pop()
        if path in found:
            continue
        found.add(path)
        if path.suffix == ".py":
            todo += imported(path)
    return found


def imported(path):
    """The files here that a file imports, at its top or anywhere in it."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            wanted = [alias.name.split(".") for alias in node.names]
            homes = [HERE]
        elif isinstance(node, ast.ImportFrom):
            base = node.module.split(".") if node.module else []
            homes = [path.parents[node.level - 1]] if node.level else [HERE]
            wanted = [base] + [base + [alias.name] for alias in node.names]
        else:
            continue
        for home in homes:
            for names in wanted:
                for many in range(1, len(names) + 1):
                    place = home.joinpath(*names[:many])
                    for file in (place.with_suffix(".py"), place / "__init__.py"):
                        if file.is_file():
                            yield file


def licence():
    """The license these commands are under, wherever above them it lies."""
    return next((path / "LICENSE" for path in HERE.parents if (path / "LICENSE").is_file()), HERE / "LICENSE")


def pack(out):
    if out.suffix != ".py":
        raise ValueError(f"{out.name}: this makes a program, so give it a name that ends in .py")
    if signing.theirs(out):
        raise ValueError(signing.stays(out))
    files = needed()
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as packed:
        for name, path in [("LICENSE", licence())] + [(path.relative_to(HERE).as_posix(), path) for path in files if path.name != "LICENSE"]:
            if path.is_file():
                entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))  # the same files make the same pack
                entry.compress_type = zipfile.ZIP_DEFLATED
                packed.writestr(entry, path.read_bytes())
    lines = textwrap.wrap(base64.b85encode(box.getvalue()).decode("ascii"), 159, break_on_hyphens=False)
    with tempfile.TemporaryDirectory(prefix="show-") as scratch:
        made = Path(scratch, out.name)
        with open(made, "w", encoding="utf-8", newline="\n") as file:
            file.write(FIRST.replace("{name}", out.name).replace("{mark}", signing.mark([], out, "pack")) + "".join(f"#{line}\n" for line in lines))
        made.chmod(0o755)
        signing.put(made, out)
    return f"{out.name}: {len(files)} files in one, {out.stat().st_size / 1e6:.2f} MB. It needs Blender and nothing else: python3 {out.name} model.glb"
