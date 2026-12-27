"""The folder in which readings, pictures and films wait for the next page. Plain Python.

Whatever these commands put in it has a name that nobody gives by hand: the mark of the code that made it, and that of all that went into it. Anything called otherwise is somebody else's, and a
link leads to something that is. None of that is ever opened, replaced or deleted. What Blender makes lies in a folder of its own until Blender has said that it's done, and only then comes in here."""
from pathlib import Path
import re

import signing

NAME = r"[0-9a-f]{16}-[0-9a-f]{32}"
KINDS = {"readings": rf"{NAME}\.(json|npz)", "pictures": rf"{NAME}-\d+x\d+\.png", "turned": rf"{NAME}\.(glb|json)"}  # what lies in each folder in it, by its name
FILMS, FRAME = "films", r"\d{5}\.png"  # and one that holds a folder for each film, with its pictures by their numbers


class Shelf:
    """folder: where all of it is. basis: the mark of the code that makes it. scratch: where things are made."""

    def __init__(self, folder, basis, scratch):
        self.folder, self.basis, self.new = Path(folder), basis, Path(scratch, "new")
        self._straight(self.folder / name for name in (*KINDS, FILMS))
        self._straight(film for film in self._in(FILMS) if re.fullmatch(NAME, film.name))

    def place(self, kind, mark, ending=""):
        """Where something goes, by what went into it."""
        return self.folder / kind / f"{self.basis}-{mark}{ending}"

    @staticmethod
    def has(place):
        return place.is_file() and not place.is_symlink()

    def pictures(self):
        """Those that were made by this code, as {its name without its size: [((how many dots wide, tall), the file)]}."""
        out = {}
        for path in self._in("pictures"):
            if path.name.startswith(self.basis) and re.fullmatch(KINDS["pictures"], path.name) and self.has(path):
                name, _, size = path.stem.rpartition("-")
                out.setdefault(name, []).append((tuple(map(int, size.split("x"))), path))
        return out

    def rough(self, place):
        """Where that's made."""
        out = self.new / place.relative_to(self.folder)
        out.parent.mkdir(parents=True, exist_ok=True)
        return out

    def accept(self, out):
        """Brings in what's done, and gives back where it is now."""
        place = self.folder / Path(out).relative_to(self.new)
        signing.moved(out, place)
        return place

    def tidy(self, most=1 << 30):
        """Lets go of what can't be used any more: whatever was made by other code than this, and the oldest where there's too much."""
        ours = [(path, path.name) for kind, name in KINDS.items() for path in self._in(kind) if re.fullmatch(name, path.name)]
        films = [film for film in self._in(FILMS) if re.fullmatch(NAME, film.name) and not film.is_symlink() and film.is_dir()]
        ours += [(path, film.name) for film in films for path in film.iterdir() if re.fullmatch(FRAME, path.name)]
        whole = 0
        for path, name in sorted((one for one in ours if self.has(one[0])), key=lambda one: -one[0].stat().st_mtime):
            whole += path.stat().st_size
            if not name.startswith(self.basis) or whole > most:
                path.unlink()
        for film in films:
            if not any(film.iterdir()):
                film.rmdir()

    @staticmethod
    def _straight(folders):
        for folder in folders:
            if folder.is_symlink():
                raise RuntimeError(f"{folder} is a link, and these commands keep nothing where somebody else's things may be. Take it away, or use another folder")

    def _in(self, kind):
        return list((self.folder / kind).iterdir()) if (self.folder / kind).is_dir() else []
