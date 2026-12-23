#!/usr/bin/env python3
"""Find where a picture was taken from, and read real positions off it, before you build.

  sight.py points.txt -o measured.json

points.txt names the pictures, the points, and where you see each point:

  view side = car.png                 a part of a sheet: side = sheet.png 660,0,658,450
  view rear = back.jpg

  point hub    -0.8  -1.3  0.35       a rough guess in metres, X right, Y back, Z up
  point tyre   =hub  =hub  =0         = marks what you know for sure, a number or
  point badge  =0    -2    0.7        the same as another point's

  side hub 412 630                    pixels from that view's own top left corner
  side tyre 410 702
  rear hub 188 655
  rear ~hub 633 655                   ~ is its twin on the other side of X = 0

Stand the thing on Z = 0, facing -Y, with its middle on X = 0. Mark corners, centres
of wheels and bolts, tips and where things touch the ground, 8 or more per picture
and far apart. A point seen in two pictures, or together with its twin, gets a real
depth. One seen once keeps your guess, unless = settles it, and shows a ?. Give one
size you know with =, or everything is only as big as you guessed.

It prints each camera, each point and the marks that disagree. Look at measured.png
too. It shows every mark where you really put it, numbered by its line, and a red
tail to where the rest of them say it should be. Move what's off and run it again.
Then build from it:

  import sys; sys.path.append("THE FOLDER THIS FILE IS IN")
  from views import load
  seen = load("measured.json")
  seen.points["hub"]
  side = seen["side"]
  side.at([(850, 727), (905, 731)], x=-0.8)      pixels on a plane you know
  side.between([(80, 90), (95, 140)], a, b)      a pipe, hose or limb between two known ends
  side.on(body, [(300, 410)])                    pixels on something already built
  side.size(34, at=a)                            34 pixels as metres, at that distance
  side.camera()                                  the same camera in Blender, for
                                                 look.py car.blend --view camera --beside car.png
Requires Python 3.9+, and Blender on PATH or in BLENDER.
"""

import argparse
from pathlib import Path
import re
import sys
import tempfile

sys.dont_write_bytecode = True
import look
import record
import wants

VIEW = re.compile(r"view\s+(\S+)\s*=\s*(.+?\.(?:png|jpe?g|webp))(?:\s+(\d+),(\d+),(\d+),(\d+))?", re.IGNORECASE)
NUMBER = re.compile(r"-?(?:\d+\.?\d*|\.\d+)")


def read(path):
    """The views, points and marks in a points file."""
    views, points, marks = {}, {}, []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        words = line.split()
        if words[0] == "view":
            if not (named := VIEW.fullmatch(line)):
                raise RuntimeError(f"line {number}: write it as view NAME = PICTURE.png, or add X,Y,WIDTH,HEIGHT")
            art = path.parent / named[2]
            art = art if art.is_file() else Path(named[2])
            if not art.is_file():
                raise RuntimeError(f"line {number}: no picture at {named[2]}")
            crop = [int(v) for v in named.group(3, 4, 5, 6)] if named[3] else [0, 0, *look.picture_size(art)]
            views[named[1]] = {"art": str(art.absolute()), "crop": crop}
        elif words[0] == "point":
            if len(words) != 5:
                raise RuntimeError(f"line {number}: write it as point NAME X Y Z")
            place = []
            for word in words[2:]:
                sure, value = word.startswith("="), word.lstrip("=")
                if not NUMBER.fullmatch(value) and not sure:
                    raise RuntimeError(f"line {number}: {word} isn't a number, or = and a point's name")
                place.append([sure, float(value) if NUMBER.fullmatch(value) else value])
            points[words[1]] = place
        elif len(words) >= 4 and all(NUMBER.fullmatch(w) for w in words[2:4]):
            twin, name = words[1].startswith("~"), words[1].lstrip("~")
            pixel = [float(w) for w in words[2:4]]
            marks.append({"view": words[0], "point": name, "twin": twin, "pixel": pixel, "line": number})
        else:
            raise RuntimeError(f"line {number} isn't a view, a point or a mark: {line}")
    for mark in marks:
        for kind, known in (("view", views), ("point", points)):
            if mark[kind] not in known:
                raise RuntimeError(f"line {mark['line']}: there's no {kind} called {mark[kind]}")
    for name, place in points.items():
        for _, value in place:
            if isinstance(value, str) and value not in points:
                raise RuntimeError(f"point {name}: there's no point called {value}")
    for name, view in views.items():
        own = [mark for mark in marks if mark["view"] == name]
        if len(own) < 6:
            raise RuntimeError(f"{name} needs at least 6 marks, far apart")
        for mark, pixel in zip(own, look.on_the_part([mark["pixel"] for mark in own], view["crop"])):
            mark["pixel"] = pixel
    if not views:
        raise RuntimeError("name a picture first, view NAME = PICTURE.png")
    return {"views": views, "points": points, "marks": marks}


def main(argv):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    parser.add_argument("points", metavar="POINTS.txt")
    parser.add_argument("-o", "--out", metavar="MEASURED.json", required=True)
    args = parser.parse_args(argv)
    source, out = Path(args.points), Path(args.out)
    if not source.is_file() or out.suffix.lower() != ".json":
        parser.error("give a text file of points, and an output that ends in .json")
    request = argparse.Namespace(**read(source), out=str(out.absolute()))
    marks = out.with_suffix(".png")
    look.unharmed([source, *(view["art"] for view in request.views.values())], [out, marks])
    if marks.exists() and not look.signed(marks):
        raise RuntimeError(f"{marks} is there already, and these commands didn't make it, so it stays. The marks go there, so give the result another name with -o")
    out.parent.mkdir(parents=True, exist_ok=True)
    with record.timed(out, "measuring", "sight.py", file=out), tempfile.TemporaryDirectory(prefix="sight-") as work:
        told = look.run_blender(request, Path(work), "views.py")
        look.sign(marks)
        print(told + f"measured: {out}\nmarks: {marks}")
        print("Look at the marks before you build from them.")
        if len(request.views) == 1:  # with more they have its other sides already
            art = Path(next(iter(request.views.values()))["art"])
            print(wants.SIDES.format(art=art.name, folder=wants.typed(art.parent)))


if __name__ == "__main__":
    look.unwind()
    try:
        main(sys.argv[1:])
    except (RuntimeError, OSError) as error:
        sys.exit(f"error: {error}")
