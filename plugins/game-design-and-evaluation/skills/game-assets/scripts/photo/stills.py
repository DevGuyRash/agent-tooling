"""Keep a fixed surface for every picture in a disposable Blender scene."""
import bpy

from gde import look


def _hooks():
    """What runs along with a picture, but for the library's own, which is there as soon as a program has built the model."""
    return {(name, id(fn)) for name in dir(bpy.app.handlers) if name.startswith(("render_", "frame_change_", "depsgraph_update_"))
            for fn in getattr(bpy.app.handlers, name) if fn is not look.processor}


STARTUP = _hooks()  # before opening the model


def _surface(material):
    """UVs and object coordinates survive the copy. Generated coordinates can depend on the original cage."""
    tree = material and material.node_tree
    for node in tree.nodes if tree else ():
        if node.type == "TEX_COORD":
            if node.outputs["Generated"].is_linked:
                return False
        elif node.type == "NEW_GEOMETRY":
            if any(output.is_linked and output.name != "Position" for output in node.outputs):
                return False
        elif node.type == "TEX_NOISE":
            if not node.inputs["Vector"].is_linked:
                return False
        elif node.type == "BSDF_PRINCIPLED":
            if any(s.name.startswith("Anisotropic") and (s.is_linked or s.default_value) for s in node.inputs):
                return False
        elif node.type not in {"OUTPUT_MATERIAL", "BSDF_DIFFUSE", "BUMP", "TEX_IMAGE", "UVMAP", "RGB", "VALUE", "EMISSION", "VALTORGB", "MATH", "MAPPING",
                               "VECT_MATH", "COMBXYZ", "SEPXYZ", "MAP_RANGE"}:
            return False
    return True


def render_level(mod):
    if mod.type in ("SUBSURF", "MULTIRES") and mod.levels != mod.render_levels:
        mod.levels = mod.render_levels


def _local(mod):
    if mod.type == "SUBSURF":
        return not getattr(mod, "use_adaptive_subdivision", False)
    if mod.type == "MIRROR":
        return mod.mirror_object is None
    return mod.type in {"BEVEL", "SOLIDIFY", "SMOOTH", "TRIANGULATE"}


def _fixed(ob):
    mesh = ob.data
    return (ob.type == "MESH" and ob.visible_get() and not ob.hide_render and ob.mode == "OBJECT"
            and not (ob.library or ob.override_library or mesh.library or mesh.override_library)
            and not ob.constraints and ob.parent_type == "OBJECT"
            and all(_local(mod) and mod.show_viewport and mod.show_render and (mod.type != "SUBSURF" or mod.render_levels > 0) for mod in ob.modifiers)
            and mesh.users == 1 and not mesh.shape_keys and not mesh.has_custom_normals and not getattr(getattr(ob, "cycles", None), "use_adaptive_subdivision", False)
            and all(slot.link == "DATA" and _surface(slot.material) for slot in ob.material_slots))


def _reads_shape(user, ob):
    """A child can inherit a transform without reading the mesh. Vertex parents and modifier targets cannot."""
    if isinstance(user, (bpy.types.Collection, bpy.types.Scene, bpy.types.Camera)):
        return False
    if isinstance(user, bpy.types.Material) and _surface(user):  # Object texture coordinates use just the transform.
        return False
    return not (isinstance(user, bpy.types.Object) and user.parent == ob and user.parent_type == "OBJECT"
                and not user.pose and not user.constraints and all(mod.type == "WEIGHTED_NORMAL" or _local(mod) for mod in user.modifiers))


def prepare():
    """After measurements, before the first shot. Leave dependent surfaces live alongside independent ones."""
    scene = bpy.context.scene
    objects = [ob for ob in scene.objects if any(mod.type == "SUBSURF" for mod in ob.modifiers)]
    if not objects or scene.render.use_simplify or _hooks() - STARTUP or scene.background_set or scene.rigidbody_world:
        return
    # Line Art can read every mesh without naming any of them.
    if any(ob.is_instancer or ob.particle_systems or any(mod.type == "LINEART" for mod in ob.modifiers) for ob in scene.objects):
        return

    users = bpy.data.user_map()
    referenced = set()
    for block, readers in users.items():
        if getattr(block, "animation_data", None) or getattr(getattr(block, "node_tree", None), "animation_data", None):
            return
        # A modifier or a node can also read a collection, including its nested objects.
        if isinstance(block, bpy.types.Collection) and any(not isinstance(user, (bpy.types.Collection, bpy.types.Scene)) for user in readers):
            referenced.update(block.all_objects)

    objects = [ob for ob in objects if ob not in referenced and _fixed(ob) and not any(_reads_shape(user, ob) for user in users[ob])]
    if not objects:
        return

    # Film frames the original viewport bounds. Match the render only now, after framing.
    for ob in objects:
        for mod in ob.modifiers:
            render_level(mod)
    graph = bpy.context.evaluated_depsgraph_get()
    made = [(ob, ob.evaluated_get(graph).data.copy()) for ob in objects]
    for ob, mesh in made:
        replace(ob, mesh)


def replace(ob, mesh):
    """Put an evaluated mesh in place of its source, keeping its texture space and any rig."""
    old = ob.data
    where, size = old.texspace_location.copy(), old.texspace_size.copy()
    mesh.use_auto_texspace = False
    mesh.texspace_location, mesh.texspace_size = where, size
    ob.data = mesh
    for mod in [mod for mod in ob.modifiers if mod.type != "ARMATURE"]:
        ob.modifiers.remove(mod)
