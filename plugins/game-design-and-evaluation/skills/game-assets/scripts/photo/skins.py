"""Dresses a model for a picture: puts one of the coats of coats.py on its surface, on the model as it stands or in another shape. Runs inside Blender. Everything it puts on is a
copy, so whatever a model wore before can be put back on."""
from contextlib import contextmanager
from functools import partial
from typing import NamedTuple

import bpy
from mathutils import Matrix, Vector
import numpy as np

import belongings
from facts import everywhere
from looks.colour import in_light
import measure
from rigs.nodes import Tree
import ties

from . import axes, bounds, coats, shapes, solids, stages
from .shapes import PAINTED
from .reading import outermost

CLAY = (0.62, 0.60, 0.565)
PAPER = (0.70, 0.69, 0.665)  # what lines are drawn on
LINES = (0.012, 0.016, 0.03)


class Wardrobe:
    def __init__(self, model, objects):
        """model: a photo.reading.Opened. objects: what it's made of. This has to be made while there's nothing else in the scene yet."""
        self.mine = set(bpy.context.scene.objects)
        self.placed = any(ob.is_instancer for ob in self.mine)  # whether some of it is only put there, as copies of what's kept elsewhere, which can't be dressed by themselves
        self.model, self.objects = model, [*objects, *(ob for ob in self.mine if ob.is_instancer and ob not in objects and not ob.hide_render)]
        self.outline = [tuple(point) for point in outermost(model.points())]
        self.scale, self.foot = model.scale, np.array(model.foot) * model.scale  # how long a metre is in the scene, and where the middle of its floor is
        self.own = {ob: [slot.material for slot in ob.material_slots] for ob in self.objects}
        self.copies, self.lines, self.deep = {}, [], []
        self.inked = bool(model.subject.surface.ink.any())
        self.body, self.held, self.stood = None, None, None  # its surface in plain meshes, the pose that's in, and the shape it has been given
        self.sides = None  # see sided()
        self.under = []  # and the same once more, where what it's made of can't be dressed
        self.others = {}  # what stands in for it in some shapes, {(the shape, how much of it): its objects}
        self.painted = set()  # what the body has been painted with
        self.shown = self.objects  # what stands in the scene for it now
        self.flight, self.props = None, {}  # its skin on the way to its sheet, and what else stands in some pictures, by name
        self.faces, self.now = {}, ("", 0.0)  # how far each of the shapes its face can take is on by itself, and the movement and the moment it's held at

    # --- what stands there ---------------------------------------------------------------------------------------------------------------

    def wear(self, shot, line=1.0):
        """Dresses it for a Shot, in the pose it has. line: how thick the lines between triangles are, in dots. Gives back what coats.py says of its coat."""
        shape, coat = coats.worn(shot.skin)
        much, self.now = shot.much or (coats.SHAPES[shape].usual if shape else 0.0), (shot.clip, shot.at)
        self.pull(round(much) if shape == "face" else 0)
        if shape in ("blocks", "melted", "sheet"):
            stands = self.other(shape, round(much, 4))
        elif shape in ("apart", "unwrapped") or coat in PAINTS or coat == "overdraw" or self.placed and coat != "own" or self.inked and coat not in coats.INKED:
            stands = self.body_in(shape, much, shot, fine=coat == "hollows")
        else:
            stands = self.objects
        if coat in PAINTS and coat not in self.painted:
            PAINTS[coat](self, self.body)
            self.painted.add(coat)
        self.show(stands + self.beside(shape, coat, much, shot))
        self.dress(stands, "own" if coats.COATS[coat].screen else coat, both=shape == "unwrapped")
        self.look_at(shot)
        for node in self.lines:
            node.inputs["Size"].default_value = line
        return coats.COATS[coat]

    def look_at(self, shot):
        """Tells the coats that depend on it where the camera is: how near the nearest and how far the farthest of the model lies."""
        if self.deep:
            back = np.array(axes(shot.around, shot.up)[2])
            along = np.array(self.outline) @ back * self.scale
            for ends, way in self.deep:
                ends.inputs["From Min"].default_value, ends.inputs["From Max"].default_value = float(along.max()), float(along.min())
                for i in range(3):
                    way.inputs[i].default_value = float(back[i])

    def show(self, objects):
        self.shown, shown = objects, set(objects)
        every = [*self.objects, *self.under, *(self.body.objects if self.body else ()), *(ob for some in (*self.others.values(), *self.props.values()) for ob in some)]
        for ob in every:
            ob.hide_render = ob not in shown

    @contextmanager
    def alone(self):
        """Leaves nothing in the scene but the model itself, for whatever reads it there, and then puts everything back."""
        before, away = self.shown, [ob for ob in bpy.context.scene.objects if ob not in self.mine and not ob.hide_render]
        self.show(self.objects)
        for ob in away:
            ob.hide_render = True
        try:
            yield
        finally:
            for ob in away:
                ob.hide_render = False
            self.show(before)

    def pull(self, number):
        """Its face in one of the shapes it can take, counted from 1, or as it is by itself for 0."""
        if number:
            chosen = stages.shapes_of_face(self.objects)
            if number > len(chosen):
                raise ValueError(f"its face can take {len(chosen)} shapes, so there's no number {number}" if chosen else "its face can't take any shapes")
            self.faces = self.faces or {key: key.value for keys in chosen.values() for key in keys}
            for name, keys in chosen.items():
                for key in keys:
                    key.value = float(name == list(chosen)[number - 1])
        elif self.faces:
            for key, value in self.faces.items():
                key.value = value
            self.faces = {}
            self.model.pose(*self.now)  # where a movement has a say in it, that goes first again

    def known(self, find):
        """What the statistics library finds out about the model. It reads what's in the scene, so the model stands there by itself and at rest for as long as that takes."""
        self.model.pose()
        try:
            with self.alone():
                return find(stages.known(self.model))
        finally:
            self.model.pose(*self.now)

    def body_in(self, shape, much, shot, fine=False):
        """Its surface in plain meshes, in the pose and the shape of a shot. fine: whether its faces have to be small."""
        clip, at = ("", 0.0) if shape == "unwrapped" else (shot.clip, shot.at)
        pose = clip, at, much if shape == "face" else 0, fine
        if self.held != pose:
            if self.body:
                self.show(self.objects)
                self.forget(self.body.objects)
                self.body.remove()
            if (clip, at) != (shot.clip, shot.at):
                self.model.pose(clip, at)
            self.dress(self.objects, "own")
            with self.alone():
                self.body, self.flight = shapes.Body(), None
            if self.inked:
                self.body.vanish(self.model.subject.surface.kept[self.model.subject.surface.ink])
            if fine:
                self.body.refine(1.6 * NEAR * self.model.reach * self.scale)
            self.own.update((ob, [slot.material for slot in ob.material_slots]) for ob in self.body.objects)
            self.held, self.stood, self.painted = pose, None, set()
        stands = shape, much, (shot.around, shot.up, shot.far) if shape == "unwrapped" else ()
        if self.stood != stands:
            self.body.stand(self.points(shape, much, shot))
            self.stood = stands
        return self.body.objects

    def points(self, shape, much, shot):
        """Where every point of the body is in a shape."""
        if shape == "apart":
            return shapes.apart(self.body, self.known(partial(stages.shells, self.body)), self.foot, much)
        if shape == "unwrapped":
            return self.peeled(shot).at(much)
        return self.body.points

    def peeled(self, shot):
        """Its skin on the way to its sheet, which hangs beside it square to the camera."""
        view = shot.around, shot.up, shot.far
        if self.flight and self.flight[0] == view:
            return self.flight[1]
        (lies, which, images), worn, patches = self.known(lambda m: (m.layout, m.material, m.patches))
        lies = on_one_sheet(lies, which if len(images) else worn)
        lies[self.model.subject.surface.kept[self.model.subject.surface.ink]] = np.nan
        self.body.stand(self.body.points)
        self.dress(self.body.objects, "own")  # what it wears when it's cut is what it owns from then on
        at = self.body.cut(lies)
        self.own.update((ob, [slot.material for slot in ob.material_slots]) for ob in self.body.objects)
        self.painted = set()
        patch = np.zeros(len(at), int)
        patch[self.body.corners] = np.unique(patches, return_inverse=True)[1].reshape(-1)[:, None]
        right, over, back = (np.array(axis) for axis in axes(shot.around, shot.up))
        across, up, side = coats.sheet_beside(bounds(self.outline, *view))
        sheet = self.foot + (right * across + over * up) * self.scale, side * self.scale
        flight = shapes.Flight(self.body, at, patch, sheet, right, over, back, self.model.reach * self.scale * 0.0025)
        self.flight = view, flight
        self.put("paper", [shapes.paper(sheet, right, over, back)])
        self.put("pattern", shapes.lines(*flight.rims(self.body.corners), side * self.scale * 0.0016))
        return flight

    def put(self, name, objects):
        """Things that stand beside the model in some pictures, in place of what went by that name before."""
        self.drop(self.props.pop(name, ()))
        material = bpy.data.materials.get("look " + name)
        if material is None:
            material = bpy.data.materials.new("look " + name)
            t = Tree(material)
            t("OutputMaterial", PROPS[name](t))
        for ob in objects:
            ob.data.materials.clear()
            ob.data.materials.append(material)
            if not ob.users_collection:
                bpy.context.scene.collection.objects.link(ob)
        self.props[name] = objects

    def beside(self, shape, coat, much, shot):
        """What else stands in a picture."""
        if shape == "unwrapped":  # the body, bare where its skin has left
            if self.placed and not self.under:
                with self.alone():
                    self.under = shapes.Body("what's under its skin").objects
                self.own.update((ob, [slot.material for slot in ob.material_slots]) for ob in self.under)
            self.dress(self.under or self.objects, "bare")
            return [*(self.under or self.objects), *self.props["paper"], *self.props["pattern"]]
        if shape == "bones" and (joints := stages.joints(self.model, shot.clip, shot.at)):
            points, faces, whose = shapes.skeleton(joints, self.model.reach, much)
            mesh = bpy.data.meshes.new("bones")
            mesh.from_pydata((points * self.scale + self.foot).tolist(), [], faces)
            held = mesh.attributes.new(PAINTED + "weights", "FLOAT_COLOR", "POINT")
            held.data.foreach_set("color", np.c_[coloured(whose), np.ones(len(whose))].astype(np.float32).ravel())
            self.put("bones", [bpy.data.objects.new("bones", mesh)])
            return self.props["bones"]
        if shape == "bumper":
            if "bumper" not in self.props:
                file = belongings.bumper(self.model.path)
                if not file or not file.is_file():
                    raise ValueError("no simple shape to bump into lies beside it")
                self.put("bumper", shapes.bumper(file))
            return self.props["bumper"]
        if coat == "overdraw":
            self.put("behind", self.behind(shot))
            return self.props["behind"]
        for name, thick in DRAWN.get(coat, {}).items():
            if name not in self.props:
                ends = self.uninked(self.known(getattr(everywhere, name))) * self.scale
                self.put(name, shapes.lines(ends[:, 0], ends[:, 1], thick * self.model.reach * self.scale))
        return [ob for name in DRAWN.get(coat, {}) for ob in self.props[name]]

    def uninked(self, ends):
        """Lines on its surface without those of a cartoon's outline, which would lie over all the others like a cage. ends: where each begins and ends, in metres."""
        surface = self.model.subject.surface
        if not self.inked or not len(ends):
            return ends
        spots = lambda points: np.ascontiguousarray(np.round(points / (self.model.reach * 1e-6)).astype(np.int64)).view([("", np.int64)] * 3).ravel()
        own = spots(surface.points[np.unique(surface.corners[~surface.ink])])
        return ends[np.isin(spots(ends[:, 0]), own) & np.isin(spots(ends[:, 1]), own)]

    def behind(self, shot):
        """The body once more, four times as far from the camera and four times as large, so that it covers just what the body does. For when one sees through all of that, since a picture
        only holds what one doesn't see through."""
        back = Vector(axes(shot.around, shot.up)[2])
        eye = Vector(self.foot) + back * shot.far * self.scale
        away = Matrix.Translation(eye) @ Matrix.Scale(4, 4) @ Matrix.Translation(-eye) if shot.far else Matrix.Translation(back * -2 * self.model.reach * self.scale)
        out = []
        for ob in self.body.objects:
            out.append(bpy.data.objects.new("behind", ob.data.copy()))
            out[-1].matrix_world = away @ ob.matrix_world
        return out

    def other(self, shape, much):
        """What stands in for it, made once. Only the last few are kept."""
        if (shape, much) not in self.others:
            while len(self.others) > 7:
                self.drop(self.others.pop(next(iter(self.others))))
            if shape == "blocks":
                made = shapes.build(solids.first(stages.blocked(self.model), round(much)), self.scale, self.foot)
            elif shape == "melted":
                made = shapes.melted(stages.space(self.model, 140), much * self.model.reach, self.scale, self.foot)
            else:
                made = [shapes.sheet(self.known(lambda m: m.materials)[round(much) - 1], self.scale, self.foot)]
            for ob in made:
                bpy.context.scene.collection.objects.link(ob)
                self.own[ob] = [slot.material for slot in ob.material_slots]
            self.others[shape, much] = made
        return self.others[shape, much]

    # --- what it wears -------------------------------------------------------------------------------------------------------------------

    def drop(self, objects):
        """Takes things out of the scene for good."""
        self.shown = [ob for ob in self.shown if ob not in objects]
        self.forget(objects)
        for ob in objects:
            data = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.batch_remove([data])

    def forget(self, objects):
        for ob in objects:
            self.own.pop(ob, None)

    def dress(self, objects, coat, both=False):
        """both: whether the backs of its faces show as well, which a game leaves out. A skin turns over on its way, and some of it lies on its sheet the wrong way round."""
        for k, ob in enumerate(objects):
            own = self.own[ob]
            if coat != "own" and not ob.material_slots:
                ob.data.materials.append(None)
            for i, slot in enumerate(ob.material_slots):
                material = own[i] if i < len(own) else None
                wears = material if coat == "own" and not both else self.copy(coat, material, (k, i), both)
                if slot.material != wears:
                    slot.material = wears

    def copy(self, coat, material, place, both=False):
        """What takes the place of a material in a coat."""
        make = COATS[coat]
        same = {"all": None, "each": material, "place": place}[make.differs], both
        if (coat, same) not in self.copies:
            made = material.copy() if make.differs == "each" and material else bpy.data.materials.new("look " + coat)
            t = Tree(made, clear=make.differs != "each" or not material)
            made.use_backface_culling = False
            if both:
                show_backs(t)
            if coats.COATS[coat].clear:  # what draws the way a game does would lay every layer of it over the ones behind
                made.surface_render_method, made.use_transparency_overlap = "BLENDED", coat == "overdraw"
            surface = make.surface(self, t, material, len([key for key in self.copies if key[0] == coat]))
            if surface is not None:  # otherwise it changed the copy as it is
                end = next((node for node in t.tree.nodes if node.type == "OUTPUT_MATERIAL" and node.is_active_output), None) or t("OutputMaterial")
                t.tree.links.new(surface, end.inputs["Surface"])
            self.copies[coat, same] = made
        return self.copies[coat, same]


