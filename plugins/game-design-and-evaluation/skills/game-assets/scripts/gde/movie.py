"""Film a scene, frame by frame, and turn it into pixel art if asked."""
from itertools import chain, islice
import json
import math
import os
from pathlib import Path

import bpy
import numpy as np

import studio
from rigs import stills
from rigs.taking import take, video
from . import door, look
from .coat import _lab, _linear


def _clips(want):
    """Set the movement to show and return its first and last frame, or None where nothing moves."""
    s = bpy.context.scene
    owners = [o for o in (*s.objects, *bpy.data.shape_keys) if o.animation_data]
    tracks = [t for o in owners for t in o.animation_data.nla_tracks]
    names = sorted({t.name for t in tracks} | {o.animation_data.action.name for o in owners if o.animation_data.action})
    if not want and len({t.name for t in tracks}) > 1 and (door.opened.lower().endswith((".glb", ".gltf")) or all(t.mute for t in tracks)):
        raise SystemExit("it has several movements: %s. Say which with --clip" % ", ".join(names))
    if want:
        hit = next((n for n in names if n.lower() == want.lower()), None) or next((n for n in names if want.lower() in n.lower()), None)
        if not hit:
            raise SystemExit("no movement called %s. There are: %s" % (want, ", ".join(names) or "none"))
        spans = []
        for o in owners:
            d = o.animation_data
            mine = [x for t in d.nla_tracks if t.name == hit for x in t.strips if x.action]
            if len(mine) == 1 and not (d.action and d.action.name == hit):          # played by itself it starts where it was made, wherever its strip was put
                d.action = mine[0].action
                if mine[0].action_slot:
                    d.action_slot = mine[0].action_slot
                d.use_nla = False
                spans.append(tuple(d.action.frame_range))
            elif d.action and d.action.name == hit:
                d.use_nla = False
                spans.append(tuple(d.action.frame_range))
            else:
                d.action = None
                for t in d.nla_tracks:
                    t.mute, t.is_solo = t.name != hit, False
                spans += [(x.frame_start, x.frame_end) for x in mine]
        return (min(a for a, _ in spans), max(b for _, b in spans)) if spans else None
    moving = [o.animation_data for o in owners]
    if not any(d.action or d.nla_tracks or d.drivers for d in moving) and not any(m.animation_data for m in bpy.data.materials) and not any(
            t.animation_data for t in [m.node_tree for m in bpy.data.materials if m.node_tree]):
        return None
    return s.frame_start, s.frame_end + 1


def _lit(obs, cam, mid, r):
    """A scene with light of its own keeps it. Anything else gets a studio."""
    s = bpy.context.scene
    glows = s.world and s.world.node_tree and any(n.type == "BACKGROUND" and (n.inputs[1].links or n.inputs[0].links or n.inputs[1].default_value * max(n.inputs[0].default_value[:3]) > .06)
                                                  for n in s.world.node_tree.nodes)
    if any(o.type == "LIGHT" and not o.hide_render for o in s.objects) or glows or look.is_flat(obs):
        return
    look._world((.62, .68, .78), (.3, .28, .27), .7)
    bpy.context.view_layer.update()
    look._lamp("look key", cam, (-1.6, 1.9, 1.7), 1.5, 1.1, (1, .96, .9), mid, r)
    look._lamp("look rim", cam, (1.9, 1.2, -1.8), 1.3, 1.2, (.85, .93, 1), mid, r)


