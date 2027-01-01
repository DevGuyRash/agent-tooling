"""Makes a game file of any model, for a browser to turn, that looks and moves as the model does in its pictures. Runs inside Blender.

What such a file can't hold is worked out first. Modifiers are applied, and whatever is strewn or repeated becomes real. Colours that nodes mix are printed onto pictures. A model
with more triangles than a browser turns smoothly gets fewer. Its movements are written down frame by frame, whatever it is that moves it.
"""
import math
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix
import numpy as np

from gde import look, parts, shapes
import measure
from rigs.taking import bake
from scene import Clips

from . import carrying, say, taking

SMALL = 500  # triangles up to which a piece keeps them all
STREWN = 4_000_000  # triangles that may lie strewn about before they're too many to make real
SHEET, SPILL = 2048, 8  # dots across a printed picture, and how many the colours go on past the rim of a patch, so that no seam shows
SHEET_UV = "printed"
OWN = {"Object": "show own", "Generated": "show inside"}  # where a spot lies on its object, by its measure and as shares of its size, under the names those go by on its points
SINGLY = 8  # pieces up to which each is printed by itself, which takes about a second. More are printed as one
MOVEMENTS = 12


def hand(model, out, most=carrying.MOST):
    """Writes a photo.reading.Opened to a .glb at the middle of the scene, in metres. Gives back how many triangles it has left where it had more than most, and else 0."""
    model.to_the_middle()
    obs = real(model)
    left = fewer(obs, most)
    worn = {ob.data.materials[i] for ob in obs for i in np.unique(slots(ob.data)) if i < len(ob.data.materials)} - {None}
    if odd := sorted(material.name for material in worn if material.node_tree and look.shows(material)[0] is None):
        raise ValueError(f"only Blender can draw what {', '.join(odd[:3])} {'is' if len(odd) == 1 else 'are'} made of")
    for kind in ("lit", "drawn"):
        printed(obs, kind)
    model.clips = Clips(model.clips.gltf)  # what shape keys it has are new ones now
    model.pose()
    write(out)
    told, blobs = carrying.read(out)
    stand_in(obs)
    for name in list(model.clips.entries)[:MOVEMENTS]:
        start, end = model.clips.span(name)
        model.clips.play(name)
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = math.floor(start), math.ceil(end)
        alone = Path(out).with_suffix(".clip.glb")
        write(alone, moving=True)
        told, blobs = carrying.moved(told, blobs, name, *carrying.read(alone))
        alone.unlink()
    Path(out).write_bytes(carrying.written(told, blobs))
    return left


def stand_in(obs):
    """Leaves a dot in the place of each of these objects, for writing down how they move. With all their points it takes minutes, since every one of them is moved for every frame. Only
    those that take on shapes of their own keep them."""
    dot = bpy.data.meshes.new("dot")
    dot.from_pydata([(0, 0, 0), (0.001, 0, 0), (0, 0.001, 0)], [], [(0, 1, 2)])
    for ob in obs:
        ob.modifiers.clear()
        if not ob.data.shape_keys:
            ob.data = dot


def write(path, moving=False):
    """moving: with what happens in the frames of the scene as one movement, and without what the model wears."""
    asked = dict(
        filepath=str(path), export_format="GLB", use_renderable=True, export_yup=True, export_apply=False, export_cameras=False, export_lights=False, export_influence_nb=4,
        export_current_frame=True, export_rest_position_armature=False, export_animations=moving, export_materials="NONE" if moving else "EXPORT",
        # What a movement holds still has to be in it too, since that can be another pose than the one it has by itself.
        export_animation_mode="SCENE", export_anim_scene_split_object=False, export_force_sampling=True, export_frame_range=True, export_anim_slide_to_zero=True,
        export_optimize_animation_keep_anim_armature=True, export_optimize_animation_keep_anim_object=True, export_texcoords=not moving, export_normals=not moving,
    )
    known = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{name: value for name, value in asked.items() if name in known})


# --- plain meshes ------------------------------------------------------------------------------------------------------------------------


