"""Makes what was asked for: reads the models, lays the page out, has its pictures taken, and puts what comes out where it belongs. Plain Python."""
from itertools import groupby
import os
from pathlib import Path
import tempfile
import time
import webbrowser

import asking
from belongings import near
import browsing
from explaining import chosen, explained
from figures import every
from figures.alone import OTHERS
import joined
import laying
import look
import looks
from photo.work import Trouble, Works
from rigs.repertoire import Turn
import signing

PHOTO, COVER = 3840, 1100  # dots across the finished picture by itself, and across a cover that's shown among others


def make(args, tell):
    models, options, home = asking.gathered(args, tell)
    if not models:
        raise Trouble("name a model to show, such as show.py lantern.glb. --help has more, and --list says what there is to choose from")
    if options["stages"]:
        options["eyes"] = options["eyes"] or "agent"
        if not options["parts"]:
            options["parts"] = ["way"] if options["stages"] == ["all"] and "way" in every() else ["cover"] if options["eyes"] == "person" else []
    if args.try_:
        options["parts"] = [args.try_]
    if args.inspect or args.frames:
        from inspecting import inspect  # that file takes some of this one

        start = time.time()
        inspect(args, models, options, tell)
        tell(f"done in {time.time() - start:.0f} s")
        return
    ask = asking.asked(models, options)
    if not options["numbers"] and not ask.stages:
        ask.names = laying.counted(ask)
    marked = lambda out, sheet=1: signing.mark([one["file"] for one in models], out, *[args.try_] * bool(args.try_), sheet=sheet)
    outs = wanted(args, ask, models, home, marked, tell)
    photo = args.photo is not None and Path(args.photo or outs[0].with_name(outs[0].stem + "-photo.png")).absolute()
    allowed(outs, photo, models, options)
    if args.photo == "" and signing.taken(photo, marked(photo), signing.read(outs[0])):  # nobody asked for that name
        raise Trouble(signing.stays(photo))
    start = time.time()
    with tempfile.TemporaryDirectory(prefix="show-") as scratch:
        keep = home or (outs[0].with_suffix(".show") if args.keep else None)
        written = lambda: asking.written_down(models, options, keep, marked(keep / asking.KEPT))
        if keep:
            signing.folder(keep, asking.KEPT)
            if not (keep / asking.KEPT).exists():  # which says whose it is, also if this is stopped on the way
                signing.note(written(), keep / asking.KEPT)
        with Works(keep or Path(scratch), Path(scratch), options["quality"], options["engine"], args.jobs, tell, args.fresh, args.trace, options["seed"]) as works:
            made = Making(ask, works, options, marked, tell)
            if args.try_ == "looks":
                ask.covers = made.covers(models[:1])
            if args.explain:
                ask.naming = True
                made.meet()
                tell("\n".join(explained(ask, made.page(), made.wide, made.tall)))
                return
            made.all(outs, photo)
        if keep:
            works.shelf.tidy()
            signing.note(written(), keep / asking.KEPT)
            tell(f"kept: {shorter(keep)}, {weight(keep)}. show.py {shorter(keep)} with other options takes seconds")
    left = [f"{part}, because {why.removeprefix('because ')}" for part, why in laying.left_out(ask) if why != laying.FLAT] if any(out.suffix != ".mp4" for out in outs) and not args.parts and not args.try_ else []
    if left:
        tell("not on it: " + "; ".join(left))
    if any(out.suffix != ".mp4" for out in outs) and chosen(ask):
        tell(chosen(ask))
    if made.shrinks:
        tell(f"for an agent: your viewer shrinks {made.shrinks}.png until its words can't be read. The same command with --eyes agent -o {made.shrinks}-to-read.png at its end makes sheets that you see as they are")
    tell(f"done in {time.time() - start:.0f} s")
    if args.open:
        for out in outs + [photo] * bool(photo):
            webbrowser.open(out.as_uri())


def wanted(args, ask, models, home, marked, tell):
    """Where the page goes. A name that nobody asked for never takes the place of something else."""
    if args.out:
        return [Path(out).absolute() for out in args.out]
    name = Path(models[0]["file"]).stem if len(models) == 1 else "-".join("".join(c if c.isalnum() else " " for c in ask.title.lower()).split())
    plain = home.with_suffix(".png") if home else Path(f"{name}{'-' + args.try_ if args.try_ else ''}.png").absolute()
    out = signing.free(plain, marked(plain))
    if signing.theirs(plain):
        tell(f"{plain.name} is a picture that these commands didn't make, so it stays, and the page goes to {out.name}")
    return [out]


