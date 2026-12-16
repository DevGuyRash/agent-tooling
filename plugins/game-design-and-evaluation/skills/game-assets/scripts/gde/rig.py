"""Build a skeleton and tie parts to it."""
import bpy
from mathutils import Vector
from . import parts


def skeleton(name, bones):
    """bones: {name: (head, tail, parent or None)}. One root carries them all."""
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    parts.only(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, (head, tail, _) in bones.items():
        b = data.edit_bones.new(bone)
        b.head, b.tail = head, tail
        if b.length < 1e-4:
            b.tail = Vector(head) + Vector((0, 0, .01))
    for bone, (_, _, parent) in bones.items():
        if parent:
            b, up = data.edit_bones[bone], data.edit_bones[parent]
            b.parent, b.use_connect = up, (up.tail - b.head).length < 1e-4
    tops = [b for b in data.edit_bones if b.parent is None]
    if len(tops) > 1 and "root" not in data.edit_bones:
        root = data.edit_bones.new("root")
        root.head, root.tail = (0, 0, 0), (0, max(.1, sum(b.length for b in tops) / len(tops)), 0)
        for b in tops:
            b.parent = root
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm.pose.bones:
        b.rotation_mode = "QUATERNION"
    return arm


def tie(arm, ob, bone):
    """A part that moves whole, with one bone."""
    if ob.data.users > 1:
        ob.data = ob.data.copy()
    ob.vertex_groups.new(name=bone).add(range(len(ob.data.vertices)), 1., "REPLACE")
    world = ob.matrix_world.copy()
    ob.parent = arm
    ob.matrix_world = world
    ob.modifiers.new("rig", "ARMATURE").object = arm


def wrap(arm, obs):
    """Skin that bends between the bones near it. Blender works out how much each one pulls."""
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
