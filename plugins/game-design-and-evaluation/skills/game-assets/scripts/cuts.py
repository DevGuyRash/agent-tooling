#!/usr/bin/env python3
"""Cut through one model or lay versions over each other, in world millimetres.

  python3 cuts.py old.glb new.glb              through the largest sampled surface gap
  python3 cuts.py case.blend --part hinge      a broad cut through the hinge and its neighbours
  python3 cuts.py A=a.obj B=b.obj --plane z=4  level, 4 mm above world zero
  python3 cuts.py case.blend --plane 1,1,0 --mark 12 8 0 --radius 5

What stayed is grey, what's new red and what's gone yellow. The sheet shows the
cut in a frame that is its ruler, the whole model from three sides, redder where
it moved further, and each place that changed up close with its gap measured.
The numbers it prints are crossings along the two lines through the cross and
the spaces between them, including open surfaces. Versions stay where their
files put them.

  python3 cuts.py old.glb new.glb --along handle      a row of cuts across it, from one end to the other
  python3 cuts.py old.glb new.glb --along "0,0,5 40,0,8 60,10,8" --count 15
  python3 cuts.py old.glb new.glb --bare              only the cuts and their rulers, close together
  python3 cuts.py old.glb new.glb --stats             only the numbers, without a picture
  python3 cuts.py a.glb b.glb c.glb --first --within 0 8 4 5 --stats gap
  python3 cuts.py old.glb new.glb --only 0 8 4 5 --above .1 --stats
  python3 cuts.py case.blend --between lid rim          where two parts touch, gape or run into each other
  python3 cuts.py old.glb new.glb --stats gap places  only those
"""
import argparse
import math
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import asking
import look
import revisions
import run
import signing
from typed import Reader

MOST = 6  # versions on one sheet
STATS = "gap", "area", "places", "along", "cut", "spans", "crossings"


def plane(text):
    axis, sep, offset = text.lower().partition("=")
    try:
        normal = [float(c == axis) for c in "xyz"] if axis in ("x", "y", "z") else list(map(float, axis.split(",")))
        distance = float(offset) if sep else None
        if len(normal) == 3 and 0 < math.hypot(*normal) < math.inf and (not sep or math.isfinite(distance)):
            return normal, distance
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use x, y, z or a nonzero normal like 1,0,1, optionally followed by =distance in mm")


