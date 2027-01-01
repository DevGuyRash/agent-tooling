"""A page as a picture. Runs inside Blender, which brings numpy, reads every kind of picture and has a letter for nearly every script.

The page is painted a strip at a time and written as it goes, so its length is limited by the disk and nothing else.
"""
from functools import lru_cache
import math
from pathlib import Path
import struct
import zlib

import numpy as np

from looks import fall

from . import ink
from . import type as letters

STRIP = 384  # rows at a time


def woven(size=16):
    """Steps from just above -0.5 to just below 0.5, laid out so that near ones lie far apart. Noise would hide a band as well, and take five times the room in the file."""
    out = np.zeros((1, 1))
    while len(out) < size:
        out = np.block([[4 * out, 4 * out + 2], [4 * out + 3, 4 * out + 1]])
    return ((out + 0.5) / size**2 - 0.5).astype(np.float32)


WOVEN = woven()


def colour(text):
    return np.array([int(text[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


# --- pictures ----------------------------------------------------------------------------------------------------------------------------


def load(path):
    """A picture as rows from the top down, its colours already weighted by how much of each dot they cover. path: a file, or solid dots that somebody has at hand."""
    if isinstance(path, np.ndarray):
        return np.dstack([path[..., :3], np.ones(path.shape[:2])]).astype(np.float32)
    import bpy

    image = bpy.data.images.load(str(path))
    try:
        wide, tall = image.size
        if not wide or not tall:
            raise ValueError(f"{path}: Blender can't read this picture")
        dots = np.empty(wide * tall * 4, np.float32)
        image.pixels.foreach_get(dots)
        dots = dots.reshape(tall, wide, 4)[::-1]
        if image.is_float:  # held as light, and a page takes what a screen shows
            dots = np.clip(dots, 0, 1)
            dots[..., :3] = np.where(dots[..., :3] <= 0.0031308, 12.92 * dots[..., :3], 1.055 * np.maximum(dots[..., :3], 1e-9) ** (1 / 2.4) - 0.055)
        dots = dots.copy()
        dots[..., :3] *= dots[..., 3:]
        return dots
    finally:
        bpy.data.images.remove(image)


@lru_cache(maxsize=64)
def weights(many, wanted, start, stop):
    """Which of the old dots along one side go into each of the new ones and how much of each, for the stretch from start to stop of the old ones."""
    step = (stop - start) / wanted
    wide = max(step, 1.0)
    at = start + (np.arange(wanted) + 0.5) * step
    which = np.floor(at - 2 * wide).astype(np.int64)[:, None] + np.arange(math.ceil(4 * wide) + 1)
    far = np.abs(which + 0.5 - at[:, None]) / wide
    share = np.where(far < 1, 1.5 * far**3 - 2.5 * far**2 + 1, np.where(far < 2, -0.5 * far**3 + 2.5 * far**2 - 4 * far + 2, 0))  # Catmull and Rom's curve, sharp without a rim
    return np.clip(which, 0, many - 1), (share / share.sum(1, keepdims=True)).astype(np.float32)


def squeezed(dots, wanted, start, stop):
    """Rows of dots, as many as wanted."""
    which, share = weights(len(dots), wanted, start, stop)
    out = np.zeros((wanted, *dots.shape[1:]), np.float32)
    for i in range(which.shape[1]):
        out += dots[which[:, i]] * share[:, i, None, None]
    return out


def sized(dots, wide, tall, fill=True):
    """A picture at another size. fill: cut to the shape of its place, or else shown whole with nothing beside it."""
    have_tall, have_wide = dots.shape[:2]
    if (have_wide, have_tall) == (wide, tall):
        return dots
    scale = (max if fill else min)(wide / have_wide, tall / have_tall)
    if fill:
        across, down = wide / scale, tall / scale
        left, top = (have_wide - across) / 2, (have_tall - down) / 2
        rows = squeezed(dots, tall, top, top + down)
        return np.clip(squeezed(rows.swapaxes(0, 1), wide, left, left + across).swapaxes(0, 1), 0, 1)
    inner = sized(dots, max(1, round(have_wide * scale)), max(1, round(have_tall * scale)))
    out = np.zeros((tall, wide, 4), np.float32)
    top, left = (tall - inner.shape[0]) // 2, (wide - inner.shape[1]) // 2
    out[top : top + inner.shape[0], left : left + inner.shape[1]] = inner
    return out


def faded(wide, tall, soft):
    """How much of a picture is left toward its edges, where it fades away."""
    x, y = (np.abs((np.arange(n) + 0.5) / n * 2 - 1) for n in (wide, tall))
    side = lambda far: np.clip((1 - far) / soft, 0, 1)
    smooth = lambda much: much * much * (3 - 2 * much)
    return (smooth(side(y))[:, None] * smooth(side(x))[None, :]).astype(np.float32)


def ready(source, wide, tall, soft=0.0, corner=0.0, fade=1.0, fill=True):
    """A picture as it's laid on a page."""
    dots = sized(load(source), wide, tall, fill)
    keep = faded(wide, tall, soft) if soft else None
    if corner:
        rounded = ink.cover([ink.box(0, 0, wide, tall, corner)], wide, tall)
        keep = rounded if keep is None else keep * rounded
    if fade != 1:
        dots = dots * fade
    return dots if keep is None else dots * keep[..., None]


def pressed(want, quality=88):
    """The same as a small file for a browser, which lays it on the page itself."""
    import bpy

    if "most" in want:  # a picture inside a model: only smaller, and nothing else about it changed
        image = bpy.data.images.load(want["source"])
        wide, tall = image.size
        less = min(1.0, want["most"] / max(wide, tall))
        if less < 1:
            image.scale(max(1, round(wide * less)), max(1, round(tall * less)))
        image.file_format = "WEBP"
        image.save(filepath=want["out"], quality=quality)
        bpy.data.images.remove(image)
        return
    wide, tall = want["dots"]
    dots = ready(want["source"], wide, tall, want["soft"], want["corner"], want["fade"], want["fill"])
    solid = np.maximum(dots[..., 3:], 1e-4)
    dots = np.concatenate([np.clip(dots[..., :3] / solid, 0, 1), dots[..., 3:]], 2).astype(np.float32)
    image = bpy.data.images.new("pressed", wide, tall, alpha=True)
    image.colorspace_settings.name, image.alpha_mode = "sRGB", "STRAIGHT"
    image.pixels.foreach_set(dots[::-1].ravel())
    image.filepath_raw, image.file_format = want["out"], "WEBP"
    image.save(quality=quality)
    bpy.data.images.remove(image)


# --- one mark at a time ------------------------------------------------------------------------------------------------------------------


class Sheet:
    """The strip that is being painted, and where on the page it lies."""

    def __init__(self, wide, scale):
        self.wide, self.scale, self.top, self.dots = wide, scale, 0, None
        self.pictures = {}

    def begin(self, top, rows):
        self.top, self.dots = top, np.zeros((rows, self.wide, 3), np.float32)

    def inside(self, mark):
        """The dots of the strip that a mark may touch: first and last row, first and last column. A mark in a tile stays in it."""
        first, last, start, stop = self.top, self.top + len(self.dots), 0, self.wide
        if mark.within:
            x, y, wide, tall = (round(value * self.scale) for value in (mark.within[0], mark.within[1], mark.within[0] + mark.within[2], mark.within[1] + mark.within[3]))
            first, last, start, stop = max(first, y), min(last, tall), max(start, x), min(stop, wide)
        return first, last, start, stop

    def lay(self, mark, amount, tint, left, top):
        """Colour through a stencil, whose corner is at a dot of the page. tint: one colour, or one for each column."""
        rows, columns = amount.shape
        first, last, start, stop = self.inside(mark)
        first, last, start, stop = max(top, first), min(top + rows, last), max(left, start), min(left + columns, stop)
        if first >= last or start >= stop:
            return
        part = amount[first - top : last - top, start - left : stop - left, None]
        under = self.dots[first - self.top : last - self.top, start:stop]
        tint = tint[None, start - left : stop - left] if tint.ndim == 2 else tint
        under += (tint - under) * part

    def ground(self, mark):
        s = self.scale
        first, last, start, stop = self.inside(mark)
        first, last = max(round(mark.y * s), first), min(round((mark.y + mark.tall) * s), last)
        start, stop = max(round(mark.x * s), start), min(round((mark.x + mark.wide) * s), stop)
        if first >= last or start >= stop:
            return
        y = ((np.arange(first, last) + 0.5) / s - mark.y)[:, None]
        x = ((np.arange(start, stop) + 0.5) / s - mark.x)[None, :]
        stops, tints = zip(*((at, colour(one)) for at, one in mark.layers["sweep"]))
        tints = np.array(tints)
        down = np.clip(y[:, 0] / mark.tall, 0, 1)
        column = np.stack([np.interp(down, stops, tints[:, c]) for c in range(3)], 1).astype(np.float32)
        dots = np.broadcast_to(column[:, None, :], (last - first, stop - start, 3)).copy()
        for across, over, wide, tall, tint, strong in mark.layers["lights"]:
            far = np.hypot((x - across * mark.wide) / (wide * mark.wide), (y - over * mark.wide) / (tall * mark.wide))
            dots += (colour(tint) - dots) * (strong * fall(np.minimum(far, 1)))[..., None].astype(np.float32)
        if mark.layers["lights"] or len(set(one for _, one in mark.layers["sweep"])) > 1:
            # One step of 255 shows as a band on a smooth ground, so each dot is moved by less than a step.
            dots += WOVEN[np.arange(first, last)[:, None] % len(WOVEN), np.arange(start, stop)[None] % len(WOVEN), None] / 255
        self.dots[first - self.top : last - self.top, start:stop] = dots

    def shape(self, mark):
        s = self.scale
        if not hasattr(mark, "stamp"):
            form = mark.form
            if form is None:
                rings = [np.asarray(ring, np.float64) * s for ring in mark.rings]
            elif form[0] == "disc":
                rings = [ink.circle(form[1] * s, form[2] * s, form[3] * s / 2)]
            elif form[0] == "panel":
                rings = [ink.box(*(value * s for value in form[1:]))]
            else:
                _, points, thick, dash, closed = form
                rings = ink.stroke(np.asarray(points) * s, thick * s, closed, [part * s for part in dash] if dash else None)
            mark.stamp = ink.stamp(rings)
        amount, left, top = mark.stamp
        if amount is None:
            return
        tint = colour(mark.colour)
        if getattr(mark, "blend", None):
            _, x, _, wide, _, _ = mark.form
            along = ((np.arange(amount.shape[1]) + left + 0.5) / s - x) / wide
            stops, tints = zip(*((at, colour(one)) for at, one in mark.blend))
            tint = np.stack([np.interp(along, stops, np.array(tints)[:, c]) for c in range(3)], 1).astype(np.float32)
        self.lay(mark, amount * mark.fade, tint, left, top)

    def words(self, mark):
        size, tint = mark.size * self.scale, colour(mark.colour)
        for one in letters.line(mark.text, mark.face, mark.spread)[0]:
            if one.text.isspace():
                continue
            x, y = (mark.x + one.at * mark.size) * self.scale, round(mark.y * self.scale)
            if one.face:
                whole = math.floor(x)
                amount, left, top = ink.letter(one.face, one.shape, round(size, 2), int((x - whole) * 4))
                left += whole
            else:
                amount, left, top = foreign(one.text, round(size, 2), round(one.wide * size, 2))
                left += round(x)
            if amount is not None:
                self.lay(mark, amount if mark.fade == 1 else amount * mark.fade, tint, left, top + y)

    def picture(self, mark):
        s = self.scale
        left, top = round(mark.x * s), round(mark.y * s)
        wide, tall = max(1, round(mark.wide * s)), max(1, round(mark.tall * s))
        dots = self.pictures.get(id(mark))
        if dots is None:
            dots = ready(mark.source, wide, tall, mark.soft, mark.corner * s, mark.fade, mark.fill)
            if mark.cut:
                dots = dots * ink.cover([np.asarray(mark.cut, np.float64) * s - (left, top)], wide, tall)[..., None]
            self.pictures[id(mark)] = dots
        first, last, start, stop = self.inside(mark)
        first, last, start, stop = max(top, first), min(top + tall, last), max(left, start), min(left + wide, stop)
        if first < last and start < stop:
            part = dots[first - top : last - top, start - left : stop - left]
            under = self.dots[first - self.top : last - self.top, start:stop]
            under *= 1 - part[..., 3:]
            under += part[..., :3]
        if self.top + len(self.dots) >= top + tall:
            self.pictures.pop(id(mark), None)  # nothing below needs it any more


def reach(mark, scale):
    """The rows of the page a mark lies on, or a little more."""
    if mark.kind == "words":
        top, foot = mark.y - mark.size * 1.3, mark.y + mark.size * 0.6
    elif mark.kind in ("picture", "ground"):
        top, foot = mark.y, mark.y + mark.tall
    elif mark.form is None:
        down = [y for ring in mark.rings for _, y in ring]
        top, foot = min(down), max(down)
    elif mark.form[0] == "disc":
        top, foot = mark.form[2] - mark.form[3] / 2, mark.form[2] + mark.form[3] / 2
    elif mark.form[0] == "panel":
        top, foot = mark.form[2], mark.form[2] + mark.form[4]
    else:
        down, half = [y for _, y in mark.form[1]], mark.form[2]
        top, foot = min(down) - half, max(down) + half
    return math.floor(top * scale) - 2, math.ceil(foot * scale) + 2


@lru_cache(maxsize=2000)
def foreign(text, size, room):
    """A letter none of the page's faces has, as Blender's own fonts draw it."""
    import bpy

    data = bpy.data.curves.new("letter", "FONT")
    data.body, data.size, data.fill_mode, data.resolution_u = text, 1.0, "NONE", 8
    ob = bpy.data.objects.new("letter", data)
    bpy.context.scene.collection.objects.link(ob)
    try:
        bpy.context.view_layer.update()
        mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        points = np.array([v.co[:2] for v in mesh.vertices], np.float64).reshape(-1, 2)
        after = {a: b for a, b in (edge.vertices for edge in mesh.edges)}
        rings = []
        while after:
            first, at = next(iter(after.items()))
            ring = [first]
            del after[first]
            while at in after:
                ring.append(at)
                at = after.pop(at)
            rings.append(points[ring] * (size, -size))
    finally:
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(data)
    if not rings:
        return None, 0, 0
    every = np.concatenate(rings)
    wide = np.ptp(every[:, 0])
    narrow = min(1.0, room / wide) if wide and room else 1.0
    middle = max(0.0, (room - wide * narrow) / 2)
    return ink.stamp([(ring - (every[:, 0].min(), 0)) * (narrow, 1) + (middle, 0) for ring in rings])


# --- the whole page ----------------------------------------------------------------------------------------------------------------------


def filtered(rows, above):
    """Rows of a PNG, each written the way that packs it best."""
    raw = rows.astype(np.int16)
    up = np.concatenate([above[None].astype(np.int16), raw[:-1]])
    left = np.zeros_like(raw)
    left[:, 3:] = raw[:, :-3]
    corner = np.zeros_like(raw)
    corner[:, 3:] = up[:, :-3]
    guess = left + up - corner
    a, b, c = np.abs(guess - left), np.abs(guess - up), np.abs(guess - corner)
    near = np.where((a <= b) & (a <= c), left, np.where(b <= c, up, corner))
    ways = np.stack([raw, raw - left, raw - up, raw - (left + up) // 2, raw - near]).astype(np.uint8)
    cost = np.minimum(ways, 256 - ways.astype(np.int16)).sum(2, dtype=np.int64)
    best = cost.argmin(0)
    return np.concatenate([best[:, None].astype(np.uint8), ways[best, np.arange(len(rows))]], 1)


class Png:
    """A PNG that is written from the top down."""

    def __init__(self, path, wide, tall, notes=()):
        self.file, self.wide = open(path, "wb"), wide
        self.file.write(b"\x89PNG\r\n\x1a\n")
        self.chunk(b"IHDR", struct.pack(">IIBBBBB", wide, tall, 8, 2, 0, 0, 0))
        self.chunk(b"sRGB", b"\0")
        for name, text in notes:
            self.chunk(b"tEXt", name.encode("latin-1") + b"\0" + text.encode("latin-1", "replace"))
        self.pack, self.above = zlib.compressobj(6), np.zeros(wide * 3, np.uint8)

    def chunk(self, kind, data):
        self.file.write(struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data)))

    def rows(self, dots):
        dots = dots.reshape(len(dots), -1)
        # Try the five filters on a few rows at a time. Only the preceding row crosses a batch.
        batch = 16
        parts = (filtered(dots[i : i + batch], dots[i - 1] if i else self.above).tobytes() for i in range(0, len(dots), batch))
        data = self.pack.compress(b"".join(parts))
        self.above = dots[-1].copy()
        if data:
            self.chunk(b"IDAT", data)

    def close(self):
        self.chunk(b"IDAT", self.pack.flush())
        self.chunk(b"IEND", b"")
        self.file.close()


def strips(marks, wide, tall, scale, first=0, last=None, rows=None):
    """The page as rows of dots from 0 to 255, a strip at a time. first, last: only from that row to before that one. rows: how many there are in one strip."""
    each = rows or STRIP
    across, rows = round(wide * scale), round(tall * scale) if last is None else last
    sheet = Sheet(across, scale)
    order = sorted(marks, key=lambda mark: mark.z)  # marks at one height stay in the order they were left
    spans = [reach(mark, scale) for mark in order]
    for top in range(first, rows, each):
        many = min(each, rows - top)
        sheet.begin(top, many)
        for mark, (start, stop) in zip(order, spans):
            if start < top + many and stop > top:
                getattr(sheet, mark.kind)(mark)
        yield (np.clip(sheet.dots, 0, 1) * 255 + 0.5).astype(np.uint8)


def paint(marks, wide, tall, scale, path, cut=None, notes=()):
    """Paints a page into a PNG. cut: only from there to there down the page, in units."""
    first, last = (round(at * scale) for at in cut or (0, tall))
    page = Png(Path(path), round(wide * scale), last - first, notes)
    try:
        for strip in strips(marks, wide, tall, scale, first, last):
            page.rows(strip)
    finally:
        page.close()
    return page.wide, last - first
