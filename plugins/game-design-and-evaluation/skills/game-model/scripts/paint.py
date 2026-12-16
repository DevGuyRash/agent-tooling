#!/usr/bin/env python3
"""Put paintings of a model back onto it. Writes a new GLB.

  look.py fox.glb --view left --as flat -o left.png
  paint.py fox.glb --view left.png left-art.png -o painted.glb
  look.py painted.glb --view left.png --beside left-art.png

The first line draws a guide. Have an image tool paint over it, with the model
in the same place on the same plain background. Small slips are put right here.

Repeat --view GUIDE PAINTING for every side, all in one command and always from
the unpainted file. Where paintings overlap, the squarest look wins. Where none
of them looked, plain colours take on the tone of the paint around them and old
detail stays. The shape, skeleton, clips and other textures stay as they are.
Needs an uncompressed GLB. See-through materials are left alone.

Your Blender file doesn't change. Import the new GLB to carry on from it. Or save
the colour map with --map and link it to your own materials, if the model kept the
texture space it had. Requires Python 3.9+, and Blender on PATH or in BLENDER.
"""

import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
import look


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    parser.add_argument("model", metavar="MODEL.glb")
    parser.add_argument(
        "--view", nargs=2, metavar=("GUIDE", "PAINTING"), action="append", required=True, help="one side, repeatable"
    )
    parser.add_argument("--only", action="append", metavar="MATERIAL", help="paint just this material, repeatable")
    parser.add_argument(
        "--size", choices=(512, 1024, 2048, 4096), type=int, default=2048, help="width of the colour map, 2048"
    )
    parser.add_argument("--map", metavar="COLOUR.png", help="also save the colour map by itself")
    parser.add_argument("-o", "--out", metavar="NEW.glb", required=True)
    args = parser.parse_args(argv)
    src, dst = Path(args.model), Path(args.out)
    if src.suffix.lower() != ".glb" or dst.suffix.lower() != ".glb" or not src.is_file():
        parser.error("give an existing uncompressed MODEL.glb and a new output ending in .glb")
    if args.map and Path(args.map).suffix.lower() != ".png":
        parser.error("give --map a name ending in .png")
    for path in filter(None, (args.out, args.map)):
        if os.path.lexists(path):
            parser.error(f"choose a new output file, {path} already exists")
    args.model = str(src.absolute())
    for pair in args.view:
        guide, art = map(Path, pair)
        camera = look.read_camera(guide)
        if camera["style"] != "flat" or camera["clip"] is not None:
            parser.error("make the guide with look.py --as flat --view SIDE without --clip")
        if not art.is_file() or art.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            parser.error(f"give a PNG or JPEG painting for {guide}")
        pair[:] = [str(guide.absolute()), str(art.absolute()), camera]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".paint-", dir=dst.absolute().parent) as folder:
        scratch = Path(folder)
        text = look.run_blender(args, scratch, "project.py")
        if args.map:
            Path(args.map).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(scratch / "atlas.png", args.map)
            text += f"colours: {args.map}\n"
        (scratch / "out.glb").rename(dst)
    print(text + f"model: {dst}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (RuntimeError, OSError) as error:
        sys.exit(f"error: {error}")