def parse(argv):
    p = Reader(description=__doc__, allow_abbrev=False)
    p.add_argument("files", nargs="+", type=revisions.model, metavar="[NAME=]FILE", help=look.FORMATS)
    p.add_argument("--plane", type=plane, help="x, y, z or a normal, optionally =signed distance in mm from world zero")
    p.add_argument("--mark", nargs=3, type=float, metavar=("X", "Y", "Z"), help="cut through this point in mm and centre the ruler there")
    p.add_argument("--part", help="frame this part of the last file, keeping the surroundings")
    p.add_argument("--along", metavar="WAY", help="small cuts straight across a way through the model, all at one scale: a part of the last file, from end to end, or two or more places in mm as \"X,Y,Z X,Y,Z\", "
                   "after = if the first is negative. --radius says how much each shows")
    p.add_argument("--count", type=int, default=9, metavar="N", help="how many of them (default 9, 2 to 48)")
    p.add_argument("--ground", "--all", action="store_true", help="keep the floor or backdrop that a model was photographed on")
    p.add_argument("--all-places", action="store_true", help="print every group of changed samples (default first 24 per pair)")
    p.add_argument("--above", type=float, metavar="MM", help="map and measure area above this gap (default one millionth of model size)")
    p.add_argument("--first", action="store_true", help="with --stats compare each later file with the first")
    region = p.add_mutually_exclusive_group()
    region.add_argument("--within", nargs=4, type=float, metavar=("X", "Y", "Z", "R"), help="with --stats measure samples in this world sphere (mm)")
    region.add_argument("--only", nargs=4, type=float, metavar=("X", "Y", "Z", "R"), help="with --stats report changes outside this allowed sphere (mm) and exit nonzero if any exceed --above")
    p.add_argument("--between", nargs=2, metavar=("A", "B"), help="where two objects of one file touch, gape or run into each other, looked at along the --plane normal (default the world axis nearest to the line between their centres)")
    p.add_argument("--radius", type=float, help="show this many mm each way from the cross")
    p.add_argument("--places", type=int, default=3, metavar="N", help="draw that many of the places that changed up close (default 3, 0 to 9)")
    p.add_argument("--bare", action="store_true", help="only the cuts with their rulers, close together, for whoever checks it while working")
    p.add_argument("--stats", nargs="*", choices=STATS, metavar="WHAT", help=f"print numbers and draw nothing: all of them, or those named of {', '.join(STATS)}")
    p.add_argument("--engine", choices=("auto", "cpu"), default="auto", help="cpu draws without a graphics card")
    p.add_argument("-o", "--output", type=Path, help="PNG to write (default LAST.cuts.png). Takes the place of an earlier one of ours and of nothing else")
    if "--stats" in argv:  # or it would take the files for numbers somebody wants
        at = argv.index("--stats")
        end = next((i for i in range(at + 1, len(argv)) if argv[i] not in STATS and (argv[i].startswith("-") or Path(argv[i].rpartition("=")[2]).suffix)), len(argv))
        argv = [*argv[:at], *argv[end:], *argv[at:end]]
    args = p.parse_args(argv)
    if args.above is not None and not 0 <= args.above < math.inf:
        p.error("--above needs a finite nonnegative distance in mm")
    if not 0 <= args.places <= 9:
        p.error("--places takes 0 to 9")
    if args.radius is not None and not 0 < args.radius < math.inf:
        p.error("--radius needs a positive length in mm")
    if args.mark and (not all(map(math.isfinite, args.mark)) or args.plane and args.plane[1] is not None):
        p.error("--mark sets the plane's position. Give three finite coordinates and omit =distance")
    if not 2 <= args.count <= 48:
        p.error("--count takes 2 to 48")
    region = args.within or args.only
    if region and (not all(map(math.isfinite, region)) or region[3] <= 0):
        p.error("give X Y Z and a positive radius in mm, all finite")
    if args.between:
        if len(args.files) != 1 or region or args.stats or args.along or args.part or args.mark or any(getattr(args, one) != p.get_default(one) for one in ("first", "above", "radius", "places", "all_places", "count")) or (args.plane and args.plane[1] is not None):
            p.error("--between takes one file, and besides that only --plane with a direction alone, --stats without names, --bare, --ground, --engine and -o")
    elif args.first or region:
        if args.stats is None or args.along or args.part or args.mark or args.radius or args.output or args.bare:
            p.error("use --stats without picture or cut settings for --first, --within or --only")
        if len(args.files) < 2 or args.plane or set(args.stats) - {"gap", "area", "places"}:
            p.error("give two or more versions and --stats, optionally naming gap, area or places")
    args.way = None
    if args.stats and "along" in args.stats and not args.along:
        p.error("--stats along needs --along, which says where the cuts run")
    if args.along:
        if args.plane or args.mark or args.part:
            p.error("--along places its own cuts, so leave out --plane, --mark and --part")
        try:
            args.way = [tuple(map(float, one.split(","))) for one in args.along.split()]
            if any(len(one) != 3 or not all(map(math.isfinite, one)) for one in args.way) or len(set(args.way)) < 2:
                p.error("--along needs two or more different places, each X,Y,Z in mm")
        except ValueError:
            args.way = None  # the name of a part
    args.models = []
    if len(args.files) > MOST:
        p.error("one to six versions fit on a sheet")
    for entry in args.files:
        name, file = revisions.apart(entry)
        path = Path(file).absolute()
        if path.suffix.lower() not in look.FORMATS.split() or not path.is_file():
            p.error(f"{file}: give an existing model ({look.FORMATS})")
        args.models.append(dict(file=str(path), name=name))
    asking.told_apart(args.models)
    args.models = [(one["name"] or asking.said(one["file"]), Path(one["file"])) for one in args.models]
    args.output = args.output or revisions.beside(path).with_suffix(".cuts.png")
    if args.output.suffix.lower() != ".png":
        p.error("give a .png output")
    return args


def say(args, what, text):
    """Print a line of numbers, unless others were asked for."""
    if not args.stats or what in args.stats:
        print(text)


if __name__ == "__main__":
    settings = parse(sys.argv[1:])
    try:
        if settings.stats is None:
            look.unharmed([path for _, path in settings.models], [settings.output])
            if signing.theirs(settings.output):
                raise RuntimeError(signing.stays(settings.output))
        with tempfile.TemporaryDirectory() as scratch:
            png = Path(scratch) / "cut.png"
            code = run.play("from gde import sections; sections.main()", [str(png), *sys.argv[1:]])
            if code:
                sys.exit(code)
            if settings.stats is None:
                signing.sign(png)
                signing.put(png, settings.output)
                print(settings.output)
    except (OSError, RuntimeError) as error:
        sys.exit(f"error: {error}")
