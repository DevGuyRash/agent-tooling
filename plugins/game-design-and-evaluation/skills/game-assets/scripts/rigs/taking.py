"""Takes a picture, and sees to it that one came of it with everything in it.

When a graphics card has no room left, the renderer that follows rays writes a line about it, hands over a black or a grainy picture and goes on as if
nothing had happened. So this listens to what is written while a picture is made, and tries again on the processor. Or it stops with an error. Blender
has some twenty messages for that and the makers of the cards have theirs, so this doesn't try to know them: whatever goes wrong while a card draws, the
processor tries before anybody gives up, and a fault that isn't the card's it finds as well. The renderer that draws as games do doesn't even write a
line. It leaves out what found no room, a trunk or a whole head, and the next picture may be right again. So there a small second look has to show the
same. Where nothing helps this refuses and says why.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import ctypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

import bpy
import numpy as np

import glow

BLACK = "it is black all over"
BLOCKS = 48  # across a picture, to compare two of them by
ROOM = "Make room on the graphics card, or ask for a smaller picture"
FULL = re.compile(  # how the renderers and the denoiser say in a line that a graphics card is full
    r"out of (?:gpu|device|video|graphics)?[ _]?(?:and [a-z ]+)?memory|OUT_OF_(?:DEVICE_|HOST_)?MEMORY|failed to (?:build|create) (?:optix|cuda|hip|metal|oneapi)|error running denoiser",
    re.IGNORECASE,
)
UNSAVED = "cannot save"  # what Blender says of a picture that it has drawn and can't put into its file, which no other renderer can either


def finished(result):
    """Blender can cancel an operator without raising an exception."""
    if "FINISHED" not in result:
        raise RuntimeError(f"Blender did not finish the operation: {result}")


def video(scene, out):
    """Encode to a fresh folder. Some Blender versions put the frame range in the file name."""
    out = Path(out)
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        scene.render.use_file_extension, scene.render.filepath = False, str(Path(folder, out.name))
        expected = len(range(scene.frame_start, scene.frame_end + 1, scene.frame_step))
        finished(bpy.ops.render.render(animation=True, scene=scene.name))
        made = list(Path(folder).glob("*.mp4"))
        if len(made) != 1 or not made[0].stat().st_size:
            raise RuntimeError("Blender wrote no complete video")
        clip = bpy.data.movieclips.load(str(made[0]), check_existing=False)
        try:
            if clip.frame_duration != expected:
                raise RuntimeError(f"Blender wrote {clip.frame_duration} of {expected} video frames")
        finally:
            bpy.data.movieclips.remove(clip)
        made[0].replace(out)


def bake(image, *, tell=print, **options):
    """Bake into a transparent sheet. Covered texels have alpha even for black emission.
    A retry starts with the previous objects' work, never a half-written sheet."""
    dots = np.empty(len(image.pixels), np.float32)
    before, covered = None, 0
    if not options.get("use_clear", True):
        before = np.empty_like(dots)
        image.pixels.foreach_get(before)
        covered = np.count_nonzero(before[3::4] > 0.5)

    def work():
        if before is None:
            dots.fill(0)
        image.pixels.foreach_set(dots if before is None else before)
        return bpy.ops.object.bake(**options)

    def written():
        image.pixels.foreach_get(dots)
        if np.count_nonzero(dots[3::4] > 0.5) <= covered:
            return False
        # A flat normal still has a blue component. Emission can legitimately be black.
        return options["type"] == "EMIT" or dots.reshape(-1, 4)[:, :3].max() > .004

    note = take(work, seen=written)
    if note:
        tell(note)


