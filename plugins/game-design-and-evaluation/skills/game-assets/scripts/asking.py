"""What somebody asks to be shown: the models, what's to be said about each, and the page they go on. Plain Python."""
from collections import Counter
import copy
import json
import math
import os
from pathlib import Path
import re
import struct
from types import SimpleNamespace

from belongings import FILES, MODELS, near, own
import facts
from facts import limits
from facts.say import length
import joined
import looks
from own import MISSED, numbers as brought
from photo import coats, upright
from photo.work import Trouble
import rigs
import signing
from typed import hint
import revisions

KEPT = "page.json"  # what a page was asked to be, in the folder where its pictures are kept
PICTURES = ".png .jpg .jpeg .webp".split()


def picture_size(path):
    """How wide and tall a picture is, read off its first bytes."""
    with open(path, "rb") as file:
        head = file.read(64)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            kind = head[12:16]
            if kind == b"VP8X":
                return tuple(int.from_bytes(head[at : at + 3], "little") + 1 for at in (24, 27))
            if kind == b"VP8L":
                bits = int.from_bytes(head[21:25], "little")
                return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
            return tuple(int.from_bytes(head[at : at + 2], "little") & 0x3FFF for at in (26, 28))
        if head[:2] == b"\xff\xd8":
            file.seek(2)
            while (mark := file.read(4)) and len(mark) == 4:
                length = struct.unpack(">H", mark[2:])[0]
                if 0xC0 <= mark[1] <= 0xCF and mark[1] not in (0xC4, 0xC8, 0xCC):
                    tall, wide = struct.unpack(">xHH", file.read(5))
                    return wide, tall
                file.seek(length - 2, 1)
    raise ValueError(f"{path} isn't a picture these commands can read. Give a PNG, JPEG or WebP")


def view_of(text):
    """From where a camera looks, out of '-30,12' or the name of a side: (degrees round from the front toward the model's own left, degrees up). Or None where it's neither."""
    if text in rigs.SIDES:
        return rigs.SIDES[text]
    try:
        around, up = (float(part) for part in text.split(","))
    except ValueError:
        return None
    return (around, up) if math.isfinite(around) and math.isfinite(up) else None


def slug(text):
    """A text as it can stand in the name of a file: small, in one piece, and with letters and figures of any script."""
    return "-".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def listed(names):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def said(file):
    """A name out of the name of a file: 'treasure-chest_v2.glb' becomes 'Treasure chest v2', and one of another moment says which."""
    moment = revisions.moment(file)
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"[-_.]+", " ", Path(file).stem)).split()
    text = " ".join(word if word.isupper() else word.lower() for word in words)
    return (text[:1].upper() + text[1:] or "Untitled") + (f" @ {moment}" if moment else "")


# What somebody may want otherwise about a whole page. Those of its parts lie with them.
SETTINGS = dict(
    margin=(96, "how far everything stays from the sides, in units of a page that is 1600 wide"),
    between=(118, "how far apart its parts are, in the same units"),
    live=(True, "whether a browser gets the models themselves to turn, and not only their pictures"),
    far=(5.4, "how far off the camera stands for the large pictures, in halves of the model's length from corner to corner. At 3 it looms, at 12 it lies flat like a drawing"),
)


def as_told(title, value):
    """Something that somebody said of a model, in the form of a number that was read of it. It never goes by the name of one that is read, whatever somebody calls it."""
    return dict(name=f"said: {title}", title=title, means="", stage="", wrong=False, said=str(value), note="", load=None, word="", value=None, state="known")


