"""Read, write and line up pictures. Rows run from the top and colours stay sRGB."""

import math
from pathlib import Path

import bpy
import numpy as np

from measure import Problem


def load(path):
    """The colours as they were saved, and how solid each pixel is."""
    try:
        img = bpy.data.images.load(str(path))
    except RuntimeError:
        raise Problem(f"can't read {Path(path).name} as a picture, try a PNG or JPEG") from None
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    if not w or not h:
        raise Problem(f"can't read {Path(path).name} as a picture, try a PNG or JPEG")
    pixels = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(pixels)
    bpy.data.images.remove(img)
    return pixels.reshape(h, w, 4)[::-1]


def artwork(path):
    """A drawing the way a picture viewer shows it. What's see-through lies on white."""
    pixels = load(path)
    solid = pixels[..., 3:]
    return pixels[..., :3] * solid + 1 - solid


def save(rgb, path):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("Paint", width=w, height=h, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :3] = rgb[::-1]
    img.pixels.foreach_set(rgba.ravel())
    img.file_format = "PNG"
    img.filepath_raw = str(path)
    img.save()


def to_linear(rgb):
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def to_srgb(rgb):
    rgb = np.maximum(rgb, 0)
    return np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)


def sample(image, xy, sampler=None):
    h, w = image.shape[:2]
    if sampler is not None and sampler.get("magFilter") == 9728:
        xy = np.floor(xy + 0.5)
    ij = np.floor(xy).astype(int)
    u, v = np.moveaxis((xy - ij).astype(np.float32), -1, 0)[..., None]

    def address(i, size, key):
        mode = sampler.get(key, 10497) if sampler is not None else 33071
        if mode == 10497:
            return i % size
        if mode == 33648:
            a = i % (2 * size)
            return np.minimum(a, 2 * size - 1 - a)
        return i.clip(0, size - 1)

    x, x1 = address(np.stack([ij[..., 0], ij[..., 0] + 1]), w, "wrapS")
    y, y1 = address(np.stack([ij[..., 1], ij[..., 1] + 1]), h, "wrapT")
    return (image[y, x] * (1 - u) + image[y, x1] * u) * (1 - v) + (image[y1, x] * (1 - u) + image[y1, x1] * u) * v


def pad(rgb, valid, steps=5, cuts=None):
    """Carry colours over the edge they stop at, never onto a pixel that has its own.

    `cuts` marks, per axis, where a pixel and the next one belong to different things.
    """
    for _ in range(steps):
        previous = valid.copy()
        for axis in (0, 1):
            for step in (-1, 1):
                mask = np.roll(previous, step, axis)
                np.swapaxes(mask, 0, axis)[0 if step == 1 else -1] = False
                if cuts is not None:
                    mask &= ~(np.roll(cuts[axis], 1, axis) if step == 1 else cuts[axis])
                y, x = np.nonzero(~valid & mask)
                rgb[y, x] = rgb[y - step * (1 - axis), x - step * axis]
                valid[y, x] = True


def spread(mask, steps, within=True):
    """Grow a mask one pixel at a time, staying inside another."""
    for _ in range(steps):
        grown = mask.copy()
        grown[1:] |= mask[:-1]
        grown[:-1] |= mask[1:]
        grown[:, 1:] |= mask[:, :-1]
        grown[:, :-1] |= mask[:, 1:]
        grown &= within
        if np.array_equal(grown, mask):
            break
        mask = grown
    return mask


def soften(values, within, steps):
    """Even out values one pixel at a time without crossing a gap, then let go of specks and close pinholes."""
    values = np.where(within, values, 0).astype(np.float32)
    count = np.ones(within.shape, np.float32)
    for axis in (0, 1):
        for step in (-1, 1):
            count += np.roll(within, step, axis)
    for _ in range(steps):
        total = values.copy()
        for axis in (0, 1):
            for step in (-1, 1):
                total += np.roll(values, step, axis)
        values = np.where(within, total / count, 0)
    return ((values - 0.25) / 0.5).clip(0, 1)


def blur(image, reach):
    """Average over a square that stops at the borders."""
    for axis in (0, 1):
        n = image.shape[axis]
        total = np.insert(np.cumsum(image, axis, dtype=float), 0, 0, axis)
        low, high = np.clip(np.arange(n) + np.array([[-reach], [reach + 1]]), 0, n)
        shape = [n if a == axis else 1 for a in range(image.ndim)]
        image = (total.take(high, axis) - total.take(low, axis)) / (high - low).reshape(shape)
    return image