def take(work=None, sure=True, few=None, *, seen=None):
    """Render what is set up, and give what somebody should know about how the picture was made, or nothing. work: what renders, unless it's to be
    bpy.ops.render.render(write_still=True), which also keeps light that covers nothing. sure: whether to look again, small, where the renderer doesn't say what it left out. few: how often to look at
    each dot where the processor has to draw instead of a graphics card, which takes it many times as long. Whatever is wrong with a picture that didn't
    come out is raised as a RuntimeError."""
    scene, begun = bpy.context.scene, time.time()
    work = work or _still
    scene.update_tag()  # Blender doesn't notice when a script changes a setting of Cycles, and where it keeps its data it would go on with the old one
    trouble, cycles = _tried(work, seen), scene.cycles
    if trouble and scene.render.engine == "CYCLES":  # what is changed here stays for the pictures that follow, or each would fail first
        gave_up = f"the graphics card gave up on it ({trouble}), so the processor "
        if re.search("denois|oidn", trouble, re.IGNORECASE) and cycles.denoising_use_gpu:
            cycles.denoising_use_gpu = False
            if not (trouble := _tried_anew(work, seen)):
                return gave_up + "took the grain out of it"
        if trouble and cycles.device != "CPU":
            black = trouble == BLACK
            previous = cycles.device, cycles.denoising_use_gpu, cycles.samples
            cycles.device, cycles.denoising_use_gpu, cycles.samples = "CPU", False, min(few or cycles.samples, cycles.samples)
            try:
                trouble = _tried_anew(work, seen)
            except RuntimeError as error:
                begins = "" if UNSAVED in str(error) else "the picture did not come out: "  # after which somebody may try again
                raise RuntimeError(f"{begins}{_words(error)}. Before that the graphics card gave up on it: {trouble}") from error
            if black:
                # Black can be the intended colour. Check this picture on the processor, then give the card the next one.
                cycles.device, cycles.denoising_use_gpu, cycles.samples = previous
                if not trouble and (path := _written()) and broken(path) == BLACK:
                    return "the processor confirmed the black picture"
            if not trouble:
                return gave_up + "drew it, which takes longer"
    if trouble:
        raise RuntimeError(f"the picture did not come out: {trouble}. {ROOM}, for fewer samples or for the processor")
    if not sure or scene.render.engine == "CYCLES":
        return ""
    path = _written()
    if not path or path.stat().st_mtime < begun - 2:
        return ""
    return _all_there(work, path)


def _all_there(work, path, check=None):
    """Take a picture again until another take shows the same, or a small second look does. Eevee loads the whole model onto the card anew for every picture,
    so each fails by itself, and what is missing from one of them is there in the next. Only what is missing from all of them alike goes unnoticed. Something
    that mirrors a lot looks a little different when it's small, and then it takes a second take to be sure."""
    takes = [_blocks(path)]
    while True:
        if any(_same(takes[-1], other) for other in takes[:-1]) or _same(takes[-1], check if check is not None else _again_small()):
            return "" if _same(takes[-1], takes[0]) else "part of the model was missing in the first picture, as it happens when a graphics card is full, so it was taken again"
        check = None
        if len(takes) == 4:
            raise RuntimeError(f"the picture did not come out: each time something else is missing in it, as it happens when a graphics card is full. {ROOM}")
        if trouble := _tried_anew(work):
            raise RuntimeError(f"the picture did not come out: {trouble}. {ROOM}")
        takes.append(_blocks(path))


def _again_small():
    with small(4 * BLOCKS, 4) as path:
        return None if _tried_anew(_still) else _blocks(path)


def _same(one, other):
    """Whether two pictures, as _blocks() gives them, show the same things. Of the same model in even light no more than two blocks are ever that far apart,
    and with a part of some size missing it's twenty and more."""
    return one is not None and other is not None and one.shape == other.shape and int((np.abs(one - other).max(2) > 0.12).sum()) < 5


def _blocks(path):
    """A picture as the mean colour of each of so many blocks across it, or nothing where it can't be read."""
    try:
        image = bpy.data.images.load(str(path), check_existing=False)
    except RuntimeError:
        return None
    try:
        dots = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(dots)
        dots = np.clip(dots.reshape(image.size[1], image.size[0], -1), 0, 1)
    finally:
        bpy.data.images.remove(image)
    if dots.shape[2] == 4:  # what can't be seen has no colour
        dots[:, :, :3] *= dots[:, :, 3:]
    tall, wide = dots.shape[:2]
    for axis, many in ((0, max(round(BLOCKS * tall / wide), 1)), (1, BLOCKS)):
        edges = np.linspace(0, dots.shape[axis], many + 1).round().astype(int)
        dots = np.add.reduceat(dots, np.minimum(edges[:-1], dots.shape[axis] - 1), axis) / np.maximum(np.diff(edges), 1).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
    return dots


