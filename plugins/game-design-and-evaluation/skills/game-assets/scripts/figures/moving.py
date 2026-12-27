"""What moves it, one stage after the other: the skeleton in its body, what each bone holds, and the ways its ends take."""
import math

from photo import coats, landed

from .dressed import Glass, Seen, Tiles, by_model, figure, several
from .kit import Box, Gap, Stack, Words, heading, spread_over
from .numbers import across, cut

HELD = ("photo.stages:skeleton",)
STIFF = "it has no skeleton"


def bony(ask, models):
    return "" if any(model.told["skeleton"] for model in models) else STIFF


@figure("skeleton", "The skeleton in its body", "every bone and joint inside a body of glass, with the names of those that move the most", stages=("rigging",), reads=HELD, needs=bony,
        settings=dict(names=(14, "how many bones are named")))
def skeleton(ask, models):
    held = [model for model in models if model.told["skeleton"]]

    def of(model):
        many = len(model.told["skeleton"])
        return [Seen(ask, model, "bones", f"{many} bone{'s' * (many != 1)}")]

    if len(held) > 1:
        return Stack(heading("The skeleton in its body"), Gap(8), several(held, of, 420))
    return Stack(heading("The skeleton in its body"), Gap(8), Named(ask, held[0], ask.of("skeleton").names))


def spaced(wanted, least, first, last):
    """Places for things under each other, each as near as it can get to where it's wanted, and none nearer than least to the next. wanted: from top to foot. first, last: between
    which they all lie."""
    groups = []  # things that push each other, as [the sum of where they'd all have the first of them, how many]
    for i, at in enumerate(wanted):
        groups.append([at - i * least, 1])
        while len(groups) > 1 and groups[-2][0] / groups[-2][1] > groups[-1][0] / groups[-1][1]:
            much, many = groups.pop()
            groups[-1] = [groups[-1][0] + much, groups[-1][1] + many]
    level = [much / many for much, many in groups for _ in range(many)]
    return [max(first, min(last - (len(level) - 1) * least, at)) + i * least for i, at in enumerate(level)]


