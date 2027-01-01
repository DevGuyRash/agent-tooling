"""Light that covers nothing. A flame, a halo or a hologram adds to what's behind it, and a picture with a see-through ground has no place for that: it says how much of each
dot is covered, and that's nothing."""
from pathlib import Path
import tempfile

import bpy
import numpy as np

from measure import nodes_behind
import picture

LIT = {"EMISSION": ("Color", "Strength"), "BSDF_PRINCIPLED": ("Emission Color", "Emission Strength"), "PRINCIPLED_VOLUME": (), "VOLUME_COEFFICIENTS": ()}  # what has to be more than nothing for each to glow


def _given(socket):
    """Whether something may come out of it."""
    value = socket.default_value
    return socket.is_linked or bool(any(value[:3]) if hasattr(value, "__len__") else value)


def _adds(material):
    """Whether it may glow and let through what's behind it, both at once."""
    nodes = list(nodes_behind(material.node_tree))
    lit = any(node.type in LIT and all(_given(node.inputs[name]) for name in LIT[node.type]) for node in nodes)
    return lit and any(
        node.type == "BSDF_TRANSPARENT"
        or node.type == "OUTPUT_MATERIAL" and node.inputs["Volume"].is_linked
        or node.type == "BSDF_PRINCIPLED" and (node.inputs["Alpha"].is_linked or node.inputs["Alpha"].default_value < 1)
        for node in nodes
    )


def adding():
    """The materials in use that do."""
    return [material for material in {slot.material for ob in bpy.data.objects if ob.users for slot in ob.material_slots} if material and _adds(material)]


def blend(materials):
    """The renderer of the graphics card throws away what covers nothing, unless it's told to blend it."""
    for material in materials:
        if any(node.type == "ADD_SHADER" for node in nodes_behind(material.node_tree)) and material.surface_render_method != "BLENDED":
            material.surface_render_method = "BLENDED"


def keep(path):
    """After a picture with a see-through ground. Where it holds more light than it covers, it covers as much as it's bright. Laid on black, it's then what was there to be seen,
    and no ground takes the light away."""
    scene = bpy.context.scene
    kind = scene.render.image_settings
    if not scene.render.film_transparent or (kind.file_format, kind.color_mode) != ("PNG", "RGBA"):
        return
    with tempfile.TemporaryDirectory(dir=Path(path).parent, prefix="glow-") as folder:
        raw, shown = Path(folder, "light.exr"), Path(folder, "shown.png")
        kept = kind.file_format, kind.color_mode, kind.color_depth
        kind.file_format, kind.color_mode, kind.color_depth = "OPEN_EXR", "RGBA", "32"
        try:
            next(image for image in bpy.data.images if image.type == "RENDER_RESULT").save_render(str(raw), scene=scene)
        finally:
            kind.file_format, kind.color_mode, kind.color_depth = kept
        light = bpy.data.images.load(str(raw))
        try:
            dots = np.empty(len(light.pixels), np.float32)
            light.pixels.foreach_get(dots)
            dots = dots.reshape(light.size[1], light.size[0], 4)
            bright, cover = dots[..., :3].max(2), dots[..., 3].copy()
            share = np.clip((bright - cover) / np.maximum(3 * cover, 1e-4), 0, 1)[::-1, :, None]  # by and by, or a light that fades would end at a line
            if not share.any():
                return
            dots[..., 3] = 1
            light.pixels.foreach_set(dots.ravel())
            light.save_render(str(shown), scene=scene)  # as a screen shows it, on black
        finally:
            bpy.data.images.remove(light)
        whole, lit = picture.load(path), picture.load(shown)[..., :3]
    cover = whole[..., 3:]
    more = np.maximum(cover, cover + share * (lit.max(2, keepdims=True) - cover))
    seen = whole[..., :3] * cover * (1 - share) + lit * share
    picture.save(np.where(share > 0, np.concatenate([seen / np.maximum(more, 1e-6), more], 2), whole), path, deep=kind.color_depth == "16")
