"""Looks a model over once for everybody who has to know what it's like. A film goes round it and up close to whatever matters. For whoever reads pictures and doesn't watch films, the
moments that show most are on sheets, each with its number, its time, what it shows and why that's worth a look. All of it stays in a folder beside the model, so the next one who asks
has it at once, for as long as the model stays the same. Two versions of a model go through the same film, picture beside picture. Plain Python."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import tempfile

try:
    import fcntl
except ImportError:  # Windows, where two who ask at the same moment both do the work
    fcntl = None

import asking
from belongings import left_out, unchanged, way
import laying
from making import Making, shorter, weight
from photo.work import Trouble, Works, written
from rigs.setups import MOVING, WHOLE
import revisions
import signing

LIGHT = "inspection"  # the set-up of the rigs that says where the camera is at each moment, and why
DOTS, LARGE = 960, 1600  # how wide a picture is, on a sheet and in the film, and one that's asked for by its number
SHEET, TOLD, SAID = "sheet.png", "inspected.json", 6  # the first sheet, what's to be known about it for programs, and how many of the places that were left out are said aloud


def inspect(args, models, options, tell):
    """Makes it, or says where it lies."""
    options = dict(options, parts=["inspection"], stages=[], light=options["light"] or LIGHT, eyes=options["eyes"] or "agent", numbers=["triangles"])
    options["look"] = "survey" if options["look"] == "auto" else options["look"]
    ask = asking.asked(models, options)
    if not 0 < len(ask.models) < 3 or any(model.flat for model in ask.models):
        raise Trouble("--inspect takes one model, or two versions of one to see them side by side")
    marked = lambda out, sheet=1: signing.mark([model.file for model in ask.models], out, sheet=sheet)
    home = Path(args.out[0]).absolute() if args.out else beside(ask.models, marked)
    if home.is_file() or home.suffix.lower() in (".png", ".html", ".mp4"):
        raise Trouble(f"--inspect puts several files in a folder, so give -o a folder and not {home.name}")
    # Another version of these commands may go another way, and the sheets show the models in the order they were named, with those names.
    asked = dict(json.loads(asking.written_down(models, options, home, "")), code=written("rigs", "photo", "gde/door.py", "inspecting.py", "figures/inspection.py"))
    with one_at_a_time(home, tell):
        was = {} if args.fresh else kept(home, ask, asked)
        if args.frames or not was or args.film and not was["film"]:
            for name in [] if args.frames else [SHEET, TOLD, *films(ask.models) * args.film]:
                if signing.theirs(home / name):
                    raise Trouble(signing.stays(home / name))
            with tempfile.TemporaryDirectory(prefix="show-") as scratch, Works(Path(scratch), Path(scratch), options["quality"], options["engine"], args.jobs, tell, args.fresh, args.trace, options["seed"]) as works:
                was = look_over(home, Making(ask, works, options, marked, tell), args, was)
                if args.frames:
                    return
            told = dict(made=marked(home / TOLD), **was, asked=asked, files={way(model.file, home): model.told["made_of"] for model in ask.models})
            signing.note(json.dumps(told, indent=1, ensure_ascii=False), home / TOLD)
        else:  # nothing was read this time, so nobody has said it yet
            for name, names in was["without"]:
                tell(left_out(name, names))
        said(home, was, tell)


def look_over(home, made, args, was):
    """Has it all made. Gives back what's to be known about it: its sheets, its film, its moments and what was left out."""
    ask, works, options = made.ask, made.works, made.options
    made.meet()
    if len(ask.models) > 1:
        ask.among = tuple(model.file for model in ask.models)
    told = [laying.film(ask, model, options["seconds"], options["fps"], LARGE if args.frames else DOTS, works) for model in ask.models]
    beats, left = told[0]["beats"], told[0]["left"]
    if args.frames:
        lost = [str(i) for i in args.frames if not 1 <= i <= told[0]["frames"]]
        if lost:
            raise Trouble(f"--frames {' '.join(lost)}: this film has pictures 1 to {told[0]['frames']}")
        beats, ask.columns = [next(((name, why, first, last, i) for name, why, first, last, _ in beats if first <= i <= last), ("", "", i, i, i)) for i in args.frames], 1
    places = [works.frames(one, [best - 1 for *_, best in beats]) for one in told]
    kinds = ["" for _ in beats] if args.frames else grouped(why for _, why, *_ in beats)  # those that somebody asked for stay in their order
    ask.inspected = [dict(number=best, at=(best - 1) / options["fps"], name=name, why=why, kind=kind, pictures=[str(place / f"{best - 1:05d}.png") for place in places]) for (name, why, _, _, best), kind in zip(beats, kinds)]
    sheet = home / (f"frame{'s' * (len(args.frames) > 1)}-{'-'.join(map(str, args.frames))}.png" if args.frames else SHEET)
    sheets = made.picture(laying.lay(ask), made.wide, sheet)
    filmed = list(was.get("film", ()))
    for one, name in zip(told, films(ask.models) if args.film and not args.frames else ()):
        works.film(one, works.scratch / name)
        signing.on_film(works.scratch / name, made.marked(home / name))
        signing.put(works.scratch / name, home / name)
        filmed.append(name)
    return dict(sheets=[one.name for one in sheets], film=filmed, frames=told[0]["frames"], seconds=told[0]["seconds"], moments=[{key: value for key, value in one.items() if key != "pictures"} for one in ask.inspected],
                left=[list(one) for one in left], without=[[model.name, model.told["aside"]] for model in ask.models if model.told["aside"]])


