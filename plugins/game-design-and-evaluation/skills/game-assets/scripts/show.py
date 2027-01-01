#!/usr/bin/env python3
"""Show 3D models at their best: a page of pictures, sides and numbers, for one model or for any number side by side.

  python3 show.py lantern.glb                      a page about it, as lantern.png
  python3 show.py Before=old.glb After=new.glb     two versions side by side, and as one that's cut in half
  python3 show.py Before=old.glb After=new.glb --near handle glass --pictures closeups
                                                   two places close up in both, each picture in a file of its own. handle and glass are what this
                                                   lantern's own file calls them. Your model has names of its own, and --explain lists them
  python3 show.py lantern.glb -o lantern.html      a page for a browser, where the model can be turned
  python3 show.py lantern.glb -o lantern.mp4       a film that loops

Opens .blend .glb .gltf .fbx .obj .ply .stl and .usd files.
A .py builds a model in Blender. Only name scripts you trust. Needs Blender, which is free: https://www.blender.org/download/
Under Windows it's py in place of python3.

  python3 show.py --check                          whether everything it needs is here
  python3 show.py lantern.glb --explain            the names of its parts, what it would settle by itself, and how to have each thing otherwise
  python3 show.py --list                           every part, look, light and background there is to choose from
  python3 show.py --help near                      what one option is for
  python3 show.py --help all                       every option, and more examples
"""
import argparse
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if not (HERE / "asking.py").is_file():
    sys.exit("error: show.py can't work alone. The rest of it is in the folder it comes from, so take that whole folder. Or take the one file that has everything in it:\n"
             "https://github.com/DevGuyRash/agent-tooling/releases/download/show-anywhere/show-anywhere.py")
if str(HERE) not in sys.path:  # Blender starts this without saying where it lies
    sys.path.insert(0, str(HERE))

import asking  # noqa: E402
import facts.limits as limits  # noqa: E402
import laying  # noqa: E402
import look  # noqa: E402
import looks  # noqa: E402
import making  # noqa: E402
import menu  # noqa: E402
import own  # noqa: E402
import packs  # noqa: E402
from photo import upright  # noqa: E402
from photo.work import QUALITIES, Trouble  # noqa: E402
import revisions  # noqa: E402
from rigs import SIDES  # noqa: E402
import singles  # noqa: E402
import typed  # noqa: E402

# What --help all begins with.
MORE = """What to ask for, by example. Under Windows it's py in place of python3, and without a Python of your own Blender does as well: blender -b -P show.py -- lantern.glb

  show.py lantern.glb                              lantern.png: the thing itself, every side, what's under its colours, how big it is, how it moves, its numbers
  show.py lantern.glb -o lantern.html              the same page for a browser, in one file that anybody can open. The model in it can be turned
  show.py lantern.glb -o lantern.mp4               a film that loops: the model turns in front of its name and moves if it can. --light and --world film it there
  show.py lantern.glb --words "make me a lantern" --match drawing.png --by "GPT-6.3 Astra" --effort medium --took "6 min"
                                                   with what was asked for, the picture it was to match, and who made it
  show.py Before=old.glb After=new.glb             side by side, from the same places and on the same scales
  show.py models/ --parts wall                     everything in a folder, each on a small cover of its own
  show.py lantern.glb --parts cover around         only these parts. --list parts names them all
  show.py lantern.glb --stage uv ao                two stages of making it: what there is to see of each, and its numbers. all is the whole way
  show.py Before=old.glb After=new.glb --near handle glass
                                                   and these places close up in both. They go by the names that the model itself has for them, whatever it is: head, wheel_3, Iron
  show.py lantern.glb --explain                    tells those names, among other things. So does an answer to one that isn't there
  show.py lantern.glb --near handle@left handle@40,5@x2
                                                   a place from its left side, and from another side twice as close
  show.py Before=old.glb After=new.glb --near handle glass --pictures closeups --dots 2048 glass=4096
                                                   every close-up as a file of its own, 2048 dots along its longer side, and those of the glass 4096
  show.py lantern.glb --look dusk                  in another look. Unless you say, it's made from the model's own colours
  show.py lantern.glb --try looks                  the model in every look, to choose by eye. lights and worlds are the others there are
  show.py lantern.glb --photo --light forge        and the finished picture by itself, by the light of a set-up. --world puts it in a background
  show.py lantern.glb --keep                       keeps its pictures in lantern.show/, and then
  show.py lantern.show --look ember                other words, parts or colours take seconds
  show.py lantern.glb --inspect                    every side and detail of it on numbered sheets, kept for whoever asks next
  show.py --list                                   everything there is to choose from
  show.py lantern.glb --explain                    what it would settle by itself for this model, why, and how to have each thing otherwise
  show.py --check lantern.glb                      what's here to work with, and what a model is missing
  show.py --new number budget.py                   a number of your own to begin with, such as a limit your studio has. place, look and part are the others there are
  show.py lantern.glb --with budget.py             a page with it. Such a file is a program, so only bring one whose maker you trust
  show.py --pack show-anywhere.py                  all of this in one file, for somebody who only has Blender

Opens .blend .glb .gltf .fbx .obj .ply .stl and .usd files.
A .py builds a model in Blender. Only name scripts you trust. A flat picture can stand among them on a cover. What's written for the models, such as --by, takes one for all of
them or one for each. Needs Blender, where its installer puts it, on PATH or named in BLENDER.
"""


