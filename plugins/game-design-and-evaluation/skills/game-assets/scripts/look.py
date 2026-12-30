#!/usr/bin/env python3
"""Inspect a game model. Open the picture named at the end, or every pair with --part.

Except with --part or --seams it fails, like a test, while a whole layer is missing, and says which and what to run.

  look.py fox.glb                                   all sides and clips, beside the design
  look.py fox.glb --clip Run --time .3 --near Paw.L
  look.py fox.blend --part Paw.L -o paw             alone and in place, and where it joins
  look.py fox.blend --part Paw.L --join Leg.L       start with this join, leave out the others
  look.py fox.blend --seams                         who touches whom, as JSON, without drawing
  look.py fox.blend --part Paw.L --seams            also how many joins away each part lies
  look.py fox.blend --group Coat 'fur_*' Collar --part Coat --join Leg.L
  look.py fox.blend --group Coat collection:Fur --group Tail parent:Root --seams
  look.py fox.blend --part Paw.L --distance 2 --opacity .3 --opacity Leg.L=1
  look.py fox.blend --part Paw.L --only Coat --reach .03   three centimetres beyond the paw, then six
  look.py fox.blend --part Paw.L --distance all --only Leg.L --only Coat --colour 'Coat=#8844ff'
  look.py fox.glb --part=-1,0,2,.1                  a box 20 cm across, centred there
  look.py fox.glb --view left --as clay -o guide.png
  look.py new.glb --view guide.png --beside drawing.png -o over.png
  look.py scene.glb --view camera --beside picture.png
  look.py car.blend --over measured.json            beside every picture sight.py measured, from where it was taken
  look.py car.blend --over measured.json --near Grille --grid .05
  look.py car.blend --over measured.json --opacity .7
  look.py car.blend --as relief --near Grille       what stands out there in red, what lies back in blue
  look.py scene.glb --from 0,-4 --near Altar        what someone standing there sees
  look.py guide.png                                 camera and projection as JSON
  look.py design.png                                what to have drawn from it before you build

Keep the original guide. A side fits the model. Its PNG locks the camera
even when the model changes. --view camera looks through the file's own camera.
That and a spot to stand both show the file in its own light, if it has any.
The picture starts with its head, large and without its paint, beside what it should look
like. --near PART shows any other part that way. The design comes next, beside the model
as the camera in its .blend sees it, or as --around=-25,10 turns it. That's the oldest
picture in the model's folder, unless you name another with --beside. If one there shows
its front, left side and back at one scale, their outlines go over the model, and the
report says where they differ.
With --view, --beside shows the drawing, the model and one laid over the other.
--over does that for as many pictures at once as you like, once sight.py knows where they
were taken from. Each row is a picture, the bare model from there and the model over the
picture, see-through, with its outline. --opacity makes it stronger or fainter. The report
says where the outlines lie farthest apart, by how much and which way that has to go. The sides tell you what the front can't, how deep it is. With
--near all of them show that one place, equally large. --grid lays the same squares over
picture and model, and --view NAME takes only that picture. Where that file lies with the
model, the ordinary look has the two pictures that show most of it in the same way, and
with --near the two that show that place largest. --beside none leaves them out.
Use --as relief to see what stands out from its surroundings and what lies back, also where
that's too broad and shallow for grey clay. Hold it against another model in the same look.
Use --as flat for base colours without light and --as night for its own lamps and
glow in the dark, as strong as a game shows them.
Add --clip NAME --time SECONDS to hold a pose. Time starts at the first key.
With --part the left column shows the part by itself. In the right column
the rest is blue unless you choose groups, rings, colours or opacity. Distances
count steps through touching objects or groups in the current pose, before hiding
anything. Use --distance all for the whole scene in separate colours.
With --group give the file first. Each group counts as one part. Use its name
anywhere in these views, or set:Name for --part or --join if names clash.
Read --seams for object IDs, collections and parents in the file. Groups,
collections, parents and object_seams use these original IDs. Parts and
seams describe the view after grouping. The selected part comes out of
any group it belongs to. Distances start there. With groups, object_seams
keeps the contacts between individual objects, even within a group.
--reach cuts the surroundings at the part's bounds plus this many metres on
each side. PATCH shows that much and ACROSS twice as much. Each row fits
its own stretch from the same direction. The cut is for viewing only.
Hair curves stand in as tubes. Check notes for approximations and omissions.
Close-ups of joins keep just the two pieces and show both solid. The gold outline
traces the part even where it's covered. The unseen shares estimate surface
area from geometry alone. Small gaps and see-through materials can fool them.
Blender world metres, Z up, front from -Y. Use --near=-1,0,2 for negative X.
Requires Python 3.9+ and Blender on PATH or set BLENDER to its executable.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import zlib

import card
import record
from record import fingerprint  # noqa: F401, for whoever asks here
from signing import sign, signed, untouched
from typed import Reader
import wants
from wants import MEANT

FORMATS = ".blend .glb .gltf .fbx .obj .ply .stl .usd .usda .usdc .usdz"


PICTURES = (".png", ".jpg", ".jpeg", ".webp")
STYLES = ("color", "clay", "relief", "flat", "night", "wire", "checker", "facing")
WIDTHS = (800, 1200, 1760)
TAG = b"tEXtlook.camera.v1\0"
PNG = b"\x89PNG\r\n\x1a\n"


def embed(png, camera):
    """Insert a standard PNG text chunk immediately after IHDR. Publish only one file."""
    chunk = TAG + camera.read_bytes()
    data = png.read_bytes()
    png.write_bytes(
        data[:33] + struct.pack(">I", len(chunk) - 4) + chunk + struct.pack(">I", zlib.crc32(chunk)) + data[33:]
    )


def named(name, after):
    """Whether something is called after something else, as 'Fox side' and 'Fox-HD' are after 'Fox'."""
    return re.match(re.escape(after) + r"(?![a-z])", name, re.I) is not None


def others(model):
    """What the other models that lie with one are called, but for those called after it or that it's called after, which are the same thing at another time."""
    return [path.stem for path in model.absolute().parent.iterdir() if path.suffix.lower() in FORMATS.split() and not named(path.stem, model.stem) and not named(model.stem, path.stem)]


