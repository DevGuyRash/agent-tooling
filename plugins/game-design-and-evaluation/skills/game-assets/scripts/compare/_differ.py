"""Finds out where versions of one model look different, and shows it. Runs inside Blender.

It compares what somebody would see and not what's in the files: the same light, the same places to look from, and a difference only where an eye would notice one. A version may be
moved by a dot, and dots that a picture is noisy by don't count."""
from pathlib import Path
import tempfile

import bpy
from mathutils import Vector
import numpy as np

import facts
from facts.likeness import Cast
from facts.model import Model
import joined
from paper.paint import load
from photo import Shot, axes, landed
from photo.reading import Opened
from photo.taking import Set
import ties

NOTICED = 0.05  # how far apart two colours lie before somebody sees it at a glance, as looks.colour.apart() counts
ALIKE = 0.005  # how much less than the most counts as just as much, since a graphics card draws nothing twice to the last digit
NOISE = 0.022  # and how far apart they come out where nothing has changed


def places(files, moved, times, views, side=340, many=4, engine="auto"):
    """Where the later ones look different from the first.

    moved: for each file how far the middle of its floor lies from the first one's, in metres, once they're laid over each other. times: and how many times as large it is held against that. views: where to look from, as (degrees round,
    degrees up, (left, foot, right, top) in metres from the middle of the first one's floor). Gives back share, how much of what can be seen differs for each of the later ones, and
    spots, the places that differ most: from which view, where in it and how large, the same place as a point in metres, from which of the views that can be seen, how much of it is
    there in only one of two versions (edges), and how much differs there without any colours (bare) and with them (own)."""
    first, bare, share = None, None, []
    energy, outline, form = ([0.0] * len(views) for _ in range(3))
    halves = [[max(8, round(side / 2 * part / max(right - left, top - foot))) for part in (right - left, top - foot)] for _, _, (left, foot, right, top) in views]
    with tempfile.TemporaryDirectory(prefix="differ-") as scratch:
        for file, off, large in zip(files, moved, times):
            model = Opened(file)
            taken = Set(model, "good", engine)
            seen = [picture(taken, file, view, off, [2 * much for much in half], scratch, times=large) for view, half in zip(views, halves)]
            plain = [picture(taken, file, view, off, half, scratch, "bare", large) for view, half in zip(views, halves)]
            if first is None:
                first, bare = seen, plain
                continue
            apart = [difference(a, b) for a, b in zip(first, seen)]
            there = [np.maximum(a[..., 3], b[..., 3]) > 0.5 for a, b in zip(first, seen)]
            share.append(float(sum(((one > NOTICED) & some).sum() for one, some in zip(apart, there)) / max(1, sum(some.sum() for some in there))))
            for i, one in enumerate(apart):
                energy[i] = energy[i] + np.maximum(one - NOISE, 0)
                outline[i] = outline[i] + np.abs(first[i][..., 3] - seen[i][..., 3])
                form[i] = form[i] + np.repeat(np.repeat(np.maximum(difference(bare[i], plain[i]) - NOISE, 0), 2, 0), 2, 1)
        spots = strongest(energy, outline, form, views, Surface(model, moved[-1], times[-1]), many)
    return dict(share=share, spots=spots)


def picture(taken, file, view, off, dots, scratch, skin="own", times=1.0):
    """What's to be seen of a model from there, that many dots across and down, as rows of colours that are weighted by how much of each dot they cover. times: how many times as large as it is it's shown,
    which is the same as holding that much less in the picture."""
    around, up, frame = view
    (dx, dy), = landed([off], around, up)
    left, foot, right, top = frame
    path = Path(scratch, "seen.png")
    taken.take(Shot(file, around, up, tuple(value / times for value in (left - dx, foot - dy, right - dx, top - dy)), 0.0, skin, floor=""), dots, path)
    return load(path)


# --- how different two pictures are ------------------------------------------------------------------------------------------------------

LIGHT = np.array([[0.4122214708, 0.2119034982, 0.0883024619], [0.5363325363, 0.6806995451, 0.2817188376], [0.0514459929, 0.1073969566, 0.6299787005]], np.float32)
SEEN = np.array([[0.2104542553, 1.9779984951, 0.0259040371], [0.7936177850, -2.4285922050, 0.7827717662], [-0.0040720468, 0.4505937099, -0.8086757660]], np.float32)


def eyes(dots):
    """Colours the way an eye tells them apart, in Oklab, over a middling grey."""
    shown = np.clip(dots[..., :3] + (1 - dots[..., 3:]) * 0.5, 0, 1)
    light = np.where(shown <= 0.04045, shown / 12.92, ((shown + 0.055) / 1.055) ** 2.4)
    return (np.cbrt(np.maximum(light @ LIGHT, 0)) @ SEEN).astype(np.float32)