@contextmanager
def small(wide, samples, **picture):
    """The next picture about so many dots wide, with so many samples at most and into a file of its own, whose path this gives. Everything is as it was
    afterwards. picture: what kind of file it is and what it holds, where that isn't to be as for the others."""
    scene, render, kind = bpy.context.scene, bpy.context.scene.render, bpy.context.scene.render.image_settings
    kept = [(render, name) for name in ("resolution_percentage", "filepath", "use_file_extension")]
    kept += [(kind, name) for name in ("media_type", "file_format", "color_mode", "color_depth") if hasattr(kind, name)]  # what kind of file decides what the rest may be
    kept += [(scene.cycles, "samples"), (scene.eevee, "taa_render_samples")]
    kept = [(thing, name, getattr(thing, name)) for thing, name in kept]
    with tempfile.TemporaryDirectory(prefix="rigs-") as folder:
        path = Path(folder, "small")
        render.resolution_percentage = min(max(1, round(100 * wide / render.resolution_x)), 100)
        render.filepath, render.use_file_extension = str(path), False
        scene.cycles.samples, scene.eevee.taa_render_samples = min(scene.cycles.samples, samples), min(scene.eevee.taa_render_samples, samples)
        try:
            for name, value in picture.items():
                if hasattr(kind, name):
                    setattr(kind, name, value)
            yield path
        finally:
            for thing, name, value in kept:
                setattr(thing, name, value)


@contextmanager
def _nothing_kept():
    """Meanwhile everything is loaded for each picture anew. Where Blender keeps its data from one picture to the next, it keeps the error of a graphics card with
    it, and every picture after that fails at once."""
    render = bpy.context.scene.render
    keeps, render.use_persistent_data = render.use_persistent_data, False
    try:
        yield
    finally:
        render.use_persistent_data = keeps


def _tried_anew(work, seen=None):
    with _nothing_kept():
        return _tried(work, seen)


def _still_path():
    """Blender expands path templates and replaces known image extensions. A still keeps literal frame hashes."""
    render = bpy.context.scene.render
    name = bpy.path.abspath(render.filepath)
    if "{" in name:
        # frame_path expands the same templates, but appends a frame number for animation.
        name = render.frame_path(frame=0)
        if render.use_file_extension:
            name = name[:-len(render.file_extension)]
        name = name[:-4]
    path = Path(name)
    if not render.use_file_extension:
        return path
    extension, suffix = render.file_extension.lower(), path.suffix.lower()
    if suffix == extension or (suffix, extension) in ((".jpeg", ".jpg"), (".tiff", ".tif")):
        return path
    return path.with_suffix(extension) if suffix in bpy.path.extensions_image else Path(name + extension)


def _still():
    path = _still_path()

    def stamp():
        if path.is_file():
            info = path.stat()
            if info.st_size:
                return info.st_ino, info.st_size, info.st_mtime_ns
        return None

    before, adding = stamp(), glow.adding()
    glow.blend(adding)
    finished(bpy.ops.render.render(write_still=True))
    if stamp() in (None, before):
        raise RuntimeError("Blender wrote no new picture")
    if adding:
        glow.keep(path)


def _tried(work, seen=None):
    """Do it, and give what went wrong meanwhile, if it may be the graphics card's doing. Where a card draws any error may be, but for one about saving. Where the processor draws an error is
    raised, unless it's about a full card all the same."""
    failed = ""
    with _overheard() as said, nullcontext() if _by_card() else _put_away():
        try:
            result = work()
            if isinstance(result, set):  # custom callbacks may do more than one operation and return nothing
                finished(result)
        except RuntimeError as error:
            if UNSAVED in str(error) or not (_by_card() or FULL.search(str(error))):
                raise
            failed = _words(error) or "it didn't say why"
    lines = [_words(line) for text in (failed, *said) for line in text.splitlines() if FULL.search(line)]
    if lines:
        return next((line for line in lines if "memory" in line.lower()), lines[0])
    if failed:
        return failed
    if seen is not None:
        return "" if seen() else "the requested image was not produced"
    return _spoilt()


