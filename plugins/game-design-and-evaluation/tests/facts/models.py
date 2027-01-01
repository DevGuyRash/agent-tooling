"""Models so plain that every number about them can be worked out on paper. test_tools_facts.py has the numbers."""

import math
from pathlib import Path
import sys

import bpy
import numpy as np

out = Path(sys.argv[-1])


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def box(low, high):
    """The corners and the six outward faces of a box."""
    (a, b, c), (x, y, z) = low, high
    points = [(a, b, c), (x, b, c), (x, y, c), (a, y, c), (a, b, z), (x, b, z), (x, y, z), (a, y, z)]
    return points, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def ball(radius, at, around=64):
    """A ball of flat faces, whose size is that of a polyhedron and not quite that of a ball."""
    points = [(at[0], at[1], at[2] - radius)]
    for i in range(1, around // 2):
        lift = -math.pi / 2 + math.pi * i / (around // 2)
        points += [(at[0] + radius * math.cos(lift) * math.cos(math.tau * j / around), at[1] + radius * math.cos(lift) * math.sin(math.tau * j / around), at[2] + radius * math.sin(lift)) for j in range(around)]
    points.append((at[0], at[1], at[2] + radius))
    ring = lambda i, j: 1 + i * around + j % around
    faces = [(0, ring(0, j + 1), ring(0, j)) for j in range(around)]
    faces += [(ring(i, j), ring(i, j + 1), ring(i + 1, j + 1), ring(i + 1, j)) for i in range(around // 2 - 2) for j in range(around)]
    faces += [(len(points) - 1, ring(around // 2 - 2, j), ring(around // 2 - 2, j + 1)) for j in range(around)]
    return points, faces


def together(*shapes):
    points, faces = [], []
    for more, sides in shapes:
        faces += [tuple(i + len(points) for i in side) for side in sides]
        points += more
    return points, faces


def turned(shape):
    return shape[0], [side[::-1] for side in shape[1]]


def put(name, shape, at=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(shape[0], [], shape[1])
    ob = bpy.data.objects.new(name, mesh)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)
    return ob


def save(name, kinds=(".glb",), **options):
    for kind in kinds:
        if kind == ".glb":
            bpy.ops.export_scene.gltf(filepath=str(out / (name + kind)), export_format="GLB", **options)
        else:
            bpy.ops.wm.save_as_mainfile(filepath=str(out / (name + kind)))


def one(name, *shapes, kinds=(".glb",)):
    fresh()
    put(name, together(*shapes))
    save(name, kinds)


STONE = box((-0.5, -0.25, 0), (0.5, 0.25, 2))  # 1 m wide, half a metre deep and 2 m tall
one("Stone", STONE, kinds=(".glb", ".blend"))
fresh()
put("Stone", STONE)  # as every other program would hand it over
for kind, write in dict(obj=bpy.ops.wm.obj_export, ply=bpy.ops.wm.ply_export, stl=bpy.ops.wm.stl_export, fbx=bpy.ops.export_scene.fbx, usdc=bpy.ops.wm.usd_export).items():
    write(filepath=str(out / f"Stone.{kind}"))
bpy.ops.export_scene.gltf(filepath=str(out / "Stone apart.gltf"), export_format="GLTF_SEPARATE")
one("Trough", (STONE[0], [side for i, side in enumerate(STONE[1]) if i != 1]))  # without its top
one("Turned", turned(STONE))
one("Dented", (STONE[0], [side[::-1] if i == 2 else side for i, side in enumerate(STONE[1])]))  # its front faces inward
one("Finned", (STONE[0] + [(0.5, -1, 0), (0.5, -1, 2)], STONE[1] + [(1, 5, 9, 8)]))  # a sheet that stands on one of its edges
one("Doubled", STONE, (STONE[0], [STONE[1][2]]))  # its front once more in the same place
# Two that run through each other by a quarter of each, and a small one that stops 1 cm short of the second.
one("Heap", box((0, 0, 0), (1, 1, 1)), box((0.5, 0.5, 0), (1.5, 1.5, 1)), box((1.51, 0.6, 0.2), (1.61, 0.7, 0.3)))
one("Cross", ([(-1, 0, 0), (1, 0, 0), (0, 0, 2), (0, -1, 0.5), (0, 1, 0.5), (0, 0, 1.5)], [(0, 1, 2), (3, 4, 5)]))  # two triangles that cut each other
one("Nested", box((-1, -1, 0), (1, 1, 2)), box((-0.5, -0.5, 0.5), (0.5, 0.5, 1.5)))
one("Table", box((-1, -0.5, 0.9), (1, 0.5, 1)), *(box((x, y, 0), (x + 0.1, y + 0.1, 0.95)) for x in (-1, 0.9) for y in (-0.5, 0.4)))
one("Crane", box((-0.1, -0.1, 0), (0.1, 0.1, 1)), box((-0.1, -0.1, 1), (1.1, 0.1, 1.2)))  # all its weight hangs out to one side
one("Lifted", box((1, 2, 0.3), (1.2, 2.2, 0.5)))
one("Board", box((-0.5, -0.02, 0), (0.5, 0.02, 1)))
one("Ball", ball(1, (0, 0, 1)))
fresh()
put("Smooth", ball(1, (0, 0, 1))).data.shade_smooth()
save("Smooth")
one("One arm", STONE, box((0.5, -0.05, 1), (1.5, 0.05, 1.1)))
fresh()
first = put("Post", box((0, 0, 0), (0.1, 0.1, 1)))
for i in 1, 2:
    again = first.copy()
    again.location.x = i
    bpy.context.scene.collection.objects.link(again)
put("Rail", box((0, 0, 1), (2.1, 0.1, 1.1)))
save("Fence")
fresh()
paint, spare = bpy.data.materials.new("Paint"), bpy.data.materials.new("Spare")
for i in range(6):
    first = put(f"Post {i}", STONE, (i * 2, 0, 0))
    first.data.materials.append(spare)
    first.data.materials.append(paint)
    for face in first.data.polygons:
        face.material_index = 1
    again = first.copy()
    again.name = f"Twin {i}"
    again.location.y = 2
    bpy.context.scene.collection.objects.link(again)
save("Pairs", (".blend",))
fresh()
put("Cube.004", (STONE[0] + [(3, 3, 3)] * 5, STONE[1]))
save("Loose", (".blend",))
fresh()
put("Mixed", ([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0), (100, 0, 0), (100, 0.001, 0), (3, 0, 0), (4, 0, 0), (5, 0, 0)], [(0, 1, 2, 3), (1, 4, 5, 2), (4, 6, 7), (8, 9, 10)]))
save("Mixed", (".blend",))
one("Stray", ball(0.5, (0, 0, 0.5)), box((-0.8, -0.1, 0), (-0.7, 0.1, 0.4)), box((1000, 0, 0), (1000.1, 0.1, 0.1)))  # somebody left a bit of it a kilometre away
one("Sizes", box((0, 0, 0), (1, 1, 1)), box((1.2, 0, 0), (1.5, 0.3, 0.3)), box((1.7, 0, 0), (1.75, 0.05, 0.05)))
one("Ell", box((0, 0, 0), (1, 1, 2)), box((1, 0, 0), (2, 1, 1)))
one("Crumbly", STONE, *(box((x, 0, 1), (x + 0.01, 0.01, 1.01)) for x in (0.6, 0.7, 0.8)), box((0.495, 0, 1), (0.505, 0.01, 1.01)))  # three that float and one that is stuck in
fresh()
put("Body", box((0, 0, 0), (1, 1, 1)))
put("Door", box((5, 0, 0), (5.2, 0.2, 0.2)))  # its turning point stayed at the middle of the scene
for name, scale, at in ("Tall", (1, 1, 2), 2), ("Large", (2, 2, 2), 4), ("Mirrored", (-1, 1, 1), 8):
    put(name, box((-0.2, -0.2, 0), (0.2, 0.2, 0.4)), (0, at, 0)).scale = scale
save("Parts apart")
fresh()
ob = put("Bracket", STONE)
ob.modifiers.new("round", "BEVEL").width = 0.01
ob.modifiers.new("other half", "MIRROR")
save("Unfinished", (".blend",))
fresh()
ob = put("Clay", STONE)
ob.modifiers.new("clay", "MULTIRES")
for _ in range(3):
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.multires_subdivide(modifier="clay")
save("Clay", (".blend",))


def sheet(across, along, lift):
    """A flat grid of so many squares, a metre each way, with every point lifted as told."""
    points = [(i / across, j / along, lift(i, j)) for j in range(along + 1) for i in range(across + 1)]
    return points, [(j * (across + 1) + i, j * (across + 1) + i + 1, (j + 1) * (across + 1) + i + 1, (j + 1) * (across + 1) + i) for j in range(along) for i in range(across)]


one("Grid", sheet(10, 10, lambda i, j: 0))
one("Grooved", sheet(500, 1, lambda i, j: i % 2 * math.tan(math.radians(20)) / 500))  # up and down by 20 degrees every 4 mm
cut = sheet(2, 2, lambda i, j: 0)
one("Halved", *(([(p[a], p[b], p[c]) for p in points], faces) for points, faces, (a, b, c) in (  # a cube whose faces are four squares each
    (cut[0], [side[::-1] for side in cut[1]], (0, 1, 2)), ([(x, y, 1) for x, y, _ in cut[0]], cut[1], (0, 1, 2)), (cut[0], cut[1], (0, 2, 1)), ([(x, y, 1) for x, y, _ in cut[0]], [side[::-1] for side in cut[1]], (0, 2, 1)),
    (cut[0], [side[::-1] for side in cut[1]], (2, 0, 1)), ([(x, y, 1) for x, y, _ in cut[0]], cut[1], (2, 0, 1)))))
fresh()
ring = [(math.cos(math.tau * i / 16), math.sin(math.tau * i / 16)) for i in range(16)]
put("Pipe", ([(x, y, z) for z in (0, 2) for x, y in ring], [(i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i) for i in range(16)])).data.shade_smooth()
save("Pipe")


# ---- and what they're painted with
def picture(name, wide, tall, dot, kind="sRGB"):
    """A picture from a function that says what each dot stores, counted from the lower left: red, green, blue and how solid it is, from 0 to 1."""
    image = bpy.data.images.new(name, wide, tall, alpha=True)
    image.colorspace_settings.name = kind
    image.pixels = [v for y in range(tall) for x in range(wide) for v in (*dot(x, y), 1)[:4]]
    image.pack()
    return image


def made_of(name, colour=(0.5, 0.5, 0.5), image=None, relief=None, both=True, alpha=None, **more):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    coat = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    coat.inputs["Base Color"].default_value = (*colour, 1)
    for what, value in more.items():
        coat.inputs[what.replace("_", " ")].default_value = value
    if image:
        look = nodes.new("ShaderNodeTexImage")
        look.image = image
        link(look.outputs["Color"], coat.inputs["Base Color"])
        if alpha == "picture":
            link(look.outputs["Alpha"], coat.inputs["Alpha"])
    if relief:
        look, turn = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeNormalMap")
        look.image = relief
        link(look.outputs["Color"], turn.inputs["Color"])
        link(turn.outputs["Normal"], coat.inputs["Normal"])
    material.use_backface_culling = not both
    return material


def lay(ob, corners):
    """Say where every corner of every face lies on a picture, face by face."""
    ob.data.uv_layers.new(name="UVMap").data.foreach_set("uv", [v for face in corners for corner in face for v in corner])


def card(at=0.0, wide=2.0, tall=1.0):
    """A sheet that faces the front, with its corners from the lower left on."""
    return [(at, 0, 0), (at + wide, 0, 0), (at + wide, 0, tall), (at, 0, tall)], [(0, 1, 2, 3)]


def rectangle(left, low, right, top, wide=256, tall=128):
    """Part of a picture by its dots, for the four corners of a card."""
    return [(left / wide, low / tall), (right / wide, low / tall), (right / wide, top / tall), (left / wide, top / tall)]


STRIPES = lambda x, y: (200 / 255, 40 / 255, 30 / 255) if x < 128 else (40 / 255, 160 / 255, 60 / 255) if x < 192 else (50 / 255, 80 / 255, 200 / 255)
WHOLE = rectangle(0, 0, 256, 128)
fresh()
slots = [3, 0, 4, 1] * 2  # the middle slot is unused, and two pictures are flat colours
ob = put("Swatches", together(*(card(3 * i) for i in range(len(slots)))))
lay(ob, [[(u * (slot + 1), v) for u, v in WHOLE] for slot in slots])
for i in range(5):
    dot = (lambda x, y: ((x + y) % 2,) * 3) if i % 2 else (lambda x, y: (1, 1, 1))
    ob.data.materials.append(made_of(f"Coat {i}", image=picture(f"Map {i}", 32, 32, dot)))
for face, slot in zip(ob.data.polygons, slots):
    face.material_index = slot
save("Swatches", (".blend",))

for name, shape, corners in (
    ("Painted", card(), [WHOLE]),  # 256 dots along 2 metres and 128 along 1
    ("Tiled", card(), [[(u * 4, v * 4) for u, v in WHOLE]]),
    ("Backward", card(), [[(1 - u, v) for u, v in WHOLE]]),
    ("Shared", together(card(), card(3)), [WHOLE, WHOLE]),
    ("Squeezed", card(), [rectangle(0, 0, 64, 128)]),  # 64 dots along 2 metres
    ("Close", together(card(), card(3)), [rectangle(10, 10, 60, 60), rectangle(63, 10, 113, 60)]),  # with 3 dots between them
    ("Unlaid", together(card(), card(3)), [WHOLE, [(0, 0)] * 4]),
):
    fresh()
    ob = put(name, shape)
    lay(ob, corners)
    ob.data.materials.append(made_of("Stripes", image=picture("stripes", 256, 128, STRIPES), Roughness=0.3))
    save(name)

# One sheet folded out of two patches that share an edge: once the colour runs on across it, and once it doesn't.
for name, second in ("Even seam", rectangle(20, 70, 60, 110)), ("Loud seam", rectangle(200, 10, 240, 50)):
    fresh()
    ob = put(name, ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (2, 0, 0), (2, 0, 1)], [(0, 1, 2, 3), (1, 4, 5, 2)]))
    lay(ob, [rectangle(20, 10, 60, 50), second])
    ob.data.materials.append(made_of("Stripes", image=picture("stripes", 256, 128, STRIPES)))
    save(name)

lean = math.radians(20)
wave = lambda x, y, way=1: (0.3 * math.cos(x / 9) * math.sin(y / 7), way * 0.3 * 9 / 7 * math.sin(x / 9) * math.cos(y / 7))  # the slopes of 2.7 sin(x / 9) sin(y / 7)
tipped = lambda x, y: tuple(v / 2 / math.sqrt(x * x + y * y + 1) + 0.5 for v in (-x, -y, 1))
for name, dot in ("Leaning", lambda x, y: (0.5 + 0.5 * math.sin(lean), 0.5, 0.5 + 0.5 * math.cos(lean))), ("Bumps", lambda x, y: tipped(*wave(x, y))), ("No relief", STRIPES):
    fresh()
    ob = put(name, card())
    lay(ob, [WHOLE])
    ob.data.materials.append(made_of("Relief", relief=picture("relief", 256, 128, dot, "Non-Color")))
    save(name)

# A normal map of four stripes: arrows that point straight inward, flat ones, ones that lean by 20 degrees and ones that are too short.
fresh()
ob = put("Bad bake", card())
lay(ob, [WHOLE])
stripes = (0.5, 0.5, 0), (0.5, 0.5, 1), (0.5 + 0.5 * math.sin(lean), 0.5, 0.5 + 0.5 * math.cos(lean)), (0.5, 0.5, 0.85)
ob.data.materials.append(made_of("Relief", relief=picture("relief", 256, 128, lambda x, y: stripes[x // 64], "Non-Color")))
save("Bad bake")
even_relief = lambda: made_of("Relief", relief=picture("relief", 256, 128, lambda x, y: (0.5, 0.5, 1), "Non-Color"))
fresh()
ob = put("Folded", ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (1, 1, 0), (1, 1, 1)], [(0, 1, 2, 3), (1, 4, 5, 2)]))  # two faces at a right angle in one patch
lay(ob, [rectangle(20, 10, 60, 50), rectangle(60, 10, 100, 50)])
ob.data.materials.append(even_relief())
save("Folded")
fresh()
ob = put("Boxed", box((0, 0, 0), (1, 1, 1)))  # every face a patch of its own
lay(ob, [rectangle(5 + 42 * i, 10, 45 + 42 * i, 50) for i in range(6)])
ob.data.materials.append(even_relief())
save("Boxed")
fresh()
ob = put("Margin", card(0, 1, 1))  # painted red and on past its rims by six dots, on black
lay(ob, [rectangle(64, 32, 128, 96)])
ob.data.materials.append(made_of("Paint", image=picture("paint", 256, 128, lambda x, y: (0.8, 0.1, 0.1) if 58 <= x < 134 and 26 <= y < 102 else (0, 0, 0))))
save("Margin")
fresh()
ob = put("All one colour", card(0, 1, 1))  # and one whose whole sheet is the colour it wears, so there's nothing to creep in
lay(ob, [rectangle(64, 32, 128, 96)])
ob.data.materials.append(made_of("Paint", image=picture("paint", 256, 128, lambda x, y: (0.8, 0.75, 0.2))))
save("All one colour")
fresh()
ob = put("Uneven", together(card(), card(3)))
lay(ob, [WHOLE, rectangle(0, 0, 64, 32)])
ob.data.materials.append(made_of("Stripes", image=picture("stripes", 256, 128, STRIPES)))
save("Uneven")
fresh()
ob = put("Confetti", together(card(), *(card(3 + i, 0.01, 0.01) for i in range(3))))
lay(ob, [WHOLE, *(rectangle(2 * i, 0, 2 * i + 1, 1) for i in range(3))])
ob.data.materials.append(made_of("Stripes", image=picture("stripes", 256, 128, STRIPES)))
save("Confetti")
for name, second in ("Two layouts", [rectangle(0, 0, 100, 100), rectangle(110, 0, 210, 100)]), ("Two that overlap", [WHOLE, WHOLE]):
    fresh()
    ob = put(name, together(card(), card(3)))
    lay(ob, [WHOLE, WHOLE])
    ob.data.uv_layers.new(name="Light").data.foreach_set("uv", [v for face in second for corner in face for v in corner])
    ob.data.materials.append(made_of("Stripes", image=picture("stripes", 256, 128, STRIPES)))
    save(name)


# A floor and a wall, a metre square both, that meet along one edge. Each lies on the picture so that it runs from left to right away from that edge.
def corner(name, colour, others, shade=True):
    fresh()
    ob = put(name, ([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1)], [(0, 1, 2, 3), (0, 3, 5, 4)]))
    lay(ob, [[(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 0), (0, 1), (1, 1), (1, 0)]])
    material = made_of(name, image=picture("paint", 64, 64, colour))
    nodes, link = material.node_tree.nodes, material.node_tree.links.new
    coat = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    look, split = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeSeparateColor")
    look.image = picture("others", 64, 64, others, "Non-Color")
    link(look.outputs["Color"], split.inputs[0])
    link(split.outputs["Green"], coat.inputs["Roughness"])
    link(split.outputs["Blue"], coat.inputs["Metallic"])
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    beside = nodes.new("ShaderNodeGroup")
    beside.node_tree = group
    link(split.outputs["Red"], beside.inputs["Occlusion"])
    ob.data.materials.append(material)
    save(name)


dull = lambda x, y: (0.2 if x < 32 else 0.8, 0.0 if y < 32 else 1.0)
corner("Corner", lambda x, y: (float(x >= 32),) * 3, lambda x, y: (x / 63, *dull(x, y)))
corner("Wrong shade", lambda x, y: (0.5,) * 3, lambda x, y: (1 - x / 63, *dull(x, y)))
corner("Plain shade", lambda x, y: (0.5,) * 3, lambda x, y: (1 if x > 8 else 0.7, *dull(x, y)))  # white on 6 of 7 places
fresh()
ob = put("Raised", card())
lay(ob, [WHOLE])
raised = made_of("Raised")
look = raised.node_tree.nodes.new("ShaderNodeTexImage")
look.image = picture("height", 64, 32, STRIPES, "Non-Color")
raised.node_tree.links.new(look.outputs["Color"], next(node for node in raised.node_tree.nodes if node.type == "OUTPUT_MATERIAL").inputs["Displacement"])
ob.data.materials.append(raised)
fur = bpy.data.hair_curves.new("Fur")
fur.add_curves([4] * 25)
bpy.context.scene.collection.objects.link(bpy.data.objects.new("Fur", fur))
save("Raised", (".blend",))
fresh()
ob = put("Sign", card())
lay(ob, [WHOLE])
sign = made_of("Sign", (0, 0, 0), Emission_Strength=1.0)
look = sign.node_tree.nodes.new("ShaderNodeTexImage")
look.image = picture("neon", 256, 128, lambda x, y: (float(x < 64), 0, 0))
sign.node_tree.links.new(look.outputs["Color"], next(node for node in sign.node_tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
ob.data.materials.append(sign)
save("Sign")

# Two faces of a cube for each of three materials, so each is a third of it.
grey = lambda of: (of / 255 / 12.92 if of <= 10 else ((of / 255 + 0.055) / 1.055) ** 2.4,) * 3
for name, three in (
    ("Metals", [dict(Metallic=0.0, Roughness=0.1), dict(Metallic=1.0, Roughness=0.5), dict(Metallic=0.5, Roughness=0.9)]),
    ("Odd greys", [dict(colour=grey(5)), dict(colour=grey(128)), dict(colour=grey(250))]),
    ("Lit", [dict(colour=(0, 0, 0), Emission_Color=(1, 0.5, 0, 1), Emission_Strength=2.0), dict(), dict(both=False)]),
    ("Panes", [dict(Alpha=0.4), dict(), dict()]),
    ("Iron", [dict(Metallic=1.0, colour=grey(100)), dict(Metallic=1.0, colour=grey(200)), dict(Coat_Weight=1.0)]),
):
    fresh()
    ob = put(name, box((-0.5, -0.5, 0), (0.5, 0.5, 1)))
    for i, options in enumerate(three):
        ob.data.materials.append(made_of(f"Kind {'abc'[i]}", **options))
    ob.data.polygons.foreach_set("material_index", [0, 0, 1, 2, 1, 2])
    save(name)
fresh()
ob = put("Snowy", box((-0.5, -0.5, 0), (0.5, 0.5, 1)))
for name, colour in ("Rock", (0, 0, 0)), ("Snow", (1, 1, 1)):
    ob.data.materials.append(made_of(name, colour))
ob.data.polygons.foreach_set("material_index", [0, 1, 0, 0, 0, 0])  # white on top and black everywhere else
save("Snowy")
fresh()
ob = put("Leaf", card())
lay(ob, [WHOLE])
leaf = made_of("Leaf", image=picture("leaf", 256, 128, lambda x, y: (0.1, 0.6, 0.1, float(x < 64))), alpha="picture")
ob.data.materials.append(leaf)
save("Leaf")
fresh()
ob = put("Loud", card())
lay(ob, [WHOLE])
ob.data.materials.append(made_of("Odd", image=picture("odd", 150, 131, STRIPES)))
save("Loud")
# Pictures of 512 by 512 dots made of waves of every length, as strong at each as at any other, which is about what photographs hold. One has nothing shorter than 8 dots, and
# so do all that were blown up from 128 by 128. In another every dot of 256 by 256 fills four.
def waves(size, finest):
    dice, across = np.random.default_rng(3), np.arange(size)
    return 0.5 + 0.03 * sum(np.cos(math.tau * (long * (math.cos(way) * across + math.sin(way) * across[:, None]) + start))
                            for k in range(finest, 6) for long, way, start in zip(dice.uniform(0.3, 0.5, 6) / 2**k, dice.uniform(0, math.tau, 6), dice.random(6)))


fine, soft, blocks = waves(512, 0), waves(512, 2), waves(256, 0).repeat(2, 0).repeat(2, 1)
for name, dot in ("Fine", lambda x, y: (fine[y, x],) * 3), ("Blown up", lambda x, y: (soft[y, x],) * 3), ("Blocky", lambda x, y: (blocks[y, x],) * 3):
    fresh()
    ob = put(name, card())
    lay(ob, [rectangle(0, 0, 512, 512, 512, 512)])
    ob.data.materials.append(made_of("Noise", image=picture("noise", 512, 512, dot)))
    save(name)
fresh()
ob = put("Coded", together(card(), card(3)))
ob.data.materials.append(made_of("Plain", (0.2, 0.2, 0.2)))
ob.data.materials.append(made_of("Clouds"))
tree = ob.data.materials[1].node_tree
tree.links.new(tree.nodes.new("ShaderNodeTexNoise").outputs["Color"], next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Base Color"])
ob.data.polygons.foreach_set("material_index", [0, 1])
save("Coded", (".blend",))
fresh()
ob = put("Brushed", card())  # painted on its corners, red on the left and black on the right
ob.data.color_attributes.new("Color", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 1])
brushed = made_of("Brushed")
tree, coat = brushed.node_tree, brushed.node_tree.nodes.new("ShaderNodeVertexColor")
coat.layer_name = "Color"
tree.links.new(coat.outputs["Color"], next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED").inputs["Base Color"])
ob.data.materials.append(brushed)
save("Brushed", (".glb", ".blend"))


# ---- and how they move, at 24 frames a second
def still():
    fresh()
    bpy.context.scene.render.fps, bpy.context.scene.frame_start, bpy.context.scene.frame_end = 24, 1, 25


def keys(ob, what, *rows, name="Go"):
    """Straight from one key to the next: the frame, then the value."""
    for frame, value in rows:
        setattr(ob, what, value)
        ob.keyframe_insert(what, frame=frame)
    action = ob.animation_data.action
    action.name = name
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation = "LINEAR"


BLOCK = box((-0.5, -0.5, 0), (0.5, 0.5, 1))
still()
keys(put("Slider", BLOCK), "location", (1, (0, 0, 0)), (25, (0, -2, 0)))  # two metres forward in a second
save("Slider")
still()
keys(put("Hopper", BLOCK), "location", (1, (0, 0, 0)), (13, (0, 0, 0.5)), (25, (0, 0, 0)))  # half a metre up and down again
save("Hopper")
still()
keys(put("Sinker", BLOCK), "location", (1, (0, 0, 0)), (13, (0, 0, -0.2)), (25, (0, 0, 0)))
save("Sinker")
still()
keys(put("Shrinker", BLOCK), "scale", (1, (1, 1, 1)), (25, (0.5, 0.5, 0.5)))
save("Shrinker")
still()
put("Chest", BLOCK)
lid = put("Lid", box((-0.5, -1, 0), (0.5, 0, 0.1)), (0, 0.5, 1))  # turns about its back edge, by a right angle
keys(lid, "rotation_euler", (1, (0, 0, 0)), (25, (-math.pi / 2, 0, 0)), name="Open")
save("Chest")
# Two feet that take turns: one goes back on the ground for half a second while the other comes forward through the air. In the second model the right one is slower.
for name, slow in ("Walker", 0.5), ("Limper", 0.3):
    still()
    put("Body", box((-0.5, -0.5, 1), (0.5, 0.5, 1.5)))
    for side, x, first, pace in ("Left", 0.2, 1, 0.5), ("Right", -0.4, 13, slow):
        foot = put(side, box((x, -0.1, 0), (x + 0.2, 0.1, 0.1)))
        front, back = -pace / 4, pace / 4
        path = [(1, (0, front, 0)), (13, (0, back, 0)), (19, (0, 0, 0.2)), (25, (0, front, 0))] if first == 1 else [(1, (0, back, 0)), (7, (0, 0, 0.2)), (13, (0, front, 0)), (25, (0, back, 0))]
        keys(foot, "location", *path, name="Walk")
    for ob in bpy.data.objects:
        if ob.animation_data:
            track = ob.animation_data.nla_tracks.new()
            track.name = "Walk"
            track.strips.new("Walk", 1, ob.animation_data.action)
            ob.animation_data.action = None
    save(name, export_animation_mode="NLA_TRACKS")  # both feet are one movement
still()
put("Wall", box((0, 0, 0), (1, 1, 1)))
keys(put("Block", box((0.9, 0, 0), (1.9, 1, 1))), "location", (1, (0, 0, 0)), (25, (1.1, 0, 0)), name="Leave")  # out of the wall it stood in, and a metre away
save("Leaver")
still()
put("Wall", box((0, 0, 0), (1, 1, 1)))
keys(put("Block", box((2, 0.2, 0.2), (2.6, 0.8, 0.8))), "location", (1, (0, 0, 0)), (25, (-1.8, 0, 0)), name="Crash")
save("Crasher")
still()
sheet = put("Pulled", card(0, 1, 1))  # a square that ends up three and a half times as wide
for name in "Basis", "Wide", "Smile":
    sheet.shape_key_add(name=name, from_mix=False).value = 0
wide = sheet.data.shape_keys.key_blocks["Wide"]
for i in 1, 2:
    wide.data[i].co.x = 3.5
for frame, value in (1, 0), (25, 1):
    wide.value = value
    wide.keyframe_insert("value", frame=frame)
bpy.context.scene.frame_set(1)
save("Pulled")


def skeleton(name, bones):
    """bones: {name: (head, tail, the one it hangs on)}"""
    arm = bpy.data.objects.new(name, bpy.data.armatures.new(name))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, (head, tail, up) in bones.items():
        new = arm.data.edit_bones.new(bone)
        new.head, new.tail, new.parent = head, tail, arm.data.edit_bones[up] if up else None
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


still()
arm = skeleton("Rig", {"Root": ((0, 0, 0), (0, 0, 1), None), "Arm": ((0, 0, 1), (0, 0, 2), "Root"), "Hand": ((0, 0, 2), (0, 0, 2.2), "Arm"), "Grip": ((0, 0, 2.2), (0, 0, 2.4), "Hand"), "Tail": ((0, 0.5, 0), (0, 1, 0), "Root")})
skin = put("Skin", box((-0.2, -0.2, 0), (0.2, 0.2, 2)))
for bone, points in ("Root", [0, 1, 2, 3]), ("Arm", [4, 5, 6]), ("Hand", [4]):  # the eighth point hangs on nothing, one on two bones, and Grip and Tail hold none
    skin.vertex_groups.new(name=bone).add(points, 0.5 if bone == "Hand" else 1.0, "REPLACE")
skin.modifiers.new("rig", "ARMATURE").object = arm
save("Rigged", (".blend",))


# ---- what shines, what one sees through, and copies to hold against an original
fresh()
put("Shelf", box((-1, -0.2, 0), (1, 0.2, 0.1)))


def lamp(name, kind, at, candela, reach=0.0, colour=(1, 1, 1)):
    light = bpy.data.lights.new(name, kind)
    light.energy, light.color = candela * (1 if kind == "SUN" else 4 * math.pi), colour
    light.use_custom_distance, light.cutoff_distance = bool(reach), reach or 40
    ob = bpy.data.objects.new(name, light)
    ob.location = at
    bpy.context.scene.collection.objects.link(ob)


for i in range(9):
    lamp(f"Candle {i}", "POINT", (i / 5 - 0.8, 0, 1), 2, 1.5, (1, 0.4478, 0.1264))  # a colour as warm as 2,856 kelvin
lamp("Far candle", "POINT", (0, 0, 9), 1, 2.0)  # too far off to reach the shelf
lamp("Flood", "SPOT", (0, 0, 5), 100)
lamp("Sun", "SUN", (0, 0, 8), 3)
save("Lamps", export_lights=True, export_import_convert_lighting_mode="COMPAT")
fresh()
ob = put("Smoke", together(*(([(-1, y, 0), (1, y, 0), (1, y, 1), (-1, y, 1)], [(0, 1, 2, 3)]) for y in (0, 0.2, 0.4, 0.6, 0.8))))
ob.data.materials.append(made_of("Smoke", Alpha=0.5))
save("Smoke")
still()
put("Ground", box((-1, -1, -0.1), (1, 1, 0)))
keys(put("Spark", box((-0.1, -0.1, 0), (0.1, 0.1, 0.2))), "scale", (1, (1, 1, 1)), (25, (0, 0, 0)), name="Burn")
bpy.context.scene.frame_set(1)
save("Spark")

one("Stone aside", box((0, -0.25, 0), (1, 0.25, 2)))  # half a metre to its left
one("Stone tall", box((-0.5, -0.25, 0), (0.5, 0.25, 3)))
one("Stone swollen", box((-0.55, -0.3, -0.05), (0.55, 0.3, 2.05)))  # 5 cm out on every side
for name, colour in ("White", (1, 1, 1)), ("Black", (0, 0, 0)):
    fresh()
    put(name, STONE).data.materials.append(made_of(name, colour))
    save(name)
for name in "Box with knob", "Box that left its knob":  # it opens, and in the second one the knob stays where it was
    still()
    put("Chest", BLOCK)
    lid = put("Lid", box((-0.5, -1, 0), (0.5, 0, 0.1)), (0, 0.5, 1))
    knob = put("Knob", box((-0.1, -1.2, 0), (0.1, -1, 0.1)), (0, 0.5, 1))
    for ob in (lid, knob) if name == "Box with knob" else (lid,):
        keys(ob, "rotation_euler", (1, (0, 0, 0)), (25, (-math.pi / 2, 0, 0)), name="Open")
        track = ob.animation_data.nla_tracks.new()
        track.name = "Open"
        track.strips.new("Open", 1, ob.animation_data.action)
        ob.animation_data.action = None
    save(name, export_animation_mode="NLA_TRACKS")
one("Round", ball(1, (0, 0, 1)))
one("Round_lod1", ball(1.01, (0, 0, 1)))
one("Round_lod2", ball(1.03, (0, 0, 1)))


# ---- how light meets it: two plates over each other, of four square metres and of one, half a metre apart, and once with the upper one turned over
plate = lambda half, z: ([(-half, -half, z), (half, -half, z), (half, half, z), (-half, half, z)], [(0, 1, 2, 3)])
one("Plates", plate(1, 0), plate(0.5, 0.5))
one("Plates turned", plate(1, 0), turned(plate(0.5, 0.5)))
one("Stair", ([(x, y, z) for y in (-0.5, 0.5) for x, z in ((-1, 0), (1, 0), (1, 1), (0, 1), (0, 2), (-1, 2))],  # one solid with a dent
              [(0, 1, 2, 3), (0, 3, 4, 5), (9, 8, 7, 6), (11, 10, 9, 6)] + [(i, i + 6, (i + 1) % 6 + 6, (i + 1) % 6) for i in range(6)]))
one("Wedge", ([(-1, -0.5, 0), (-1, 0.5, 0), (-1, 0.5, 1), (-1, -0.5, 1), (1, -0.2, 0.2), (1, 0.2, 0.2), (1, 0.2, 0.8), (1, -0.2, 0.8)],
              [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]))

# A studio: a main lamp half a metre wide on each side of its middle, four metres off, high over the front left, and one half as strong that far to the right that casts no shadow.
fresh()
scene = bpy.context.scene
put("Subject", STONE)
for name, energy, at in ("Key", 100, (2, -2, 1 + 2 * math.sqrt(2))), ("Fill", 50, (-4, 0, 1)):
    lamp_ = bpy.data.lights.new(name, "POINT")
    lamp_.energy, lamp_.shadow_soft_size, lamp_.use_shadow = energy, 0.5, name == "Key"
    ob = bpy.data.objects.new(name, lamp_)
    ob.location = at
    scene.collection.objects.link(ob)
grip = bpy.data.objects.new("Grip", None)
eye = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
eye.location = 0, -6, 1
eye.data.lens, eye.data.dof.use_dof, eye.data.dof.aperture_fstop = 50, True, 2.8
eye.constraints.new("TRACK_TO").target = grip
probe = bpy.data.objects.new("Probe", bpy.data.lightprobes.new("Probe", "SPHERE"))
for ob in grip, eye, probe:
    scene.collection.objects.link(ob)
scene.camera, scene.world = eye, bpy.data.worlds.new("Room")
scene.render.engine, scene.cycles.samples, scene.cycles.max_bounces = "CYCLES", 64, 7
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1000, 500, 50
scene.view_settings.view_transform = "Standard"
save("Studio", (".blend",))
fresh()
put("Flag", card(), (5, 0, 0)).modifiers.new("cloth", "CLOTH")
sparks = put("Forge", STONE, (8, 0, 0))
sparks.modifiers.new("Sparks", "PARTICLE_SYSTEM")
sparks.particle_systems[0].settings.count = 30
smoke = bpy.data.materials.new("Smoke")
smoke.use_nodes = True
tree = smoke.node_tree
tree.nodes.clear()
tree.links.new(tree.nodes.new("ShaderNodeVolumePrincipled").outputs[0], tree.nodes.new("ShaderNodeOutputMaterial").inputs["Volume"])
put("Cloud", STONE, (11, 0, 0)).data.materials.append(smoke)
save("Workshop", (".blend",))


# ---- skin that bends: a tube on two bones, whose turn is shared by so many rows of points
def tube(name, shared):
    still()
    rig = skeleton("Rig", {"Upper": ((0, 0, 0), (0, 0, 1), None), "Lower": ((0, 0, 1), (0, 0, 2), "Upper")})
    rows = [(z, 1.0) for z in (0, 0.25, 0.5, 0.75)] + shared + [(z, 0.0) for z in (1.25, 1.5, 1.75, 2)]
    ob = put("Sleeve", ([(0.2 * x, 0.2 * y, z) for z, _ in rows for x, y in ring], [(16 * r + i, 16 * r + (i + 1) % 16, 16 * r + 16 + (i + 1) % 16, 16 * r + 16 + i) for r in range(len(rows) - 1) for i in range(16)]))
    upper, lower = (ob.vertex_groups.new(name=bone) for bone in ("Upper", "Lower"))
    for r, (_, pull) in enumerate(rows):
        for group, much in (upper, pull), (lower, 1 - pull):
            if much:
                group.add(range(16 * r, 16 * r + 16), much, "REPLACE")
    ob.modifiers.new("rig", "ARMATURE").object, ob.parent = rig, rig
    save(name)


tube("Three rows", [(0.9, 0.75), (1.0, 0.5), (1.1, 0.25)])
tube("No row", [])
still()
skeleton("Rig", {"Root": ((0, 0, 1), (0, 0, 1.5), None), "Arm.L": ((1, 0, 1), (1.5, 0, 1), "Root"), "Arm.R": ((-1, 0, 1), (-1.5, 0, 1), "Root"), "Leg.L": ((0.5, 0, 0.5), (0.5, 0, 0), "Root")})
put("Body", BLOCK)
save("Sided", (".blend",))
still()
keys(put("Leaper", BLOCK), "location", (1, (0, 0, 0)), (13, (0, 0, 0)), (14, (1, 0, 0)), (25, (1, 0, 0)))  # still, a metre aside from one picture to the next, and still again
save("Leaper")
still()
twice = put("Twice", BLOCK)
for name, first, last in ("Idle", (0, 0, 0), (0.1, 0, 0)), ("Leap", (0, 0, 1), (0, 0, 2)):
    keys(twice, "location", (1, first), (25, last), name=name)
    track = twice.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 1, twice.animation_data.action)
    twice.animation_data.action = None
save("Two clips", export_animation_mode="NLA_TRACKS")
still()
face = put("Face", card(0, 1, 1))
face.shape_key_add(name="Basis", from_mix=False)
for name, far in ("eyeBlinkLeft", 0.1), ("eyeBlink_R", 0.1), ("viseme_aa", 0.3), ("Frown", 0.2):
    face.shape_key_add(name=name, from_mix=False).data[0].co.x = far
save("Face")


# ---- hollow things, faces in one plane, moments that are over quickly, parts that are joined, feet that aren't level
wall = 0.01
one("Open case", box((-0.5, -0.1, 0), (0.5, -0.09, 0.6)), box((-0.5, 0.09, 0), (0.5, 0.1, 0.6)), box((-0.5, -0.09, 0), (-0.49, 0.09, 0.6)), box((0.49, -0.09, 0), (0.5, 0.09, 0.6)), box((-0.49, -0.09, 0), (0.49, 0.09, wall)))
one("Bench", box((-1.5, -0.25, 0), (1.5, 0.25, 0.5)))
one("Slim top", box((-0.5, -0.5, 0), (0.5, 0.5, 2)), box((-0.5, -0.05, 2), (0.5, 0.05, 3)))  # as deep as it is wide, but for its upper third
one("Poster", box((-2, -0.1, 0), (2, 0.1, 3)), ([(-0.2, -0.1, 0.85), (0.8, -0.1, 0.85), (0.8, -0.1, 2.35), (-0.2, -0.1, 2.35)], [(0, 1, 2, 3)]))
one("Road", plate(10, 0), ([(-0.5, -10, 0), (2.5, -10, 0), (2.5, 10, 0), (-0.5, 10, 0)], [(0, 1, 2, 3)]))
one("Flush", box((-1, -0.5, 0), (1, 0.5, 1)), box((0.5, -0.5, 0.3), (1.5, 0.5, 1.3)))
one("Flush inside", box((-2, -2, -1), (2, 2, 3)), box((-1, -0.5, 0), (1, 0.5, 1)), box((0.5, -0.5, 0.3), (1.5, 0.5, 1.3)))  # nobody sees them there
one("Crates", box((-0.5, -0.5, 0), (0.5, 0.5, 1)), box((0.2, -0.5, 1), (2.2, 0.5, 2)))
one("On a floor", box((-2, -2, -0.1), (2, 2, 0)), box((-0.2, -0.3, 0), (0.8, 0.7, 1)))
one("Uneven feet", box((-1, -0.5, 0.9), (1, 0.5, 1)), *(box((x - 0.05, y - 0.05, -0.005 if x < 0 else 0), (x + 0.05, y + 0.05, 0.9)) for x in (-0.9, 0.9) for y in (-0.4, 0.4)))
one("On its tip", ([(0, 0, 0), (1, 1, 2), (-1, 1, 2), (-1, -1, 2), (1, -1, 2)], [(1, 2, 3, 4), (0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4)]))
one("Two bricks", together(box((0, 0, 0), (1, 1, 1)), box((0, 0, 1), (1, 1, 2))))  # which share four corners and four edges
one("Edge to edge", together(box((0, 0, 0), (1, 1, 1)), turned(box((1, 0, 1), (2, 1, 2)))))  # and one of them faces inward, so that their volumes cancel out
one("Fin", together(box((0, 0, 0), (1, 1, 1)), ([(0, 0, 1), (1, 0, 1), (1, 0, 2), (0, 0, 2)], [(0, 1, 2, 3)])))  # a sheet that grows out of an edge
seam = [(math.cos(math.tau * i / 32) / 2, math.sin(math.tau * i / 32) / 2) for i in range(32)] + [(0.5, 1e-7)]  # a round bar whose skin meets itself a ten-thousandth of a millimetre off
one("Seamed", ([(x, y, z) for z in (0, 1) for x, y in seam], [(i, i + 1, i + 34, i + 33) for i in range(32)] + [tuple(range(31, -1, -1)), tuple(range(33, 65))]))
one("Shut in", STONE)
fresh()
ob = put("Shut in", together(box((-0.5, -0.5, 0), (0.5, 0.5, 1)), *(([(-0.3, y, 0.2), (0.3, y, 0.2), (0.3, y, 0.8), (-0.3, y, 0.8)], [(0, 1, 2, 3)]) for y in (-0.2, -0.1, 0, 0.1, 0.2))))
ob.data.materials.append(made_of("Wall"))
ob.data.materials.append(made_of("Glass", Alpha=0.4))
ob.data.polygons.foreach_set("material_index", [0] * 6 + [1] * 5)
save("Shut in")
fresh()
# A stone as a cartoon has it, with a black hull around it that shows from inside only, and the hull of something that isn't there any more.
ob = put("Inked", together(STONE, turned(box((-0.52, -0.27, -0.02), (0.52, 0.27, 2.02))), turned(box((-0.1, -0.1, 1.9), (0.1, 0.1, 2.3)))))
for material in made_of("Grey"), made_of("Line", (0, 0, 0), both=False):
    ob.data.materials.append(material)
ob.data.polygons.foreach_set("material_index", [0] * 6 + [1] * 12)
save("Inked")
cap = lambda x, z, half=0.1: ([(x - half, -half, z), (x + half, -half, z), (x + half, half, z), (x - half, half, z), (x, 0, z + half)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])  # open below
one("Rivets", box((-1, -1, 0), (1, 1, 0.1)), cap(-0.6, 0.1), cap(-0.2, 0.101), cap(0.2, 0.12), cap(0.6, 0.6, 0.01))  # on the plate, a hair over it, clearly over it, and a crumb far above
for gap in 15, 40, 80:
    one(f"Head {gap} mm off", box((-0.25, -0.15, 0), (0.25, 0.15, 1.5)), box((-0.125, -0.125, 1.5 + gap / 1000), (0.125, 0.125, 1.75 + gap / 1000)))
fresh()
bpy.context.scene.unit_settings.scale_length = 0.01  # a centimetre to a unit
put("Shelf", box((-100, -20, 0), (100, 20, 10)))
lamp("Candle", "POINT", (0, 0, 100), 2, 150)
lamp("Far candle", "POINT", (0, 0, 900), 2, 200)
save("Centimetres", (".blend",))


def clip_of(seconds, shapes, moved, what, *rows):
    """Parts that stand still but for one of them, which goes through these values at these moments. A picture every 24th of a second."""
    still()
    bpy.context.scene.frame_end = 1 + round(seconds * 24)
    for i, shape in enumerate(shapes):
        ob = put(f"Part {i}", shape)
        if i == moved:
            keys(ob, what, *((1 + 24 * when, value) for when, value in rows))


# For a tenth of the two seconds each of these lasts something happens, and it's over before anybody who looks eight times gets there.
rest, short = (0, 0, 0), lambda there, then=(0, 0, 0): [(0, then), (0.385, then), (0.4, there), (0.475, there), (0.49, then), (2, then)]
barrier, cube = box((-0.1, -1, 0), (0.1, 1, 2)), box((-0.5, -0.5, 0), (0.5, 0.5, 1))
for name, seconds, shapes, moved, what, rows in (
    ("Dips", 5, [cube], 0, "location", [(0, rest), (1, rest), (1.125, (0, 0, -0.3)), (1.25, rest), (5, rest)]),
    ("Fist", 2, [barrier, box((1.25, -0.25, 0.75), (1.75, 0.25, 1.25))], 1, "location", short((-1.5, 0, 0))),
    ("Knob", 2, [barrier, box((0.05, -0.25, 0.75), (0.55, 0.25, 1.25))], 1, "location", short((1, 0, 0))),
    ("Hops off", 2, [box((-1, -1, 0), (1, 1, 1)), box((-0.3, -0.2, 1), (0.7, 0.8, 2))], 1, "location", short((0, 0, 0.5))),  # it only stands on the other, and has no corner in common with it
    ("Hops off a twin", 2, [box((-0.5, -0.5, 0), (0.5, 0.5, 1)), box((-0.5, -0.5, 1), (0.5, 0.5, 2))], 1, "location", short((0, 0, 0.5))),  # and this one has four
    ("Squashed", 2, [cube], 0, "scale", short((1, 1, 0.2), (1, 1, 1))),
    ("Stretched tall", 2, [cube], 0, "scale", short((1, 1, 4), (1, 1, 1))),
    ("Dash", 10, [cube], 0, "location", [(0, rest), (5, rest), (5 + 1 / 24, (0, -1, 0)), (6, rest), (10, rest)]),
):
    clip_of(seconds, shapes, moved, what, *rows)
    save(name)
# Two wheels that turn on their axle, and a door that turns in the post it hangs in, once with its parts named the other way round.
across_x = lambda shape: ([(z, y, -x) for x, y, z in shape[0]], shape[1])
round_bar = lambda radius, low, high, around: (lambda rim: ([(radius * x, radius * y, z) for z in (low, high) for x, y in rim], [(i, (i + 1) % around, around + (i + 1) % around, around + i) for i in range(around)]
                                                            + [tuple(range(around - 1, -1, -1)), tuple(range(around, 2 * around))]))([(math.cos(math.tau * i / around), math.sin(math.tau * i / around)) for i in range(around)])
still()
put("Axle", across_x(round_bar(0.05, -0.7, 0.7, 12)), (0, 0, 0.5))
for name, x in ("Left wheel", 0.6), ("Right wheel", -0.6):
    keys(put(name, across_x(round_bar(0.5, -0.1, 0.1, 32)), (x, 0, 0.5)), "rotation_euler", (1, (0, 0, 0)), (25, (math.tau, 0, 0)), name="Roll")
save("Wheels")
for name, post, leaf in ("Door", "A post", "Leaf"), ("Door renamed", "Post", "A leaf"):
    still()
    put(post, box((-0.05, -0.05, 0), (0.05, 0.05, 2)))
    keys(put(leaf, box((0, -0.025, 0.1), (1, 0.025, 1.9))), "rotation_euler", (1, (0, 0, 0)), (25, (0, 0, math.pi / 2)), name="Open")
    save(name)
fresh()
ob = put("Spoilt", card(0, 1, 1))  # wears the good half of a normal map whose other half is rubbish
lay(ob, [rectangle(0, 0, 128, 128)])
ob.data.materials.append(made_of("Spoilt", relief=picture("spoilt", 256, 128, lambda x, y: (0.5, 0.5, 1) if x < 128 else (1, 0, 0), "Non-Color")))
save("Spoilt")
# Clips the way somebody stashes them in Blender, whose strips play their actions later and slower, or backwards. In each it's flat for a moment.
for name, start, slower, backwards in ("Slowed strip", 101, 2, False), ("Backward strip", 1, 1, True):
    still()
    ob = put("Block", cube)
    for clip, *rows in ("Flinch", (1, 1), (10, 1), (11, 0.2), (12, 0.2), (13, 1), (60, 1)), ("Idle", (1, 1), (60, 1.01)):
        keys(ob, "scale", *((frame, (1, 1, tall)) for frame, tall in rows), name=clip)
        track = ob.animation_data.nla_tracks.new()
        track.name, track.mute = clip, True
        strip = track.strips.new(clip, start, ob.animation_data.action)
        strip.scale, strip.use_reverse = slower, backwards
        ob.animation_data.action = None
    ob.scale = 1, 1, 1
    save(name, (".blend",))

# ---- lamps with settings of their own, a camera that says how high it sees, a wall whose ends differ, curves too gentle to notice
for name, more in ("Two stops", dict(exposure=2.0)), ("Short reach", dict(use_custom_distance=True, cutoff_distance=1.0)):  # the second lamp is set four times as bright, or ends before it gets there
    fresh()
    put("Stone", STONE)
    lamp("Key", "POINT", (2, 0, 1), 100)
    lamp("Other", "POINT", (-2, 0, 1), 100)
    for key, value in more.items():
        setattr(bpy.data.objects["Other"].data, key, value)
    save(name, (".blend",))
fresh()
put("Stone", STONE)
lamp("Bulb", "POINT", (2, 0, 1), 100)
bulb = bpy.data.objects["Bulb"].data
bulb.use_custom_distance, bulb.use_temperature, bulb.temperature = False, True, 2700
save("Warm bulb", (".blend",))
fresh()
put("Stone", STONE)
lamp("Panel", "AREA", (0, -4, 1), 100)
panel = bpy.data.objects["Panel"]
panel.data.size, panel.scale, panel.rotation_euler = 1.0, (3, 3, 3), (math.pi / 2, 0, 0)  # 3 metres wide, 4 metres in front of the middle
save("Scaled panel", (".blend",))
fresh()
put("Stone", STONE)
lamp("On", "POINT", (2, 0, 1), 100)
lamp("Off", "POINT", (-2, 0, 1), 300)
old = bpy.data.collections.new("Old lights")
bpy.context.scene.collection.children.link(old)
old.objects.link(bpy.data.objects["Off"])
bpy.context.scene.collection.objects.unlink(bpy.data.objects["Off"])
old.hide_render = old.hide_viewport = True
save("Switched off", (".blend",))
fresh()
put("Stone", STONE)
eye = bpy.data.cameras.new("Eye")
eye.lens = 50
bpy.context.scene.camera = bpy.data.objects.new("Eye", eye)
bpy.context.scene.collection.objects.link(bpy.context.scene.camera)
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1920, 1080
save("Fifty millimetres", (".blend",))
save("Fifty millimetres", export_cameras=True)
one("Sloping wall", ([(-1, -0.1, 0), (1, -0.1, 0), (1, 0.1, 0), (-1, 0.1, 0), (-1, -0.1, 2), (1, -0.1, 1), (1, 0.1, 1), (-1, 0.1, 2)], STONE[1]))
# A car's bonnet two metres wide that bulges by four centimetres in a hundred strips, and shines like a mirror. Without the points in between it would be flat.
bend, strips = math.radians(9), 100
around = [bend * (i / strips - 0.5) for i in range(strips + 1)]
fresh()
ob = put("Bonnet", ([(2 / bend * math.sin(a), y, 2 / bend * (math.cos(a) - 1) + 1) for y in (-0.5, 0.5) for a in around], [(i, i + 1, i + strips + 2, i + strips + 1) for i in range(strips)]))
ob.data.shade_smooth()
ob.data.materials.append(made_of("Lacquer", Roughness=0.05))
save("Bonnet")
fresh()
for name, layout, x in ("A", "UVMap", 0), ("B", "map1", 2):  # each is laid flat once, and two programs called that by two names
    ob = put(name, card(x, 1, 1))
    ob.data.uv_layers.new(name=layout)
save("Two names", (".blend",))
fresh()
stone = put("Stone", STONE)
bpy.context.view_layer.objects.active = stone
bpy.ops.rigidbody.world_add()
bpy.context.scene.rigidbody_world.collection = bpy.data.collections.new("Falling")
bpy.context.scene.rigidbody_world.collection.objects.link(stone)
save("Falling", (".blend",))
