"""What a surface shows at any place on it: its colour, how rough and how metallic it is, how far one sees through it. Read from the pictures and numbers its material is made
of, before any light falls on it. What only Blender can work out, such as a pattern made by nodes, can't be read and says so."""
from typing import NamedTuple

import numpy as np

from gde.look import shows
import measure
import picture
from .eye import Eye
from .fact import Unsure

GREY = np.array([0.2126, 0.7152, 0.0722])


class ByCode(Exception):
    """This is worked out by a node, and no game file can carry that."""


class Seen(NamedTuple):
    """What some places on a surface show, one row for each. A colour that couldn't be read is nan."""

    colour: np.ndarray  # as amounts of light, (places, 3)
    there: np.ndarray  # how much of it is there: 0 where a picture cuts it away, 1 where it's whole
    clear: np.ndarray  # how much light goes through what is there, as through glass
    rough: np.ndarray
    metal: np.ndarray
    glow: np.ndarray  # the light it gives off by itself, (places, 3)
    drawn: np.ndarray  # whether it's the same in any light, as in a cartoon


class Corners(NamedTuple):
    """Places given by the triangle each is on and how much every corner of it counts there."""

    triangle: np.ndarray
    share: np.ndarray


class Paint:
    """The materials of a model, to be read at any of its places."""

    def __init__(self, model):
        self.model, self.dots, self.lists = model, {}, {}
        self.by_code = {}  # {a material: what in it only Blender can work out}

    def at(self, spots):
        """What a model shows at some of its places, given as Spots or Corners."""
        n = len(spots.triangle)
        colour, glow = np.full((n, 3), np.nan), np.zeros((n, 3))
        there, clear, rough, metal, drawn = np.ones(n), np.zeros(n), np.full(n, np.nan), np.full(n, np.nan), np.zeros(n, bool)
        which = self.model.material[spots.triangle]
        for i in np.unique(which):
            mine = np.flatnonzero(which == i)
            material = self.model.materials[i]
            here = Places(self, spots, mine, material.name if material else "")
            kind, what, *power = shows(material)
            if kind == "lit":
                for into, name, wide in (colour, "Base Color", 3), (rough, "Roughness", 1), (metal, "Metallic", 1), (there, "Alpha", 1), (clear, "Transmission Weight", 1):
                    here.read(what.inputs[name], wide, into)
                here.read(what.inputs["Emission Color"], 3, glow)
                strength = np.zeros(n)
                here.read(what.inputs["Emission Strength"], 1, strength)
                glow[mine] = np.nan_to_num(glow[mine]) * np.nan_to_num(strength[mine])[:, None]
            elif kind == "drawn":
                drawn[mine] = True
                here.read(what, 3, colour)
                if (cut := cut_out_by(material)) is not None:
                    here.read(cut, 1, there)
            elif material is None or material.node_tree is None:
                colour[mine], rough[mine], metal[mine] = 0.8, 0.5, 0.0  # what any engine shows for nothing
        return Seen(colour, np.nan_to_num(there, nan=1.0), np.nan_to_num(clear), rough, metal, glow, drawn)

    def relief(self, spots, asis=False):
        """How normal maps tip the surface at some of its places: along the picture, up it and out of the surface. nan where there is none. asis: what the picture says, however
        strongly the material uses it."""
        tips, which = np.full((len(spots.triangle), 3), np.nan), self.model.material[spots.triangle]
        for i in np.unique(which):
            kind, what, *_ = shows(self.model.materials[i])
            node = next((node for node in measure.nodes_behind(self.model.materials[i].node_tree, what.inputs["Normal"]) if node.type == "NORMAL_MAP" and node.space == "TANGENT"), None) if kind == "lit" else None
            if node is None or not node.inputs["Color"].is_linked or node.id_data != self.model.materials[i].node_tree:
                continue
            mine = np.flatnonzero(which == i)
            Places(self, spots, mine).read(node.inputs["Color"], 3, tips)
            tips[mine] = tips[mine] * 2 - 1
            if not asis:
                tips[mine, :2] *= node.inputs["Strength"].default_value
        return tips

    def hollows(self, spots):
        """How much of its surroundings each of some of its places sees by its map of ambient occlusion, nan where it wears none."""
        shade, which = np.full(len(spots.triangle), np.nan), self.model.material[spots.triangle]
        for i in np.unique(which):
            into = hollows_of(self.model.materials[i])
            if into and into.is_linked:
                Places(self, spots, np.flatnonzero(which == i)).read(into, 1, shade)
        return shade

    def layout(self):
        """For every triangle, where its corners lie on the picture that gives it its colour, or on another it wears, (triangles, 3, 2), and which of the pictures that is.
        nan where it has no layout and -1 where it wears no picture. And those pictures."""
        m, images = self.model, []
        lies, which = self.corners("sheets", "").copy(), np.full(len(m.at), -1)
        for i, material in enumerate(m.materials):
            nodes = pictures_of(material, "Base Color") or pictures_of(material, "Normal", "Roughness", "Metallic", "Emission Color", "Alpha")
            node = next((node for node in nodes if node.image.size[0]), None)
            mine = np.flatnonzero(m.material == i)
            if node is None or not len(mine):
                continue
            if node.image not in images:
                images.append(node.image)
            which[mine] = images.index(node.image)
            if node.inputs["Vector"].is_linked and node.id_data == material.node_tree:
                corners = Corners(np.repeat(mine, 3), np.tile(np.eye(3), (len(mine), 1)))
                try:
                    lies[mine] = Places(self, corners, np.arange(len(corners.triangle))).value(node.inputs["Vector"])[:, :2].reshape(-1, 3, 2)
                except ByCode:  # it isn't wrapped round the model by a layout at all
                    lies[mine] = np.nan
        return lies, which, images

    def of(self, image):
        """A picture's dots from the top down, as they're stored. The last gigabyte of them stays at hand, since a place can wear hundreds."""
        if image in self.dots:
            self.dots[image] = self.dots.pop(image)
        else:
            if not image.size[0]:
                raise ByCode(f"{image.name} can't be found")
            dots = np.empty(image.size[0] * image.size[1] * image.channels, np.float32)
            image.pixels.foreach_get(dots)
            dots = dots.reshape(image.size[1], image.size[0], image.channels)[::-1]
            self.dots[image] = dots.copy() if image.is_float else np.round(dots * 255).astype(np.uint8)
            if not image.is_dirty:
                image.buffers_free()  # Blender's own copy, which it reads again if somebody asks
            while len(self.dots) > 1 and sum(kept.nbytes for kept in self.dots.values()) > 1e9:
                del self.dots[next(iter(self.dots))]
        return self.dots[image]

    def corners(self, what, name):
        """Something that lies on the corners of every triangle, for the whole model: a layout from the sheets or a coat from the tints of its parts. Where a part has none it's nan."""
        if (what, name) not in self.lists:
            width, found = {"sheets": 2, "tints": 4}[what], []
            for part in self.model.close:
                held = getattr(part, what)
                own = held.get(name or (part.sheet if what == "sheets" else next(iter(held), "")))
                found.append(np.full((len(part.corners), 3, width), np.nan) if own is None else own)
            self.lists[what, name] = np.concatenate(found)
        return self.lists[what, name]