def angles(text):
    """'-30,12' as degrees round from the front toward the model's own left, and up. Or a side by its name."""
    if found := asking.view_of(text):
        return list(found)
    raise argparse.ArgumentTypeError(f"{text!r} is no place for a camera. Give degrees round and up, as --view=-30,12, or one of: {', '.join(SIDES)}")


def shape(text):
    """'16:9' as how wide that is for each unit it's tall."""
    try:
        wide, tall = (float(part) for part in text.split(":"))
        if 0.2 <= wide / tall <= 5:
            return wide / tall
    except (ValueError, ZeroDivisionError):
        pass
    raise argparse.ArgumentTypeError(f"{text!r} is no shape for a picture. Give one such as 16:9, up to five times as wide as tall or as tall as wide")


def ours(text):
    """The same text with what these commands are called here, which is another name in the packed file. What stands in the second column stays in it."""
    called = own.typed(own.COMMAND)
    longer = " " * (len(called) - len("show.py"))
    return "\n".join(longer + line if line.startswith(" " * 20) else line for line in text.splitlines()).replace("show.py", called)


class Help(argparse.Action):
    """--help by itself says how to begin, with the name of an option what that's for, and with "all" everything."""

    def __call__(self, reader, _, asked, option=None):
        if asked in ("", "all"):
            print(ours(__doc__) if not asked else reader.format_help().rstrip("\n"))
        elif about := reader.about(asked):
            print(about)
        else:
            names = [name.lstrip("-") for one in reader._actions for name in one.option_strings]
            reader.error(f"no option is called {asked}.{typed.hint(asked.lstrip('-'), names)} --help all tells every one, and --list the parts, looks and backgrounds there are")
        reader.exit()