class Coat(NamedTuple):
    surface: object  # makes the shader, out of (the wardrobe, the tree of a copy of the material, the material, how many there are of this coat already)
    differs: str  # "all" is one for everything, "each" one for every material, which keeps what that cuts away, and "place" one for every slot of every object


COATS = {"own": Coat(lambda *_: None, "each")}


def show_backs(t):
    """Undoes in a copy of a material what studio.hide_backs() does."""
    for link in [link for node in t.tree.nodes if node.type == "NEW_GEOMETRY" for link in node.outputs["Backfacing"].links]:
        into = link.to_socket
        t.tree.links.remove(link)
        into.default_value = 0.0


def coat(name, differs="each"):
    def listed(surface):
        COATS[name] = Coat(surface, differs)
        return surface

    return listed


# --- what a material says of its surface --------------------------------------------------------------------------------------------------

# Which input of a shader tells something, or what it is wherever that shader is. Whatever isn't listed is as "else" says, and None is nothing at all.
SAYS = {
    "colour": {"BSDF_PRINCIPLED": "Base Color", "BSDF_TRANSPARENT": None, "HOLDOUT": None, "else": "Color"},
    "rough": {"BSDF_DIFFUSE": 1.0, "EMISSION": 1.0, "BSDF_TRANSPARENT": None, "HOLDOUT": None, "else": "Roughness"},
    "metal": {"BSDF_PRINCIPLED": "Metallic", "BSDF_GLOSSY": 1.0, "BSDF_METALLIC": 1.0, "BSDF_TRANSPARENT": None, "HOLDOUT": None, "else": 0.0},
    "glow": {"BSDF_PRINCIPLED": ("Emission Color", "Emission Strength"), "EMISSION": ("Color", "Strength"), "BSDF_TRANSPARENT": None, "HOLDOUT": None, "else": (0.0, 0.0, 0.0)},
    "there": {"BSDF_PRINCIPLED": "Alpha", "BSDF_TRANSPARENT": 0.0, "HOLDOUT": 0.0, "else": 1.0},
    "normal": {"EMISSION": None, "BSDF_TRANSPARENT": None, "HOLDOUT": None, "else": "Normal"},
}