def drawings(model):
    """The pictures that lie with a model and weren't made by these commands or called after another model there, oldest first, and none where there are many, as among a game's own textures."""
    beside, strange = model.absolute().parent, others(model)
    folders = [beside, beside / "source"] + [beside.parent] * (beside / "before-after.png").is_file()  # game.py puts its copy in a folder of its own
    found = [
        path
        for folder in folders
        if folder.is_dir()
        for path in folder.iterdir()
        if path.suffix.lower() in PICTURES and path.stem not in ("before-after", "paint", "painted") and path.is_file() and not signed(path)
        and (named(path.stem, model.stem) or not any(named(path.stem, other) for other in strange))
    ]
    return sorted(found, key=lambda path: path.stat().st_mtime) if len(found) <= 12 else []


def design(model, found):
    """The picture a model was made from: the oldest one with it, there before anything was built, whatever it's called."""
    return str(found[0]) if found and found[0].stat().st_mtime < model.stat().st_mtime else None


def measured(model):
    """What sight.py wrote about the pictures a model is made from, where that lies with it. The newest, if there are several."""
    for path in sorted(filter(Path.is_file, model.absolute().parent.glob("*.json")), key=lambda path: -path.stat().st_mtime):
        if path.stat().st_size < 1e6 and pictures(path):
            return str(path)
    return None


def lying(art, file):
    """Where a measured picture is: where it was, or else as far from the file that names it as before, in case their folder has moved."""
    there = Path(art)
    if not there.is_file():
        for many in range(1, len(there.parts)):
            if (moved := Path(file).absolute().parent.joinpath(*there.parts[-many:])).is_file():
                return str(moved)
    return str(there)