def _palette(frames, n):
    """The n colours that serve all these pictures best. Small bright things count for more than their size, or every lamp would go grey."""
    lab = _lab(_linear(np.concatenate([f.reshape(-1, 3) for f in frames]))).astype(np.float32)
    bins, of, count = np.unique(np.round(lab / 3).astype(np.int32), axis=0, return_inverse=True, return_counts=True)
    of = of.reshape(-1)
    spots = np.stack([np.bincount(of, lab[:, i]) for i in range(3)], 1) / count[:, None]
    weight = count ** .45
    mids = [spots[weight.argmax()]]
    near = np.full(len(spots), np.inf)
    for _ in range(min(n, len(spots)) - 1):             # each next one is the worst served so far
        near = np.minimum(near, ((spots - mids[-1]) ** 2).sum(1))
        mids.append(spots[(near * weight).argmax()])
    mids = np.array(mids)
    for _ in range(12):
        own = np.concatenate([((spots[j:j + 20000, None] - mids[None]) ** 2).sum(2).argmin(1) for j in range(0, len(spots), 20000)])
        total = np.bincount(own, weight, len(mids))
        mids = np.where(total[:, None] > 0, np.stack([np.bincount(own, weight * spots[:, i], len(mids)) for i in range(3)], 1) / np.maximum(total, 1e-9)[:, None], mids)
    fy = (mids[:, 0] + 16) / 116
    f = np.stack([fy + mids[:, 1] / 500, fy, fy - mids[:, 2] / 200], 1)
    xyz = np.where(f > .2069, f ** 3, (f - 16 / 116) / 7.787) * (.9505, 1, 1.089)
    rgb = xyz @ np.linalg.inv([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T
    rgb = np.clip(rgb, 0, 1)
    return np.round(np.where(rgb <= .0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 1e-9) ** (1 / 2.4) - .055) * 255).astype(np.uint8)


class _Nearest:
    """The number of the closest palette colour for every colour there is, looked up in a cube."""

    def __init__(self, palette, side=48):
        g = np.linspace(0, 1, side)
        cube = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        lab, mids = _lab(_linear(cube)).astype(np.float32), _lab(_linear(palette / 255.)).astype(np.float32)
        self.side = side
        self.cube = np.concatenate([((lab[j:j + 8000, None] - mids[None]) ** 2).sum(2).argmin(1) for j in range(0, len(lab), 8000)]).astype(np.uint8)

    def __call__(self, a):
        i = np.round(a * (self.side - 1)).astype(np.int32)
        return self.cube[(i[..., 0] * self.side + i[..., 1]) * self.side + i[..., 2]]


def _vote(index, w, h, k, n):
    """One dot from k x k: the colour most of them have. An average would invent colours between, and edges would crawl."""
    blocks = index.reshape(h, k, w, k).transpose(0, 2, 1, 3).reshape(h * w, k * k).astype(np.int64)
    count = np.bincount((blocks + np.arange(h * w)[:, None] * n).ravel(), minlength=h * w * n).reshape(h * w, n)
    return count.argmax(1).astype(np.uint8).reshape(h, w)


def film(work, ask):
    ask = json.loads(ask)
    s = bpy.context.scene
    obs = look.shown()
    if not obs:
        raise SystemExit("nothing to film in it")
    span = _clips(ask["clip"])
    rate = s.render.fps / s.render.fps_base
    if ask["turn"]:
        times = np.linspace(0, 4, round(4 * ask["fps"]), endpoint=False)
        frames = np.full(len(times), s.frame_start) if not span else span[0] + (times * rate) % max(span[1] - span[0], 1)
    elif ask["time"] is not None or not span:
        frames = np.array([(span[0] if span else s.frame_start) + (ask["time"] or 0) * rate])
    else:
        frames = np.arange(span[0], span[1] - 1e-6, rate / ask["fps"])          # the end of a loop is its beginning, so it's shown once
    if ask["kind"] == ".png":
        frames = frames[:1]
    k = 4 if ask["pixels"] else 1
    w, h = ask["pixels"] or ask["size"]
    look.pictures(s)
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w * k, h * k, 100
    s.render.pixel_aspect_x = s.render.pixel_aspect_y = 1
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGB"
    s.render.use_file_extension, s.render.film_transparent = False, False
    if ask["pixels"]:
        s.render.filter_size = s.cycles.filter_width = .01
    corners = []
    for f in frames[np.unique(np.linspace(0, len(frames) - 1, 9).astype(int))]:     # room for the whole movement, not only for how it begins
        s.frame_set(int(f))
        corners += look.extent(obs)[2:]
    s.frame_set(int(frames[0]))
    low, high = np.min(corners, 0), np.max(corners, 0)
    mid, r = (low + high) / 2, float(np.linalg.norm(high - low) / 2)
    own = s.camera and not ask["turn"] and ask["view"] in (None, "camera")
    if ask["view"] not in (None, "camera", *look.VIEWS):
        raise SystemExit("no view called %s. There are: camera, %s" % (ask["view"], ", ".join(look.VIEWS)))
    if ask["view"] == "camera" and not s.camera:
        raise SystemExit("the scene has no camera of its own. Add one, or use --view front-left")
    cam = s.camera if own else look.camera(ask["view"] if ask["view"] not in (None, "camera") else "front-left", mid, r, aspect=w / h, fill=.95)
    _lit(obs, cam, mid, r)
    samples = 16 if ask["pixels"] else 32
    if ask["engine"] == "auto" and studio.auto_engine(Path(work)) == "eevee":
        studio.graphics(s, samples)
    else:                                   # whatever can't show graphics can still work them out
        if ask["engine"] == "cpu":
            look.device(())
        else:  # the loaded scene may already have evaluated a device keyframe before we muted it
            look.device()
        if s.cycles.device == "GPU":
            (Path(work) / "gpu").write_bytes(b"cycles")  # Cycles can use a card even where EEVEE cannot. Retry on the processor if it fails.
        s.render.engine, s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.use_animated_seed = "CYCLES", samples, not ask["pixels"], 4, False
    part = Path(work, "one.png")

    notes = set()

    def aim(i):
        az, el = look.VIEWS["front-left"]
        look.camera((az + 360 * i / len(frames), el), mid, r, aspect=w / h, fill=.95)

    sample = sorted({int(i) for i in np.linspace(0, len(frames) - 1, min(len(frames), 8))}) if ask["pixels"] or ask["kind"] == ".gif" else []
    taken = {}
    together = ask["turn"] and len(frames) > 1 and stills.fixed()
    if together:
        strips = s.sequence_editor and s.sequence_editor.strips
        together = not (strips or getattr(s, "compositing_node_group", None) or getattr(s, "node_tree", None))
        order = chain(sample, (i for i in range(len(frames)) if i not in sample))
        many = max(1, (256 << 20) // (w * h * k * k * 4))  # bound extra pictures on disk by their uncompressed size

    def shoot(i):
        nonlocal together
        if together and not taken:
            indices = list(islice(order, many))
            paths = [Path(work, f"turn-{j}.png") for j in indices]
            together = stills.series(paths, lambda k: aim(indices[k]))
            if together:
                taken.update(zip(indices, paths))
        if taken:
            taken.pop(i).replace(part)
            return look.load(part)
        f = float(frames[i])
        s.frame_set(int(math.floor(f)), subframe=f % 1)
        if ask["turn"]:
            aim(i)
        s.render.filepath = str(part)
        part.unlink(missing_ok=True)
        if i == 0 and s.render.engine == "CYCLES" and s.cycles.device == "CPU":
            print("  the processor draws this film. --pixels or a smaller --size is quicker")
        note = take(sure=len(frames) == 1)
        if note and note not in notes:
            notes.add(note)
            print(note)
        return look.load(part)

    palette = np.empty((0, 3), np.uint8)
    samples_on_disk = {}
    if ask["pixels"] or ask["kind"] == ".gif":
        some = []
        for i in sample:
            some.append(shoot(i)[::2, ::2].copy())
            samples_on_disk[i] = part.replace(Path(work, f"sample-{i}.png"))
        palette = _palette(some, ask["colours"] if ask["pixels"] else 255)
        near = _Nearest(palette)
    grow = max(1, round(ask["size"][0] / w)) if ask["pixels"] else 1
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - .47
    if ask["kind"] == ".mp4":
        os.makedirs(os.path.join(work, "all"), exist_ok=True)      # a try before this one may have left it
    with open(os.path.join(work, "frames"), "wb") as raw:
        for i in range(len(frames)):
            a = look.load(samples_on_disk[i]) if i in samples_on_disk else shoot(i)
            if ask["pixels"]:
                index = _vote(near(a), w, h, k, len(palette))
            elif ask["kind"] == ".gif":
                index = near(np.clip(a + np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w, None] * .035, 0, 1))
            if ask["kind"] == ".gif":
                raw.write(index.tobytes())
                continue
            if ask["pixels"]:
                a = np.kron(palette[index] / 255., np.ones((grow, grow, 1)))
            look.save(ask["out"] if ask["kind"] == ".png" else os.path.join(work, "all", "%05d.png" % i), a)
    if ask["kind"] == ".mp4":
        _video(os.path.join(work, "all"), len(frames), ask, grow * w, grow * h)
    with open(os.path.join(work, "told.json"), "w", encoding="utf-8") as f:
        json.dump(dict(width=w, height=h, scale=grow, frames=len(frames), fps=ask["fps"], palette=palette.tolist()), f)
    print("%d pictures of %dx%d, %.1f s%s" % (len(frames), w * grow, h * grow, len(frames) / ask["fps"], ", %d colours" % len(palette) if ask["pixels"] else ""))


def _video(folder, n, ask, w, h):
    """The pictures as one video, with the encoder Blender brings."""
    s = bpy.data.scenes.new("cut")
    e = s.sequence_editor_create()
    strip = e.strips.new_image("film", os.path.join(folder, "00000.png"), 1, 1)
    for i in range(1, n):
        strip.elements.append("%05d.png" % i)
    s.frame_start, s.frame_end, s.render.fps = 1, n, ask["fps"]
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w // 2 * 2, h // 2 * 2, 100
    s.view_settings.view_transform = "Standard"
    if hasattr(s.render.image_settings, "media_type"):      # new in Blender 5
        s.render.image_settings.media_type = "VIDEO"
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.ffmpeg.constant_rate_factor = "MPEG4", "H264", "HIGH"
    video(s, ask["out"])