def told(t, thing, socket=None):
    """Something a material says of its surface, as a socket that leads there or as a plain value. None where it says nothing of the kind. Goes through mixes of shaders and into
    groups of nodes, so that it doesn't matter how a material is put together."""
    if socket is None:
        end = t.tree.get_output_node("ALL") or t.tree.get_output_node("CYCLES") if t.tree.type == "SHADER" else None
        if end is None:
            return None
        socket = end.inputs["Surface"]
    link = next((link for link in socket.links if not link.is_muted), None)
    if link is None:
        return None
    node = link.from_node
    if node.type == "REROUTE":
        return told(t, thing, node.inputs[0])
    if node.type == "GROUP" and node.node_tree:
        return _in_a_group(t, thing, node, link.from_socket)
    if node.type == "MIX_SHADER":
        one, other = (told(t, thing, half) for half in node.inputs[1:3])
        return other if one is None else one if other is None else blend(t, node.inputs[0], one, other)
    if node.type == "ADD_SHADER":
        one, other = (told(t, thing, half) for half in node.inputs[:2])
        return other if one is None else one if other is None else t("VectorMath", one, other, operation="ADD") if thing == "glow" else one
    if link.from_socket.type != "SHADER":  # a colour that goes straight to the screen
        return {"colour": link.from_socket, "glow": link.from_socket, "rough": 1.0, "metal": 0.0, "there": 1.0}.get(thing)
    where = SAYS[thing].get(node.type, SAYS[thing]["else"])
    if isinstance(where, tuple) and isinstance(where[0], str):
        colour, strength = (_of(node, name) for name in where)
        return t("VectorMath", {0: colour, "Scale": strength}, operation="SCALE")
    if isinstance(where, str):
        found = _of(node, where)
        if thing == "normal":
            return found if isinstance(found, bpy.types.NodeSocket) else None
        if thing == "colour" and node.type == "BSDF_PRINCIPLED" and not isinstance(found, bpy.types.NodeSocket) and max(found[:3]) < 0.01:
            shines = _of(node, "Emission Strength")
            if isinstance(shines, bpy.types.NodeSocket) or shines > 0:
                return _of(node, "Emission Color")  # a painted sky or a screen. All its colour is light of its own
        return {"rough": 0.5}.get(thing, found) if found is None else found
    return where


