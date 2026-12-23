"""Puts a set-up into the open Blender scene, and takes it out again.

A lamp is told how bright it makes white paper on the model and how large it looks from there. What that takes in watts and metres is worked
out here, so one recipe does the same for a ring and for a train, and the same in both of Blender's renderers.

In an empty scene it brings a room of its own. In a place that somebody built it brings only the camera and lamps that light the model alone,
because the light of a place belongs to the place. And for a picture that is cut out it brings the light and nothing that could be seen.
"""
from __future__ import annotations

from functools import cached_property, partial
import math

import bpy
from mathutils import Matrix, Vector
import numpy as np

from . import choosing, framing, props
from .coats import as_in_a_game, dress
from .colours import LUMA, blend, tint
from .nodes import MARK
from .playing import curves
from .reading import SOLID
from .rooms import Room
from .taking import small, take

STAGES = "room", "place", "clear"


class Rig:
    """Lamps, a camera and what's round the model, standing in the scene. remove() leaves the scene as it was."""

    def __init__(self, model, lights, shape, floor, shot, stage="room"):
        """lights: one, or several that a film goes through. shot: the first view, whose camera the lamps count their degrees from. stage: one of
        STAGES, a room of its own, a place that stands there already with its own floor, sky and light, or nothing that can be seen."""
        self.scene, self.model, self.lights, self.shape, self.floor, self.shot, self.base = bpy.context.scene, model, lights, shape, floor, shot, shot.around
        self.size = model.size / 2
        self.gains = [1.0] * len(lights)
        self.mine, self.undo, self.changed = [], [], set()  # all it made, and how to put back all it changed
        self.lamps, self.props = [], []  # each lamp with the number of its light and of its place in the recipe, and each prop with the number of its light
        self.lanterns = []  # what lights the inside of the model, where a film goes in there
        self.room = self.pivot = None
        self.home = self.make("collections", "set-up")
        self.scene.collection.children.link(self.home)
        try:
            self._build(stage)
        except BaseException:  # half a set-up is of no use to anybody
            self.remove()
            raise

    def _build(self, stage):
        self.post = self.add(self.make("objects", "post", None))  # the lamps hang on it and go round with it
        self.post.location = (*self.model.middle[:2], self.floor)
        self.eye = self._camera()
        others = [ob for ob in self.scene.objects if ob.name not in self.home.objects and not ob.hide_render]
        if stage == "place":
            self.pivot = self._pivot()
        else:
            for ob in others:  # the lamps that came with a model, and in a picture of one thing among many all the others
                if ob.type == "LIGHT" and not any(light.own for light in self.lights) or ob.type in SOLID and self.model.objects and ob not in self.model.objects:
                    self.change(ob, "hide_render", True)
            self.room = Room(self, stage == "clear")
        column = 0
        for which, light in enumerate(self.lights):
            for lamp in light.lamps:
                self._hang(lamp, which, column)
                column += 1
            if stage == "room":
                self.props += [(props.build(prop, self), which) for prop in light.props]
        if self.lights[0].coat:
            dress(self, self.lights[0].coat)
        self.undo += as_in_a_game(self.model.objects or None)
        if stage != "place":  # which brings the colours it's meant to be seen in
            self._colours()
        self.all_on()
        bpy.context.view_layer.update()

    def _colours(self):
        """How amounts of light become colours on a screen, so that white paper comes out white and what is brighter keeps its colour."""
        shown = self.scene.view_settings
        for name, value in (("look", "None"), ("exposure", 0.0), ("gamma", 1.0), ("use_curve_mapping", False)):
            self.change(shown, name, value)
        for name in ("Khronos PBR Neutral", "Standard"):  # the first came with Blender 4.2
            try:
                self.change(shown, "view_transform", name)
                break
            except TypeError:
                continue

    # --- what's its own and what isn't ---------------------------------------------------------------------------------------------------

    def named(self, name):
        return MARK + name

    def keep(self, block):
        """Something of Blender's that this made, so that it can take away that and nothing else."""
        self.mine.append(block)
        return block

    def make(self, kind, name, *given, **settings):
        """A new block of Blender's data, as make("materials", "floor")."""
        return self.keep(getattr(bpy.data, kind).new(self.named(name), *given, **settings))

    def add(self, ob):
        """An object of its own into the scene. It's part of the stage and not of the model, and says so."""
        ob["stage"] = True
        self.home.objects.link(ob)
        return ob

    def stand(self, name, data):
        """The same on the post, so that it goes round with the lamps."""
        ob = self.add(self.make("objects", name, data))
        ob.parent = self.post
        return ob

    def change(self, thing, name, value):
        """Change something that isn't ours, and remember how to put it back."""
        one = thing.as_pointer(), name
        if one not in self.changed:  # the first time is the one that counts
            self.changed.add(one)
            self.undo.append(partial(setattr, thing, name, getattr(thing, name)))
        setattr(thing, name, value)

    def remove(self):
        if self.home is None:
            return
        while self.undo:
            try:
                self.undo.pop()()
            except ReferenceError:  # what it belonged to was deleted meanwhile
                pass
        self.hold_still()
        bpy.data.batch_remove(self._still_there())
        self.home, self.mine = None, []
        bpy.context.view_layer.update()

    def _still_there(self):
        """What it made, but for what somebody deleted meanwhile."""
        found = []
        for block in self.mine:
            try:
                found.append(block.id_data)
            except ReferenceError:
                pass
        return found

    def hold_still(self):
        """Forget the last film."""
        for block in self._still_there():
            for moved in (block, getattr(block, "node_tree", None)):
                moves = getattr(moved, "animation_data", None)
                if moves:
                    if moves.action:
                        bpy.data.actions.remove(moves.action)
                    moved.animation_data_clear()

    # --- the camera ----------------------------------------------------------------------------------------------------------------------

    def _camera(self):
        lens = self.make("cameras", "camera")
        ob = self.add(self.make("objects", "camera", lens))
        lens.sensor_width, lens.sensor_fit = framing.FILM, "AUTO"
        ob.rotation_mode = "QUATERNION"
        self.change(self.scene, "camera", ob)
        for name in ("device", "denoising_use_gpu"):  # take() goes on without the graphics card where that is full
            self.change(self.scene.cycles, name, getattr(self.scene.cycles, name))
        render = self.scene.render
        for name, value in (("resolution_x", self.shape[0]), ("resolution_y", self.shape[1]), ("resolution_percentage", 100), ("pixel_aspect_x", 1), ("pixel_aspect_y", 1)):
            self.change(render, name, value)
        return ob

    def _pivot(self):
        """What the model hangs on in a place, where it has to turn itself because the place can't turn round it."""
        pivot = self.add(self.make("objects", "pivot", None))
        pivot.location = self.post.location
        bpy.context.view_layer.update()
        tops = set()
        for ob in self.model.objects:
            while ob.parent:
                ob = ob.parent
            tops.add(ob)
        for ob in tops:
            self.change(ob, "parent", pivot)
            self.change(ob, "matrix_parent_inverse", pivot.matrix_world.inverted())
        return pivot

    def aim(self, eye, turned=0.0):
        """Stand the camera somewhere by itself. turned: how many degrees the lamps have gone round with it."""
        there = np.eye(4)
        there[:3, :3], there[:3, 3] = eye.turn, eye.at
        self.eye.location, self.eye.rotation_quaternion, _ = Matrix(there.tolist()).decompose()
        lens = self.eye.data
        lens.type, lens.sensor_fit, lens.dof.use_dof = "ORTHO" if eye.wide else "PERSP", "AUTO", False
        lens.ortho_scale, lens.lens = eye.wide or 1.0, eye.lens
        lens.shift_x, lens.shift_y = eye.shift
        lens.clip_start, lens.clip_end = eye.far / 100, eye.far * 60
        self.post.rotation_euler.z = math.radians(turned)
        if self.room:
            self.room.turn(self.post.rotation_euler.z, lens.lens)

    def place(self, track, i=0, share=None):
        """Everything where a film has it at one of its pictures. share: how far through it that is, where its place among them doesn't tell."""
        turned = math.radians(track.model[i])
        there = np.eye(4)
        there[:3, :3], there[:3, 3] = track.turn[i], track.at[i]
        there = Matrix(there.tolist())
        if self.pivot:
            self.pivot.rotation_euler.z = turned
        else:
            # In an empty room it's the same whether the model turns or all the rest does the other way, and this way the model stays untouched.
            middle = Matrix.Translation(self.post.location)
            there = middle @ Matrix.Rotation(-turned, 4, "Z") @ middle.inverted() @ there
        self.post.rotation_euler.z = math.radians(float(track.lamps[i])) - (0 if self.pivot else turned)
        at, look, _ = there.decompose()
        if self.eye.rotation_quaternion.dot(look) < 0:
            look.negate()  # the same turn, told the short way from the last picture's
        self.eye.location, self.eye.rotation_quaternion = at, look
        lens, far = self.eye.data, max(float(track.focus[i]), 1e-3)
        lens.type, lens.sensor_fit, lens.shift_x, lens.shift_y, lens.lens = "PERSP", "AUTO", *map(float, track.shift[i]), float(track.lens[i])
        lens.clip_start, lens.clip_end = far / 300, 400 * self.size + 2000
        lens.dof.use_dof = bool(track.open.max() > 0)
        lens.dof.focus_distance = far
        # The blur of something endlessly far away is this share of the picture's width, whatever the size of the model.
        lens.dof.aperture_fstop = max(lens.lens**2 / (far * 1000 * framing.FILM * max(0.05 * float(track.open[i]), 1e-5)), 0.05)
        if track.torch.any() or "torch" in self.__dict__:  # once it's there it has to go out as well
            self.torch.data.energy = _reaching(float(track.torch[i]))
            self.torch.data.shadow_soft_size = 0.1 * max(float(track.torch[i]), 1e-3)
        self._inside(track, i)
        if self.room:
            self.room.turn(self.post.rotation_euler.z, lens.lens)
            if self.room.floor and not self.room.see_through:
                self.room.floor.hide_render = at.z < self.floor  # seen from below, it stands on glass
        for made, _ in self.props:
            made.at(i / len(track) if share is None else share, track.seconds)
        self.shine(track.lights[i], track.power[i])

    def film(self, track, start=1):
        """Every picture of a loop as keyframes, one after another from this frame on. The frame after the last is the first again."""
        self.hold_still()
        self._inside(track)
        moves = lambda values: float(np.ptp(np.asarray(values, float), axis=0).max()) > 1e-9
        turns, going, zooms, fades = moves(track.model), moves(track.at) or moves(track.turn), moves(track.lens), moves(track.lights)
        eye, lens, room = self.eye, self.eye.data, self.room
        keys = []  # what to key, and which of its numbers
        if going or turns and not self.pivot:
            keys += [(eye, "location"), (eye, "rotation_quaternion"), (lens, "clip_start")]
        if turns and self.pivot:
            keys.append((self.pivot, "rotation_euler"))
        if moves(track.lamps) or turns and not self.pivot:
            keys += [(self.post, "rotation_euler")] + ([(room.turned, "default_value")] if room else [])
        if zooms:
            keys += [(lens, "lens")] + ([(room.backdrop["fade"], "default_value")] if room and room.backdrop else [])
        keys += [(lens, "shift_x"), (lens, "shift_y")] if moves(track.shift) else []
        if track.open.max() > 0 and (moves(track.focus) or moves(track.open) or zooms):
            keys += [(lens.dof, "focus_distance"), (lens.dof, "aperture_fstop")]
        if fades and room:
            sockets = [*room.shares, *room.paint.values(), *(socket for name, socket in room.backdrop.items() if name != "fade")]
            keys += [(socket, "default_value") for socket in sockets]
        keys += [(lamp.data, "energy") for lamp, _, column in self.lamps if fades or moves(track.power[:, column])]
        if room and room.floor and not room.see_through and 0 < (track.at[:, 2] < self.floor).sum() < len(track):
            keys.append((room.floor, "hide_render"))
        if track.torch.any():
            keys += [(self.torch.data, "energy"), (self.torch.data, "shadow_soft_size"), *((lamp.data, "energy") for lamp in self.lanterns)]
        for made, _ in self.props:
            keys += [(ob, "location") for ob in made.objects if made.moving] + [(shown, "default_value") for shown in made.shown if fades]
        whole, when = track.with_cuts()
        with _straight_keys():
            for i, frame in enumerate(when):
                self.place(whole, i, frame / len(track))
                for thing, name in keys:
                    thing.keyframe_insert(name, frame=start + frame)
        for block in {thing.id_data for thing, _ in keys}:
            for curve in curves(block.animation_data.action):
                curve.extrapolation = "LINEAR"  # so that what moves through the first and the last picture is blurred there as anywhere else

    @cached_property
    def torch(self):
        """A lamp that the camera carries to where no other light gets. It hangs a little beside the lens, so that what stands out throws a shade."""
        ob = self._bulb("torch", self.eye)
        ob.location = (-0.006 * self.size, 0.01 * self.size, 0.0)
        return ob

    def _bulb(self, name, parent):
        """A small lamp that shines every way and can't be seen itself."""
        data = self.make("lights", name, "POINT")
        data.color, data.specular_factor = tint(5600), 0.3
        ob = self.add(self.make("objects", name, data))
        ob.parent, ob.visible_camera = parent, False
        return ob

    def _inside(self, track, i=0):
        """The lamps that hang inside the model, where a film brings any. They're on while the camera is in there."""
        spots = () if track.lanterns is None else track.lanterns
        while len(self.lanterns) < len(spots):
            self.lanterns.append(self._bulb("lantern", self.pivot))
        for k, lamp in enumerate(self.lanterns):
            on = k < len(spots) and track.torch[i] > 0
            lamp.data.energy = _reaching(float(spots[k][3])) if on else 0
            if on:
                lamp.location = spots[k][:3] - (np.array(self.pivot.location) if self.pivot else 0)
                lamp.data.shadow_soft_size = 0.1 * float(spots[k][3])

    # --- the lamps -----------------------------------------------------------------------------------------------------------------------

    def _hang(self, lamp, which, column):
        """A lamp of the recipe. One that lights the floor as well hangs there twice, once for the model and once for the floor. The second has no
        end to its distance, so the floor is as bright everywhere and shows no patch and no glint of it."""
        alone = bool(self.model.objects) and (not self.room or not lamp.floor)
        apart = lamp.floor and self.model.objects and self.room and self.room.floor and lamp.soft >= 3 and not lamp.pool and lamp.away > 3
        ob = self._lamp(lamp, column)
        if alone or apart:
            ob.light_linking.receiver_collection = self._group("model alone", self.model.objects)
        self.lamps.append((ob, which, column))
        if apart:
            data = self.make("lights", "lamp for the floor", "SUN")
            data.angle, data.color, data.specular_factor = math.radians(lamp.soft), tint(lamp.warm), 0
            _soften(data)
            sun = self.stand("lamp for the floor", data)
            sun.rotation_euler, sun["watts"] = ob.rotation_euler, lamp.power * math.pi
            sun.visible_camera = sun.visible_glossy = False
            sun.light_linking.receiver_collection = self._group("floor alone", [thing for thing in (self.room.floor, self.room.stand) if thing])
            self.lamps.append((sun, which, column))

    def _lamp(self, lamp, column):
        way, far = framing.toward(self.base + lamp.side, lamp.up), lamp.away * self.size
        kind = "SPOT" if lamp.pool else "SUN" if lamp.soft < 3 else "AREA"
        data = self.make("lights", f"lamp {column + 1}", kind)
        if kind == "SPOT":  # with a patch of light round the model and the dark beyond it
            data.spot_size, data.spot_blend, data.shadow_soft_size = 2 * math.atan(lamp.pool / lamp.away), 0.3, far * math.tan(math.radians(lamp.soft / 2))
            watts = lamp.power * 4 * math.pi**2 * far**2
        elif kind == "SUN":  # hard and even from endlessly far away
            data.angle, watts = math.radians(lamp.soft), lamp.power * math.pi
        else:
            wide = 2 * far * math.tan(math.radians(lamp.soft / 2))
            data.shape, data.size, data.size_y = "DISK" if lamp.tall == 1 else "RECTANGLE", wide, wide * lamp.tall
            watts = lamp.power * _watts(wide, wide * lamp.tall, far, lamp.tall == 1)
        data.color = tint(lamp.warm)
        _soften(data)
        ob = self.stand(f"lamp {column + 1}", data)
        ob["watts"], ob.visible_camera = watts, False
        ob.location = Vector(self.model.middle + way * far) - self.post.location
        ob.rotation_euler = Vector(way).to_track_quat("Z", "Y").to_euler()
        return ob

    def _group(self, name, objects):
        """The only things that some lamps light."""
        group = next((block for block in self.mine if isinstance(block, bpy.types.Collection) and block.name.startswith(self.named(name))), None)
        if group is None:
            group = self.make("collections", name)
            for ob in objects:
                group.objects.link(ob)
        return group

    def light_too(self, ob):
        """Let the lamps that light nothing but the model light this as well."""
        for block in self.mine:
            if isinstance(block, bpy.types.Collection) and block.name.startswith(self.named("model alone")):
                block.objects.link(ob)

    def all_on(self):
        """The first light with every lamp as strong as it should be, which is how a picture is taken."""
        self.shine([1.0, *[0.0] * (len(self.lights) - 1)], np.ones(sum(len(light.lamps) for light in self.lights)))

    def shine(self, lights, power, sky=1.0):
        """How much of each light is on, of each of its lamps, and of what comes from everywhere."""
        for lamp, which, column in self.lamps:
            lamp.data.energy = lamp["watts"] * float(power[column]) * float(lights[which]) * self.gains[which]
        if self.room:
            self.room.shine(np.asarray(lights) * sky if self.room.see_through else lights, self.gains)
        for made, which in self.props:
            for shown in made.shown:
                shown.default_value = float(lights[which])

    # --- the light meter -----------------------------------------------------------------------------------------------------------------

    def meter(self, asked=False):
        """Look through the camera at small size and set each light so that the model comes out as bright as it should. asked: whether somebody wanted
        this very light, so that it has to be recognised in a place that has light of its own."""
        model, shot, some = self.model, self.shot, slice(None, None, max(1, len(self.model.points) // 8000))
        sees, square = choosing.visible(model, shot.around, shot.up, some)
        at, _ = framing.seen(shot.eye, model.points[some], self.shape)
        weight = np.where(sees & ((at >= 0) & (at < 1)).all(1), square, 0) * model.area[some]
        if (weight * (model.glow[some] < 0.3)).sum() > 0.05 * weight.sum():
            weight = weight * (model.glow[some] < 0.3)  # what shines by itself is as bright as it is, whatever the lamps do
        if not weight.sum():
            return
        weight = weight / weight.sum()
        face = np.linalg.norm(model.points[some] - model.face.at, axis=1) < model.face.reach if model.face else np.zeros(len(at), bool)

        def look(which, gain):
            """How bright the model's points come out with one light so strong, and the whole picture."""
            self.gains[which] = gain
            self.shine([float(i == which) for i in range(len(self.lights))], np.ones(sum(len(light.lamps) for light in self.lights)))
            picture = self.glance()
            row, column = (np.clip((at[:, i] * n).astype(int), 0, n - 1) for i, n in ((1, picture.shape[0]), (0, picture.shape[1])))
            return picture[row, column] @ LUMA, picture

        for which, light in enumerate(self.lights):
            if not light.most:
                continue
            want = choosing.wanted(model, light.level)
            if self.pivot:
                self._fit_in(which, light, want, weight, at, look, face, asked)
                continue
            for _ in range(3):  # a glint stops counting where it's white already, so one step isn't enough
                bright, _ = look(which, self.gains[which])
                step = min(want / max(float(weight @ np.minimum(bright, 1.5)), 1e-4), choosing.room_to_white(bright, weight, light, face))  # a glint counts as white and no more
                step = min(max(step, 0.25), 4.0)
                self.gains[which] = float(np.clip(self.gains[which] * step, 0.15, light.most))
                if abs(step - 1) < 0.06:
                    break
        self.all_on()

    def _fit_in(self, which, light, want, weight, at, look, face, asked):
        """In a place that has light of its own, a model gets as much more as it needs to be made out, in the colour of what's around it. So it stands in
        that place and isn't pasted on. A light that somebody asked for keeps its colours and gives half of what the model needs at least."""
        alone, picture = look(which, 0.0)
        high, wide = picture.shape[:2]
        beyond = np.ones((high, wide), bool)
        spots = (np.clip(at[weight > 0], 0, 0.999) * [wide, high]).astype(int)
        for across in (-2, 0, 2):
            for down in (-2, 0, 2):
                beyond[np.clip(spots[:, 1] + down, 0, high - 1), np.clip(spots[:, 0] + across, 0, wide - 1)] = False
        around = np.minimum(picture[beyond], 1.0).mean(0) if beyond.any() else np.array([0.2, 0.2, 0.2])
        for lamp, mine, column in self.lamps:
            if mine == which:
                own = light.lamps[column - sum(len(one.lamps) for one in self.lights[:which])]
                lamp.data.color = tint(own.warm if asked else blend(own.warm, tuple(around + 0.02), 0.6))
        want *= float(np.clip((around @ LUMA / 0.25) ** 0.5, 0.7, 1.4))
        added = look(which, 1.0)[0] - alone
        there, more = float(weight @ np.minimum(alone, 1.5)), max(float(weight @ np.clip(added, 0, 1.5)), 1e-4)
        least = min(0.5 * want / more, light.most) if asked else 0.12  # its edges get a little even where that's too much already
        gain = float(np.clip((want - there) / more, least, light.most))
        while gain > 0.12 and choosing.room_to_white(alone + gain * added, weight, light, face) < 1:
            gain *= 0.85
        self.gains[which] = gain

    def glance(self, wide=200):
        """What the camera sees now, small, as amounts of light on the screen in rows from the top down."""
        scene, render = self.scene, self.scene.render
        kept = [(name, getattr(render, name)) for name in ("use_motion_blur", "use_compositing", "use_sequencer")]
        with small(wide, 32 if render.engine == "CYCLES" else 16, media_type="IMAGE", file_format="OPEN_EXR", color_mode="RGB", color_depth="32") as path:
            render.use_motion_blur = render.use_compositing = render.use_sequencer = False
            try:
                take(sure=False)  # it's looked at for its brightness
            finally:
                for name, value in kept:
                    setattr(render, name, value)
            image = bpy.data.images.load(str(path), check_existing=False)
            dots = np.empty(image.size[0] * image.size[1] * 4, np.float32)
            image.pixels.foreach_get(dots)
            dots = dots.reshape(image.size[1], image.size[0], 4)[::-1, :, :3] * 2**scene.view_settings.exposure
            bpy.data.images.remove(image)
        return dots


def _reaching(metres):
    """What it takes for a small lamp to show white paper as about white from so far away."""
    return 0.7 * 4 * math.pi**2 * metres**2


def _watts(wide, high, far, round_):
    """What it takes for a lamp of this size to show white paper at this distance as white. From how much of its sky the lamp fills for the paper."""
    if round_:
        area, share = math.pi * wide * wide / 4, (wide / 2) ** 2 / ((wide / 2) ** 2 + far**2)
    else:
        a, b = wide / 2 / far, high / 2 / far
        p, q = math.sqrt(1 + a * a), math.sqrt(1 + b * b)
        area, share = wide * high, 2 / math.pi * (a / p * math.atan(b / p) + b / q * math.atan(a / q))
    return math.pi * area / share


def _soften(data):
    """Without this the renderer that draws as games do only guesses at the soft edge of a shadow."""
    if hasattr(data, "use_shadow_jitter"):
        data.use_shadow_jitter = True


class _straight_keys:
    """New keys that run straight to the next one, since there is one on every picture. The person's own setting comes back after."""

    def __enter__(self):
        self.edit = bpy.context.preferences.edit
        self.kept = self.edit.keyframe_new_interpolation_type
        self.edit.keyframe_new_interpolation_type = "LINEAR"

    def __exit__(self, *_):
        self.edit.keyframe_new_interpolation_type = self.kept
