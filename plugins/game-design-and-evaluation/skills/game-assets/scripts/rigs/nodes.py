"""A short way to write Blender's node trees, for the room, the coats and what stands about on the stage."""
from __future__ import annotations

import bpy

MARK = "rig "  # what the names of everything that a set-up adds begin with


class Tree:
    """A node tree being written. Calling it adds a node and gives what comes out of that, to go into the next one."""

    def __init__(self, block, clear=True):
        """block: a material, a world or a group. clear: whether to throw away what's in it."""
        if not isinstance(block, bpy.types.NodeTree) and block.node_tree is None:  # before Blender 5 one has to be asked for
            block.use_nodes = True
        self.tree = block if isinstance(block, bpy.types.NodeTree) else block.node_tree
        if clear:
            self.tree.nodes.clear()

    def __call__(self, kind, *given, out=0, **settings):
        """A node by Blender's name without its ShaderNode, with what goes into it in order, or by name or number in a dict. Each is a number, a
        colour or what another node gave, and None leaves an input as it is. out: which of its outputs to give."""
        node = self.tree.nodes.new(kind if kind.startswith("NodeGroup") else "ShaderNode" + kind)
        for name, value in settings.items():
            setattr(node, name, value)
        for place, value in enumerate(given):
            for socket, one in value.items() if isinstance(value, dict) else [(place, value)]:
                if isinstance(one, bpy.types.NodeSocket):
                    self.tree.links.new(one, node.inputs[socket])
                elif one is not None:
                    into = node.inputs[socket]
                    into.default_value = (*one, 1)[: len(into.default_value)] if hasattr(one, "__len__") else one
        return node.outputs[out] if node.outputs else node

    def sums(self, value, *steps):
        """One sum after another worked on a value, as ("MULTIPLY", 2), by the names Blender's Math node has for them. The value comes first in
        each unless a None says where, so ("SUBTRACT", 1, None) takes it from 1."""
        for how, *others in steps:
            given = [value if other is None else other for other in others] if None in others else [value, *others]
            value = self("Math", *given, operation=how)
        return value

    def ramp(self, value, low, high, first=0.0, last=1.0):
        """From first to last while a value goes from low to high, starting and stopping so gently that neither can be seen."""
        return self("MapRange", value, low, high, first, last, interpolation_type="SMOOTHERSTEP")

    def mix(self, share, one, other):
        """From one colour to another."""
        return self("Mix", {0: share, 6: one, 7: other}, out=2, data_type="RGBA")
