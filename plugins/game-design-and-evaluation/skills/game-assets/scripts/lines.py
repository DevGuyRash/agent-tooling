#!/usr/bin/env python3
"""See which line of a program made which part of its model.

  python3 lines.py stool.py                    the model in one colour for each line that made some of it, above those lines of the program
  python3 lines.py stool.py --at 812,640       which line made what this dot of that picture shows, and every call on the way there
  python3 lines.py stool.py --at=-.15,0,.2     the same for a place in the model, in metres
  python3 lines.py stool.py --near seat        only what made this part
  python3 lines.py stool.py --line 9           everything that line 9 had a hand in, in red. --line parts.py:9 for another file
  python3 lines.py stool.py --bare             only the model and the numbers on it, and the lines printed
  python3 lines.py stool.py --stats            only print, and every line for itself. --stats size prints only how large each part is

Calls are followed through the program's own files: those beside it or deeper.
What another library does counts for the line that called it. A line that only
moves, scales, bends or paints something isn't named, since the faces were there
before. A program that gathers corners in lists and makes one mesh of them at the
end has only that line to tell. stool.py@HEAD~1 asks the program as it was then.
"""
import argparse
import math
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import look
import revisions
import run
import signing
from typed import Reader


STATS = "triangles", "surface", "size", "place"


def place(text):
    try:
        some = tuple(float(one) for one in text.split(","))
        if len(some) in (2, 3) and all(map(math.isfinite, some)):
            return some
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("give X,Y in dots on the picture or X,Y,Z in metres, after = if the first is negative")


def line(text):
    """A file, or nothing for the program itself, and the number of a line in it."""
    file, _, number = text.rpartition(":")
    if number.isdecimal() and int(number):
        return file, int(number)
    raise argparse.ArgumentTypeError("give the number of a line, or FILE.py:NUMBER")


def parse(argv):
    p = Reader(description=__doc__, allow_abbrev=False)
    p.add_argument("program", type=revisions.model, metavar="PROGRAM.py", help="the Python script that builds the model. It's run, so only name one whose author you trust")
    p.add_argument("--at", type=place, metavar="PLACE", help="print what made this place and draw nothing: X,Y in dots on the picture that the same command without --at draws, or X,Y,Z in metres")
    p.add_argument("--line", type=line, metavar="[FILE:]N", help="show everything that this line had a hand in, by itself or through what it calls")
    p.add_argument("--near", metavar="PART", help="only this part, material or weighted group")
    p.add_argument("--ground", "--all", action="store_true", help="keep the floor or backdrop that a model was photographed on")
    p.add_argument("--bare", action="store_true", help="only the model from both sides with its numbers, for whoever checks it while working")
    p.add_argument("--stats", nargs="*", choices=STATS, metavar="WHAT", help=f"print the lines and draw nothing, with all there is to say about what each made or with those named of {', '.join(STATS)}")
    p.add_argument("--engine", choices=("auto", "cpu"), default="auto", help="cpu draws without a graphics card")
    p.add_argument("-o", "--output", type=Path, help="PNG to write (default PROGRAM.lines.png). Takes the place of an earlier one of ours and of nothing else")
    if "--stats" in argv:  # or it would take the program for something somebody wants to know
        at = argv.index("--stats")
        end = next((i for i in range(at + 1, len(argv)) if argv[i] not in STATS and (argv[i].startswith("-") or "." in argv[i])), len(argv))
        argv = [*argv[:at], *argv[end:], *argv[at:end]]
    args = p.parse_args(argv)
    path = Path(args.program).absolute()
    if path.suffix.lower() != ".py" or not path.is_file():
        p.error(f"{args.program}: give the Python program that builds the model. A saved model doesn't know what made it")
    args.program = path
    args.output = args.output or revisions.beside(path).with_suffix(".lines.png")
    if args.output.suffix.lower() != ".png":
        p.error("give a .png output")
    args.draws = args.stats is None and not args.at
    return args


if __name__ == "__main__":
    settings = parse(sys.argv[1:])
    look.unwind()
    try:
        if settings.draws:
            look.unharmed([settings.program], [settings.output])
            if signing.theirs(settings.output):
                raise RuntimeError(signing.stays(settings.output))
        with tempfile.TemporaryDirectory() as scratch:
            png = Path(scratch) / "lines.png"
            if code := run.play("from gde import made; made.main()", [str(png), *sys.argv[1:]]):
                sys.exit(code)
            if settings.draws:
                signing.sign(png)
                signing.put(png, settings.output)
                print(settings.output)
    except (OSError, RuntimeError) as error:
        sys.exit(f"error: {error}")
