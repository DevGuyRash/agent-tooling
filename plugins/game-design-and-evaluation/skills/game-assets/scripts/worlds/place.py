"""A place while it's being built: the model it goes round, the metres and the time it counts in, and everything made for it.

A place has metres of its own. They're real metres until a model is too large for it, such as a train on a watchmaker's bench. Then the whole place is
drawn larger, and the model stands in it as a miniature. It also has a best side. Whoever wants the model seen from elsewhere has the place turned,
so its light and its view stay behind the model as they were meant. Builders notice neither: for them the model stands at 0, 0, 0 and is seen from
the place's own best side.

Everything made here hangs on one empty and lies in one collection, says "stage" so that nobody takes it for the model, and can be taken away again.
"""
import math
from typing import NamedTuple
import zlib

import bpy
import numpy as np
from mathutils import Vector

from . import view
from .nodes import Tree
from .view import FILM


class Other(NamedTuple):
    """Another model that somebody gave besides the one this place is built round. It isn't seen, and stays as it is. Place.copy_of() shows one."""

    name: str
    whole: object  # what all of it hangs on, an empty at the middle of its floor. Its meshes hang right on that
    low: np.ndarray  # the corners of it all, in metres
    high: np.ndarray


class Standing:
    """One model that stands in a place, as the place counts: the middle and the size of its box, how far its footprint reaches from there, and the spots where it touches the floor."""

    def __init__(self, place, low, high, touches=None):
        low, high = np.asarray(low, float), np.asarray(high, float)
        touches = footing(low, high) if touches is None else np.asarray(touches, float).reshape(-1, 2)
        self.middle, self.size = place.inside((low + high) / 2), float((high - low).max()) / place.unit
        self.wide = float(np.linalg.norm((high - low)[:2])) / 2 / place.unit
        self.stands = min(self.size, 5 * float(high[2] - low[2]) / place.unit)  # how large it is to whatever lies at its feet, which soon covers something flat
        self.touches = place.inside(np.column_stack([touches, np.zeros(len(touches))]))


def footing(low, high, fine=220):
    """The spots (x, y) where what stands between two corners in the scene touches the floor."""
    if not any(ob.type == "MESH" for ob in bpy.context.scene.objects):
        return np.empty((0, 2))
    size, step, seen = float((high - low).max()), float((high - low)[:2].max()) / fine, bpy.context.evaluated_depsgraph_get()
    spots = []
    for x in np.arange(low[0] + step / 2, high[0], step):
        for y in np.arange(low[1] + step / 2, high[1], step):
            hit, where, *_ = bpy.context.scene.ray_cast(seen, (x, y, low[2] - 0.05 * size), (0, 0, 1), distance=0.06 * size)
            if hit and where.z < low[2] + 0.008 * size:
                spots.append((float(x), float(y)))
    return np.array(spots).reshape(-1, 2)


def empty(low=(-1, -1, 0), high=(1, 1, 2), loop=12.0, fps=24, detail=1.0, seed=0):
    """A place with nothing in it, for trying out what stands in places."""
    about = dict(sizes=(0, 1e9), view=dict(round=0, up=5, lens=50, fill=0.6), hides={})
    return Place("nowhere", about, low, high, loop=loop, fps=fps, detail=detail, seed=seed)


