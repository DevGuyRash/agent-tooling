#!/usr/bin/env python3
"""Put the same detail of every version under each picture that sight.py measured.

  beside.py measured.json Before=old.glb After=new.blend --near hub
  beside.py measured.json car.glb --near hub,.15 --near=0,-2,.7,.2 --as lines
  beside.py measured.json car.glb --near hub --as color,clay,lines --bare --pictures hub/
  beside.py measured.json car.glb --box side,420,80,160,120,4 --light side=-1,1,2
  beside.py measured.json car.glb --places details.txt -o details.png
  beside.py measured.json a.glb b.glb c.glb --as together,edges,over --bare
  beside.py measured.json car.glb --trace shapes.json
  beside.py measured.json car.glb --as distance --depth side=guessed.png
  beside.py photo.png --box photo,420,80,160,120      up close, with its pixels on the frame

The files share sight.py's coordinates in metres. Nothing moves to fit a version.
Repeat --near or --box, or leave both out for the whole pictures. The sheet
replaces an earlier one of ours at the same path. It leaves other files alone.

Outline gaps are nearest distances both ways within the crop, including holes.
They use transparency or estimate the background from a plain rim. Shadows,
clutter and similar colours can fool that estimate. Millimetres are approximate,
on a plane facing the camera through the chosen place, or through what the first
version shows in a box or a whole picture. They depend on the scale and camera fit
in measured.json. Besides the gaps it says how the whole outline lies, such as
3 mm further right and 2 % larger, and how much is off once that's put right.
"""

import json
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import asking
import look
import signing
import record
import revisions
from typed import Reader


LOOKS = "color", "grey", "clay", "mesh", "lines", "apart", "over", "edges", "together", "levels", "difference", "direction", "distance"
COUNTED = "edges", "difference", "direction", "distance"  # which have numbers of their own, beside those of the outline
MOST = 6  # outlines that can be told apart over one picture
UNITS = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4}
LARGE = 1024  # large enough to judge a detail by


