"""Shapes whose heights, pieces, insides and joints are known, for the looks that draw a model."""

from pathlib import Path
import sys

import bmesh
import bpy

out = Path(sys.argv[-1])


def begin():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def paint(name, colour):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    made.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
    return made


def box(low, high, colour=(0.02, 0.05, 0.9), name="Box"):
    """A closed box between two corners."""
    x0, y0, z0 = low
    x1, y1, z1 = high
    points = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    mesh.materials.append(paint(name, colour))
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def join(*some):
    for ob in some:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = some[0]
    bpy.ops.object.join()
    return bpy.context.object


def save(name):
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB")


def glowing(ob, colour, strength):
    slots = ob.data.materials[0].node_tree.nodes["Principled BSDF"].inputs
    slots["Emission Color"].default_value, slots["Emission Strength"].default_value = (*colour, 1), strength


# Two steps toward whoever looks from the front: the wall comes 0.6 m forward from the back of it all, and the stair in the middle of its foot 1 m.
begin()
join(box((-1, -0.2, 0), (1, 0.4, 1)), box((-0.5, -0.6, 0), (0.5, -0.2, 0.5)))
save("Stairs")

# Black paint on both sides, and the right one gives off orange light.
begin()
lit = box((0, -0.5, 0), (1, 0.5, 1), (0, 0, 0), "Lit")
glowing(lit, (1.0, 0.25, 0.0), 1.5)
join(box((-1, -0.5, 0), (0, 0.5, 1), (0, 0, 0), "Dark"), lit)
save("Lamp")

# Five pieces. The largest has 64% of all the surface, the first two 87% and the first three 97%.
begin()
at, some = 0.0, []
for size in (1.0, 0.6, 0.4, 0.2, 0.1):
    some.append(box((at, 0, 0), (at + size, size, size), (0.8, 0.02, 0.02)))
    at += size + 0.1
join(*some)
save("Blocks")

# A board on four legs that are all the same, two of them lying the other way round.
begin()
legs = [box((x, y, 0), (x + 0.1, y + 0.2, 0.7) if x else (x + 0.2, y + 0.1, 0.7)) for x in (0, 1.8) for y in (0, 0.8)]
join(box((0, 0, 0.7), (2, 1, 0.8)), *legs)
save("Table")

# Two things that have no thickness: a rug that lies on its floor, and a single triangle that stands on it.
for name, points in ("Rug", [(-1, -0.7, 0), (1, -0.7, 0), (1, 0.7, 0), (-1, 0.7, 0)]), ("Shard", [(-0.5, 0, 0), (0.5, 0, 0), (0, 0, 1)]):
    begin()
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [tuple(range(len(points)))])
    mesh.materials.append(paint(name, (0.8, 0.02, 0.02)))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))
    save(name)

# A closed box with another one inside it, and beside them one without a lid, which holds nothing in.
begin()
lidless = box((1, -0.5, 0), (2, 0.5, 1), name="Lidless")
lidless.data.polygons[1].select = True
mesh = bmesh.new()
mesh.from_mesh(lidless.data)
bmesh.ops.delete(mesh, geom=[max(mesh.faces, key=lambda face: face.calc_center_median().z)], context="FACES_ONLY")
mesh.to_mesh(lidless.data)
join(box((-1, -0.5, 0), (0, 0.5, 1)), box((-0.75, -0.25, 0.25), (-0.25, 0.25, 0.75)), lidless)
save("Nested")

# A thin wall with a skeleton in it: from the hip straight up to the knee, and from there to the left to the foot. Its upper left corner is called its head.
begin()
wall = box((-1, -0.05, 0), (1, 0.05, 2), name="Leg")
bpy.context.view_layer.objects.active = wall
wall.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.subdivide(number_cuts=3)
bpy.ops.object.mode_set(mode="OBJECT")
bones = bpy.data.objects.new("Skeleton", bpy.data.armatures.new("Skeleton"))
bpy.context.scene.collection.objects.link(bones)
bpy.context.view_layer.objects.active = bones
bpy.ops.object.mode_set(mode="EDIT")
hip = bones.data.edit_bones.new("Hip")
hip.head, hip.tail = (0.6, 0, 0.3), (0.6, 0, 0.6)
knee = bones.data.edit_bones.new("Knee")
knee.head, knee.tail, knee.parent = (0.6, 0, 1.7), (0.6, 0, 1.9), hip
foot = bones.data.edit_bones.new("Foot.R")
foot.head, foot.tail, foot.parent = (-0.6, 0, 1.7), (-0.6, 0, 1.9), knee
head = bones.data.edit_bones.new("Head")
head.head, head.tail, head.parent = (-0.8, 0, 1.4), (-0.8, 0, 1.5), foot
bpy.ops.object.mode_set(mode="OBJECT")
wall.parent = bones
for name, mine in ("Head", lambda at: at.x < -0.4 and at.z > 1.4), ("Hip", lambda at: at.x > -0.4 or at.z < 1.4):
    wall.vertex_groups.new(name=name).add([v.index for v in wall.data.vertices if mine(v.co)], 1.0, "REPLACE")
wall.modifiers.new("Skeleton", "ARMATURE").object = bones
moves = bones.animation_data_create()
for frame, turn in (1, 0.0), (12, 0.6), (24, 0.0):
    bones.pose.bones["Hip"].rotation_mode = "XYZ"
    bones.pose.bones["Hip"].rotation_euler = (0, 0, turn)
    bones.pose.bones["Hip"].keyframe_insert("rotation_euler", frame=frame)
moves.action.name = "Walk"
save("Leg")
