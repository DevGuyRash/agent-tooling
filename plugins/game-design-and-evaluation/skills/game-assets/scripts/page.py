"""Blender worker for show.py: portraits, every side and the numbers of one or more models, laid out on one page."""

import json
import math
from pathlib import Path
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

SIDES = (("front", 0, 0), ("left", 90, 0), ("back", 180, 0), ("back-right", 220, 20), ("right", 270, 0), ("top", 0, 90))
ROUND = [i for i, (_, _, up) in enumerate(SIDES) if up == 0]  # the four that tell which way it faces
EDGE, GAP, SEAM = 70, 60, 12
BACK, PANEL = (24, 25, 29), (44, 46, 56)
INK, SOFT, GOLD, GREY = (255, 255, 255), (190, 193, 202), (255, 200, 70), (150, 154, 166)
LIGHT_TO_HEAVY = np.array([(98, 222, 132), (172, 222, 96), (255, 214, 84), (255, 158, 70), (255, 98, 88)])
PICTURES = (".png", ".jpg", ".jpeg", ".webp")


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


def carried(subject, file):
    """What a player's machine has to carry for this file, and how big it is in the world."""
    slots, images = measure.surfaces(subject.parts)
    return dict(
        triangles=sum(len(p.corners) for p in subject.parts),
        lighter=list(lighter(file)),
        draws=len(slots),
        materials=len(set(slots)),
        images=[tuple(i.size) for i in images if i.size[0] and i.size[1]],
        bones=sum(len(rig.data.bones) for rig in subject.clips.rigs),
        clips=list(subject.clips.entries),
        bytes=file.stat().st_size,
        extent=(subject.high - subject.low).tolist(),
    )


def together(told, files, args):
    """The facts of a model that may come in several files."""
    facts = {key: sum((t[key] for t in told), type(told[0][key])()) for key in told[0] if key != "extent"}
    images = facts["images"]
    if len(told) > 1:
        facts["lighter"] = []
    return dict(
        facts,
        about=" + ".join(f"{t['triangles']:,} {Path(f).stem}" for t, f in zip(told, files)) if len(told) > 1 else "",
        memory=measure.megabytes([SimpleNamespace(size=size) for size in images]),
        pictures=len(images),
        largest=max(map(max, images), default=0),
        extent=told[0]["extent"],
        imperial=args.units == "imperial",
    )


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


def sides(subject, args, work, turns=0):
    """Every side as a game shows it."""
    view = studio.Studio(work, subject.size, args)
    middle, radius = studio.frame(subject, None)
    return [view.shoot("", middle, radius, round_ + 90 * turns, up, args.width)[..., :3] for _, round_, up in SIDES]


def closer(subject, args, work, turns):
    """What the sides don't tell: how big it is, how it moves or what its bare form is like, and how it's built."""
    view = studio.Studio(work, subject.size, args)
    middle, radius = studio.frame(subject, None)
    yield "BESIDE A PERSON", studio.beside_person(view, subject, "", args.width)[..., :3]
    clips = subject.clips
    if clips.entries:
        rest, best = [p.points for p in subject.parts], (0, None, None)
        for name in list(clips.entries)[:6]:  # the moment that is farthest from standing still
            start, end = clips.span(name)
            clips.play(name)
            for frame in np.linspace(start, end, 5)[1:-1]:
                clips.seek(float(frame))
                parts = measure.collect()
                if [len(p.points) for p in parts] == [len(p) for p in rest]:
                    away = float(np.mean([np.linalg.norm(p.points - q, axis=1).mean() for p, q in zip(parts, rest)]))
                    best = max(best, (away, name, float(frame)), key=lambda b: b[0])
        if best[1]:
            clips.play(best[1])
            clips.seek(best[2])
            low, high = measure.bounds(measure.collect())
            yield "MOVING: " + best[1].upper()[:20], view.shoot("", (low + high) / 2, float(np.linalg.norm(high - low)) / 2, 40 + 90 * turns, 15, args.width)[..., :3]
        clips.reset()
    for words, style in [("ITS TRIANGLES", "wire")] if clips.entries else [("WITHOUT COLOUR", "clay"), ("ITS TRIANGLES", "wire")]:
        bare = studio.Studio(work, subject.size, SimpleNamespace(**{**vars(args), "style": style}))
        yield words, bare.shoot("", middle, radius, 40 + 90 * turns, 15, args.width)[..., :3]


def outline(tile):
    """The box around what a side shows, as left, top, right, bottom."""
    seen = np.abs(tile - tile[2, 2]).max(2) > 14 / 255
    if not seen.any():
        return 0, 0, tile.shape[1], tile.shape[0]
    down, across = np.flatnonzero(seen.any(1)), np.flatnonzero(seen.any(0))
    return across[0], down[0], across[-1] + 1, down[-1] + 1


def cut(tile, box, w, h):
    """A piece of this size around the middle of a box, filled up with the backdrop where the picture ends."""
    x, y = round((box[0] + box[2] - w) / 2), round((box[1] + box[3] - h) / 2)
    out = np.tile(tile[2, 2], (h, w, 1)).astype(np.float32)
    top, left, low, right = max(y, 0), max(x, 0), min(y + h, tile.shape[0]), min(x + w, tile.shape[1])
    out[top - y : low - y, left - x : right - x] = tile[top:low, left:right]
    return out


