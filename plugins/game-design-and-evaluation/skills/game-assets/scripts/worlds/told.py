"""What the files of a folder say about themselves. Each says it under ABOUT, in plain values, so it can be read without running the file, and outside Blender too."""
import ast
from pathlib import Path
import pkgutil


def names(path):
    """Every file of a package, by the name that what's in it is asked for by. path: the __path__ of the package."""
    return sorted(found.name.replace("_", "-") for found in pkgutil.iter_modules(path) if not found.ispkg)


def file(path, name):
    """Where one of them lies. path: as for names()."""
    return next(file for folder in path if (file := Path(folder, name.replace("-", "_") + ".py")).is_file())


def about(path, name):
    """What one of them says."""
    for line in ast.parse(file(path, name).read_text(encoding="utf-8")).body:
        if isinstance(line, ast.Assign) and getattr(line.targets[0], "id", "") == "ABOUT":
            try:
                return ast.literal_eval(line.value)
            except ValueError:
                raise ValueError(f"{name}: what its ABOUT says has to be plain values, since it's read without running the file") from None
    raise ValueError(f"{name} says nothing about itself")
