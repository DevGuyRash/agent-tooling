"""Blender worker for show.py: portraits, every side and the numbers of one or more models, laid out on one page."""

import itertools
import json
import math
from pathlib import Path
import re
import struct
import sys
from types import SimpleNamespace

import blf
import bpy
import imbuf
from mathutils import Euler, Matrix, Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from gde import door, look
import looks
import measure
from measure import Problem
import scene
import stats
import studio

SIDES = tuple((name.capitalize(), round_, up) for name, (round_, up) in stats.SIDES.items())
ROUND = [i for i, (_, _, up) in enumerate(SIDES) if up == 0]  # the four that tell which way it faces
EDGE, GAP, SEAM, LINE, TAG = 50, 40, 10, 150, 26
LABEL = 50  # the letters in the corner of a picture that has no page around it
HEAD = 110  # the strip a heading or a caption stands in, between pictures that have no page around them
FLAT = 0.437, 0.449, 0.467  # what a picture is measured on: one plain grey, the same for every model and no look's to change. It is the studio's old backdrop as it showed
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
MASTER, GAME = ("Master copy", "the heavy original", "ink"), ("Game copy", "what a game loads", "accent")  # what it is, what that means, and its colour in the look
UNLIKE = "UNLIKE THE MASTER"
OURS = {stat.title for stat in stats.STATS.values()} | {UNLIKE}  # the numbers this page names itself, written in capitals where they are made and shown in ordinary letters


def toned(wears, name):
    """One of a look's colours, as numbers up to 255."""
    return tuple(round(c * 255) for c in looks.colour(wears[name]))


def rounded(w, h, corner):
    """How much of each dot a field with round corners covers."""
    down, across = np.mgrid[0.5:h, 0.5:w]
    far = np.hypot(np.maximum(np.abs(across - w / 2) - w / 2 + corner, 0), np.maximum(np.abs(down - h / 2) - h / 2 + corner, 0))
    return np.clip(corner - far + 0.5, 0, 1)


class Page:
    """Pictures go down at once. Words wait, so that one layer carries them all."""

    def __init__(self, width, height, wears):
        self.wears = wears  # the look, from looks.py
        self.dots = looks.ground(wears["page"], width, height)
        self.words = []

    def tone(self, name):
        return toned(self.wears, name)

    def panel(self, x, y, w, h, color=None, corner=24, cover=1.0, lifted=False):
        """A field of one colour with round corners. cover: how much it hides of what lies under it. lifted: it holds words, so it throws
        a soft shade on the page and catches a line of light along its top."""
        color = np.array(self.tone("panel") if color is None else color) / 255
        if lifted:
            reach = 48
            top, left, foot, right = max(y - reach, 0), max(x - reach, 0), min(y + h + 2 * reach, self.dots.shape[0]), min(x + w + reach, self.dots.shape[1])
            down, across = np.mgrid[top + 0.5 : foot, left + 0.5 : right]
            far = np.hypot(np.maximum(np.abs(across - x - w / 2) - w / 2 + corner, 0), np.maximum(np.abs(down - y - 16 - h / 2) - h / 2 + corner, 0)) - corner
            self.dots[top:foot, left:right] *= 1 - 0.38 * np.clip(1 - far / reach, 0, 1)[..., None] ** 2
        mask = rounded(w, h, corner)[..., None] * cover
        here = self.dots[y : y + h, x : x + w]
        here[:] = here * (1 - mask) + color * mask
        if lifted:
            here[:2] += (np.array(self.tone("edge")) / 255 - here[:2]) * mask[:2] * 0.9

    def picture(self, image, x, y, w, h, corner=0, floor=True):
        """As large as fits, in the middle. One with see-through parts stands on the look's ground, which fills the space.
        floor: it stands on a floor there and throws a soft shade on it. A picture straight from one side hangs before the ground instead."""
        if image.shape[2] == 4:
            # Shrinking averages neighbours, and a see-through dot's colour must count for no more than it covers, or edges come out dark.
            image = look.resize(np.dstack([image[..., :3] * image[..., 3:], image[..., 3:]]), (w, h))[:h, :w]
            room = np.zeros((h, w, 4), np.float32)
            top, left = (h - image.shape[0]) // 2, (w - image.shape[1]) // 2
            room[top : top + image.shape[0], left : left + image.shape[1]] = image
            image = looks.stood(room, self.wears["pictures"], floor)
        else:
            image = look.resize(image, (w, h))[:h, :w]
        x, y = x + (w - image.shape[1]) // 2, y + (h - image.shape[0]) // 2
        cover = rounded(image.shape[1], image.shape[0], corner)[..., None] if corner else 1
        here = self.dots[y : y + image.shape[0], x : x + image.shape[1]]
        here[:] = here * (1 - cover) + image * cover

    def text(self, x, y, words, size, color=None, bold=False):
        """y is where capitals begin."""
        self.words.append((x, y, words, size, self.tone("ink") if color is None else color, bold))

    def tag(self, x, y, words, room=1000, size=TAG):
        """A name in the corner of a picture, on dark glass so that it reads over anything, cut to the room there is."""
        words = cut_short(words, room - 2 * size, size, True)
        glass, letters, cover = looks.GLASS
        self.panel(x, y, round(wide(words, size, True)) + round(size * 1.3), round(size * 1.7), tuple(round(c * 255) for c in looks.colour(glass)), round(size * 0.85), cover)
        self.text(x + round(size * 0.65), round(y + size * 0.48), words, size, tuple(round(c * 255) for c in looks.colour(letters)), True)

    def badge(self, right, y, words, means, tone):
        """What something is, at the end of a line, so that nothing lies over the picture, and below it what that means for anyone who doesn't know. Gives the width it takes."""
        across = round(wide(words, 34, True)) + 44
        self.panel(right - across, y - 8, across, 60, self.tone(tone), 30)
        self.text(right - across + 22, y + 10, words, 34, self.tone("panel"), True)
        self.text(right - round(wide(means, 34)), y + 100, means, 34, self.tone("soft"))
        return across

    def word(self, x, y, words, color, size=30):
        """How a number is graded, in a small field of its own colour. Gives the width it takes."""
        across = round(wide(words, size, True)) + round(size * 1.2)
        self.panel(x, y, across, round(size * 1.6), color, round(size * 0.8), 0.16)
        self.text(x + round(size * 0.6), round(y + size * 0.42), words, size, color, True)
        return across

    def meter(self, x, y, w, load, color):
        """Where a number lies between light work and heavy: a stretch for each word a grade can have, and a mark on them."""
        ends = [0.0, *(min(most, 1.0) for most, _ in stats.WORDS)]
        for low, high in zip(ends, ends[1:]):
            stretch = tuple(round(c * 255) for c in looks.graded(self.wears["grades"], (low + high) / 2))
            self.panel(x + round(low * w) + 3, y, round((high - low) * w) - 6, 10, stretch, 5, 0.34)
        at = x + round(min(max(load, 0.02), 0.98) * w)
        self.panel(at - 15, y - 10, 30, 30, corner=15)
        self.panel(at - 11, y - 6, 22, 22, color, 11)

    def save(self, work):
        height, width = self.dots.shape[:2]
        layer = imbuf.new((width, height))
        for x, y, words, size, color, bold in self.words:
            blf.size(0, size)
            blf.color(0, *(c / 255 for c in color), 1)
            foot = height - y - blf.dimensions(0, "H")[1]
            with blf.bind_imbuf(0, layer):
                for shift in (0, size * 0.018, size * 0.036) if bold else (0,):  # the same letters side by side read as a heavier cut
                    blf.position(0, x + shift, foot, 0)
                    blf.draw_buffer(0, words)
        imbuf.write(layer, filepath=str(work / "words.png"))
        words = whole(work / "words.png")
        self.dots = self.dots * (1 - words[..., 3:]) + words[..., :3] * words[..., 3:]
        look.save(work / "page.png", self.dots)


