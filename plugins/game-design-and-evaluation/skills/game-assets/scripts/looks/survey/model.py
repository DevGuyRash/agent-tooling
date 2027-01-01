"""A model in white plaster, whole or cut open, as the ground that a measured drawing is washed over. Runs inside Blender, in a scene of its own."""
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
import numpy as np

from gde.nearest import level
import measure
from photo.taking import Room

from ..drawing import bench
from ..drawing import dots as d

TONES = (0, "#4d6070"), (0.35, "#93a5b0"), (0.7, "#d3dcdf"), (0.92, "#f3f6f6"), (1, "#fdfefe")
SHARP = 0.6  # an edge that turns by more than that, in radians, stays one


class Plaster(Room):
    """Points and triangles in the units of the drawing. Everything it's asked for is in those too."""

    def __init__(self, points, triangles, engine="auto"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        super().__init__(SimpleNamespace(subject=None), engine=engine)
        low, high = points[np.unique(triangles)].min(0), points[np.unique(triangles)].max(0)
        self.home, self.scale = (low + high) / 2, 1 / max((high - low).max(), 1e-9)
        # One point where a file has several, or the light would break along every seam of its texture.
        _, first, self.one = np.unique(measure.welded(points, np.zeros(len(points), int)), return_index=True, return_inverse=True)
        self.points, self.triangles = points, triangles
        self.corners, self.at = self.one[triangles], points[first]
        cam = bpy.data.objects.new("eye", bpy.data.cameras.new("eye"))
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        for ob in cam, sun:
            self.scene.collection.objects.link(ob)
        self.scene.camera, self.cam, self.sun = cam, cam, sun
        cam.data.type, cam.data.sensor_fit = "ORTHO", "HORIZONTAL"
        sun.data.energy, sun.data.angle = 2.1, 0.3
        self.scene.world = bench.world(bpy.data.worlds.new("sky"), (1, 1, 1), 0.62)
        self.plaster, self.ob = bench.material("plaster", self._plaster), None
        self.wash = bench.material("wash", lambda nodes, link: bench.glowing(nodes, link, bench.told(nodes, "wash", "Color")))

    def _plaster(self, nodes, link):
        """White, and red by as much as each corner is told to be."""
        face = nodes.new("ShaderNodeBsdfDiffuse")
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        put = {one.name + one.type: one for one in mix.inputs}
        put["ARGBA"].default_value, put["BRGBA"].default_value = (0.8, 0.8, 0.8, 1), (0.8, 0, 0, 1)
        link(bench.told(nodes, "told"), put["FactorVALUE"])
        link(next(one for one in mix.outputs if one.type == "RGBA"), face.inputs[0])
        return face.outputs[0]

    def _show(self, at, corners, told=None):
        if self.ob:
            old = self.ob.data
            bpy.data.objects.remove(self.ob)
            bpy.data.meshes.remove(old)
        shape = bench.mesh("model", (at - self.home) * self.scale, corners)
        if told is not None:
            shape.attributes.new("told", "FLOAT", "POINT").data.foreach_set("value", np.asarray(told, np.float32))
        shape.polygons.foreach_set("use_smooth", np.ones(len(shape.polygons), bool))
        shape.set_sharp_from_angle(angle=SHARP)
        shape.materials.append(self.plaster)
        self.ob = bpy.data.objects.new("model", shape)
        self.scene.collection.objects.link(self.ob)

    def _seen(self, path, axes, middle, wide, across, down, near):
        """axes: what goes right on the picture, what goes up and what comes towards whoever looks. middle: a place on the plane that it's cut at, or through the model's middle."""
        self.cam.data.ortho_scale = wide * self.scale
        self.cam.data.clip_start, self.cam.data.clip_end = near, 12
        back = Vector(axes[2])
        self.cam.matrix_world = Matrix.Translation(Vector((middle - self.home) * self.scale) + back * 3) @ Matrix([Vector(a) for a in axes]).transposed().to_4x4()
        self.sun.rotation_euler = (Vector(axes[0]) * -0.75 + Vector(axes[1]) * 0.8 + back * 0.7).to_track_quat("Z", "Y").to_euler()
        self.draw(path, *self.counted((across, down)), look_="Standard")
        return path

    def cut(self, path, axes, window, height, finer):
        """What lies beyond a plane, seen straight on. height: how far along the last axis the plane stands."""
        front = level(self.at, axes, height) > 0
        self._show(self.at, self.corners[~front[self.corners].all(1)])
        middle = (window.low + window.high) / 2 @ axes[:2] + height * axes[2]
        return self._seen(path, axes, middle, window.wide / window.unit, *dots_of(window, finer), 3)

    def whole(self, path, axes, window, finer, told=None):
        """All of it. told: for each of its points how red it is, 0 to 1."""
        if told is not None or self.ob is None or len(self.ob.data.polygons) != len(self.corners):
            one = None
            if told is not None:
                one = np.zeros(len(self.at))
                np.maximum.at(one, self.one, told)
            self._show(self.at, self.corners, one)
        return self._seen(path, axes, self._middle(axes, window), window.wide / window.unit, *dots_of(window, finer), 0.01)

    def washed(self, path, axes, window, finer, washes):
        """Where whole() has shown all of it, each triangle in a colour of its own and without any light. washes: those, as a screen shows them."""
        shape = self.ob.data
        layer = shape.attributes.get("wash") or shape.attributes.new("wash", "FLOAT_COLOR", "FACE")
        layer.data.foreach_set("color", np.column_stack([d.linear(washes), np.ones(len(washes))]).astype(np.float32).ravel())
        shape.materials[0] = self.wash
        try:
            return self._seen(path, axes, self._middle(axes, window), window.wide / window.unit, *dots_of(window, finer), 0.01)
        finally:
            shape.materials[0] = self.plaster

    def _middle(self, axes, window):
        return (window.low + window.high) / 2 @ axes[:2] + self.home @ axes[2] * axes[2]

    def ghost(self, path, axes, window, finer, points, triangles):
        """Something that isn't there any more, as far as what whole() has shown doesn't stand before it."""
        shape = bench.mesh("ghost", (points - self.home) * self.scale, triangles)
        shape.materials.append(self.plaster)
        ghost = bpy.data.objects.new("ghost", shape)
        self.scene.collection.objects.link(ghost)
        self.ob.is_holdout = True
        try:
            return self._seen(path, axes, self._middle(axes, window), window.wide / window.unit, *dots_of(window, finer), 0.01)
        finally:
            self.ob.is_holdout = False
            bpy.data.objects.remove(ghost)
            bpy.data.meshes.remove(shape)


def dots_of(window, finer):
    return round(window.wide * finer), round(window.tall * finer)


def _lit(picture):
    """The colours of a photograph of plaster, how bright each dot is from 0 to 1, and how much of it the model covers."""
    cover = picture[..., 3]
    colour = picture[..., :3] / np.maximum(cover, 1e-3)[..., None]
    return colour, np.clip((colour[..., 0] - 0.16) / 0.84, 0, 1), cover


def toned(picture, red):
    """A photograph of plaster as a wash of cool greys, with what was told to be red in that colour, and how much of each dot the model covers."""
    colour, light, cover = _lit(picture)
    much = np.clip((colour[..., 0] - colour[..., 2]) / np.maximum(colour[..., 0], 1e-3) * 1.02 - 0.01, 0, 1)
    return d.over(d.ramp(light, TONES), d.tint(red) * (0.62 + 0.38 * light[..., None]), much), cover


def washed(picture, washes):
    """The same with its light laid over the colours of another picture, as washed() draws that."""
    _, light, cover = _lit(picture)
    return np.clip(washes * (0.58 + 0.56 * light[..., None]) + 0.22 * np.clip(light - 0.7, 0, 1)[..., None], 0, 1), cover


def rimmed(colour, cover, tone):
    """With a thin line round it, so that pale plaster stands out from white paper."""
    rim = np.clip(d.slope(d.softened(cover, 0.8)) * 2.4, 0, 1) * 0.8
    return d.over(colour, d.tint(tone), np.where(cover > 0.02, rim, (rim > 0) * 1.0)), np.maximum(cover, rim)
