#!/usr/bin/env python3
"""Make the picture to show people: a large portrait, every side and the numbers, on one page.

  show.py Fox.glb -o fox.png                                       one model on its own, or the light copy of it if it's heavy for a game
  show.py old.glb new.glb -o rescue.png --names Before After       two or more side by side, turned to face the same way
  show.py a.glb b.glb -o two.png --model Opus Astra --effort high  which AI model made each, and how hard it thought
  show.py old.blend new.blend -o fox.png --copies master           the heavy originals only, for one model or several
  show.py Fox.blend -o fox.png --copies both                       a master beside its game copy
  show.py old.glb new.glb -o fox.png --all                         that page, and fox-master-vs-game.png and fox-master.png of the last one
  show.py Fox.glb -o fox.png --words "make me a fox" --picture design.png      what was asked for, across the top
  show.py a.glb b.glb -o two.png --picture a.png b.png             or one for each model, above its own
  show.py Fox.glb -o plain.png --photo                             any of these without the page around it. One model has nothing written on it,
                                                                   and several or a master have a small label in the corner
  show.py Fox.glb -o fox.png --for crowd --on phone                judge its numbers as one of many on a phone
  show.py a.glb b.glb c.glb d.glb e.glb f.glb -o six.png           as many as you like. Past four they go on in rows, or past --columns
  show.py design.png Fox.blend game/Fox.glb -o match.png --photo --big "" front front      the picture to match beside the model from the same side
  show.py a1.png a2.glb b1.png b2.glb -o grid.png --photo --columns 2 --across Design Model --down "The fox" "The crate"
                                                                   a grid of pictures, with a heading over each column and a caption over each row
  show.py Fox.glb -o fox.png --look ember                          the whole page in another look: its ground, its panels and what its pictures stand on
  show.py Fox.glb -o fox.png --shots front back "its paint alone" "its outline"      only these small pictures, in this order. --help lists them all
  show.py Fox.glb -o fox.png --ground porcelain                    another ground under the pictures alone, by name or as a colour like "#101418"

The numbers come from the files. Each runs from green, light work for the machine, to red, heavy. It shows the six that matter most for
what the file is, so a creature shows its bones and a barrel its materials.
Opens .blend .glb .fbx .obj and so on, and flat pictures too.
Needs Blender on PATH, or BLENDER set to its executable.
"""
import argparse
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import game
import look
import looks
import stats


ENDS = "master", "master-vs-game"
PORTRAITS = "", "studio", "camera", *stats.SIDES  # what --big takes besides a picture of your own


