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
import measure
from measure import Problem
import scene
import stats
import studio

SIDES = tuple((name.upper(), round_, up) for name, (round_, up) in stats.SIDES.items())
ROUND = [i for i, (_, _, up) in enumerate(SIDES) if up == 0]  # the four that tell which way it faces
EDGE, GAP, SEAM, LINE, TAG = 50, 40, 10, 132, 26
LABEL = 50  # the letters in the corner of a picture that has no page around it
HEAD = 110  # the strip a heading or a caption stands in, between pictures that have no page around them
BACK, PANEL = (24, 25, 29), (44, 46, 56)
INK, SOFT, GOLD, GREY = (255, 255, 255), (190, 193, 202), (255, 200, 70), (150, 154, 166)
LIGHT_TO_HEAVY = np.array([(98, 222, 132), (172, 222, 96), (255, 214, 84), (255, 158, 70), (255, 98, 88)])
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
MASTER, GAME = ("MASTER COPY", "the heavy original", INK), ("GAME COPY", "what a game loads", GOLD)


class Page:
    """Pictures go down at once. Words wait, so that one layer carries them all."""

    def __init__(self, width, height):
        self.dots = np.full((height, width, 3), np.array(BACK) / 255, np.float32)
        self.words = []

    def panel(self, x, y, w, h, color=PANEL, corner=24):
        down, across = np.mgrid[0.5:h, 0.5:w]
        far = np.hypot(np.maximum(np.abs(across - w / 2) - w / 2 + corner, 0), np.maximum(np.abs(down - h / 2) - h / 2 + corner, 0))
        cover = np.clip(corner - far + 0.5, 0, 1)[..., None]
        here = self.dots[y : y + h, x : x + w]
        here[:] = here * (1 - cover) + np.array(color) / 255 * cover

    def picture(self, image, x, y, w, h):
        """As large as fits, in the middle."""
        image = look.resize(image, (w, h))[:h, :w]
        x, y = x + (w - image.shape[1]) // 2, y + (h - image.shape[0]) // 2
        self.dots[y : y + image.shape[0], x : x + image.shape[1]] = image

    def text(self, x, y, words, size, color=INK, bold=False):
        """y is where capitals begin."""
        self.words.append((x, y, words, size, color, bold))

    def tag(self, x, y, words, room=1000, size=TAG):
        """A name in the corner of a picture, cut to the room there is."""
        words = cut_short(words, room - 2 * size, size, True)
        self.panel(x, y, round(wide(words, size, True)) + size, round(size * 1.7), corner=round(size * 0.4))
        self.text(x + size // 2, round(y + size * 0.48), words, size, bold=True)

    def badge(self, right, y, words, means, color):
        """What something is, at the end of a line, so that nothing lies over the picture, and below it what that means for anyone who doesn't know. Gives the width it takes."""
        across = round(wide(words, 34, True)) + 40
        self.panel(right - across, y - 8, across, 60, color, 14)
        self.text(right - across + 20, y + 10, words, 34, BACK, True)
        self.text(right - round(wide(means, 34)), y + 100, means, 34, SOFT)
        return across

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


def on_white(path):
    dots = whole(path)
    return dots[..., :3] * dots[..., 3:] + 1 - dots[..., 3:]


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


def shade(load):
    """From green through yellow to red, without a step."""
    return tuple(np.interp(load * (len(LIGHT_TO_HEAVY) - 1), range(len(LIGHT_TO_HEAVY)), channel) for channel in LIGHT_TO_HEAVY.T)


def opened(file):
    """The model in a file, without the backdrop a Blender scene was photographed on."""
    subject = scene.Subject(Path(file))
    if subject.path.suffix.lower() == ".blend" and (stage := door.stage()):
        for ob in stage:
            ob.hide_render = True
        subject.read()
    return subject


def sides(subject, args, work, turns=0, frame=None):
    """Every side as a game shows it."""
    view = studio.Studio(work, subject.size, args)
    middle, radius = frame or studio.frame(subject, None)
    return [view.shoot("", middle, radius, round_ + 90 * turns, up, args.width)[..., :3] for _, round_, up in SIDES]


def closer(subject, args, work, turns, moment):
    """What the sides don't tell: how big it is, how it moves or what its bare form is like, and how it's built. moment: the clip that every model here has and how far into
    it to look. Without one, all of them show their bare form, because the same place on the page shows the same thing for all."""
    view = studio.Studio(work, subject.size, args)
    middle, radius = studio.frame(subject, None)
    yield "BESIDE A PERSON", studio.beside_person(view, subject, "", args.width, turns)[..., :3]
    if moment:
        clips, (wanted, share) = subject.clips, moment
        name = next(name for name in clips.entries if called(name) == called(wanted))
        start, end = clips.span(name)
        clips.play(name)
        clips.seek(start + (end - start) * share)
        low, high = measure.bounds(measure.collect())
        words = "MOVING" if called(name) == "play" else "MOVING: " + name.upper()
        yield words, view.shoot("", (low + high) / 2, float(np.linalg.norm(high - low)) / 2, 40 + 90 * turns, 15, args.width)[..., :3]
        clips.reset()
    for words, style in ([] if moment else [("WITHOUT COLOUR", "clay")]) + [("ITS TRIANGLES", "wire")]:
        bare = studio.Studio(work, subject.size, SimpleNamespace(**{**vars(args), "style": style}))
        yield words, bare.shoot("", middle, radius, 40 + 90 * turns, 15, args.width)[..., :3]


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
    """A piece of this size around the middle of a box, filled up with the backdrop where the picture ends."""
    x, y = round((box[0] + box[2] - w) / 2), round((box[1] + box[3] - h) / 2)
    down, across = (np.clip(np.arange(at, at + n), 0, most - 1) for at, n, most in ((y, h, tile.shape[0]), (x, w, tile.shape[1])))
    return tile[np.ix_(down, across)]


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
    boxes = [outline(tiles[i]) for i in ROUND]
    side = max(max(right - left, bottom - top) for left, top, right, bottom in boxes)
    return [look.resize(cut(tiles[i], box, side, side), (48, 48)) for i, box in zip(ROUND, boxes)]


def facing(mine, goal):
    """Quarter turns that make these four sides look most like those. A lantern looks much the same all round, so it stays as it is."""
    gaps = [np.mean([np.abs(mine[(i + turn) % 4] - goal[i]).mean() for i in range(4)]) for turn in range(4)]
    best = int(np.argmin(gaps))
    return best if gaps[best] < 0.92 * gaps[0] else 0


def portrait(subject, turns, width, height, work):
    """A studio picture: the same lamps, backdrop and lens for every model, sized to it."""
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

    # A floor that curves up into a wall behind it, square to the lens.
    reach, back, bow = 24 * size, 2.2 * size, 2.4 * size
    bend = [(back + bow * math.sin(a), bow - bow * math.cos(a)) for a in np.linspace(0, math.pi / 2, 24)]
    profile = [(-reach, 0), *bend, (back + bow, reach)]
    wall = bpy.data.meshes.new("look backdrop")
    wall.from_pydata([(w * reach, d, h) for d, h in profile for w in (-1, 1)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(profile) - 1)])
    wall.shade_smooth()
    paper = bpy.data.materials.new("look backdrop")
    studio.wire_up(paper)
    shader = next(n for n in paper.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (0.115, 0.12, 0.135, 1), 0.6
    wall.materials.append(paper)
    drop = bpy.data.objects.new("look backdrop", wall)
    drop.location, drop.rotation_euler.z = foot, round_
    s.collection.objects.link(drop)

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
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGB"
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    file = str(work / "portrait.png")
    r.filepath = file
    look.steady(lambda: bpy.ops.render.render(write_still=True), seen=look._something(file))
    return look.load(file)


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
    asked = SimpleNamespace(**{**vars(args), "view": "camera", "width": width})
    view = studio.Studio(work, subject.size, asked)
    return view.through_camera(False)[..., :3]


def observe(file, args, work):
    """Open a file once for its sides and its facts."""
    file = Path(file)
    if file.suffix.lower() in PICTURES:
        return dict(file=file, tiles=[], facts=None, turns=0)
    subject = opened(file)
    if args.engine == "auto":
        args.engine = studio.auto_engine(work)
    facts, frame, camera = carried(subject, args), studio.frame(subject, None), bpy.context.scene.camera is not None
    return dict(file=file, tiles=sides(subject, args, work), facts=facts, turns=0, frame=frame, camera=camera)


def portraits(model, big, args, work, width, height, moment):
    """The large picture, and the closer looks at a solid model."""
    file = model["file"]
    if model["tiles"] and not (args.short or args.photo):
        model["closer"] = list(closer(opened(file), args, work, model["turns"], moment))
    own = Path(args.original) if args.original and model["role"] != "master" and file.suffix.lower() == ".glb" else file
    if own != file and not big and model["place"]:
        scene.Subject(own)
        model["camera"] = bpy.context.scene.camera is not None
    if big == "camera" or not big and model["tiles"] and model["camera"] and model["place"]:
        return through_camera(own, args, width, work, file if own != file else None)
    if big in stats.SIDES:
        round_, up = stats.SIDES[big]
        subject = opened(file)
        tile = studio.Studio(work, subject.size, args).shoot("", *model["frame"], round_ + 90 * model["turns"], up, width)[..., :3]
        left, top, right, bottom = outline(tile)  # as near as shows all of it, like the drawing it's held beside
        return cut(tile, (left, top, right, bottom), round((right - left) * 1.1), round((bottom - top) * 1.1))
    if big not in ("", "studio"):
        return on_white(big)
    return portrait(opened(file), model["turns"], width, height, work) if model["tiles"] else on_white(file)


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
    page = Page(per * (width + SEAM) - SEAM, sum(over) + sum(talls) + (len(talls) - 1) * SEAM)
    for i, words in enumerate(args.across):
        size, lines = wrapped(words, width - 2 * GAP, HEAD - 40, range(60, 30, -4), True)
        words = cut_short(lines[0], width - 2 * GAP, size, True)
        page.text(round(i * (width + SEAM) + (width - wide(words, size, True)) / 2), round((HEAD - size * 0.72) / 2), words, size, GOLD, True)
    y = 0
    for at, end, tall, strip, words in zip(starts, starts[1:], talls, over, down):
        if words:
            size, lines = wrapped(words, page.dots.shape[1] - 2 * GAP, HEAD - 40, range(52, 30, -2))
            page.text(GAP, round(y + strip - HEAD + (HEAD - size * 0.72) / 2), cut_short(lines[0], page.dots.shape[1] - 2 * GAP, size), size)
        y += strip
        for x, m, label in zip(itertools.count(0, width + SEAM), models[at:end], labels[at:end]):
            page.picture(spread(m["big"], width, tall) if grid else m["big"], x, y, width, tall)
            if label:
                page.tag(x + GAP, y + GAP, label[0].upper() + label[1:], width - GAP, LABEL)
        y += tall + SEAM
    page.save(work)


def compose(args, models, judged, work):
    many, per = len(models), max(args.rows)  # past so many side by side, the next row begins
    column, _ = plan(per)
    inner = per * column + (per - 1) * GAP
    row = len(SIDES) if per == 1 else 3  # one model shows its sides in a single row
    small, third = ((column - (n - 1) * SEAM) // n for n in (row, 3))
    low, deep = round(small * 0.74), round(third * (0.62 if per == 1 else 0.74))
    shown = not args.short and any(m["tiles"] for m in models)
    below = math.ceil(len(SIDES) / row) * (low + SEAM) + deep + GAP if shown else 0
    large = round(column * min(0.8, max(m["big"].shape[0] / m["big"].shape[1] for m in models if m["tiles"] or not shown)))  # a tall one would push the rest off the screen
    def lines_of(these):
        """The numbers these models have between them, the fullest list first, so a table has no line that none of its models can fill."""
        return list({cell.title: cell for m in sorted(these, key=lambda m: -len(m["cells"])) for cell in m["cells"]}.values())

    colors = [GOLD if i == many - 1 else GREY for i in range(many)]
    columns = [(m["column"], m["role"], color, {c.title: c for c in m["cells"]}) for m, color in zip(models, colors)]
    if models[0]["heavy"]:
        columns = [("Master, the heavy original", "master", GREY, {c.title: c for c in models[0]["heavy"]}), ("Game copy, shown here", *columns[0][1:])]
    starts = list(itertools.accumulate(args.rows, initial=0))[:-1]  # the first model of each row
    # Each row of models has its numbers under it. One model with a master has a column for each.
    tables = [columns] if models[0]["heavy"] else [columns[at : at + n] for at, n in zip(starts, args.rows)]
    numbers = [lines_of(models[at : at + n]) for at, n in zip(starts, args.rows)]
    tall = [head(mine) + len(rows) * LINE + 20 for mine, rows in zip(tables, numbers)]
    # One request or picture speaks for all of them. As many as there are models means one each.
    words, art = ((given[0] if len(given) == 1 else "") for given in (args.words, args.picture))
    each = [tuple(given[i] if len(given) > 1 else "" for given in (args.words, args.picture)) for i in range(many)]
    across, above = request_height(words, art), max(request_height(*own) for own in each)
    title = 170 if any(args.under) or any(m["badge"] for m in models) else 110
    band = above + title + large + GAP + below + 10  # one row of models, down to where its numbers begin
    page = Page(inner + 2 * EDGE, EDGE + across + sum(band + high + 2 * GAP for high in tall) + 130 - 2 * GAP)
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
                page.text(x, top + 92, lines[0], size)
            page.picture(m["big"], x, top + title, column, large)
            if shown:
                around(page, m, x, top + title + large + SEAM, column, below - GAP, (row, small, low, third, deep), args.notes[i])
        table(page, mine, rows, EDGE, y + band, inner, high)
        y += band + high + 2 * GAP
    size, lines = wrapped(judged, inner, 96, range(36, 28, -2))
    for i, line in enumerate(lines):
        page.text(EDGE, round(page.dots.shape[0] - 108 + i * size * 1.25), line, size, SOFT)
    page.save(work)


def around(page, model, x, y, w, h, sizes, note):
    """Every side of a model and a few closer looks, or a word about why there are none."""
    row, small, low, third, deep = sizes
    if not model["tiles"]:
        page.panel(x, y, w, h)
        size, lines = wrapped(note or "A flat picture. There is no 3D model.", w - 160, h - 160, range(84, 40, -4), True)
        for j, words in enumerate(lines):
            page.text(round(x + (w - wide(words, size, True)) / 2), round(y + (h - len(lines) * size * 1.25) / 2 + j * size * 1.25), words, size, SOFT, True)
        return
    boxes = [outline(t) for t in model["tiles"]]
    across, down = (max(b[2 + j] - b[j] for b in boxes) * 1.06 for j in (0, 1))
    for j, (tile, box) in enumerate(zip(model["tiles"], boxes)):
        # A narrow side comes closer than the widest one, but not so close that the model seems to change size.
        near = max((box[2] - box[0]) * 1.06 / across, (box[3] - box[1]) * 1.06 / down, 0.6)
        page.picture(framed(tile, box, across * near, down * near, small, low), x + j % row * (small + SEAM), y + j // row * (low + SEAM), small, low)
        page.tag(x + j % row * (small + SEAM) + 10, y + j // row * (low + SEAM) + 10, SIDES[j][0], small)
    under = y + h - deep
    for j, (words, tile) in enumerate(model["closer"]):
        box = outline(tile)
        page.picture(framed(tile, box, (box[2] - box[0]) * 1.06, (box[3] - box[1]) * 1.06, third, deep), x + j * (third + SEAM), under, third, deep)
        page.tag(x + j * (third + SEAM) + 10, under + 10, words, third)


def head(columns):
    """How tall the names over a table are: nothing over one model, and another line where a master needs a word about its numbers."""
    return 0 if len(columns) == 1 else 130 if any(role == "master" for _, role, _, _ in columns) else 80


def table(page, models, rows, x, y, w, h):
    """The numbers, a line for each: what it is in plain words, then how much of it every model has."""
    page.panel(x, y, w, h)
    first = round(w * (0.46 if len(models) == 1 else 0.36))
    room = (w - first - 40) // len(models)
    starts = [x + first + i * room for i in range(len(models))]
    if len(models) > 1:
        for at, (name, role, color, _) in zip(starts, models):
            size, lines = wrapped(name, room - 30, 50, range(38, 26, -2), True)
            page.text(at, y + 34, lines[0], size, color, True)
            if role == "master":
                page.text(at, y + 84, "Not judged, since no game loads it", 32, SOFT)
        y += head(models)
    for i, cell in enumerate(rows):
        top = y + i * LINE
        if i or len(models) > 1:
            page.dots[top : top + 2, x + 40 : x + w - 40] = np.array(BACK) / 255
        page.text(x + 40, top + 26, cell.title, 42, GOLD, True)
        size, lines = wrapped(cell.means, first - 70, 44, range(34, 26, -2))
        page.text(x + 40, top + 82, lines[0], size, SOFT)
        for at, (_, _, _, cells) in zip(starts, models):
            mine = cells.get(cell.title)
            if mine is None:
                page.text(at, top + 36, "–", 48, SOFT)
                continue
            color = INK if mine.load is None else shade(mine.load)
            size, lines = wrapped(mine.number, room - 30 - wide("  " + mine.word, 38, True), 70, range(56, 30, -2), True)
            page.text(at, top + 20, lines[0], size, color, True)
            page.text(at + wide(lines[0], size, True) + 20, top + 20 + (size - 38) * 0.72, mine.word, 38, color, True)
            note = mine.note
            while ". " in note and wide(note, 28) > room - 30:  # what comes first matters most
                note = note.rpartition(". ")[0]
            size, lines = wrapped(note, room - 30, 44, range(34, 26, -2))
            page.text(at, top + 82, lines[0], size, SOFT)


def request_height(words, art):
    return 580 + GAP if art else 340 + GAP if words else 0


def request(page, words, art, caption, x, y, w, h):
    """What was asked for, in words, a picture or both."""
    page.panel(x, y, w, h, corner=30)
    page.panel(x, y, 14, h, GOLD, 7)
    left, right = x + 54, x + w - 30
    if art:
        art = on_white(art)
        for strip in 50, 90:  # what the picture is goes above it, on a second line where it's narrow
            k = min((h - 40 - strip) / art.shape[0], (w * 0.55 if words else w - 80) / art.shape[1])
            across, down = round(art.shape[1] * k), round(art.shape[0] * k)
            size, lines = wrapped(caption.upper(), across, strip - 10, range(32, 23, -1), True)
            if " ".join(lines) == caption.upper():
                break
        a, b = x + w - 20 - across if words else x + (w - across) // 2, y + (h - down - strip) // 2
        for i, line in enumerate(lines):
            page.text(a, round(b + i * size * 1.25), line, size, GOLD, True)
        page.picture(art, a, b + strip, across, down)
        right = x + w - 60 - across
    if words:
        page.text(left, y + 40, "WHAT WAS ASKED FOR", 42, GOLD, True)
        size, lines = wrapped("“" + words + "”", right - left, h - 140, range(96, 35, -3), True)
        at = y + 112 + max(0, (h - 140 - len(lines) * size * 1.25) // 2)
        for i, line in enumerate(lines):
            page.text(left, round(at + i * size * 1.25), line, size, INK, True)


def run(args, work):
    lines, models = [], [observe(file, args, work) for file in args.files]
    solid = [m for m in models if m["tiles"]]
    looks = [thumbs(m["tiles"]) for m in solid]
    for m, mine in zip(solid[:-1], looks):
        m["turns"] = facing(mine, looks[-1])
        if m["turns"]:
            lines.append(f"{m['file'].name}: turned {90 * m['turns']} degrees to face the same way")
            m["tiles"] = sides(opened(m["file"]), args, work, m["turns"])
    judged, moment, asked = "", None, args.roles * (len(models) if len(args.roles) == 1 else 1) or [""] * len(models)
    if solid:
        facts = [m["facts"] for m in solid]
        names, likely = args.stats or stats.pick(facts), stats.guess(facts[-1])
        if not any(asked) and len({stats.guess(f) for f in facts}) > 1:
            lines.append(f"all judged as {stats.ROLES[likely]}, like the last one. Where that's wrong, --for takes one of {', '.join(stats.ROLES)} for each")
        clips = [{called(name) for name in f["clips"]} for f in facts]
        if (moves := set.intersection(*clips)) and not (args.short or args.photo):
            moment = telling(opened(solid[-1]["file"]), moves)
    for m, role in zip(models, asked):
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
            tiles = m["tiles"] if m["turns"] or heavy["turns"] else sides(opened(m["file"]), args, work, frame=heavy["frame"])
            average, (worst, *_) = look.apart(heavy["tiles"], tiles)
            m["cells"].append(stats.Cell("UNLIKE THE MASTER", "how far its pictures are off, over six sides", f"{average:.1%}", f"{worst:.0%} at the worst spot"))
        if not m["tiles"]:
            m["cells"] = [stats.Cell(stats.STATS["triangles"].title, stats.STATS["triangles"].means, "none", "A flat picture, not a 3D model")]
        for fact in filter(None, extra.split(";")):
            what, _, number = fact.partition("=")
            m["cells"].append(stats.Cell(what.strip().upper(), "", number.strip()))
        lines.append(m["file"].name + f" by {maker}" * bool(maker) + ": " + "; ".join(f"{c.title.lower()} {c.number}" + f" ({c.word})" * bool(c.word) + f", {c.note[:1].lower()}{c.note[1:]}" * bool(c.note) for c in m["cells"]))
    compose(args, models, judged, work)
    seen = next((m["closer"] for m in solid if not args.short), ())
    return "\n".join([*lines, judged, *["shows every side, then " + ", ".join(words.lower() for words, _ in seen)] * bool(seen)]).strip() + "\n"


def main(work):
    args = SimpleNamespace(**json.loads((work / "request.json").read_text(encoding="utf-8")))
    try:
        told = run(args, work)
    except Problem as problem:
        told = f"error: {problem}\n"
    (work / "report.txt").write_text(told, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[-1]))