def whole(path):
    """A picture file with its transparency, from the top down."""
    image = bpy.data.images.load(str(path), check_existing=False)
    image.alpha_mode = "STRAIGHT"
    dots = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(dots)
    dots = dots.reshape(image.size[1], image.size[0], 4)[::-1].copy()
    bpy.data.images.remove(image)
    return dots


def given(path):
    """A picture somebody gave, as it is. A cut-out keeps its see-through parts, so that it stands on the look's ground as a model does."""
    dots = whole(path)
    return dots if dots[..., 3].min() < 0.999 else dots[..., :3]


def wide(words, size, bold=False):
    blf.size(0, size)
    return blf.dimensions(0, words)[0] + size * 0.036 * bold


def cut_short(words, room, size, bold=False):
    """Words that fit a width, ending in … where they had to be cut. One long word is cut like any others."""
    while len(words) > 1 and wide(words, size, bold) > room:
        words = words.rstrip("…")[:-1].rstrip() + "…"
    return words


def wrapped(words, width, height, sizes, bold=False):
    """The largest of these sizes at which the words fit, and their lines. The last one cuts them short."""
    for size in sizes:
        lines = [""]
        for word in words.split():
            longer = (lines[-1] + " " + word).strip()
            if lines[-1] and wide(longer, size, bold) > width:
                lines.append(word)
            else:
                lines[-1] = longer
        if len(lines) * size * 1.25 <= height and all(wide(line, size, bold) <= width for line in lines):
            return size, lines
    keep = max(1, int(height / (size * 1.25)))
    if len(lines) > keep:
        lines = [*lines[: keep - 1], lines[keep - 1] + " …"]
    return size, lines


def lighter(path):
    """Triangles in the copies for far away that lie beside a game file, nearest first."""
    for copy in sorted(path.parent.glob(path.stem + "_lod*.glb")):
        data = copy.read_bytes()
        file = json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])
        corners = [p.get("indices", p["attributes"]["POSITION"]) for mesh in file["meshes"] for p in mesh["primitives"]]
        yield sum(file["accessors"][i]["count"] for i in corners) // 3


def made_from(path):
    """The numbers of the heavy original, which game.py notes beside the file it makes from it."""
    try:
        told = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["master"]
        return told if told.keys() >= {"triangles", "draws", "materials", "memory", "images"} else None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):  # no such note, or somebody else's
        return None


def called(clip):
    """What a movement goes by. Where nobody named one, Blender has it on its timeline and the game file has it as Play."""
    return "play" if clip == "Timeline" else clip.lower()


def carried(subject, args):
    """What a player's machine has to carry for this file, and how big it is in the world."""
    slots, images = measure.surfaces(subject.parts)
    sizes = [tuple(i.size) for i in images if i.size[0] and i.size[1]]
    facts = dict(
        triangles=sum(len(p.corners) for p in subject.parts),
        lighter=list(lighter(subject.path)),
        draws=len(slots),
        materials=len(set(slots)),
        memory=measure.megabytes([SimpleNamespace(size=size) for size in sizes]),
        pictures=len(sizes),
        largest=max(map(max, sizes), default=0),
        bones=sum(len(rig.data.bones) for rig in subject.clips.rigs),
        clips=list(subject.clips.entries),
        bytes=subject.path.stat().st_size,
        extent=(subject.high - subject.low).tolist(),
        imperial=args.units == "imperial",
    )
    was = made_from(subject.path)
    facts["master"] = was and dict(facts, **was, lighter=None, pictures=len(was["images"]), largest=max(map(max, was["images"]), default=0))
    return facts


def opened(file):
    """The model in a file, without the backdrop a Blender scene was photographed on."""
    subject = scene.Subject(Path(file))
    if subject.path.suffix.lower() == ".blend" and (stage := door.stage()):
        for ob in stage:
            ob.hide_render = True
        subject.read()
    return subject


def plain(tile):
    """A picture that came clear of any backdrop, on one plain grey, which is what outlines and differences are read from."""
    return tile[..., :3] * tile[..., 3:] + np.array(FLAT, np.float32) * (1 - tile[..., 3:]) if tile.shape[2] == 4 else tile


def sides(subject, args, work, turns=0, frame=None):
    """Every side as a game shows it, clear of any backdrop."""
    view = studio.Studio(work, subject.size, args)
    middle, radius = frame or studio.frame(subject, None)
    return [view.shoot("", middle, radius, round_ + 90 * turns, up, args.width) for _, round_, up in SIDES]


def turn(kind):
    """When a closer look is taken, whatever order a page shows them in: first those that leave the model as it came, then those that swap what
    each surface is made of, then those that put one material on all of it, after which nothing of its own is left to show."""
    return 0 if kind in ("person", "moving", "outline") else 1 if kind in studio.RECOATED else 2


def fitted(place, count, sizes):
    """How many of a run of small pictures stand in a row, and how wide and tall each is. Closer looks stand three to a row. Places for the camera
    stand as many to a row as the page gives them, and three or fewer are drawn as large as a closer look, so that a short row isn't mostly empty."""
    row, small, low, third, deep = sizes
    return (row, small, low) if place and count > 3 else (3, third, deep)


