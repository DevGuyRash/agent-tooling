"""A body on two feet with a knob on its nose and a tail, photographed from the front and from its left, and the places in both pictures that sight.py asks for. Then the same thing four
times more: with a tail that's too short, with the knob too low, somewhere else as a whole, and right again beside a picture that has no plain background.

As thing.py read PICTURE it tells of a picture that was made: how large it is, and where in each third of each row its dots are red, blue or yellow, or nearly."""

import json
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

EYES = {"front": ((0, -2, 0.2), 60), "left": ((2, 0, 0.2), 60)}
MARKS = {
    "nose": (0, -0.2, 0.2), "tail": (0, 0.24, 0.2), "crown": (0, 0, 0.3), "side": (0.1, 0, 0.2), "other": (-0.1, 0, 0.2),
    "toe": (0.05, -0.1, 0), "toe2": (-0.05, -0.1, 0), "heel": (0.05, 0.1, 0), "heel2": (-0.05, 0.1, 0),
}


def build(tail=0.2, knob=0.2, away=0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    grey = bpy.data.materials.new("Grey")
    grey.diffuse_color = 0.2, 0.2, 0.2, 1
    grey.use_nodes = True
    next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = 0.2, 0.2, 0.2, 1
    for name, at, size in (
        ("Body", (0, 0, 0.2), (0.1, 0.15, 0.1)), ("Knob", (0, -0.17, knob), (0.03, 0.03, 0.03)), ("Tail", (0, tail, 0.2), (0.03, 0.04, 0.03)),
        ("Foot.L", (0.05, 0, 0.06), (0.03, 0.1, 0.06)), ("Foot.R", (-0.05, 0, 0.06), (0.03, 0.1, 0.06)),
    ):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(at[0], at[1] + away, at[2]), scale=size)
        bpy.ops.object.shade_smooth()
        ob = bpy.context.object
        ob.name = name
        ob.data.materials.append(grey)


def photograph(folder):
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 4, False
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("White")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = 0.8, 0.8, 0.8, 1
    scene.render.resolution_x, scene.render.resolution_y = 480, 400
    lines = [f"view {name} = {name}.png" for name in EYES]
    lines += [f"point {name} {' '.join(f'={v}' for v in at)}" for name, at in MARKS.items()]
    for name, (at, lens) in EYES.items():
        eye = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        scene.collection.objects.link(eye)
        eye.location, eye.data.lens = at, lens
        eye.rotation_euler = (Vector((0, 0, 0.16)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        scene.camera = eye
        scene.render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        for mark, place in MARKS.items():
            seen = world_to_camera_view(scene, eye, Vector(place))
            lines.append(f"{name} {mark} {seen.x * 480:.2f} {400 - seen.y * 400:.2f}")
    (folder / "points.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def busy(folder):
    """The front again, on a background full of colour."""
    picture = bpy.data.images.load(str(folder / "front.png"))
    dots = np.array(picture.pixels[:]).reshape(400, 480, 4)
    y, x = np.mgrid[:400, :480]
    dots[..., 0] = np.where(dots[..., 0] > 0.6, (x // 7 * 5 + y // 9 * 3) % 11 / 11, dots[..., 0])
    picture.pixels = dots.ravel()
    picture.filepath_raw, picture.file_format = str(folder / "busy.png"), "PNG"
    picture.save()


def read(path):
    picture = bpy.data.images.load(path)
    wide, tall = picture.size
    dots = np.array(picture.pixels[:]).reshape(tall, wide, 4)[::-1, :, :3]
    r, g, b = dots.transpose(2, 0, 1)
    third = wide // 3
    out = {"size": [wide, tall]}
    for name, those in ("red", (r > 0.9) & (g < 0.3) & (b < 0.3)), ("blue", (b > 0.9) & (r < 0.2)), ("yellow", (r - b > 0.35) & (g - b > 0.25)):
        out[name] = [int(those[:, k * third : (k + 1) * third].sum()) for k in range(3)]
    for name, more, less in ("reddish", r, b), ("bluish", b, r):
        out[name] = [int((more - less > 0.15)[:, k * third : (k + 1) * third].sum()) for k in range(3)]
    print("READ " + json.dumps(out))


def plate(folder):
    """A tilted plate with a low bump on its left half and a dent as deep on its right."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=80, size=1, rotation=(0.9, 0, 0))
    ob = bpy.context.object
    ob.scale = 0.4, 0.2, 1
    for corner in ob.data.vertices:
        x, y = corner.co.x * 0.4, corner.co.y * 0.2
        corner.co.z = 0.006 * sum(way * np.exp(-((x - at) ** 2 + y**2) / 0.02**2) for way, at in ((1, -0.13), (-1, 0.13)))
    ob.name = "Plate"
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "Plate.blend"))


words = sys.argv[sys.argv.index("--") + 1 :]
if words[0] == "read":
    read(words[1])
else:
    folder = Path(words[0])
    build()
    photograph(folder)
    busy(folder)
    plate(folder)
    for name, how in ("Right", {}), ("Short", {"tail": 0.17}), ("Low", {"knob": 0.17}), ("Moved", {"away": 0.04}), ("Gone", {"away": 5.0}):
        build(**how)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"{name}.blend"))