class Model:
    """One thing to show. What was read of it is filled in by meet()."""

    def __init__(self, file, name="", by="", effort="", took="", words="", picture="", role="", note="", facts=None, imperial=False):
        self.file, self.name, self.by, self.effort, self.took, self.words, self.picture, self.role, self.note = str(file), name or said(file), by, effort, took, words, picture, role, note
        self.own_facts, self.imperial = dict(facts or {}), imperial
        self.flat = Path(file).suffix.lower() in PICTURES
        self.told, self.numbers, self.clips = {}, [], []
        self.earlier = {}  # how it looked before, as {a stage of making it: another Model}
        self.up = ""  # which of its sides belongs on top, where that isn't the one its file has there
        self.far = SETTINGS["far"][0]  # how far off the camera stands, in halves of its length
        if self.flat:  # a picture stands on the page like a card of the same shape
            wide, tall = picture_size(file)
            half = wide / tall / 2
            self.foot, self.size, self.reach, self.outline = (0.0, 0.0, 0.0), (2 * half, 0.0, 1.0), (4 * half * half + 1) ** 0.5, [(x, 0.0, z) for x in (-half, half) for z in (0.0, 1.0)]

    def meet(self, told):
        self.told = told
        self.size, self.reach, self.clips, self.foot = tuple(told["size"]), told["reach"], told["clips"], told["foot"]
        self.outline = [tuple(point) for point in told["outline"]]
        self.numbers = told["facts"] + [as_told(title, value) for title, value in self.own_facts.items()]

    def outline_of(self, clip):
        """The outermost points of it, through the whole of a movement where one is named, so that nothing leaves its picture on the way."""
        if not clip:
            return self.outline
        return [tuple(point) for point in next(one for one in self.clips if one["name"] == clip)["outline"]]

    @property
    def picture_size(self):
        return picture_size(self.picture)

    @property
    def credit(self):
        """Who made it, how hard they thought and how long it took, as a sentence, or what somebody wrote in its place."""
        effort = f"effort {self.effort}" if self.effort.isdigit() else f"{self.effort} effort" if self.effort and "effort" not in self.effort else self.effort
        made = f"Made by {self.by}" + (f" at {effort}" if effort else "") if self.by else ""
        took = (f", in {self.took}" if made else f"Made in {self.took}") if self.took else ""
        return ". ".join(filter(None, [made + took, self.note]))

    @property
    def made(self):
        """The same as numbers, for the stage that tells how a model came about, along with whatever else somebody said of it."""
        said = {"Made by": self.by, "Effort": self.effort, "Took": self.took, "Asked for": self.words, "Note": self.note}
        return [as_told(title, value) for title, value in said.items() if value] + [number for number in self.numbers if not number["stage"]]

    @property
    def tall(self):
        return length(self.size[2], self.imperial)

    def what(self, clip="", skin="own"):
        """What a picture of it shows, for somebody who can't see it."""
        return ", ".join(filter(None, [coats.says(skin), f"in the middle of {clip}" if clip else ""]))


KNOW = "size", "triangles", "memory", "draws", "file", "bones", "clips"  # the numbers to know about any model, as far as it has something to count
MOST = 9  # numbers on a page that nobody asked for any. Whatever stands out about a model takes what those leave free
NOTHING = "none", "0", "0%"  # what a number says that has found nothing


def telling(number):
    """How much a number says about its model: 4 for one that somebody has brought themselves, 3 for one that's to be known about any, 2 for one that's wrong, up to 1 for one that's heavy, and 0 for one that says nothing by itself."""
    if number["name"] in brought(first=True):
        return 4
    if number["state"] != "known" or not number["wrong"] and (number["said"] in NOTHING or not number["value"]):
        return 0
    return 3 if number["name"] in KNOW else 2 if number["wrong"] else number["load"] if (number["load"] or 0) > 2 / 3 else 0


# Ready-made pages. Each names its parts, and whichever of them has nothing to show for these models is left out.
PAGES = {
    "page": ("cover", "match", "closest", "scene", "ring", "layers", "size", "moves", "numbers"),
    "cover": ("cover",),
    "short": ("cover", "numbers"),
    "sides": ("around", "layers"),
    "proof": ("cover", "layers", "around"),
    "photo": ("photo",),
}


