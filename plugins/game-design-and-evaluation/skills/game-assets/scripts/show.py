#!/usr/bin/env python3
"""Make the picture to show people: a large portrait, every side and the numbers, on one page.

  show.py Fox.glb -o fox.png                                       one model on its own
  show.py old.glb new.glb -o rescue.png --names Before After       two or more side by side, turned to face the same way
  show.py a.glb b.glb -o two.png --model Opus Astra --effort high  which AI model made each, and how hard it thought
  show.py Fox.blend game/Fox.glb -o fox.png --for master prop      the heavy original and the copy a game loads, with what that saved
  show.py Fox.glb -o fox.png --words "make me a fox" --picture design.png      what was asked for, across the top
  show.py a.glb b.glb -o two.png --picture a.png b.png             or one for each model, above its own
  show.py Fox.glb -o fox.png --photo                               just one good photo of it, with nothing written on it
  show.py Fox.glb -o fox.png --for crowd --on phone                judge its numbers as one of many on a phone

The numbers come from the files. Each runs from green, light work for the machine, to red, heavy. It shows the six that matter most for
what the file is, so a creature shows its bones and a barrel its materials.
Opens .blend .glb .fbx .obj and so on, and flat pictures too.
Needs Blender on PATH, or BLENDER set to its executable.
"""
import argparse
import os
from pathlib import Path
import sys
import tempfile

import look
import stats

PICTURES = (".png", ".jpg", ".jpeg", ".webp")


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
    p.add_argument("--on", dest="target", choices=stats.LIMITS, default="pc", help="the machine it has to run on, a PC or console unless you say")
    size = p.add_mutually_exclusive_group()
    size.add_argument("--short", action="store_true", help="only the large pictures and the numbers")
    size.add_argument("--photo", action="store_true", help="only the large picture of one model, with nothing written on it")
    p.add_argument("--units", choices=("metric", "imperial"), default="metric")
    p.add_argument("--facts", nargs="+", default=[], metavar="TEXT", help="numbers of your own for each, as 'Time to make=8 min;Cost=$2'")
    p.add_argument("--notes", nargs="+", default=[], metavar="TEXT", help="for a flat picture: what to say where its other sides would be")
    p.add_argument("--big", nargs="+", default=[], metavar="PICTURE", help="use these as the large pictures. 'camera' looks through the file's own camera in its own light, which suits a place. 'studio' is the usual one")
    p.add_argument("--words", nargs="+", default=[], metavar="TEXT", help="what was asked for. One goes across the top, one for each file goes above its own")
    p.add_argument("--picture", nargs="+", default=[], metavar="PICTURE", help="the reference or the design, one for all or one for each file")
    p.add_argument("--caption", default="the picture to match", metavar="TEXT", help="what that picture is, when it isn't the one to match, such as 'the design, painted first'")
    args = p.parse_args(argv)
    many = len(args.files)
    if args.photo and many > 1:
        p.error("--photo takes one model")
    for option, given in (("words", args.words), ("picture", args.picture), ("for", args.roles), ("model", args.model), ("effort", args.effort)):
        if len(given) not in (0, 1, many):
            p.error(f"--{option} takes one for all of them or one for each, so 1 or {many}")
    for option in ("names", "under", "facts", "notes", "big"):
        if len(getattr(args, option)) > many:
            p.error(f"--{option} has more entries than there are files")
        setattr(args, option, getattr(args, option) + [""] * (many - len(getattr(args, option))))
    models, efforts = (given * (many if len(given) == 1 else 1) or [""] * many for given in (args.model, args.effort))
    efforts = [f"effort {effort}" if effort.isdigit() else f"{effort} effort" if effort else "" for effort in efforts]
    args.under = [", ".join(filter(None, line)) for line in zip(models, efforts, args.under)]
    args.files = [str(Path(entry).absolute()) for entry in args.files]
    args.big = [b if b in ("", "studio", "camera") else str(Path(b).absolute()) for b in args.big]
    args.picture = [str(Path(path).absolute()) for path in args.picture]
    read = args.files + [b for b in args.big if b not in ("", "studio", "camera")] + args.picture
    for path in read:
        if not Path(path).is_file():
            p.error(f"{path}: no such file")
        if Path(path).suffix.lower() not in (*look.FORMATS.split(), *PICTURES):
            p.error(f"{path}: give a 3D file ({look.FORMATS}) or a picture")
    args.stats = args.stats.split(",") if args.stats else None
    if args.stats and (len(args.stats) > stats.MOST or any(name not in stats.STATS for name in args.stats)):
        p.error(f"--stats takes up to {stats.MOST} of {', '.join(stats.STATS)}")
    if Path(args.out).suffix.lower() != ".png":
        p.error("the page ends in .png")
    look.unharmed(read, [args.out])
    # What the viewer's studio asks for.
    args.engine, args.width, args.style, args.view, args.stand, args.to_paint = "auto", 900, "color", None, None, False
    return args


def main(argv):
    try:
        args = parse(argv)
        with tempfile.TemporaryDirectory(prefix="show-") as work:
            text = look.run_blender(args, Path(work), "page.py")
            look.publish(Path(work, "page.png"), Path(args.out).absolute())
    except (OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(text + f"picture: {os.path.abspath(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
