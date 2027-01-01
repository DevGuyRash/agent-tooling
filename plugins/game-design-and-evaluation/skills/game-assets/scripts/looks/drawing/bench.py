"""A camera that measures. Runs inside Blender: stands where a page wants it, and tells of each dot of its picture how near the model is, which way it faces, how the light falls on it
and what it's painted with. The looks draw from that."""
import math
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
import numpy as np

from paper import ink
from paper import type as letters
from photo import axes
from photo.skins import Wardrobe
from photo.taking import Room, renderer
import rigs
import studio

from . import dots as d
from . import exr

DOTS = 14e6  # how many dots it measures at most, which keeps what it needs under 2 GB
FINER = {"draft": 1.0, "good": 1.6, "best": 2.0}  # how many it measures along each side for one of the picture, so that edges come out smooth
AO, GLOW = ("Ambient Occlusion", "AO"), ("Emission", "Emit")  # what Blender calls them now, and called them before


class Bench(Room):
    """opened: a photo.reading.Opened, whose scene is changed for good, or None for a scene that somebody builds in it. It follows every ray, however long that takes, because it reads
    things that nothing else can tell."""

    def __init__(self, opened, engine="auto"):
        super().__init__(opened or SimpleNamespace(subject=None), engine="gpu" if renderer(engine) == "gpu" else "cpu")
        self.opened, self.wardrobe, self.sun = opened, None, None
        if opened:
            self.scale, self.foot = opened.scale, Vector(opened.foot * opened.scale)
        rays = self.scene.cycles  # each dot by itself, with nothing smoothed
        rays.use_denoising = rays.use_adaptive_sampling = False
        rays.pixel_filter_type, rays.filter_width = "BOX", 1.0
        rays.use_auto_tile, rays.tile_size = True, 1024  # a piece at a time, since somebody else may be using the graphics card too
        self.scene.view_settings.view_transform = "Standard"
        self.eye = self.scene.camera = self.add(bpy.data.objects.new("bench eye", bpy.data.cameras.new("bench eye")))

    def add(self, ob):
        self.scene.collection.objects.link(ob)
        return ob

    # --- where it stands -----------------------------------------------------------------------------------------------------------------

    def aim(self, around, up, frame, far=0.0):
        """Has the picture hold exactly that frame. All of it as a photo.Shot says it."""
        self.axes = axes(around, up)
        right, over, back = (Vector(axis) for axis in self.axes)
        left, foot, far_right, top = (value * self.scale for value in frame)
        wide, across, high = far_right - left, (left + far_right) / 2, (foot + top) / 2
        lens = self.eye.data
        lens.sensor_fit, lens.sensor_width = "HORIZONTAL", 36
        self.off = far or self.opened.reach * 5  # metres from the plane through the middle of its floor
        away = self.off * self.scale
        if far:
            lens.type, lens.lens, lens.shift_x, lens.shift_y = "PERSP", 36 * away / wide, across / wide, high / wide
            place = self.foot + back * away
        else:
            lens.type, lens.ortho_scale, lens.shift_x, lens.shift_y = "ORTHO", wide, 0, 0
            place = self.foot + right * across + over * high + back * away
        lens.clip_start, lens.clip_end = away / 1000, away * 60
        self.eye.matrix_world = Matrix.Translation(place) @ Matrix((right, over, back)).transposed().to_4x4()
        self.frame = frame

    def finer(self, dots, quality):
        """How large to measure for a picture of so many dots."""
        wide, tall = dots
        more = max(min(FINER[quality], math.sqrt(DOTS / (wide * tall))), 0.5)
        return round(wide * more), round(tall * more)

    # --- what it tells -------------------------------------------------------------------------------------------------------------------

    def exposed(self, dots, path, samples, passes, wanted, deep="16"):
        """Has Blender draw what the camera sees and gives back the channels asked for, by the last parts of their names. path: a place for a file that's gone afterward."""
        scene, picture, layer = self.scene, self.scene.render.image_settings, bpy.context.view_layer
        for one in ("z", "normal", "diffuse_direct", "ambient_occlusion", "emit"):
            setattr(layer, f"use_pass_{one}", one in passes)
        scene.render.resolution_x, scene.render.resolution_y = dots
        if hasattr(picture, "media_type"):
            picture.media_type = "MULTI_LAYER_IMAGE"
        picture.file_format, picture.color_depth, picture.exr_codec = "OPEN_EXR_MULTILAYER", deep, "ZIP"
        rough = Path(path).with_suffix(".rough.exr")
        scene.render.filepath, scene.cycles.samples = str(rough), samples
        try:
            rigs.take()
            found = exr.read(rough, lambda name: name.endswith(wanted))
        finally:
            rough.unlink(missing_ok=True)
        return {".".join(name.split(".")[-2:]): value for name, value in found.items()}

    def measured(self, dots, path, sun=(-0.62, 0.62, 0.55), paint=True, relief=True, samples=4):
        """What there is to know of each dot of a picture of that size:

            on      whether the model is there
            high    how many metres it comes toward the camera, counted from the middle of its floor
            normal  which way it faces: right, up and toward the camera
            light   how much of a sun it gets that stands in the direction sun says, in the same three, from 0 to 1 and with every shadow it throws
            open    how much of the sky it sees, from 0 deep in a fold to 1
            paint   its own colour, as a screen shows it
            glow    how much light it gives off by itself, in red, green and blue, or None where nothing on it does. It comes with paint
            each    how many metres a dot is wide

        relief: whether relief that's only painted on counts for which way it faces."""
        self._dressed("clay" if relief else "bare")
        self._sun(sun)
        channels = (".Depth.Z", ".Z.Z", ".Normal.X", ".Normal.Y", ".Normal.Z", ".Diffuse Direct.R", ".DiffDir.R", *(f".{name}.R" for name in AO))
        got = self.exposed(dots, path, samples, ("z", "normal", "diffuse_direct", "ambient_occlusion"), channels, "32")
        pick = lambda *names: next(got.pop(name) for name in names if name in got)
        deep = pick("Depth.Z", "Z.Z")
        on = deep < 1e9
        out = SimpleNamespace(on=on, high=np.where(on, self.off - deep / self.scale, 0).astype(np.float32), each=(self.frame[2] - self.frame[0]) / dots[0])
        facing = np.stack([pick(f"Normal.{axis}").astype(np.float32) for axis in "XYZ"], -1)
        facing /= np.maximum(np.linalg.norm(facing, axis=-1, keepdims=True), 1e-6)
        out.normal = facing @ np.array(self.axes, np.float32).T
        out.light = np.clip(pick("Diffuse Direct.R", "DiffDir.R"), 0, 1).astype(np.float32)
        out.open = np.where(on, np.clip(pick(*(f"{name}.R" for name in AO)), 0, 1), 1).astype(np.float32)
        if paint:
            self._dressed("flat")
            got = self.exposed(dots, path, samples, (), (".Combined.R", ".Combined.G", ".Combined.B", ".Combined.A"))
            colours = np.stack([got[f"Combined.{c}"] for c in "RGB"], -1).astype(np.float32) / np.maximum(got["Combined.A"], 1e-3)[..., None]
            out.paint, out.glow = d.shown(colours), None
            if self._glows():
                self._dressed("own")
                got = self.exposed(dots, path, samples, ("emit",), tuple(f".{name}.{c}" for name in GLOW for c in "RGB"))
                out.glow = np.stack([next(got[f"{name}.{c}"] for name in GLOW if f"{name}.{c}" in got) for c in "RGB"], -1).astype(np.float32)
        self._dressed("own")
        return out

    def there(self, dots, path):
        """Where the model is in a picture of that size, which takes a fraction of the time that measured() does."""
        self._dressed("own")
        got = self.exposed(dots, path, 1, ("z",), (".Depth.Z", ".Z.Z"), "32")
        return next(iter(got.values())) < 1e9

    def _dressed(self, coat):
        """In one of the coats that photo/coats.py lists."""
        if self.wardrobe is None:
            self._without_outline()
            self.wardrobe = Wardrobe(self.opened, self.objects)
        self.wardrobe.dress(self.objects, coat)

    def _glows(self):
        """Whether anything on it gives off light, as far as its materials tell."""
        for material in {slot.material for ob in self.objects for slot in ob.material_slots if slot.material and slot.material.node_tree}:
            for node in material.node_tree.nodes:
                if node.type == "EMISSION":
                    return True
                if node.type == "BSDF_PRINCIPLED":
                    strong, tint = node.inputs["Emission Strength"], node.inputs["Emission Color"]
                    if (strong.is_linked or strong.default_value > 0) and (tint.is_linked or max(tint.default_value[:3]) > 0):
                        return True
        return False

    def _sun(self, way):
        """One sun and nothing else, so that what a dot gets from it can be read off."""
        if self.sun is None:
            lamp = bpy.data.lights.new("bench sun", "SUN")
            lamp.energy, lamp.angle = math.pi, 0.02
            self.sun = self.add(bpy.data.objects.new("bench sun", lamp))
            self.scene.world = world(bpy.data.worlds.new("bench dark"), (0, 0, 0), 0.0)
            self.scene.world.light_settings.distance = self.opened.reach * self.scale * 0.12
        toward = sum((Vector(axis) * much for axis, much in zip(self.axes, way)), Vector())
        self.sun.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()
        self.scene.cycles.max_bounces = 0
        self.scene.cycles.transparent_max_bounces = 64

    def _without_outline(self):
        """Leaves out a black outline that's drawn as a shell around the model, because it hides nothing in a game and would hide everything here."""
        surface = self.opened.subject.surface
        for i, part in enumerate(self.opened.subject.parts):
            mine = surface.origin == i
            if mine.any() and surface.ink[mine].mean() > 0.9:
                part.owner.hide_render = True
        self.objects = [ob for ob in self.objects if not ob.hide_render]


