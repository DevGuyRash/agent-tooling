"""The film of how a model comes about: it's laid down in blocks, takes its form, gives its skin away to be painted and gets it back, learns to move, and the lamps come on. Plain Python: this
plans every moment of it, and photo.moments takes them.

An act is one stage. Each is shown behind the model by its name and leaves the model as it is at its end, from where the next one goes on."""
import math
from typing import NamedTuple

from looks.colour import light
from paper import type as letters
from photo import Shot, bounds, coats, shade

from .cover import title
from .kit import HERO, SHADE, feel

SWEEP = 0.7  # seconds that one state of the model takes to sweep up over the one before


class Act(NamedTuple):
    stage: str  # the stage of making a model that it shows, by its name in facts
    words: str  # what's written behind the model
    long: float  # in seconds
    skin: str
    much: tuple = (0.0, 0.0)  # how far its skin goes at its beginning and at its end
    made: tuple = ("",)  # how it's drawn, one after the other
    sweeps: bool = True  # whether it comes up from the feet over what was there, or stands there at once
    clip: str = ""  # the movement it's in
    turns: float = 0.0  # how many times it goes round
    aside: bool = False  # whether its sheet hangs beside it


def acts(model, stages, lamps, clip):
    """What there is to see of a model on its way, in the order it comes, for these stages. Whatever it doesn't have is left out."""
    maps, clip, laid_down = model.told.get("maps", {}), clip["name"] if clip else "", min(14, model.told.get("blocks", [14])[-1])
    has, laid = maps.get("has", {}), maps.get("seams", 0)
    out = [
        Act("blocking", "Blocks", 0.6 + 0.1 * min(laid_down, 14), "blocks", (0.6, laid_down + 0.4), sweeps=False),
        Act("sculpting", "Forms", 1.2, "melted", (0.014, 0.014)),
        Act("sculpting", "Shape", 1.3, "bare"),
        Act("retopology", "Triangles", 1.3, "wire"),
        laid and Act("uv", "UVs", 2.6, "unwrapped islands", (0.0, 1.0), sweeps=False, aside=True),
        laid and Act("texturing", "Texture", 1.0, "unwrapped own", (1.0, 1.0), aside=True),
        laid and Act("texturing", "Texture", 2.0, "unwrapped own", (1.0, 0.0), sweeps=False, aside=True),
        has.get("relief") and Act("normal", "Normals", 0.9, "normal"),
        Act("ambient_occlusion", "Occlusion", 0.9, "open"),
        has.get("rough") and Act("roughness", "Roughness", 0.9, "rough"),
        has.get("metal") and Act("metal", "Metal", 0.9, "metal"),
        Act("colour", "Colour", 0.9, "flat"),
        model.told.get("skeleton") and Act("rigging", "Rig", 1.3, "bones"),
        model.told.get("skeleton") and clip and Act("skinning", "Weights", 1.6, "weights", clip=clip),
        not has.get("drawn") and Act("lighting", "Light", 0.45 * len(lamps), "own", made=tuple(f"lamps {i + 1}, {opened(model)}" for i in range(len(lamps))), sweeps=False),
    ]
    return [act for act in out if act and act.stage in stages] + [Act("rendering", "Finished", 4.6, "own", made=(opened(model),), turns=1.0, clip=clip, sweeps=False)]


def opened(model):
    """How far a photographer would open the lens for it. Something painted dark would be the picture of the film that one sees the least on, and it's the one that all the others lead to."""
    bright = sum(share * light(name) for name, share in model.told["colours"]) / max(sum(share for _, share in model.told["colours"]), 1e-9)
    return f"exposure {min(max(0.4 * math.log2(0.18 / max(bright, 1e-3)), 0.0), 1.1):.2f}"


def derived(act):
    """Whether what it shows was never in the file, which whoever watches has to be told."""
    shape, _ = coats.parted(act.skin)
    return bool(shape) and coats.SHAPES[shape].derived