class Places:
    """Some places on one material, and what its nodes give there."""

    def __init__(self, paint, spots, mine, name=""):
        self.paint, self.mine, self.triangle, self.share, self.name = paint, mine, spots.triangle[mine], spots.share[mine], name

    def read(self, socket, width, into):
        """Puts what comes into a socket where it belongs, and leaves nan where only Blender could tell."""
        try:
            value = self.value(socket)
        except ByCode as why:
            into[self.mine] = np.nan
            self.paint.by_code.setdefault(self.name, set()).add(str(why))
            return
        value = np.asarray(value, float)
        if width == 1:
            into[self.mine] = grey(value) if value.ndim == 2 else value
        else:
            into[self.mine] = value[:, :3] if value.ndim == 2 else value[:, None]

    def value(self, socket, inside=()):
        """What comes into a socket: a number for each place, or a row of them. inside: the groups we're in, outermost first."""
        link = next((link for link in socket.links if not link.is_muted), None) if not socket.is_output else None
        if link is None and not socket.is_output:
            if not hasattr(socket, "default_value"):
                raise ByCode(socket.name)
            given = socket.default_value
            return np.tile(np.array(given, float), (len(self.mine), 1)) if hasattr(given, "__len__") else np.full(len(self.mine), float(given))
        out = socket if link is None else link.from_socket
        node = out.node
        read = getattr(self, "_" + node.type.lower(), None)
        if read is None or node.mute:
            raise ByCode(node.bl_label or node.type)
        return read(node, out, inside)

    def lying(self, name=""):
        """Where these places lie on a picture."""
        return np.einsum("ij,ijk->ik", self.share, self.paint.corners("sheets", name)[self.triangle])

    def _reroute(self, node, _, inside):
        return self.value(node.inputs[0], inside)

    def _group(self, node, out, inside):
        end = next((n for n in node.node_tree.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output), None) if node.node_tree else None
        if end is None:
            raise ByCode("an empty group")
        return self.value(next(s for s in end.inputs if s.identifier == out.identifier), (*inside, node))

    def _group_input(self, _, out, inside):
        if not inside:
            raise ByCode("a group's input")
        return self.value(next(s for s in inside[-1].inputs if s.identifier == out.identifier), inside[:-1])

    def _tex_image(self, node, out, inside):
        image = node.image
        if image is None or node.projection != "FLAT" or image.source not in ("FILE", "GENERATED"):
            raise ByCode(node.bl_label)
        way = node.inputs["Vector"]
        lies = self.value(way, inside)[:, :2] if way.is_linked else self.lying()
        dots = self.paint.of(image)
        wrap = {"REPEAT": 10497, "MIRROR": 33648}.get(node.extension, 33071)
        size = np.array(image.size, float)
        seen = picture.sample(dots, np.stack([lies[:, 0] * size[0] - 0.5, (1 - lies[:, 1]) * size[1] - 0.5], 1) if np.isfinite(lies).all() else self._nowhere(lies, size),
                              dict(wrapS=wrap, wrapT=wrap, magFilter=9728 if node.interpolation == "Closest" else 9729)).astype(float)
        seen = seen if image.is_float else seen / 255
        if node.extension == "CLIP":
            seen[((lies < 0) | (lies > 1)).any(1)] = 0
        if out.identifier == "Alpha":
            return seen[:, 3] if seen.shape[1] == 4 else np.ones(len(seen))
        colour = seen[:, :3] if seen.shape[1] >= 3 else np.repeat(seen[:, :1], 3, 1)
        return picture.to_linear(colour) if image.colorspace_settings.name.startswith("sRGB") and not image.is_float else colour

    def _nowhere(self, *_):
        raise ByCode("a picture without a layout")

    def _uvmap(self, node, _, __):
        return np.c_[self.lying(node.uv_map), np.zeros(len(self.mine))]

    def _tex_coord(self, node, out, _):
        if out.identifier != "UV" or node.from_instancer:
            raise ByCode(f"{node.bl_label} {out.name}")
        return np.c_[self.lying(), np.zeros(len(self.mine))]

    def _mapping(self, node, _, inside):
        place, move, turn, scale = (self.value(node.inputs[name], inside) if name in node.inputs else None for name in ("Vector", "Location", "Rotation", "Scale"))
        if node.vector_type != "POINT" or np.abs(turn[:, :2]).max() > 1e-6:
            raise ByCode(node.bl_label)
        x, y = (place[:, :2] * scale[:, :2]).T
        c, s = np.cos(turn[:, 2]), np.sin(turn[:, 2])
        return np.stack([c * x - s * y + move[:, 0], s * x + c * y + move[:, 1], np.zeros(len(x))], 1)

    def _painted(self, name, out):
        coat = self.paint.corners("tints", name)[self.triangle]
        if not np.isfinite(coat).all():
            raise ByCode("a coat of paint that isn't there")
        coat = np.einsum("ij,ijk->ik", self.share, coat)
        return coat[:, 3] if out.identifier == "Alpha" else coat[:, :3]

    def _attribute(self, node, out, _):
        if node.attribute_type != "GEOMETRY":
            raise ByCode(node.bl_label)
        return self._painted(node.attribute_name, out)

    def _vertex_color(self, node, out, _):
        return self._painted(node.layer_name, out)

    def _rgb(self, node, *_):
        return np.tile(np.array(node.outputs[0].default_value, float)[:3], (len(self.mine), 1))

    def _value(self, node, *_):
        return np.full(len(self.mine), float(node.outputs[0].default_value))

    def _separate_color(self, node, out, inside):
        if getattr(node, "mode", "RGB") != "RGB":
            raise ByCode(node.bl_label)
        return coloured(self.value(node.inputs[0], inside))[:, list(node.outputs).index(out)]

    _seprgb = _sepxyz = _separate_color

    def _combine_color(self, node, _, inside):
        if getattr(node, "mode", "RGB") != "RGB":
            raise ByCode(node.bl_label)
        return np.stack([single(self.value(one, inside)) for one in node.inputs][:3], 1)

    _combrgb = _combxyz = _combine_color

    def _invert(self, node, _, inside):
        share, colour = (self.value(one, inside) for one in node.inputs)
        colour, share = coloured(colour), single(share)[:, None]
        return colour * (1 - share) + (1 - colour) * share

    def _gamma(self, node, _, inside):
        colour, power = (self.value(one, inside) for one in node.inputs)
        return np.maximum(coloured(colour), 0) ** single(power)[:, None]

    def _rgbtobw(self, node, _, inside):
        return grey(coloured(self.value(node.inputs[0], inside)))

    def _clamp(self, node, _, inside):
        value, low, high = (single(self.value(one, inside)) for one in node.inputs)
        return np.clip(value, low, high)

    def _valtorgb(self, node, out, inside):
        share = single(self.value(node.inputs[0], inside)).clip(0, 1)
        ramp = np.array([node.color_ramp.evaluate(i / 1023) for i in range(1024)])[np.round(share * 1023).astype(int)]
        return ramp[:, 3] if out.identifier == "Alpha" else ramp[:, :3]

    def _mix_rgb(self, node, _, inside):
        return blended(node, *(self.value(node.inputs[name], inside) for name in ("Fac", "Color1", "Color2")), node.use_clamp)

    def _mix(self, node, _, inside):
        kind = {"RGBA": "Color", "FLOAT": "Float"}.get(node.data_type)
        if kind is None:
            raise ByCode(node.bl_label)
        share, a, b = (self.value(next(s for s in node.inputs if s.identifier == name), inside) for name in ("Factor_Float", f"A_{kind}", f"B_{kind}"))
        share = share.clip(0, 1) if node.clamp_factor else share
        if kind == "Float":
            return single(a) * (1 - share) + single(b) * share
        return blended(node, share, a, b, node.clamp_result)

    def _math(self, node, _, inside):
        do = {"ADD": np.add, "SUBTRACT": np.subtract, "MULTIPLY": np.multiply, "MINIMUM": np.minimum, "MAXIMUM": np.maximum, "LESS_THAN": np.less, "GREATER_THAN": np.greater,
              "ROUND": lambda a, _: np.floor(a + 0.5), "DIVIDE": lambda a, b: np.divide(a, b, out=np.zeros_like(a), where=b != 0), "POWER": lambda a, b: np.maximum(a, 0) ** b,
              "SQRT": lambda a, _: np.sqrt(np.maximum(a, 0)), "ABSOLUTE": lambda a, _: np.abs(a)}.get(node.operation)
        if do is None:
            raise ByCode(f"{node.bl_label} {node.operation.lower()}")
        a, b = (single(self.value(one, inside)) for one in node.inputs[:2])
        found = np.asarray(do(a, b), float)
        return found.clip(0, 1) if node.use_clamp else found


