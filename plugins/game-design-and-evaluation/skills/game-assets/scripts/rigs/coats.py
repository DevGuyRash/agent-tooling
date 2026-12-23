"""What a model wears for its pictures: one material all over, for what its own would hide, or its own drawn as a game draws them.

What it's made of stays untouched by the first, since each object is only told to wear something else, and what is cut out of its surfaces, such as the
holes in a fence, stays cut out.
"""
from __future__ import annotations

from functools import partial

import bpy

from .nodes import Tree
from .reading import inside_out, shader_of

COATS = {  # colour, metal, roughness
    "clay": ((0.42, 0.40, 0.375), 0.0, 0.62),
    "mirror": ((0.92, 0.92, 0.92), 1.0, 0.04),
    "black": ((0.0015, 0.0015, 0.002), 0.0, 1.0),
}


def dress(rig, coat):
    worn = {None: _plain(rig, coat)}
    for ob in rig.model.objects:
        if not ob.material_slots:  # nobody has dressed it yet
            ob.data.materials.append(None)
            rig.undo.append(partial(ob.data.materials.pop, index=0))
        for slot in ob.material_slots:
            own = slot.material
            if own not in worn:
                worn[own] = _cut_like(rig, own, coat) if own.use_backface_culling or _has_holes(own) else worn[None]
            rig.change(slot, "link", "OBJECT")
            rig.change(slot, "material", worn[own])


def as_in_a_game(objects):
    """Leaves out what a game leaves out: the backs of one-sided surfaces, and the shade of an ink outline, which is drawn as a shell round the model that's
    turned inside out. The renderer that follows rays draws both, and a cartoon in its outline comes out black. Whatever says itself what its back is
    like is left as it is, and so is what this was done to before. Gives what it takes to undo it."""
    undo, shells = [], inside_out(objects)
    for material in bpy.data.materials:
        tree = material.node_tree
        if not (material.users and tree and material.use_backface_culling) or material.library:
            continue
        out = next((node for node in tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output), None)
        told = any(node.type == "NEW_GEOMETRY" and node.outputs["Backfacing"].is_linked for node in tree.nodes)
        if told or out is None or not out.inputs["Surface"].is_linked:
            continue
        own, before = out.inputs["Surface"].links[0].from_socket, {node.name for node in tree.nodes}
        t = Tree(material, clear=False)
        looked_at, back = t("LightPath", out="Is Camera Ray"), t("NewGeometry", out="Backfacing")
        there = t.sums(back, ("SUBTRACT", 1, None), ("MULTIPLY", looked_at)) if material in shells else t.sums(back, ("MULTIPLY", looked_at), ("SUBTRACT", 1, None))
        tree.links.new(t("MixShader", there, t("BsdfTransparent"), own), out.inputs["Surface"])
        new = [node.name for node in tree.nodes if node.name not in before]
        undo.append(partial(_as_it_came, material, out.name, own.node.name, list(own.node.outputs).index(own), new))
    return undo


def _as_it_came(material, out, node, socket, new):
    tree = material.node_tree
    if out in tree.nodes and node in tree.nodes:
        tree.links.new(tree.nodes[node].outputs[socket], tree.nodes[out].inputs["Surface"])
    for name in new:
        if name in tree.nodes:
            tree.nodes.remove(tree.nodes[name])


def _surface(t, coat):
    colour, metal, rough = COATS[coat]
    return t("Emission", colour) if coat == "black" else t("BsdfPrincipled", {"Base Color": colour, "Metallic": metal, "Roughness": rough})


def _plain(rig, coat):
    material = rig.make("materials", coat)
    t = Tree(material)
    t("OutputMaterial", _surface(t, coat))
    return material


def _has_holes(material):
    """Whether something can be seen through a material in places."""
    if not material.node_tree:
        return False
    shader = shader_of(material)
    alpha = shader and shader.inputs.get("Alpha")
    return bool(alpha and (alpha.is_linked or alpha.default_value < 1)) or any(node.type == "BSDF_TRANSPARENT" for node in material.node_tree.nodes)


def _cut_like(rig, own, coat):
    """A copy of a material with the coat in the place of what it's made of, let through where the original lets something through."""
    material = rig.keep(own.copy())
    material.name = rig.named(coat)
    shader, t = shader_of(material), Tree(material, clear=False)
    if shader is None:
        return material
    surface, alpha = _surface(t, coat), shader.inputs.get("Alpha")
    if alpha and (alpha.is_linked or alpha.default_value < 1):
        surface = t("MixShader", alpha.links[0].from_socket if alpha.is_linked else alpha.default_value, t("BsdfTransparent"), surface)
    for link in list(shader.outputs[0].links):
        material.node_tree.links.new(surface, link.to_socket)
    return material
