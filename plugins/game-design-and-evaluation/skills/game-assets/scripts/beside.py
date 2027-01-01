#!/usr/bin/env python3
"""Put the same detail of every version under each picture that sight.py measured.

  beside.py measured.json Before=old.glb After=new.blend --near hub
  beside.py measured.json car.glb --near hub,.15 --near=0,-2,.7,.2 --edges
  beside.py measured.json car.glb --box side,420,80,160,120,4 --light side=-1,1,2
  beside.py measured.json car.glb --places details.txt -o details.png

The files share sight.py's coordinates in metres. Nothing moves to fit a version.
Repeat --near or --box, or leave both out for the whole pictures. The sheet
replaces an earlier one of ours at the same path. It leaves other files alone.

Outline gaps are nearest distances both ways within the crop, including holes.
They use transparency or estimate the background from a plain rim. Shadows,
clutter and similar colours can fool that estimate. Millimetres are approximate,
on a plane through the chosen place facing the camera. They depend on the scale
and camera fit in measured.json. A pixel box alone gives no depth.
"""

from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import asking
import look
import signing
import record
from typed import Reader


def main():
    parser = Reader(description=__doc__, allow_abbrev=False)
    parser.add_argument("measured", metavar="MEASURED.json")
    parser.add_argument("files", nargs="+", metavar="[NAME=]MODEL")
    parser.add_argument("--near", action="append", default=[], metavar="PLACE", help="sight point or first model's part, or X,Y,Z. Append ,RADIUS in metres")
    parser.add_argument("--box", action="append", default=[], metavar="VIEW,X,Y,W,H[,ZOOM]", help="pixels from the view's top left. Zoom is a multiplier")
    parser.add_argument("--places", metavar="FILE", help="one PLACE or box per line, as above, without flags")
    parser.add_argument("--edges", action="store_true", help="draw strong changes of shade on the model over the picture too, and its outline where that isn't there already")
    parser.add_argument("--bare", action="store_true", help="only the tiles, close together: each picture, and under it every version, or with --edges the lines of it over the picture")
    parser.add_argument("--stats", action="store_true", help="print the numbers and draw nothing")
    parser.add_argument("--contrast", action="store_true", help="stretch subject tones separately in each tile, up to fourfold")
    parser.add_argument("--light", action="append", default=[], metavar="VIEW=RIGHT,UP,OUT", help="direction to the sun in a picture, OUT towards the viewer (default -1,1,1)")
    parser.add_argument("--cpu", action="store_true", help="ask for the processor even with a graphics card")
    parser.add_argument("-o", "--out", default="beside.png", help="PNG sheet (default beside.png)")
    args = parser.parse_args()
    measured, out = Path(args.measured).absolute(), Path(args.out).absolute()
    if not measured.is_file() or measured.suffix.lower() != ".json" or out.suffix.lower() != ".png":
        parser.error("give the .json from sight.py and a .png for the sheet")
    args.measured = str(measured)
    args.models = []
    for entry in args.files:
        models, _ = asking.found(entry)
        if not models or len(models) != 1 or Path(models[0]["file"]).suffix.lower() not in asking.MODELS:
            parser.error(f"{entry}: give one 3D file per version")
        args.models.extend(models)
    asking.told_apart(args.models)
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
    look.unharmed([measured, *files, *([args.places] if args.places else [])], [out])
    if signing.theirs(out):
        raise RuntimeError(signing.stays(out))
    args.engine = "cpu" if args.cpu else "auto"
    args.out = str(out)
    with record.timed(files, "testing", "beside.py", begin=False), tempfile.TemporaryDirectory(prefix="beside-") as folder:
        work = Path(folder)
        report = look.run_blender(args, work, "details.py")
        if args.stats:
            print(report, end="")
            return
        made = work / "sheet.png"
        signing.sign(made)
        signing.put(made, out)
        print(report + f"sheet: {out}")


if __name__ == "__main__":
    look.unwind()
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, ValueError, RuntimeError, asking.Trouble) as error:
        sys.exit(f"error: {error}")
