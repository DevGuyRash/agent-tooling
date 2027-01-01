"""Light that covers nothing. A flame, a halo or a hologram adds to what's behind it, and a picture with a see-through ground has no place for that: it says how much of each
dot is covered, and that's nothing."""
from pathlib import Path
import tempfile

import bpy
import numpy as np

from measure import nodes_behind
import picture


def adds(material):
    """Whether it may glow and let through what's behind it, both at once."""
    lit = clear = False
    for node in nodes_behind(material.node_tree):
        given = lambda name: (socket := node.inputs.get(name)) and (socket.is_linked or socket.default_value)
        through = node.inputs.get("Alpha") if node.type == "BSDF_PRINCIPLED" else None
        lit = lit or node.type in ("EMISSION", "PRINCIPLED_VOLUME") or node.type == "BSDF_PRINCIPLED" and bool(given("Emission Strength"))
        clear = clear or node.type in ("BSDF_TRANSPARENT", "PRINCIPLED_VOLUME") or bool(through and (through.is_linked or through.default_value < 1)) or node.type == "OUTPUT_MATERIAL" and node.inputs["Volume"].is_linked
    return lit and clear


def blend():
    """The renderer of the graphics card throws away what covers nothing, unless it's told to blend it."""
    for material in bpy.data.materials:
        if not material.library and any(node.type == "ADD_SHADER" for node in nodes_behind(material.node_tree)) and adds(material):
            material.surface_render_method = "BLENDED"


def keep(path):
    """After a picture with a see-through ground. Where it holds more light than it covers, it covers as much as it's bright. Laid on black, it's then what was there to be seen,
    and no ground takes the light away."""
    scene = bpy.context.scene
    kind = scene.render.image_settings
    if not scene.render.film_transparent or (kind.file_format, kind.color_mode) != ("PNG", "RGBA") or not any(map(adds, bpy.data.materials)):
        return
    with tempfile.TemporaryDirectory(dir=Path(path).parent, prefix="glow-") as folder:
        raw, shown = Path(folder, "light.exr"), Path(folder, "shown.png")
        kept = kind.file_format, kind.color_mode, kind.color_depth
        kind.file_format, kind.color_mode, kind.color_depth = "OPEN_EXR", "RGBA", "32"
        try:
            bpy.data.images["Render Result"].save_render(str(raw), scene=scene)
        finally:
            kind.file_format, kind.color_mode, kind.color_depth = kept
        light = bpy.data.images.load(str(raw))
        dots = np.empty(len(light.pixels), np.float32)
        light.pixels.foreach_get(dots)
        dots = dots.reshape(-1, 4)
        more = dots[:, :3].max(1) > dots[:, 3] + 1e-3
        if more.any():
            dots[:, 3] = 1
            light.pixels.foreach_set(dots.ravel())
            light.save_render(str(shown), scene=scene)  # as a screen shows it, on black
            more = more.reshape(light.size[1], light.size[0])[::-1]
        bpy.data.images.remove(light)
        if not more.any():
            return
        whole, lit = picture.load(path), picture.load(shown)[..., :3][more]
        cover = np.maximum(whole[..., 3][more], lit.max(1))[:, None]
        whole[more] = np.concatenate([lit / np.maximum(cover, 1e-6), cover], 1)
        picture.save(whole, path)