def allowed(outs, photo, models, options):
    """Stops before anything is made that couldn't be put where it's asked for, or that nobody could make."""
    for out in outs:
        if out.suffix.lower() not in (".png", ".html", ".mp4"):
            raise Trouble(f"{out.name}: a page ends in .png or .html, and a film in .mp4")
    if len(models) > 1 and any(out.suffix.lower() == ".mp4" for out in outs) and not (options["worlds"] and joined.library("worlds").about(options["worlds"][0]).get("others")):
        raise Trouble("a film shows one model")
    if options["seconds"] is not None and not 0.5 <= options["seconds"] <= 120 or not 1 <= options["fps"] <= 120:
        raise Trouble("--seconds takes 0.5 to 120, and --fps 1 to 120")
    if photo and (photo.suffix.lower() != ".png" or photo in outs):
        raise Trouble(f"--photo {photo.name}: give it a name of its own that ends in .png")
    made = outs + [photo] * bool(photo)
    look.unharmed([one["file"] for one in models] + [one["match"] for one in models if one.get("match")], made)
    for out in made:
        if signing.theirs(out):
            raise Trouble(signing.stays(out))


class Making:
    """marked: gives the mark for whatever goes somewhere, and for one of several sheets of it: see signing.mark()."""

    def __init__(self, ask, works, options, marked, tell):
        self.ask, self.works, self.options, self.marked, self.tell = ask, works, options, marked, tell
        self.scratch, (self.wide, self.tall) = works.scratch, asking.EYES[options["eyes"] or "person"]
        self.wide, self.tall = options["wide"] or self.wide, self.tall if options["tall"] is None else options["tall"]
        self.reads = set()
        self.shrinks = ""  # a page that an agent's viewer would shrink until its words can't be read
        works.up = {model.file: model.up for model in ask.models if model.up}

    def all(self, outs, photo):
        ask, page = self.ask, None
        self.meet()
        for out in sorted(outs, key=lambda out: out.suffix.lower() == ".png" and self.wide <= asking.WIDE * browsing.SHARP):  # whichever shows the pictures largest comes first, and the other takes those
            if out.suffix.lower() == ".mp4":
                self.film(out)
                continue
            page = page or self.page()
            if out.suffix.lower() == ".png":
                self.picture(page, PHOTO if ask.parts == ["photo"] and not self.options["wide"] else self.wide, out)
            else:
                rough = self.scratch / "page.html"
                said = browsing.for_browser(ask, self.works, rough, self.marked(out), self.tell)
                signing.put(rough, out)
                self.tell(f"{shorter(out)}: {said}{weight(out)}")
        if photo:
            before, ask.parts, ask.stages = (ask.parts, ask.stages), ["photo"], []
            self.picture(self.page(), PHOTO, photo)
            ask.parts, ask.stages = before
        self.numbers()

    def page(self):
        """Lays the page out, once its parts know all they need."""
        ask = self.ask
        some = laying.every_part(ask)
        if set(laying.reads(ask, [figure for figure, _ in some])) - self.reads:  # how many models there are and what they're like can bring in others than were expected
            self.meet({one for figure, _ in some for one in figure.reads})
        if len(ask.models) > OTHERS + 1 and any(joined.library("worlds").about(world).get("others") for world in ask.worlds):
            self.tell(f"{len(ask.models) - 1} other models are too many for one picture, so each has the first {OTHERS} of them in it")
        for figure, models in some:
            if figure.first:
                figure.first(ask, models, self.works, self.works.known)
        return laying.lay(ask)

    def covers(self, models):
        """The cover of a model in each look that draws whole pages its own way, as {the look: a picture}."""
        out = {}
        for name, look_ in looks.known().items():
            if "parts" in look_:
                self.tell(f"drawing its cover as {look_['says'].partition(':')[0]}")
                ask = asking.asked(models, dict(self.options, look=name, parts=["cover"], near=[]))
                ask.names = laying.counted(ask)
                one = Making(ask, self.works, dict(self.options, tall=0), self.marked, lambda text: None)
                one.meet()
                out[name], = one.picture(one.page(), COVER, self.scratch / f"{name}.png")
        return out

    def meet(self, more=()):
        """Has every model read, and says what's missing from them. One that can't be opened leaves the others their place on the page. more: what to read besides, as figures/ has it."""
        ask, lost, self.reads = self.ask, [], set(laying.reads(self.ask)) | set(more)
        solid = [(model, model) for model in ask.models if not model.flat]
        solid += [(earlier, model) for _, model in solid for earlier in model.earlier.values()]
        wanted = [(one.file, model.picture if one is model else "", i == 0 and not ask.asked_view) for i, (one, model) in enumerate(solid)]
        read = self.works.read(wanted, ask.names, self.options["units"] == "imperial", sorted(self.reads))
        for (one, model), told in zip(solid, read):
            if not isinstance(told, dict):
                lost.append(f"{Path(one.file).name}: {told}")
                if one is model:
                    ask.models.remove(model)
                else:
                    model.earlier = {stage: other for stage, other in model.earlier.items() if other is not one}
                continue
            one.meet(told)
            some = lambda names: f"{', '.join(names[:4])}{' and more' if len(names) > 4 else ''}"
            if (gone := told["missing"]) and not more:
                self.tell(f"{one.name}: {len(gone)} of its pictures can't be found, so what wears them shows pink or black: {some(gone)}")
            if (names := told["strangers"]) and not more:
                are, them = ("isn't", "it") if len(names) == 1 else ("aren't", "them")
                self.tell(f"{one.name}: {len(names)} of the files it names {are} opened, since only pictures and data inside its own folder are: {some(names)}. What wears {them} shows pink. "
                          f"If {'it belongs' if len(names) == 1 else 'they belong'} to the model, put {them} in there and have it name {them} there")
            if (names := told["borrowed"]) and not more:
                self.tell(f"{one.name} wears files from outside its own folder, so they're to be seen in whatever is made of it: {some(names)}")
        if lost and not ask.models:
            raise Trouble("\n".join(lost))
        for one in lost:
            self.tell(f"left out: {one}")
        if not more and (lying := [model for model in ask.models if model.told.get("lies")]):
            tops = " ".join(model.told.get("lies") or model.up or "above" for model in ask.models)
            self.tell(f"{', '.join(model.name for model in lying)} may be lying down, since the side that's flat to stand on isn't underneath. --up {tops} stands {'it' if len(lying) == 1 else 'them'} up")
        ask.settle()

    def picture(self, page, wide, out):
        """Paints a page that many dots wide, once its pictures are taken. A long one becomes several pictures, which go on where the one before ends. Gives them all back."""
        works, scale = self.works, wide / page.wide
        cuts = laying.sheets(page, self.tall / scale) if self.tall else [(0, page.tall)]
        name = lambda i: out if i == 1 else out.with_name(f"{out.stem}-{i}{out.suffix}")
        if signing.theirs(out):
            raise Trouble(signing.stays(out))
        was = signing.read(out).rpartition(" ")[0]  # whose page is replaced, along with every sheet it goes on in
        mine = lambda i: not signing.theirs(name(i)) and signing.read(name(i)) in (self.marked(name(i), i), f"{was} {i}")
        if other := next((name(i) for i in range(2, len(cuts) + 1) if os.path.lexists(name(i)) and not mine(i)), None):  # nobody asked for those names
            raise Trouble(f"the page needs {len(cuts)} pictures, and {signing.stays(other)}")
        sheets = [(cut, self.scratch / f"page-{i}.png", signing.notes(self.marked(name(i), i))) for i, cut in enumerate(cuts, 1)]
        sizes = works.paint(laying.filled(page, laying.taken(laying.wanted([page], scale), works)), page.wide, page.tall, scale, sheets)
        for i, ((_, rough, _), size) in enumerate(zip(sheets, sizes), 1):
            signing.put(rough, name(i))
            self.tell(f"{shorter(name(i))}: {size[0]} x {size[1]}, {weight(name(i))}" + (f", {i} of {len(sheets)}" if len(sheets) > 1 else ""))
        if max(map(max, sizes)) > 1.4 * asking.EYES["agent"][1] and any(mark.kind == "words" for mark in page.marks):
            self.shrinks = out.stem
        i = len(cuts) + 1
        while os.path.lexists(name(i)) and mine(i):  # what's left of a longer one
            name(i).unlink()
            i += 1
        return [name(i) for i in range(1, len(sheets) + 1)]

    def film(self, out):
        ask, options, rough = self.ask, self.options, self.scratch / "film.mp4"
        told = laying.film(ask, ask.models[0], options["seconds"], options["fps"], (options["wide"] or 1920) // 2 * 2, self.works)
        self.works.film(told, rough)
        signing.on_film(rough, self.marked(out))
        signing.put(rough, out)
        moves = ", ".join(turn.name + (f" {turn.times} times" if turn.times > 1 else "") for turn in (Turn(*turn) for turn in told["turns"]))
        self.tell(f"{shorter(out)}: {told['dots'][0]} x {told['dots'][1]}, a loop of {told['seconds']:.3g} s, {weight(out)}" + (f". It plays {moves}" if moves else ""))

    def numbers(self, close=12):
        """The numbers as text, for whoever can't read them off a picture: by the stage of making a model that they're for, or in one line for each where there are more than a few."""
        solid = [model for model in self.ask.models if not model.flat]
        if not solid or not any(model.numbers for model in solid):
            return
        said = lambda number: f"{number['title'].lower()} {number['said']}" + (f" ({'wrong' if number['wrong'] else number['word']})" if number["wrong"] or number["word"] else "")
        self.tell(self.ask.judged)
        for model in solid:
            known = [number for number in model.numbers if number["state"] == "known"]
            if len(solid) > close:
                self.tell(f"{model.name}: " + ", ".join(map(said, known)))
                continue
            self.tell(f"{model.name}:")
            for stage, some in groupby(known, key=lambda number: number["stage"]):
                self.tell(f"  {stage or 'as told'}: " + ", ".join(map(said, some)))
        if not self.ask.named and not self.ask.stages and self.ask.paper and any(area["name"] == "numbers" for area in self.ask.paper.areas):
            self.tell("The page shows the few of these that say most. --numbers all puts every one there, and --stage tells what they mean")
        if self.ask.lacking:
            self.tell("nothing to show for: " + "; ".join(f"{stage}, {why}" for stage, why in self.ask.lacking))


def shorter(path):
    return min(near(path), str(path), key=len)


def weight(path):
    size = sum(one.stat().st_size for one in path.rglob("*") if one.is_file()) if path.is_dir() else path.stat().st_size
    return f"{size / 1e6:.1f} MB" if size >= 1e5 else f"{size / 1e3:.0f} kB"