def grid(size):
    return np.stack(np.meshgrid(np.arange(size), np.arange(size)), 2)


def resize(image, size):
    ratio = len(image) / size
    if ratio > 1:
        image = blur(image, int(ratio / 2))
    return sample(image, (grid(size) + 0.5) * ratio - 0.5)


def follow(target, art, flow, weight=1):
    """Better shifts for laying one small picture over another, where the weight says they should agree.

    The wide windows keep the shifts smooth, so they follow whole shapes and never bend painted detail.
    """
    at = grid(len(target))
    for _ in range(12):
        moved = sample(art, at + flow)
        dy, dx = np.gradient((target + moved) / 2, axis=(0, 1))
        gap = target - moved
        xx, yy, xy, xt, yt = (
            blur(blur((p * q).sum(2, keepdims=True) * weight, 10), 10)
            for p, q in ((dx, dx), (dy, dy), (dx, dy), (dx, gap), (dy, gap))
        )
        xx, yy = xx + 0.002, yy + 0.002
        step = np.dstack([yy * xt - xy * yt, xx * yt - xy * xt]) / (xx * yy - xy * xy)
        flow = blur(flow + step.clip(-1, 1), 5)
    return flow


def averages(rgb, part):
    """The colour each pixel's part has on average in this painting, and 0 where there's no part."""
    ids = part.ravel() + 1
    count = np.maximum(np.bincount(ids), 1)
    mean = np.column_stack([np.bincount(ids, rgb[..., i].ravel()) / count for i in range(3)])
    mean[0] = 0
    return mean[part + 1]


def borders(rgb, part):
    """Where two parts of different colours meet."""
    edge = np.zeros(part.shape, bool)
    for axis in (0, 1):
        after = np.roll(part, -1, axis)
        differ = np.abs(np.roll(rgb, -1, axis) - rgb).max(2) > 0.08
        edge |= differ & (part >= 0) & (after >= 0) & (after != part)
    return edge


