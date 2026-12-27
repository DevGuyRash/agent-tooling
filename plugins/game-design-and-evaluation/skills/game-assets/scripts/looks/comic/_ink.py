"""Inks a model and prints it in colour, as a comic was. Runs inside Blender."""
import math
import re

import numpy as np

from looks.drawing import bench as b
from looks.drawing import dots as d
import ties

INK, PAPER, SHADE = "#17121c", "#fbf3dc", (0.50, 0.40, 0.62)  # what a colour is multiplied with where it lies in the shade
SUN = (-0.55, 0.62, 0.72)  # from the upper left and well in front, so that most of a model lies in the light
SCREEN = 5.6, 24  # how far apart the dots are that make a colour darker, in units of the page, and at which angle they stand


def printed(seen, unit, line=1.0, rim=None):
    """The colours of a model and how much of each dot it fills. unit: how many dots there are for each unit of the page. line: how thick the lines are. rim: the colour that what's
    behind it throws on its dark edges, so that something black isn't lost in its own shade."""
    on, deep = seen.on, float(np.ptp(seen.high[seen.on]))
    light, bounce = lit(seen, unit)
    paint = flats(seen, unit)
    if seen.glow is not None:  # what gives off light by itself is printed in the colour of that, and no shade falls on it
        hue, shines = d.shining(seen.glow, 0.5 * unit)
        paint, light = d.over(paint, hue, shines), np.maximum(light, shines)
    shade = paint * np.array(SHADE, np.float32)
    # What the sun doesn't quite reach is printed over with dots, what it doesn't reach at all is dark, and a fold that lies in the dark is black.
    colour = d.over(paint, shade, dotted(light, unit * SCREEN[0]))
    colour = d.over(colour, shade, 1 - d.smooth(light, 0.10, 0.135))
    black = d.smooth(0.10 - light, 0, 0.012) * (1 - d.smooth(d.softened(bounce, 1.0 * unit), 0.06, 0.075))
    black = black * d.smooth(d.softened(black, 5 * unit), 0.52, 0.60)  # only where there's a whole patch of it. Small things would drown
    colour = d.over(colour, d.tint(INK), black)
    shine = d.softened(gleam(seen), 0.8 * unit)
    small = d.smooth(shine - d.softened(shine, 9 * unit), 0.004, 0.012)  # a glint sits on something round. A flat side would be white from end to end
    colour = d.over(colour, np.ones(3, np.float32), 0.92 * d.smooth(shine, 0.972, 0.978) * small * d.smooth(light, 0.6, 0.7) * d.smooth(paint.max(-1), 0.25, 0.5))
    inner, outer = drawn(seen, unit, line, deep, light)
    if rim:
        colour = d.over(colour, d.tint(rim), rimmed(seen, unit, deep) * (1 - d.smooth(colour.max(-1), 0.30, 0.55)) * (1 - inner))
    colour = d.over(colour, d.tint(INK), np.maximum(inner * on, outer))
    return colour * d.tint(PAPER), np.maximum(on, outer)


def lit(seen, unit):
    """How much light there is, as a painter would simplify it, and how much comes back up from the ground on the far side."""
    sun = d.softened(d.spread(seen.light, seen.on, 3 * unit), 1.3 * unit)
    folds = d.softened(np.where(seen.on, seen.open, 1), 1.6 * unit)
    under = np.array((0.72, -0.42, 0.10), np.float32)
    under /= np.linalg.norm(under)
    return sun * (0.35 + 0.65 * folds), np.clip(seen.normal @ under - 0.52, 0, 1) * folds * 2.4


def flats(seen, unit):
    """What it's painted with, in fewer and stronger colours. What's dark all over is printed lighter, since the ink that goes on it has to show."""
    paint = np.stack([d.softened(d.spread(seen.paint[..., c], seen.on, 2 * unit), 0.5 * unit) for c in range(3)], -1)
    grey = (paint @ np.array((0.3, 0.59, 0.11), np.float32))[..., None]
    strong = np.clip(grey + (paint - grey) * 1.32, 0, 1)
    lighter = strong ** (0.86 - 0.9 * max(0.0, 0.36 - float(np.median(grey[seen.on]))))
    return np.clip(np.round(9 * lighter) / 9 * 0.35 + lighter * 0.65, 0, 1)


