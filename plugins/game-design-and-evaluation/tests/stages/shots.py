"""Takes a toy in every coat, every shape and every way of drawing, and prints what comes out as JSON: {the picture: {left, right: the colour at the middle of either block, covered: how
much of the picture isn't see-through, wide: how far across that goes, still: how much one dot differs from the next, soft: how much is half see-through, gold: how much redder than blue the reddest dot is, stands: how many of its blocks are in the scene}}. And of its shade in two lights: {dark: how much of the ground it covers at the most, coloured: how strong a colour it lays over that}.
And of a ball whose layout has no cut and a box that has no layout: {covered, patches: how many the page speaks of, squares: the colour that the checker gives the box, own, clay: that of a red box which is only a copy, by itself and in clay}.

The toy is the one of checks/toy.py, seen straight from the front."""
import json
from pathlib import Path
import sys
import tempfile

import bpy
import numpy as np

KIT, SKINS = sys.argv[-2], json.loads(sys.argv[-1])
sys.path[:0] = KIT, str(Path(__file__).parent)
from checks.toy import toy  # noqa: E402
from photo import Shot, coats, shapes, skins, stages  # noqa: E402
from photo.reading import Opened  # noqa: E402
from photo.taking import Set  # noqa: E402

FRONT, BLOCKS = (-1.6, -0.1, 1.6, 1.5), ((-0.75, 0.5), (0.75, 0.5))  # what a picture holds, and where on it the middle of either block is
ACROSS, FOOT, SIDE = coats.sheet_beside((-1.25, 0.0, 1.25, 1.0))  # where its skin hangs beside it, and the quarters of that which the blocks lie on
BESIDE, QUARTERS = (-1.6, -0.1, ACROSS + SIDE + 0.1, FOOT + SIDE + 0.1), tuple((ACROSS + share * SIDE, FOOT + share * SIDE) for share in (0.25, 0.75))


def read(path):
    image = bpy.data.images.load(str(path))
    dots = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(dots)
    dots = dots.reshape(image.size[1], image.size[0], 4)
    bpy.data.images.remove(image)
    return dots


def measured(path, frame, spots):
    dots = read(path)
    tall, wide = dots.shape[:2]
    colours = []
    for x, z in spots:
        across, down = int((x - frame[0]) / (frame[2] - frame[0]) * wide), int((z - frame[1]) / (frame[3] - frame[1]) * tall)
        colours.append([round(float(value), 4) for value in dots[down - 2 : down + 3, across - 2 : across + 3, :3].mean((0, 1))])
    solid = dots[..., 3] > 0.5
    across = np.flatnonzero(solid.any(0))
    a, b = dots[:, :-1, :3][solid[:, :-1] & solid[:, 1:]], dots[:, 1:, :3][solid[:, :-1] & solid[:, 1:]]
    return dict(left=colours[0], right=colours[1], covered=round(float(solid.mean()), 4), wide=round(float(np.ptp(across)) / wide, 4) if len(across) else 0.0,
                still=round(float(np.abs(a - b).mean()), 5) if len(a) else 0.0, soft=round(float(((dots[..., 3] > 0.1) & (dots[..., 3] < 0.9)).mean()), 4), gold=round(float((dots[..., 0] - dots[..., 2])[solid].max(initial=0)), 4))