def blended(node, share, a, b, clamp):
    """Two colours put together the way a mix node is set to."""
    share, a, b = single(share)[:, None], coloured(a), coloured(b)
    do = {"MIX": lambda: b, "MULTIPLY": lambda: a * b, "ADD": lambda: a + b, "SUBTRACT": lambda: a - b, "SCREEN": lambda: 1 - (1 - a) * (1 - b), "DARKEN": lambda: np.minimum(a, b),
          "LIGHTEN": lambda: np.maximum(a, b), "DIFFERENCE": lambda: np.abs(a - b), "DIVIDE": lambda: np.divide(a, b, out=a.copy(), where=b != 0)}.get(node.blend_type)
    if do is None:
        raise ByCode(f"{node.bl_label} {node.blend_type.lower()}")
    found = a * (1 - share) + do() * share
    return found.clip(0, 1) if clamp else found


def grey(colour):
    return colour[:, :3] @ GREY


def single(value):
    return value if value.ndim == 1 else grey(value)


def coloured(value):
    return value[:, :3] if value.ndim == 2 else np.repeat(value[:, None], 3, 1)


def cut_out_by(material):
    """The socket that says how solid a drawn material is: what mixes it with a see-through one. None where nothing does."""
    pending = [link.from_node for node in material.node_tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output for link in node.inputs["Surface"].links]
    while pending:
        node = pending.pop()
        if node.type == "MIX_SHADER":
            clear = node.inputs[1].is_linked and node.inputs[1].links[0].from_node.type == "BSDF_TRANSPARENT"
            by = node.inputs[0].links[0].from_node.type if node.inputs[0].is_linked else ""
            if clear and by != "LIGHT_PATH":
                return node.inputs[0]
            pending += [half.links[0].from_node for half in node.inputs[1:] if half.is_linked]
    return None


