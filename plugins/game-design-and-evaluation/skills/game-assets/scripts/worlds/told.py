"""What the files of a folder say about themselves. Each says it under ABOUT, in plain values, so it can be read without running the file, and outside Blender too."""
import ast
import pkgutil


def names(path):
    """Every file of a package, by the name that what's in it is asked for by. path: the __path__ of the package."""
    return sorted(found.name.replace("_", "-") for found in pkgutil.iter_modules(path) if not found.ispkg)


def about(package, name):
    """What one of them says. package: its __name__."""
    source = pkgutil.get_data(package, name.replace("-", "_") + ".py").decode("utf-8")
    for line in ast.parse(source).body:
        if isinstance(line, ast.Assign) and line.targets[0].id == "ABOUT":
            return ast.literal_eval(line.value)
    raise ValueError(f"{name} says nothing about itself")