def drift(solid, painted, part, art):
    """Where everything on the model went in its painting, as shifts on a 320 pixel grid.

    Tiny copies place the whole subject by its outline. Then the parts inside find their places by their
    colours. A belt may have been painted lighter or darker, so each part is compared with its own average
    colour in this painting.
    """
    flow = np.zeros((40, 40, 2))
    small = resize(np.dstack([solid, painted, art]).astype(np.float32), 320)
    for size in (40, 80, 160, 320):
        flow = resize(flow, size) * (size / len(flow))
        if size < 320:
            outline, mask = np.split(resize(small[..., :2], size), 2, 2)
            flow = follow(outline, mask, flow)
    x, y = ((grid(size) + 0.5) * len(part) / size).astype(int).transpose(2, 0, 1)
    part, art = part[y, x], small[..., 2:]
    for _ in range(2):
        target = averages(sample(art, grid(size) + flow), part)
        edge = borders(target, part)
        if edge.any():
            flow = follow(target, art, flow, spread(edge, size // 50, part >= 0)[..., None])
    return flow


def fit(part, art):
    """Put a redrawn painting back where the model shows. Returns its colours, where they hold, and what it took.

    An image tool draws the whole picture again, so everything drifts by a few percent.
    """
    solid = part >= 0
    size, empty = len(art), ~solid
    deep = ~spread(solid, size // 30)
    if not deep.any():
        return art, np.ones_like(empty), "used where it is, with no background around the model to line it up by"
    # A colour counts as background only where it runs on from a place without the model.
    like = np.abs(art - np.median(art[deep], 0)).max(2) < 0.07
    blank = spread(empty & like, size // 12, like)
    flow = drift(solid, ~blank, part, art)
    flow = resize(flow, size) * (size / len(flow))
    moved = sample(np.dstack([art, ~spread(blank, 2)]), grid(size) + flow).astype(np.float32)
    rgb, subject = moved[..., :3], moved[..., 3] > 0.99
    same = (subject & solid).sum() / (subject | solid).sum()
    far = np.linalg.norm(flow, axis=2)[solid].max() / size
    if far > 0.1 or same < 0.7:
        raise Problem("the model isn't where its guide has it. Paint it again in place, on the same plain background")
    pad(rgb, subject, size // 40)
    return rgb, subject, f"moved by up to {far:.1%} of the width, outline now {same:.0%} the same"


def bleed(rgb, solid, reach):
    """Where the scenery shows inside the model's outline, because the model is a little too big there."""
    inner = solid & ~spread(~solid, reach)
    outside, inside = (
        blur(rgb * mask[..., None], reach) / np.maximum(blur(mask[..., None].astype(float), reach), 1e-3)
        for mask in (~solid, inner)
    )
    near = solid & ~inner
    gaps = [np.abs(rgb - other).max(2) for other in (outside, inside)]
    return near & (gaps[0] < gaps[1] / 2)


def strays(rgb, part, reach):
    """Paint that still lies across a border, because it looks like the part on the other side."""
    own = averages(rgb, part)
    far, stray = np.abs(rgb - own).max(2), np.zeros(part.shape, bool)
    for axis in (0, 1):
        for step in (-reach, reach):
            other, colour = np.roll(part, step, axis), np.roll(own, step, axis)
            differ = (part >= 0) & (other >= 0) & (other != part) & (np.abs(colour - own).max(2) > 0.15)
            stray |= differ & (np.abs(rgb - colour).max(2) < far / 2)
    return stray


def rim(rgb):
    """The pixels along the edge of a picture."""
    return np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])


def paper(rgb, gaps=False, near=0.07):
    """The plain background that runs in from the edge of a picture, if it has one, to within `near` of one colour.

    In the `gaps`, such as between two legs, it counts even when nothing leads in from the edge.
    """
    like = np.abs(rgb - np.median(rim(rgb), 0)).max(2) < near
    if rim(like).mean() < 0.6:
        return np.zeros_like(like)
    step = max(1, max(like.shape) // 300)
    small = like[::step, ::step]
    start = np.zeros_like(small)
    start[[0, -1]], start[:, [0, -1]] = True, True
    found = spread(spread(start & small, 600, small), 1)
    return like & (found.repeat(step, 0).repeat(step, 1)[: like.shape[0], : like.shape[1]] | gaps)


def box(mask, margin=0.0):
    """The part of a picture with anything in it, as left, top, right and bottom, and all of it when that's nothing."""
    h, w = mask.shape
    sides = []
    for axis, size in ((0, w), (1, h)):
        # A few stray pixels are noise.
        used = np.flatnonzero(mask.mean(axis) > 0.004)
        extra = round(margin * max(h, w))
        sides.append((max(0, used[0] - extra), min(size, used[-1] + 1 + extra)) if len(used) else (0, size))
    (left, right), (top, bottom) = sides
    return left, top, right, bottom


def apart(rgb, near=0.07):
    """The figures that stand apart on a plain background, row by row and from left to right: where each is, its part of the picture and what it covers there."""
    ink = ~paper(rgb, near=near)
    high, wide = ink.shape
    if ink.all():
        return []
    full = ink.mean(1)
    for y in np.flatnonzero(full > 0.6):  # a line drawn under them all ties them together
        over, under = max(y - high // 60, 0), min(y + high // 60, high - 1)
        if max(full[over], full[under]) < full[y] / 1.5:
            ink[y] = ink[over] & ink[under]
    step = max(1, max(high, wide) // 320)
    left = {tuple(at) for at in np.argwhere(blur(ink[..., None].astype(float), step)[::step, ::step, 0] > 0.6).tolist()}
    found = []
    while left:
        figure, edge = [], [left.pop()]
        while edge:
            y, x = edge.pop()
            figure.append((y, x))
            near = {(y + a, x + b) for a in (-1, 0, 1) for b in (-1, 0, 1)} & left
            left -= near
            edge += near
        found.append(np.array(figure))
    tall, large = (max(map(size, found), default=0) for size in (lambda figure: np.ptp(figure[:, 0]), len))
    found = [figure for figure in found if np.ptp(figure[:, 0]) > tall / 5 or len(figure) > large / 25]  # the rest are crumbs
    figures = []
    for figure in sorted(found, key=lambda figure: figure[:, 0].min() + figure[:, 0].max()):
        own = np.zeros((high // step + 1, wide // step + 1), bool)
        own[tuple(figure.T)] = True
        own = spread(own, 2).repeat(step, 0).repeat(step, 1)[:high, :wide] & ink
        x, y, x1, y1 = box(own)
        part = np.where((ink & ~own)[y:y1, x:x1, None], np.median(rim(rgb), 0), rgb[y:y1, x:x1])  # somebody else's feet
        if figures and y + y1 < 2 * figures[-1][0][0][3]:
            figures[-1].append(((x, y, x1, y1), part, own[y:y1, x:x1]))
        else:
            figures.append([((x, y, x1, y1), part, own[y:y1, x:x1])])
    return [figure for row in figures for figure in sorted(row, key=lambda figure: figure[0][0])]


def largest(rgb):
    """The biggest figure in colour on a sheet that shows three or more apart on a plain background, and any other picture as it is."""
    figures = apart(rgb)
    if len(figures) < 3:
        return rgb
    colour = [np.ptp(part, 2)[ink].mean() for _, part, ink in figures]
    x, y, x1, y1 = max((ink.sum() * (shade > max(colour) / 3), place) for (place, _, ink), shade in zip(figures, colour))[1]
    room = max(x1 - x, y1 - y) // 25 + 1
    return rgb[max(y - room, 0) : y1 + room, max(x - room, 0) : x1 + room]


def sides(rgb):
    """The figures on a sheet, and which three of them are its front, side and back, or None."""
    for near in 0.07, 0.035:  # grey clay on a grey ground stands out less
        figures = apart(rgb, near)
        if three := _three([figure[0] for figure in figures]):
            break
    return figures, three


def _three(boxes):
    """Which of these are the first three equally tall ones in one row, else in one column, or None."""
    for across in True, False:
        for x, y, x1, y1 in boxes:
            def in_line(box):
                if across:
                    return max(abs(box[1] - y), abs(box[3] - y1)) < (y1 - y) * 0.08
                return abs(box[3] - box[1] - y1 + y) < (y1 - y) * 0.12 and abs(box[0] + box[2] - x - x1) < (x1 - x) * 0.4

            line = [i for i, box in enumerate(boxes) if in_line(box)]
            if len(line) > 2:
                return line[:3]
    return None


DIGITS = (0x7B6F, 0x2492, 0x73E7, 0x73CF, 0x5BC9, 0x79CF, 0x79EF, 0x7249, 0x7BEF, 0x7BCF)  # 3 by 5 pixels each


def number(tile, x, y, value, colour=(1, 0.9, 0)):
    """Write a number with its top left corner there, on black."""
    for i, digit in enumerate(str(value)):
        glyph = np.array([int(b) for b in f"{DIGITS[int(digit)]:015b}"]).reshape(5, 3).repeat(3, 0).repeat(3, 1)
        box = tile[y : y + 19, x + 11 * i : x + 11 * i + 13]
        box[:] = 0
        part = box[2:17, 2:11]
        part[glyph[: part.shape[0], : part.shape[1]] > 0] = colour


def shifted(field, right, down):
    """What lies so many dots further right and down from every dot, and nan past the edge."""
    out, (high, wide) = np.full_like(field, np.nan), field.shape
    out[max(0, -down) : high - max(0, down), max(0, -right) : wide - max(0, right)] = field[max(0, down) : high - max(0, -down), max(0, right) : wide - max(0, -right)]
    return out


def tinted(much, light):
    """Grey as bright as light says, or red where much is more than 0 and blue where it's less, which at 1 and -1 have no grey left in them."""
    even, much = np.array([0.72, 0.72, 0.7]), much[..., None]
    return (even + (np.where(much > 0, (0.85, 0.2, 0.05), (0.08, 0.2, 0.75)) - even) * np.abs(much)) * light[..., None]


def relief(deep, solid, dot):
    """Red where a surface stands out from what's around it, blue where it lies back, grey where it runs on evenly, however it's tilted. deep: how far away each dot of it is.
    dot: how wide a dot is there, in the same measure. Every two places on opposite sides of a dot say how far it lies from the line between them. Where the surface breaks off on the
    way there, something else begins and doesn't count, so this holds for one smooth form as for many parts."""
    deep = np.where(solid, deep, np.nan)
    around = max(6.0, 0.06 * max(deep.shape))
    out, count = np.zeros(deep.shape), np.zeros(deep.shape)
    with np.errstate(invalid="ignore"):
        for turn in np.arange(12) * math.pi / 12:
            one = other = deep
            whole, before = np.ones(deep.shape), 0.0
            for far in np.linspace(0.25, 1, 4) * around:
                right, down = round(far * math.cos(turn)), round(far * math.sin(turn))
                last, (one, other) = (one, other), (shifted(deep, right, down), shifted(deep, -right, -down))
                for new, old in zip((one, other), last):
                    whole = whole * np.nan_to_num(np.clip(2 - np.abs(new - old) / ((far - before) * dot) / 1.5, 0, 1))
                out, count, before = out + np.nan_to_num((one + other) / 2 - deep) * whole, count + whole, far
        slope = np.gradient(np.where(solid, deep, 0))
    facing = 1 / np.sqrt(1 + (slope[0] / dot) ** 2 + (slope[1] / dot) ** 2)
    much = np.clip(np.where(count > 4, out / np.maximum(count, 1), 0) * facing / (around * dot) / 0.15, -1, 1)
    return np.where(solid[..., None], tinted(much, 0.35 + 0.65 * facing), 0.13).astype(np.float32)


LEAST = 0.1  # what share of the farthest stays grey


def stepped(share):
    """How strongly tinted() colours what went so much of the farthest: not at all at first, and then at once so much that nobody misses it."""
    return np.sign(share) * np.where(np.abs(share) < LEAST, 0, np.interp(np.abs(share), (LEAST, 1), (0.3, 1)))


def scale(inward, outward, wide, high=22):
    """A caption that says how far something went where tinted(stepped()) shows it blue and red, with all colours in between."""
    from paper.type import width

    first, last = (math.ceil(width(words, "text", high * 0.66)) + 12 for words in (inward, outward))
    strip = np.concatenate([caption(inward, first, high), caption("", max(wide - first - last, 0), high), caption(outward, last, high)], 1)
    share = np.linspace(-1, 1, max(wide - first - last, 0))
    strip[high // 6 : high - high // 6, first : first + len(share), :3] = tinted(stepped(share), np.ones(len(share)))
    return strip[:, :wide]


def went(was, now, dot, most):
    """How far a surface stands farther out than it did, or less than 0 where it lies farther in, for every dot of two views from the same place, and nan where neither of them shows any. was and now: how
    far away each dot of it is, and inf where there's nothing. dot: how wide a dot is there. most: the farthest that anything has moved.
    What counts is the surface in front, and how far it is from the other one. That isn't always straight behind it: where a part has moved aside, something else shows there. So the nearest place of the
    other one round about has a say as well."""
    out, reach = np.where(np.isfinite(was) | np.isfinite(now), 0.0, np.nan), 12
    step = math.ceil(min(most / dot, max(was.shape)) / reach)  # nothing is known of what lies past the edge of the picture
    edge, wide = reach * step, was.shape[1] + 2 * reach * step
    with np.errstate(invalid="ignore", divide="ignore"):
        for front, other, way in ((now, was, 1), (was, now, -1)):
            tilt = [np.nan_to_num(np.fmin(*(np.abs(front - shifted(front, right * to, down * to)) for to in (1, -1))) / dot, nan=0, posinf=0) for right, down in ((1, 0), (0, 1))]
            here = np.flatnonzero(front < other)
            far = ((other - front) / np.sqrt(1 + tilt[0] ** 2 + tilt[1] ** 2)).flat[here]
            unsure = np.flatnonzero(far > 3 * step * dot)
            place, deep, nearest = here[unsure], front.flat[here[unsure]], np.full(len(unsure), np.inf)
            round_, at = np.pad(other, edge, constant_values=np.inf).ravel(), (place // was.shape[1] + edge) * wide + place % was.shape[1] + edge
            for down, right in np.ndindex(2 * reach + 1, 2 * reach + 1):
                aside = math.hypot(down - reach, right - reach)
                if aside <= reach + 0.5:
                    nearest = np.fmin(nearest, (aside * step * dot) ** 2 + (round_[at + ((down - reach) * wide + right - reach) * step] - deep) ** 2)
            nearest = np.sqrt(nearest)
            far[unsure] = np.where(nearest > 1.5 * step * dot, np.minimum(far[unsure], nearest), 0)  # an outline is never known closer than that
            out.flat[here] = way * np.minimum(far, most)
    return out


def creases(deep, solid, dot):
    """Where a surface folds, or one part of it stands in front of another. deep and dot: as for relief()."""
    deep, step = np.where(solid, deep, np.nan), 2
    out, (up, across) = np.zeros(solid.shape, bool), np.gradient(np.where(solid, deep, 0))
    with np.errstate(invalid="ignore"):
        facing = (1 + (up / dot) ** 2 + (across / dot) ** 2) ** -1.5
        for right, down in (step, 0), (0, step), (step, step), (step, -step):
            bent = np.abs(shifted(deep, right, down) + shifted(deep, -right, -down) - 2 * deep) / (math.hypot(right, down) * dot)  # how much steeper it is on one side than on the other
            out |= (bent > 8) | (bent * facing > 0.35)
    return out


def caption(words, wide, high=22):
    """A dark strip with a line of words on it, to stand above a picture."""
    from paper import ink
    from paper.type import line

    strip, size = np.full((high, wide, 4), (0.05, 0.05, 0.05, 1), np.float32), high * 0.66
    for one in line(words, "text")[0]:
        dots, left, top = ink.letter(one.face, one.shape, size, 0) if one.face else (None, 0, 0)
        if dots is None:
            continue
        x, y = 5 + round(one.at * size) + left, max(0, round(high * 0.74) + top)
        there = strip[y : y + len(dots), max(0, x) : x + dots.shape[1], :3]
        there += 0.85 * dots[: there.shape[0], : there.shape[1], None]
    return strip


def banner(words, wide):
    """A strip as wide as a whole sheet with what to do next on it, large enough to be read when somebody shrinks the sheet before they open it. Whoever passes on only half of an answer still opens the picture."""
    from paper.type import lines

    high = max(22, wide // 42)
    return np.concatenate([caption(line, wide, high) for line in lines(words, "text", high * 0.66, wide - 10)])


def chart(pictures, wide=1000):
    """Pictures side by side, two to a row, with numbered marks on them.

    Each is (rgb, marks), each mark (x, y, x it should have, y it should have, number).
    """
    tiles = []
    for rgb, marks in pictures:
        # Only as much of the picture as the marks need, so small things stay readable.
        spots = np.array([m[:2] for m in marks], float)
        room = 0.12 * max(np.ptp(spots, 0).max(), 50)
        (left, top), (right, low) = (spots.min(0) - room).clip(0), np.minimum(spots.max(0) + room, rgb.shape[1::-1])
        left, top, right, low = int(left), int(top), math.ceil(right), math.ceil(low)
        rgb = rgb[top:low, left:right]
        marks = [(x - left, y - top, u - left, v - top, label) for x, y, u, v, label in marks]
        size = wide / rgb.shape[1]
        high = round(rgb.shape[0] * size)
        at = np.stack(np.meshgrid(np.arange(wide), np.arange(high)), 2)
        tile = sample(blur(rgb, int(0.5 / size)) if size < 1 else rgb, (at + 0.5) / size - 0.5)
        for x, y, true_x, true_y, label in marks:
            x, y, true_x, true_y = ((v + 0.5) * size for v in (x, y, true_x, true_y))
            away = at - [x, y]
            gap = np.hypot(*away.transpose(2, 0, 1))
            way = np.array([true_x - x, true_y - y])
            along = ((away @ way) / max(way @ way, 1e-9)).clip(0, 1)
            track = np.hypot(*(away - along[..., None] * way).transpose(2, 0, 1)) < 1.2
            for shape, colour in (((gap > 5) & (gap < 11), 0), ((gap > 6.5) & (gap < 9.5), (1, 0.9, 0)), (track, (1, 0, 0.6))):
                tile[shape] = colour
            number(tile, int(min(x + 12, wide - 10 * len(str(label)))), int(max(y - 18, 2)), label)
        tiles.append(tile)
    rows = [tiles[i : i + 2] for i in range(0, len(tiles), 2)]
    out = np.zeros((sum(max(len(t) for t in row) + 4 for row in rows), 2 * wide + 4 if len(tiles) > 1 else wide, 3))
    top = 0
    for row in rows:
        for i, tile in enumerate(row):
            out[top : top + len(tile), i * (wide + 4) : i * (wide + 4) + wide] = tile
        top += max(map(len, row)) + 4
    return out


def tone(rgb, subject):
    """The painting without its detail, for evening out paintings that differ in brightness."""
    small = min(len(rgb), 320)
    held = np.dstack([rgb * subject[..., None], subject]).astype(np.float32)
    held = resize(blur(resize(held, small), small // 30), len(rgb))
    return (held[..., :3] / np.maximum(held[..., 3:], 1e-6)).astype(np.float32)