def main():
    parser = Reader(description=__doc__, allow_abbrev=False)
    parser.add_argument("measured", metavar="MEASURED.json", help="from sight.py. Without a model it can be a picture")
    parser.add_argument("files", nargs="*", type=revisions.model, metavar="[NAME=]MODEL")
    parser.add_argument("--near", action="append", default=[], metavar="PLACE", help="sight point or first model's part, or X,Y,Z. Append ,RADIUS in metres")
    parser.add_argument("--box", action="append", default=[], metavar="VIEW,X,Y,W,H[,ZOOM]", help="pixels from the view's top left. Zoom is a multiplier")
    parser.add_argument("--places", metavar="FILE", help="one PLACE or box per line, as above, without flags")
    parser.add_argument("--trace", metavar="FILE", help='JSON with shapes you traced in the pictures, in pixels from the view\'s top left: {"front": {"iris": {"circle": [[X, Y], ...], "part": "Iris"}}}. '
                        "circle and ellipse are fitted to the places you give, line and area run through them, and inside takes one place and finds the edge of whatever looks alike there. snap draws a rough trace to the "
                        "strongest edge within that many pixels. part names it on the model. Otherwise the model's nearest lines count")
    parser.add_argument("--as", dest="looks", metavar="LOOK[,LOOK]", help="what to compare, any of color, grey (light and dark alone), clay (its form beside the picture in grey), mesh (that with the lines of its triangles), lines "
                        "(over the picture, its outline, where one part of it stands in front of another and strong changes of shade) and apart (red where only the model is, yellow where only the picture "
                        "has something, and the widest gap), over (the model half see-through on the picture), edges (the lines both have in themselves, over each other), together (the outlines of all versions on one picture), "
                        "levels (light as the heights on a map), difference (where the model is lighter or darker), direction (which way hair, grain or folds run, in both) and distance (where the model is nearer or farther than --depth says). The sheet always has color and apart, unless it's of traced shapes alone, and with --bare or --pictures they're the default")
    parser.add_argument("--bare", action="store_true", help="only the tiles, close together: each picture, and under it every version in every look")
    parser.add_argument("--size", type=int, metavar="DOTS", help=f"how long the longer side of a tile is (default {LARGE})")
    parser.add_argument("--pictures", metavar="FOLDER", help="save every tile as a picture of its own too, which stays sharp where a large sheet gets shrunk to be looked at")
    parser.add_argument("--unit", choices=[*UNITS, "px"], help="what lengths are given in (default mm). px puts the picture's own dots on every frame, counted from its left and its top, to read places off for --box, --trace "
                        "and sight.py")
    parser.add_argument("--stats", action="store_true", help="print the numbers and draw nothing. --as edges, difference, direction and distance add theirs")
    parser.add_argument("--contrast", action="store_true", help="stretch subject tones separately in each tile, up to fourfold")
    parser.add_argument("--light", action="append", default=[], metavar="VIEW=RIGHT,UP,OUT", help="direction to the sun in a picture, OUT towards the viewer (default -1,1,1)")
    parser.add_argument("--depth", action="append", default=[], metavar="VIEW=FILE", help="how far away everything in that picture is, as another program guessed it: a grey picture, at best of 16 or 32 bits, or a .npy, "
                        "of the same picture at any size. Near may be light or dark, and the scale any. For --as distance")
    parser.add_argument("--ground", "--all", action="store_true", help="keep the floor or backdrop that a model was photographed on")
    parser.add_argument("--cpu", action="store_true", help="ask for the processor even with a graphics card")
    parser.add_argument("-o", "--out", default="beside.png", help="PNG sheet (default beside.png)")
    args = parser.parse_args()
    measured, out = Path(args.measured).absolute(), Path(args.out).absolute()
    if not measured.is_file() or measured.suffix.lower() != ".json" and args.files or out.suffix.lower() != ".png":
        parser.error("give the .json from sight.py, or a picture and no model, and a .png for the sheet")
    args.unit = args.unit or ("mm" if args.files else "px")
    if not args.files and (args.stats or args.trace or args.unit != "px" or args.depth or set((args.looks or "direction").split(",")) != {"direction"}):
        parser.error("without a model there's only the picture, in its own dots, and --as direction")
    args.asked = bool(args.looks)
    args.looks = [] if not args.files and not args.looks else list(dict.fromkeys(one.strip().replace("colour", "color") for one in (args.looks or ("color,apart" if args.bare or args.pictures else "color")).split(",")))
    if strange := [one for one in args.looks if one not in LOOKS]:
        parser.error(f"--as {strange[0]}: choose from {', '.join(LOOKS)}")
    args.size = args.size or LARGE
    if not 64 <= args.size <= 4096:
        parser.error("--size takes 64 to 4096")
    if args.stats:
        if args.pictures:
            parser.error("--stats draws nothing, so leave out --pictures")
        args.looks = [one for one in args.looks if one in COUNTED]
    if args.pictures and Path(args.pictures).exists() and not Path(args.pictures).is_dir():
        parser.error(f"--pictures {args.pictures}: that's a file, give a folder")
    args.depths = {}
    for entry in args.depth:
        view, found, file = entry.partition("=")
        if not found or not Path(file).is_file():
            parser.error(f"--depth {entry}: give VIEW=FILE, with a file that's there")
        if view in args.depths:
            parser.error(f"--depth {view}=...: one file for each view")
        args.depths[view] = str(Path(file).absolute())
    if args.depths and "distance" not in args.looks:
        args.looks.append("distance")
    if "distance" in args.looks and not args.depths:
        parser.error("--as distance needs --depth VIEW=FILE, which another program made from that picture")
    args.measured, args.traces = str(measured), args.trace and str(Path(args.trace).absolute())
    args.models = []
    for entry in args.files:
        models, _ = asking.found(entry)
        if not models or len(models) != 1 or Path(models[0]["file"]).suffix.lower() not in asking.MODELS:
            parser.error(f"{entry}: give one 3D file per version")
        args.models.extend(models)
    asking.told_apart(args.models)
    if "together" in args.looks and len(args.models) > MOST:
        parser.error(f"--as together takes up to {MOST} versions")
    if any(place.count(",") > 3 for place in args.near) or any(box.count(",") not in (4, 5) for box in args.box):
        parser.error("give --near PLACE[,RADIUS] or --box VIEW,X,Y,W,H[,ZOOM]")
    args.places_list = args.near + args.box
    if args.places:
        for line in Path(args.places).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                args.places_list.append(line.strip())
        if not args.places_list:
            parser.error("no places in the file, give one point or box per line")
    files = [model["file"] for model in args.models]
    read = [measured, *files, *filter(None, (args.places, args.trace)), *args.depths.values()]

    def may(*written):
        """Stop before anything is written, unless all of it can be."""
        look.unharmed(read, written)
        for one in filter(signing.theirs, written):
            raise RuntimeError(signing.stays(one))

    if not args.stats:
        may(out)
    args.long = UNITS.get(args.unit, 1)
    args.engine = "cpu" if args.cpu else "auto"
    args.out, args.pictures = str(out), args.pictures and str(Path(args.pictures).absolute())
    with record.timed(files, "testing", "beside.py", begin=False), tempfile.TemporaryDirectory(prefix="beside-") as folder:
        work = Path(folder)
        report = look.run_blender(args, work, "details.py")
        if args.stats:
            print(report, end="")
            return
        read += json.loads((work / "read.json").read_text(encoding="utf-8"))  # the pictures it was held against
        tiles = sorted((work / "tiles").glob("*.png"))
        made = {out: work / "sheet.png", **{Path(args.pictures, tile.name): tile for tile in tiles}}
        if len(made) <= len(tiles):
            raise RuntimeError(f"{out} is the name of a tile too. Give the sheet another one with -o")
        may(*made)
        for to, one in made.items():
            signing.sign(one)
            signing.put(one, to)
        print(report + f"sheet: {out}" + (f"\npictures: {args.pictures}\n" + "\n".join(f"  {tile.name}" for tile in tiles) if tiles else ""))


if __name__ == "__main__":
    look.unwind()
    try:
        main()
    except (OSError, ValueError, RuntimeError, asking.Trouble) as error:
        sys.exit(f"error: {error}")
