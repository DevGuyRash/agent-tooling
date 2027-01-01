"""Make a bare box with a buried ball and several different ways to name one face. Or read the two columns of pictures with Blender."""

import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiles import tiles


def build(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=2)
    box = bpy.context.object
    box.name = "Case"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Bare.blend"))
    for name in ("Stone", "Badge"):
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (1, 0, 0, 1)
        box.data.materials.append(material)
    front = next(face for face in box.data.polygons if face.normal.y < -0.9)
    front.material_index = 1
    box.vertex_groups.new(name="Face, centre").add(list(front.vertices), 0.25, "REPLACE")
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    rig.data.bones[0].name = "Cap"
    top = next(face for face in box.data.polygons if face.normal.z > 0.9)
    box.vertex_groups.new(name="Cap").add(list(top.vertices), 1, "REPLACE")
    box.modifiers.new("Lift", "ARMATURE").object = rig
    scene = bpy.context.scene
    scene.render.fps, scene.frame_start, scene.frame_end = 24, 1, 25
    cap = rig.pose.bones["Cap"]
    for frame, x in ((1, 0), (25, 0.5)):
        cap.location.x = x
        cap.keyframe_insert(data_path="location", frame=frame)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Case.blend"))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3)
    ball = bpy.context.object
    ball.name = "Secret"
    bpy.ops.object.shade_smooth()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Closed.blend"))
    for name, x in (("West", -1.2), ("East", 1.2)):
        bpy.ops.mesh.primitive_cube_add(size=0.4, location=(x, 0, 0))
        bpy.context.object.name = name
    bpy.ops.mesh.primitive_cube_add(size=5)
    bpy.context.object.name = "Cover"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Joins.blend"))

    # The plate casts a shadow over the entire pin in the studio's usual light.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.5))
    bpy.context.object.name = "Pin"
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    bpy.context.object.name = "Plate"
    bpy.context.object.dimensions = (10, 10, 1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Pin.blend"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, x in (("Seed", 0), ("Link", 1), ("End", 2), ("Loose", 3.02), ("Nearly", 4.0215)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0))
        bpy.context.object.name = name
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Chain.blend"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    locks = bpy.data.collections.new("Locks")
    tips = bpy.data.collections.new("Tips")
    scene.collection.children.link(locks)
    locks.children.link(tips)
    bpy.ops.object.empty_add()
    root = bpy.context.object
    root.name = "Ribbon"
    for x, name in enumerate(("Ear", "strand_1", "strand_2", "Bow", "Knot")):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, 0, 0))
        cube = bpy.context.object
        cube.name = name
        if x in (1, 2):
            cube.parent = root
            (locks if x == 1 else tips).objects.link(cube)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Braid.blend"))
    long_body(out)
    awkward(out)


