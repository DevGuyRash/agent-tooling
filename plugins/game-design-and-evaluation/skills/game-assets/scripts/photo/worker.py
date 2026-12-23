"""What Blender is started with: does one job after the other, each a line of JSON that it's handed, and says line by line how it goes."""
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bpy  # noqa: E402

from photo import chance, say, taking, upright  # noqa: E402
import own  # noqa: E402
import scene  # noqa: E402


def why(error):
    """An error the way somebody can use it: what these commands raise is written to be read, and anything else needs its place too. Where it comes out of a file of somebody's own, that's the last line in there."""
    steps, folder = traceback.extract_tb(error.__traceback__), os.environ.get(own.HERE)
    theirs = [step for step in steps if folder and step.filename.startswith(folder)]
    readable = type(error).__name__ in ("Problem", "Nothing") or isinstance(error, (ValueError, FileNotFoundError)) and str(error)
    said, last = str(error) if readable else f"{type(error).__name__}: {scene.plainly(error)}", (theirs or steps)[-1]
    return said if readable and not theirs else f"{said} ({Path(last.filename).name}, line {last.lineno})"


def function(by):
    """A function by its name, as "looks.atlas:island"."""
    module, _, name = by.partition(":")
    return getattr(importlib.import_module(module), name)


def read(job):
    """Reads one model after the other, with its colours, and looks up which side of it the picture shows that it was made from."""
    from photo import matching, seeing
    from photo.reading import read
    import rigs

    for one in job["models"]:
        try:
            model, told = read(one["file"], job["names"], job["imperial"], one["picture"])
            for by in job["reads"]:
                told[by.partition(":")[2]] = function(by)(model)
                model.pose()
            told["side"] = [float(angle) for angle in rigs.side(seeing.places(model))] if one["side"] else None
            told["colours"] = seeing.colours(model)
            told["pictured"] = matching.shown(model, one["picture"]) if one["picture"] else []
            Path(one["out"]).write_text(json.dumps(told), encoding="utf-8")
            say("read", file=one["file"], done=one["out"])
        except Exception as error:  # one file that can't be opened leaves the others their turn
            say("failed", file=one["file"], why=why(error))


def outside(job):
    """Opens one model after the other, only to say what it names outside its own folder: what it doesn't get, and what it wears all the same."""
    import belongings

    for file in job["models"]:
        try:
            scene.load(Path(file))
            say("outside", file=file, strangers=list(belongings.strangers), borrowed=belongings.borrowed(file))
        except Exception as error:
            say("failed", file=file, why=why(error))