def real(model):
    """Every solid thing a picture shows, as an object with a plain mesh. Each stays in the place of what it was, so that it still moves along with the model."""
    out, strewn, meshes, much, there = [], {}, {}, 0, set()
    graph = bpy.context.evaluated_depsgraph_get()
    for item in measure.shown(graph):
        ob = item.object
        if not item.is_instance:
            there.add(ob.original)
            continue
        key = ob.original.name_full, ob.data.as_pointer()
        if key not in meshes:
            # Of a thing that nodes strew about only its mesh is its own. The object is the one that strews it.
            meshes[key] = ob.data.copy() if ob.type == "MESH" else bpy.data.meshes.new_from_object(ob, preserve_all_data_layers=True, depsgraph=graph)
            for i, slot in enumerate(ob.material_slots[: len(meshes[key].materials)]):
                meshes[key].materials[i] = slot.material and slot.material.original
        much += triangles(meshes[key])
        if much > STREWN:
            raise ValueError(f"it's strewn with more than {STREWN:,} triangles")
        strewn.setdefault(item.parent.original, []).append((meshes[key], item.matrix_world.copy()))
    made = applied([ob for ob in there if ob.type != "MESH" or any(mod.type != "ARMATURE" for mod in ob.modifiers)])
    for ob in model.showing():
        if ob not in there:
            ob.hide_render = True
        elif ob.type == "MESH":
            if ob in made:
                put(ob, made[ob])
            out.append(ob)
        else:  # a curve, or words, which can't be given a mesh
            ob.hide_render = True
            new = hung(ob, made[ob])
            for slot, was in zip(new.material_slots, ob.material_slots):
                slot.material = was.material
            out.append(new)
    for ob, some in strewn.items():
        ob.instance_type = "NONE"
        whole = parts.join([hung(None, mesh, place) for mesh, place in some], f"{ob.name} strewn")
        whole.parent, whole.matrix_parent_inverse = ob, ob.matrix_world.inverted()
        out.append(whole)
    for ob in out:
        worn = [slot.material for slot in ob.material_slots]
        if any(slot.link == "OBJECT" for slot in ob.material_slots):  # what hangs on the object and not on its mesh
            ob.data = ob.data.copy() if ob.data.users > 1 else ob.data
            for slot, material in zip(ob.material_slots, worn):
                slot.link, slot.material = "DATA", material
    bpy.context.view_layer.update()
    return [ob for ob in out if len(ob.data.polygons)]


def hung(ob, mesh, place=None):
    """A new object with this mesh, which goes where another one goes, or stands in one place."""
    if place is not None and place.determinant() < 0:  # mirrored, which turns it inside out
        mesh = mesh.copy()
        mesh.transform(place)
        mesh.flip_normals()
        place = Matrix()
    new = bpy.data.objects.new(ob.name if ob else "strewn", mesh)
    new.parent = ob
    if place is not None:
        new.matrix_basis = place
    bpy.context.scene.collection.objects.link(new)
    return new


