"""Cuts the pictures out of a sheet that look.py drew, by the note it leaves in the file about where each of them lies."""

import json
from pathlib import Path
import struct

import picture


def tiles(path):
    """What's said under each picture, and its dots, in the order they were put there."""
    data, at, places = Path(path).read_bytes(), 8, None
    while at < len(data):
        long, kind = struct.unpack(">I4s", data[at : at + 8])
        if kind == b"tEXt" and data[at + 8 :].startswith(b"Pictures\0"):
            places = json.loads(data[at + 17 : at + 8 + long])
        at += 12 + long
    sheet = picture.load(path)[..., :3]
    return [(says, sheet[y : y + tall, x : x + wide]) for x, y, wide, tall, says in places]
