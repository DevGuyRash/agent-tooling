"""Stand a model in a place: under a wave of sand, before a black hole. Every place has its own light and weather, moves in a loop, and hides a few things.
A .py model runs in Blender and builds the scene. Only name scripts you trust.

  worlds                                              every place there is, with what each is good for
  worlds --find "wet metal at night"                  the ones that suit what you want to see
  worlds sand-sea                                     all about one, and what hides in it
  worlds sand-sea Fox.glb -o fox.png                  a model in it, from the place's best side
  worlds sand-sea Fox.glb -o fox.png --at 13 --round 90     at another moment, with the model seen from its left
  worlds sand-sea Fox.glb -o fox.png --hidden none    without anything hidden, or name what may be there
  worlds sand-sea Fox.glb -o fox.blend                the scene itself with its whole loop, to go on with in Blender

What each costs is how much memory its picture takes on the graphics card, and how long, with a model as large as a person at 1600x900 on a good card of 2018.
--detail makes any of them lighter.

Run it as python3 scripts/worlds. Opens .blend .glb .fbx .obj and so on. The model stands at its true size, from something held in one hand to a train.
Needs Blender on PATH, or BLENDER set to its executable, and nothing else: no pictures, no downloads.
"""
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path[0] = str(Path(__file__).resolve().parents[1])  # the folder this one lies in, where its neighbours are

import own  # noqa: E402
from photo.work import Trouble, Works  # noqa: E402
import revisions  # noqa: E402
import run  # noqa: E402
from typed import Reader  # noqa: E402
import worlds  # noqa: E402


def pair(text):
    width, height = (int(v) for v in text.lower().split("x"))
    return width, height


def parse(argv):
    p = Reader(prog="worlds", description=__doc__)
    p.add_argument("place", nargs="?", help="its name")
    p.add_argument("model", nargs="*", type=revisions.model, help="a 3D file to stand in it. More of them go to a place that does something with them, which those say who have it")
    p.add_argument("--find", metavar="WORDS", help="look for places by what they show, as 'hard light', 'snow' or 'how glass looks'")
    p.add_argument("-o", "--out", metavar="FILE", help="a .png or a .blend")
    p.add_argument("--at", type=float, metavar="SECOND", help="the moment of the loop to show in a picture, its best one unless you say")
    p.add_argument("--round", type=float, metavar="DEGREES", help="which side of the model to see: 0 its front, 90 its left, 180 its back. The place turns with you")
    p.add_argument("--up", type=float, metavar="DEGREES", help="how far up to look down from")
    p.add_argument("--lens", type=float, metavar="MM", help="24 takes in much, 85 little")
    p.add_argument("--fill", type=float, metavar="SHARE", help="how much of the picture the model takes, as 0.6")
    p.add_argument("--size", type=pair, default=(1600, 900), metavar="WxH")
    p.add_argument("--loop", type=float, metavar="SECONDS", help="how long its loop is, where the place's own length doesn't suit")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--hidden", nargs="+", metavar="NAME", help="which of its hidden things are there: all of them unless you say, 'none', or only those named")
    p.add_argument("--detail", type=float, default=1.0, metavar="SHARE", help="how much of the small stuff there is, as leaves, grass and rain. 0.3 suits a machine with little memory")
    p.add_argument("--seed", type=int, default=0, metavar="N", help="another draw of what's left to chance: where the grass grows, or how something turns out. The same seed gives the same picture")
    p.add_argument("--samples", type=int, default=128, metavar="N", help="how long it looks at every dot")
    p.add_argument("--with", dest="own", action="extend", nargs="+", default=[], metavar="FILE.py", help="places of your own to go with these. Such a file is a program, so only name one whose maker you trust")
    p.add_argument("--engine", choices=("cycles", "eevee", "cpu"), help="cycles draws the light as it is, eevee roughly and fast, cpu uses the processor. The first that this machine's graphics can do unless you say")
    return p, p.parse_args(argv)


def checked(p, args):
    """The same once what's their own is there, or the end with a word on what's wrong."""
    if args.place and args.place not in worlds.names():
        p.error(f"no place called {args.place}. There are: {', '.join(worlds.names())}")
    for model in args.model:
        if not Path(model).is_file():
            p.error(f"{model}: no such file")
    if len(args.model) > 1 and not worlds.about(args.place).get("others"):
        p.error(f"{args.place} takes one model, and has nothing to do with others")
    if bool(args.model) != bool(args.out):
        p.error("a model and -o go together")
    if args.out and Path(args.out).suffix.lower() not in (".png", ".blend"):
        p.error("the output ends in .png or .blend")
    hides = worlds.about(args.place)["hides"] if args.place else {}
    if args.hidden and args.hidden != ["none"] and (unknown := [name for name in args.hidden if name not in hides]):
        p.error(f"{args.place} hides nothing called {unknown[0]}. There are: {', '.join(hides)}")
    return args


def line(name, why=()):
    told = worlds.about(name)
    small, large = told["sizes"]
    costs = f"{told['costs']['memory']:g} GB, {told['costs']['picture']} s a picture"
    others = f" The other models: {told['others']}." if told.get("others") else ""
    return f"{name}: {told['says']}{others} Light: {told['light']}. Shows {', '.join(told['shows'])}. {told['seconds']} s loop, {costs}" + (f"  [{', '.join(why)}]" if why else "")


def main(argv):
    p, args = parse(argv)
    try:
        args.own, others = own.told_from(args.own)
        args.place, *args.model = [*filter(None, [args.place]), *args.model, *others] or [None]
        with own.brought(args.own):
            return done(checked(p, args))
    except (Trouble, ValueError) as error:
        p.error(str(error))


def done(args):
    if args.find:
        found = worlds.find(args.find)
        print("\n".join(line(name, why) for name, why in found) or f"nothing suits that. There are: {', '.join(worlds.names())}")
        return 0
    if not args.place:
        print("\n".join(line(name) for name in worlds.names()))
        return 0
    if not args.model:
        told = worlds.about(args.place)
        print(line(args.place) + "\nHidden in it:\n" + "\n".join(f"  {name}: {what}" for name, what in told["hides"].items()))
        if lacking := worlds.lacking(args.place):
            print(f"Plainer here than it could be, without {', '.join(lacking)}. show.py --get backgrounds has them")
        return 0
    model, *others = map(os.path.abspath, args.model)
    with tempfile.TemporaryDirectory(prefix="show-") as scratch, Works(Path(scratch), Path(scratch), engine="cpu" if args.engine == "cpu" else "auto") as works:
        ask = dict(vars(args), model=model, others=[(Path(file).stem, works.plain(file)) for file in others], out=os.path.abspath(args.out), hidden=True if args.hidden is None else [] if args.hidden == ["none"] else args.hidden)
        os.makedirs(os.path.dirname(ask["out"]), exist_ok=True)
        return run.play(f"import worlds.draw; worlds.draw.main({json.dumps(json.dumps(ask))})", cpu=args.engine == "cpu")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
