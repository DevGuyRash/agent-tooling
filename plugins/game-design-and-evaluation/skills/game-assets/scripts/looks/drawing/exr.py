"""Reads the .exr that Blender writes with everything it knows about a picture in it. Needs numpy and nothing else, because no Blender brings a way to get at those numbers."""
import struct
import zlib

import numpy as np

KINDS = {0: ("<u4", 4), 1: ("<f2", 2), 2: ("<f4", 4)}
ROWS = {0: 1, 2: 1, 3: 16}  # how many rows go into one piece, for the ways of packing that Blender is asked for here


def read(path, wanted):
    """{channel: its rows from the top down}, for every channel that wanted(its name) says yes to."""
    with open(path, "rb") as file:
        data = memoryview(file.read())
    magic, version = struct.unpack_from("<II", data)
    if magic != 20000630:
        raise ValueError(f"{path} isn't an EXR picture")
    at, several, heads = 8, bool(version & 0x1000), []
    while True:
        head, at = _head(data, at)
        if not head:
            break
        heads.append(head)
        if not several:
            break
    tables = []
    for head in heads:
        x0, y0, x1, y1 = struct.unpack("<4i", head["dataWindow"])
        packed = head["compression"][0]
        if packed not in ROWS:
            raise ValueError(f"{path} is packed in a way that this can't read")
        many = -(-(y1 - y0 + 1) // ROWS[packed])
        tables.append((struct.unpack_from(f"<{many}Q", data, at), x1 - x0 + 1, y1 - y0 + 1, y0, ROWS[packed], _channels(head["channels"])))
        at += 8 * many
    out = {}
    for places, wide, tall, first, block, channels in tables:
        kept = {name: np.empty((tall, wide), kind) for name, kind, _ in channels if wanted(name)}
        if not kept:
            continue
        out.update(kept)
        row = sum(size for _, _, size in channels) * wide
        for place in places:
            y, size = struct.unpack_from("<iI", data, place + 4 * several)
            start = place + 4 * several + 8
            y -= first
            rows = min(block, tall - y)
            lines = _unpacked(data[start : start + size], row * rows).reshape(rows, row)
            across = 0
            for name, kind, size in channels:
                if name in kept:
                    kept[name][y : y + rows] = np.ascontiguousarray(lines[:, across : across + size * wide]).view(kind)
                across += size * wide
    return out


def _text(data, at):
    end = at
    while data[end]:
        end += 1
    return bytes(data[at:end]).decode("latin-1"), end + 1


def _head(data, at):
    head = {}
    while data[at]:
        name, at = _text(data, at)
        _, at = _text(data, at)
        size = struct.unpack_from("<I", data, at)[0]
        head[name], at = bytes(data[at + 4 : at + 4 + size]), at + 4 + size
    return head, at + 1


def _channels(listed):
    out, at = [], 0
    while listed[at]:
        name, at = _text(listed, at)
        out.append((name, *KINDS[struct.unpack_from("<i", listed, at)[0]]))
        at += 16
    return out


def _unpacked(raw, whole):
    """A piece as it was before it was packed. One that packing would have made longer lies there as it is."""
    if len(raw) == whole:
        return np.frombuffer(raw, np.uint8)
    steps = np.frombuffer(zlib.decompress(raw), np.uint8)
    values = (np.cumsum(steps, dtype=np.uint32) - 128 * np.arange(len(steps), dtype=np.uint32)).astype(np.uint8)
    half, out = (whole + 1) // 2, np.empty(whole, np.uint8)
    out[0::2], out[1::2] = values[:half], values[half:]
    return out
