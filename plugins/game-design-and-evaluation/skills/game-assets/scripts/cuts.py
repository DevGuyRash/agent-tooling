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

  python3 cuts.py old.glb new.glb --bare              only the cuts and their rulers, close together
  python3 cuts.py old.glb new.glb --stats             only the numbers, without a picture
  python3 cuts.py old.glb new.glb --stats gap places  only those
"""
import argparse
import math
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import look
import run
MOST = 6  # versions on one sheet
STATS = "gap", "area", "places", "cut", "spans", "crossings"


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
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", metavar="[NAME=]FILE", help=look.FORMATS)
    p.add_argument("--plane", type=plane, help="x, y, z or a normal, optionally =signed distance in mm from world zero")
    p.add_argument("--mark", nargs=3, type=float, metavar=("X", "Y", "Z"), help="cut through this point in mm and centre the ruler there")
    p.add_argument("--part", help="frame this part of the last file, keeping the surroundings")
    p.add_argument("--all", action="store_true", help="keep the floor or backdrop that a .blend was photographed on")
    p.add_argument("--all-places", action="store_true", help="print every group of changed samples (default first 24 per pair)")
    p.add_argument("--above", type=float, metavar="MM", help="map and measure area above this gap (default one millionth of model size)")
    p.add_argument("--radius", type=float, help="show this many mm each way from the cross")
    p.add_argument("--places", type=int, default=3, metavar="N", help="draw that many of the places that changed up close (default 3, 0 to 9)")
    p.add_argument("--bare", action="store_true", help="only the cuts with their rulers, small and close together, for whoever checks it while working")
    p.add_argument("--stats", nargs="*", choices=STATS, metavar="WHAT", help=f"print numbers and draw nothing: all of them, or those named of {', '.join(STATS)}")
    p.add_argument("--engine", choices=("auto", "cpu"), default="auto", help="cpu draws without a graphics card")
    p.add_argument("-o", "--output", type=Path, help="PNG to replace (default LAST.cuts.png)")
    args = p.parse_args(argv)
    if args.above is not None and not 0 <= args.above < math.inf:
        p.error("--above needs a finite nonnegative distance in mm")
    if not 0 <= args.places <= 9:
        p.error("--places takes 0 to 9")
    if args.radius is not None and not 0 < args.radius < math.inf:
        p.error("--radius needs a positive length in mm")
    if args.mark and (not all(map(math.isfinite, args.mark)) or args.plane and args.plane[1] is not None):
        p.error("--mark sets the plane's position. Give three finite coordinates and omit =distance")
    args.models = []
    if len(args.files) > MOST:
        p.error("one to six versions fit on a sheet")
    for entry in args.files:
        name, _, file = entry.rpartition("=") if not Path(entry).is_file() else ("", "", entry)
        path = Path(file).absolute()
        if path.suffix.lower() not in look.FORMATS.split() or not path.is_file():
            p.error(f"{file}: give an existing model ({look.FORMATS})")
        args.models.append((name or path.stem, path))
    names = [name for name, _ in args.models]  # the same file out of two folders goes by the folder too
    args.models = [(f"{path.parent.name} {name}" if names.count(name) > 1 and path.parent.name else name, path) for name, path in args.models]
    args.output = args.output or path.with_suffix(".cuts.png")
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
        with tempfile.TemporaryDirectory() as scratch:
            png = Path(scratch) / "cut.png"
            code = run.play("from gde import sections; sections.main()", [str(png), *sys.argv[1:]])
            if code:
                sys.exit(code)
            if settings.stats is None:
                look.publish(png, settings.output)
                print(settings.output)
    except (OSError, RuntimeError) as error:
        sys.exit(f"error: {error}")
