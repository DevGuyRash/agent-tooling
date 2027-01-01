#!/usr/bin/env python3
"""Cut through one model or lay versions over each other, in world millimetres.

  python3 cuts.py old.glb new.glb              through the largest sampled surface gap
  python3 cuts.py case.blend --part hinge      a broad cut through the hinge and its neighbours
  python3 cuts.py A=a.obj B=b.obj --plane z=4  level, 4 mm above world zero
  python3 cuts.py case.blend --plane 1,1,0 --mark 12 8 0 --radius 5

The ruler reads from the cross. The numbers are crossings and spaces between
them, including open surfaces. Versions stay where their files put them.
Three views trace the cut. Each step maps sampled gaps through the whole
model and estimates affected surface area in each file separately.
"""
import argparse
import math
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import look
import run
COLOURS = ["#55daff", "#ff9766", "#c5f477", "#ee98ff", "#ffe077", "#a6abff"]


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
    p.add_argument("--all-places", action="store_true", help="print every group of changed samples (default first 24 per pair)")
    p.add_argument("--above", type=float, metavar="MM", help="map and measure area above this gap (default one millionth of model size)")
    p.add_argument("--radius", type=float, help="show this many mm each way from the cross")
    p.add_argument("-o", "--output", type=Path, help="PNG to replace (default LAST.cuts.png)")
    args = p.parse_args(argv)
    if args.above is not None and not 0 <= args.above < math.inf:
        p.error("--above needs a finite nonnegative distance in mm")
    if args.radius is not None and not 0 < args.radius < math.inf:
        p.error("--radius needs a positive length in mm")
    if args.mark and (not all(map(math.isfinite, args.mark)) or args.plane and args.plane[1] is not None):
        p.error("--mark sets the plane's position. Give three finite coordinates and omit =distance")
    args.models = []
    if len(args.files) > len(COLOURS):
        p.error("one to six versions fit on a sheet")
    for entry in args.files:
        name, _, file = entry.rpartition("=") if not Path(entry).is_file() else ("", "", entry)
        path = Path(file).absolute()
        if path.suffix.lower() not in look.FORMATS.split() or not path.is_file():
            p.error(f"{file}: give an existing model ({look.FORMATS})")
        args.models.append((name or path.stem, path))
    args.output = args.output or path.with_suffix(".cuts.png")
    if args.output.suffix.lower() != ".png":
        p.error("give a .png output")
    return args


if __name__ == "__main__":
    settings = parse(sys.argv[1:])
    try:
        look.unharmed([path for _, path in settings.models], [settings.output])
        with tempfile.TemporaryDirectory() as scratch:
            png = Path(scratch) / "cut.png"
            code = run.play("from gde import sections; sections.main()", [str(png), *sys.argv[1:]])
            if code:
                sys.exit(code)
            look.publish(png, settings.output)
            print(settings.output)
    except (OSError, RuntimeError) as error:
        sys.exit(f"error: {error}")