def pictures(path):
    """Which pictures sight.py measured, or None where it didn't write this file."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        whole = all(len(view["crop"]) == 4 and len(view["rotation"]) == len(view["shift"]) == 3 and view["focal_px"] > 0 for view in data["views"].values())
        return [lying(view["art"], path) for view in data["views"].values()] if whole and isinstance(data["points"], dict) else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def read_record(path):
    """What look.py wrote into a picture, and the size the picture still has."""
    with path.open("rb") as file:
        header = file.read(33)
        size = int.from_bytes(file.read(4), "big")
        if not header.startswith(PNG) or not 0 < size <= 32768:
            raise ValueError
        chunk = file.read(size + 4)
        if not chunk.startswith(TAG) or file.read(4) != struct.pack(">I", zlib.crc32(chunk)):
            raise ValueError
    return json.loads(chunk[len(TAG) :]), struct.unpack(">II", header[16:24])


def read_camera(path):
    """Only accept the bounded camera record from an original, single-view PNG."""
    try:
        camera, size = read_record(path)
        if size != (camera["width_px"], camera["width_px"]):
            raise ValueError
        return check(camera)
    except (OSError, TypeError, ValueError, KeyError, OverflowError, RecursionError) as exc:
        raise RuntimeError(f"{path} needs the original PNG saved by --view, before editing or resizing") from exc


def check(camera):
    """The same camera, if it's one look.py could have written."""
    width = camera["width_px"]
    position = camera["position_m"]
    near, far = camera["clip_m"]
    if not (
        type(width) is int
        and width in WIDTHS
        and isinstance(camera["side"], str)
        and camera["style"] in STYLES
        and len(position) == len(camera["rotation_deg"]) == 3
        and all(math.isfinite(x) for x in position + camera["rotation_deg"])
        and 0 < near < far < math.inf
        and 0 < camera.get("ortho_width_m", camera.get("angle_deg", 0)) < math.inf
        and (camera["clip"] is None or isinstance(camera["clip"], str))
        and (camera["seconds"] is None or math.isfinite(camera["seconds"]))
    ):
        raise ValueError
    return camera


def on_the_part(pixels, crop):
    """Marks on one part of a sheet count from that part's corner. Anybody who counted from the sheet's gets the same."""
    left, top, width, height = crop

    def fits(x, y):
        return all(-0.02 * width <= p - x <= 1.02 * width and -0.02 * height <= q - y <= 1.02 * height for p, q in pixels)

    if not fits(0, 0) and fits(left, top):
        return [[x - left, y - top] for x, y in pixels]
    return pixels


def picture_size(path):
    """Width and height from the first bytes of a PNG, JPEG or WebP."""
    data = path.read_bytes()[:400_000]
    if data.startswith(PNG):
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            kind, size = data[at + 1], int.from_bytes(data[at + 2 : at + 4], "big")
            if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(data[at + 7 : at + 9], "big"), int.from_bytes(data[at + 5 : at + 7], "big")
            at += 2 + size
    if data[8:12] == b"WEBP":
        if data[12:16] == b"VP8X":
            return tuple(int.from_bytes(data[i : i + 3], "little") + 1 for i in (24, 27))
        if data[12:16] == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
        return tuple(int.from_bytes(data[i : i + 2], "little") & 0x3FFF for i in (26, 28))
    raise RuntimeError(f"can't read the size of {path}, save it as a PNG")


def numbers(parser, option, value, lengths):
    try:
        values = [float(x) for x in value.split(",")]
        if len(values) in lengths and all(math.isfinite(x) for x in values):
            return values
    except ValueError:
        pass
    parser.error(f"{option} needs {' or '.join(map(str, lengths))} finite numbers separated by commas")