def awkward(out):
    """Ordinary models that a close-up could get wrong."""
    def block(name, size, at):
        bpy.ops.mesh.primitive_cube_add(size=size, location=at)
        bpy.context.object.name = name
        return bpy.context.object

    # Turned under a stretched parent. From above it's a diamond four times as wide as high.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.object.empty_add()
    root = bpy.context.object
    root.scale = 4, 1, 1
    handle = block("Handle", 1, (0, 0, 0))
    handle.rotation_euler.z = np.pi / 4
    handle.parent = root
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Slant.blend"))
    handle["look name"] = "not one of ours"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Odd.blend"))

    # Small, at the height of a head and beside the middle, and one far out. All of a block can be seen from around it.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    block("Tooth", .02, (.05, -.1, 1.65))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Tooth.blend"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    block("Crate", .1, (20, 30, 1))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Crate.blend"))

    # Blender hands out a curve with a thickness twice, and what it hands out for a mesh once.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.curve.primitive_bezier_curve_add()
    cable = bpy.context.object
    cable.name, cable.data.bevel_depth = "Cable", .1
    bpy.ops.object.text_add(location=(0, 0, .05))
    word = bpy.context.object
    word.name, word.data.extrude = "Word", .1
    block("Hook", .5, (1, 0, 0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Cable.blend"))

    # The button hangs 4 cm over the skin, whatever else is in the scene.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    block("Skin", .1, (0, 0, 0))
    block("Button", .02, (0, 0, .1))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Button.blend"))
    block("Hill", 1, (100, 0, 0))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Button far.blend"))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    block("Base", 1, (0, 0, 0))
    for i in range(6):
        block(f"Bolt{i}", .03, (.05 * (i % 3), .05 * (i // 3), .515))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Bolts.blend"))

    # Two faces share an edge, and one of them is turned inside out.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Square")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2), (0, 3, 2)])
    for i, name in enumerate(("Left", "Right")):
        mesh.materials.append(bpy.data.materials.new(name))
        mesh.polygons[i].material_index = i
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Square", mesh))
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Flipped.blend"))


def long_body(out):
    """An ear rising from a continuous skin. Its neighbours include two faces hundreds of times as long as the ear."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def add(name, data):
        ob = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def surface(name, points, faces):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        return add(name, mesh)

    points = [(x, y, 0) for x in (-103, -.25, .25, 103) for y in (-.4, .4)]
    points += [(-.12, -.12, .8), (-.12, .12, .8), (.09, -.12, .89), (.09, .12, .89)]
    skin = surface("Skin", points, [(0, 2, 3, 1), (4, 6, 7, 5), (2, 4, 10, 8), (4, 5, 11, 10),
                                    (5, 3, 9, 11), (3, 2, 8, 9), (8, 10, 11, 9)])
    for name in ("Body", "Ear"):
        skin.data.materials.append(bpy.data.materials.new(name))
    for face in list(skin.data.polygons)[2:]:
        face.material_index = 1
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Skin.blend"))

    roots = [(i / 10, y) for i in range(-1020, 1021) for y in (-.34, .34)]
    points = [(x + dx, y, z) for x, y in roots for dx, z in ((-.04, -.01), (.04, -.01), (.13, .54))]
    strips = surface("Strips", points, [(i, i+1, i+2) for i in range(0, len(points), 3)])
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Strips.blend"))
    bpy.data.objects.remove(strips, do_unlink=True)

    curves = bpy.data.hair_curves.new("Coat")
    curves.add_curves([2] * len(roots))
    paths = [(x + dx, y, z) for x, y in roots for dx, z in ((0, -.01), (.13, .54))]
    curves.position_data.foreach_set("vector", np.asarray(paths, np.float32).ravel())
    radii = curves.attributes.new("radius", "FLOAT", "POINT")
    radii.data.foreach_set("value", np.tile(np.array([.03, .005], np.float32), len(roots)))
    coat = add("Coat", curves)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Fur.blend"))
    bpy.data.objects.remove(coat, do_unlink=True)

    for row, y in enumerate((-.35, .15)):
        scale = surface(f"Scale{row}", [(0, y, -.01), (.1, y, .23), (0, y+.2, .12), (-.09, y, .14)], [(0, 1, 2, 3)])
        scale.location.x = -102.4 + row * .1
        repeat = scale.modifiers.new("Repeat", "ARRAY")
        repeat.use_relative_offset = False
        repeat.use_constant_offset = True
        repeat.constant_offset_displace = (.2, 0, 0)
        repeat.count = 1025
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Scales.blend"))


def read(folder):
    for page in json.loads((folder / "part.json").read_text())["pictures"]:
        taken = [dots for _, dots in tiles(folder / page["file"])]
        for row, alone, there in zip(page["rows"], taken[::2], taken[1::2]):
            r, g, b = there.transpose(2, 0, 1)
            blue = (b > r + 0.1) & (np.abs(there - there[2, 2]).max(2) > 0.04)  # the backdrop can be a little blue too
            gold = (r > 0.95) & (g > 0.45) & (b < 0.4)
            grey = (np.ptp(there, axis=2) < 0.06) & (g > 0.36)
            bounds = {}
            if row["view"].startswith(("Patch", "Across")):
                # Locate the same silhouette under the gold outline on the right.
                clay = np.max(np.abs(alone - alone[5, 5]), axis=2) > .04
                for key, mask in (("clay", clay), ("outline", gold), ("both", clay | blue)):
                    y, x = np.where(mask)
                    if len(x):
                        bounds[key] = [float(at) / len(there) for at in (x.min(), y.min(), x.max() + 1, y.max() + 1)]
            y, x = np.where(np.max(np.abs(alone - alone[5, 5]), axis=2) > .04)
            shape = float(np.ptp(x) / np.ptp(y)) if len(x) and np.ptp(y) else None  # how wide the part alone is, for its height
            print("PAIR", json.dumps(dict(view=row["view"], shape=shape, spread=float(alone.std((0, 1)).max()), gold=int(gold.sum()), lit=float(grey.mean()),
                                          bounds=bounds,
                                          warm=float((r > g + .4).mean()), centre=float(g[len(g) // 3 : -len(g) // 3, len(g) // 3 : -len(g) // 3].mean()),
                                          blue=float(blue.mean()), red=float((alone[..., 0] > alone[..., 2] + 0.5).mean()))))


where = Path(sys.argv[-1])
if (where / "part.json").exists():
    read(where)
else:
    build(where)
