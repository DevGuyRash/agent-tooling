"""Draws a model in a place, inside Blender: a picture, or the scene itself."""
import json
from pathlib import Path
import tempfile

import bpy
import numpy as np

import rigs
import studio
import worlds
from gde import door, look

from .view import camera


def main(ask):
    ask = json.loads(ask)
    width, height = ask["size"]
    low, high = model(ask["model"])
    seen = worlds.best_view(ask["place"], low, high, width / height, **{name: ask[name] for name in ("round", "up", "lens", "fill")})
    place = worlds.build(ask["place"], low, high, [seen], loop=ask["loop"], fps=ask["fps"], hidden=ask["hidden"], detail=ask["detail"])
    eye = camera(place, width, height)
    ready(place, ask["samples"], ask["engine"])
    scene = place.scene
    scene.render.fps, scene.render.fps_base = ask["fps"], 1
    scene.frame_start, scene.frame_end = 0, place.frames - 1
    scene.frame_set(round((place.best if ask["at"] is None else ask["at"]) * ask["fps"]) % place.frames)
    if ask["out"].lower().endswith(".blend"):
        scene.render.resolution_x, scene.render.resolution_y = width, height
        bpy.ops.wm.save_as_mainfile(filepath=ask["out"])
    else:
        picture(ask["out"], width, height)
    for one in place.secrets(eye):
        spot = "out of the picture" if one["at"] is None else "%.0f%% across and %.0f%% down" % (100 * one["at"][0], 100 * one["at"][1])
        shows = "always" if one["when"] == (0, place.loop) else "from %.1f to %.1f s" % one["when"]
        print(f"hidden: {one['name']}, {one['what']}. {shows}, {spot}")
    if lacking := worlds.lacking(ask["place"]):
        print(f"plainer than it could be, without {', '.join(lacking)}. show.py --get backgrounds has them")
    print(f"{ask['out']}  {place.loop:g} s loop")


def model(path):
    """Opens a model and stands it on the floor at the middle, as a game would show it. Gives back its two corners."""
    door.open_any(path)
    scene = bpy.context.scene
    for ob in scene.objects:
        if ob.type in ("LIGHT", "CAMERA") or ob.get("stage"):
            ob.hide_render = True
    if hasattr(studio, "as_a_game"):  # it comes with the new page
        studio.as_a_game()
    _, _, low, high = look.extent()
    whole = bpy.data.objects.new("model", None)
    scene.collection.objects.link(whole)
    for ob in [ob for ob in scene.objects if ob.parent is None and ob != whole]:
        ob.parent = whole
    whole.location = (-(low[0] + high[0]) / 2, -(low[1] + high[1]) / 2, -low[2])
    bpy.context.view_layer.update()
    return low + np.array(whole.location), high + np.array(whole.location)


def ready(place, samples, engine=None, fine=True):
    """Sets up what draws it: Cycles on a graphics card that can count for it, or else EEVEE, or else Cycles without one, which takes minutes. engine: "eevee", "cycles" with a card or without, or
    "cpu", which leaves a card alone."""
    scene = place.scene
    scene.render.use_persistent_data = True
    if engine == "cpu":
        return _cycles(place, samples, fine, False)
    if engine != "eevee":
        card = _card()
        if card or engine == "cycles":
            return _cycles(place, samples, fine, card)
    with tempfile.TemporaryDirectory() as work:
        if engine == "eevee" or studio.auto_engine(Path(work)) == "eevee":
            studio.graphics(scene, max(samples, 32))
            scene.eevee.use_raytracing = scene.eevee.use_volumetric_shadows = True
            scene.eevee.volumetric_end = 40 * place.reach * place.unit + 100
            return None
    return _cycles(place, max(16, samples // 4), False, False)


def _cycles(place, samples, fine, card):
    place.scene.render.engine, cycles = "CYCLES", place.scene.cycles
    cycles.device = "GPU" if card else "CPU"
    cycles.samples, cycles.use_adaptive_sampling, cycles.adaptive_threshold = samples, True, 0.02
    cycles.use_denoising, cycles.denoiser, cycles.denoising_use_gpu = True, "OPENIMAGEDENOISE", card and place.detail >= 0.5  # it takes about as much of the card as a place
    cycles.denoising_prefilter, cycles.denoising_quality = ("ACCURATE", "HIGH") if fine else ("FAST", "BALANCED")
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces, cycles.transmission_bounces = 8, 3, 4, 6
    cycles.volume_bounces, cycles.transparent_max_bounces = 0, 128  # blown sand and mist lie many layers deep
    cycles.sample_clamp_indirect, cycles.blur_glossy = 6.0, 0.5
    if hasattr(cycles, "volume_biased"):  # Blender 5 follows light through haze in a new way. It draws shafts of light well, but leaves white specks where many layers of dust hang in it
        cycles.volume_biased = place.about.get("dusty", False)
    cycles.caustics_reflective = cycles.caustics_refractive = False


def _card():
    """Whether a graphics card can do the counting. OptiX comes first because these places are made of many copies, which its ray tracing goes through several times as fast."""
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "METAL", "HIP", "ONEAPI", "CUDA"):
        try:
            preferences.compute_device_type = kind
        except TypeError:
            continue  # this Blender was built without it
        preferences.get_devices()
        found = [one for one in preferences.devices if one.type == kind]
        if found:
            for one in preferences.devices:
                one.use = one.type == kind
            return True
    return False


def picture(path, width, height):
    """What the scene's camera sees, as a file."""
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y, render.resolution_percentage = width, height, 100
    render.image_settings.file_format, render.image_settings.color_mode = "PNG", "RGB"
    render.film_transparent, render.use_file_extension, render.filepath = False, False, path
    try:
        said = rigs.take()  # which sees to it that a picture came of it, also where the graphics card is full
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
    if said:
        print(said)