class Page:
    """What was asked for, checked and filled in."""

    def __init__(self, models, *, title="", words="", parts=(), stages=(), look="auto", letters="", view=None, match_view=None, sides=(), clips=(), near=(), skins=(), columns=None, target="pc", names=(),
                 wide=1600, shape=None, worlds=(), light="", hidden=True, settings=None, named=True):
        self.models, self.words, self.look, self.letters, self.match_view = models, words, look, letters, match_view
        self.view, self.asked_view = view, view  # from where the large pictures are taken: see settle(). And what somebody asked for
        self.parts, self.stages, self.names, self.target, self.wide = list(parts) or ([] if stages else ["page"]), list(stages), list(names), target, wide
        self.near, self.naming = list(near), False  # places that somebody named, and whether to find out what places there are for whoever wants to name one
        if self.near and not {"page", "near"} & {*self.parts}:
            self.parts.append("near")
        self.named = named  # whether somebody asked for these numbers
        self.sides, self.clips, self.skins, self.columns = list(sides), [clip.lower() for clip in clips], list(skins), columns
        self.given = title
        self.shape = shape  # how wide a picture by itself is for each unit it's tall
        self.worlds, self.light, self.hidden = list(worlds), light, hidden  # backgrounds, and a set-up for the finished picture where there's none
        self.window = 0.0  # how tall the window is that it's read in, as a share of its width, or 0 for a picture
        self.single = False  # whether each of its pictures is to be a file of its own as well
        self.settings = settings or {}  # what somebody wants otherwise about a part, as {(the part, a name): the value}
        for model in models:
            model.far = self.of("page").far
        self.roles, self.asked_role = [], any(model.role for model in models)  # what its models are judged as: see judge()
        self.among = ()  # the files of all the models that one set-up is chosen for, where that's more than one
        self.inspected = []  # the moments of a film that show most, where somebody looks a model over: see inspecting.py
        self.covers = {}  # the covers of the looks that draw whole pages their own way, as {a look: a picture}, where somebody tries every look
        self.paper = None  # the page it's laid out on, which boxes are measured with
        self.stage, self.lacking = "", []  # the stage that's being drawn, and those that have nothing to show, as (stage, why)

    @property
    def chosen(self):
        """The parts that somebody named, by themselves or by an option that only they have."""
        return {*self.parts, *(part for part, _ in self.settings), *["around"] * bool(self.sides), *["layers"] * bool(self.skins), *["moves"] * bool(self.clips)}

    def of(self, part):
        """The settings of a part, or of the whole "page", each as somebody wants it or else as it is by itself."""
        return SimpleNamespace(**{name: self.settings.get((part, name), usual) for name, (usual, _) in every_setting(self.look).get(part, {}).items()})

    def rows(self, many):
        """How many models go in each row. Told how many stand side by side, it fills each row and leaves the rest for the last. Left to itself it takes four at most, in
        rows as even as they come, so thirteen stand four, three, three and three."""
        if self.columns:
            return [min(self.columns, many - at) for at in range(0, many, self.columns)]
        rows = -(-many // 4)
        return [many // rows + (i < many % rows) for i in range(rows)]

    @property
    def title(self):
        """What stands across the page: what somebody said, or the name of its one model, or what several have in common."""
        if self.given or len(self.models) == 1:
            return self.given or self.models[0].name
        ways = joined.library("compare")
        return ways and ways.called(self.models) or shared([model.name for model in self.models])

    def settle(self):
        """What can only be settled once every model has been read. All of them are seen from the side that shows the first one best, unless somebody asked for another."""
        self.judge()
        self.view = self.asked_view or next((model.told["side"] for model in self.models if model.told.get("side")), None)
        has = {clip["name"].lower(): clip["name"] for model in self.models for clip in model.clips}
        for clip in self.clips:
            if clip not in has:
                raise Trouble(f"--clips {clip}: " + (f"there are {', '.join(has.values())}" if has else "nothing here moves"))

    def judge(self):
        """Settles what the models are for, and with that how heavy each number is. Unless somebody said what one is for, all of a page are judged as one thing, or a scale would
        say something else for each: whatever most of them are, and of two the one that has to be lighter."""
        solid = [model for model in self.models if not model.flat]
        likely = [limits.guess(model.size, model.told["bones"]) for model in solid if not model.role]
        strict = "crowd", "held", "prop", "character", "main", "place"
        one = max(strict, key=lambda role: (likely.count(role), -strict.index(role))) if likely else ""
        for model in solid:
            model.role = model.role or one
            for number in model.numbers:
                if "load" not in number:
                    number["load"], number["word"] = limits.grade(number["name"], number["value"], self.target, model.role) if number["name"] in limits.JUDGED else (None, "")
        self.roles = list(dict.fromkeys(model.role for model in solid))

    def brief(self, models):
        """The same models with the few numbers that say something about them, unless somebody asked for more: those to know about any model, and then what's wrong with one of these or
        heavy about it."""
        if self.named or not models:
            return models
        says = {}
        for number in (number for model in models for number in model.numbers):
            says[number["name"]] = max(says.get(number["name"], 0), telling(number))
        shown = sorted((name for name in says if says[name]), key=lambda name: -says[name])[:MOST]
        out = [copy.copy(model) for model in models]
        for model in out:
            model.numbers = [number for number in model.numbers if number["name"] in shown or not number["stage"]]  # and whatever somebody told of it
        return out

    @property
    def judged(self):
        """What the scales are for, as a sentence."""
        return f"From light work to heavy, for {' or '.join(limits.ROLES[role] for role in self.roles)} on {limits.TARGETS[self.target]}." + (" Each is judged as what it is." if len(self.roles) > 1 else "")

    @property
    def basis(self):
        """Whose word a grade is."""
        return f"The limits come {limits.LIMITS[self.target][self.roles[0]][1]}." if len(self.roles) == 1 and self.roles[0] in limits.LIMITS[self.target] else ""


def every_setting(look=""):
    """Everything that --set can change, as {a part, or "page": {a name: (what it is unless told, what that does)}}."""
    from figures import every

    return {"page": SETTINGS, **{name: figure.settings for name, figure in every(look).items() if figure.settings}}


def settled(pairs, look):
    """What --set gives, as {(a part, a name): the value}. Each value is taken for the kind of thing that the usual one is."""
    known, out = every_setting(look), {}
    for pair in pairs:
        (part, _, name), (_, wrote, text) = pair.partition("=")[0].partition("."), pair.partition("=")
        if not wrote or part not in known or name not in known[part]:
            there = f"Of {part} there are {', '.join(known[part])}" if part in known else f"There are settings for {', '.join(known)}"
            raise Trouble(f"--set {pair}: give it as PART.NAME=VALUE. {there}. --list settings tells them all")
        usual = known[part][name][0]
        try:
            out[part, name] = {"yes": True, "true": True, "no": False, "false": False}[text.lower()] if isinstance(usual, bool) else type(usual)(text)
        except (KeyError, ValueError):
            raise Trouble(f"--set {pair}: {name} takes {'yes or no' if isinstance(usual, bool) else 'a whole number' if isinstance(usual, int) else 'a number'}, as {usual}") from None
    return out


def shared(names):
    """What several names have in common, or all of them if they're short, or how many there are."""
    words = [name.split() for name in names]
    common = [word for word in words[0] if all(word.lower() in [other.lower() for other in rest] for rest in words[1:])]
    if common:
        return " ".join(common)
    if len(names) < 4 and sum(map(len, names)) < 20:
        return ", ".join(names[:-1]) + " & " + names[-1]
    return {2: "Two models", 3: "Three models", 4: "Four models", 5: "Five models", 6: "Six models"}.get(len(names), f"{len(names)} models")


# --- from what was typed to a page -------------------------------------------------------------------------------------------------------

EACH = "names", "words", "match", "by", "effort", "took", "note", "role", "up"  # what's said of a model, one for all or one for each
USUAL = dict(parts=[], stages=[], skins=[], earlier=[], facts=[], settings=[], look=looks.AUTO, letters="", title="", sides=[], clips=[], near=[], columns=None, numbers=[], target="pc", units="metric",
             quality="good", engine="auto", seed=0, eyes="", wide=None, tall=None, worlds=[], light="", hidden=True, ground=False, seconds=None, fps=24, shape=None, view=None, match_view=None,
             **{name: [] for name in EACH})
WIDE = 1600  # units across a page
WINDOWS = (WIDE, 0.5), (760, 1.7)  # in a browser it's laid out for a computer and for a phone held upright: units across, and how tall the window is, as a share of its width
MANY = 6  # models that a page can still tell everything of
# How wide a picture of a page is and how tall it may get, in dots. A chat shows a person 8,000 without shrinking them. What an agent looks at is shrunk to about 2,000 each way.
EYES = {"person": (2400, 8000), "agent": (1600, 2000)}


def found(entry):
    """What one FILE stands for: {file, name} for each model, or the options of a page that was kept."""
    name, path = revisions.apart(revisions.model(entry))
    path = Path(path).absolute()
    if path.suffix == ".show" and (path / KEPT).is_file():
        return None, path / KEPT
    if path.is_dir():
        inside = within(path)
        if not inside:
            raise Trouble(f"{entry}: no 3D files in this folder. It can hold {' '.join(FILES)}. Name .py scripts directly")
        return inside, None
    if not path.is_file():
        raise Trouble(f"{entry}: no such file")
    if path.suffix.lower() == ".json":
        return None, path
    if path.suffix.lower() not in (*MODELS, *PICTURES):
        raise Trouble(f"{entry}: give a 3D file ({' '.join(MODELS)}) or a picture")
    return [dict(file=str(path), name=name)], None


def within(folder):
    """The models in a folder, or in the folders inside it where it holds none itself."""
    solid = lambda some: sorted(one for one in some if one.suffix.lower() in FILES and one.is_file())
    return [dict(file=str(one), name="") for one in solid(folder.iterdir()) or solid(folder.rglob("*"))]


def told_apart(models):
    """Names the models that nobody has named, wherever the names of their files don't tell which is which. Files of the same name lie in several folders because those hold the same
    versions of different things, as lantern/before.glb and chest/before.glb do, or because each holds one thing, which is then called like its folder. And a set such as
    lantern-before.glb, lantern-after.glb, chest-before.glb and chest-after.glb says the same without folders."""
    some = [one for one in models if not one.get("name")]
    stems, many = [said(one["file"]) for one in some], Counter(said(one["file"]) for one in some)
    if len(many) < len(some):
        above = [Path(one["file"]).parents for one in some]
        for deep in range(min(map(len, above))):  # the nearest folders that tell them apart
            homes = [said(f"{folders[deep].name}.") for folders in above]
            if len(set(zip(homes, stems))) == len(some):
                mixed = {home for home, stem in zip(homes, stems) if many[stem] > 1 and homes.count(home) > 1}
                for one, home, stem in zip(some, homes, stems):
                    one["name"] = f"{home} / {stem}" if home in mixed else home if many[stem] > 1 else stem
                break
        return
    things = {}
    for one, (thing, _, version) in zip(some, (stem.rpartition(" ") for stem in stems)):
        things.setdefault(thing, {})[version.lower()] = one
    kinds = {tuple(sorted(versions)) for versions in things.values()}
    if len(things) > 1 and "" not in things and len(kinds) == 1 and len(min(kinds)) > 1 and not any(version.isdigit() for version in min(kinds)):  # numbers count things of one kind
        for thing, versions in things.items():
            for version, one in versions.items():
                one["name"] = f"{thing} / {version[:1].upper()}{version[1:]}"


def swallowed(args):
    """The files that an option before them took for its own, as --parts cover fox.glb and --earlier blocking=a.glb fox.glb do."""
    def solid(text):
        text = revisions.model(text)
        return Path(text).suffix.lower() in (*MODELS, ".show", ".json") and os.path.exists(text)

    out = []
    for name in ("photo", "pictures"):
        if (given := getattr(args, name, None)) and solid(given):
            out.append(given)
            setattr(args, name, "")
    for name in ("earlier", "facts", "settings", "dots"):  # each of theirs has a = in it, or is a number
        given = getattr(args, name, None) or []
        out += [one for one in given if solid(one.rpartition("=")[2] if name == "dots" else one) and ("=" not in one or name == "dots")]
        given[:] = [one for one in given if one not in out]
    if args.files or out:
        return out
    for name in ("parts", "stages", "numbers", "sides", "clips", "near", "skins", "worlds", *EACH):
        given = getattr(args, name, None) or []
        while len(given) > 1 and solid(given[-1].rpartition("=")[2]):
            out.insert(0, given.pop())
        if out:
            break
    return out


def scripts(models):
    """All the programs a page would run to build its models, including earlier stages."""
    return [file for one in models for file in (one["file"], *one.get("earlier", {}).values()) if Path(file).suffix.lower() == ".py"]


def gathered(args, tell):
    """The options as they were given, over those of a page that was kept, over the usual ones. Paths come out whole. Before anything else it's told which files such a page takes from outside the folder
    it lies in, since it may have come from somebody else, who can have written any name in there."""
    told, models, home = {}, [], None
    for entry in [*args.files, *swallowed(args)]:
        some, kept = found(entry)
        if kept:
            recipe = json.loads(kept.read_text(encoding="utf-8"))
            recipe.pop("made", None)
            here = lambda path: str((kept.parent / path).resolve()) if path else ""
            some = [dict(one, file=here(one["file"]), match=here(one.get("match")), earlier={stage: here(file) for stage, file in one.get("earlier", {}).items()}) for one in recipe.pop("models")]
            if scripts(some) or any(Path(pair).suffix.lower() == ".py" for pair in recipe.get("earlier") or ()):
                raise Trouble(f"{kept.name} names a program. Give trusted scripts directly on the command line")
            page = kept.parent if kept.parent.suffix == ".show" else kept
            if afar := [near(file) for file in dict.fromkeys(file for one in some for file in (one["file"], one["match"], *one["earlier"].values()) if file) if not own(page, file)]:
                tell(f"{page.name} takes files from outside the folder it lies in, and they can be seen in what's made of it: {', '.join(afar)}. If somebody gave it to you, see that you want them in there")
            models += some
            told, home = recipe, kept.parent if kept.parent.suffix == ".show" and not signing.theirs(kept) else None
        else:
            models += some
    given = {name: value for name, value in vars(args).items() if name in USUAL and value not in (None, [])}
    for one, others in ("parts", ("stages", "near")), ("stages", ("parts", "near")):  # whoever asks a kept page for other parts doesn't want its stages as well, or its close-ups
        for other in others:
            if one in given and other not in given:
                told.pop(other, None)
    for name in EACH:
        if values := given.pop(name, []):
            for one, value in zip(models, dealt(f"--{name}", values, models)):
                one[{"names": "name"}.get(name, name)] = value
    told_apart(models)
    options = {**{name: value for name, value in USUAL.items() if name not in EACH}, **told, **given}
    if options["earlier"]:
        if len(models) != 1:
            raise Trouble("--earlier shows how one model came about, so give one model")
        models[0]["earlier"] = before(options.pop("earlier"))
    if options["facts"]:
        for name, values in noted(options.pop("facts")).items():
            for one, value in zip(models, dealt(f"--fact {name}=", values, models)):
                one["facts"] = {**(one.get("facts") or {}), name: value}
    for one in models:
        if one.get("match"):
            one["match"] = str(Path(one["match"]).absolute())
            if not Path(one["match"]).is_file():
                raise Trouble(f"--match {one['match']}: no such picture")
            picture_size(one["match"])
        if one.get("role") and one["role"] not in limits.ROLES:
            meant = hint(one["role"], limits.ROLES)
            raise Trouble(f"--role {one['role']}:{meant} {'There' if meant else 'there'} are {', '.join(limits.ROLES)}")
        if one.get("up") and one["up"] not in (*upright.SIDES, "above"):
            raise Trouble(f"--up {one['up']}:{hint(one['up'], [*upright.SIDES, 'above'])} say which of its sides belongs on top: {', '.join(upright.SIDES)}, or above to leave it as it is")
    return models, options, home


def dealt(option, values, models):
    """What an option gave, as one value for every model: the same for all of them, or each its own in their order."""
    if len(values) not in (1, len(models)):
        raise Trouble(f"{option} takes one for all of them or one for each, so {' or '.join(map(str, sorted({1, len(models)})))}, not {len(values)}")
    return values if len(values) > 1 else values * len(models)


def noted(pairs):
    """What --fact gives, as {a name: every text that was given for it, in order}."""
    out = {}
    for pair in pairs:
        name, there, text = pair.partition("=")
        if not there or not name.strip():
            raise Trouble(f"--fact {pair}: give NAME=TEXT, as 'Tries=3'")
        out.setdefault(name.strip(), []).append(text)
    return out


def before(pairs):
    """What --earlier gives, as {a stage: the file that shows it}."""
    out = {}
    for pair in pairs:
        word, _, file = pair.partition("=")
        path = Path(revisions.model(file)).absolute()
        if not file or not path.is_file() or path.suffix.lower() not in MODELS:
            raise Trouble(f"--earlier {pair}: give a stage and a 3D file, as blocking=rough.blend")
        stage, *more = joined.stages_of([word])
        if more:
            raise Trouble(f"--earlier {pair}: {word} is a phase. Name one of its stages: {', '.join([stage, *more])}")
        out[stage] = str(path)
    return out


def asked(models, options):
    """The page, and the names of the numbers on it."""
    made = []
    for one in models:
        model = Model(one["file"], *(one.get(name, "") for name in ("name", "by", "effort", "took", "words", "match", "role", "note")), one.get("facts"), options["units"] == "imperial")
        model.up = one.get("up", "").replace("above", "")
        model.earlier = {stage: Model(file, f"{model.name}, {joined.named(stage).lower()}") for stage, file in one.get("earlier", {}).items()}
        made.append(model)
    known = dict(sides=rigs.SIDES, worlds=joined.backgrounds(), light=("", "auto", *rigs.SETUPS), look=(looks.AUTO, *looks.known()))
    for option, there in known.items():
        for name in options[option] if isinstance(options[option], list) else [options[option]]:
            if name not in there and not (option == "look" and looks.is_colour(name)):
                meant = hint(name, there)
                raise Trouble(f"--{option.removesuffix('s') if option == 'worlds' else option} {name}:{meant} " + (f"{'There' if meant else 'there'} are {', '.join(filter(None, there))}" if there else "there are none here. They "
                              "come in a folder of their own beside show.py") + (", or a colour such as '#24403f'" if option == "look" else "") + (f". {MISSED}" if option in ("worlds", "look") else ""))
    for skin in options["skins"]:
        coats.parted(skin)  # says so itself where there's none of that name
    from figures.near import asked as spot  # which takes some of this file

    for text in options["near"]:
        spot(text)  # and where nobody can look from there
    stages, ways = joined.stages_of(options["stages"]), joined.library("compare")
    few = (*ways.NUMBERS, *brought(first=True)) if ways and len(made) > MANY and not options["numbers"] and not stages else ()  # nobody reads forty numbers of each of a hundred models, and working them out takes hours
    try:
        numbers = facts.choose([*options["numbers"], *stages, *few], "model")
    except ValueError as error:
        raise Trouble(f"{error}. {MISSED}") from None
    same = {name: options[name] for name in ("title", "parts", "look", "letters", "view", "match_view", "sides", "clips", "near", "skins", "columns", "target", "shape", "worlds", "light", "hidden")}
    return Page(made, words=made[0].words if len({model.words for model in made}) == 1 else "", stages=stages, names=numbers, wide=WIDE,
                settings=settled(options["settings"], options["look"]), named=bool(options["numbers"]), **same)


def written_down(models, options, folder, mark):
    """What was asked for, for the next time. Files are named from where this lies, so that it can move along with them. mark: whose it is: see signing.py."""
    here = lambda path: near(revisions.shown(path), folder) if path else ""
    told = {"made": mark, **{name: value for name, value in options.items() if value != USUAL.get(name)}}
    paths = lambda name, value: here(value) if name in ("file", "match") else {stage: here(file) for stage, file in value.items()} if name == "earlier" else value
    told["models"] = [{name: paths(name, value) for name, value in one.items() if value} for one in models]
    return json.dumps(told, indent=1, ensure_ascii=False)