def planned(ask, model, page, lamps, seconds, fps, wide):
    """A film moment by moment, as photo.moments takes it. page: gives an empty one. lamps: the names of the lamps every picture has, which come on one after the other."""
    clip = max((one for one in model.clips if one["closes"]), key=lambda one: min(one["moves"], 1.5), default=None)
    some = acts(model, ask.stages, lamps, clip)
    whole = sum(act.long for act in some)
    speed = whole / (seconds or whole)
    frames = max(2, round(whole / speed * fps))
    first = page()
    scale, tall = wide / first.wide, round(wide / (ask.shape or 16 / 9)) // 2 * 2
    (around, up), far = ask.view or HERO, feel(model)
    stage = Stage(model, around, up, far, first.wide, tall / scale, any(act.clip for act in some), any(act.aside for act in some))
    grounds, starts, at = [], [], 0.0
    for act in some:
        starts.append(at)
        at += act.long
        ground = page()
        ground.tall = tall / scale
        if not grounds or act.words != some[len(grounds) - 1].words:
            unit, middle = stage.stands(float(act.aside))
            room = ground.wide * (0.62 if act.aside else 0.94)  # a smaller word where the sheet would hide a large one
            title(ground, model, (ground.wide - room) / 2, 0, room, act.words, around, up, far, unit, middle, stage.floor)
        else:
            ground.marks = [mark for mark in grounds[-1] if mark.kind != "ground"]
        ground.ground(0, 0, ground.wide, ground.tall, ground.wears.ground)
        grounds.append(ground.marks)
    names = [act.words for i, act in enumerate(some) if not i or act.words != some[i - 1].words]
    for k, marks in enumerate(grounds):
        under = page()
        under.tall = tall / scale
        Line(names, some[k].words, "worked back from the finished model" if derived(some[k]) else "").put(under, stage.floor)
        marks += under.marks
    moments = [stage.moment(some, starts, i / fps * speed, scale) for i in range(frames)]
    return dict(model=model.file, fps=fps, dots=[wide, tall], frames=frames, seconds=frames / fps, turns=[], page=[first.wide, tall / scale], scale=scale, moments=moments,
                grounds=[[vars(mark) for mark in marks] for marks in grounds], warm=first.colour("type"))


class Line:
    """The names of all the acts along the foot of the page, with the one that's on. note: what else to say of that one."""

    def __init__(self, names, now, note):
        self.names, self.now, self.note = names, now, note

    def put(self, page, floor):
        y, style = (floor + page.tall) / 2 + 34, page.style("label")
        less = min(1.0, 0.9 * page.wide / (sum(letters.width(name, style.face, 22) for name in self.names) + 34 * (len(self.names) - 1)))  # one with everything has fifteen of them
        size, gap = 22 * less, 34 * less
        wide = lambda name: letters.width(name, style.face, size)
        x = (page.wide - sum(map(wide, self.names)) - gap * (len(self.names) - 1)) / 2
        for name in self.names:
            on = name == self.now
            page.words(name, x, y, "label", "type" if on else "ink", size=size, fade=1.0 if on else 0.42)
            if on:
                page.panel(x, y + 12, wide(name), 4, "type", corner=2)
                page.words(self.note, x, y - 34, "note", size=20)
            x += wide(name) + gap