def thumb(tile):
    box = outline(tile)
    side = max(box[2] - box[0], box[3] - box[1])
    return look.resize(cut(tile, box, side, side), (48, 48))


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

    s.cycles.samples, s.cycles.use_denoising, s.cycles.sample_clamp_indirect = 128 if look_ != "CPU" else 48, True, 8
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


def through_camera(path, args, width, work):
    """The file through its own camera in its own light."""
    subject = scene.Subject(path)
    asked = SimpleNamespace(**{**vars(args), "view": "camera", "width": width})
    view = studio.Studio(work, subject.size, asked)
    return view.through_camera(False)[..., :3]


def observe(files, args, work):
    """Open every file of one model once: its sides and its facts."""
    if Path(files[0]).suffix.lower() in PICTURES:
        return dict(files=files, tiles=[], facts=None, turns=0)
    tiles, told = [], []
    for file in files:
        subject = opened(file)
        told.append(carried(subject, Path(file)))
        if not tiles:
            if args.engine == "auto":
                args.engine = scene.auto_engine(work)
            tiles = sides(subject, args, work)
    return dict(files=files, tiles=tiles, facts=together(told, files, args), turns=0)


def portraits(model, big, args, work):
    """The large picture, and the closer looks at a solid model."""
    first = Path(model["files"][0])
    if model["tiles"]:
        model["closer"] = list(closer(opened(first), args, work, model["turns"]))
    if big == "camera":
        return through_camera(first, args, 1885, work)
    if big not in ("", "studio"):
        return on_white(big)
    return portrait(opened(first), model["turns"], 2400, 1200, work) if model["tiles"] else on_white(first)