def beside(page, end):
    """Where a picture that goes with a page is written."""
    return str(Path(page).with_name(f"{Path(page).stem}-{end}.png"))


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", metavar="FILE")
    p.add_argument("-o", "--out", required=True, metavar="PAGE.png")
    p.add_argument("--names", nargs="+", default=[], metavar="NAME", help="a heading for each, its file's name unless you say")
    p.add_argument("--model", nargs="+", default=[], metavar="NAME", help="the AI model that made it, one for all or one for each, such as 'GPT-6.3 Astra'")
    p.add_argument("--effort", nargs="+", default=[], metavar="LEVEL", help="the reasoning effort it worked at, as medium or 25, one for all or one for each")
    p.add_argument("--under", nargs="+", default=[], metavar="TEXT", help="more to say under each heading, after the model and its effort")
    p.add_argument("--stats", metavar="NAMES", help=f"which numbers, up to {stats.MOST}, as triangles,draws,file. There are: {', '.join(stats.STATS)}")
    p.add_argument("--for", dest="roles", nargs="+", default=[], choices=stats.ROLES, help="what it's for, one for all or one for each, judged by its size and bones unless you say. A master isn't judged, and the rest are compared with it")
    p.add_argument("--copies", choices=("master", "both"), help="master shows only the heavy originals. Where you give a game copy, the original it was made from takes its place. both puts one model's master beside its game copy, which gets made if it isn't there")
    p.add_argument("--all", action="store_true", help="besides the picture you ask for, make two more of the last file: its master beside its game copy, and its master alone")
    p.add_argument("--on", dest="target", choices=stats.LIMITS, default="pc", help="the machine it has to run on, a PC or console unless you say")
    size = p.add_mutually_exclusive_group()
    size.add_argument("--short", action="store_true", help="only the large pictures and the numbers")
    size.add_argument("--photo", action="store_true", help="only the large picture of each model, side by side, without the page around them. Goes with --names, --copies and --all")
    p.add_argument("--as-is", action="store_true", help="show the file you give even if it's heavy for a game, without making a light copy of it")
    p.add_argument("--units", choices=("metric", "imperial"), default="metric")
    p.add_argument("--facts", nargs="+", default=[], metavar="TEXT", help="numbers of your own for each, as 'Time to make=8 min;Cost=$2'")
    p.add_argument("--notes", nargs="+", default=[], metavar="TEXT", help="for a flat picture: what to say where its other sides would be")
    p.add_argument("--big", nargs="+", default=[], metavar="PICTURE", help="use these as the large pictures. 'camera' looks through the file's own camera in its own light, which suits a place. 'studio' is the usual one. "
                   f"A side shows the model straight from there, to hold beside a drawing of that side: {', '.join(stats.SIDES)}")
    p.add_argument("--columns", type=int, metavar="N", help="how many stand side by side before the next row begins. Four at most unless you say")
    p.add_argument("--shots", nargs="+", metavar="NAME", help=f"which small pictures a page shows, in order. Sides: {', '.join(stats.ANGLES)}. "
                   f"Closer looks: {', '.join(stats.CLOSER)}. Unless you say: every side, beside a person, moving or else without colour, and its triangles")
    p.add_argument("--look", choices=looks.LOOKS, default="night", help="what the whole page wears: the ground of the page, its panels and letters, and the ground its pictures stand on")
    p.add_argument("--ground", default="", metavar="NAME", help=f"what the pictures stand on, where the look's own doesn't suit: {', '.join(looks.GROUNDS)}, or a plain colour as '#101418'")
    p.add_argument("--across", nargs="+", default=[], metavar="TEXT", help="with --photo: a heading over each column")
    p.add_argument("--down", nargs="+", default=[], metavar="TEXT", help="with --photo: a caption over each row, such as what the row is there to show")
    p.add_argument("--words", nargs="+", default=[], metavar="TEXT", help="what was asked for. One goes across the top, one for each file goes above its own")
    p.add_argument("--picture", nargs="+", default=[], metavar="PICTURE", help="the reference or the design, one for all or one for each file")
    p.add_argument("--caption", default="the picture to match", metavar="TEXT", help="what that picture is, when it isn't the one to match, such as 'the design, painted first'")
    args = p.parse_args(argv)
    many = len(args.files)
    if args.copies == "both" and many > 1:
        p.error("--copies both takes one model")
    if args.copies == "both" and args.names:
        p.error("--copies both labels the master and game copy. Leave --names out")
    if args.all and args.copies:
        p.error("--all already makes those")
    if args.copies == "master" and args.roles:
        p.error("--copies master already says what they're for, so leave --for out")
    for option, given in (("words", args.words), ("picture", args.picture), ("for", args.roles), ("model", args.model), ("effort", args.effort)):
        if len(given) not in (0, 1, many):
            p.error(f"--{option} takes one for all of them or one for each, so 1 or {many}")
    for option in ("names", "under", "facts", "notes", "big"):
        if len(getattr(args, option)) > many:
            p.error(f"--{option} has more entries than there are files")
        setattr(args, option, getattr(args, option) + [""] * (many - len(getattr(args, option))))
    if args.columns is not None and args.columns < 1:
        p.error("--columns takes 1 or more")
    for name in args.shots or ():
        if name not in stats.ANGLES and name not in stats.CLOSER:
            p.error(f"--shots {name}: no such picture. Sides: {', '.join(stats.ANGLES)}. Closer looks: {', '.join(stats.CLOSER)}")
    if args.shots and len(set(args.shots)) < len(args.shots):
        p.error("--shots: " + next(name for name in args.shots if args.shots.count(name) > 1) + " is asked for twice")
    if args.shots and (args.short or args.photo):
        p.error("--shots chooses the small pictures of a page, which --short and --photo leave out")
    plain = args.ground.startswith("#") and len(args.ground) == 7 and all(c in "0123456789abcdefABCDEF" for c in args.ground[1:])
    if args.ground and args.ground not in looks.GROUNDS and not plain:
        p.error(f"--ground {args.ground}: no such ground. There are: {', '.join(looks.GROUNDS)}, or a plain colour as '#101418'")
    rows = stats.rows_of(2 if args.copies == "both" else many, args.columns)  # a master and its game copy are two pictures of one file
    if (args.across or args.down) and not args.photo:
        p.error("--across and --down head the columns and rows of pictures, so they go with --photo")
    for option, given, most in (("across", args.across, max(rows)), ("down", args.down, len(rows))):
        if len(given) > most:
            p.error(f"--{option} has {len(given)} entries for {most} {'columns' if option == 'across' else 'rows'}")
    if (args.all or args.copies == "both") and args.big[-1] not in PORTRAITS:
        p.error("a master and game copy need separate portraits. Use --big studio, --big camera or a side of it, such as --big front")
    for file, big in zip(args.files, args.big):
        if big in stats.SIDES and Path(file).suffix.lower() in look.PICTURES:
            p.error(f"{file}: a flat picture has no {big}. Give --big \"\" for it")
    models, efforts = (given * (many if len(given) == 1 else 1) or [""] * many for given in (args.model, args.effort))
    efforts = [f"effort {effort}" if effort.isdigit() else f"{effort} effort" if effort else "" for effort in efforts]
    args.under = [", ".join(filter(None, line)) for line in zip(models, efforts, args.under)]
    args.files = [str(Path(entry).absolute()) for entry in args.files]
    for b in args.big:
        if b not in PORTRAITS and not Path(b).is_file():
            p.error(f"--big {b}: no such picture, and no side of a model. The sides are: {', '.join(stats.SIDES)}")
    args.big = [b if b in PORTRAITS else str(Path(b).absolute()) for b in args.big]
    args.picture = [str(Path(path).absolute()) for path in args.picture]
    read = args.files + [b for b in args.big if b not in PORTRAITS] + args.picture
    for path in read:
        if not Path(path).is_file():
            p.error(f"{path}: no such file")
        if Path(path).suffix.lower() not in (*look.FORMATS.split(), *look.PICTURES):
            p.error(f"{path}: give a 3D file ({look.FORMATS}) or a picture")
    args.stats = args.stats.split(",") if args.stats else None
    if args.stats and (len(args.stats) > stats.MOST or any(name not in stats.STATS for name in args.stats)):
        p.error(f"--stats takes up to {stats.MOST} of {', '.join(stats.STATS)}")
    if Path(args.out).suffix.lower() != ".png":
        p.error("the page ends in .png")
    if args.copies or args.all:
        for file in args.files[-1:] if args.all else args.files:
            if Path(file).suffix.lower() in look.PICTURES:
                p.error(f"{file}: a flat picture has no master and no game copy")
    args.read, args.original = read, None
    # What the viewer's studio asks for.
    args.engine, args.width, args.style, args.view, args.stand, args.to_paint = "auto", 900, "color", None, None, False
    return args