def _of(node, name):
    into = node.inputs.get(name)
    if into is None:
        return None
    link = next((link for link in into.links if not link.is_muted), None)
    if link:
        return link.from_socket
    if not hasattr(into, "default_value"):
        return None
    given = into.default_value
    return tuple(given)[:3] if hasattr(given, "__len__") else float(given)


def _in_a_group(t, thing, node, out):
    """The same from inside a group, which gets one more way out for it. The group is a copy, so no other material that uses it changes."""
    node.node_tree = node.node_tree.copy()
    inner = Tree(node.node_tree, clear=False)
    end = next((one for one in inner.tree.nodes if one.type == "GROUP_OUTPUT" and one.is_active_output), None)
    into = next((one for one in end.inputs if one.identifier == out.identifier), None) if end else None
    found = told(inner, thing, into) if into else None
    if not isinstance(found, bpy.types.NodeSocket):
        return found
    way = inner.tree.interface.new_socket("told", in_out="OUTPUT", socket_type="NodeSocketVector" if thing == "normal" else "NodeSocketColor")
    inner.tree.links.new(found, next(one for one in end.inputs if one.identifier == way.identifier))
    return next(one for one in node.outputs if one.identifier == way.identifier)


def blend(t, share, one, other):
    """Some of one and the rest of another. share: the input of a mix that says how much, which may be linked."""
    link = next((link for link in share.links if not link.is_muted), None)
    much = link.from_socket if link else float(share.default_value)
    return t.mix(much, *(value if isinstance(value, (bpy.types.NodeSocket, tuple)) else (value,) * 3 for value in (one, other)))


def holed(t, material, shader):
    """A shader with the holes a material has: what a picture cuts away, and the backs a game doesn't draw. Glass is as solid as the rest."""
    there = told(t, "there") if material else None
    if there is None or not isinstance(there, bpy.types.NodeSocket):
        return shader
    return t("MixShader", there, t("BsdfTransparent"), shader)


def plain(t, value, stored=False):
    """A value as it is, without any light on it. stored: a number the way a picture holds it, so that a half comes out as the middle grey."""
    if stored:
        value = t("Gamma", value if isinstance(value, bpy.types.NodeSocket) else (value,) * 3 if not isinstance(value, tuple) else value, 2.2)
    return t("Emission", value if isinstance(value, (bpy.types.NodeSocket, tuple)) else (value,) * 3)