def compose(args, models, judged, work):
    many = len(models)
    column = 2400 if many == 1 else 1885
    width = 2 * EDGE + many * column + (many - 1) * GAP
    row = len(SIDES) if many == 1 else 3  # one model shows its sides in a single row
    small = (column - (row - 1) * SEAM) // row
    low = round(small * 0.72)
    shown = max(len(m.get("closer", ())) for m in models)
    third = (column - 2 * SEAM) // 3
    deep = round(third * 0.62)
    below = math.ceil(len(SIDES) / row) * (low + SEAM) + deep if shown else 0
    shapes = [m["big"].shape[0] / m["big"].shape[1] for m in models if m["tiles"] or not shown]
    large = round(column * max(shapes))
    line = 232
    tall = math.ceil(max(len(m["cells"]) for m in models) / row) * line + 40
    # One request or picture speaks for all of them. As many as there are models means one each.
    words, art = ((given[0] if len(given) == 1 else "") for given in (args.words, args.picture))
    each = [tuple(given[i] if len(given) > 1 else "" for given in (args.words, args.picture)) for i in range(many)]
    across = request_height(words, art, 1060 if max(shapes) > 0.52 else 600)
    above = max(request_height(w, a, 600) for w, a in each)
    title = 190 if any(args.under) else 130
    page = Page(width, EDGE + across + above + title + large + (24 + below if below else 0) + 24 + tall + 100)
    y = EDGE
    if across:
        request(page, words, art, EDGE, y, width - 2 * EDGE, across - GAP)
        y += across
    for i, m in enumerate(models):
        if any(each[i]):
            request(page, *each[i], EDGE + i * (column + GAP), y, column, above - GAP)
    y += above
    for i, m in enumerate(models):
        x, top, bright = EDGE + i * (column + GAP), y, GOLD if i == many - 1 else GREY
        size, lines = wrapped(args.names[i] or Path(m["files"][0]).stem, column, 110, range(96, 40, -4), True)
        page.text(x, top, lines[0], size, bright, True)
        if args.under[i]:
            size, lines = wrapped(args.under[i], column, 70, range(54, 30, -4))
            page.text(x, top + 114, lines[0], size)
        top += title
        page.picture(m["big"], x, top, column, large)
        top += large + 24
        if m["tiles"]:
            boxes = [outline(t) for t in m["tiles"]]
            w, h = (max(b[2 + j] - b[j] for b in boxes) * 1.1 for j in (0, 1))
            w, h = round(max(w, h * small / low)), round(max(h, w * low / small))
            for j, (tile, box) in enumerate(zip(m["tiles"], boxes)):
                page.picture(cut(tile, box, w, h), x + j % row * (small + SEAM), top + j // row * (low + SEAM), small, low)
            under = top + below - deep
            for j, (words, tile) in enumerate(m["closer"]):
                box = outline(tile)
                free = deep / (deep - 80)  # the words go above it
                w, h = (box[2] - box[0]) * 1.06, (box[3] - box[1]) * 1.06 * free
                a, w, h = x + j * (third + SEAM), round(max(w, h * third / deep)), round(max(h, w * deep / third))
                page.picture(cut(tile, (box[0], box[1] - round(h * (1 - 1 / free)), box[2], box[3]), w, h), a, under, third, deep)
                page.panel(a + 14, under + 14, round(wide(words, 30, True)) + 32, 52, corner=12)
                page.text(a + 30, under + 29, words, 30, bold=True)
        elif below:
            page.panel(x, top, column, below)
            size, lines = wrapped(args.notes[i] or "A flat picture. There is no 3D model.", column - 160, below - 160, range(110, 40, -4), True)
            for j, words in enumerate(lines):
                page.text(round(x + (column - wide(words, size, True)) / 2), round(top + (below - len(lines) * size * 1.25) / 2 + j * size * 1.25), words, size, SOFT, True)
        top += below + 24 if below else 0
        page.panel(x, top, column, tall)
        for j, cell in enumerate(m["cells"]):
            figure(page, cell, x + 40 + j % row * ((column - 40) // row), top + 34 + j // row * line, (column - 40) // row - 30, bright)
    size, lines = wrapped(judged, width - 2 * EDGE, 44, range(34, 18, -2))
    page.text(EDGE, page.dots.shape[0] - 68, lines[0], size, SOFT)
    page.save(work)


def request_height(words, art, pictured):
    return pictured + GAP if art else 440 + GAP if words else 0


def request(page, words, art, x, y, w, h):
    """What was asked for, in words, a picture or both."""
    page.panel(x, y, w, h, corner=30)
    page.panel(x, y, 18, h, GOLD, 9)
    left, right = x + 70, x + w - 40
    if art:
        art = on_white(art)
        k = min((h - 60) / art.shape[0], (w * 0.5 if words else w - 120) / art.shape[1])
        across, down = round(art.shape[1] * k), round(art.shape[0] * k)
        page.picture(art, x + w - 30 - across if words else x + (w - across) // 2, y + (h - down) // 2, across, down)
        right = x + w - 90 - across
    if words:
        page.text(left, y + 50, "THE REQUEST", 54, GOLD, True)
        size, lines = wrapped("“" + words + "”", right - left, h - 190, range(140, 47, -4), True)
        at = y + 140 + max(0, (h - 190 - len(lines) * size * 1.25) // 2)
        for i, line in enumerate(lines):
            page.text(left, round(at + i * size * 1.25), line, size, INK, True)


def figure(page, cell, x, y, room, bright):
    """One number: what it is, how much, how heavy that is, and what it means."""
    color = INK if cell.load is None else shade(cell.load)
    page.text(x, y, cell.title, 36, bright, True)
    beside = wide("  " + cell.word, 40, True) if cell.word else 0
    size, lines = wrapped(cell.number, room - beside, 100, range(84, 30, -4), True)
    page.text(x, y + 50, lines[0], size, color, True)
    if cell.word:
        page.text(x + wide(lines[0], size, True) + 22, y + 50 + (size - 40) * 0.72, cell.word, 40, color, True)
    size, lines = wrapped(cell.means, room, 76, (34, 32, 30, 28))
    for i, words in enumerate(lines):
        page.text(x, round(y + 138 + i * size * 1.2), words, size, SOFT)


def run(args, work):
    lines, models = [], [observe(files, args, work) for files in args.files]
    solid = [m for m in models if m["tiles"]]
    looks = [[thumb(m["tiles"][i]) for i in ROUND] for m in solid]
    for m, mine in zip(solid[:-1], looks):
        m["turns"] = facing(mine, looks[-1])
        if m["turns"]:
            lines.append(f"{Path(m['files'][0]).name}: turned {90 * m['turns']} degrees to face the same way")
            m["tiles"] = sides(opened(m["files"][0]), args, work, m["turns"])
    judged = ""
    if solid:
        facts = [m["facts"] for m in solid]
        names, role = args.stats or stats.pick(facts), args.role or stats.guess(facts[-1])
        judged = stats.basis(args.target, role)
    for m, big, extra in zip(models, args.big, args.facts):
        m["big"] = portraits(m, big, args, work)
        m["cells"] = list(stats.cells(m["facts"], names, args.target, role)) if m["tiles"] else []
        if not m["tiles"]:
            m["cells"] = [stats.Cell("FILE SIZE", f"{Path(m['files'][0]).stat().st_size / 1e6:,.3g} MB", "a flat picture")]
        for fact in filter(None, extra.split(";")):
            what, _, number = fact.partition("=")
            m["cells"].append(stats.Cell(what.strip().upper(), number.strip(), ""))
        lines.append(f"{Path(m['files'][0]).name}: " + ", ".join(f"{c.title.lower()} {c.number}" + f" ({c.word})" * bool(c.word) for c in m["cells"]))
    compose(args, models, judged, work)
    return "\n".join([*lines, judged]).strip() + "\n"


if __name__ == "__main__":
    scratch = Path(sys.argv[-1])
    request = SimpleNamespace(**json.loads((scratch / "request.json").read_text(encoding="utf-8")))
    try:
        told = run(request, scratch)
    except Problem as problem:
        told = f"error: {problem}\n"
    (scratch / "report.txt").write_text(told, encoding="utf-8")