def is_clear(material):
    """Whether a game draws it as something to see through, whatever its picture has there."""
    kind, what, *_ = shows(material)
    if kind == "lit":
        alpha, through = what.inputs["Alpha"], what.inputs["Transmission Weight"]
        return alpha.is_linked or alpha.default_value < 0.999 or through.is_linked or through.default_value > 0.001
    return kind == "drawn" and cut_out_by(material) is not None


def pictures_of(material, *inputs):
    """The nodes whose picture leads into one of these inputs of a material, such as "Base Color". What is drawn without light has only that one."""
    kind, what, *_ = shows(material)
    if kind == "lit":
        return [node for name in inputs if name in what.inputs for node in measure.image_nodes(material.node_tree, what.inputs[name])]
    if kind != "drawn" or "Base Color" not in inputs:
        return []
    if not what.is_output:
        return list(measure.image_nodes(material.node_tree, what))
    return [what.node] if what.node.type == "TEX_IMAGE" and what.node.image else [node for one in what.node.inputs for node in measure.image_nodes(material.node_tree, one)]


def hollows_of(material):
    """The socket a material's ambient occlusion comes in by. Blender has no use for it, so its glTF tools keep it on a group of nodes beside the rest. None where there is none."""
    for node in material.node_tree.nodes if material and material.node_tree else ():
        if node.type == "GROUP" and node.node_tree and node.node_tree.name.startswith(("glTF Material Output", "glTF Settings")) and "Occlusion" in node.inputs:
            return node.inputs["Occlusion"]
    return None


