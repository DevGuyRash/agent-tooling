"""Try the exclusions together, without a render or a Blender start for each."""
import bpy

from gde import look
from photo import stills

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
free = bpy.context.object
free.modifiers.new("Round", "SUBSURF")


def copy(name):
    other = free.copy()
    other.name, other.data = name, free.data.copy()
    bpy.context.collection.objects.link(other)
    return other


shared = copy("shared")
bpy.context.collection.objects.link(shared.copy())
copy("hidden").hide_render = True
copy("keyed").shape_key_add()
copy("normals").data.normals_split_custom_set_from_vertices([(0, 0, 1)] * 8)
linked = copy("object material")
linked.data.materials.append(bpy.data.materials.new("slot"))
linked.material_slots[0].link = "OBJECT"
copy("held").constraints.new("LIMIT_LOCATION")
middle = bpy.data.objects.new("middle", None)
bpy.context.collection.objects.link(middle)
copy("mirrored").modifiers.new("Pair", "MIRROR").mirror_object = middle
copy("unlike when rendered").modifiers.new("Thick", "SOLIDIFY").show_render = False
copy("never rounded").modifiers["Round"].render_levels = 0
target = copy("target")
dependent = copy("dependent")
dependent.parent = target
dependent.modifiers.new("Cut", "BOOLEAN").object = target
pin = bpy.data.objects.new("on a vertex", None)
bpy.context.collection.objects.link(pin)
pin.parent = copy("vertex parent")
pin.parent_type = "VERTEX"
bpy.ops.object.armature_add()
rig = bpy.context.object
rig.parent = copy("rig parent")
rig.pose.bones[0].constraints.new("SHRINKWRAP").target = rig.parent

# A collection operand can read a nested mesh without a direct object reference.
group = bpy.data.collections.new("Cutters")
bpy.context.scene.collection.children.link(group)
nested = bpy.data.collections.new("Nested")
group.children.link(nested)
nested.objects.link(copy("cutter"))
cut = copy("collection dependent").modifiers.new("Cut", "BOOLEAN")
cut.operand_type, cut.collection = "COLLECTION", group
child = bpy.data.objects.new("transform only", bpy.data.cameras.new("focus"))
child.data.dof.focus_object = free
bpy.context.collection.objects.link(child)
child.parent = free
bpy.context.view_layer.update()
original = {ob: ob.data for ob in bpy.context.scene.objects}


def unchanged(reason):
    stills.prepare()
    assert all(ob.data == mesh for ob, mesh in original.items()), reason


def on_render(*_):
    pass


# The library's own is there whenever a program builds a model, and must not count.
callbacks = bpy.app.handlers.render_pre
if look.processor not in callbacks:
    callbacks.append(look.processor)
callbacks.append(on_render)
unchanged("handler")
callbacks.remove(on_render)
scene = bpy.context.scene
scene.render.use_simplify = True
unchanged("simplified scene")
scene.render.use_simplify = False
scene.background_set = bpy.data.scenes.new("Behind")
unchanged("scene behind this one")
scene.background_set = None
target.instance_type = "VERTS"
unchanged("instancer")
target.instance_type = "NONE"
target.driver_add("location", 0)
unchanged("driver")
target.animation_data_clear()
stills.prepare()
for ob, mesh in original.items():
    assert (ob.data != mesh) == (ob == free), ob.name