class Named(Box):
    """A model in glass with its skeleton in it, and the names of its bones on both sides, each led to where it begins."""

    def __init__(self, ask, model, many, most=620, beside=210):
        self.seen, self.most, self.beside = Seen(ask, model, "bones"), most, beside
        colours = coats.apart(len(model.told["skeleton"]))
        named = sorted(enumerate(model.told["skeleton"]), key=lambda pair: -pair[1]["moves"])[:many]
        self.bones = [(bone["name"], colours[i], landed([bone["at"]], self.seen.around, self.seen.up, self.seen.far)[0]) for i, bone in named]
        self.left = len(model.told["skeleton"]) - len(self.bones)

    def fit(self, wide):
        beside = min(self.beside, wide * 0.27)
        return beside, min((wide - 2 * beside - 60) / self.seen.wide, self.most / (self.seen.top - min(self.seen.foot, 0)))

    def room(self, wide):
        """How tall the model comes out, and how much room it gets, which is at least what the names beside it take."""
        tall = (self.seen.top - min(self.seen.foot, 0)) * self.fit(wide)[1]
        return tall, max(tall, 32 * math.ceil(len(self.bones) / 2))

    def tall(self, page, wide):
        return self.room(wide)[1] + (34 if self.left else 8)

    def put(self, page, x, y, wide):
        beside, unit = self.fit(wide)
        own, tall = self.room(wide)
        floor = y + (tall - own) / 2 + self.seen.top * unit
        middle = x + wide / 2 - (self.seen.left + self.seen.right) / 2 * unit
        self.seen.stand(page, middle, floor, unit)
        half = sorted(self.bones, key=lambda bone: bone[2][0])
        for some, side in ((half[: len(half) // 2], "left"), (half[len(half) // 2 :], "right")):
            some = sorted(some, key=lambda bone: -bone[2][1])
            for (name, colour, (across, high)), down in zip(some, spaced([floor - bone[2][1] * unit for bone in some], min(40, tall / max(len(some), 1)), y + 8, y + tall - 8)):
                at = middle + across * unit, floor - high * unit
                text = Words(name, "note", most=1).lines(page, beside)[0][0]
                long = page.words(text, x + beside if side == "left" else x + wide - beside, down + 7, "note", "ink", align="right" if side == "left" else "left")
                end = x + beside + 10 if side == "left" else x + wide - beside - 10
                bend = end + (26 if side == "left" else -26)
                page.line([(end, down), (bend, down), at], 1.4, "soft", fade=0.8, z=1.5)
                page.disc(*at, 9, colour, z=1.6)
                page.disc(x + beside - long - 16 if side == "left" else x + wide - beside + long + 16, down, 10, colour)
        if self.left > 0:
            page.words(f"and {self.left} more that move less", x + wide / 2, y + self.tall(page, wide) - 8, "note", align="middle")


@figure("weights", "What each bone holds", "its surface in the colours of the bones that move it, and where that is pulled or pressed when it moves the most", stages=("skinning",), reads=HELD, needs=bony)
def weights(ask, models):
    held = [model for model in models if model.told["skeleton"]]

    def of(model):
        clip = farthest(ask, model)
        there = dict(clip=clip["name"], at=clip["most"]) if clip else {}
        return [Seen(ask, model, "weights", "Which bone moves what", "where colours run into each other, several share"),
                *([Seen(ask, model, "own", f"In {clip['name']}", "when it's farthest from standing still", **there), Seen(ask, model, "strain", "What that does to its surface", **there)] if clip else [])]

    return Stack(heading("What each bone holds"), Gap(8), several(held, of, 430, only=1))


def farthest(ask, model):
    """The movement that was asked for, or the one that takes it farthest from how it stands."""
    asked = [clip for clip in model.clips if clip["name"].lower() in ask.clips]
    return max(asked or model.clips, key=lambda clip: min(clip["moves"], 3) - (clip["name"].lower() == "idle"), default=None)


@figure("expressions", "What its face can do", "every shape its surface can take on by itself, all seen from one place", stages=("faces",), reads=("photo.stages:faces",),
        needs=lambda ask, models: "" if any(model.told["faces"]["names"] for model in models) else "its face can't take any other shape", settings=dict(many=(23, "how many of them are shown at most")))
def expressions(ask, models):
    most = ask.of("expressions").many

    def of(model):
        told = model.told["faces"]
        spot, view = dict(at=told["at"], reach=told["reach"]), ask.view or (-12, 4)
        seen = [Glass(ask, model, spot, "own", "By itself", view=view), *(Glass(ask, model, spot, "face", name, much=i, view=view) for i, name in enumerate(told["names"][:most], 1))]
        left = len(told["names"]) - most
        return Stack(Tiles(seen, 230, 130, 22), left > 0 and Gap(14), left > 0 and Words(f"and {left} more", "note"))

    return Stack(heading("What its face can do"), Gap(8), by_model([model for model in models if model.told["faces"]["names"]], of))


@figure("paths", "The ways its ends take", "a movement in one picture, with the way each hand, foot or tip goes and how fast", stages=("animation",), reads=("photo.stages:paths",),
        needs=lambda ask, models: "" if any(some for model in models for some in model.told["paths"].values()) else "nothing in it moves", settings=dict(poses=(5, "how many poses show behind the one that's farthest from standing still")))
def paths(ask, models):
    drawn = []
    for model in models:
        named = [clip for clip in model.clips if model.told["paths"].get(clip["name"])]
        chosen = [clip for clip in named if clip["name"].lower() in ask.clips] or sorted(named, key=lambda clip: -min(clip["moves"], 3))[: 2 if len(models) == 1 else 1]
        drawn += [Path(ask, model, clip, len(models) > 1) for clip in chosen]
    return Stack(heading("The ways its ends take", "Where the dots crowd together, it's slow."), Gap(8), Stack(*drawn, gap=26))


class Path(Box):
    """A movement in one picture: a few of its poses over each other, and the way each of its ends goes, with a dot for every moment."""

    def __init__(self, ask, model, clip, named, most=520):
        self.model, self.clip, self.named, self.most = model, clip, named, most
        moments = spread_over(clip["along"], ask.of("paths").poses, clip["closes"])
        self.seen = [Seen(ask, model, "own", clip=clip["name"], at=share, fade=0.2 + 0.5 * i / len(moments), shade=False) for i, share in enumerate(moments)]
        self.last = Seen(ask, model, "own", clip=clip["name"], at=clip["most"])
        self.ways = [(way["name"], colour, landed(way["points"], self.last.around, self.last.up, self.last.far)) for way, colour in zip(model.told["paths"][clip["name"]], coats.apart(6))]
        across, high = zip(*[spot for _, _, way in self.ways for spot in way])  # an end can be farther out between two of the moments that all of it was measured at
        self.left, self.foot, self.right, self.top = min(self.last.left, *across), min(self.last.foot, 0, *high), max(self.last.right, *across), max(self.last.top, *high)

    def unit(self, wide):
        return min(wide * 0.86 / (self.right - self.left), self.most / (self.top - self.foot))

    def names(self, page, wide):
        """What each way is called, as (how far along, how far down, the name, its colour), on as many lines as that takes."""
        out, x, down = [], 0.0, 0
        for name, colour, _ in self.ways:
            long = 22 + across(page, name, "note")
            if x and x + long > wide:
                x, down = 0.0, down + 34
            out.append((x, down, name, colour))
            x += long + 24
        return out

    def tall(self, page, wide):
        return 34 + (self.top - self.foot) * self.unit(wide) + 20 + self.names(page, wide)[-1][1] + 34

    def put(self, page, x, y, wide):
        seconds = f"{self.clip['seconds']:.2g} s" if self.clip["seconds"] < 10 else f"{self.clip['seconds']:.0f} s"
        name = cut(page, (f"{self.model.name}: " if self.named else "") + self.clip["name"], "label", wide - across(page, seconds, "note") - 14)
        page.words(seconds, x + page.words(name, x, y + 22, "label") + 14, y + 22, "note")
        unit = self.unit(wide)
        middle, floor = x + wide / 2 - (self.left + self.right) / 2 * unit, y + 34 + self.top * unit
        for i, one in enumerate(self.seen):
            one.stand(page, middle, floor, unit, z=0.6 + i * 0.05)
        self.last.stand(page, middle, floor, unit)
        for _, colour, way in self.ways:
            spots = [(middle + a * unit, floor - b * unit) for a, b in way]
            page.line(spots, 3, colour, z=1.5)
            for spot in spots:
                page.disc(*spot, 8, colour, z=1.6)
        for along, down, name, colour in self.names(page, wide):
            page.disc(x + along + 7, floor - self.foot * unit + 37 + down, 14, colour)
            page.words(name, x + along + 22, floor - self.foot * unit + 44 + down, "note", "ink")