class Place:
    """What build() gets. Besides what it can do, it knows this, in its own metres and for whoever builds it:
    size, tall, wide     how large the model is along its longest side, how high it is, and how far its footprint reaches from the middle
    low, high, middle    the corners of the box it stands in, on a floor at height 0, and the middle of that
    eye, side, reach     where the main camera is, from how many degrees round it looks, and how far off it stands
    ankles               how high something may be that lies right in front of the model
    light                which of the lights under `also` is wanted, or "" for its own
    loop, frames, fps    how many seconds its loop takes, how many pictures that is, and how many a second
    detail               how much of the small stuff there is, from 0.1 to 1
    dice, luck           where chance comes from, as numpy hands it out: the same for every model, and other dice for each
    model, others        what the model hangs on, where this place carries it, and the other models of the page, where it has a use for them
    best, note           are to be set: the second of the loop that makes the best picture, and a sentence on how it turned out"""

    def __init__(self, name, about, low, high, light="", views=(), models=(), seen_from=None, loop=12.0, fps=24, hidden=(), detail=1.0, seed=0, held=(), others=()):
        low, high = np.asarray(low, float), np.asarray(high, float)
        self.name, self.about, self.scene = name, about, bpy.context.scene
        self.light = light  # which of its other lights it's built in, as 'by-night', or nothing for its own
        self.fps, self.frames = fps, max(1, round(loop * fps))
        self.loop = self.frames / fps  # seconds, and always a whole number of frames
        self.best = 0.0  # the second of it that makes the best picture
        large, (least, most) = float((high - low).max()), about["sizes"]
        self.box, self.unit = (low, high), large / min(max(large, least), most)
        self.seed, self.dice, self.detail = seed, np.random.default_rng(seed), min(max(detail, 0.1), 1.0)
        self.luck = self.thrown(seed)
        self.others = [Other(*one) for one in others]
        self.note = ""  # what whoever asked should read about how it turned out, in a sentence
        self.wanted = set(about["hides"]) if hidden is True else set(hidden or ())
        if unknown := self.wanted - set(about["hides"]):
            raise ValueError(f"{name} hides nothing called {', '.join(sorted(unknown))}. There are: {', '.join(about['hides'])}")

        # The views, the first of which the place turns its best side to.
        self.views = [view.taken(one) for one in views] or [view.best(about, low, high, round=seen_from)]
        middle, main = (low + high) / 2, self.views[0]
        self.side = about["view"]["round"]
        around = math.atan2(main.at[0] - middle[0], middle[1] - main.at[1]) if np.hypot(*(main.at - middle)[:2]) > 1e-6 else math.radians(self.side)
        self.turn = around - math.radians(self.side)
        self.deep = main.lens / about["view"]["lens"]  # how much farther off everything has to be than through the place's own lens, to look the same through this one

        # The model's box as the place counts, in its own metres and turn.
        corners = self.inside(np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]))
        self.low, self.high = corners.min(0), corners.max(0)
        self.middle = (self.low + self.high) / 2
        self.size, self.tall = float((high - low).max()) / self.unit, float(self.high[2])
        self.ankles = 0.03 * min(self.size, 5 * self.tall)  # what reaches no higher than this may lie in front of the model, since it hides hardly anything of it, unless that's flat
        self.wide = float(np.linalg.norm((high - low)[:2])) / 2 / self.unit  # from its middle to the farthest corner of its footprint
        self.models = [Standing(self, *one) for one in models or [(low, high)]]  # each by itself, where several stand there at once
        self.eyes = [self.inside(one.at) for one in self.views]
        self.eye = self.eyes[0]
        self.reach = max(float(np.hypot(*(self.eye - self.middle)[:2])), self.wide) / self.deep  # how far off the main camera stands, as the place's own lens would have it

        self.mine, self.found, self.materials, self.kinds, self.sums, self.lit_from, self.took = [], [], {}, 0, None, [], set()
        self.collection = self.keep(bpy.data.collections.new(name))
        self.scene.collection.children.link(self.collection)
        self.root = self.stand(bpy.data.objects.new(name, None))
        self.root.parent, self.root.rotation_euler.z, self.root.scale = None, self.turn, (self.unit,) * 3
        self.root.empty_display_size = 0.01
        look = self.scene.view_settings
        self.before = dict(world=self.scene.world, view=(look.view_transform, look.look, look.exposure, look.gamma), camera=self.scene.camera)
        self.model = self.group("carried") if about.get("carries") else None  # what the whole model hangs on, in the pose it's drawn in, where this place moves it
        self.held = [(ob, ob.parent, ob.matrix_parent_inverse.copy()) for ob in held] if self.model else []
        if self.held:
            bpy.context.view_layer.update()
            for ob, *_ in self.held:
                ob.parent, ob.matrix_parent_inverse = self.model, self.model.matrix_world.inverted()
            bpy.context.view_layer.update()

    def thrown(self, seed, by=None):
        """Dice that fall another way for every model, and for each always the same: those that this seed gives it, whichever one the place itself was given. by: what tells one model from
        another. That's its size unless you say, but in some pictures the box is drawn round several, and in others it's in another pose."""
        low, high = self.box
        return np.random.default_rng([seed, zlib.crc32((" ".join(f"{side:.3g}" for side in high - low) if by is None else str(by)).encode())])

    # -- between the scene and the place --------------------------------------------------------------------------------------------------

    def inside(self, points):
        """Places in the scene, as the place counts them."""
        c, s = math.cos(self.turn), math.sin(self.turn)
        points = np.asarray(points, float)
        return np.stack([points[..., 0] * c + points[..., 1] * s, points[..., 1] * c - points[..., 0] * s, points[..., 2]], -1) / self.unit

    def outside(self, points):
        """Places as the place counts them, in the scene."""
        c, s = math.cos(self.turn), math.sin(self.turn)
        points = np.asarray(points, float)
        return np.stack([points[..., 0] * c - points[..., 1] * s, points[..., 1] * c + points[..., 0] * s, points[..., 2]], -1) * self.unit

    # -- composing the picture ------------------------------------------------------------------------------------------------------------

    def at(self, right, beyond, up=0.0):
        """Where something is that lies so far to the right of the model in the picture, and so far beyond it, as the place's own lens has it. Through a longer lens it's put farther
        off, so that the picture stays the same. Takes numbers or rows of them."""
        a = math.radians(self.side)
        right, beyond, up = np.broadcast_arrays(np.asarray(right, float), np.asarray(beyond, float) * self.deep, np.asarray(up, float))
        return np.stack([right * math.cos(a) - beyond * math.sin(a), right * math.sin(a) + beyond * math.cos(a), up], -1)

    def beside(self, share, beyond=0.0):
        """A spot in front of the model or behind it that lies at that share of the picture's half width from its middle, so -0.8 is close to its left edge."""
        return self.at((share + 2 * self.views[0].shift[0]) * (self.reach + beyond) * 18 / self.about["view"]["lens"], beyond)

    def skyline(self, right, far=(20.0, 700.0)):
        """Where the ground meets the sky in the picture, at each of so many degrees to the right of the model: the spot that stands highest there."""
        from .floor import on_floor

        eye, a = self.eye, np.radians(self.side - np.atleast_1d(right))[:, None, None]
        away = np.geomspace(far[0], far[1], 300)[None, :, None] * np.concatenate([-np.sin(a), np.cos(a)], -1)
        spots = on_floor(self, (eye[:2] + away).reshape(-1, 2)).reshape(len(a), 300, 3)
        return spots[np.arange(len(a)), ((spots[..., 2] - eye[2]) / np.linalg.norm(away, axis=-1)).argmax(1)]

    @property
    def spread(self):
        """How far the model reaches from its middle to either side in the picture, and towards and away from us."""
        low, high = self.box
        corners = self.inside(np.array([[x, y, 0] for x in (low[0], high[0]) for y in (low[1], high[1])])) - self.middle
        a = math.radians(self.side)
        return float(np.abs(corners[:, :2] @ [math.cos(a), math.sin(a)]).max()), float(np.abs(corners[:, :2] @ [-math.sin(a), math.cos(a)]).max())

    @property
    def hand(self):
        """How large the small things beside a model are, as a share of what they'd be beside a person: smaller beside a watch, and hardly larger beside a train."""
        return min(self.size / 1.8, 1.6)

    # -- leaving room ---------------------------------------------------------------------------------------------------------------------

    def apart(self, points):
        """How far each point of the floor is from the model's footprint. 0 is under it."""
        points = np.asarray(points, float)
        there = self.outside(np.concatenate([points[..., :2], np.zeros((*points.shape[:-1], 1))], -1))[..., :2]
        low, high = self.box
        return np.linalg.norm(np.maximum(np.maximum(low[:2] - there, there - high[:2]), 0), axis=-1) / self.unit

    def sight(self, points, wide=0.0):
        """How high something may be at each point of the floor without coming between a camera and the model, in any of the views. wide: how far it reaches to every side."""
        points, room = np.asarray(points, float)[..., :2], np.inf
        for eye, one in zip(self.eyes, self.views):
            way = self.middle[:2] - eye[:2]
            far = float(np.linalg.norm(way))
            if far < 1e-6:
                continue
            way, off = way / far, points - eye[:2]
            ahead, aside = off @ way, np.abs(off @ [-way[1], way[0]])
            edge = max(far - self.wide, 0.3 * far)  # where the model begins
            share = np.clip(ahead / edge, 0, 1)
            line = eye[2] + (self.ankles - eye[2]) * share  # the lowest that this camera looks past here
            half = np.maximum(self.wide * 1.1 * share, np.maximum(ahead, 0) * FILM / 2 / one.lens * 1.05 * (share < 0.4)) + 0.04 * self.size  # near the camera it's the whole picture
            before = (ahead > -0.04 * far - wide) & (ahead < edge + wide)
            room = np.minimum(room, np.where(before, np.maximum(line, 0) * 0.75 + 1.5 * np.maximum(aside - half - wide, 0), np.inf))
        return room

    def headroom(self, points, wide=0.0):
        """How high something may be that stands on the ground at each of these points, without standing in the model, in front of it in any view, or in its light."""
        from .floor import floor

        points = np.asarray(points, float)
        off = np.maximum(self.apart(points) - wide, 0)
        high = floor(self, points) if hasattr(self, "lies") else 0  # a hill takes some of that already
        room = np.minimum(0.02 * self.size + 60 * np.maximum(off - 0.12 * self.size, 0), self.sight(points, wide) - np.maximum(high, 0))
        for round, up in self.lit_from:
            way = [math.sin(math.radians(round)), -math.cos(math.radians(round))]
            along, aside = (points[..., :2] - self.middle[:2]) @ way, np.abs((points[..., :2] - self.middle[:2]) @ [-way[1], way[0]])
            in_light = (along > 0) & (aside < self.wide * 1.2 + 0.03 * along + wide)
            room = np.where(in_light, np.minimum(room, off * math.tan(math.radians(up)) * 0.8), room)
        return np.where(off < 0.02 * self.size, 0.0, room)

    def fits(self, points, high, wide=0.0):
        """Which points of the floor have room for something so high and so far across to every side, one size for all or one for each. What hardly reaches the model's ankles
        may lie anywhere."""
        return (self.headroom(points, wide) > high) | ((np.asarray(high) < 0.8 * self.ankles) & (np.asarray(wide) < 0.06 * self.size))

    def room_near(self, spot, high, wide):
        """The nearest spot on the floor to this one where something so high and so far across to every side is in nobody's way."""
        far = np.linspace(0, 1, 40)[:, None] * max(8 * wide, 2 * self.size)
        turn = np.arange(24) / 24 * 2 * math.pi
        spots = np.asarray(spot, float) + np.stack([far * np.cos(turn), far * np.sin(turn), np.zeros((40, 24))], -1).reshape(-1, 3)
        return spots[np.argmax(self.fits(spots, high, wide))]

    def keep_lit(self, round, up):
        """Keeps the way free from the model to the sun, or whatever lights it, that stands so many degrees round and up. To be said before anything is put there."""
        self.lit_from.append((round, up))

    def floor_at(self, spot):
        """How high the ground is at one place, and 0 where there's no ground."""
        from .floor import floor

        return float(floor(self, [spot])[0]) if hasattr(self, "lies") else 0.0

    # -- making things ----------------------------------------------------------------------------------------------------------------------

    def keep(self, block):
        """Something of Blender's that this place made, so that it can take it away again."""
        self.mine.append(block)
        return block

    def stand(self, ob, group=None, at=None, turn=None, size=None):
        """An object, put into the place."""
        self.keep(ob)
        ob["stage"] = True
        ob.parent = group or getattr(self, "root", None)
        if at is not None:
            ob.location = at
        if turn is not None:
            ob.rotation_euler = turn
        if size is not None:
            ob.scale = size if hasattr(size, "__len__") else (size,) * 3
        self.collection.objects.link(ob)
        return ob

    def thing(self, shape, *made_of, name="thing", smooth=True, sharp=None, airy=False, **where):
        """A shape as an object. made_of: a material for each number its faces have, as material() gives them or as something that draws one.
        airy: it's only blown dust, mist or rain, which may drift through the model."""
        mesh = self.keep(shape.mesh(name, smooth, sharp))
        for material in made_of:
            mesh.materials.append(material if isinstance(material, bpy.types.Material) else self.material(material))
        ob = self.stand(bpy.data.objects.new(name, mesh), **where)
        if airy:
            ob["air"] = True
        return ob

    def copy_of(self, other, **where):
        """Another model that somebody gave, one of place.others, as it stands on the middle of its floor. It shares its meshes, so many of them cost little. Gives back what all of it hangs on."""
        whole = self.group(other.name, **where)
        for ob in other.whole.children:
            one = ob.copy()
            one.hide_render = one.hide_viewport = False
            self.stand(one, group=whole)
        return whole

    def group(self, name="group", **where):
        """Something that isn't seen, for things to hang on that move together."""
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_size = 0.05
        return self.stand(ob, **where)

    def material(self, draw, **given):
        """The material that `draw(t, **given)` writes, made once however often it's asked for. draw gives back a surface, or a dict of Surface, Volume and Displacement."""
        key = draw, *sorted(given.items())
        if key not in self.materials:
            material = self.materials[key] = self.keep(bpy.data.materials.new(draw.__name__))
            made = self.write(material, draw, "ShaderNodeOutputMaterial", **given)
            if "Displacement" in made:
                material.displacement_method = "BOTH"
        return self.materials[key]

    def write(self, owner, draw, ending, **given):
        """Fills the node tree of a material, a world or a lamp with what `draw` writes."""
        if owner.node_tree is None:
            owner.use_nodes = True
        owner.node_tree.nodes.clear()
        tree = Tree(owner.node_tree, self)
        made = draw(tree, **given)
        made = made if isinstance(made, dict) else {"Surface": made}
        tree.node(ending, made)
        return made

    def solid(self, name, write):
        """A tree that makes shapes. write(t, points) gets what it's put on, and gives back what comes of it."""
        tree = self.keep(bpy.data.node_groups.new(name, "GeometryNodeTree"))
        tree.is_modifier = True
        for way in "INPUT", "OUTPUT":
            tree.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
        t = Tree(tree, self)
        t.node("NodeGroupOutput", {0: write(t, t.node("NodeGroupInput")[0])})
        return tree

    def shaped(self, ob, name, write):
        """Puts such a tree on an object."""
        ob.modifiers.new(name, "NODES").node_group = self.solid(name, write)
        return ob

    def measure(self, draw, points):
        """What a formula gives at many places at once, as numbers: draw(t, at) writes it as for a material, so that a hill is the same to the ground, to what stands on it and to its paint."""
        points = np.asarray(points, np.float32).reshape(-1, 3)
        if self.sums is None:
            self.sums = bpy.data.scenes.new("sums")
        mesh = bpy.data.meshes.new("sums")
        mesh.vertices.add(len(points))
        mesh.vertices.foreach_set("co", points.ravel())
        ob = bpy.data.objects.new("sums", mesh)
        self.sums.collection.objects.link(ob)
        kept = []

        def write(t, given):
            value = draw(t, t.here)
            kept.append(value.three)
            return t.node("GeometryNodeStoreNamedAttribute", {"Geometry": given, "Name": "sum", "Value": value}, data_type="FLOAT_VECTOR" if value.three else "FLOAT")[0]

        self.shaped(ob, "sums", write)
        layer = self.sums.view_layers[0]
        layer.update()
        found = np.empty(len(points) * (3 if kept[0] else 1), np.float32)
        ob.evaluated_get(layer.depsgraph).data.attributes["sum"].data.foreach_get("vector" if kept[0] else "value", found)
        tree = ob.modifiers[0].node_group
        self.mine.remove(tree)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(mesh)
        bpy.data.node_groups.remove(tree)
        return found.reshape(-1, 3) if kept[0] else found

    # -- time --------------------------------------------------------------------------------------------------------------------------------

    def times(self, seconds):
        """How many whole times something that takes so many seconds happens in one loop. At least once, so that it can come back to where it began."""
        return max(1, round(self.loop / seconds))

    def play(self, thing, what, values, part=-1, how="LINEAR"):
        """Runs one number of a thing through values that are spread evenly over the loop and come back to the first. thing: an object, a lamp's data or any other block."""
        values = np.asarray(values, float)
        self.keyed(thing, what, [(self.frames * i / len(values), value) for i, value in enumerate(values)], part, how)

    def act(self, thing, what, moments, start=0.0, part=-1, how="BEZIER"):
        """Something that happens once in every loop. moments: pairs of (seconds after it starts, value), which end where they began. start: when, as a share of the loop.
        In a loop too short for it, it hurries."""
        long = moments[-1][0]
        pace = self.fps * min(1, 0.92 * self.loop / max(long, 1e-6))
        if not np.allclose(moments[-1][1], moments[0][1]):
            raise ValueError(f"{thing.name}: what it does has to end where it began, or the loop jumps")
        self.keyed(thing, what, [(start * self.frames + after * pace, value) for after, value in moments], part, how)
        return (start * self.loop, start * self.loop + long * pace / self.fps)

    def keyed(self, thing, what, keys, part, how):
        """Keys at frames, and the first again a whole loop later, so that Blender can repeat them for ever."""
        keys = [*keys, (keys[0][0] + self.frames, keys[0][1])]
        for frame, value in keys:
            if part >= 0:
                getattr(thing, what)[part] = value
            else:
                setattr(thing, what, value)
            thing.keyframe_insert(what, index=part, frame=frame)
        if thing.animation_data.action not in self.mine:
            self.keep(thing.animation_data.action)
        for curve in curves(thing.animation_data.action):
            if curve.data_path != what or (part >= 0 and curve.array_index != part):
                continue
            for key in curve.keyframe_points:
                key.interpolation = how
                key.handle_left_type = key.handle_right_type = "AUTO_CLAMPED"
            if not curve.modifiers:
                curve.modifiers.new("CYCLES")

    # -- what's hidden -----------------------------------------------------------------------------------------------------------------------

    def hides(self, name):
        """Whether that one of the things this place can hide is wanted."""
        if name not in self.about["hides"]:
            raise ValueError(f"{self.name}: ABOUT says nothing under hides of {name!r}")
        return name in self.wanted

    def hid(self, name, where, when=None):
        """Says that it's there now. where: the object it is, or a place. when: from which second of the loop to which it shows, where that isn't always."""
        self.hides(name)
        self.found.append(dict(name=name, what=self.about["hides"][name], where=where, when=tuple(float(second) for second in when or (0.0, self.loop))))

    def secrets(self, camera=None):
        """Everything hidden here, so that nobody takes it for part of the model: its name, what it is, from which second to which it shows, and where it is now in the scene.
        With a camera also where it is in the picture, as shares of its width from the left and of its height from the top, and whether it's out at this moment."""
        from bpy_extras.object_utils import world_to_camera_view

        bpy.context.view_layer.update()
        second, told = self.scene.frame_current / self.fps % self.loop, []
        for one in self.found:
            where = one["where"]
            if isinstance(where, bpy.types.Object):
                ob = where.evaluated_get(bpy.context.evaluated_depsgraph_get())
                where = ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box), Vector()) / 8 if ob.type != "EMPTY" else Vector())
            else:
                where = Vector(self.outside(where))
            start, end = one["when"]
            entry = dict(name=one["name"], what=one["what"], when=(round(start, 2), round(end, 2)), where=tuple(round(float(v), 3) for v in where))
            if camera:
                x, y, far = world_to_camera_view(self.scene, camera, where)
                entry["at"] = (round(x, 3), round(1 - y, 3)) if far > 0 and 0 <= x <= 1 and 0 <= y <= 1 else None
                entry["now"] = bool((second - start) % self.loop <= end - start)
            told.append(entry)
        return told

    # -- when it's done ------------------------------------------------------------------------------------------------------------------------

    def done(self):
        """Clears up what only building needed."""
        if self.sums is not None:
            bpy.data.scenes.remove(self.sums)
            self.sums = None

    def leave(self):
        """Takes the whole place away again and gives the scene back as it was."""
        self.done()
        for ob, parent, inverse in self.held:
            ob.parent, ob.matrix_parent_inverse = parent, inverse
        self.held = []
        self.scene.world = self.before["world"]
        self.scene.camera = self.before["camera"]
        look = self.scene.view_settings
        look.view_transform, look.look, look.exposure, look.gamma = self.before["view"]
        for undo in self.before.get("undo", ()):
            undo()
        there = [block for block in self.mine if _alive(block)]
        bpy.data.batch_remove(there)
        self.mine, self.found, self.materials = [], [], {}


def _alive(block):
    try:
        return bool(block.name)
    except ReferenceError:
        return False


def curves(action):
    """The curves of an action, wherever this Blender keeps them."""
    if hasattr(action, "layers"):
        return [curve for layer in action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves]
    return list(action.fcurves)