class Stage:
    """Where the model stands on the page, and what's on it at each moment."""

    def __init__(self, model, around, up, far, wide, tall, moves, aside):
        """moves, aside: whether it moves in any act, and whether its sheet hangs beside it in one."""
        self.model, self.around, self.up, self.far = model, around, up, far
        points = [point for clip in model.clips for point in clip["outline"]] if moves else model.outline
        round_ = [bounds(points, angle, up, far) for angle in range(0, 360, 15)]  # it has to fit at every moment of its turn
        side, foot, top = max(max(-left, right) for left, _, right, _ in round_), min(box[1] for box in round_), max(box[3] for box in round_)
        self.box = -side * 1.03, foot - side * 0.03, side * 1.03, top + side * 0.03
        left, low, right, high = coats.with_its_sheet(bounds(model.outline, around, up, far))
        self.aside = min(self.box[0], left), min(self.box[1], low), right, max(self.box[3], high)
        reach = 2 * side * SHADE
        self.under = -side - reach, foot - reach * 0.7, side + reach, foot + max(side * 0.9, (top - foot) * 0.5)
        self.unit = min(wide * 0.66 / (2 * side), tall * 0.70 / (top - foot))
        self.less = min(wide * 0.92 / (self.aside[2] - self.aside[0]), tall * 0.60 / (self.aside[3] - self.aside[1]), self.unit) if aside else self.unit
        self.floor, self.middle = tall * 0.86 + foot * self.unit, wide / 2

    def shot(self, act, share, floor="shade"):
        """What an act shows that far along, from 0 to 1."""
        (low, high), many = act.much, len(act.made)
        much = low + (high - low) * share
        if act.skin == "blocks":
            much = float(max(1, round(much)))
        clip = next((one for one in self.model.clips if one["name"] == act.clip), None)
        at = 0.0
        if clip:
            times = max(1, round(act.long / clip["seconds"]))
            at = (share * times) % 1.0
        around = self.around + 360 * act.turns * smooth(share) if act.turns else self.around
        return Shot(self.model.file, around, self.up, self.aside if act.aside else self.box, self.far, act.skin, act.clip, round(at, 4), floor, round(much, 4), act.made[min(int(share * many), many - 1)])

    def stands(self, aside):
        """How many units a metre gets and where the middle of the model's floor is, when the model has gone that far aside, from 0 to 1. Then the camera has gone back as well, and the
        model and its sheet stand in the middle together."""
        unit = blended(self.unit, self.less, aside)
        return unit, self.middle - (self.aside[0] + self.aside[2]) / 2 * unit * aside

    def place(self, box, aside, scale):
        """A box in metres as dots on the frame."""
        unit, x = self.stands(aside)
        return [round((x + box[0] * unit) * scale), round((self.floor - box[3] * unit) * scale), round((box[2] - box[0]) * unit * scale), round((box[3] - box[1]) * unit * scale)]

    def moment(self, some, starts, time, scale):
        """What's on the page at a moment. line: how far down it the line runs that sweeps up the page from the model's feet, under which everything is as the act has it and over which
        it's as it was before, or None where there's no such line. grounds: the number of the page under the line, and of the one over it. layers: the pictures from the bottom up, as
        {shot, shade, place, part, fade}, where part is "under" or "over" the line, or "" for all of it."""
        k = max(i for i, start in enumerate(starts) if start <= time + 1e-9)
        act, since, before = some[k], time - starts[k], some[k - 1] if k else None
        share, step = min(since / act.long, 1.0), smooth(min(since / SWEEP, 1.0)) if before else 1.0
        left = act.long - since if k == len(some) - 1 else END + EMPTY  # it goes as it came, so that the film can begin again
        gone = smooth(min((END + EMPTY - left) / END, 1.0)) if left < END + EMPTY else 0.0
        aside = blended(before.aside if before else False, act.aside, step)
        shot = self.shot(act, share)
        cast = shade(shot._replace(frame=self.under, skin="own" if act.aside else act.skin, much=0.0 if act.aside else shot.much)).of
        layers = [dict(shot=list(cast), shade=True, place=self.place(self.under, aside, scale), part="", fade=1 - gone)]
        if act.sweeps and step < 1:
            layers.append(dict(shot=list(self.shot(before, 1.0)), shade=False, place=self.place(self.aside if before.aside else self.box, aside, scale), part="over", fade=1.0))
        layers.append(dict(shot=list(shot), shade=False, place=self.place(shot.frame, aside, scale), part="under" if act.sweeps or gone else "", fade=1.0))
        lowest = self.floor - min(self.box[1], 0) * self.stands(aside)[0]  # toes stand lower in the picture than the middle of the floor does
        line = (1 - step if step < 1 else gone) * lowest * scale if step < 1 or gone else None
        return dict(line=line, grounds=[k, k - 1 if step < 1 else k], layers=layers)


END, EMPTY = 0.6, 0.2  # seconds that it takes to go at the end, and that nothing is left then


def smooth(t):
    return t * t * (3 - 2 * t)


def blended(one, other, share):
    return float(one) + (float(other) - float(one)) * share