def parse(argv):
    p = Reader(usage="%(prog)s FILE [FILE ...] [options]", description=__doc__, allow_abbrev=False)
    p.add_argument("files", nargs="+", metavar="FILE", help=FORMATS)
    p.add_argument("-o", "--out", metavar="PATH", help="a new folder for --part, otherwise replace this PNG on success (default: new temporary folder)")
    p.add_argument(
        "--view",
        metavar="SIDE|PNG",
        help="one clean view (front, left, front-left, back, top…), the file's own camera, or a guide again"
    )
    p.add_argument(
        "--to-paint",
        action="store_true",
        help="photograph all sides on one sheet to paint over, or what its own camera sees with --view camera",
    )
    p.add_argument("--as", dest="style", choices=STYLES, help="default color or the guide's style")
    p.add_argument("--beside", metavar="ART", help="the design to compare with, or none. The oldest picture in the model's folder unless you say, and what sight.py measured if that's there")
    p.add_argument("--over", metavar="MEASURED.json", help="lay the model over every picture whose place sight.py found, seen from there")
    p.add_argument("--grid", metavar="METRES", type=float, help="with --over, squares this wide over picture and model")
    p.add_argument("--around", metavar="AZ,EL", help="degrees around from the front toward +X and up, for the side the design shows")
    p.add_argument("--sides", metavar="ART", help="its front, left side and back at one scale, to lay over the model. Any picture beside it that shows them unless you say, or none")
    p.add_argument("--crop", metavar="X,Y,W,H", help="select a panel of ART in pixels from the top left")
    p.add_argument("--near", metavar="PART", help="zoom to a part, material, weighted group or X,Y,Z[,RADIUS]")
    p.add_argument(
        "--part", metavar="NAME",
        help="study one part or X,Y,Z[,HALF-WIDTH] in metres (default 6%% of the diagonal). "
        "To tell names apart use object:Name, bone:Name, group:Name (vertex group), material:Name or set:Name (from --group). Clay unless --as says otherwise. Each picture and what it shows in part.json",
    )
    p.add_argument("--join", metavar="NAME", help="with --part, show how it fits this named part. Keep the views alone and in the whole")
    p.add_argument("--group", nargs="+", action="append", default=[], metavar="NAME",
                   help="name a set of objects, then list members. Exact case, quoted patterns like 'fur_*', object:Literal, @ID, collection:Name (nested too) or parent:Name (descendants). Repeat for disjoint sets")
    p.add_argument("--seams", action="store_true", help="print parts and pairs of touching IDs as JSON without pictures. Add --part for distances, and --distance N to stop there")
    p.add_argument("--distance", metavar="N|all", help="with --part, show neighbours through this many joins, 1 for direct, 2 for theirs too, all includes separate pieces")
    p.add_argument("--reach", metavar="METRES", type=float, help="with --part, keep this much of the surroundings, even within one mesh. See across the cut too")
    p.add_argument("--only", action="append", default=[], metavar="NAME", help="keep only this neighbour within reach. Repeat for several. @ID from --seams works too")
    p.add_argument("--opacity", action="append", default=[], metavar="[NAME=]VALUE", help="0 hides, 1 is solid. For the surroundings or one neighbour of --part, repeated as needed, or for the model where it lies over a picture")
    p.add_argument("--colour", action="append", default=[], metavar="NAME=#RRGGBB", help="give one neighbour this colour. Gold is reserved for the outline. Repeat for several")
    p.add_argument("--clip", metavar="NAME", help="play one clip or the active Blender Timeline")
    p.add_argument("--time", type=float, metavar="SECONDS", help="freeze one moment of --clip")
    p.add_argument(
        "--foot", nargs="?", const=True, metavar="PART", help="how far each foot slides while it's down in --clip, or one"
    )
    p.add_argument("--travel", metavar="SPEED", help="m/s the game will move it, for --foot, straight ahead or VX,VY")
    p.add_argument(
        "--from",
        dest="stand",
        metavar="X,Y[,Z]",
        help="look around from a spot, or at --near, optionally set eye height",
    )
    p.add_argument(
        "--meant",
        metavar='WHAT="WHY"',
        action="append",
        default=[],
        help="what a finding calls missing and they want left out, with the reason in their words",
    )
    p.add_argument("--facts", action="store_true", help="measure without drawing")
    p.add_argument("--card", metavar="CARD.md", help="the card of this piece, where that isn't card.md in its folder or the one around that, or none, for somebody who is to see it with fresh eyes")
    p.add_argument("--width", type=int, choices=WIDTHS, help="pixels across a sheet or a single view")
    p.add_argument(
        "--engine",
        choices=("auto", "cpu", "eevee"),
        default="auto",
        help="auto uses EEVEE on graphics hardware, otherwise Cycles CPU",
    )
    args = p.parse_args(argv)
    for name in args.files:
        path = Path(name)
        if path.suffix.lower() not in FORMATS.split():
            p.error(f"can't open {name!r}, use one of {FORMATS}")
        if not path.is_file():
            p.error(f"no file at {name!r}")
    if any(value == "" for value in (args.over, args.part, args.join, args.near, args.clip, args.foot, args.out, args.view, args.beside)):
        p.error("names and paths cannot be empty")
    if args.join and not args.part:
        p.error("--join needs --part, as --part Paw.L --join Leg.L")
    if args.reach is not None and (not args.part or args.seams or not math.isfinite(args.reach) or args.reach <= 0):
        p.error("--reach needs --part, pictures and a positive distance in metres, as --part Paw.L --reach .03")
    if args.distance is not None and args.distance != "all":
        if not args.distance.isdecimal():
            p.error("--distance needs a whole number from 0 up, or all")
        args.distance = int(args.distance)
    args.through = None
    if args.opacity and not args.part:
        args.through, args.opacity = numbers(p, "--opacity", args.opacity[-1], (1,))[0], []
        if not 0 <= args.through <= 1:
            p.error("--opacity goes from 0 to 1")
    styling = bool(args.only or args.opacity or args.colour) or args.distance is not None and not args.seams
    if (styling or args.distance is not None) and not args.part:
        p.error("--distance, --only and --colour need --part")
    if args.seams and (args.out or args.style or args.join or args.width or styling):
        p.error("--seams takes one model, optionally --part with --distance, --group and a pose. Drop the picture options")
    if args.group and not (args.part or args.seams):
        p.error("--group needs --part or --seams")
    args.coloured = styling or bool(args.group)
    if args.part or args.seams:
        if len(args.files) != 1 or any((args.view, args.stand, args.to_paint, args.beside, args.near, args.facts, args.sides, args.meant)):
            p.error("--part takes one model and makes its own views. Use --as, --width, --engine, --clip with --time or -o FOLDER")
        if args.out and (os.path.lexists(args.out) or Path(args.out).suffix.lower() == ".png"):
            p.error("--part needs a new folder for its pictures and part.json. Give it another name or leave off -o")
        args.view, args.style = "part", args.style or "clay"
    elif args.out and (Path(args.out).suffix.lower() != ".png" or Path(args.out).is_symlink()):
        p.error("--out must name a PNG file, not a symbolic link")
    if args.grid is not None and (not args.over or not math.isfinite(args.grid) or args.grid <= 0):
        p.error("--grid needs --over and a width in metres, as --over measured.json --grid .05")
    args.only_view, args.over_name, laid = None, None, []
    if args.over:
        if len(args.files) != 1 or any((args.part, args.seams, args.stand, args.to_paint, args.beside, args.facts, args.sides, args.around, args.foot, args.meant)):
            p.error("--over takes one model, and besides that only --near, --grid, --view NAME, --as, --width, --engine, --clip with --time and -o")
        laid = pictures(args.over)
        if not laid:
            p.error(f"--over needs the file that sight.py wrote, such as measured.json, and {args.over!r} isn't one")
        if lost := [art for art in laid if not Path(art).is_file()]:
            p.error(f"{args.over} was measured in {lost[0]}, which isn't there any more")
        args.only_view, args.view, args.style, args.over_name = args.view, "over", args.style or "clay", args.over
        args.width, args.over = args.width or 1760, str(Path(args.over).absolute())
    if args.facts and (args.out or args.stand or args.style or args.near or args.beside or args.view):
        p.error("--facts omits pictures, drop the view options")
    standing = bool(args.stand and args.near)
    if standing:
        if args.view:
            p.error("--from with --near is a view of its own, drop --view")
        args.view = "there"
    plain = len(args.files) == 1 and not (args.view or args.stand or args.clip or args.facts or args.to_paint)
    args.measured = measured(Path(args.files[0])) if plain and args.beside is None else None
    laid += pictures(args.measured) if args.measured else []
    if args.through is not None and not laid:
        p.error("--opacity needs --part, or pictures that sight.py measured, with --over or beside the model")
    if args.card not in (None, "none") and (len(args.files) > 1 or not os.path.isfile(args.card)):
        p.error(f"--card names the card of one file, and there's none at {args.card}" if len(args.files) == 1 else "--card goes with one file")
    args.question = card.question(args.files[0], args.card) if len(args.files) == 1 else None
    whole = plain and not args.near
    drawn = drawings(Path(args.files[0])) if whole else []
    args.found = args.beside is None and whole and design(Path(args.files[0]), drawn) or None
    args.beside = None if args.beside == "none" else args.beside or args.found
    args.bare = len(args.files) == 1 and args.style in (None, "color") and not (args.view or args.stand or args.clip or args.facts or args.to_paint or args.near and args.beside)
    if args.sides and not (whole and args.bare):
        p.error("--sides needs one file, and goes with no other view or style")
    if args.sides not in (None, "none"):
        if not Path(args.sides).is_file():
            p.error(f"no picture at {args.sides!r}")
        drawn = [Path(args.sides).absolute()]
    args.drawn = [] if args.sides == "none" else [str(path) for path in reversed(drawn)]  # the newest is the one they meant
    if args.out:
        unharmed([name for name in (args.beside, args.view, args.over, args.measured, *laid, *args.drawn) if name], [args.out])
    if args.beside:
        if not Path(args.beside).is_file():
            p.error(f"no picture at {args.beside!r}")
        if not args.view and (len(args.files) != 1 or args.stand):
            p.error("--beside needs one file, and goes with --from only where --near says what to look at")
        args.beside = str(Path(args.beside).absolute())
    elif args.crop is not None:
        p.error("--crop needs a --beside picture")
    if args.around is not None:
        if not args.beside or args.view:
            p.error("--around turns the model beside a design, without --view")
        args.around = numbers(p, "--around", args.around, (2,))
        if abs(args.around[1]) > 90:
            p.error("--around goes up to 90 degrees up or down")
    args.camera = None
    if args.to_paint:
        if args.style or args.near or args.beside or args.stand or args.clip or args.facts or args.view not in (None, "camera"):
            p.error("--to-paint goes with --view camera or alone")
        args.view = args.view or "all sides"
        args.width = 1536
    if args.view and args.view.lower().endswith(".png"):
        cam = args.camera = read_camera(Path(args.view))
        if args.near or (args.width and args.width != cam["width_px"]):
            p.error("a saved view fixes the framing and width, drop --near and --width")
        args.view, args.width = cam["side"], cam["width_px"]
        args.style = args.style or cam["style"]
        if args.clip is None:
            args.clip = cam["clip"]
            if args.time is None:
                args.time = cam["seconds"]
    if args.view:
        args.view = args.view.lower()
        if args.view == "camera" and args.near:
            p.error("--view camera has its own framing, drop --near")
    args.style = args.style or "color"
    args.meant = {what.strip(): why.strip() for what, _, why in (entry.partition("=") for entry in args.meant)}
    for what, why in args.meant.items():
        if what not in MEANT:
            p.error(f"--meant takes {', '.join(MEANT)}, each with a reason")
        if len(why.split()) < 2:
            p.error(f'say why, in the words of whoever asked: --meant {what}="they want a statue"')
    args.width = args.width or (1200 if args.view else 1760)
    if args.view and (len(args.files) != 1 or (args.clip and args.time is None)):
        p.error("--view needs one model or one pose (--clip with --time)")
    if args.view and args.stand and not standing:
        p.error("--from needs --near to make one view, the thing to look at")
    if args.crop is not None:
        fields = args.crop.split(",")
        if len(fields) != 4 or not all(x.isdecimal() for x in fields):
            p.error("--crop needs four pixel counts X,Y,W,H")
        args.crop = list(map(int, fields))
    if len(args.files) > 1 and (args.stand or args.clip):
        p.error("--clip and --from each need a single file")
    if args.time is not None and (not args.clip or not math.isfinite(args.time) or args.time < 0):
        p.error("--time needs --clip and a nonnegative finite number of seconds")
    if args.foot and (not args.clip or args.time is not None):
        p.error("--foot needs --clip without --time")
    if args.travel is not None:
        if not args.foot:
            p.error("--travel needs --foot")
        args.travel = numbers(p, "--travel", args.travel, (1, 2))
        if len(args.travel) == 1:
            args.travel = (0.0, -args.travel[0])  # One speed means straight ahead.
    if args.stand is not None:
        if args.clip:
            p.error("--from works without --clip")
        args.stand = numbers(p, "--from", args.stand, (2, 3))
    if args.near is not None and "," in args.near:
        try:
            float(args.near.split(",")[0])
        except ValueError:
            pass  # A name containing a comma.
        else:
            args.near = numbers(p, "--near", args.near, (3, 4))
            if len(args.near) == 4 and args.near[3] <= 0:
                p.error("--near radius must be positive")
    return args