def runs(shots):
    """The small pictures asked for, in order, as runs of places for the camera and runs of closer looks, which are drawn at different sizes."""
    return [(place, list(names)) for place, names in itertools.groupby(shots, key=lambda name: name in stats.ANGLES)]


def spare():
    """A copy of all that the models here are made of, as it is now, for a later look that has to change it again."""
    copies, worn = {}, []
    for ob in bpy.data.objects:
        if ob.type in measure.SOLID:
            for slot in ob.material_slots:
                if slot.material and slot.material not in copies:
                    copies[slot.material] = slot.material.copy()
                    copies[slot.material].use_fake_user = False  # nothing uses it yet, so a look that changes every material in use passes it by
            worn.append((ob, [copies.get(slot.material) for slot in ob.material_slots]))
    return worn


def closer(subject, view, args, work, turns, moment, wanted):
    """What the sides don't tell: how big it is, how it moves, what its bare form is like, how it's built, or whatever else was asked for of
    stats.CLOSER. view: a studio that shows the model as it is. moment: the clip that every model here has and how far into it to look.
    Gives, in the order asked for, each look's name, its picture, and what to add to the name on the page alone."""
    middle, radius = studio.frame(subject, None)
    taken, kept = {}, None
    kinds = {stats.CLOSER[name] for name in wanted}
    several = len(kinds & set(studio.RECOATED)) > 1
    for name in sorted(dict.fromkeys(wanted), key=lambda name: turn(stats.CLOSER[name])):
        kind, words, more = stats.CLOSER[name], name.capitalize(), ""
        if kind == "person":
            tile = studio.beside_person(view, subject, "", args.width, turns)
        elif kind == "moving":
            clips, (wanted_clip, share) = subject.clips, moment
            clip = next(clip for clip in clips.entries if called(clip) == called(wanted_clip))
            start, end = clips.span(clip)
            clips.play(clip)
            clips.seek(start + (end - start) * share)
            low, high = measure.bounds(measure.collect())
            words = words if called(clip) == "play" else words + ": " + clip
            tile = view.shoot("", (low + high) / 2, float(np.linalg.norm(high - low)) / 2, 40 + 90 * turns, 15, args.width)
            clips.reset()
        elif kind == "outline":  # its shape alone, in the one colour that stands out most on its ground, which is how it reads from far away
            tile = view.shoot("", middle, radius, 40 + 90 * turns, 15, args.width)
            tile[..., :3] = looks.colour(args.near_far[0])
        else:
            if kind in studio.RECOATED and several:
                # Each of these changes what the model is made of, so the later one gets a copy made before the earlier one.
                if kept is None:
                    kept = spare()
                else:
                    for ob, made in kept:
                        for slot, material in zip(ob.material_slots, made):
                            slot.material = material
            bare = studio.Studio(work, subject.size, SimpleNamespace(**{**vars(args), "style": kind}))
            near, aim, round_, up = 1.0, middle, 40 + 90 * turns, 15
            if kind == "wire":
                near = args.near  # one closeness for every model on the page, so that the denser one shows the smaller triangles
                if near < 1:  # and aimed at its surface, since the middle of a model in several pieces can be empty air
                    points = np.concatenate([p.points for p in subject.parts])
                    aim = points[np.argmin(np.linalg.norm(points - np.asarray(middle), axis=1))]
                    words += ", close up"  # said on the page and in the report, since it changes what the picture can be read for
            if kind == "depth":
                # From the front, where depth is what a picture hides. Near and far lie half the model's width either way from its
                # middle, so a model as deep as it is wide runs through both colours and a flat one stays one. Its height is left
                # out, or a standing figure, which is far taller than it is deep, would always look flat.
                size = np.asarray(subject.high) - np.asarray(subject.low)
                bare.deep, round_, up, more = float(size[turns % 2]) / 2, 90 * turns, 0, ": strong is near"
            tile = bare.shoot("", aim, radius * near, round_, up, args.width)
        taken[name] = words, tile, more
    return [taken[name] for name in wanted]