def scaled(t, value, name):
    """A number from 0 to 1 as a colour on one of the scales."""
    colours = coats.SCALES[name]
    ramp = t("ValToRGB", value).node
    ramp.color_ramp.interpolation = "LINEAR"
    stops = ramp.color_ramp.elements
    while len(stops) < len(colours):
        stops.new(0.5)
    for i, one in enumerate(colours):
        stops[i].position, stops[i].color = i / (len(colours) - 1), (*in_light(one), 1)
    return ramp.outputs[0]


def clay(t, colour=CLAY, rough=0.72, normal=None):
    return t("BsdfPrincipled", {"Base Color": colour, "Roughness": rough, "Normal": normal})


# --- the coats: its form -----------------------------------------------------------------------------------------------------------------


@coat("clay")
def _clay(w, t, material, _):
    return holed(t, material, clay(t, normal=told(t, "normal")))


@coat("bare")
def _bare(w, t, material, _):
    return holed(t, material, clay(t))


@coat("wire")
def _wire(w, t, material, _):
    lines = t("Wireframe", 1.0, use_pixel_size=True)
    w.lines.append(lines.node)
    return holed(t, material, clay(t, t.mix(lines, PAPER, LINES)))


@coat("outline")
def _outline(w, t, material, _):
    return holed(t, material, plain(t, 1.0))


@coat("black")
def _black(w, t, material, _):
    return holed(t, material, plain(t, 0.012))


@coat("depth")
def _depth(w, t, material, _):
    """How far along the way it looks each spot lies. look_at() says for every picture which way that is, and where near and far are."""
    back = t("CombineXYZ")
    far = t("VectorMath", t("VectorMath", t("NewGeometry", out="Position"), tuple(w.foot), operation="SUBTRACT"), back, operation="DOT_PRODUCT", out="Value")
    ends = t("MapRange", far)
    w.deep.append((ends.node, back.node))
    return holed(t, material, plain(t, scaled(t, ends, "depth")))