def take(job):
    """Takes pictures of one model after the other."""
    from photo import Scene, Shot
    from photo.reading import Opened
    from photo.scenes import Staged
    from photo.taking import Set, renderer

    def drawn(model, shot, dots, path):
        """An Art, which somebody's own function draws."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        opened = Opened(model) if model else None
        function(shot["by"])(opened, str(path), dots, job["quality"], renderer(job["engine"]), **shot["told"])
        if not path.is_file():
            raise RuntimeError(f"{shot['by']} drew nothing")

    for some in job["models"]:
        try:
            room = None  # a model on its floor, for as many shots of it as there are
            for one in some["shots"]:
                paths = [Path(one[name]) if one.get(name) else None for name in ("path", "shade")]
                rough = [path and path.with_name(f".{path.name}") for path in paths]  # a picture is there when it's whole, whatever happens in between
                try:
                    if one["kind"] == "Art":
                        room = drawn(some["model"], one["shot"], one["dots"], rough[0])
                    elif one["kind"] == "Scene":  # each has a world of its own, so it begins with the model as it came
                        room = Staged(Opened(some["model"]), job["quality"], job["engine"])
                        room.take(Scene(**one["shot"]), one["dots"], rough[0], [job["rigged"][file] for file in one["shot"]["among"]], [(name, job["plain"][file]) for name, file in one["shot"]["others"]])
                    else:
                        room = room or Set(Opened(some["model"]), job["quality"], job["engine"])
                        room.take(Shot(**{**one["shot"], "frame": tuple(one["shot"]["frame"])}), one["dots"], *rough)
                    if room:
                        say("engine", name=room.engine, notes=room.notes)
                    for path, made in zip(paths, rough):
                        if path:
                            made.replace(path)
                            say("took", done=str(path))
                finally:
                    for made in rough:
                        if made:
                            made.unlink(missing_ok=True)
        except Exception as error:
            say("failed", file=some["model"], why=why(error))


def film(job):
    """Takes some of the pictures of a film."""
    from types import SimpleNamespace

    from photo import filming, moments
    from photo.reading import Opened

    told = job["film"]
    if "marks" in told:
        told["marks"] = [SimpleNamespace(**mark) for mark in told["marks"]]
    shoot = moments.shown if "moments" in told else filming.turning if "marks" in told else filming.staged
    shoot(Opened(told["model"]), told, job["frames"], Path(job["folder"]), job["quality"], job["engine"], lambda i, notes=(): say("took", done=i, notes=list(notes)))


def rig(job):
    """Keeps what the rigs see of models, each standing as it does when its picture is taken."""
    from photo.reading import Opened
    import rigs

    for one in job["models"]:
        try:
            model = Opened(one["file"])
            model.to_the_middle()
            rigs.keep(rigs.read(model.showing(), model.path.stem, True), one["out"])
            say("rigged", done=one["out"])
        except Exception as error:
            say("failed", file=one["file"], why=why(error))


def cut(job):
    """Puts the pictures of a film together."""
    from photo import filming

    filming.cut(job["folder"], job["many"], job["fps"], *job["dots"], job["out"])


def paint(job):
    """Paints a page."""
    from types import SimpleNamespace

    from paper.paint import paint

    marks = [SimpleNamespace(**mark) for mark in json.loads(Path(job["marks"]).read_text(encoding="utf-8"))]
    for cut, out, notes in job["sheets"]:
        say("painted", size=paint(marks, job["wide"], job["tall"], job["scale"], out, cut, notes))


def call(job):
    """Runs a function out of one of these files, and says what it gives back."""
    say("gave", what=function(job["by"])(job["files"], **job["kept"]))


def about(job):
    """What this Blender is, and then what it draws with, since some end over that question."""
    from photo.taking import renderer

    say("about", version=list(bpy.app.version))
    engine = renderer(job["engine"])
    cards = [one.name for one in bpy.context.preferences.addons["cycles"].preferences.devices if one.use] if engine == "gpu" else []
    say("about", engine=engine, card=", ".join(dict.fromkeys(cards)))


def quick(job):
    """Whether it can draw the way a game does."""
    say("quick", quick=taking.like_a_game())


def hand(job):
    """Writes a model as a game file that looks and moves as it does here."""
    from photo.handing import hand
    from photo.reading import Opened

    say("handed", left=hand(Opened(job["model"]), Path(job["out"])))


def press(job):
    """Makes pictures ready for a browser."""
    from paper.paint import pressed

    for want in job["wants"]:
        pressed(want)


def memory():
    """The most this Blender has held so far, in bytes, or 0 where that can't be told."""
    try:
        import resource
    except ImportError:
        return 0
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


JOBS = {"read": read, "outside": outside, "take": take, "call": call, "film": film, "rig": rig, "cut": cut, "paint": paint, "press": press, "hand": hand, "about": about, "quick": quick}

if __name__ == "__main__":
    own.join()
    for line in sys.stdin:
        asked = json.loads(line)
        if not asked:  # that was all
            break
        scene.TURNED = {file: upright.turn(side) for file, side in asked["up"].items()}
        try:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            chance.start(asked["seed"])
            taking.ASKED = asked["asked"]
            JOBS[asked["kind"]](asked)
        except Exception as error:
            say("failed", file=asked.get("model", ""), why=why(error))
            if asked["trace"]:
                traceback.print_exc()
        say("end", memory=memory())
    else:  # whoever started this is gone without a word, so nobody else will clear up
        shutil.rmtree(sys.argv[-1], ignore_errors=True)
