#!/usr/bin/env python3
"""Inspect a game model. Open the PNG named on the last line.

It fails, like a test, while a whole layer is missing, and says which and what to run.

  look.py fox.glb                                   all sides and clips
  look.py fox.glb --clip Run --time .3 --near Paw.L
  look.py fox.glb --view left --as clay -o guide.png
  look.py new.glb --view guide.png --beside drawing.png -o over.png
  look.py scene.glb --view camera --beside picture.png
  look.py scene.glb --from 0,-4 --near Altar        what someone standing there sees
  look.py guide.png                                 camera and projection as JSON

Keep the original guide. A side fits the model. Its PNG locks the camera
even when the model changes. --view camera looks through the file's own camera.
That and a spot to stand both show the file in its own light, if it has any.
--beside shows the drawing, the model and one laid over the other.
Use --as flat for base colours without light and --as night for its own lamps and
glow in the dark, as strong as a game shows them.
Add --clip NAME --time SECONDS to hold a pose. Time starts at the first key.
Blender world metres, Z up, front from -Y. Use --near=-1,0,2 for negative X.
Requires Python 3.9+ and Blender on PATH or set BLENDER to its executable.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import zlib

from wants import MEANT

FORMATS = ".blend .glb .gltf .fbx .obj .ply .stl .usd .usda .usdc .usdz"


STYLES = ("color", "clay", "flat", "night", "wire", "checker", "facing")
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
    p = argparse.ArgumentParser(
        usage="%(prog)s FILE [FILE ...] [options]",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False,
    )
    p.add_argument("files", nargs="+", metavar="FILE", help=FORMATS)
    p.add_argument("-o", "--out", metavar="PNG", help="replace this PNG on success (default: new temporary folder)")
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
    p.add_argument("--beside", metavar="ART", help="compare with a drawing, side by side and laid over each other")
    p.add_argument("--crop", metavar="X,Y,W,H", help="select a panel of ART in pixels from the top left")
    p.add_argument("--near", metavar="PART", help="zoom to a part, material, weighted group or X,Y,Z[,RADIUS]")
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
    if any(value == "" for value in (args.near, args.clip, args.foot, args.out, args.view, args.beside)):
        p.error("names and paths cannot be empty")
    if args.out and (Path(args.out).suffix.lower() != ".png" or Path(args.out).is_symlink()):
        p.error("--out must name a PNG file, not a symbolic link")
    if args.facts and (args.out or args.stand or args.style or args.near or args.beside or args.view):
        p.error("--facts omits pictures, drop the view options")
    standing = bool(args.stand and args.near)
    if standing:
        if args.view:
            p.error("--from with --near is a view of its own, drop --view")
        args.view = "there"
    if args.out:
        unharmed([name for name in (args.beside, args.view) if name], [args.out])
    if args.beside:
        if not Path(args.beside).is_file():
            p.error(f"no picture at {args.beside!r}")
        args.beside = str(Path(args.beside).absolute())
        args.view = args.view or "front"
    elif args.crop is not None:
        p.error("--crop needs a --beside picture")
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
            done = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, cwd=scratch, check=False)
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
    """Stop before anything is written over a file that was read."""
    read = [f for f in read if os.path.exists(f)]
    for new in written:
        if os.path.exists(new) and any(os.path.samefile(new, old) for old in read):
            raise RuntimeError(f"{new} is a file this reads, and it stays as it is. Give the result another name or folder")


def publish(png, path):
    """Stage in the destination directory so a failed copy cannot replace a good picture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".look-", dir=path.parent) as staging:
        os.replace(shutil.copyfile(png, Path(staging) / "sheet.png"), path)


def inspect(args, scratch):
    args.files = [str(Path(name).absolute()) for name in args.files]
    text = run_blender(args, scratch, "scene.py")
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


def main(argv):
    try:
        if len(argv) == 1 and argv[0].lower().endswith(".png"):
            print(json.dumps(read_camera(Path(argv[0])), indent=2))
            return 0
        args = parse(argv)
        with tempfile.TemporaryDirectory(prefix="look-") as work:
            text = inspect(args, Path(work))
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("error: inspection interrupted", file=sys.stderr)
        return 130
    print(text, end="")
    return int("NOT FINISHED" in text)


if __name__ == "__main__":

    def terminate(number, frame):
        # Unwind subprocess.run and the private temporary directory on cancellation.
        raise SystemExit(128 + number)

    signal.signal(signal.SIGTERM, terminate)
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