def started(command, env=None, **how):
    """Starts a Blender that works by itself, with env instead of what's set here. All of them begin this way.

    It gets a group of its own, so that it can be stopped with all that it started, and with what started it: one out of a package, such as Ubuntu's, is often begun by a script.

    And it's told to play its sound on nothing, unless somebody has said in ALSOFT_DRIVERS what to play it on. In a sandbox without a network it can't reach the computer's sound server, and then it
    would wait for that for ever as it quits, with -noaudio too."""
    alone = dict(creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else dict(start_new_session=True)
    return subprocess.Popen(command, env={"ALSOFT_DRIVERS": "null", **(os.environ if env is None else env)}, **alone, **how)


def stop(blender):
    """Ends a Blender and all that belongs to it, and comes back once it's gone."""
    if os.name == "nt":
        blender.kill()
    for _ in range(200) if os.name != "nt" else ():
        try:
            os.killpg(blender.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # none of them is left
            break
        blender.poll()
        time.sleep(0.02)
    blender.wait()


def waited(program):
    """Waits until one has ended. Under Windows nobody can interrupt a wait, so it's many short ones, and a Ctrl-C is heard between two of them."""
    while True:
        try:
            return program.wait(0.5)
        except subprocess.TimeoutExpired:
            pass


def unwind():
    """Has a command that's asked to stop, or whose terminal is closed, end what's running first, so that Blender stops too and no folder stays behind."""

    def stopped(number, _):
        raise SystemExit(128 + number)

    for name in "SIGTERM", "SIGHUP":  # Windows has no such thing as the second
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stopped)


def find_blender():
    named = os.environ.get("BLENDER")
    found = shutil.which(named or "blender")
    if found:
        return str(Path(found).absolute())
    if named:
        raise FileNotFoundError(f"can't run BLENDER={named!r}, set it to the Blender executable")
    places = [Path("/Applications/Blender.app/Contents/MacOS/Blender"), Path("/snap/bin/blender")]
    for root in (Path("/opt"), Path.home()):
        places += sorted(root.glob("blender*/blender"), reverse=True)
    for root in filter(None, (os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432"))):
        places += sorted(Path(root, "Blender Foundation").glob("Blender */blender.exe"), reverse=True)
    for place in places:
        if place.is_file():
            return str(place)
    raise FileNotFoundError("put Blender on PATH or set BLENDER to the Blender executable")


def run_blender(args, scratch, script):
    """Run one bundled worker. Only the view worker can try graphics."""
    worker = Path(__file__).resolve().with_name(script)
    command = [
        find_blender(),
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        str(min(6, os.cpu_count() or 1)),
        "--python-exit-code",
        "1",
        "-P",
        worker,
        "--",
        scratch,
    ]
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        GDE_FROM=os.getcwd(),
        TMPDIR=str(scratch),
        TMP=str(scratch),
        TEMP=str(scratch),
        BLENDER_USER_CONFIG=str(scratch / "config"),
        OPENBLAS_NUM_THREADS="1",
    )
    report = scratch / "report.txt"
    with (scratch / "blender.log").open("w+b") as log:
        for attempt in range(2):
            (scratch / "request.json").write_text(json.dumps(vars(args)), encoding="utf-8")
            done = started(command, env, stdout=log, stderr=subprocess.STDOUT, cwd=scratch)
            try:
                waited(done)
            except BaseException:
                stop(done)
                raise
            if not done.returncode or getattr(args, "engine", None) != "auto" or not (scratch / "gpu").exists():
                break
            # Even creating a graphics context can terminate Blender on some hosts.
            args.engine = "cpu"
        if done.returncode or not report.is_file():
            log.seek(max(log.tell() - 4096, 0))
            tail = [line for line in log.read().decode("utf-8", "replace").splitlines() if line.strip()][-8:]
            raise RuntimeError("Blender did not finish. Check the file and Blender build.\n" + "\n".join(tail))
    text = report.read_text(encoding="utf-8")
    if text.startswith("error: "):
        raise RuntimeError(text[7:].strip())
    if attempt:
        text += "view: graphics failed, retried on the CPU\n"
    return text


def unharmed(read, written):
    """Stop before anything is written over a file that was read, or through a link, which can come along with somebody else's model and lead to anything."""
    read = [f for f in read if os.path.exists(f)]
    for new in written:
        if os.path.islink(new):
            raise RuntimeError(f"{new} is a link, and nothing is written through one. Take it away, or give the result another name or folder")
        if os.path.exists(new) and any(os.path.samefile(new, old) for old in read):
            raise RuntimeError(f"{new} is a file this reads, and it stays as it is. Give the result another name or folder")


def publish(png, path):
    """Stage in the destination directory so a failed copy cannot replace a good picture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sign(png)
    with tempfile.TemporaryDirectory(prefix=".look-", dir=path.parent) as staging:
        os.replace(shutil.copyfile(png, Path(staging) / "sheet.png"), path)


def inspect(args, scratch):
    args.files = [str(Path(name).absolute()) for name in args.files]
    text = run_blender(args, scratch, "scene.py")
    if args.seams:
        return text
    if args.part:
        return publish_part(args, scratch, text)
    if not args.facts:
        png = scratch / "sheet.png"
        with png.open("rb") as source:
            if source.read(8) != PNG:
                raise RuntimeError("Blender produced no valid sheet")
        guide = (scratch / "camera.json").is_file()
        if guide:
            embed(png, scratch / "camera.json")
        if args.out:
            path = Path(args.out).absolute()
            publish(png, path)
        else:
            path = Path(tempfile.mkdtemp(prefix="look-")) / "sheet.png"
            try:
                png.replace(path)
            except OSError:
                path.parent.rmdir()
                raise
        if guide and not args.to_paint:
            text += (
                "Keep the original. Pair with --view GUIDE.png --beside DRAWING.png "
                "or get projection JSON with look.py GUIDE.png.\n"
            )
        text += f"picture: {path}\n"
    return text


def publish_part(args, scratch, text):
    """All the pairs together. Leave nothing at the destination if even one is missing."""
    made = scratch / "part"
    index = json.loads((made / "part.json").read_text(encoding="utf-8"))
    for page in index["pictures"]:
        path = made / page["file"]
        if picture_size(path) != (args.width, len(page["rows"]) * args.width // 2):
            raise RuntimeError(f"Blender did not finish {path.name}")
        sign(path)
    if args.out:
        out = Path(args.out).absolute()
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".look-", dir=out.parent) as stage:
            ready = Path(stage) / "part"
            shutil.copytree(made, ready)
            if os.path.lexists(out):
                raise RuntimeError(f"{out} is already there. Give --part a new folder")
            ready.rename(out)
    else:
        out = Path(tempfile.mkdtemp(prefix="look-"))
        try:
            made.rename(out / "part")
        except OSError:
            out.rmdir()
            raise
        out = out / "part"
    return text + f"index: {out / 'part.json'}\n" + "".join(f"picture: {out / page['file']}\n" for page in index["pictures"])


def photographed(args, text):
    """Where paint is missing, take the photograph to paint over, so that only the painting is left to do. Nobody asked for it, so it never takes the place of anything somebody made, and without it there's still the report."""
    model = Path(args.files[0])
    photo, more = model.with_name(model.stem + "-plain.png"), 1
    try:
        while photo.is_symlink() or photo.exists() and not untouched(photo):
            more += 1
            photo = model.with_name(f"{model.stem}-plain-{more}.png")
        with tempfile.TemporaryDirectory(prefix="look-") as work:
            inspect(parse([str(model), "--to-paint", "-o", str(photo)]), Path(work))
    except (OSError, RuntimeError):
        return text
    return text.replace(wants.PHOTO, wants.TAKEN.format(photo=wants.typed(photo)))


def main(argv):
    try:
        if len(argv) == 1 and argv[0].lower().endswith(PICTURES):
            art = Path(argv[0])
            with art.open("rb") as file:
                locked = TAG[4:] in file.read(64)
            if locked:
                print(json.dumps(read_camera(art), indent=2))
            elif signed(art):
                raise RuntimeError(f"{art} is a picture these commands took of a model. Name the design it was built from")
            else:
                print(wants.SIDES.format(art=art.name, folder=wants.typed(art.absolute().parent)))
            return 0
        args = parse(argv)
        with record.timed(args.files, "texturing" if args.to_paint else "testing", "look.py", begin=False):
            with tempfile.TemporaryDirectory(prefix="look-") as work:
                text = inspect(args, Path(work))
            if not (args.part or args.seams) and wants.PHOTO in text and len(args.files) == 1 and not args.facts:
                text = photographed(args, text)
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("error: inspection interrupted", file=sys.stderr)
        return 130
    unfinished = any(line.startswith("NOT FINISHED") for line in text.splitlines())
    if len(args.files) == 1 and not args.seams:
        text += "".join(line + "\n" for line in card.told(args.files[0], args.card))
    print(text, end="")
    return int(not (args.part or args.seams) and unfinished)


if __name__ == "__main__":
    unwind()
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