def difference(a, b):
    """How different each dot looks. A dot that's found right beside its place in the other picture hasn't changed, and one that's only in one of them has."""
    one, other = eyes(a), eyes(b)
    out = np.zeros(a.shape[:2], np.float32)
    for here, there in ((one, other), (other, one)):
        near = np.full(a.shape[:2], 9.0, np.float32)
        for down in (-1, 0, 1):
            for along in (-1, 0, 1):
                near = np.minimum(near, np.sqrt(((here - np.roll(there, (down, along), (0, 1))) ** 2).sum(2)))
        out = np.maximum(out, near)
    edges = np.abs(a[..., 3] - b[..., 3])
    for axis in (0, 1):  # an edge that's cut by a dot isn't another outline
        edges = np.minimum(edges, np.minimum(np.roll(edges, 1, axis), np.roll(edges, -1, axis)))
    return np.maximum(out, edges * 0.35)


# --- the places that differ most ---------------------------------------------------------------------------------------------------------


class Surface:
    """The model that's open, to ask what lies behind a dot."""

    def __init__(self, model, off, times=1.0):
        self.scale, self.foot, self.off = model.scale / times, Vector(model.foot) * times, Vector(off)  # as if it were so many times as large
        self.far = model.reach * times * 4
        self.graph = bpy.context.evaluated_depsgraph_get()

    def behind(self, view, across, high):
        """The point of the surface that's seen there, in metres from the middle of the first one's floor, or the middle of the model where there's nothing."""
        right, over, back = (Vector(axis) for axis in axes(*view[:2]))
        spot = right * across + over * high
        at = self.hit(spot + back * self.far, -back)
        return at if at is not None else spot

    def hit(self, start, way):
        """Where something first meets the surface. start: in metres from the middle of the first one's floor."""
        begin = (start - self.off + self.foot) * self.scale
        scene = bpy.context.scene
        for _ in range(12):
            found, at, _, _, ob, _ = scene.ray_cast(self.graph, begin, way, distance=self.far * 3 * self.scale)
            if not found:
                return None
            if not ob.name.startswith("look ") and not ob.hide_render:
                return at / self.scale - self.foot + self.off
            begin = at + way * self.far * 1e-5 * self.scale
        return None

    def seen(self, view, point, much):
        """Whether nothing stands before that point, seen from there. What's right at the edge of the model counts as seen, since that's where something sticks out."""
        back = Vector(axes(*view[:2])[2])
        at = self.hit(point + back * self.far, -back)
        return at is None or (at - point).dot(back) < much