def parser():
    p = typed.Reader(prog=own.COMMAND, usage="%(prog)s FILE [FILE ...] [options]", description=ours(MORE), add_help=False)
    p.add_argument("files", nargs="*", type=revisions.model, metavar="FILE", help="models, as FILE or NAME=FILE, a folder of them, a .show folder kept from before, or a .json that says the same as these options")
    p.add_argument("-o", "--out", nargs="+", metavar="PAGE", help="where it goes: .png for a picture, .html for a browser, .mp4 for a film, or several of them. NAME.png unless you say")
    p.add_argument("-h", "--help", nargs="?", const="", action=Help, metavar="OPTION", help="how to begin, what one option is for, or all of this with --help all")
    said = p.add_argument_group("what's said about them")
    said.add_argument("--title", help="the name across the page")
    said.add_argument("--names", nargs="+", metavar="NAME", help="what to call them, in their order. The same as NAME=FILE, for models that a folder brings")
    said.add_argument("--words", nargs="+", metavar="TEXT", help="what was asked for, in the words it was asked in")
    said.add_argument("--match", nargs="+", metavar="PICTURE", help="the picture it was to match")
    said.add_argument("--by", nargs="+", metavar="WHO", help="the AI model or the person who made it")
    said.add_argument("--effort", nargs="+", metavar="LEVEL", help="how hard it thought, as medium or 25")
    said.add_argument("--took", nargs="+", metavar="TIME", help="how long it took to make")
    said.add_argument("--note", nargs="+", metavar="TEXT", help="anything else to say under its name")
    said.add_argument("--fact", dest="facts", action="extend", nargs="+", metavar="NAME=TEXT", help="numbers of your own to go with those that are measured, as 'Tries=3'. For several models that's for all of them, and 'Tries=3' 'Tries=5' gives each its own, in their order")
    said.add_argument("--up", nargs="+", metavar="SIDE", help=f"which of its sides belongs on top, for a model that comes out lying down: {', '.join(upright.SIDES)}, or above for one that's fine")
    page = p.add_argument_group("what's on the page")
    page.add_argument("--parts", nargs="+", metavar="PART", help=f"parts by name, or a ready-made page: {', '.join(asking.PAGES)}")
    page.add_argument("--stage", dest="stages", nargs="+", metavar="STAGE", help="a page of these stages of making a model, with what there is to see of each and its numbers: stages, "
                      "whole phases such as maps, words of the trade such as ao, or all. --list stages names them")
    page.add_argument("--numbers", nargs="+", metavar="NUMBER", help="which numbers, by name or by stage")
    page.add_argument("--role", nargs="+", metavar="ROLE", help=f"what it's for in the game, which decides what's heavy: {', '.join(limits.ROLES)}")
    page.add_argument("--target", choices=limits.TARGETS, help="the machine it has to run on")
    page.add_argument("--units", choices=("metric", "imperial"), help="metres or feet, metric unless you say")
    page.add_argument("--sides", nargs="+", metavar="SIDE", help="which sides, in order")
    page.add_argument("--skins", nargs="+", metavar="SKIN", help="what it's dressed in where a part shows what's under its colours. --list skins names them")
    page.add_argument("--world", dest="worlds", nargs="+", metavar="PLACE", help="show it in these backgrounds too, and in the first of them for the finished picture. --list worlds names them")
    page.add_argument("--light", metavar="SET-UP", help="a set-up of camera, light and ground for the finished picture and for a film, by name or auto. --list lights names them")
    page.add_argument("--plain-world", dest="hidden", action="store_const", const=False, help="backgrounds without the things that are hidden in them")
    page.add_argument("--ground", action=argparse.BooleanOptionalAction, default=None, help="show the floor or backdrop that a model was photographed on as part of it. A bare sheet far larger than all the rest is left out unless you say")
    page.add_argument("--clips", nargs="+", metavar="CLIP", help="which movements")
    page.add_argument("--near", action="extend", nargs="+", metavar="PLACE", help="these places from close by, in every model. PLACE is a name out of your own model: of a part, a bone or a material, whatever those are called there, such as "
                      "head, wheel_3 or Iron. --explain tells them. 'gold*' is for all parts that begin so, and 'Before=Head,After=face_head' where each model calls it something else. After @ stands from where "
                      "it's seen, as head@left or head@40,5, and how much closer, as head@x2, or both. The same place can be named several times")
    page.add_argument("--view", type=angles, metavar="ROUND,UP", help="where the large pictures are taken from: degrees from the front toward the model's own left, and up")
    page.add_argument("--match-view", type=angles, metavar="ROUND,UP", help="where the picture to match was taken from")
    page.add_argument("--earlier", nargs="+", metavar="STAGE=FILE", help="how it looked at earlier stages, as blocking=rough.blend, so that a page of those stages can show the real thing")
    page.add_argument("--shape", type=shape, metavar="WIDE:TALL", help="the shape of the finished picture, 3:2 unless you say")
    page.add_argument("--columns", type=int, metavar="N", help="how many models stand side by side")
    page.add_argument("--set", dest="settings", nargs="+", metavar="PART.NAME=VALUE", help="anything else about a part, as moves.many=12. --list settings tells all there are")
    films = p.add_argument_group("a film")
    films.add_argument("--seconds", type=float, metavar="N", help="about how long the loop is. It comes out as near to that as whole movements of the model fit. Unless you say, it's as long as the background or the set-up likes, or 12")
    films.add_argument("--fps", type=int, metavar="N", help="how many pictures a second, 24 unless you say")
    dress = p.add_argument_group("how it looks")
    dress.add_argument("--look", metavar="LOOK", help="a look by name, a colour to make one from as '#24403f', or auto")
    dress.add_argument("--letters", choices=looks.VOICES, help="what headings are set in. Each look has one of these unless you say")
    dress.add_argument("--eyes", choices=asking.EYES, help="whose eyes it's for. A person gets large pages. An agent gets pictures of up to 2000 dots each way, because its viewer shrinks "
                       "anything larger until small words can't be read. That's what you get with --stage unless you say")
    dress.add_argument("--wide", type=int, metavar="DOTS", help="how wide a picture is: 2400 unless you say, or 3840 for the finished picture by itself")
    dress.add_argument("--tall", type=int, metavar="DOTS", help="how tall a picture may get before the page goes on in the next one: 8000 unless you say. 0 is never")
    dress.add_argument("--quality", choices=QUALITIES, help="draft in seconds, good, or best for a last picture")
    dress.add_argument("--engine", choices=("auto", "gpu", "quick", "cpu"), help="what draws: gpu and cpu follow every ray of light, quick draws the way a game does")
    dress.add_argument("--seed", type=int, metavar="N", help="another draw of what's left to chance, such as the fine noise of light and where the grass of a background grows: 0 unless you say. The same seed "
                       "gives the same page")
    does = p.add_argument_group("besides a page")
    does.add_argument("--inspect", action="store_true", help="look a model over, or two versions of one side by side: a film goes round it and up close to whatever matters, and its best moments come "
                      "on numbered sheets. They stay in a folder beside the model, so that the next one who asks has them at once")
    does.add_argument("--film", action="store_true", help="the film of that as well, which takes minutes")
    does.add_argument("--frames", type=int, nargs="+", metavar="N", help="only these pictures of that film, large")
    does.add_argument("--open", action="store_true", help="show what was made in a browser as soon as it's done")
    does.add_argument("--photo", nargs="?", const="", metavar="FILE.png", help="also the finished picture by itself, 3840 dots wide and without a page around it. --parts photo gives only that")
    does.add_argument("--pictures", nargs="?", const="", metavar="FOLDER", help="every picture of the page as a file of its own in this folder, without a word on it, in place of the page. With -o there's the page as well. "
                      "Where --near names places, it's only those unless --parts says more")
    does.add_argument("--dots", nargs="+", default=[], metavar="N", help=f"how large the files of --pictures are along their longer side, {singles.USUAL} dots unless you say, up to {singles.MOST}. Twice as many take about four times as long, and the "
                      "largest can take ten minutes each. After the number, NAME=4096 says it for some of them: by a "
                      "place that --near names, as head=4096, by how their names begin, as 'gold*=4096', by a part of the page, as cover=4096, or by the name of one file. --explain tells all of these")
    does.add_argument("--try", dest="try_", choices=("looks", "lights", "worlds"), help="your model in each of them, to choose by eye")
    does.add_argument("--list", nargs="?", const="", metavar="WHAT", help="what there is to choose from. Name a kind or a stage for more")
    does.add_argument("--explain", action="store_true", help="what the page would settle by itself for these models, why, and how to have each thing otherwise. Makes no page. Versions of one thing are held against each other for it, which takes small pictures of them the first time")
    does.add_argument("--check", action="store_true", help="check models and extensions. A .py defining a place, look, part or number is checked as one. Use NAME=FILE.py to check it as a model")
    does.add_argument("--new", choices=own.KINDS, help="make one of your own: say what it has to have and what there is to make it with, or, given the name of a file that ends in .py, write a beginning there that works")
    does.add_argument("--with", dest="own", action="extend", nargs="+", default=[], metavar="FILE.py", help="a background, a look, a part or a number of your own, which then stands in every list beside those that come with this. "
                      "Such a file is a program, so only name one whose maker you trust. --new makes one")
    does.add_argument("--packs", action="store_true", help="the packs of extra things for backgrounds: how large, where from, and which are here")
    does.add_argument("--get", metavar="PACK", help="fetch a pack. It says how large it is and where it's from, and does nothing without --yes")
    does.add_argument("--yes", action="store_true", help="whoever this computer belongs to has said yes to that")
    does.add_argument("--pack", metavar="FILE.py", help="write all of this into one file that runs by itself")
    does.add_argument("--keep", action="store_true", help="keep the pictures in a .show folder beside the page, so that the next one takes seconds")
    does.add_argument("--fresh", action="store_true", help="take every picture again, also those that were kept")
    does.add_argument("--jobs", type=int, metavar="N", help="how many Blenders may work at once")
    does.add_argument("--trace", action="store_true", help="show what Blender says")
    return p