def _words(error):
    """What an error says, once and without what Blender puts before it. As an error it comes twice."""
    return re.split(r"Error: |\| ERROR ", str(error).strip())[-1]


def broken(path):
    """What is wrong with a picture in a file, or nothing where it's whole. There may be none, or nobody can read it, or it's black all over, which is what
    a graphics card that is full can leave without a word."""
    path = Path(path)
    if not path.is_file() or not path.stat().st_size:
        return "there is no picture"
    try:
        image = bpy.data.images.load(str(path), check_existing=False)
    except RuntimeError:
        return "it can't be read"
    try:
        dots = np.empty(len(image.pixels), np.float32)
        image.pixels.foreach_get(dots)
        dots = dots.reshape(-1, max(image.channels, 1))
    finally:
        bpy.data.images.remove(image)
    if not len(dots):
        return "it can't be read"
    seen = dots.shape[1] < 4 or dots[:, 3].max() > 0  # what's cut out of nothing at all may be black
    return BLACK if seen and not dots[:, :3].any() else ""


def _written():
    """The file that a single picture has just been written to, if it's one that can be looked at."""
    render = bpy.context.scene.render
    path = _still_path()
    return path if render.image_settings.file_format in ("PNG", "JPEG", "OPEN_EXR", "WEBP", "TIFF") and path.is_file() else None


def _by_card():
    """Whether a graphics card is to draw. Only the renderer that follows rays can do without."""
    scene = bpy.context.scene
    return scene.render.engine != "CYCLES" or scene.cycles.device != "CPU"


@contextmanager
def _put_away():
    """Meanwhile Blender's preferences name no graphics card. It sets up the one they name even where the processor is to draw, and where that card is full this fails too. They belong to whoever
    uses this Blender, who may save them at any time, so right afterwards they're as they were."""
    cards = bpy.context.preferences.addons["cycles"].preferences
    named, cards.compute_device_type = cards.compute_device_type, "NONE"
    try:
        yield
    finally:
        cards.compute_device_type = named


def _spoilt():
    """What is wrong with the picture that was just written, where the graphics card drew one."""
    path = _written()
    fault = broken(path) if path and _by_card() else ""
    # EEVEE has its own comparison render. A black picture alone is no reason to abandon the renderer.
    return "" if fault == BLACK and bpy.context.scene.render.engine != "CYCLES" else fault



def _flush():
    sys.stdout.flush()
    sys.stderr.flush()
    for library in (None, "ucrtbase", "msvcrt"):  # Blender's own lines wait in the C library
        try:
            ctypes.CDLL(library).fflush(None)
            return
        except (OSError, TypeError, AttributeError):
            continue


@contextmanager
def _overheard():
    """All that this process writes meanwhile, as a list of texts that is filled at the end. Whoever reads along gets it as it comes, also where Blender crashes,
    wherever there is a program that can do both."""
    said = []
    try:
        kept = os.dup(1), os.dup(2)
    except OSError:  # started without anywhere to write to
        yield said
        return
    with tempfile.TemporaryDirectory(prefix="rigs-", ignore_cleanup_errors=True) as folder:
        path = Path(folder, "said")
        _flush()
        ear = subprocess.Popen([shutil.which("tee"), str(path)], stdin=subprocess.PIPE, stdout=kept[0], stderr=subprocess.DEVNULL) if shutil.which("tee") else None
        into = ear.stdin.fileno() if ear else os.open(path, os.O_WRONLY | os.O_CREAT)
        try:
            os.dup2(into, 1)
            os.dup2(into, 2)
            yield said
        finally:
            _flush()
            for own, copy in zip((1, 2), kept):
                os.dup2(copy, own)
                os.close(copy)
            if ear:
                ear.stdin.close()
                ear.wait()
            else:
                os.close(into)
            said.append(path.read_text(encoding="utf-8", errors="replace") if path.exists() else "")
            if not ear:
                sys.stdout.write(said[-1])