def made(model):
    """What game.py wrote down about a copy it made, or nothing for any other file."""
    try:
        told = json.loads(model.with_suffix(".json").read_text(encoding="utf-8"))
        return told if told["files"][0]["file"] == model.name else None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def current(folder, origin):
    """The recorded master and every file it depended on are still the same."""
    files = origin.get("files")
    return isinstance(files, dict) and origin["model"] in files and all(
        (folder / path).is_file() and look.fingerprint(folder / path) == mark for path, mark in files.items()
    )


def original(model, read):
    """The heavy original a game copy was made from, or the file itself where game.py didn't make it."""
    told = made(model)
    if not told:
        return model
    origin = told.get("made_from")
    if not isinstance(origin, dict) or not isinstance(origin.get("model"), str):
        raise FileNotFoundError(f"{model} is a game copy, and an older game.py didn't note what it was made from. Give that file")
    if "only" in origin.get("asked", []):
        raise RuntimeError(f"{model} contains only part of its master. Rebuild the game copy without --only to compare them")
    source = (model.parent / origin["model"]).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"{model} was made from {source}, which isn't there any more. Give the file it's called now")
    if source.suffix.lower() not in look.FORMATS.split():
        raise RuntimeError(f"{source}: give a 3D master ({look.FORMATS})")
    if not current(model.parent, origin):
        raise RuntimeError(f"{model}: the master or one of its files no longer matches. Give the original master or rebuild the game copy")
    read.extend(str(model.parent / path) for path in origin["files"])
    return source


def room(model, theirs):
    """Where the light copy of a model goes, and whether it's there and still true. Nobody asked for it, so it only ever takes the place of one made here of the same model, that nobody has touched since and theirs, the files being read, has none of."""
    for k in itertools.count(1):
        copy = model.parent / ("game" if k == 1 else f"game-{k}") / (model.stem + ".glb")
        if not copy.parent.exists() and not copy.parent.is_symlink():
            return copy, False
        origin, there = (made(copy) or {}).get("made_from"), [Path(path) for path in game.outputs(copy.parent, model.stem) if os.path.exists(path)]
        if not origin or copy not in there or (copy.parent / origin["model"]).resolve() != model.resolve():
            continue
        if any(path.stat().st_mtime > copy.with_suffix(".json").stat().st_mtime for path in there):
            continue
        if "only" not in origin["asked"] and current(copy.parent, origin):
            return copy, True
        if not origin["asked"] and not any(os.path.samefile(path, one) for path in there for one in theirs):
            return copy, False


