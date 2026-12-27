"""Extra things a page can use that don't come with it, such as scanned rocks and skies for the backgrounds. Everything works without them, only plainer. Plain Python.

A pack is one file in packs/: what it's for, where it's from, under which licence, and every file in it with its size, its checksum and where to get it. Its files lie in a folder
of their own outside these commands, and nothing is fetched until somebody has seen how large it is and said yes.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import urllib.request

HERE = Path(__file__).resolve().parent
FOLDER = "show-packs"


def places():
    """Where packs are looked for: the folder SHOW_PACKS names, one beside the file that was started, so that both can be handed on together, and one for this user."""
    if named := os.environ.get("SHOW_PACKS"):
        yield Path(named)
    yield Path(os.path.abspath(sys.argv[0])).parent / FOLDER
    if sys.platform == "win32":
        yield Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / FOLDER
    elif sys.platform == "darwin":
        yield Path.home() / "Library" / "Application Support" / FOLDER
    else:
        yield Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / FOLDER


def known():
    """Every pack there is, as {name: what its file says}."""
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted((HERE / "packs").glob("*.json"))}


def home(name):
    """The folder a pack lies in, or the one it would go to."""
    every = [place / name for place in places()]
    return next((place for place in every if place.is_dir()), every[0] if os.environ.get("SHOW_PACKS") else every[-1])


def lacking(name, only=()):
    """The files of a pack that aren't here, or aren't as large as they should be. only: just those whose names begin with one of these."""
    folder = home(name)
    return [path for path, file in wanted(name, only).items() if not (folder / path).is_file() or (folder / path).stat().st_size != file["bytes"]]


def wanted(name, only=()):
    files = known()[name]["files"]
    return {path: file for path, file in files.items() if not only or any(path == one or path.startswith(one.rstrip("/") + "/") for one in only)}


def told(name):
    """One pack in a line or two: what it's for, how large it is, where it's from, its licence, and how much of it is here."""
    pack, lost = known()[name], lacking(name)
    whole = sum(file["bytes"] for file in pack["files"].values())
    here = "here, all of it" if not lost else f"{len(pack['files']) - len(lost)} of {len(pack['files'])} files here" if len(lost) < len(pack["files"]) else "not here"
    return f"{name}: {pack['says']}. {size(whole)} from {pack['source']}, {pack['licence']}. {here}" + (f", in {home(name)}" if len(lost) < len(pack["files"]) else "")


def size(many):
    return f"{many / 1e9:.1f} GB" if many >= 1e9 else f"{max(many / 1e6, 0.1):.{0 if many >= 1e7 else 1}f} MB"


def get(name, yes, tell, only=()):
    """Fetches what's missing of a pack, once somebody has said yes to its size, its source and its licence. Gives back whether all of it is here."""
    if name not in known():
        raise ValueError(f"no pack is called {name!r}. " + (f"There are: {', '.join(known())}" if known() else "There are none yet"))
    pack, lost, folder = known()[name], lacking(name, only), home(name)
    if not lost:
        tell(f"{name}: all of it is here, in {folder}")
        return True
    files = wanted(name, only)
    much = sum(files[path]["bytes"] for path in lost)
    tell(f"{name}: {pack['says']}. {len(lost)} files, {size(much)}, from {pack['source']} ({pack['page']}), {pack['licence']}. They would go in {folder}")
    if not yes:
        tell(f"Nothing was fetched. Whoever this computer belongs to decides that. With their yes: --get {name} --yes")
        return False
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder).free < much * 1.1 + 5e8:
        raise ValueError(f"{name}: {size(much)} won't fit. Only {size(shutil.disk_usage(folder).free)} is free where {folder} is")
    stop, done, lock = threading.Event(), [0, 0], threading.Lock()

    def one(path):
        if stop.is_set():
            return None
        fault = fetched(files[path], folder / path, stop)
        with lock:
            done[0] += files[path]["bytes"]
            if done[0] * 5 // much > done[1]:
                done[1] = done[0] * 5 // much
                tell(f"  {size(done[0])} of {size(much)}")
        return fault and f"{path}: {fault}"

    pool = ThreadPoolExecutor(6)
    try:
        faults = [fault for fault in pool.map(one, lost) if fault]
    finally:  # stopped or not, no half file stays
        stop.set()
        pool.shutdown(cancel_futures=True)
    for fault in faults[:8]:
        tell(f"  {fault}")
    tell(f"{name}: {len(lost) - len(faults)} files came and are what they should be" + (f", {len(faults)} aren't here yet. Run the same again for those" if faults else ""))
    return not faults


def fetched(file, path, stop):
    """Gets one file, and lets it take its place only if its size and its checksum are right. Gives back what's wrong, if anything."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part, seen, many = path.with_name(path.name + ".part"), hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(urllib.request.Request(file["url"], headers={"User-Agent": "show-models"}), timeout=60) as source, open(part, "wb") as out:
            while block := source.read(1 << 18):
                many += len(block)
                if stop.is_set() or many > file["bytes"]:
                    break
                out.write(block)
                seen.update(block)
        if many != file["bytes"] or seen.hexdigest() != file["sha256"]:
            return "not the file it should be, so it was left out"
        os.replace(part, path)
        return None
    except (OSError, ValueError) as error:
        return f"didn't come: {error}"
    finally:
        part.unlink(missing_ok=True)


def checked(name):
    """The files of a pack whose contents aren't what they should be. This reads all of it."""
    folder, wrong = home(name), []
    for path, file in known()[name]["files"].items():
        seen = hashlib.sha256()
        try:
            with open(folder / path, "rb") as held:
                while block := held.read(1 << 20):
                    seen.update(block)
        except OSError:
            continue  # lacking() has those
        if seen.hexdigest() != file["sha256"]:
            wrong.append(path)
    return wrong
