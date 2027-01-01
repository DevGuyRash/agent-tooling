"""Films that were planned moment by moment: which pictures of a model lie where on which page. Runs inside Blender. A picture that several moments show is taken once."""
from collections import OrderedDict
from types import SimpleNamespace

import numpy as np

from paper import paint

from . import Shot
from .filming import keep, lay
from .taking import Set

MANY = 8  # pictures that are kept at hand


def shown(model, film, frames, folder, quality, engine, done):
    """film: what figures.growing.planned() gave."""
    room, held, pages = Set(model, quality, engine), OrderedDict(), {}
    rough = folder / f".{min(frames)}.png"

    def kept(key, make):
        if key not in held:
            held[key] = make()
            while len(held) > MANY:
                held.popitem(last=False)
        held.move_to_end(key)
        return held[key]

    def taken(layer):
        """The dots of a picture, or of the shade it throws."""
        _, _, wide, tall = layer["place"]
        shot = Shot(*layer["shot"][:3], tuple(layer["shot"][3]), *layer["shot"][4:])

        def make():
            try:
                room.take(shot, (wide, tall), *((None, rough) if layer["shade"] else (rough,)))
                return paint.ready(str(rough), wide, tall, soft=0.45 if layer["shade"] else 0.0)
            finally:
                rough.unlink(missing_ok=True)

        return kept((shot, wide, tall, layer["shade"]), make)

    def page(k):
        if k not in pages:
            pages[k] = next(paint.strips([SimpleNamespace(**mark) for mark in film["grounds"][k]], *film["page"], film["scale"], rows=film["dots"][1])).astype(np.float32) / 255
        return pages[k]

    for i in frames:
        moment = film["moments"][i]
        line, (under, over) = moment["line"], moment["grounds"]
        for old in set(pages) - {under, over}:
            del pages[old]
        out = page(under).copy()
        if line is not None:
            out[: round(line)] = page(over)[: round(line)]
        for layer in moment["layers"]:
            dots = taken(layer)
            left, top, wide, tall = layer["place"]
            cut = min(max(round(line) - top, 0), tall) if line is not None else 0
            first, last = (cut, tall) if layer["part"] == "under" else (0, cut) if layer["part"] == "over" else (0, tall)
            if last > first and layer["fade"] > 0:
                lay(out, dots[first:last] * layer["fade"], left, top + first)
        if line is not None and layer["part"]:
            light(out, dots, left, top, round(line) - top, paint.colour(film["warm"]), film["dots"][1] // 110)
        keep(out, folder / f"{i:05d}.png")
        done(i, room.notes)


def light(page, dots, left, top, at, tint, reach):
    """A line of light on a model where one state of it gives way to another. dots: the picture of the model, whose upper left corner lies there. at: how far down it. reach: how far it
    goes up and down from there."""
    down = np.arange(max(at - reach, 0, -top), min(at + reach, len(dots), page.shape[0] - top))
    start, stop = max(left, 0), min(left + dots.shape[1], page.shape[1])
    if len(down) and stop > start:
        strong = np.exp(-(((down - at) / (reach / 2.2)) ** 2))[:, None, None] * dots[down][:, start - left : stop - left, 3:]
        part = page[down + top, start:stop]
        page[down + top, start:stop] = part + (np.asarray(tint)[None, None, :3] * 0.5 + 0.5 - part) * strong * 0.85