def telling(subject, moves):
    """The clip among these, and how far into it, that is farthest from standing still. A death tells least, so it goes last."""
    clips = subject.clips
    rest, best = [p.points for p in subject.parts], None
    for name in [name for name in clips.entries if called(name) in moves][:8]:
        start, end = clips.span(name)
        ends = {"fall", "die", "dying", "dead", "death"} & {word.lower() for word in re.findall("[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name)}
        clips.play(name)
        for share in (0.25, 0.5, 0.75):
            clips.seek(start + (end - start) * share)
            parts = measure.collect()
            if [len(p.points) for p in parts] == [len(p) for p in rest]:
                away = float(np.mean([np.linalg.norm(p.points - q, axis=1).mean() for p, q in zip(parts, rest)]))
                found = not ends, away, name, share
                best = max(best or found, found)
    clips.reset()
    return best and best[2:]


def outline(tile):
    """The box around what a side shows, as left, top, right, bottom."""
    seen = np.abs(tile - tile[:, 2:3]).max(2) > 14 / 255  # row by row, since a floor is a band of its own
    if not seen.any():
        return 0, 0, tile.shape[1], tile.shape[0]
    down, across = np.flatnonzero(seen.any(1)), np.flatnonzero(seen.any(0))
    return across[0], down[0], across[-1] + 1, down[-1] + 1


def cut(tile, box, w, h):
    """A piece of this size around the middle of a box. Where the picture ends, one that stands on a backdrop is filled up with it, and one that
    is clear of any has nothing there, so that a model seen from close is not smeared on past the edge it was cut at."""
    x, y = round((box[0] + box[2] - w) / 2), round((box[1] + box[3] - h) / 2)
    down, across = (np.clip(np.arange(at, at + n), 0, most - 1) for at, n, most in ((y, h, tile.shape[0]), (x, w, tile.shape[1])))
    piece = tile[np.ix_(down, across)]
    if tile.shape[2] == 4:
        within = ((np.arange(y, y + h) >= 0) & (np.arange(y, y + h) < tile.shape[0]))[:, None] & ((np.arange(x, x + w) >= 0) & (np.arange(x, x + w) < tile.shape[1]))[None]
        piece = piece * within[..., None]
    return piece


def spread(image, w, h):
    """A picture as large as fits a space, with its own ground carried on to fill the rest, so that pictures side by side meet without gaps.
    Where the picture itself reaches the edge it has no ground there to carry on, and it stays as it is."""
    image = look.resize(image, (w, h))[:h, :w]
    tall, across = image.shape[:2]
    if (across, tall) == (w, h):
        return image
    sides = across < w  # room at the sides, or else above and below
    grounds = []
    for edge in (image[:, 0], image[:, -1]) if sides else (image[0], image[-1]):
        k = max(3, len(edge) // 8) | 1
        near = np.lib.stride_tricks.sliding_window_view(np.pad(edge, ((k // 2, k // 2), (0, 0)), mode="edge"), k, axis=0)
        calm = np.median(near, axis=-1)  # the ground without a tip of the model that touches the edge
        odd = np.abs(edge - calm).max(1) > 16 / 255
        ground = np.where(odd[:, None], calm, edge)
        if odd.mean() > 0.1 or np.abs(np.diff(ground, axis=0)).max() > 16 / 255:  # more than a tip, or no plain ground at all
            return image
        grounds.append(ground)
    room = w - across if sides else h - tall
    first, last = room // 2, room - room // 2
    if sides:
        return np.concatenate([np.repeat(grounds[0][:, None], first, 1), image, np.repeat(grounds[1][:, None], last, 1)], 1)
    return np.concatenate([np.repeat(grounds[0][None], first, 0), image, np.repeat(grounds[1][None], last, 0)], 0)


def framed(tile, box, w, h, wide_, tall):
    """A piece of a picture at least this large around a box, in the shape of the space it goes into, with room for its name above what it shows."""
    free = tall - 2 * TAG
    w, h = max(w, h * wide_ / free), max(h, w * free / wide_)
    name = h * 2 * TAG / free
    return cut(tile, (box[0], box[1] - name, box[2], box[3]), round(w), round(h + name))


def thumbs(tiles):
    """The four sides that tell which way it faces, small and at one scale, so a side that's narrow stays narrow."""
    boxes = [outline(tiles[i]) for i in ROUND]  # tiles: on the plain grey
    side = max(max(right - left, bottom - top) for left, top, right, bottom in boxes)
    return [look.resize(cut(tiles[i], box, side, side), (48, 48)) for i, box in zip(ROUND, boxes)]


def facing(mine, goal):
    """Quarter turns that make these four sides look most like those. A lantern looks much the same all round, so it stays as it is."""
    gaps = [np.mean([np.abs(mine[(i + turn) % 4] - goal[i]).mean() for i in range(4)]) for turn in range(4)]
    best = int(np.argmin(gaps))
    return best if gaps[best] < 0.92 * gaps[0] else 0


def portrait(subject, turns, width, height, work):
    """A studio picture, clear of any backdrop: the same lamps and lens for every model, sized to it."""
    s = bpy.context.scene
    ink = subject.surface.ink
    drawn = set()
    for i, part in enumerate(subject.parts):
        mine = subject.surface.origin == i
        if mine.any() and ink[mine].any():
            drawn |= {m for m in part.materials if m and m.use_backface_culling}
    for ob in [ob for ob in s.objects if ob.type == "LIGHT"]:
        ob.hide_render = True
    for block in (s.render, s.render.image_settings, s.cycles, s.view_settings):  # a file may bring settings of its own
        for p in block.bl_rna.properties:
            if not p.is_readonly and p.type not in ("POINTER", "COLLECTION"):
                block.property_unset(p.identifier)
    scale, look_ = 1 / measure.unit(), look.device()
    for material in bpy.data.materials:
        if material.users and material.node_tree and material.use_backface_culling:
            studio.hide_backs(material)
            if material in drawn:
                let_light_by(material)
    points = np.concatenate([p.points[np.unique(p.corners)] for p in subject.parts]) * scale
    low, high = points.min(0), points.max(0)
    size = subject.size * scale
    # It stands on its feet, not on the ink around them.
    foot = np.array([*(low + high)[:2] / 2, subject.surface.points[subject.surface.corners[~ink]][..., 2].min() * scale if not ink.all() else low[2]])
    lens = bpy.data.cameras.new("look portrait")
    eye = bpy.data.objects.new("look portrait", lens)
    s.collection.objects.link(eye)
    s.camera = eye
    lens.lens, lens.sensor_width, lens.sensor_fit = 70, 36, "HORIZONTAL"
    round_ = math.radians(35 + 90 * turns)
    turn = Euler((math.radians(90 - 11), 0, round_)).to_matrix()
    axes = np.array(turn)
    half = lens.sensor_width / 2 / lens.lens
    across, up = half * 0.84, half * height / width * 0.78
    x, y, z = ((points - foot) @ axes).T
    # As near as every point allows, and as far to the side and up as puts them all in the middle.
    left, right, below, above = (x / across + z).max(), (-x / across + z).max(), (y / up + z).max(), (-y / up + z).max()
    spot = axes @ [(left - right) * across / 2, (below - above) * up / 2, max(left + right, below + above) / 2]
    eye.matrix_world = Matrix.Translation(Vector(foot + spot)) @ turn.to_4x4()
    far = float(np.linalg.norm(spot))
    lens.clip_start, lens.clip_end = far / 1000, far * 100

    def lamp(side, lift, away, wide_, strength, color, aim):
        """A round softbox so many degrees round from the lens, as bright on the model whatever its size."""
        light = bpy.data.lights.new("look lamp", "AREA")
        light.shape, light.size, light.spread = "DISK", wide_ * size, math.radians(110)
        light.energy, light.color = strength * math.pi * (away * size) ** 2, color
        around, lift = math.radians(side - 90) + round_, math.radians(lift)
        way = Vector((math.cos(around) * math.cos(lift), math.sin(around) * math.cos(lift), math.sin(lift)))
        ob = bpy.data.objects.new("look lamp", light)
        ob.location, ob.rotation_euler = aim + way * away * size, way.to_track_quat("Z", "Y").to_euler()
        s.collection.objects.link(ob)

    heart = Vector(foot) + Vector((0, 0, (high[2] - low[2]) * 0.45))
    behind = Vector(foot) + Matrix.Rotation(round_, 3, "Z") @ Vector((0, 4.2 * size, 0.9 * size))
    lamp(-50, 46, 4.0, 2.2, 1.9, (1.0, 0.94, 0.86), heart)
    lamp(58, 22, 5.0, 4.0, 0.32, (0.82, 0.90, 1.0), heart)
    lamp(150, 42, 3.6, 1.2, 2.6, (0.88, 0.94, 1.0), heart)
    lamp(-142, 30, 3.8, 1.0, 1.2, (1.0, 0.90, 0.78), heart)
    lamp(0, 62, 3.2, 2.0, 0.7, (0.86, 0.90, 1.0), behind)
    world = s.world = bpy.data.worlds.new("look room")
    studio.wire_up(world)
    sky = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs[0].default_value, sky.inputs[1].default_value = (0.8, 0.87, 1, 1), 0.16

    # More samples than these look the same once the grain is taken out, and a computer without a graphics card would take minutes.
    s.cycles.samples, s.cycles.use_denoising, s.cycles.sample_clamp_indirect = 64 if look_ != "CPU" else 16, True, 8
    s.cycles.denoising_use_gpu = look_ != "CPU"
    for layer in s.view_layers:
        layer.use = layer == bpy.context.view_layer
        layer.material_override = None
    r, v = s.render, s.view_settings
    r.use_compositing = r.use_sequencer = False
    v.view_transform, v.look = look.TONE, "None"
    r.image_settings.file_format, r.image_settings.color_mode, r.film_transparent = "PNG", "RGBA", True  # the look brings the ground it stands on
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    file = str(work / "portrait.png")
    r.filepath = file
    look.steady(lambda: bpy.ops.render.render(write_still=True), seen=look._something(file))
    return whole(file)


def let_light_by(material):
    """An ink outline is a shell around the model. A game lets its lamps shine through, a ray would stop at it."""
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    output = studio.surface_output(material)
    if output is None or not output.inputs["Surface"].is_linked:
        return
    mix = nodes.new("ShaderNodeMixShader")
    link(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    link(output.inputs["Surface"].links[0].from_socket, mix.inputs[2])
    link(mix.outputs[0], output.inputs["Surface"])


def through_camera(path, args, width, work, copy=None):
    """The file through its own camera in its own light. copy: its game copy, which brings neither and takes its place there."""
    subject = scene.Subject(path)
    if copy:
        world = bpy.context.scene
        for ob in {part.owner for part in subject.parts} - set(door.stage()):
            for place in ob.users_collection:
                place.objects.unlink(ob)
        before, eye = set(bpy.data.objects), world.camera
        scene.load(copy, empty=False)
        for ob in set(bpy.data.objects) - before:
            ob.hide_render |= ob.type == "LIGHT"
        world.camera = eye
    asked = SimpleNamespace(**{**vars(args), "view": "camera", "width": width, "clear": False})  # its own sky and ground are part of it
    view = studio.Studio(work, subject.size, asked)
    return view.through_camera(False)[..., :3]


def observe(file, args, work):
    """Open a file once for its sides and its facts."""
    file = Path(file)
    if file.suffix.lower() in PICTURES:
        return dict(file=file, clear=[], tiles=[], facts=None, turns=0)
    subject = opened(file)
    if args.engine == "auto":
        args.engine = studio.auto_engine(work)
    facts, frame, camera = carried(subject, args), studio.frame(subject, None), bpy.context.scene.camera is not None
    clear = sides(subject, args, work)
    return dict(file=file, clear=clear, tiles=[plain(t) for t in clear], facts=facts, turns=0, frame=frame, camera=camera)


def portraits(model, big, args, work, width, height, moment):
    """The large picture, and the closer looks at a solid model."""
    file = model["file"]
    if model["tiles"] and not (args.short or args.photo):
        subject = opened(file)
        view = studio.Studio(work, subject.size, args)
        # The six sides were taken to measure by. Any other place for the camera is taken now, for the page alone, and before a
        # closer look coats the model in something else.
        model["more"] = {name: view.shoot("", *model["frame"], stats.ANGLES[name][0] + 90 * model["turns"], stats.ANGLES[name][1], args.width)
                         for name in args.shots if name in stats.ANGLES and name not in stats.SIDES}
        model["closer"] = closer(subject, view, args, work, model["turns"], moment, [name for name in args.shots if name in stats.CLOSER])
    own = Path(args.original) if args.original and model["role"] != "master" and file.suffix.lower() == ".glb" else file
    if own != file and not big and model["place"]:
        scene.Subject(own)
        model["camera"] = bpy.context.scene.camera is not None
    if big == "camera" or not big and model["tiles"] and model["camera"] and model["place"]:
        return through_camera(own, args, width, work, file if own != file else None)
    if big in stats.SIDES:
        round_, up = stats.SIDES[big]
        subject = opened(file)
        tile = studio.Studio(work, subject.size, args).shoot("", *model["frame"], round_ + 90 * model["turns"], up, width)
        left, top, right, bottom = outline(plain(tile))  # as near as shows all of it, like the drawing it's held beside
        return cut(tile, (left, top, right, bottom), round((right - left) * 1.1), round((bottom - top) * 1.1))
    if big not in ("", "studio"):
        return given(big)
    return portrait(opened(file), model["turns"], width, height, work) if model["tiles"] else given(file)


def plan(many, page=True):
    """How wide a model's part of the page is, and how tall its portrait. The page reads without zooming at half its width, so nothing on it is small."""
    if not page:
        return {1: 2400, 2: 1600}.get(many, 1200), 1600
    return (2300, 1150) if many == 1 else (1130 if many == 2 else 1000, 750)


def photos(args, models, work):
    """The large pictures alone, in rows. In their corners stands what somebody called them and which copy they asked for. One model alone needs neither.
    A heading over a column or a caption over a row gets a strip of its own, so that nothing lies over a picture."""
    per = max(args.rows)
    width, height = plan(per, page=False)
    grid = len(args.rows) > 1 or bool(args.across or args.down)  # in a grid the pictures meet, each on its own ground. A single row stays as it always was
    labels = []
    for m, name in zip(models, args.names):
        name = name or (m["file"].stem if len(models) > 1 and args.copies != "both" and not args.across else "")
        labels.append(", ".join(filter(None, (name, args.copies and m["badge"][0].lower()))))
    starts = list(itertools.accumulate(args.rows, initial=0))
    talls = []
    for at, end in zip(starts, starts[1:]):  # a row is as tall as its tallest picture, and never too low for the names in its corners
        named = 2 * GAP + round(LABEL * 1.7) if grid and any(labels[at:end]) else 0
        talls.append(max(named, min(height, max(round(m["big"].shape[0] * width / m["big"].shape[1]) for m in models[at:end]))))
    down = args.down + [""] * (len(args.rows) - len(args.down))
    over = [HEAD * (bool(words) + bool(i == 0 and args.across)) for i, words in enumerate(down)]  # the headings stand over the first row's caption
    page = Page(per * (width + SEAM) - SEAM, sum(over) + sum(talls) + (len(talls) - 1) * SEAM, looks.chosen(args.look, args.ground))
    for i, words in enumerate(args.across):
        size, lines = wrapped(words, width - 2 * GAP, HEAD - 40, range(60, 30, -4), True)
        words = cut_short(lines[0], width - 2 * GAP, size, True)
        page.text(round(i * (width + SEAM) + (width - wide(words, size, True)) / 2), round((HEAD - size * 0.72) / 2), words, size, page.tone("accent"), True)
    y = 0
    for at, end, tall, strip, words in zip(starts, starts[1:], talls, over, down):
        if words:
            size, lines = wrapped(words, page.dots.shape[1] - 2 * GAP, HEAD - 40, range(52, 30, -2))
            page.text(GAP, round(y + strip - HEAD + (HEAD - size * 0.72) / 2), cut_short(lines[0], page.dots.shape[1] - 2 * GAP, size), size)
        y += strip
        for x, m, label in zip(itertools.count(0, width + SEAM), models[at:end], labels[at:end]):
            clear = m["big"].shape[2] == 4  # it stands on the look's ground, which fills its place. Any other picture carries its own
            page.picture(m["big"] if clear or not grid else spread(m["big"], width, tall), x, y, width, tall, 18 if grid else 0, m["floor"])
            if label:
                page.tag(x + GAP, y + GAP, label[0].upper() + label[1:], width - GAP, LABEL)
        y += tall + SEAM
    page.save(work)


def compose(args, models, judged, work):
    many, per = len(models), max(args.rows)  # past so many side by side, the next row begins
    wears = looks.chosen(args.look, args.ground)
    column, _ = plan(per)
    inner = per * column + (per - 1) * GAP
    row = len(SIDES) if per == 1 else 3  # one model shows six of its sides in a row
    small, third = ((column - (n - 1) * SEAM) // n for n in (row, 3))
    low, deep = round(small * 0.74), round(third * (0.62 if per == 1 else 0.74))
    shown = not args.short and any(m["tiles"] for m in models) and bool(args.shots)  # nothing asked for that can be shown, no room kept for it
    fits = [(len(names), *fitted(place, len(names), (row, small, low, third, deep))) for place, names in runs(args.shots)]
    below = sum(math.ceil(count / per_) * (tall + SEAM) for count, per_, wide_, tall in fits) - SEAM + GAP if shown else 0
    large = round(column * min(0.8, max(m["big"].shape[0] / m["big"].shape[1] for m in models if m["tiles"] or not shown)))  # a tall one would push the rest off the screen

    def lines_of(these):
        """The numbers these models have between them, the fullest list first, so a table has no line that none of its models can fill."""
        return list({cell.title: cell for m in sorted(these, key=lambda m: -len(m["cells"])) for cell in m["cells"]}.values())

    colors = [toned(wears, "accent" if i == many - 1 else "soft") for i in range(many)]  # the last one is the one to look at
    columns = [(m["column"], m["role"], color, {c.title: c for c in m["cells"]}) for m, color in zip(models, colors)]
    if models[0]["heavy"]:
        columns = [("Master, the heavy original", "master", toned(wears, "soft"), {c.title: c for c in models[0]["heavy"]}), ("Game copy, shown here", *columns[0][1:])]
    starts = list(itertools.accumulate(args.rows, initial=0))[:-1]  # the first model of each row
    # Each row of models has its numbers under it. One model with a master has a column for each.
    tables = [columns] if models[0]["heavy"] else [columns[at : at + n] for at, n in zip(starts, args.rows)]
    numbers = [lines_of(models[at : at + n]) for at, n in zip(starts, args.rows)]
    tall = [head(mine) + len(rows) * LINE + 24 for mine, rows in zip(tables, numbers)]
    # One request or picture speaks for all of them. As many as there are models means one each.
    words, art = ((given[0] if len(given) == 1 else "") for given in (args.words, args.picture))
    each = [tuple(given[i] if len(given) > 1 else "" for given in (args.words, args.picture)) for i in range(many)]
    across, above = request_height(words, art), max(request_height(*own) for own in each)
    title = 170 if any(args.under) or any(m["badge"] for m in models) else 110
    band = above + title + large + GAP + below + 10  # one row of models, down to where its numbers begin
    page = Page(inner + 2 * EDGE, EDGE + across + sum(band + high + 2 * GAP for high in tall) + 130 - 2 * GAP, wears)
    y = EDGE
    if across:
        request(page, words, art, args.caption, EDGE, y, inner, across - GAP)
        y += across
    for at, n, mine, rows, high in zip(starts, args.rows, tables, numbers, tall):
        for i, m in enumerate(models[at : at + n], at):
            x = EDGE + (i - at) * (column + GAP)
            if any(each[i]):
                request(page, *each[i], args.caption, x, y, column, above - GAP)
            top = y + above
            taken = page.badge(x + column, top, *m["badge"]) + GAP if m["badge"] else 0
            size, lines = wrapped(m["name"], column - taken, 80, range(76, 34, -4), True)
            page.text(x, top, lines[0], size, colors[i], True)
            if args.under[i]:
                size, lines = wrapped(args.under[i], round(column * 0.7) if taken else column, 60, range(46, 30, -2))
                page.text(x, top + 92, lines[0], size, page.tone("soft"))
            page.picture(m["big"], x, top + title, column, large, 28, m["floor"])
            if shown:
                around(page, m, x, top + title + large + SEAM, column, below - GAP, (row, small, low, third, deep), args.notes[i])
        table(page, mine, rows, EDGE, y + band, inner, high)
        y += band + high + 2 * GAP
    size, lines = wrapped(judged, inner, 96, range(36, 28, -2))
    for i, line in enumerate(lines):
        page.text(EDGE, round(page.dots.shape[0] - 108 + i * size * 1.25), line, size, page.tone("soft"))
    page.save(work)


def around(page, model, x, y, w, h, sizes, note):
    """Every side of a model and a few closer looks, or a word about why there are none."""
    row, small, low, third, deep = sizes
    if not model["tiles"]:
        page.panel(x, y, w, h, lifted=True)
        size, lines = wrapped(note or "A flat picture. There is no 3D model.", w - 160, h - 160, range(84, 40, -4), True)
        for j, words in enumerate(lines):
            page.text(round(x + (w - wide(words, size, True)) / 2), round(y + (h - len(lines) * size * 1.25) / 2 + j * size * 1.25), words, size, page.tone("soft"), True)
        return
    boxes = [outline(t) for t in model["tiles"]]
    across, down = (max(b[2 + j] - b[j] for b in boxes) * 1.06 for j in (0, 1))
    six, nearer = list(stats.SIDES), iter(model["closer"])  # the closer looks come in the order they were asked for
    for place, names in runs(model["shots"]):
        per, wide_, tall = fitted(place, len(names), sizes)
        for j, name in enumerate(names):
            at = x + j % per * (wide_ + SEAM), y + j // per * (tall + SEAM)
            if place:
                tile, box = (model["clear"][six.index(name)], boxes[six.index(name)]) if name in six else (model["more"][name], outline(plain(model["more"][name])))
                # A narrow side comes closer than the widest one, but not so close that the model seems to change size.
                near = max((box[2] - box[0]) * 1.06 / across, (box[3] - box[1]) * 1.06 / down, 0.6)
                page.picture(framed(tile, box, across * near, down * near, wide_, tall), *at, wide_, tall, 16, floor=False)
                words = name.capitalize()
            else:
                words, tile, more = next(nearer)  # more: what to add to its name on the page alone
                box = outline(plain(tile))
                page.picture(framed(tile, box, (box[2] - box[0]) * 1.06, (box[3] - box[1]) * 1.06, wide_, tall), *at, wide_, tall, 16)
                words += more
            page.tag(at[0] + 12, at[1] + 12, words, wide_)
        y += math.ceil(len(names) / per) * (tall + SEAM)


def head(columns):
    """How tall the names over a table are: nothing over one model, and another line where a master needs a word about its numbers."""
    return 0 if len(columns) == 1 else 130 if any(role == "master" for _, role, _, _ in columns) else 80


def table(page, models, rows, x, y, w, h):
    """The numbers, a line for each: what it is in plain words, then how much of it every model has, how that is graded,
    and where it lies between light work and heavy."""
    page.panel(x, y, w, h, corner=32, lifted=True)
    first = round(w * (0.42 if len(models) == 1 else 0.34))
    room = (w - first - 40) // len(models)
    starts = [x + first + i * room for i in range(len(models))]
    ink, soft = page.tone("ink"), page.tone("soft")
    if len(models) > 1:
        for at, (name, role, color, _) in zip(starts, models):
            size, lines = wrapped(name, room - 30, 50, range(38, 26, -2), True)
            page.text(at, y + 38, lines[0], size, color, True)
            if role == "master":
                page.text(at, y + 88, "Not judged, since no game loads it", 32, soft)
        y += head(models)
    scale = min(300, round(room * 0.36))  # how long a meter is
    said = False
    for i, cell in enumerate(rows):
        top = y + i * LINE
        if i or len(models) > 1:
            page.panel(x + 44, top, w - 88, 2, page.tone("faint"), 1)
        page.text(x + 52, top + 32, cell.title.capitalize() if cell.title in OURS else cell.title, 40, ink, True)
        size, lines = wrapped(cell.means, first - 80, 44, range(34, 26, -2))
        page.text(x + 52, top + 90, lines[0], size, soft)
        for at, (_, _, _, cells) in zip(starts, models):
            mine = cells.get(cell.title)
            if mine is None:
                page.text(at, top + 42, "–", 48, soft)
                continue
            judged = mine.load is not None
            color = tuple(round(c * 255) for c in looks.graded(page.wears["grades"], mine.load)) if judged else ink
            free = room - 40 - (scale + 50) * judged - (round(wide(mine.word, 30, True)) + 60) * bool(mine.word)
            size, lines = wrapped(mine.number, free, 70, range(58, 30, -2), True)
            page.text(at, top + 26, lines[0], size, color, True)
            if mine.word:
                page.word(at + round(wide(lines[0], size, True)) + 22, top + 22 + round((size - 30) * 0.4), mine.word, color)
            note = mine.note
            while ". " in note and wide(note, 28) > room - 40:  # what comes first matters most
                note = note.rpartition(". ")[0]
            size, lines = wrapped(note, room - 40, 44, range(34, 26, -2))
            page.text(at, top + 94, lines[0], size, soft)
            if judged:
                right = at + room - 40
                if not said:  # what the two ends of a meter mean, once
                    page.text(right - scale, top + 10, "light work", 26, soft)
                    page.text(right - round(wide("heavy", 26)), top + 10, "heavy", 26, soft)
                    said = True
                page.meter(right - scale, top + 56, scale, mine.load, color)


def request_height(words, art):
    return 580 + GAP if art else 340 + GAP if words else 0


def request(page, words, art, caption, x, y, w, h):
    """What was asked for, in words, a picture or both."""
    page.panel(x, y, w, h, corner=32, lifted=True)
    left, right = x + 56, x + w - 40
    if art:
        art = given(art)
        strip = 54  # what the picture is, under it
        k = min((h - 80 - strip) / art.shape[0], (w * 0.5 if words else w - 80) / art.shape[1])
        across, down = round(art.shape[1] * k), round(art.shape[0] * k)
        a, b = x + w - 40 - across if words else x + (w - across) // 2, y + (h - down - strip) // 2
        page.picture(art, a, b, across, down, 22)
        page.text(a, b + down + 22, cut_short(caption[:1].upper() + caption[1:], across, 30), 30, page.tone("soft"))
        right = a - 50
    if words:
        page.text(left, y + 46, "What was asked for", 34, page.tone("soft"))
        size, lines = wrapped(words + "”", right - left - 80, h - 150, range(96, 35, -3), True)
        at = y + 118 + max(0, (h - 150 - len(lines) * size * 1.25) // 2)
        page.text(left - 4, round(at - size * 0.06), "“", round(size * 1.5), page.tone("accent"), True)  # it opens in the look's own colour, and hangs clear of the words
        for i, line in enumerate(lines):
            page.text(left + round(size * 0.7), round(at + i * size * 1.25), line, size, bold=True)


def run(args, work):
    args.clear, args.person = True, looks.LOOKS[args.look]["person"]  # pictures come clear of a backdrop, for the look to stand them on
    args.near_far = looks.near_far(args.look, args.ground)  # an outline and what is near are drawn strong on the ground they stand on, and what is far fades into it
    lines, models = [], [observe(file, args, work) for file in args.files]
    solid = [m for m in models if m["tiles"]]
    faces = [thumbs(m["tiles"]) for m in solid]
    for m, mine in zip(solid[:-1], faces):
        m["turns"] = facing(mine, faces[-1])
        if m["turns"]:
            lines.append(f"{m['file'].name}: turned {90 * m['turns']} degrees to face the same way")
            m["clear"] = sides(opened(m["file"]), args, work, m["turns"])
            m["tiles"] = [plain(t) for t in m["clear"]]
    judged, moment, asked = "", None, args.roles * (len(models) if len(args.roles) == 1 else 1) or [""] * len(models)
    if solid:
        facts = [m["facts"] for m in solid]
        names, likely = args.stats or stats.pick(facts), stats.guess(facts[-1])
        if not any(asked) and len({stats.guess(f) for f in facts}) > 1:
            lines.append(f"all judged as {stats.ROLES[likely]}, like the last one. Where that's wrong, --for takes one of {', '.join(stats.ROLES)} for each")
        clips = [{called(name) for name in f["clips"]} for f in facts]
        if (moves := set.intersection(*clips)) and not (args.short or args.photo):
            moment = telling(opened(solid[-1]["file"]), moves)
    # Which small pictures the page shows: those asked for, or the usual ones. A movement can only be shown where every model has it,
    # and the usual page shows the bare form only where it can't show one.
    # Lines a dot or two apart run together into one blot. So a heavy model's triangles are seen from as near as gives each about nine
    # dots, where a model fills a third of its picture. On a page of several models the one with the most sets that for them all.
    args.near = min((min(1.0, max(0.04, (args.width**2 / 27 / max(m["facts"]["triangles"], 1)) ** 0.5)) for m in solid), default=1.0)
    usual, wanted = args.shots is None, args.shots or stats.USUAL
    args.shots = [name for name in wanted if moment or name != "moving"]
    if usual and moment:
        args.shots.remove("without colour")
    if not usual and len(args.shots) < len(wanted) and solid and not (args.short or args.photo):
        lines.append("moving is left out: not every model here has a movement to show")
    for m, role in zip(models, asked):
        m["shots"] = args.shots
        m["role"] = (role or likely) if m["tiles"] else ""  # a flat picture isn't for anything in a game
        if m["role"] == "master":
            m["facts"]["lighter"] = None  # its game copy has those for far away
    if args.lighten and solid and not solid[0]["facts"]["master"]:
        heavy = [c for c in stats.cells(solid[0]["facts"], ("triangles", "draws", "materials", "memory"), args.target, solid[0]["role"]) if c.load is not None and c.word != "good"]
        if heavy:
            return stats.HEAVY + ", ".join(f"{c.title.lower()} {c.number}" for c in heavy)
    masters = [m for m in solid if m["role"] == "master"]
    master = masters[0] if len(masters) == 1 and len(solid) > 1 else None
    if master and not args.original:
        args.original = str(master["file"])
    for m, name in zip(models, args.names):
        m["place"] = m["role"] == "place" or m["role"] == "master" and (
            any(other["role"] == "place" for other in solid) if master else stats.guess(m["facts"]) == "place"
        )
        m["badge"] = None
        if m["role"] == "master":
            m["badge"] = MASTER
        elif m["tiles"] and (master or m["facts"]["master"]):
            m["badge"] = GAME
        m["name"] = name or m["file"].stem
        m["column"] = name or (m["name"] if master is None else "Master copy" if m is master else "Game copy")
    if solid:
        judged = stats.basis(args.target, next((m["role"] for m in reversed(solid) if m["role"] != "master"), "master"))
    for m, big in zip(models, args.big):
        m["big"] = portraits(m, big, args, work, *plan(max(args.rows), not args.photo), moment)
        m["floor"] = big not in stats.SIDES  # a picture straight from one side stands on nothing
    if args.photo:
        photos(args, models, work)
        return ""
    for m, extra, maker in zip(models, args.facts, args.under):
        heavy = master if m is not master else None
        m["cells"], m["heavy"] = [], None
        if m["tiles"]:
            was = heavy["facts"] if heavy else m["facts"]["master"]
            m["cells"] = list(stats.cells(m["facts"], names, args.target, m["role"], was))
            if len(models) == 1 and was:  # room for both in the table, since the pictures would look the same
                m["heavy"] = list(stats.cells(was, [n for n in names if n in ("triangles", "draws", "materials", "memory")], args.target, "master"))
        if heavy and m["tiles"]:
            tiles = m["tiles"] if m["turns"] or heavy["turns"] else [plain(t) for t in sides(opened(m["file"]), args, work, frame=heavy["frame"])]
            average, (worst, *_) = look.apart(heavy["tiles"], tiles)
            m["cells"].append(stats.Cell(UNLIKE, "how far its pictures are off, over six sides", f"{average:.1%}", f"{worst:.0%} at the worst spot"))
        if not m["tiles"]:
            m["cells"] = [stats.Cell(stats.STATS["triangles"].title, stats.STATS["triangles"].means, "none", "A flat picture, not a 3D model")]
        for fact in filter(None, extra.split(";")):
            what, _, number = fact.partition("=")
            m["cells"].append(stats.Cell(what.strip(), "", number.strip()))  # under the name they gave it
        lines.append(m["file"].name + f" by {maker}" * bool(maker) + ": " + "; ".join(f"{c.title.lower()} {c.number}" + f" ({c.word})" * bool(c.word) + f", {c.note[:1].lower()}{c.note[1:]}" * bool(c.note) for c in m["cells"]))
    compose(args, models, judged, work)
    seen = next((m["closer"] for m in solid if not args.short), ())
    shows = []
    if solid and args.shots and not (args.short or args.photo):  # only a page with small pictures says which, and in the order it shows them
        nearer = iter(seen)
        shows = [("every side" if names == list(stats.SIDES) else ", ".join(names)) if place else ", ".join(next(nearer)[0].lower() for _ in names) for place, names in runs(args.shots)]
    return "\n".join([*lines, judged, *["shows " + ", then ".join(shows)] * bool(shows)]).strip() + "\n"


def main(work):
    args = SimpleNamespace(**json.loads((work / "request.json").read_text(encoding="utf-8")))
    try:
        told = run(args, work)
    except Problem as problem:
        told = f"error: {problem}\n"
    (work / "report.txt").write_text(told, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[-1]))
