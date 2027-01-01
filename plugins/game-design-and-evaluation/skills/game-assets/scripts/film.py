#!/usr/bin/env python3
"""Film a 3D scene as a GIF or a video, in pixel art if that's the look.
A .py model runs in Blender and builds the scene. Only name scripts you trust.

  film.py Stall.blend -o stall.gif                                   through its own camera, for as long as it moves
  film.py Stall.blend -o stall.gif --pixels 320x180 --colours 64     the same scene as pixel art, every dot sharp and none of them crawling
  film.py Fox.glb -o fox.gif --clip Walk --view left                 one movement of a game file
  film.py Fox.glb -o turn.gif --turn                                 once all the way round
  film.py Stall.blend -o stall.png --time 2                          one moment as a picture

Opens .blend .glb .fbx .obj and so on, or build.py. It loops if the movement does: the last frame should lead back into the first.
In pixel art, whatever is thinner than a dot disappears, so make ropes, rain and letters at least one dot wide.
"""
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
import json
import os
import shutil
import struct
import sys
import tempfile
import look
import record
import revisions
import run
from typed import Reader


def pair(text):
    w, h = (int(v) for v in text.lower().split("x"))
    return w, h


def squeeze(data):
    """GIF's own compression of one frame's dots, 8 bits each."""
    out, bits, held = bytearray(), 0, 0
    table, size, free, cur = {}, 9, 258, data[0]
    held, bits = 256, 9
    get = table.get
    for b in data[1:]:
        key = cur << 8 | b
        code = get(key)
        if code is not None:
            cur = code
            continue
        held |= cur << bits
        bits += size
        while bits >= 8:
            out.append(held & 255)
            held >>= 8
            bits -= 8
        table[key] = free
        free += 1
        if free > 1 << size and size < 12:
            size += 1
        elif free > 4095:
            held |= 256 << bits
            bits += size
            table.clear()
            size, free = 9, 258
        cur = b
    for code in (cur, 257):
        held |= code << bits
        bits += size
        if code == cur and free == 1 << size and size < 12:
            size += 1
    while bits > 0:
        out.append(held & 255)
        held >>= 8
        bits -= 8
    return bytes(out)


def frame(job):
    """One frame as GIF blocks: only the box that changed, what stayed as it was left out, every dot repeated `scale` times."""
    path, i, w, h, scale, delay, spare = job
    with open(path, "rb") as f:
        f.seek(max(i - 1, 0) * w * h)
        old = f.read(w * h) if i else None
        new = f.read(w * h)
    rows = [y for y in range(h) if not old or old[y * w:y * w + w] != new[y * w:y * w + w]]
    if not rows:
        rows = [0]
    top, low = rows[0], rows[-1] + 1
    whole = bytearray()
    for y in range(top, low):
        line = new[y * w:y * w + w]
        if old:
            before = old[y * w:y * w + w]
            line = bytes([spare if a == b else a for a, b in zip(line, before)])
        if scale > 1:
            wide = bytearray(w * scale)
            for k in range(scale):
                wide[k::scale] = line
            line = bytes(wide)
        whole += line * scale
    packed = squeeze(whole)
    out = bytearray(b"\x21\xf9\x04" + struct.pack("<BHBB", 5 if old else 4, delay, spare, 0))
    out += b"\x2c" + struct.pack("<HHHHB", 0, top * scale, w * scale, (low - top) * scale, 0) + b"\x08"
    for k in range(0, len(packed), 255):
        part = packed[k:k + 255]
        out += bytes([len(part)]) + part
    return bytes(out + b"\0")


def gif(path, work, told):
    w, h, scale, n = told["width"], told["height"], told["scale"], told["frames"]
    colours = told["palette"] + [[0, 0, 0]] * (256 - len(told["palette"]))
    delay = max(2, round(100 / told["fps"]))
    jobs = [(os.path.join(work, "frames"), i, w, h, scale, delay, 255) for i in range(n)]
    try:
        with ProcessPoolExecutor() as pool:
            parts = list(pool.map(frame, jobs, chunksize=1))
    except (OSError, NotImplementedError, BrokenProcessPool):        # some sandboxes won't start another process
        parts = [frame(job) for job in jobs]
    with open(path, "wb") as f:
        f.write(b"GIF89a" + struct.pack("<HHBBB", w * scale, h * scale, 0xf7, 0, 0) + bytes(v for c in colours for v in c))
        f.write(b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0" + b"".join(parts) + b"\x3b")


def main():
    p = Reader(description=__doc__)
    p.add_argument("scene", type=revisions.model)
    p.add_argument("-o", "--out", required=True, metavar="FILE", help="ends in .gif, .mp4 or .png")
    p.add_argument("--pixels", type=pair, metavar="WxH", help="pixel art: how many dots across and down")
    p.add_argument("--colours", type=int, default=0, help="pixel art: how many colours in all, 64 unless you say, at most 255")
    p.add_argument("--size", type=pair, metavar="WxH", help="the finished picture, 960x540 unless you say; pixel art grows to whole dots near it")
    p.add_argument("--view", help="camera (the scene's own, if it has one), front, left, front-left, back, above ...")
    p.add_argument("--clip", help="the movement to show, where a file has several")
    p.add_argument("--time", type=float, help="just this moment, in seconds")
    p.add_argument("--turn", action="store_true", help="go once round it")
    p.add_argument("--fps", type=int, help="pictures a second, 12 for pixel art and 20 for the rest unless you say")
    p.add_argument("--engine", choices=("auto", "cpu"), default="auto", help="use cpu to draw without a card")
    a = p.parse_args()
    kind = os.path.splitext(a.out)[1].lower()
    if kind not in (".gif", ".mp4", ".png"):
        p.error("the output ends in .gif, .mp4 or .png")
    if a.colours and not 2 <= a.colours <= 255:
        p.error("--colours is 2 to 255")
    if not os.path.exists(a.scene):
        sys.exit(a.scene + ": no such file")
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with record.timed(a.scene, "rendering", "film.py", file=out, begin=False), tempfile.TemporaryDirectory(prefix="film-") as work:
        made = os.path.join(work, "film" + kind)
        ask = dict(out=made, kind=kind, pixels=a.pixels, colours=a.colours or 64, size=a.size or (960, 540), view=a.view, clip=a.clip, time=a.time, turn=a.turn,
                   fps=a.fps or (12 if a.pixels else 20))
        for engine in look.engines(a.engine, work):
            slow = engine == "cpu"
            if engine == "cycles":
                print("EEVEE failed, retrying with Cycles")
            code = run.play("from gde import door, movie; door.open_any(%r); movie.film(%r, %r)" % (os.path.abspath(a.scene), work, json.dumps(dict(ask, engine=engine))), cpu=slow)
            if not code:
                break
        else:
            sys.exit(code)
        if kind == ".gif":
            with open(os.path.join(work, "told.json"), encoding="utf-8") as f:
                gif(made, work, json.load(f))
        shutil.move(made, out)          # nobody finds half a film
    print("%s  %.1f MB" % (a.out, os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