def light(model, why, theirs):
    """The copy of a heavy model that a game loads, made now unless it's there, and what to say about it. The model itself where that copy doesn't look or move the same."""
    copy, ready = room(model, theirs)
    if not ready:
        print(f"{why}. Making the light copy a game loads, in a minute or two", flush=True)
        done = subprocess.run([sys.executable, Path(__file__).with_name("game.py"), model, "-o", copy.parent], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if done.returncode:
            return model, "this is the file you gave. No game copy could be made of it: " + (done.stdout.strip().splitlines() or ["?"])[-2:][0]
    told = made(copy)
    if told["faults"]:
        return model, "this is the file you gave, because the game copy isn't the same yet:\n" + "\n".join(f"  {fault}" for fault in told["faults"])
    heavy, files = told["master"], told["files"]
    return copy, (f"this is {os.path.relpath(copy)}, the copy for the game: {files[0]['triangles']:,} triangles, down from {heavy['triangles']:,}, drawn in {told['draws']} where yours takes {heavy['draws']:,}. "
                  f"Beside it are {len(files) - 1} lighter ones for far away and a shape to bump into. Hand those over with your own file. --as-is shows yours")


def about(args, files, roles, out):
    """The same request about the last model alone, or about its master and its game copy."""
    again, n = argparse.Namespace(**vars(args)), len(files)
    again.files, again.roles, again.out, again.names = [str(file) for file in files], roles, out, args.names if len(args.files) == n == 1 else [""] * n
    again.copies = "both" if n > 1 else "master"
    for option in "under", "facts", "notes", "big":
        setattr(again, option, getattr(args, option)[-1:] * n)
    again.words, again.picture, again.original = args.words[-1:], args.picture[-1:], None
    again.across, again.down, again.columns = [], [], None  # those arrange the picture that was asked for
    return again


def both(args, heavy, given, out):
    """A master beside the copy a game loads, made now if it's missing."""
    role = args.roles[-1] if args.roles else ""
    copy = given
    if heavy == given:
        copy, note = light(heavy, f"{heavy.name} is shown beside its game copy", args.read)
        if copy == heavy:
            raise RuntimeError(f"no page with a master beside its game copy, {note}")
    return about(args, [heavy, copy], ["master", "" if role == "master" else role], out)


def requests(args):
    """What to draw: the page asked for, then the pictures that go with it."""
    given = Path(args.files[-1])
    if args.copies == "master":
        args.files, args.roles = [str(original(Path(file), args.read)) for file in args.files], ["master"]
    if args.all or args.copies == "both":
        heavy = original(given, args.read)
    look.unharmed(args.read, [args.out] + [beside(args.out, end) for end in ENDS if args.all])
    if args.copies == "both":
        pair = both(args, heavy, given, args.out)
        pair.across, pair.down, pair.columns = args.across, args.down, args.columns  # this pair is the picture that was asked for
        yield pair
        return
    yield args
    if args.all:
        alone, pair = (beside(args.out, end) for end in ENDS)
        yield about(args, [heavy], ["master"], alone)
        yield both(args, heavy, given, pair)


def draw(args):
    """One page, and what to say about it."""
    note = ""
    args.lighten = len(args.files) == 1 and not (args.as_is or args.photo or args.roles == ["master"])
    args.rows = stats.rows_of(len(args.files), args.columns)  # how many of these go in each row
    with tempfile.TemporaryDirectory(prefix="show-") as work:
        text = look.run_blender(args, Path(work), "page.py")
        if text.startswith(stats.HEAVY):
            args.original = args.files[0]
            chosen, note = light(Path(args.original), text.strip(), args.read)
            args.files, args.lighten = [str(chosen)], False
            look.unharmed(args.files, [args.out])
            text = look.run_blender(args, Path(work), "page.py")
        look.publish(Path(work, "page.png"), Path(args.out).absolute())
    return text + (note and note + "\n") + f"picture: {os.path.abspath(args.out)}"


def main(argv):
    try:
        for request in requests(parse(argv)):
            print(draw(request), flush=True)
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
