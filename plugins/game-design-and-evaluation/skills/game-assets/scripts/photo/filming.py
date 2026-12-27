"""Films: the pictures of a loop, one after the other so that a long one can stop and go on, and then all of them as one video. Runs inside Blender."""
from pathlib import Path
import shutil

import bpy
import numpy as np

from paper import paint
import rigs
from rigs import repertoire

from . import Shot
from .scenes import Staged
from .taking import Set


def turning(model, film, frames, folder, quality, engine, done):
    """The model on the page's own ground in front of its name. It goes round, and plays its movements on the way."""
    taken = Set(model, quality, engine)
    if film["turns"]:
        rigs.play(taken.objects, [repertoire.Turn(*turn) for turn in film["turns"]], 0, film["frames"])
    under = next(paint.strips(film["marks"], *film["page"], film["scale"], rows=film["dots"][1]))
    left, top, wide, tall = film["place"]
    sleft, stop, swide, stall = film["shade"]
    for i in frames:
        taken.scene.frame_set(i)
        shot = Shot(film["model"], film["around"] + 360 * i / film["frames"] * film["rounds"], film["up"], tuple(film["frame"]), film["far"])
        own, cloud = folder / f".{i}.png", folder / f".{i}.shade.png"
        try:
            taken.shoot(shot, (wide, tall), own)
            taken.shoot(shot._replace(frame=tuple(film["shade_frame"])), (swide, stall), None, cloud)
            page = under.astype(np.float32) / 255
            lay(page, paint.ready(str(cloud), swide, stall, soft=0.45), sleft, stop)
            lay(page, paint.ready(str(own), wide, tall), left, top)
            keep(page, folder / f"{i:05d}.png")
        finally:
            own.unlink(missing_ok=True)
            cloud.unlink(missing_ok=True)
        done(i)


def lay(page, dots, left, top):
    """A cut-out picture on a page that's already painted."""
    first, last, start, stop = max(top, 0), min(top + dots.shape[0], page.shape[0]), max(left, 0), min(left + dots.shape[1], page.shape[1])
    part, under = dots[first - top : last - top, start - left : stop - left], page[first:last, start:stop]
    under *= 1 - part[..., 3:]
    under += part[..., :3]


def keep(page, path):
    """A picture is there when it's whole, whatever happens in between."""
    rough = path.with_name(f".{path.name}")
    file = paint.Png(rough, page.shape[1], page.shape[0])
    file.rows((np.clip(page, 0, 1) * 255 + 0.5).astype(np.uint8))
    file.close()
    rough.replace(path)


def staged(model, film, frames, folder, quality, engine, done):
    """The model in a background or by the light of a set-up, with the movement of the camera that belongs to it."""
    room = Staged(model, quality, engine)
    wide, tall, samples = room.counted(film["dots"])
    if room.engine == "gpu":
        samples = max(8, samples // 2)  # each is seen for a moment only
    room.film(film)
    for i in frames:
        room.scene.frame_set(i)
        rough = folder / f".{i:05d}.png"
        room.draw(rough, wide, tall, samples, None)
        rough.replace(folder / f"{i:05d}.png")
        done(i, room.notes)


def cut(folder, many, fps, wide, tall, out):
    """The pictures as one video, with the encoder that Blender brings."""
    scene = bpy.data.scenes.new("cut")
    render = scene.render
    render.resolution_x, render.resolution_y, render.resolution_percentage = wide, tall, 100
    strip = scene.sequence_editor_create().strips.new_image("film", str(Path(folder) / "00000.png"), 1, 1, fit_method="FIT")  # those of a draft are half as large
    for i in range(1, many):
        strip.elements.append(f"{i:05d}.png")
    scene.frame_start, scene.frame_end, render.fps = 1, many, fps
    scene.view_settings.view_transform = "Standard"
    if hasattr(render.image_settings, "media_type"):  # new in Blender 5
        render.image_settings.media_type = "VIDEO"
    render.image_settings.file_format = "FFMPEG"
    video = render.ffmpeg
    video.format, video.codec, video.constant_rate_factor, video.ffmpeg_preset, video.gopsize = "MPEG4", "H264", "HIGH", "GOOD", fps * 2
    render.use_file_extension, render.filepath = False, str(out)
    bpy.ops.render.render(animation=True, scene=scene.name)
    if not Path(out).is_file():  # some versions put the frames into the name
        shutil.move(next(Path(out).parent.glob(f"{Path(out).stem}*")), out)