def applied(obs):
    """The meshes of these objects as their modifiers make them, all but their bones, with how far their points go for each shape they can take on."""
    bends = [mod for ob in bpy.context.scene.objects for mod in ob.modifiers if mod.type == "ARMATURE" and mod.show_viewport]
    for mod in bends:
        mod.show_viewport = False
    made = shapes.solid([ob for ob in obs if ob.type == "MESH" and ob.data.shape_keys and ob.data.shape_keys.use_relative])
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for ob in obs:
        if ob not in made:
            made[ob] = bpy.data.meshes.new_from_object(ob.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
    for mod in bends:
        mod.show_viewport = True
    return made


def put(ob, mesh):
    """Gives an object a mesh that its modifiers have been applied to, in place of its own and of them."""
    old = ob.data
    where, size = old.texspace_location.copy(), old.texspace_size.copy()
    mesh.use_auto_texspace = False
    mesh.texspace_location, mesh.texspace_size = where, size  # patterns that go by the size of a thing stay where they were
    ob.data = mesh
    for mod in [mod for mod in ob.modifiers if mod.type != "ARMATURE"]:
        ob.modifiers.remove(mod)
    if shapes.read(mesh):
        shapes.give(ob, SimpleNamespace(data=old))


def triangles(mesh):
    return len(mesh.loops) - 2 * len(mesh.polygons)


def slots(mesh):
    """Which of its materials each face wears, by its number."""
    out = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("material_index", out)
    return out


def fewer(obs, most):
    """Thins them out where all of them together have more triangles than that. Gives back how many are left, or 0 where nothing had to go."""
    whole = sum(triangles(ob.data) for ob in obs)
    if whole <= most:
        return 0
    large = {}
    for ob in obs:
        if triangles(ob.data) > SMALL:
            large.setdefault(ob.data, []).append(ob)
    rest = sum(triangles(mesh) * len(some) for mesh, some in large.items())
    for some in large.values():
        if some[0].data.shape_keys:  # they'd come out with other points for every shape
            some[0].shape_key_clear()
        mod = some[0].modifiers.new("fewer", "DECIMATE")
        mod.ratio = min(1.0, max((most - (whole - rest)) / rest, 0.002))
    for ob, mesh in applied([some[0] for some in large.values()]).items():
        for other in large[ob.data]:
            other.data = mesh
        ob.modifiers.remove(ob.modifiers["fewer"])
    return sum(triangles(ob.data) for ob in obs)


# --- what nodes mix ----------------------------------------------------------------------------------------------------------------------


def mixes(material):
    """Whether nodes work out how it looks in a way that a game file can't say."""
    kind, *node = look.shows(material)
    if kind == "drawn":
        return not said(node[0], "RGBA")
    return any(not said(node[0].inputs[name], what) for name, what in (("Base Color", "RGBA"), ("Emission Color", "RGBA"), ("Roughness", "VALUE"), ("Metallic", "VALUE"), ("Normal", "NORMAL"), ("Emission Strength", "")))


def said(socket, what):
    """Whether a file can say what goes in there: one value, a picture laid on by its unwrapping, colours painted on the corners, or one of those times one value. Bumps only as a picture."""
    if not socket.is_output and not socket.links:
        return True
    node = socket.node if socket.is_output else socket.links[0].from_node
    if not what:
        return False
    if what == "NORMAL":
        return node.type == "NORMAL_MAP" and node.space == "TANGENT" and bool(node.inputs["Color"].links) and said(node.inputs["Color"], "RGBA")
    if node.type == "TEX_IMAGE":
        laid = node.inputs["Vector"].links
        while laid and laid[0].from_node.type == "MAPPING":
            laid = laid[0].from_node.inputs["Vector"].links
        return bool(node.image) and node.projection == "FLAT" and (not laid or laid[0].from_node.type == "UVMAP" or laid[0].from_socket.name == "UV")
    if node.type in ("RGB", "VALUE"):
        return True
    if node.type in ("VERTEX_COLOR", "ATTRIBUTE"):
        return what == "RGBA"
    if node.type in ("SEPARATE_COLOR", "SEPRGB"):
        return what == "VALUE" and bool(node.inputs[0].links) and node.inputs[0].links[0].from_node.type == "TEX_IMAGE" and said(node.inputs[0], "VALUE")
    if node.type == "MIX" and node.data_type == "RGBA" and node.blend_type == "MULTIPLY" and not node.inputs[0].links and node.inputs[0].default_value == 1:
        both = [one for one in node.inputs if one.enabled and one.type == "RGBA"]
        return what == "RGBA" and sum(bool(one.links) for one in both) < 2 and all(said(one, "RGBA") for one in both)
    return False


CHANNELS = {"color": ("Base Color",), "shine": ("Roughness", "Metallic"), "glow": ("Emission Color", "Emission Strength"), "alpha": ("Alpha",)}


def shining(material, what):
    """Has a material give off one of the things it's made of as light, for a print of it. Gives back what undoes that."""
    tree = material.node_tree
    out = next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output)
    old = out.inputs[0].links[0].from_socket
    kind, node, *power = look.shows(material)
    made = [tree.nodes.new("ShaderNodeEmission")]

    def feed(source, sink):
        if source.is_output or source.links:
            tree.links.new(source if source.is_output else source.links[0].from_socket, sink)
        elif hasattr(sink.default_value, "__len__"):
            value = source.default_value
            sink.default_value = tuple(value)[:3] + (1,) if hasattr(value, "__len__") else (value, value, value, 1)
        else:
            sink.default_value = source.default_value

    if kind == "drawn":
        feed(node, made[0].inputs[0])
        if power[0]:
            feed(power[0], made[0].inputs[1])
    elif what == "shine":
        made.append(tree.nodes.new("ShaderNodeCombineXYZ"))
        for i, name in enumerate(CHANNELS[what], 1):  # where a game file has them, in green and in blue
            feed(node.inputs[name], made[1].inputs[i])
        tree.links.new(made[1].outputs[0], made[0].inputs[0])
    else:
        for i, name in enumerate(CHANNELS[what]):
            feed(node.inputs[name], made[0].inputs[i])
    tree.links.new(made[0].outputs[0], out.inputs[0])

    def undo():
        tree.links.new(old, out.inputs[0])
        for one in made:
            tree.nodes.remove(one)

    return undo


