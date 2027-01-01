"""Show a measured neighbourhood. Materials for the context and a separate solid coat for examining an actual join."""
from types import SimpleNamespace

import numpy as np

from looks.survey import LOOK
from paper import paint
from rigs import framing
import studio
from ties import highest_first


def coat(colour, opacity=1.0):
    material = studio.matte("neighbour", paint.colour(colour) ** 2.2)
    if opacity < 1:
        nodes, link = material.node_tree.nodes, material.node_tree.links.new
        surface = studio.surface_output(material).inputs["Surface"]
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = opacity
        link(nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        link(surface.links[0].from_socket, mix.inputs[2])
        link(mix.outputs[0], surface)
    return material


class Surroundings:
    """Each piece keeps its graph ID. Only the chosen side of a join appears in its close-up."""

    def __init__(self, rest, styles):
        self.others = []
        coats = {}

        def material(colour, opacity):
            if (colour, opacity) not in coats:
                coats[colour, opacity] = coat(colour, opacity)
            return coats[colour, opacity]

        for i, ob, role in rest:
            style = styles.get(i)
            if not style:
                ob.hide_render = True
                continue
            colour = style["colour"]
            solid = material(colour, 1)
            context = material(colour, style["opacity"]) if style["shown"] else None
            ob.data.materials.clear()
            ob.data.materials.append(solid)
            self.others.append((i, ob, solid, context, role))

    def show(self, alone=False, join=None, across=False):
        for i, ob, solid, context, role in self.others:
            material = context
            if join is not None:
                material = solid if i == join and role == "join" else None
            ob.hide_render = alone or material is None or (role == "across" and not across)
            if not ob.hide_render and ob.data.materials[0] != material:
                ob.data.materials[0] = material


def labels(tree, ids, aim, width, angles, far):
    """Aim a few thousand rays through the picture. Name only things the camera hits first, at a point on their visible surface."""
    if tree is None:
        return []
    right, high, way = framing.axes(*angles).T
    eye = aim + way * far
    steps = (np.arange(48) + 0.5) / 48 - 0.5
    origins = eye + (steps[None, :, None] * right - steps[:, None, None] * high) * width
    hits = [tree.ray_cast(point, -way)[2] for point in origins.reshape(-1, 3)]
    grid = np.array([ids[i] if i is not None else 0 for i in hits]).reshape(48, 48)
    result = []
    for i in highest_first(np.bincount(grid.ravel())):
        if not i:
            continue
        places = np.argwhere(grid == i)
        if len(places) < 5:
            break
        away = np.linalg.norm(places - places.mean(0), axis=1)
        order = np.argsort(away, kind="stable")
        result.append((int(i), (places[order[::max(1, len(order) // 80)]] + 0.5) / 48))
        if len(result) == 8:
            break
    return result


def caption(tile, spots, graph, styles, mask):
    """Fit short names and distance numbers clear of the part itself, one another and the edge."""
    side = len(tile)
    sheet = paint.Sheet(side, 1)
    sheet.dots = tile[:, :, :3]
    size = max(13, side // 35)
    busy = mask.copy()
    busy[:side // 12] = True
    written = []
    for i, places in spots:
        name = graph.names[i]
        text = f"{graph.distance.get(i, '–')}  {name}"
        if paint.letters.width(text, "bold", size) > side * 0.55:
            text = f"{graph.distance.get(i, '–')}  @{i}"
        width = int(paint.letters.width(text, "bold", size)) + 18
        height = size + 10
        for y, x, before in ((y, x, before) for y, x in (places * side).astype(int) for before in (False, True)):
            left = x - width + 4 if before else x - 4
            top = min(side - height - 2, y - height // 2)
            if left < 2 or left + width > side - 2 or top < 2 or busy[top:top+height, left:left+width].any():
                continue
            busy[top-2:top+height+2, left-2:left+width+2] = True
            box = tile[top:top+height, left:left+width, :3]
            box[:] = 0.12 * box + 0.88 * paint.colour(LOOK["ground"])
            tint = paint.colour(styles[i]["colour"])
            box[:, slice(-5, None) if before else slice(5)] = tint
            sheet.words(SimpleNamespace(text=text, x=left+10, y=top+size+2, face="bold", size=size, within=None, spread=0, colour=LOOK["type"], fade=1))
            written.append(name)
            break
    return written