def heights_of(material):
    """The nodes whose picture says how far a material stands out: what bumps are made from, or what moves the surface itself."""
    if not material or not material.node_tree:
        return []
    into = [node.inputs["Height"] for node in measure.nodes_behind(material.node_tree) if node.type == "BUMP" and node.id_data == material.node_tree]
    into += [node.inputs["Displacement"] for node in material.node_tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output]
    return [node for one in into for node in measure.image_nodes(material.node_tree, one)]


def painted_on_corners(material):
    """Whether a material takes its colour from paint that lies on the corners of the mesh."""
    kind, what, *_ = shows(material)
    into = what.inputs["Base Color"] if kind == "lit" else what
    if into is None:
        return False
    behind = [into.node, *measure.nodes_behind(material.node_tree)] if into.is_output else measure.nodes_behind(material.node_tree, into)
    return any(node.type == "VERTEX_COLOR" or node.type == "ATTRIBUTE" and node.attribute_type == "GEOMETRY" for node in behind)


def detail(dots, lies):
    """How often a picture could be halved and still hold everything that's in it, from 0 to 3, where a model covers it. lies: the triangles on it, (triangles, 3, 2).

    A picture has about as much in its finest marks as in those twice their size, and so on up. One that was blown up, or painted soft, has next to nothing in the finest. Where
    next to nothing begins was set on 42 photographed textures and then tried on 165: 98 of 100 came out right as they were, and 9 of 10 blown up from a half, a quarter or an eighth."""
    size, rng, high, wide = 128, np.random.default_rng(0), *dots.shape[:2]
    if min(high, wide) < size:
        raise Unsure("its picture is too small to tell")
    room = flat_area(lies)
    fade, turns = np.hanning(size + 2)[1:-1], np.fft.fftfreq(size)
    how_fine = np.hypot(turns[:, None], turns)
    found, blocks = np.zeros(4), np.zeros((3, 2))
    for u, v in (lies[rng.choice(len(lies), 40, p=room / room.sum())].mean(1) % 1).tolist():
        y, x = (int(np.clip(at - size / 2, 0, side - size)) // 8 * 8 for at, side in (((1 - v) * high, high), (u * wide, wide)))
        some = dots[y : y + size, x : x + size, :3].astype(float).mean(2)
        for k in range(3):  # how much changes within blocks of 2, 4 and 8 dots, and how much from one block to the next
            step = np.abs(np.diff(some, axis=1))
            rim = np.arange(1, size) % 2 ** (k + 1) == 0
            blocks[k] += step[:, ~rim].mean(), step[:, rim].mean()
        much = np.abs(np.fft.fft2((some - some.mean()) * fade * fade[:, None])) ** 2
        found += [much[(how_fine >= 0.3 / 2**k) & (how_fine < 0.5 / 2**k)].sum() for k in range(4)]
    if not found[1:].any():
        raise Unsure("its picture is too even to tell")
    empty = (np.sqrt(found[:-1]) < 0.36 * np.sqrt(found[1:])) | (blocks[:, 0] < 0.1 * blocks[:, 1])
    return int(np.flatnonzero(empty).max(initial=-1)) + 1


def flat_area(lies):
    """The area of triangles on their picture, in whatever they're given in."""
    a, b = lies[:, 1] - lies[:, 0], lies[:, 2] - lies[:, 0]
    return np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2


class Sheet(NamedTuple):
    """How a model covers one of its pictures."""

    name: str
    size: int  # how many dots it has
    used: float  # the share of them the model covers
    twice: float  # and the share it covers in two places or more
    room: np.ndarray  # how many empty dots lie between a patch and the next, up to REACH, at many places on the rims


REACH = 8


def covered(image, lies, patch):
    """The Sheet of one picture. lies: the triangles on it, (triangles, 3, 2). patch: which patch each belongs to."""
    size = np.array(image.size[:], float)
    lies = (lies - np.floor(lies.reshape(-1, 2).min(0) + 1e-3)) * size
    # What was built once and placed a hundred times lies on the picture a hundred times over, so each such triangle is looked at once and counted for all of them.
    corners = np.round(lies * 100).astype(np.int64)
    corners = np.take_along_axis(corners, np.lexsort((corners[..., 1], corners[..., 0]), axis=1)[..., None], 1).reshape(-1, 6)
    order = np.lexsort(corners.T)
    starts = np.flatnonzero(np.r_[True, (corners[order][1:] != corners[order][:-1]).any(1)])
    copies, patch = np.diff(np.r_[starts, len(order)]), np.minimum.reduceat(patch[order], starts)
    lies = np.concatenate([lies[order[starts]], np.zeros((len(starts), 3, 1))], 2)
    dots = int(min(size.max(), 1024))
    times = np.zeros(dots**2)
    for dot, triangle, *_ in Eye(lies, 0, 90, (*size / 2, 0), size.max() / 2, dots).hits():
        times += np.bincount(dot, copies[triangle], dots**2)
    whole = dots**2 * size.min() / size.max()
    return Sheet(image.name, int(size.prod()), float((times > 0).sum() / whole), float((times > 1.5).sum() / whole), room_between(lies, patch))


def windows(lies, wide=128, many=40):
    """Small squares of a picture at random places on the rims of its patches, dot for dot, as (their lower left corner, the triangles that may lie there, how to look at those). lies:
    the triangles in dots of the picture, (triangles, 3, 3)."""
    sides = np.round(np.stack([lies[..., :2], np.roll(lies[..., :2], -1, 1)], 2).reshape(-1, 2, 2) * 100).astype(np.int64)
    turned = (sides[:, 0, 0] > sides[:, 1, 0]) | (sides[:, 0, 0] == sides[:, 1, 0]) & (sides[:, 0, 1] > sides[:, 1, 1])
    sides[turned] = sides[turned, ::-1]
    order = np.lexsort(sides.reshape(-1, 4).T)
    new = np.r_[True, (sides[order][1:] != sides[order][:-1]).any((1, 2))]
    rims = sides[order[new & np.r_[new[1:], True]]] / 100  # a side no other triangle shares
    long = np.linalg.norm(rims[:, 1] - rims[:, 0], axis=1)
    if not long.sum() > 0:
        return
    rng = np.random.default_rng(0)
    pick, low, high = rims[rng.choice(len(rims), many, p=long / long.sum())], lies[..., :2].min(1), lies[..., :2].max(1)
    for corner in np.round(pick[:, 0] + (pick[:, 1] - pick[:, 0]) * rng.random((many, 1)) - wide / 2):
        near = np.flatnonzero(((high > corner) & (low < corner + wide)).all(1))
        yield corner, near, Eye(lies[near], 0, 90, (*(corner + wide / 2), 0), wide / 2, wide)


def room_between(lies, patch):
    """How many empty dots lie between the rim of a patch and the nearest other one, up to REACH, at the places on the rims that some windows show. lies: the triangles in dots of the
    picture, (triangles, 3, 3)."""
    wide, found = 128, []
    for _, near, eye in windows(lies, wide):
        hits = list(eye.hits())
        if not hits:
            continue
        dot = np.concatenate([dot for dot, *_ in hits])
        names, of = np.unique(patch[near][np.concatenate([triangle for _, triangle, *_ in hits])], return_inverse=True)
        first = np.full(wide**2, len(names))
        np.minimum.at(first, dot, of.reshape(-1))
        # Where several lie on each other the first one counts, so that copies of one patch are one. What sticks out from under a copy is nothing of its own.
        whole, shown = (np.bincount(some, minlength=len(names)) for some in (of.reshape(-1), of.reshape(-1)[of.reshape(-1) == first[dot]]))
        first = np.r_[np.where(shown < 0.5 * whole, -2, np.arange(len(names))), -1][first].reshape(wide, wide)
        inner = first[REACH:-REACH, REACH:-REACH]
        beside = lambda dy, dx: first[REACH + dy : wide - REACH + dy, REACH + dx : wide - REACH + dx]
        rim = (inner >= 0) & np.logical_or.reduce([beside(dy, dx) != inner for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0))])
        gap = np.full(inner.shape, REACH)
        for far in range(REACH, 0, -1):
            for dy in range(-far, far + 1):
                for dx in range(-far, far + 1) if abs(dy) == far else (-far, far):
                    other = beside(dy, dx)
                    gap[(other >= 0) & (other != inner)] = far - 1
        found.append(gap[rim])
    return np.concatenate(found) if found else np.zeros(0)