def printed(obs, kind):
    """Prints what nodes mix onto pictures, for all that's lit, or for all that's drawn whatever the light. Those who wore it then wear the pictures."""
    mixed = {material for ob in obs for material in ob.data.materials if material and look.shows(material)[0] == kind and mixes(material)}
    worn = [ob for ob in obs if mixed & set(ob.data.materials) and any(face.area > 0 for face in ob.data.polygons)]
    if not worn:
        return
    inputs = [look.shows(material)[1].inputs for material in mixed] if kind == "lit" else []
    whats = ["color"] + ["shine"] * bool(inputs)
    whats += ["glow"] * any(one["Emission Strength"].links or one["Emission Strength"].default_value > 0 for one in inputs)
    whats += ["alpha"] * any(one["Alpha"].links or one["Alpha"].default_value < 1 for one in inputs)
    whats += ["normal"] * any(one["Normal"].links for one in inputs)
    unwrapped(worn)
    scene = bpy.context.scene
    scene.cycles.device = "GPU" if taking.renderer("gpu") == "gpu" else "CPU"
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 4, False
    print_of = [as_one(worn, mixed)] if len(worn) > SINGLY else worn
    if scene.cycles.device == "CPU" and taking.ASKED != "cpu":
        say("note", text="No usable Cycles card, so the processor bakes the textures")
    sheets = {what: sheet(print_of, kind, what) for what in whats}
    if print_of is not worn:
        bpy.data.objects.remove(print_of[0])
    new = wearing(kind, sheets)
    for ob in worn:
        for i, material in enumerate(ob.data.materials):
            if material in mixed:
                ob.data.materials[i] = new


