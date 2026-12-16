"""Minimal intentionally off-centre assembly. Use move.py on this source."""

from gde import block, bpy


def enamel(name, value):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (*value, 1)
    return m


red = enamel("Red", (1.0, 0.12, 0.05))
white = enamel("Pale", (0.86, 0.91, 1.0))
bpy.context.scene.render.fps = 24
block((0.95, 0.5, 0.2), (0, 0, 0.6), name="Bar", bevel=0, mat=white)
for i, (x, y) in enumerate([(-0.38, -0.16), (0.38, -0.16), (0, 0.28)]):
    block((0.19, 0.2, 0.55), (x, y, 0.275 + 0.005 * (i == 2)), name="Leg%d" % i, bevel=0, mat=red)
# The slashes are a deliberate counterexample to detecting duplicates by box and count.
for deg in (-40, 40):
    block((0.6, 0.04, 0.07), (0, 0, 0.86), turned=(0, deg, 0), name="Slash", bevel=0, mat=red)
block((0.05, 0.05, 0.05), (1, 0, 0.7), name="DialMark", bevel=0, mat=white)
block((0.04, 0.04, 0.04), (1, -0.1, 0.7), name="Tip", bevel=0, mat=red)
block((0.04, 0.04, 0.04), (0.5, 0, 1.3), name="Elbow", bevel=0, mat=white)
