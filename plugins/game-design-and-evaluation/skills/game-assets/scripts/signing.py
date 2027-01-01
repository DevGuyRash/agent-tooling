"""Tells what these commands made from what somebody else did, and settles what may be written where. Every page, film and folder that show.py makes carries a mark, and what the other commands draw a
signature. A page only ever takes the place of something that has one of the two. Everything show.py leaves behind goes through put() or note(), or into a folder that's its own. Plain Python."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import zlib

from belongings import near, way
import revisions

MAKER = "show.py"
DRAWN = b"tEXtSoftware\0game-assets"  # what a picture of the other commands ends with


def mark(files, out, *more, sheet=1):
    """What's written into something that goes there: who made it, which models it shows, and which piece of it this is. Models go by where they lie from there. So those of two projects are told
    apart even where they're called the same, and a folder can move with all that's in it. more: what else sets it apart."""
    names = "\n".join([*(way(revisions.shown(file), Path(out).parent) for file in files), *more])
    return f"{MAKER} {hashlib.sha256(names.encode()).hexdigest()[:16]} {sheet}"


def read(path):
    """The mark in a file, or nothing where it isn't ours."""
    try:
        with open(path, "rb") as file:
            head = file.read(4096)
            file.seek(max(0, Path(path).stat().st_size - 200))
            tail = file.read()
    except OSError:
        return ""
    found = re.search(rb"(show\.py [0-9a-f]{16} \d+)", head if Path(path).suffix.lower() != ".mp4" else tail)
    return found.group(1).decode() if found else ""


def notes(told):
    """The same as a PNG keeps it."""
    return [("Software", told)]


def on_film(path, told):
    """Writes it behind a video, in a box that players skip."""
    text = told.encode()
    with open(path, "ab") as file:
        file.write(struct.pack(">I4s", 8 + len(text), b"free") + text)


def sign(png):
    """Says at the end of a picture that these commands drew it, so that nobody takes it for a design."""
    data = png.read_bytes()
    said = DRAWN + b" %08x" % zlib.crc32(data[:-12])
    png.write_bytes(data[:-12] + struct.pack(">I", len(said) - 4) + said + struct.pack(">I", zlib.crc32(said)) + data[-12:])


def signed(picture):
    """Whether these commands made a picture, whichever of them. A page of show.py's says so where it begins."""
    with open(picture, "rb") as file:
        file.seek(-min(64, os.path.getsize(picture)), os.SEEK_END)
        return DRAWN in file.read() or bool(read(picture))


def untouched(picture):
    """Whether the other commands drew it and nobody has painted on it since."""
    data = Path(picture).read_bytes()
    at = data.rfind(DRAWN)
    return at > 0 and data[at + len(DRAWN) :][:9] == b" %08x" % zlib.crc32(data[: at - 4])


def theirs(path):
    """Whether something is there that these commands may not replace: anything they didn't make or somebody has painted on, and any link, since what that leads to is somebody's too."""
    return os.path.lexists(path) and (os.path.islink(path) or not os.path.isfile(path) or not (read(path) or untouched(path)))


def taken(path, *told):
    """The same for a name that nobody asked for. There, what they made of other models stays as well. told: a mark() for that place, and that of whatever is replaced along with it."""
    return theirs(path) or os.path.lexists(path) and read(path).split()[1:2] not in [one.split()[1:2] for one in told]


def stays(path, instead="Give what you're making another name with -o"):
    """What to say of something that isn't replaced. instead: what somebody can do about it."""
    whose = "these commands didn't make it" if theirs(path) else "it belongs to another page"
    return f"{near(path)} is there already, and {whose}, so it stays. {instead}, or move that away"


def free(path, told):
    """A name for a page that nobody asked to be called anything: the plain one, unless something else is there already. Then "-page", and after that a number."""
    path = Path(path)
    if theirs(path):
        path = path.with_name(f"{path.stem}-page{path.suffix}")
    first, k = path, 2
    while taken(path, told):
        path, k = first.with_name(f"{first.stem}-{k}{first.suffix}"), k + 1
    return path


def put(made, out):
    """Moves a file that's finished to where it was asked for, unless something there is somebody else's."""
    _refuse(out)
    moved(made, out)


def note(text, out):
    """The same for a text."""
    _refuse(out)
    with _whole(out) as made, open(made, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)


def moved(made, out):
    """Moves a file to a place that can only be theirs."""
    with _whole(out) as whole:
        shutil.move(made, whole)


def _refuse(out):
    if theirs(out):
        raise RuntimeError(stays(out))


@contextmanager
def _whole(out):
    """A name beside a place for what's to go there, which it does once it's finished. So there's never half of anything in that place, and what was there before stays until then."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".show-", dir=out.parent) as beside:
        yield Path(beside, out.name)
        try:
            os.replace(Path(beside, out.name), out)
        except PermissionError as error:  # under Windows nothing takes the place of a file that's open
            if sys.platform != "win32" or not out.is_file():
                raise
            raise RuntimeError(f"{near(out)} stays as it was ({error.strerror}). Most likely it's open in another program. Close it there and do this again, or give the new one another name with -o") from None


def folder(path, sign):
    """Makes a folder for things to be kept in, or takes one that's theirs already, by the file of this name in it. One that somebody else made stays as it is, and so does whatever they put into this."""
    ours = os.path.lexists(path / sign) and not theirs(path / sign)
    if os.path.lexists(path) and (os.path.islink(path) or not path.is_dir() or any(path.iterdir()) and not ours):
        raise RuntimeError(stays(path))
    path.mkdir(parents=True, exist_ok=True)