def grouped(reasons):
    """Which group of the sheet each moment belongs to, by the reason the camera gave. Once the model has begun to move, whatever is seen from close by is part of a movement."""
    found = []
    for why in reasons:
        found.append(MOVING if MOVING in found or why.startswith(MOVING) else WHOLE if why.startswith(WHOLE) else "")
    return found


def beside(models, marked):
    """The folder it goes to unless somebody names one. What was made of other models there stays."""
    first = revisions.beside(models[-1].file).with_name("-and-".join(revisions.beside(model.file).stem for model in models) + "-inspected")
    home, k = first, 2
    while signing.read(home / TOLD) and signing.taken(home / TOLD, marked(home / TOLD)):
        home, k = first.with_name(f"{first.name}-{k}"), k + 1
    return home


def films(models):
    """What the film of each is called. Two versions are called what the sheets call them, since their files may have the same name."""
    names = ["film-" + ("-".join(re.findall(r"\w+", model.name.lower())) or "model") for model in models]
    return ["film.mp4"] if len(models) == 1 else [f"{name}{f'-{i}' * (names.count(name) > 1)}.mp4" for i, name in enumerate(names, 1)]


@contextmanager
def one_at_a_time(home, tell):
    """Lets only one at a time do the work in a folder. Whoever comes second waits, and then finds it done. Where nothing came of it, no empty folder stays behind."""
    home.mkdir(parents=True, exist_ok=True)
    held = os.open(home, os.O_RDONLY) if fcntl else None
    try:
        if fcntl:
            try:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                tell("somebody is looking it over already, so this waits for what comes of it")
                fcntl.flock(held, fcntl.LOCK_EX)
            home.mkdir(parents=True, exist_ok=True)  # whoever had it before may have taken it away
        yield
    finally:
        if home.is_dir() and not any(home.iterdir()):
            home.rmdir()
        if fcntl:
            os.close(held)


def kept(home, ask, asked):
    """What was made before, if it's all there and still true, and else nothing."""
    try:
        was = json.loads((home / TOLD).read_text(encoding="utf-8"))
        was.pop("made", None)
        same = was["asked"] == asked and all(unchanged(model.file, was["files"][way(model.file, home)]) for model in ask.models)
        return was if same and all((home / name).is_file() for name in (*was["sheets"], *was["film"])) else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):  # nobody has looked it over yet, or this was written some other way
        return {}


def said(home, was, tell):
    sheets, shown = [shorter(home / name) for name in was["sheets"]], was["moments"]
    tell(f"{len(shown)} moments, on {', '.join(sheets)}. --frames {shown[len(shown) // 2]['number']} shows one of them large")
    for name, why, because in was["left"][:SAID]:
        tell(f"not looked at: {name}, because {because}")
    if len(was["left"]) > SAID:
        tell(f"and {len(was['left']) - SAID} more places, all of them in {shorter(home / TOLD)}")
    films = [f"{shorter(home / name)}, {weight(home / name)}" for name in was["film"]]
    tell(f"film of {was['seconds']:.3g} s: " + (", ".join(films) if films else "--film makes it, which takes minutes"))
