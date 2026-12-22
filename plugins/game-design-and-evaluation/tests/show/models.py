"""Two boxes of a known size: one red all over, one blue on the side it calls its front."""

import math
from pathlib import Path
import sys

import bpy

out = Path(sys.argv[-1])


def paint(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    return m


def box(name, size, turned=0, **clips):
    """Twelve triangles standing on the ground, with a blue front so that it's clear which way it faces. clips: how high it hops in each."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2))
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    for color in (paint("Red", (0.8, 0.02, 0.02)), paint("Blue", (0.02, 0.05, 0.9))):
        ob.data.materials.append(color)
    for face in ob.data.polygons:
        face.material_index = int(face.normal.y < -0.5)
    ob.rotation_euler.z = math.radians(turned)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for clip, height in clips.items():
        moves = ob.animation_data_create()
        moves.action = None
        for frame, share in (1, 0), (12, 1), (24, 0):
            ob.location.z = size[2] / 2 + height * share
            ob.keyframe_insert("location", frame=frame)
        moves.action.name = clip
        track = moves.nla_tracks.new()
        track.name = clip
        track.strips.new(clip, 1, moves.action)
        moves.action = None
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")


green = bpy.data.images.new("Green", 2300, 1150)
green.generated_color = (0, 0.9, 0.1, 1)
green.filepath_raw, green.file_format = str(out / "Green.png"), "PNG"
green.save()

box("Crate", (0.8, 1.2, 1.5))
box("Turned", (0.8, 1.2, 1.5), 90)
box("Hopper", (0.8, 1.2, 1.5), Hop=0.5, Jump=0.1)
box("Jumper", (0.8, 1.2, 1.5), Hop=0.1, Jump=0.5)

# Two pieces that tell one place for the camera from another: a grey block one metre each way with a yellow top and a magenta
# underside, and a smaller cyan block standing in front of it.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
block = bpy.context.object
block.name = "sign"
for color in (paint("Grey", (0.5, 0.5, 0.5)), paint("Yellow", (0.9, 0.85, 0.02)), paint("Magenta", (0.9, 0.02, 0.9))):
    block.data.materials.append(color)
for face in block.data.polygons:
    face.material_index = 1 if face.normal.z > 0.5 else 2 if face.normal.z < -0.5 else 0
bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, -1.2, 0.25))
bpy.context.object.name = "sign front"
bpy.context.object.data.materials.append(paint("Cyan", (0.02, 0.8, 0.9)))
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Signs.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "Signs.glb"), export_format="GLB")

# A figure far taller than it is deep, with something held out in front of its middle. And a block that nobody gave a material.
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, size, place in ("body", (0.4, 0.15, 1.8), (0, 0, 0.9)), ("held out", (0.2, 0.15, 0.4), (0, -0.15, 0.9)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=place)
    bpy.context.object.name, bpy.context.object.scale = name, size
    bpy.context.object.data.materials.append(paint("Grey", (0.5, 0.5, 0.5)))
bpy.ops.export_scene.gltf(filepath=str(out / "Tall.glb"), export_format="GLB")
# And an animal's proportions: far longer than it is wide, with its upper half set back from its front.
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, size, place in ("lower", (0.2, 1.4, 0.3), (0, 0, 0.15)), ("upper", (0.2, 0.8, 0.3), (0, 0, 0.45)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=place)
    bpy.context.object.name, bpy.context.object.scale = name, size
    bpy.context.object.data.materials.append(paint("Grey", (0.5, 0.5, 0.5)))
bpy.ops.export_scene.gltf(filepath=str(out / "Long.glb"), export_format="GLB")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
bpy.ops.export_scene.gltf(filepath=str(out / "Bare.glb"), export_format="GLB")

# A ball of 81,920 triangles: so many that a picture of them has to come close to tell them apart.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=0.5, location=(0, 0, 0.5))
bpy.context.object.name = "Dense"
bpy.context.object.data.materials.append(paint("Grey", (0.5, 0.5, 0.5)))
bpy.ops.export_scene.gltf(filepath=str(out / "Dense.glb"), export_format="GLB")

for name, hue in ("Red yard", (0.8, 0.02, 0.02)), ("Blue yard", (0.02, 0.05, 0.9)):  # a place 30 m across, and what a copy of it in another colour would be
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k in range(9):
        bpy.ops.mesh.primitive_cube_add(size=8, location=(k % 3 * 11 - 11, k // 3 * 11 - 11, 4))
        bpy.context.object.data.materials.append(paint(name, hue))
    if name == "Red yard":
        bpy.ops.object.camera_add(location=(0, -60, 8), rotation=(math.pi / 2, 0, 0))
        bpy.context.scene.camera = bpy.context.object
        bpy.ops.object.light_add(type="SUN", rotation=(0.9, 0, 0.3))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")

for name, bricks in ("Heavy", 40), ("Heavier", 48):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k in range(bricks):  # a wall of bricks nobody joined, and a camera that looks at it
        bpy.ops.mesh.primitive_cube_add(size=0.19, location=(k % 8 * 0.2, 0, k // 8 * 0.2 + 0.1))
        bpy.context.object.data.materials.append(paint(f"Brick {k}", (0.4 + k / 100, 0.1, 0.05)))
    bpy.ops.object.camera_add(location=(0.7, -4, 0.5), rotation=(math.pi / 2, 0, 0))
    bpy.context.scene.camera = bpy.context.object
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{name}.blend"))
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")