def past_the_rims(dots, lies, reach=16):
    """How many dots the paint of a picture goes on past the rims of the patches before the empty ground of the sheet begins, up to reach. None where there is no such ground, or where
    it has a colour the model wears itself, so that nobody could see it creep in. dots: the picture from the top down. lies: the triangles on it, (triangles, 3, 2)."""
    high, wide_, wide = *dots.shape[:2], 128
    lies = np.concatenate([(lies - np.floor(lies.reshape(-1, 2).min(0) + 1e-3)) * (wide_, high), np.zeros((len(lies), 3, 1))], 2)
    far, seen, worn = [], [], []
    for corner, _, eye in windows(lies, wide):
        covered = eye.covered()
        away, grown = np.where(covered, 0, reach + 1), covered
        for step in range(1, reach + 1):
            padded = np.pad(grown, 1)
            grown = np.logical_or.reduce([padded[1 + y : 1 + y + wide, 1 + x : 1 + x + wide] for y in (-1, 0, 1) for x in (-1, 0, 1)])
            away[grown & (away > step)] = step
        rows, columns = np.meshgrid(high - (corner[1] + wide) + np.arange(wide), corner[0] + np.arange(wide), indexing="ij")
        # Near the edge of the window something may lie just outside it, so only the middle counts.
        inside = (rows >= 0) & (rows < high) & (columns >= 0) & (columns < wide_)
        inside[:reach], inside[-reach:], inside[:, :reach], inside[:, -reach:] = False, False, False, False
        for mine, into in (inside & (away > 0), seen), (inside & (away == 0), worn):
            colour = dots[rows[mine].astype(int), columns[mine].astype(int), :3]
            into.append((colour * 255 if colour.dtype.kind == "f" else colour).round().astype(np.int64) @ (65536, 256, 1))
        far.append(away[inside & (away > 0)])
    far, seen, worn = (np.concatenate(some) if some else np.zeros(0, np.int64) for some in (far, seen, worn))
    if not len(seen):
        return None
    colours, count = np.unique(seen, return_counts=True)
    empty = colours[count.argmax()]
    ground, beyond = seen == empty, far > reach / 2
    if ground.mean() < 0.3 or beyond.any() and ground[beyond].mean() < 0.5 or len(worn) and (worn == empty).mean() > 0.02:
        return None
    share = [ground[far == step].mean() if (far == step).any() else 0.0 for step in range(1, reach + 1)]
    return next((step for step, part in enumerate(share) if part > 0.5), reach)