def main(argv):
    args = parser().parse_args(argv)
    tell = lambda text: print(text, flush=True)
    try:
        args.own, others = own.told_from(args.own)
        args.files += others
        files = [one for one in args.files if args.check and own.extension(one)]  # which are named to be checked, so they may be run
        args.files = [one for one in args.files if one not in files]
        with own.brought([*args.own, *files]) as there:
            args.things = [name for name, (_, file) in there.items() if file.name in {Path(one).name for one in files}]
            return done(args, tell)
    except (Trouble, laying.Cannot, ValueError, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("error: stopped", file=sys.stderr)
        return 130


def done(args, tell):
    """Does what was asked for. Gives back what the command ends with, 0 where all is well."""
    if args.list is not None:
        tell(menu.listed(args.list) if args.list else menu.short())
    elif args.packs:
        tell("\n".join(map(packs.told, packs.known())) or "no packs yet. Everything there is comes with these commands")
    elif args.get:
        return 0 if packs.get(args.get, args.yes, tell) else 1
    elif args.pack:
        import packing

        if args.own:
            raise Trouble("--pack takes only what comes with these commands. Hand a file of your own on beside it, for --with")
        tell(packing.pack(Path(args.pack).absolute()))
    elif args.new:
        tell(own.begun(args.new, Path(args.files[0])) if args.files else own.guide(args.new))
    elif args.check:
        import checking

        return checking.check(args.files, args.things, tell, args.engine or "auto", args.jobs)
    else:
        making.make(args, tell)
    return 0


def run():
    look.unwind()
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:]
    if "bpy" in sys.modules:  # started as blender -b -P show.py -- lantern.glb, by a Blender that may be nowhere on PATH
        os.environ.setdefault("BLENDER", sys.modules["bpy"].app.binary_path)
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sys.exit(main(argv))


if __name__ == "__main__":
    run()
