"""Keep a fixed surface for every picture in a disposable Blender scene."""
import bpy


def _hooks():
    return {(name, id(fn)) for name in dir(bpy.app.handlers) if name.startswith(("render_", "frame_change_", "depsgraph_update_"))
            for fn in getattr(bpy.app.handlers, name)}


STARTUP = _hooks()  # before opening the model


def _surface(material):
    """UVs and object coordinates survive the copy. Generated coordinates can depend on the original cage."""
    tree = material and material.node_tree
    for node in tree.nodes if tree else ():
        if node.type == "TEX_COORD":
            if node.outputs["Generated"].is_linked:
                return False
        elif node.type == "TEX_NOISE":
            if not node.inputs["Vector"].is_linked:
                return False
        elif node.type == "BSDF_PRINCIPLED":
            if any(s.name.startswith("Anisotropic") and (s.is_linked or s.default_value) for s in node.inputs):
                return False
        elif node.type not in {"OUTPUT_MATERIAL", "BSDF_DIFFUSE", "BUMP", "TEX_IMAGE", "UVMAP", "RGB", "VALUE", "EMISSION", "VALTORGB", "MATH", "MAPPING"}:
            return False
    return True


def render_level(mod):
    if mod.type in ("SUBSURF", "MULTIRES") and mod.levels != mod.render_levels:
        mod.levels = mod.render_levels


def _local(mod):
    if not (mod.show_viewport and mod.show_render):
        return False
    if mod.type == "SUBSURF":
        return mod.render_levels > 0 and not getattr(mod, "use_adaptive_subdivision", False)
    if mod.type == "MIRROR":
        return mod.mirror_object is None
    return mod.type in {"BEVEL", "SOLIDIFY", "SMOOTH", "TRIANGULATE"}


def _fixed(ob):
    mesh = ob.data
    return (ob.type == "MESH" and ob.visible_get() and not ob.hide_render and ob.mode == "OBJECT"
            and not (ob.library or ob.override_library or mesh.library or mesh.override_library)
            and mesh.users == 1 and not mesh.has_custom_normals and not getattr(getattr(ob, "cycles", None), "use_adaptive_subdivision", False)
            and all(slot.link == "DATA" and _surface(slot.material) for slot in ob.material_slots))


def prepare():
    """After measurements, before the first shot. Check the whole scene for dependencies before replacing any mesh."""
    scene = bpy.context.scene
    objects = [ob for ob in scene.objects if any(mod.type == "SUBSURF" for mod in ob.modifiers)]
    if not objects or scene.render.use_simplify or _hooks() - STARTUP:
        return
    if bpy.data.shape_keys or scene.background_set or scene.rigidbody_world:
        return
    for ob in scene.objects:
        if ob.is_instancer or ob.particle_systems or ob.constraints or ob.parent_type != "OBJECT" or ob.type not in {"MESH", "EMPTY", "LIGHT", "CAMERA"}:
            return
        if not all(map(_local, ob.modifiers)):
            return
    if not all(map(_fixed, objects)):
        return
    for block in bpy.data.user_map():
        if getattr(block, "animation_data", None) or getattr(getattr(block, "node_tree", None), "animation_data", None):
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