@coat("stripes")
def _stripes(w, t, material, _):
    mirrored = t("VectorTransform", t("TexCoord", out="Reflection"), vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA")
    up = t("SeparateXYZ", mirrored, out=1)
    wave = t.sums(up, ("ARCSINE",), ("MULTIPLY", 17.0), ("SINE",), ("MULTIPLY_ADD", 6.0, 0.5))
    return holed(t, material, plain(t, t.mix(t("Clamp", wave), (0.006, 0.008, 0.014), (0.93, 0.93, 0.91))))


@coat("mirror")
def _mirror(w, t, material, _):
    return holed(t, material, t("BsdfPrincipled", {"Base Color": (0.93, 0.93, 0.93), "Metallic": 1.0, "Roughness": 0.03}))


@coat("edges")
def _edges(w, t, material, _):
    return holed(t, material, clay(t, (0.36, 0.36, 0.37)))


PROPS = {  # what else stands in some pictures, and what it's made of
    "behind": lambda t: t("Emission", (0.0, 0.0, 0.0), 0.0),
    "paper": lambda t: clay(t, (0.80, 0.77, 0.70), 0.9),  # the sheet a skin is laid on
    "pattern": lambda t: clay(t, (0.42, 0.36, 0.30), 0.9),  # the lines on it that say where each patch belongs
    "bones": lambda t: clay(t, t("Attribute", attribute_name=PAINTED + "weights", out="Color"), 0.45),
    "bumper": lambda t: t("MixShader", t.sums(t("Wireframe", 1.6, use_pixel_size=True), ("MAXIMUM", 0.16), ("MULTIPLY", t("LightPath", out="Is Camera Ray"))), t("BsdfTransparent"),
                          t("Emission", in_light("#e8761c"), 1.0)),  # it's there for the camera alone and lights nothing
    "open_edges": lambda t: t("Emission", (0.95, 0.06, 0.03), 1.4),
    "hard_edges": lambda t: t("Emission", (0.95, 0.55, 0.10), 1.0),
    "seams": lambda t: t("Emission", (0.02, 0.02, 0.03), 1.0),
}
DRAWN = {"edges": {"open_edges": 0.0037, "hard_edges": 0.0018}, "islands": {"seams": 0.0014}}  # {a coat: the lines that facts.everywhere knows of, and how thick each is, as a share of the model}


@coat("glass", "all")
def _glass(w, t, *_):
    """Only the surface in front, clear in the middle and dense toward its rim, so that whatever is inside shows however many layers there are."""
    rim = t.sums(t("LayerWeight", 0.4, out="Facing"), ("POWER", 1.4), ("MULTIPLY_ADD", 0.68, 0.17))
    first = t.sums(t("LightPath", out="Transparent Depth"), ("LESS_THAN", 0.5))
    return t("MixShader", t.sums(rim, ("MULTIPLY", first)), t("BsdfTransparent"), clay(t, (0.42, 0.52, 0.66), 0.35))


# --- how it's built and laid flat --------------------------------------------------------------------------------------------------------


@coat("facing", "all")
def _facing(w, t, *_):
    return clay(t, t.mix(t("NewGeometry", out="Backfacing"), (0.10, 0.52, 0.22), (0.80, 0.045, 0.02)), 0.6)


@coat("overdraw", "all")
def _overdraw(w, t, *_):
    """Every face that looks this way lets the ones behind it through and adds a little light of its own, so it gets the brighter the more there are."""
    return t("AddShader", t("BsdfTransparent"), t("Emission", coats.LAYER, t.sums(t("NewGeometry", out="Backfacing"), ("MULTIPLY_ADD", -1, 1))))


@coat("draws", "place")
def _draws(w, t, _, number):
    return clay(t, in_light(coats.apart(number + 1)[-1]), 0.55)


@coat("materials")
def _materials(w, t, material, _):
    number = w.known(lambda m: m.materials).index(material)  # whoever writes their names beside it counts them the same way
    return holed(t, material, clay(t, in_light(coats.apart(number + 1)[-1]), 0.55))


@coat("checker")
def _checker(w, t, material, _):
    """Squares that are about a fortieth of the model wide wherever its layout is even, whatever size that is on its sheet. They lie the way its paint does, by the same layout, and turned
    and repeated as that is. What has no layout has no squares."""
    (lies, _, _), wide = w.known(lambda m: (m.layout, m.wide))
    a, b = lies[:, 1] - lies[:, 0], lies[:, 2] - lies[:, 0]
    flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2
    good = np.isfinite(flat) & (flat > 0)
    across = 40 / (w.model.reach * np.sqrt(flat[good].sum() / wide[good].sum())) if good.any() else 16
    at = t("Attribute", attribute_name=PAINTED + "checker", out="Vector")
    squares = t("TexImage", {"Vector": at}, image=checker(int(np.clip(across, 8, 128))), interpolation="Linear")
    return holed(t, material, clay(t, t.mix(t("SeparateXYZ", at, out=2), squares, NOTHING), 0.65))


def checker(across, size=2048, parts=12):
    """A picture that tells how a texture lies: light and dark squares, so many across, whose colour says which part of the sheet they're on."""
    from looks import colour

    name = f"look checker {across}"
    if held := bpy.data.images.get(name):
        return held
    at = np.arange(size) / size
    part, square = (at * parts).astype(int), (at * across).astype(int)
    tints = np.array([[colour.rgb(colour.make(0.62 + 0.20 * row / (parts - 1), 0.12, (20 + column * 360 / parts) % 360)) for column in range(parts)] for row in range(parts)])
    dots = tints[part[:, None], part[None, :]] * np.where((square[:, None] + square[None, :]) % 2, 1.18, 0.62)[..., None]
    image = bpy.data.images.new(name, size, size)
    image.pixels.foreach_set(np.dstack([np.clip(dots, 0, 1), np.ones((size, size))]).astype(np.float32).ravel())
    image.pack()
    return image


# --- what it's painted with ---------------------------------------------------------------------------------------------------------------


@coat("flat")
def _flat(w, t, material, _):
    found = told(t, "colour") if material else None
    return holed(t, material, plain(t, (0.8, 0.8, 0.8) if found is None else found))


def _value(name, thing, nothing):
    @coat(name)
    def value(w, t, material, _):
        found = told(t, thing) if material else None
        return holed(t, material, plain(t, nothing if found is None else found, stored=True))


_value("rough", "rough", 0.5)
_value("metal", "metal", 0.0)


@coat("glow")
def _glow(w, t, material, _):
    found = told(t, "glow") if material else None
    return holed(t, material, plain(t, (0.0, 0.0, 0.0) if found is None else found))


@coat("solid")
def _solid(w, t, material, _):
    found = told(t, "there") if material else None
    return plain(t, 1.0 if found is None else found, stored=True)


@coat("normal")
def _normal(w, t, material, _):
    looks = (told(t, "normal") if material else None) or t("NewGeometry", out="Normal")
    seen = t("VectorTransform", looks, vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA")
    return holed(t, material, plain(t, t("VectorMath", seen, (0.5, 0.5, -0.5), (0.5, 0.5, 0.5), operation="MULTIPLY_ADD"), stored=True))


@coat("relief")
def _relief(w, t, material, _):
    """The purple picture that people of the trade know. What has none is as flat as such a picture can say."""
    map_ = next((node for node in measure.nodes_behind(material.node_tree) if node.type == "NORMAL_MAP" and node.space == "TANGENT"), None) if material and material.node_tree else None
    held = next((node for node in t.tree.nodes if map_ and node.name == map_.name), None)
    link = held and next(iter(held.inputs["Color"].links), None)
    return holed(t, material, plain(t, link.from_socket if link else (0.5, 0.5, 1.0), stored=True))


@coat("occlusion")
def _occlusion(w, t, material, _):
    """A game file keeps this map where Blender has no use for it, in a group of its own."""
    held = next((node.inputs["Occlusion"] for node in t.tree.nodes if node.type == "GROUP" and "Occlusion" in node.inputs), None) if material else None
    link = held and next(iter(held.links), None)
    return holed(t, material, plain(t, link.from_socket if link else 1.0, stored=True))


def lift(t):
    """The output of a material and what moves the surface there, as the link that leads to it, or nothing for either."""
    end = t.tree.get_output_node("ALL") or t.tree.get_output_node("CYCLES")
    return end, next((link for link in end.inputs["Displacement"].links if not link.is_muted), None) if end else None


@coat("height")
def _height(w, t, material, _):
    _, link = lift(t) if material else (None, None)
    found = link and (_of(link.from_node, "Height") if link.from_node.type == "DISPLACEMENT" else link.from_socket)
    return holed(t, material, plain(t, 0.5 if found is None else found, stored=True))


@coat("open")
def _open(w, t, material, _):
    return holed(t, material, plain(t, t("AmbientOcclusion", {"Distance": w.model.reach * w.scale * 0.3}, out="AO", samples=16), stored=True))


# --- the same without one of them ---------------------------------------------------------------------------------------------------------


def _without(name, **changed):
    @coat("without-" + name)
    def without(w, t, material, _):
        if material and name == "height" and (link := lift(t)[1]):
            t.tree.links.remove(link)
        for node in t.tree.nodes if material else ():
            if node.type == "BSDF_PRINCIPLED":
                for socket, value in changed.items():
                    into = node.inputs.get(socket.replace("_", " "))
                    if into:
                        for link in list(into.links):
                            t.tree.links.remove(link)
                        if value is not None:
                            into.default_value = value
        return None if material else clay(t)


@coat("without-colour")
def _without_colour(w, t, material, _):
    """What's lit turns to clay under all that it has otherwise. What's drawn, and shows its colour without any light, is left with nothing but its black lines."""
    lit = [node for node in t.tree.nodes if node.type.startswith("BSDF_") and node.type != "BSDF_TRANSPARENT"] if material else []
    for node in lit:
        if into := node.inputs.get("Base Color") or node.inputs.get("Color"):
            for link in list(into.links):
                t.tree.links.remove(link)
            into.default_value = (*CLAY, 1)
    if lit or not material:
        return None if material else clay(t)
    found = told(t, "colour")
    return None if isinstance(found, tuple) and max(found) < 0.05 else holed(t, material, plain(t, CLAY))


_without("rough", Roughness=0.5)
_without("metal", Metallic=0.0)
_without("normal", Normal=None)
_without("glow", Emission_Strength=0.0)
_without("height")
_without("holes", Alpha=1.0)


# --- what's painted on every face or point of it -------------------------------------------------------------------------------------------

PAINTS = {}


def paint(name):
    """Something that is known of every triangle or every point, painted on the body in colours. The function gets the wardrobe and the body and calls body.paint()."""

    def listed(find):
        PAINTS[name] = find

        @coat(name)
        def shown(w, t, material, _):
            return holed(t, material, clay(t, t("Attribute", attribute_name=PAINTED + name, out="Color"), 0.6))

        return find

    return listed


def on_one_sheet(lies, which):
    """The layouts of several pictures side by side on one sheet, from 0 to 1 across and up. which: the picture each triangle lies on. One that repeats is laid out once, as wide as it goes."""
    pictures, which = np.unique(which, return_inverse=True)
    across = int(np.ceil(np.sqrt(len(pictures))))
    out = np.array(lies, float)
    for i in range(len(pictures)):
        mine = which == i
        held = out[mine]
        if not np.isfinite(held).any():
            continue
        low, high = np.nanmin(held, (0, 1)), np.nanmax(held, (0, 1))
        if (high > 1.001).any() or (low < -0.001).any():
            first = np.floor(low)
            held = (held - first) / max(1.0, float((high - first).max()))
        out[mine] = (held + (i % across, across - 1 - i // across)) / across
    return out


def coloured(names):
    """A colour for each number, as amounts of light."""
    return np.array([in_light(one) for one in coats.apart(int(names.max()) + 1)])[names]


def on_scale(values, name):
    """Numbers from 0 to 1 as colours on one of the scales, as amounts of light."""
    from looks import colour

    stops = np.array([colour.rgb(one) for one in coats.SCALES[name]])
    seen = np.stack([np.interp(np.clip(values, 0, 1), np.linspace(0, 1, len(stops)), stops[:, i]) for i in range(3)], 1)
    return np.where(seen <= 0.04045, seen / 12.92, ((seen + 0.055) / 1.055) ** 2.4)


def _laid(w, body):
    """Where every corner of it lies on the picture that gives it its colour, for the squares of the checker, and then whether it lies nowhere."""
    lies, places = w.known(lambda m: m.layout)[0].reshape(-1, 2), np.zeros((body.loops_at[-1], 3))
    places[body.loops.ravel()] = np.c_[np.nan_to_num(lies), ~np.isfinite(lies).all(1)]
    body.paint("checker", places, "CORNER")


PAINTS["checker"] = _laid


@paint("pieces")
def _pieces(w, body):
    shell = w.known(partial(stages.shells, body))
    size = np.bincount(shell[body.corners[:, 0]], areas(body.points[body.corners]), shell.max() + 1)
    rank = np.empty(len(size), int)
    rank[ties.highest_first(size)] = np.arange(len(size))  # the largest first, so that those that meet the eye differ most
    body.paint("pieces", coloured(rank[shell]), "POINT")


def halfway(values, weights, share=0.5):
    """The value that this share of the weight lies below, which is half of it unless something else is asked."""
    order = np.argsort(values)
    held = np.cumsum(weights[order])
    return values[order[min(np.searchsorted(held, held[-1] * share), len(order) - 1)]]


@paint("density")
def _density(w, body):
    """By how wide each triangle is beside the whole model, from a tenth of it to a thousandth. That's the same scale for every model, so that two of them side by side can be compared."""
    wide = np.sqrt(np.maximum(areas(body.points[body.corners]), 1e-30)) / (w.model.reach * w.scale)
    body.paint("density", on_scale(body.of_faces(np.interp(np.log10(wide), (-3, -1), (1, 0))), "depth"))


NEAR = 0.013  # how far round a place its hollows are judged by, as a share of the model


@paint("hollows")
def _hollows(w, body):
    """What's flat is grey. What's round all over, as most of a body is, is only a little orange, and what stands out or lies deep is strong in colour."""
    out, seen = solids.hollows(body.points, body.corners, w.model.reach * w.scale * NEAR)
    wide = np.bincount(body.corners[seen].ravel(), np.repeat(areas(body.points[body.corners[seen]]), 3), len(out))
    strong = np.clip(np.abs(out) / max(halfway(np.abs(out), wide, 0.92), 0.12), 0, 1) ** 1.5
    body.paint("hollows", on_scale(0.5 + 0.5 * np.sign(out) * strong, "sides"), "POINT")


@paint("islands")
def _islands(w, body):
    patch = w.known(everywhere.patch)
    names = np.unique(np.nan_to_num(patch, nan=-1), return_inverse=True)[1].reshape(-1)
    size = np.bincount(names, areas(body.points[body.corners]))
    rank = np.empty(len(size), int)
    rank[ties.highest_first(size)] = np.arange(len(size))
    body.paint("islands", body.of_faces(np.where(np.isfinite(patch)[:, None], coloured(rank[names]), NOTHING)))


NOTHING = np.array((0.30, 0.30, 0.30))  # where there's nothing to say


def on_faces(body, name, values, scale):
    """A number from 0 to 1 for each triangle in colours, and grey where there's none."""
    body.paint(name, body.of_faces(np.where(np.isfinite(values)[:, None], on_scale(np.nan_to_num(values), scale), NOTHING)))


@paint("sheets")
def _sheets(w, body):
    """What's closed all round, what's open somewhere but has another side, and what has none and is only a sheet, such as cloth, feathers and leaves."""
    solid, open_, sheet = map(in_light, ("#8d8a84", "#e3cf8a", "#e0762a"))
    body.paint("sheets", body.of_faces(np.where(w.known(lambda m: m.closed)[:, None], solid, np.where(sided(w)[:, None], open_, sheet))))


@paint("thickness")
def _thickness(w, body):
    """From a thousandth of its size to a tenth. What has no other side of its own is as thin as can be, whatever stands behind it."""
    far, wide = w.known(through), areas(body.points[body.corners])
    thick = np.where(sided(w) & np.isfinite(far), np.interp(np.log10(np.maximum(np.nan_to_num(far) / w.model.reach, 1e-9)), (-3, -1), (0, 1)), 0)
    corners, each = body.corners.ravel(), np.repeat(wide, 3)
    even = np.bincount(corners, np.repeat(wide * thick, 3), len(body.points)) / np.maximum(np.bincount(corners, each, len(body.points)), 1e-30)
    body.paint("thickness", on_scale(even, "depth"), "POINT")


def sided(w):
    """Which triangles have another side on their own shell, so that they're the skin of something and not a sheet."""
    if w.sides is None:
        w.sides = w.known(lambda m: m.closed | np.isfinite(through(m, itself=True, only=~m.closed)))
    return w.sides


def through(m, itself=False, only=None):
    """How far it is from the middle of every triangle straight through to the other side, in metres, the way facts' "thinnest" goes, or nan where there's no other side. itself: whether
    that has to be another side of the same shell. only: which triangles to ask. m: the library's Model."""
    s, step, out = m.surface, m.size * 1e-5, np.full(len(m.at), np.nan)
    mine = np.flatnonzero(~s.ink)  # what m.tree holds, in its order
    shell, places, ways, tree = s.shell[mine], s.centers[mine], -m.facing(s.kept[mine]), m.tree
    for i, into in enumerate(s.kept[mine].tolist()):
        if only is not None and not only[into]:
            continue
        way, inside, gone = ways[i], 1, step
        start = places[i] + way * step
        for _ in range(64):
            hit, normal, which, far = tree.ray_cast(start.tolist(), way.tolist())
            if hit is None:
                break
            gone += far
            if not itself or shell[which] == shell[i]:
                inside += -1 if np.dot(normal, way) > 0 else 1
            if inside <= 0:
                out[into] = gone
                break
            start, gone = np.array(hit) + way * step, gone + step
    return out


@paint("stretch")
def _stretch(w, body):
    on_faces(body, "stretch", np.log2(w.known(everywhere.stretch)), "strain")


@paint("texels")
def _texels(w, body):
    """By how many dots of paint would go across the whole model, from a hundred to ten thousand, which is the same scale for every model."""
    fine = w.known(everywhere.fineness) * w.model.reach
    good = np.isfinite(fine) & (fine > 0)
    on_faces(body, "texels", np.where(good, np.interp(np.log10(np.where(good, fine, 1)), (2, 4), (0, 1)), np.nan), "depth")


@paint("weights")
def _weights(w, body):
    names, which, much = w.known(lambda m: m.pulls)
    number = {one["name"]: i for i, one in enumerate(stages.joints(w.model))}
    colours = np.vstack([coloured(np.array([number.get(name, 0) for name in names] or [0])), NOTHING])
    seen = (colours[which] * much[..., None]).sum(1)
    left = 1 - much.sum(1, keepdims=True).clip(0, 1)
    body.paint("weights", (seen + left * NOTHING)[body.was], "POINT")


@paint("strain")
def _strain(w, body):
    """How much larger or smaller every triangle is than at rest."""
    rest = np.concatenate([part.points for part in w.model.subject.parts])[body.was] * w.scale
    before, now = areas(rest[body.corners]), areas(body.points[body.corners])
    good = before > (w.model.reach * w.scale * 1e-6) ** 2
    on_faces(body, "strain", np.where(good, 0.5 + np.log2(np.maximum(now, 1e-30) / np.where(good, before, 1)) / 2, np.nan), "sides")


def areas(triangles):
    return np.linalg.norm(solids.across(triangles), axis=1) / 2