def screen(tall, wide, apart):
    """The slanted grid that dots stand on, so many dots of the picture apart, as how far across and down it each place lies."""
    y, x = np.arange(tall, dtype=np.float32)[:, None] + 0.5, np.arange(wide, dtype=np.float32)[None] + 0.5
    c, s = math.cos(math.radians(SCREEN[1])), math.sin(math.radians(SCREEN[1]))
    return (x * c + y * s) / apart, (y * c - x * s) / apart


def dotted(light, apart):
    """Dots, the larger the darker it is there."""
    across, down = screen(*light.shape, apart)
    far = np.hypot(across - np.round(across), down - np.round(down))
    dark = np.clip((0.66 - light) / 0.5, 0, 1)
    return np.clip((0.72 * np.sqrt(dark) - far) * apart + 0.5, 0, 1) * (dark > 0.015)


def rimmed(seen, unit, deep):
    """A band along every edge that turns away from the sun, where whatever lies behind it is far off."""
    down, across = round(1.6 * unit), round(4.4 * unit)
    behind = seen.high - d.shifted(seen.high, -down, -across, -9e9) > 0.05 * deep
    return d.softened((seen.on & (behind | ~d.shifted(seen.on, -down, -across, False)) & (seen.normal[..., 0] > 0.30)).astype(np.float32), 0.5 * unit)


def gleam(seen):
    """Where a shiny thing would throw the sun back at whoever looks."""
    half = np.array(SUN, np.float32) / np.linalg.norm(SUN) + np.array((0, 0, 1), np.float32)
    return np.where(seen.on, seen.normal @ (half / np.linalg.norm(half)), 0)


def drawn(seen, unit, line, deep, light):
    """The lines, as thick as a brush would make them: heaviest round the outside and on the side away from the light, and fine where a surface folds or its colour changes."""
    on, reach = seen.on, max(1, round(0.8 * unit))
    step, fold = d.creases(seen, reach)
    change = np.max([d.slope(d.softened(seen.paint[..., c], 0.5 * unit)) for c in range(3)], 0) * unit
    dark = d.softened(np.where(on, 1 - light, 0.4), 5 * unit)
    heavy = line * unit * (0.75 + 1.15 * dark)
    breaks, folds, edges = step > max(0.011 * deep, 2.5 * seen.each * reach), d.softened(fold, 0.5 * unit) > 0.55, change > 0.42
    inner = np.maximum(d.along(breaks, heavy * 0.62), np.maximum(d.along(folds & on, heavy * 0.26), d.along(edges & on & ~breaks, 0.34 * unit * line)))
    return inner, d.along(d.slope(on.astype(np.float32)) > 0, heavy * 1.28)


def inked(opened, path, dots, quality, engine, around, up, frame, units, far=0.0, clip="", at=0.0, line=1.0, rim=None):
    """A model by itself, cut out. units: how wide the picture is on the page, which settles how thick a line and how large a dot is."""
    opened.pose(clip, at)
    bench = b.Bench(opened, engine)
    bench.aim(around, up, frame, far)
    fine = bench.finer(dots, quality)
    d.save(path, *printed(bench.measured(fine, path, sun=SUN), fine[0] / units, line, rim), dots)


def shadow(opened, path, dots, quality, engine, around, up, frame, units, tint, far=0.0, clip="", at=0.0):
    """Nothing but its outline, filled with one colour: where it was a moment ago."""
    opened.pose(clip, at)
    bench = b.Bench(opened, engine)
    bench.aim(around, up, frame, far)
    on = bench.there(bench.finer(dots, quality), path)
    d.save(path, np.broadcast_to(d.tint(tint), (*on.shape, 3)), on, dots)


def wired(opened, path, dots, quality, engine, around, up, frame, units, far=0.0, line=1.0, body="#2456c8", thread="#8fe6ff"):
    """The triangles it's built from, as bright threads on one dark colour, with the same outline in ink."""
    bench = b.Bench(opened, engine)
    bench.aim(around, up, frame, far)
    fine = bench.finer(dots, quality)
    unit = fine[0] / units
    seen = bench.measured(fine, path, sun=SUN, relief=False, paint=False)

    def threads(nodes, link):
        wires = nodes.new("ShaderNodeWireframe")
        wires.use_pixel_size = True
        wires.inputs["Size"].default_value = max(1.0, 0.95 * unit)
        return b.glowing(nodes, link, wires.outputs[0])

    bench.scene.view_layers[0].material_override = b.material("threads", threads)
    lines = np.clip(bench.exposed(fine, path, 8, (), (".Combined.G",))["Combined.G"].astype(np.float32), 0, 1)
    light, _ = lit(seen, unit)
    base = d.tint(body)
    seen.paint, seen.glow = np.broadcast_to(base, (*seen.on.shape, 3)), None
    colour = d.over(d.over(0.62 * seen.paint, base, d.smooth(light, 0.18, 0.2)), d.tint(thread), 0.92 * lines)
    inner, outer = drawn(seen, unit, line, float(np.ptp(seen.high[seen.on])), light)
    d.save(path, d.over(colour, d.tint(INK), np.maximum(0.75 * inner * seen.on, outer)), np.maximum(seen.on, outer), dots)


