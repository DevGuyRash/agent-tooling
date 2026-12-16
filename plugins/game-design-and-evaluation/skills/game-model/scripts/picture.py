"""Read, write and line up pictures. Rows run from the top and colours stay sRGB."""

from pathlib import Path

import bpy
import numpy as np

from measure import Problem


def load(path):
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    if not w or not h:
        raise Problem(f"can't read {Path(path).name}, save a PNG")
    pixels = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(pixels)
    bpy.data.images.remove(img)
    return pixels.reshape(h, w, 4)[::-1, :, :3]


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


def drift(guide, art):
    """Where each part of one outline went in another, as shifts on a 160 pixel grid.

    Tiny copies place the whole subject and larger ones its parts. The wide windows
    keep the shift smooth, so it follows the outline and never bends painted detail.
    Colours would mislead it. A grey model or a light belt painted dark pulls the wrong way.
    """
    guide, art = (resize(mask[..., None].astype(float), 160) for mask in (guide, art))
    flow = np.zeros((40, 40, 2))
    for size in (40, 80, 160):
        flow = resize(flow, size) * (size / len(flow))
        target, source, at = resize(guide, size), resize(art, size), grid(size)
        for _ in range(12):
            moved = sample(source, at + flow)
            dy, dx = np.gradient((target + moved) / 2, axis=(0, 1))
            gap = target - moved
            xx, yy, xy, xt, yt = (
                blur(blur(p * q, 10), 10) for p, q in ((dx, dx), (dy, dy), (dx, dy), (dx, gap), (dy, gap))
            )
            xx, yy = xx + 0.002, yy + 0.002
            step = np.dstack([yy * xt - xy * yt, xx * yt - xy * xt]) / (xx * yy - xy * xy)
            flow = blur(flow + step.clip(-1, 1), 5)
    return flow


def fit(solid, art):
    """Put a redrawn painting back where the model shows. Returns its colours, where they hold, and what it took.

    An image tool draws the whole picture again, so outlines drift by a few percent.
    """
    size, empty = len(art), ~solid
    deep = ~spread(solid, size // 30)
    if not deep.any():
        return art, np.ones_like(empty), "used where it is, with no background around the model to line it up by"
    # A colour counts as background only where it runs on from a place without the model.
    like = np.abs(art - np.median(art[deep], 0)).max(2) < 0.07
    blank = spread(empty & like, size // 12, like)
    flow = resize(drift(solid, ~blank), size) * (size / 160)
    moved = sample(np.dstack([art, ~spread(blank, 2)]), grid(size) + flow).astype(np.float32)
    rgb, subject = moved[..., :3], moved[..., 3] > 0.99
    same = (subject & solid).sum() / (subject | solid).sum()
    far = np.linalg.norm(flow, axis=2)[solid].max() / size
    if far > 0.1 or same < 0.7:
        raise Problem("the model isn't where its guide has it. Paint it again in place, on the same plain background")
    pad(rgb, subject, size // 40)
    return rgb, subject, f"moved by up to {far:.1%} of the width, outline now {same:.0%} the same"


def tone(rgb, subject):
    """The painting without its detail, for evening out paintings that differ in brightness."""
    reach = len(rgb) // 30
    weight = blur(subject[..., None].astype(float), reach)
    return (blur(rgb * subject[..., None], reach) / np.maximum(weight, 1e-6)).astype(np.float32)