def strongest(energy, outline, form, views, surface, many):
    """The places where the difference gathers, the strongest first and none of them twice, though it's seen from several sides."""
    out, blurred = [], []
    for one in energy:
        blurred.append(soft(one, max(3, max(one.shape) // 22)))
    begun = max(float(one.max()) for one in blurred)
    while len(out) < many:
        i = ties.highest([float(one.max()) for one in blurred], ALIKE)
        most = float(blurred[i].max())
        if most < 0.12 * begun or most < 0.004:
            break
        row, column = np.unravel_index(ties.highest(blurred[i], ALIKE), blurred[i].shape)
        rows, columns = blurred[i].shape
        left, foot, right, top = views[i][2]
        dot = (right - left) / columns  # metres
        reach = grown(energy[i], row, column, max(rows, columns))
        down, along = np.mgrid[0:rows, 0:columns]
        inside = np.hypot(down - row, along - column) <= reach
        weight = energy[i] * inside
        row, column = (float((weight * axis).sum() / max(weight.sum(), 1e-9)) for axis in (down, along))
        across, high = left + (column + 0.5) * dot, top - (row + 0.5) * dot
        point = surface.behind(views[i], across, high)
        bare, own = (float((one * inside).sum() / inside.sum()) for one in (form[i], energy[i]))
        seen = [k == i or bool(surface.seen(view, point, 0.5 * reach * dot)) for k, view in enumerate(views)]
        edges = max(gathered(outline[k], view, point, reach * dot) for k, view in enumerate(views) if seen[k])  # what stands before the thing here sticks out of it from another side
        out.append(dict(view=i, at=[across, high], reach=reach * dot, edges=edges, bare=bare, own=own, much=most, point=[float(value) for value in point], seen=seen))
        for k, view in enumerate(views):  # the same place seen from the other sides
            (x, y), = landed([tuple(point)], *view[:2]) if k != i else [(across, high)]
            left, foot, right, top = view[2]
            size = blurred[k].shape
            down, along = np.mgrid[0 : size[0], 0 : size[1]]
            dot_ = (right - left) / size[1]
            blurred[k][np.hypot(down - (top - y) / dot_, along - (x - left) / dot_) < 1.9 * reach * dot / dot_] = 0
            blurred[k][np.abs(down - (top - y) / dot_) < 1.2 * reach * dot / dot_] *= 0.25  # what goes all the way round a thing is worth one look, and the rest of the thing comes first
    return out


def gathered(dots, view, point, reach):
    """How much there is on average within so many metres of a point, in a picture taken from there."""
    (x, y), = landed([tuple(point)], *view[:2])
    left, foot, right, top = view[2]
    dot = (right - left) / dots.shape[1]
    down, along = np.mgrid[0 : dots.shape[0], 0 : dots.shape[1]]
    inside = np.hypot(down - (top - y) / dot, along - (x - left) / dot) <= reach / dot
    return float(dots[inside].mean()) if inside.any() else 0.0


def grown(energy, row, column, side):
    """How many dots a difference reaches from its middle: until most of what's near it is inside."""
    down, along = np.mgrid[0 : energy.shape[0], 0 : energy.shape[1]]
    far = np.hypot(down - row, along - column)
    whole = float(energy[far < 0.2 * side].sum())
    for share in (0.05, 0.065, 0.08, 0.10, 0.125, 0.15):
        if float(energy[far < share * side].sum()) > 0.62 * whole:
            return share * side * 1.25
    return 0.18 * side


def soft(dots, much):
    """Each dot as the mean of all within so many of it."""
    for axis in (0, 1):
        added = np.cumsum(np.pad(dots, [(much + 1, much) if k == axis else (0, 0) for k in (0, 1)]), axis)
        size = dots.shape[axis]
        dots = (np.take(added, np.arange(size) + 2 * much + 1, axis) - np.take(added, np.arange(size), axis)) / (2 * much + 1)
    return dots


# --- to see it ---------------------------------------------------------------------------------------------------------------------------


def lit(opened, path, dots, quality, engine, first, stamp, moved, times, around, up, frame, dim, glow):
    """The later model in grey, lit up where it looks different from the first one. stamp: a mark for the first one's file, so that this is drawn anew once that has changed.
    dim, glow: the colour of what's the same, and those of the rest, from what has hardly changed to what has changed most."""
    with tempfile.TemporaryDirectory(prefix="differ-") as scratch:
        view = around, up, frame
        after = picture(Set(opened, quality, engine), str(opened.path), view, moved, dots, scratch, times=times)
        before = picture(Set(Opened(first), quality, engine), first, view, (0, 0, 0), dots, scratch)
    apart = np.clip((soft(difference(before, after), max(1, max(dots) // 400)) - NOISE) / 0.16, 0, 1)
    cover = np.maximum(after[..., 3], np.where(apart > 0.25, before[..., 3], 0))  # what's gone shows where it was
    light = eyes(after)[..., :1]
    colour = lambda text: np.array([int(text[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    grey = colour(dim) * (0.45 + 0.75 * light)
    steps = [colour(one) for one in glow]
    along = (apart ** 0.7)[..., None] * (len(steps) - 1)
    hot = sum(np.clip(1 - np.abs(along - i), 0, 1) * step for i, step in enumerate(steps))
    much = np.clip(apart * 2.2, 0, 1)[..., None]
    out = np.clip(grey * (1 - much) + hot * (0.82 + 0.3 * light) * much, 0, 1)
    save(np.dstack([out, cover]), path)


def save(dots, path):
    tall, wide = dots.shape[:2]
    image = bpy.data.images.new("differ", wide, tall, alpha=True)
    image.colorspace_settings.name, image.alpha_mode = "sRGB", "STRAIGHT"
    image.pixels.foreach_set(dots[::-1].astype(np.float32).ravel())
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    bpy.data.images.remove(image)


# --- which way it faces ------------------------------------------------------------------------------------------------------------------

PLAIN = 0.07  # how much more alike a turned one has to be before anybody turns it. Things that look the same from all sides stay as they are


def held(files, names, imperial=False):
    """What these facts are for each of the later ones, held against the first. They're facts that take another model, and what Known has for each."""
    first, out = None, []
    for file in files:
        opened = Opened(file)
        model = Model(opened.path, imperial=imperial, subject=opened.subject, against=first)
        if first:
            out.append({name: dict(one._asdict(), each=None) for name, one in facts.known(model, names, joined.LONG).items()})  # nobody reads what it is for every part
        else:
            first = Cast(model)
    return out


def turned(files, views, side=96, engine="auto"):
    """How many degrees each has to be turned to show the side that the first one shows. views: for each the sides to try, as (degrees round, degrees up, a square around it), and the
    first of them is the one it has by itself."""
    first, out = None, []
    with tempfile.TemporaryDirectory(prefix="differ-") as scratch:
        for file, sides in zip(files, views):
            taken = Set(Opened(file), "draft", engine)
            seen = [smoothed(picture(taken, file, view, (0, 0, 0), (side, side), scratch)) for view in sides]
            first = seen[0] if first is None else first
            alike = [likeness(first, one) for one in seen]
            best = ties.highest(alike, ALIKE)
            out.append(round(sides[best][0] - sides[0][0]) if alike[best] > alike[0] + PLAIN else 0)
    return out


def smoothed(dots):
    """A picture without its detail, since two answers to one request agree on where things are and not on how they're made."""
    return np.dstack([soft(dots[..., i], 2) for i in range(4)])


def likeness(one, other):
    """How alike two pictures are, from 0 to 1: half of it is what they cover, and half the colours where both do."""
    both, either = np.minimum(one[..., 3], other[..., 3]), np.maximum(one[..., 3], other[..., 3])
    apart = np.sqrt(((eyes(one) - eyes(other)) ** 2).sum(2))
    return float(both.sum() / max(either.sum(), 1e-6) * 0.5 + 0.5 * (1 - (np.minimum(apart / 0.3, 1) * both).sum() / max(both.sum(), 1e-6)))