def fading(opened, path, dots, quality, engine, tint, spot, reach, units, between):
    """Dots of one colour that grow from nothing to nearly touching, on nothing. spot: where the middle lies, as shares of the picture. reach: how far it is from the smallest to the
    largest, in shares of its width. between: how far apart they are, in units of the page."""
    wide, tall = dots
    apart = between * dots[0] / units
    across, down = screen(tall, wide, apart)
    row, column = np.round(across), np.round(down)
    c, s = math.cos(math.radians(SCREEN[1])), math.sin(math.radians(SCREEN[1]))
    far = np.hypot(across - row, down - column)
    middle_x, middle_y = (row * c - column * s) * apart, (row * s + column * c) * apart  # each dot is as large all over as it is where its middle lies
    away = np.hypot(middle_x - spot[0] * wide, middle_y - spot[1] * tall) / wide
    share = np.clip((away - reach[0]) / (reach[1] - reach[0]), 0, 1)
    size = 0.78 * np.sqrt(share)
    cover = np.clip((size - far) * apart + 0.5, 0, 1) * (size > 0.04)
    d.save(path, np.broadcast_to(d.tint(tint), (tall, wide, 3)), cover.astype(np.float32))


def face(opened):
    """The corners of the box that holds what somebody would look at first, in metres from the middle of its floor: whatever hangs on a bone or belongs to a part that's called a face or
    a head, or else what stands out most toward the front of its upper half."""
    low, high = (corner - opened.foot for corner in (opened.subject.low, opened.subject.high))
    for word in (re.compile(rf"(?<![a-z]){word}(?![a-z])", re.IGNORECASE) for word in ("face", "head", "mask", "skull")):  # and not a part that's called a surface
        found = [some for some in (*_on_bones(opened, word), *_in_parts(opened, word)) if len(some)]
        if found:
            some = ties.best(found, lambda some: np.ptp(some, axis=0).prod()) - opened.foot
            return [some.min(0).tolist(), some.max(0).tolist()]
    points = opened.points()
    upper = points[points[:, 2] > 0.55 * points[:, 2].max()]
    at, half = upper[upper[:, 1] <= np.percentile(upper[:, 1], 6)].mean(0), 0.21 * float((high - low).max())
    return [(at - half).tolist(), (at + half).tolist()]


def weave(opened):
    """How long the edges of its triangles are for the most part, in metres."""
    longs = [np.linalg.norm(part.points[part.corners] - part.points[np.roll(part.corners, 1, 1)], axis=2).ravel() for part in opened.subject.parts if len(part.corners)]
    return float(np.median(np.concatenate(longs))) if longs else 0.0


def apart(name):
    """A name with its words apart: 'HeadTop_End' is a head, too."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def _on_bones(opened, word):
    """The points that a bone of that name holds for the most part, for each such bone and each thing that hangs on it."""
    import bpy

    for rig in opened.clips.rigs:
        for name in [bone.name for bone in rig.data.bones if word.search(apart(bone.name))]:
            for ob in bpy.context.scene.objects:
                if ob.type != "MESH":
                    continue
                if ob.parent is rig and ob.parent_type == "BONE" and ob.parent_bone == name:
                    held = range(len(ob.data.vertices))
                elif name in ob.vertex_groups and any(m.type == "ARMATURE" and m.object is rig for m in ob.modifiers):
                    which = ob.vertex_groups[name].index
                    held = [v.index for v in ob.data.vertices if any(g.group == which and g.weight > 0.5 for g in v.groups)]
                else:
                    continue
                at = np.array([ob.matrix_world @ ob.data.vertices[i].co for i in held], np.float64).reshape(-1, 3)
                yield at / opened.scale


def _in_parts(opened, word):
    for part in opened.subject.parts:
        if word.search(apart(part.name)):
            yield part.points[np.unique(part.corners)]