def as_one(obs, mixed):
    """A copy of these objects as one, to print them all at once. Where a spot lies on its own object, which patterns go by, is written on its points first."""
    copies = []
    for ob in obs:
        copy = ob.copy()
        copy.data, copy.parent, copy.matrix_world = ob.data.copy(), None, ob.matrix_world.copy()
        copy.modifiers.clear()
        copy.shape_key_clear()
        bpy.context.scene.collection.objects.link(copy)
        mesh, points = copy.data, np.empty(len(copy.data.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        inside = (points.reshape(-1, 3) - np.array(mesh.texspace_location)) / np.maximum(np.array(mesh.texspace_size), 1e-9) / 2 + 0.5
        for name, value in (OWN["Object"], points), (OWN["Generated"], inside):
            mesh.attributes.new(name, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", value.astype(np.float32).ravel())
        used = next((layer for layer in mesh.uv_layers if layer.active_render and layer.name != SHEET_UV), None)
        if used and used.name != "UVMap":  # layers of one name become one
            if "UVMap" in mesh.uv_layers:
                mesh.uv_layers["UVMap"].name = "another"
            used.name = "UVMap"
        copies.append(copy)
    trees = [material.node_tree for material in mixed]
    while trees:
        tree, written = trees.pop(), {}

        def own(kind):
            if kind not in written:
                written[kind] = tree.nodes.new("ShaderNodeAttribute")
                written[kind].attribute_name = OWN[kind]
            return written[kind].outputs["Vector"]

        for node in list(tree.nodes):
            if node.type == "GROUP" and node.node_tree:
                node.node_tree = node.node_tree.copy()  # what isn't printed may use it too
                trees.append(node.node_tree)
            if node.type == "OBJECT_INFO" and any(out.is_linked for out in node.outputs):
                raise ValueError("its colours go by which of its many pieces they're on")
            if node.type == "TEX_COORD" and not node.object:
                for kind in OWN:
                    for link in list(node.outputs[kind].links):
                        tree.links.new(own(kind), link.to_socket)
            if node.type.startswith("TEX_") and node.type not in ("TEX_COORD", "TEX_IMAGE", "TEX_ENVIRONMENT", "TEX_SKY") and "Vector" in node.inputs and not node.inputs["Vector"].is_linked:
                tree.links.new(own("Generated"), node.inputs["Vector"])
    return parts.join(copies, "print")


def unwrapped(obs):
    """Lays all their faces out side by side on one sheet, on an unwrapping of its own beside the ones they have."""
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        while len(ob.data.uv_layers) > 7:  # eight is the most there can be
            ob.data.uv_layers.remove(ob.data.uv_layers[-1])
        for i, material in enumerate(ob.data.materials):  # nothing gets printed for an object that has a place without a material, or one without nodes
            if not material or not material.node_tree:
                ob.data.materials[i] = bare(material)
        ob.data.uv_layers.active = ob.data.uv_layers.new(name=SHEET_UV)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")


def bare(material):
    """A material with nodes that looks like one without."""
    new = bpy.data.materials.new(material.name if material else "bare")
    if new.node_tree is None:
        new.use_nodes = True
    if material:
        coat = next(node for node in new.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        coat.inputs["Base Color"].default_value, coat.inputs["Metallic"].default_value, coat.inputs["Roughness"].default_value = material.diffuse_color, material.metallic, material.roughness
    return new


def sheet(obs, kind, what):
    """One of the things that their materials of this kind are made of, printed for all these objects, as rows of red, green, blue and how much of each dot is covered."""
    image = bpy.data.images.new(what, SHEET, SHEET, alpha=True, float_buffer=True, is_data=True)
    image.generated_color = (0, 0, 0, 0)
    every = {material for ob in obs for material in ob.data.materials}
    undo = [shining(material, what) for material in every if what != "normal" and look.shows(material)[0] == kind]
    pages = []
    for material in every:
        page = material.node_tree.nodes.new("ShaderNodeTexImage")
        page.image, material.node_tree.nodes.active = image, page
        pages.append((material.node_tree.nodes, page))
    away = [ob for ob in bpy.context.scene.objects if not ob.hide_render]
    for ob in away:  # nothing else has to be there, and with nothing else there it's quick
        ob.hide_render = True
    for ob in obs:
        ob.hide_render = False
        parts.only(ob)
        bake(image, tell=lambda note: say("note", text=note), type="NORMAL" if what == "normal" else "EMIT", margin=0, use_clear=False, uv_layer=SHEET_UV)
        ob.hide_render = True
    for ob in away:
        ob.hide_render = False
    for one in undo:
        one()
    for nodes, page in pages:
        nodes.remove(page)
    dots = np.empty(SHEET * SHEET * 4, np.float32)
    image.pixels.foreach_get(dots)
    bpy.data.images.remove(image)
    return spilled(dots.reshape(SHEET, SHEET, 4))


def spilled(dots):
    """Lets the colours go on a little past the rim of what's printed."""
    dots, there = dots.copy(), dots[..., 3] > 0.5
    for _ in range(SPILL):
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near = np.roll(there, step, axis) & ~there
            dots[near] = np.roll(dots, step, axis)[near]
            there = there | near
    dots[..., 3] = 1
    return dots


def wearing(kind, sheets):
    """A material that shows these prints, in the way that a game file has them."""
    new = bpy.data.materials.new("printed")
    if new.node_tree is None:
        new.use_nodes = True
    tree = new.node_tree
    tree.nodes.clear()
    out, place = tree.nodes.new("ShaderNodeOutputMaterial"), tree.nodes.new("ShaderNodeUVMap")
    place.uv_map = SHEET_UV

    def picture(what, dots, colour=False):
        image = bpy.data.images.new(f"printed {what}", SHEET, SHEET, alpha=what == "color" and "alpha" in sheets, is_data=not colour)
        if colour:
            light = np.clip(dots[..., :3], 0, 1)
            dots = np.concatenate([np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055), dots[..., 3:]], 2)
        image.pixels.foreach_set(dots.astype(np.float32).ravel())
        image.pack()
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        tree.links.new(place.outputs[0], node.inputs["Vector"])
        return node

    colour = sheets["color"].copy()
    if "alpha" in sheets:
        colour[..., 3] = np.clip(sheets["alpha"][..., 0], 0, 1)
    base = picture("color", colour, True)
    if kind == "drawn":
        tree.links.new(base.outputs[0], out.inputs[0])
        return new
    coat = tree.nodes.new("ShaderNodeBsdfPrincipled")
    tree.links.new(coat.outputs[0], out.inputs[0])
    tree.links.new(base.outputs[0], coat.inputs["Base Color"])
    if "alpha" in sheets:
        tree.links.new(base.outputs[1], coat.inputs["Alpha"])
    apart = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(picture("shine", sheets["shine"]).outputs[0], apart.inputs[0])
    tree.links.new(apart.outputs[1], coat.inputs["Roughness"])
    tree.links.new(apart.outputs[2], coat.inputs["Metallic"])
    if "normal" in sheets:
        bumps = tree.nodes.new("ShaderNodeNormalMap")
        bumps.uv_map = SHEET_UV
        tree.links.new(picture("normal", sheets["normal"]).outputs[0], bumps.inputs["Color"])
        tree.links.new(bumps.outputs[0], coat.inputs["Normal"])
    if "glow" in sheets:
        power = max(float(np.percentile(sheets["glow"][..., :3].max(2), 99.9)), 1.0)
        tree.links.new(picture("glow", sheets["glow"] / [power, power, power, 1], True).outputs[0], coat.inputs["Emission Color"])
        coat.inputs["Emission Strength"].default_value = power
    return new