def uncut(folder):
    """What comes of a ball that lies on its sheet in one piece, front over back, so that nothing had to be cut, of a box on its right that has no layout at all, and of a red box on its
    left that's only a copy of one kept elsewhere."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.5, location=(0, 0, 0.5), subdivisions=3)
    mesh = bpy.context.object.data
    for loop, spot in zip(mesh.loops, mesh.uv_layers.active.uv):
        x, _, z = mesh.vertices[loop.vertex_index].co
        spot.vector = x + 0.5, z + 0.5
    bpy.ops.mesh.primitive_cube_add(size=0.4, location=(1.0, 0, 0.2), calc_uvs=False)
    bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0, 0, 0.2))
    kept, red = bpy.context.object, bpy.data.materials.new("Red")
    red.use_nodes = True
    next(node for node in red.node_tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = 0.8, 0.02, 0.02, 1
    kept.data.materials.append(red)
    shelf = bpy.data.collections.new("Shelf")
    shelf.objects.link(kept)
    bpy.context.scene.collection.objects.unlink(kept)
    copy = bpy.data.objects.new("Copy", None)
    copy.instance_type, copy.instance_collection, copy.location = "COLLECTION", shelf, (-1.0, 0, 0)
    bpy.context.scene.collection.objects.link(copy)
    ball, seen = str(Path(folder, "Ball.blend")), {}
    bpy.ops.wm.save_as_mainfile(filepath=ball)
    model = Opened(ball)
    room = Set(model, "draft", "cpu")
    for skin, much in ("unwrapped", 0.5), ("checker", 0.0), ("own", 0.0), ("clay", 0.0):
        room.take(Shot(ball, frame=BESIDE, skin=skin, much=much), (320, 160), str(Path(folder, "ball.png")))
        seen[skin] = measured(Path(folder, "ball.png"), BESIDE, ((-1.0, 0.2), (1.0, 0.2)))
    return dict(covered=seen["unwrapped"]["covered"], patches=stages.maps(model)["seams"], squares=seen["checker"]["right"], own=seen["own"]["left"], clay=seen["clay"]["left"])


def fence(folder):
    """How many colours the bars of a fence have, and how many of them get another one where the last digit of everything is another, as it is on another computer."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for i in range(12):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0.1 * i, 0, 0.5), scale=(0.02, 0.02, 1))
    file, dice, worn = str(Path(folder, "Fence.blend")), np.random.default_rng(3), []
    bpy.ops.wm.save_as_mainfile(filepath=file)
    room = Set(Opened(file), "draft", "cpu")
    room.take(Shot(file, frame=(-1, -0.1, 1, 1.1), skin="pieces"), (32, 32), str(Path(folder, "fence.png")))
    body = room.wardrobe.body
    points = body.points.copy()
    for _ in range(5):
        worn.append([tuple(round(value, 4) for value in bar.data.attributes[shapes.PAINTED + "pieces"].data[0].color) for bar in body.objects])
        body.points = points * (1 + 4e-16 * dice.uniform(-1, 1, points.shape))
        skins.PAINTS["pieces"](room.wardrobe, body)
    return len(set(worn[0])), sum(len(set(bar)) > 1 for bar in zip(*worn))


with tempfile.TemporaryDirectory() as folder:
    toy(Path(folder, "Toy.blend"))
    model = Opened(str(Path(folder, "Toy.blend")))
    room, out = Set(model, "good", "cpu"), {}
    for asked in SKINS:
        skin, _, rest = asked.partition("|")
        made, _, rest = rest.partition("|")
        much, _, clip = rest.partition("|")
        frame, spots = (BESIDE, QUARTERS) if "unwrapped" in skin else (FRONT, BLOCKS)
        shot = Shot(model.path, frame=frame, far=12.0 if "sharp" in made else 0.0, skin=skin, made=made, much=float(much or 0), clip=clip, at=1.0 if clip else 0.0)
        room.take(shot, (round(160 * shot.shape), 160), str(Path(folder, "shot.png")))
        out[asked] = measured(Path(folder, "shot.png"), frame, spots)
        out[asked]["stands"] = sum(ob.name.startswith(("Left block", "Right block", "the body")) and not ob.hide_render for ob in bpy.context.scene.objects)
    for light in "", "light golden":
        room.take(Shot(model.path, 0.0, 20.0, FRONT, made=light), (240, 120), None, str(Path(folder, "shade.png")))
        cloud = read(Path(folder, "shade.png"))
        out["shade|" + light] = dict(dark=round(float(cloud[..., 3].max()), 4), coloured=round(float((np.ptp(cloud[..., :3], 2) * cloud[..., 3]).max()), 4))
    out["a layout without a cut"], out["a fence"] = uncut(folder), fence(folder)
    print("SHOTS" + json.dumps(out))