def material(name, build):
    """A material that comes out as whatever build(nodes, link) puts together and gives back."""
    made = bpy.data.materials.new(name)
    studio.wire_up(made)
    nodes, link = made.node_tree.nodes, made.node_tree.links.new
    link(build(nodes, link), next(node for node in nodes if node.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return made


def tell(shape, name, values):
    """Gives each triangle of a mesh a number, which a material reads with told()."""
    shape.attributes.new(name, "FLOAT", "FACE").data.foreach_set("value", np.asarray(values, np.float32))


def told(nodes, name, what="Fac"):
    node = nodes.new("ShaderNodeAttribute")
    node.attribute_name = name
    return node.outputs[what]


def glowing(nodes, link, colour):
    """A surface that shines in exactly that colour, whatever the light, so that it can be read off a picture."""
    glow = nodes.new("ShaderNodeEmission")
    link(colour, glow.inputs["Color"])
    return glow.outputs[0]


def world(made, colour, strong):
    """Lights a world evenly in one colour."""
    studio.wire_up(made)
    sky = next(node for node in made.node_tree.nodes if node.type == "BACKGROUND")
    sky.inputs[0].default_value, sky.inputs[1].default_value = (*colour, 1), strong
    return made


def lettering(text, face, spread=0.0, thick=0.1, bevel=0.012):
    """Solid letters as one mesh, standing on 0 and beginning at 0, for a size of 1, and how wide the line is. A letter that none of the page's faces has comes from Blender's own."""
    line, wide = letters.line(text, face, spread)
    points, triangles, many = [], [], 0
    for one in line:
        if one.text.isspace():
            continue
        data = _outlined(one) if one.face else bpy.data.curves.new("letter", "FONT")
        if not one.face:
            data.body = one.text
        data.extrude, data.bevel_depth, data.bevel_resolution = thick / 2 - bevel, bevel, 3
        ob = bpy.data.objects.new("letter", data)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        shape = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        shape.calc_loop_triangles()
        corners, at = np.empty(3 * len(shape.loop_triangles), np.int32), np.empty(3 * len(shape.vertices), np.float32)
        shape.loop_triangles.foreach_get("vertices", corners)
        shape.vertices.foreach_get("co", at)
        points.append(at.reshape(-1, 3) + (one.at, 0, 0))
        triangles.append(corners.reshape(-1, 3) + many)
        many += len(shape.vertices)
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(data)
    return (np.concatenate(points), np.concatenate(triangles), wide) if many else (np.zeros((0, 3)), np.zeros((0, 3), int), wide)


def _outlined(one):
    data = bpy.data.curves.new("letter", "CURVE")
    data.dimensions, data.fill_mode = "2D", "BOTH"
    for ring in letters.face(one.face).shape(one.shape):
        ring = ink.curve(ring, 1, 12) * (1, -1)
        ring = ring[np.linalg.norm(np.diff(ring, axis=0, append=ring[:1]), axis=1) > 1e-5]
        if len(ring) > 2:
            spline = data.splines.new("POLY")
            spline.points.add(len(ring) - 1)
            spline.points.foreach_set("co", np.concatenate([ring, np.zeros((len(ring), 1)), np.ones((len(ring), 1))], 1).ravel())
            spline.use_cyclic_u = True
    return data


def mesh(name, points, triangles):
    """A mesh out of arrays, however many triangles there are."""
    made = bpy.data.meshes.new(name)
    made.vertices.add(len(points))
    made.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    made.loops.add(3 * len(triangles))
    made.loops.foreach_set("vertex_index", np.asarray(triangles, np.int32).ravel())
    made.polygons.add(len(triangles))
    made.polygons.foreach_set("loop_start", np.arange(0, 3 * len(triangles), 3, dtype=np.int32))
    made.update(calc_edges=True)
    return made
