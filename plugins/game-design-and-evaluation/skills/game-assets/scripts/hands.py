"""Hands and eyes in an open Blender: photograph the 3D view, and work on what's in the picture with the real sculpt brushes.

It runs inside the open Blender, through whatever lets you run Python there, and stays loaded between two calls. live.py beside it gives you the pictures themselves in the answer to your call,
together with the words. Through anything else you get their paths, and open them.

  import sys; sys.path.insert(0, "THE FOLDER THIS FILE IS IN")
  import hands                                                 through live.py both of these are done already
  clay = hands.on("Root")                                      what you'll sculpt, dense enough to hold the form. Its card is card.md
                                                               beside the open file, or else you name it: hands.on("Root", card="/work/cards/root.md")
  clay.look((0, 0), (90, 0), (35, 25), (0, 90))                from the front, its left, in between and above. "/work/01.png" in front of them says where to keep it
  clay.stroke("Grab", [(420, 310), (455, 300)], .02)           from place to place in that picture, with a brush 2 cm wide
  clay.strokes([("Clay Strips", [(610, 220), (640, 250), (655, 290)], .008, .4),         several at once, each as brush, places,
                ("Smooth", [(300, 210)], .01), ("Draw", [(1410, 95)], .006, .3, {"invert": True})])      width, strength and settings
  clay.look()                                                  what that did: the changed place, before and now

A picture holds all the views you name, each as (degrees round from the front toward +X, degrees up). Places are pixels
of the last picture from its top left corner, all of a stroke in one of its views. After strokes take a new one, because
the old one shows what isn't there any more.

Left in every view lies what it should look like, wherever there's a reference from about that side: the same place, equally
large. The answer says which one that is and how far it was taken from another direction, or that there's none from there.
The clay is drawn without perspective, so in a picture taken from very near the ends differ. look.py --over sees the clay through that very lens.

Whenever anything that shows has changed since the last look, by strokes, by code or by an undo, the clay or any other mesh,
looks have it as it was then too, from the same eye and in the same light, so that you needn't remember it. clay.look()
without any views goes close to what changed, from where you worked on it and once more from farther round, and
clay.look((90, 0)) and the rest show before and now from there. How far it moved, where most, and whether anything moved
elsewhere stands on top.

  clay.against("start")                                        how it was when you began in this file stands beside it as well from now on. "/work/v19.blend" for any version you kept, or
                                                               the name of another mesh in this file. The next clay.look() goes to where the two differ. None for no other.
                                                               Unless you say, it's the file that the card's line "Best so far" names

One or two views where nothing has changed are there twice more: red where the clay stands out from what's around it and
blue where it lies back, which shows ridges and dents that a light hides or that are too broad and shallow for any, and on
top of its reference. relief=True and over=.4 show these any time. A stroke can go into any picture of the clay as it is now.

What sight.py measured is found by itself if it lies with the open file. Whatever else you have, you say:

  clay.like("/work/measured.json")                             another file from sight.py
  clay.like("ear.jpg", (90, 0), at=(.07, 0, .11), tall=.08)    a picture from its left, with that place in the middle and
                                                               8 cm of it from top to bottom. Leave out at and tall where
                                                               it shows the whole thing on a plain background
  clay.like("ear", over=False)                                 a drawing that's right for forms and not for places, so the clay never lies over it
  clay.look("front", "ear")                                    from just where these were taken
  clay.look("front", over=.7)                                  the clay on top of its reference, this strong, with its own lines in blue
  clay.look("front", inside=True)                              what lies hidden inside it, such as bones, in colours through see-through clay. inside="Skull" for one
  clay.look(alone=True)                                        only the clay, once, to see quickly whether a stroke went right

  clay.look(*views, at=(x, y, z), tall=.05)                    that place, five centimetres of it from top to bottom
  clay.stroke(BRUSH, places, wide, strength=None, invert=False, press=1, **settings)
                    strength: the brush's own unless you say. press: how hard along the way, such as (0, 1, 0) for a stroke
                    that fades in and out. settings: any of the brush's own, for this stroke only, such as
                    auto_smooth_factor=.3. Says where it landed, how far it moved the clay and what else it caught.
                    Of several at once, one that misses is only said, and the rest are done
  clay.undo(2)      takes your last two strokes back. Where somebody else has done something since, it says so and does nothing
  clay.fine(.0004)  clay under the brush gets edges of 0.4 mm from now on, wherever it's too coarse. fine(None) ends that
  clay.light(70)    instead of the soft light, a lamp that stands still there while the views turn. light() ends that
  clay.mirror = "X" what's done on one side is done on the other. "" ends that
  clay.done()       leaves sculpt mode and puts the view back the way it was
  hands.brushes()   the names of all brushes

Lengths and places in the scene are metres, unless its units were changed. Among the brushes, a wide Grab is good at large forms. A stroke that says it moved 0 moved less than a ten-thousandth of its brush's width.
Where a form gets too large for its clay, use fine() or remesh.
"""

import contextlib
import dataclasses
import difflib
import io
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zlib

import bmesh
import bpy
import gpu
from bpy_extras import view3d_utils
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

CUTS = "detail_type_method", "detail_refine_method", "constant_detail_resolution"  # what fine() sets
MIRRORS = "use_mirror_x", "use_mirror_y", "use_mirror_z"
SHARED = "size", "strength", "use_unified_size", "use_unified_strength"
FILE = "brushes/essentials_brushes-mesh_sculpt.blend"
WIDE, HIGH = 1568, 1120  # the most pixels a picture has across, and about as many as one or two views have from top to bottom. A model sees no more of a larger one, unless it cuts it up
MOST, LINE = 12, 22  # how many views fit on one picture, and the pixels above each that say what it is
NEAR = 30  # degrees: a reference from farther round than that shows another side
SAME = 6  # degrees: and from farther round than that nothing in the two can lie on top of each other
BEHIND = 0.01, 0.03, 0.07  # what the view shows around the clay, a dark blue that no grey comes near
THROUGH = 0.4  # how strongly it lies over a reference
ELSEWHERE, FORMS, TOO_NEAR = "taken from elsewhere", "right for forms and not for places", "taken from too near"  # why it doesn't
SHADED = "background_type", "background_color", "type", "light", "studio_light", "color_type", "single_color", "show_cavity", "show_shadows", "show_xray", "use_world_space_lighting", "studiolight_rotate_z"

AROUND = (0, 0), (90, 0), (180, 0), (-90, 0), (45, 30), (-45, 30), (135, 30), (-135, 30), (0, 90), (0, -90)  # ways to look at a place that's hidden from where it was looked at last
ROUND = 50  # degrees: a side counts as looked at from within that far round


WRITTEN = {"FLOAT_VECTOR": ("vector", 3, np.float32), "FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32)}  # how to read what a mesh has on its points and faces

INSIDE = {"blue": (0.05, 0.25, 0.9, 1), "red": (0.85, 0.06, 0.03, 1), "green": (0.05, 0.6, 0.1, 1), "yellow": (0.9, 0.65, 0.02, 1), "purple": (0.5, 0.05, 0.7, 1), "turquoise": (0.02, 0.6, 0.6, 1)}


@dataclasses.dataclass(eq=False)
class Kept:
    """How one mesh was: its points where they stood in the scene, the points of every face, where each face begins among them, and which faces are shaded flat, or None for none."""

    points: np.ndarray
    corners: np.ndarray
    begin: np.ndarray
    flat: np.ndarray = None

    def mesh(self):
        """A mesh of it, which whoever asks for it takes away again."""
        mesh = bpy.data.meshes.new("before")
        for things, what, values in (mesh.vertices, "co", self.points), (mesh.loops, "vertex_index", self.corners), (mesh.polygons, "loop_start", self.begin):
            things.add(len(values))
            things.foreach_set(what, values.ravel())
        mesh.update(calc_edges=True)
        mesh.shade_smooth()
        if self.flat is not None:
            mesh.polygons.foreach_set("use_smooth", ~self.flat)
        return mesh

    def shows(self):
        """Whether there's any of it to see: it has faces and isn't scaled to nothing."""
        return len(self.corners) > 0 and bool(np.ptp(self.points, axis=0).any())

    def same(self, other):
        return self is other or self.points.shape == other.points.shape and np.abs(self.points - other.points).max(initial=0) <= 1e-7 * max(1, np.abs(self.points).max(initial=0)) and self.cut(other)

    def cut(self, other):
        """Whether it's cut into the same faces, and those are shaded the same."""
        return np.array_equal(self.corners, other.corners) and np.array_equal(self.begin, other.begin) and np.array_equal(*(np.zeros(0) if one.flat is None else one.flat for one in (self, other)))

    def recut(self, other):
        """The corners of the faces that aren't in both of them as often, or that are shaded otherwise there."""
        faces, places = [], []
        for one in self, other:
            points, flat = one.points.astype(np.float32) + 0, np.zeros(len(one.begin), np.uint64) if one.flat is None else one.flat.astype(np.uint64)
            faces.append(_mixed(_faced(_mixed(_numbers(points, "place"))[one.corners], one.begin) + flat))
            places.append(points[one.corners])
        which = np.unique(np.concatenate(faces), return_inverse=True)[1]
        often = [np.bincount(some, minlength=len(which)) for some in np.split(which, [len(faces[0])])]
        around = np.concatenate([np.diff(one.begin, append=len(one.corners)) for one in (self, other)])
        return np.concatenate(places)[np.repeat((often[0] != often[1])[which], around)]

    def off(self, places):
        """How far some places are from its surface."""
        mesh, faces = self.mesh(), bmesh.new()
        faces.from_mesh(mesh)
        tree = BVHTree.FromBMesh(faces)
        faces.free()
        bpy.data.meshes.remove(mesh)
        return np.array([tree.find_nearest(place)[3] or 0 for place in places.tolist()])

    def to(self, new):
        """Where points are in the new one, how far each of them has moved, and how far apart those are that did."""
        if len(self.points) == len(new.points) and np.array_equal(self.corners, new.corners):
            return new.reached(np.linalg.norm(new.points - self.points, axis=1))
        some = [np.arange(0, len(one.points), max(1, len(one.points) // 20000)) for one in (new, self)]  # its points are others now, so it's the way from some of them to the other surface, from both, because what's gone is only in the old one
        (at, far, apart), (was, gone, before) = (one.reached(other.off(one.points[those]), those) for one, other, those in zip((new, self), (self, new), some))
        return np.concatenate([at, was]), np.concatenate([far, gone]), max(apart, before)

    def reached(self, far, those=slice(None)):
        """Where its points are, how far each of them has moved, and the longest way along a face from one that did to the next. Those next to one that has moved count a little as well, since the faces between them are others now.
        far: how far all or some of them have moved, and those: which."""
        every = np.zeros(len(self.points))
        every[those] = far
        one, next_ = self.corners, self.corners[_after(self.begin, len(self.corners))]
        edges = (every[one] > every.max() * 0.1) | (every[next_] > every.max() * 0.1)
        one, next_ = one[edges], next_[edges]
        round_ = np.zeros(len(self.points), bool)
        round_[those] = round_[one] = round_[next_] = True
        every[one], every[next_] = (np.maximum(every[ends], every.max() * 0.11) for ends in (one, next_))
        return self.points[round_], every[round_], float(np.linalg.norm(self.points[one] - self.points[next_], axis=1).max(initial=0))


@dataclasses.dataclass(eq=False)
class Version:
    """How everything that shows was at one time, mesh by mesh, or only some of it, and then the rest counts as it is now."""

    name: str
    parts: dict
    all: bool = True

    def other(self, now):
        """The meshes that aren't the same now, and those that came or went."""
        names = {**self.parts, **(now.parts if self.all else {})}
        return [name for name in names if not (name in self.parts and name in now.parts and self.parts[name].same(now.parts[name]))]

    def to(self, now):
        """Where and how far things moved until they were as they are now, or where the faces are others if nothing moved, or None where all looks the same."""
        found, new, gone, recut = [], [], [], []
        for name in self.other(now):
            was, is_ = self.parts.get(name), now.parts.get(name)
            if was and is_:
                at, far, apart = was.to(is_)
                if far.max() < 5e-5 * np.ptp(is_.points, axis=0).max():  # nobody would see that, and a mesh cut finer is off by as much
                    if not was.cut(is_) and len(places := was.recut(is_)):
                        recut.append((name, np.concatenate([is_.points, places]), np.repeat([0.0, 1.0], [len(is_.points), len(places)]), is_.reached(1)[2]))
                    continue
            else:  # all of it counts
                (gone if was else new).append(name)
                at, far, apart = (was or is_).reached(np.ptp((was or is_).points, axis=0).max())
            found.append((name, at, far, apart))
        before, some = self.name == "before", lambda names: ", ".join(names[:6]) + f" and {len(names) - 6} more" * (len(names) > 6)
        if not found and not recut:
            return None
        others_ = [one[0] for one in recut]
        only, found = not found, found or recut
        name, at, far, _ = max(found, key=lambda one: one[2].max())
        spot, most = at[far.argmax()], float(far.max())
        everything, ways = np.concatenate([one[1] for one in found]), np.concatenate([one[2] for one in found])
        size = float(np.ptp(everything, axis=0).max())
        spots = everything[ways > most * 0.1]
        away = np.linalg.norm(spots - spot, axis=1)
        steps = np.sort(away)
        gaps = np.flatnonzero(steps[1:] > 1.6 * steps[:-1] + 0.02 * size + max(one[3] for one in found))
        reach = float(steps[gaps[0]] if len(gaps) else steps[-1])  # as far as it goes on without a gap, so that the other side of something mirrored counts by itself
        if name in new + gone:  # that counts as one, however many pieces it's made of
            reach = max(reach, float(np.linalg.norm(at - spot, axis=1).max()))
        low, high = spots[away <= reach].min(0), spots[away <= reach].max(0)
        ways = np.array(list(np.ndindex(3, 3, 3))[:13]) - 1.0
        broad = np.ptp(everything @ (ways / np.linalg.norm(ways, axis=1, keepdims=True)).T, axis=0).max()  # from whichever side
        fine = max(0, 3 - math.floor(math.log10(size)))
        place = lambda spot: "(" + ", ".join(f"{round(float(v), fine) + 0:g}" for v in spot) + ")"  # noqa: E731
        said = []
        if only:
            said.append(f"{'since the last look' if before else f'against {self.name}'} nothing moved, and only the faces or their shading are others: {some(others_)}, around {place((low + high) / 2)}")
        elif name not in new + gone:
            stretch = float(np.linalg.norm(high - low))
            words = f"{'since the last look' if before else f'against {self.name}'} {name if len(now.parts) > 1 else 'it'} {'moved' if before else 'differs'} by up to {_length(most)}, most at {place(spot)}"
            said.append(words + f", over a stretch of {_length(stretch)}" * (stretch > size / 1000))
            rest = (far > most * 0.1) & (np.linalg.norm(at - spot, axis=1) > reach)
            if rest.any():
                there = np.flatnonzero(rest)[far[rest].argmax()]
                said.append(f"apart from that by up to {_length(far[there])} at {place(at[there])}")
        if others := [f"{one} by up to {_length(ways.max())} at {place(spots[ways.argmax()])}" for one, spots, ways, _ in found if not only and one not in [name, *new, *gone]]:
            said.append(f"{'also moved' if said else 'moved'}: {some(others)}")
        if others_ and not only:
            said.append(f"not moved, but with other faces or shading: {some(others_)}")
        if new:
            said.append(f"{'new since the last look' if before else f'not there in {self.name}'}: {some(new)}")
        if gone:
            said.append(f"{'gone or hidden since the last look' if before else f'only in {self.name}'}: {some(gone)}")
        gathered = spots[away <= reach]
        boxes = {one: _ends(places[far > far.max() * 0.1]) for one, places, far, _ in [*found, *recut] if one not in (name, *gone)}  # where else to look
        return {"middle": (low + high) / 2, "spots": gathered[:: max(1, len(gathered) // 40)], "tall": float(np.clip(np.linalg.norm(high - low) * 1.6, size * 0.06, broad * 1.1)), "boxes": boxes, "said": ". ".join(said)}


HELD = {}  # whatever is being sculpted, so that it can be taken up again in the next call
SEEN = {}  # whichever mesh is worked on: how everything was when the first one was taken up and at the last look, how it was before the last change and what that was


@bpy.app.handlers.persistent
def _another_file(*_):
    HELD.clear()
    SEEN.clear()


bpy.app.handlers.load_post.append(_another_file)


def _printed_steps(manager):
    """Before Blender exposed undo_stack, the same row was only printed, by C, to standard output."""
    import ctypes
    import re

    flush = ctypes.CDLL("ucrtbase" if os.name == "nt" else None).fflush
    with tempfile.TemporaryFile() as out:
        flush(None)
        saved = os.dup(1)
        try:
            os.dup2(out.fileno(), 1)
            manager.print_undo_steps()
            flush(None)
        finally:
            os.dup2(saved, 1)
            os.close(saved)
        out.seek(0)
        lines = out.read().decode().splitlines()
    steps, active = [], []
    if lines and lines[0].startswith(f"Undo {len(lines) - 1} Steps "):
        for i, line in enumerate(lines[1:]):
            step = re.fullmatch(r"\[([ *])[ #][ M]([ S])\] +(\d+) \{([0-9a-fA-Fx]+)\} type='([^']+)', name='(.*)'", line)
            if not step or int(step[3]) != i:
                return []
            if step[1] == "*":
                active.append(i)
            steps.append((int(step[4], 16), step[5], step[6], step[2] == "S"))
    return steps[: active[0] + 1] if len(active) == 1 else []


def _row(begin):
    """Blender's steps from our starting place through the active one. A substep goes back with the step above it."""
    manager = bpy.context.window_manager
    if stack := getattr(manager, "undo_stack", None):
        steps = [(step.as_pointer(), step.type, step.name, step.is_substep) for step in stack.steps][: stack.active_index + 1]
    else:
        try:
            steps = _printed_steps(manager)
        except (OSError, ValueError):
            return []
    if not steps or steps[-1][3]:
        return []
    first = next((i for i, step in enumerate(steps) if step[2] == begin), len(steps))
    return [step[:3] for step in steps[first:] if not step[3]]


@bpy.app.handlers.persistent
def _back(*_):
    """Forget steps as soon as somebody goes back over them. A new stroke can reuse their very addresses."""
    for clay in HELD.values():
        row, count = _row(clay.begin), len(clay.marks)
        while clay.marks and clay.marks[-1][1] not in row:
            clay.marks.pop()
        if clay.marks and len(clay.marks) < count and clay.marks[-1][1] == row[-1] and not clay.undoing and clay.mine():
            clay.marked(back=True)  # know the surface somebody went back to, even in the middle of several Multires strokes


bpy.app.handlers.undo_post.append(_back)


def forget():
    """Puts down whatever is being sculpted, and forgets what was seen here and said of it, for somebody who begins anew in the same Blender."""
    for held in list(HELD.values()):
        try:
            held.done()
        except Exception as error:  # whatever it was, the next one still begins
            print(f"{held.name} couldn't be put back the way it was: {error}")
    HELD.clear()
    SEEN.clear()


def brushes():
    """What the sculpt brushes that come with this Blender are called."""
    with bpy.data.libraries.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "assets", *FILE.split("/")), assets_only=True) as (there, _):  # some have others in them that nobody can take up
        return sorted(name for name in there.brushes)


def on(name, mirror=None, card=None):
    """Takes an object into sculpt mode, in the largest 3D view that's open, or goes on with it where it was left. card: the file with its card, where that isn't card.md beside the open file, or "none"."""
    thing = bpy.data.objects.get(name)
    if thing is None or thing.type != "MESH":
        raise ValueError(f"there's no mesh called {name}, only {', '.join(ob.name for ob in bpy.data.objects if ob.type == 'MESH')[:300] or 'nothing'}")
    if bpy.app.background:
        raise RuntimeError("brushes need a Blender with a window. On a machine without a screen it can stand on a virtual one")
    bpy.context.view_layer.update()  # code can have changed that just now
    axes = np.array(thing.matrix_world)[:3, :3]
    long = np.linalg.norm(axes, axis=0)
    if long.min() < 0.99 * long.max() or np.abs(np.triu((axes / long).T @ (axes / long), 1)).max() > 0.01:
        own = min(abs(v) for v in thing.scale) < 0.99 * max(abs(v) for v in thing.scale)
        free = "" if own else "free it with bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM') and then "
        raise ValueError(f"{name} is scaled by {_short(long)}{'' if own else ', by what it hangs on'}, and a brush would work as unevenly. Select it alone, and {free}"
                         "apply its scale with bpy.ops.object.transform_apply(location=False, rotation=False)")
    held = HELD.get(name)
    if held is None or not held.mine():
        for other in [one for one in HELD.values() if one is not held]:
            other.done()  # only one can be sculpted at a time, and it gets its own view back
        held = HELD[name] = Clay(thing, held)
    held.mirror, held.named = held.mirror if mirror is None else mirror, card or held.named
    return held


class Clay:
    def __init__(self, thing, held=None):
        self.name, self.mirror, self.views, self.tiles, self.brush, self.looks = thing.name, held.mirror if held else "", [(0, 0)], [], None, 0
        self.file, self.own, self.named = (held.file, held.own, held.named) if held else (None, {}, None)  # what sight.py wrote, the references that were named one by one, and its card
        self.worked = None  # from where the last stroke was made
        self.named_best, self.other, self.carded = (held.named_best, held.other, held.carded) if held else ("card", None, None)  # what to hold it against
        self.apart = held.apart if held else set()  # the references it never lies over
        self.unseen, self.said, self.hidden, self.outside = None, None, [], []  # the sides nobody has looked at since the last stroke, and the card and the meshes that no view shows as they were last told
        self.area = held.area if held else None
        self.area = self.window()[1].as_pointer()  # the same one from now on, however many are opened
        if held:  # it left sculpt mode without done(), so what it was like before is still to be put back
            self.dressed, self.kept, self.chosen = held.dressed, held.kept, held.chosen
        else:
            layer = self.layer()
            self.dressed, self.kept = {}, None
            self.chosen = [ob.name for ob in layer.objects if ob.select_get(view_layer=layer)], getattr(layer.objects.active, "name", None), getattr(layer.objects.active, "mode", "OBJECT"), thing.hide_get(view_layer=layer)
        try:
            self.take_up(thing)
        except Exception:
            with contextlib.suppress(Exception):  # what went wrong first is what counts
                self.done()
            raise

    def take_up(self, thing):
        with self.here():
            if bpy.context.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            layer = self.layer()
            for ob in layer.objects:
                ob.select_set(False, view_layer=layer)
            thing.hide_set(False, view_layer=layer)
            thing.select_set(True, view_layer=layer)
            layer.objects.active = thing
            bpy.ops.object.mode_set(mode="SCULPT")
            self.began()  # or else taking back the first stroke would leave sculpt mode too
        if not self.kept:  # only now, because a scene that nobody has sculpted in has no settings for that
            self.kept = [(name, getattr(thing.data, name)) for name in MIRRORS], [(name, getattr(self.shared(), name)) for name in SHARED], [(name, getattr(self.tools().sculpt, name)) for name in CUTS], self.asset()
        self.dress()
        self.points = self.read()
        with self.settled():
            self.marked()
            if "start" not in SEEN:
                SEEN["start"] = SEEN["last"] = self.state()

    @property
    def steps(self):
        """How many strokes can be taken back, and turns of fine() with them."""
        return max(0, len(self.marks) - 1)

    @property
    def thing(self):
        """Looked up every time, because taking something back replaces it."""
        return bpy.data.objects[self.name]

    def window(self):
        found = [(area.width * area.height, window, area) for window in bpy.context.window_manager.windows for area in window.screen.areas if area.type == "VIEW_3D"]
        if not found:
            raise RuntimeError("no 3D view is open in this Blender")
        _, window, area = max(found, key=lambda one: (one[2].as_pointer() == self.area, one[0]))
        return window, area, next(region for region in area.regions if region.type == "WINDOW"), area.spaces.active

    def layer(self):
        """What the window that's worked in shows. Which things are hidden, picked and active there is another matter than in any other window."""
        return self.window()[0].view_layer

    def mine(self):
        """Whether this still is what's being sculpted, and the brushes would work on it and on nothing else."""
        thing = bpy.data.objects.get(self.name)
        return HELD.get(self.name) is self and thing is not None and thing.mode == "SCULPT" and self.layer().objects.active == thing

    def ready(self):
        if not self.mine():
            raise RuntimeError(f"{self.name} isn't what's being sculpted any more, so nothing was done. Take it up again with hands.on(\"{self.name}\")")

    def shared(self):
        """The size and strength that all brushes go by."""
        return getattr(self.tools().sculpt, "unified_paint_settings", None) or self.tools().unified_paint_settings

    def tools(self):
        """The settings of the scene that's in the window that's worked in, since another window can have another one."""
        return self.window()[0].scene.tool_settings

    def asset(self):
        """Which brush is in hand, as Blender names it, or None."""
        held = getattr(self.tools().sculpt, "brush_asset_reference", None)
        return (held.asset_library_type, held.asset_library_identifier, held.relative_asset_identifier) if held and held.relative_asset_identifier else None

    def graph(self):
        """What modifiers and parents make of everything there."""
        with self.here():
            return bpy.context.evaluated_depsgraph_get()

    def here(self):
        window, area, region, space = self.window()
        return bpy.context.temp_override(window=window, screen=window.screen, area=area, region=region, space_data=space)

    def dress(self):
        """Gets the 3D view ready for pictures, once."""
        space = self.window()[3]
        if space.as_pointer() in self.dressed:  # it can be another one, once somebody has gone to another workspace
            return
        look, eye = space.shading, space.region_3d
        self.dressed[space.as_pointer()] = [("shading", name, _plain(getattr(look, name))) for name in SHADED] + [("overlay", "show_overlays", space.overlay.show_overlays), ("", "clip_end", space.clip_end),
            *(("region_3d", name, getattr(eye, name)) for name in ("view_perspective", "view_distance")), ("region_3d", "view_matrix", eye.view_matrix.copy())]  # the distance before the matrix, because it moves the eye
        space.overlay.show_overlays = look.show_cavity = look.show_shadows = look.show_xray = False
        look.type, look.color_type, look.single_color = "SOLID", "SINGLE", (0.62, 0.6, 0.58)
        look.background_type, look.background_color = "VIEWPORT", BEHIND
        self.light()

    def redraw(self):
        with self.here(), contextlib.redirect_stdout(io.StringIO()):  # it says how long that took
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)

    # What the clay is like

    def finer(self):
        return self.thing.use_dynamic_topology_sculpting

    def multires(self):
        """The modifier whose finer points the brushes move, or None where they move the mesh's own, as they do where it's switched off, stands at its coarsest or shapes only its base."""
        change = next((change for change in self.thing.modifiers if change.type == "MULTIRES" and change.show_viewport), None)
        return change if change and change.sculpt_levels and not change.use_sculpt_base_mesh else None

    def read(self):
        """Every point where it is now, or None where Blender keeps the sculpted shape elsewhere."""
        thing = self.thing
        if thing.data.shape_keys or self.multires():
            return None
        if self.finer():  # the new clay isn't in the mesh before that
            with self.here():
                bpy.ops.ed.flush_edits()
        mesh = thing.data
        points = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", points)
        place = np.array(thing.matrix_world)
        return points.reshape(-1, 3) @ place[:3, :3].T + place[:3, 3]

    def mark(self):
        """With Multires the finer points are known only outside sculpt mode. Measure them in the mesh's own coordinates, however far from the origin it stands."""
        if self.multires():
            with self.settled():
                mesh = self.thing.evaluated_get(self.graph()).data
                points = np.empty(len(mesh.vertices) * 3, np.float32)
                mesh.vertices.foreach_get("co", points)
                points = points.reshape(-1, 3).astype(np.float64)
            chance, sets = np.random.default_rng(0), self.written("FACE", len(self.thing.data.polygons))
            return np.array([len(points), np.linalg.norm(points), *(np.vdot(points, chance.standard_normal(points.shape)) for _ in range(4)), *divmod(int(_mixed(sets + np.arange(len(sets), dtype=np.uint64)).sum()), 2**32)])
        return self.bare()

    def bare(self):
        """The mesh's own points, faces and whatever brushes leave on them. With fine() on, Blender puts those in another order now and then, so there it doesn't count."""
        if self.finer():  # the new clay isn't in the mesh before that
            with self.here():
                bpy.ops.ed.flush_edits()
        points, (corners, begin) = _mixed(self.written("POINT", len(self.thing.data.vertices))), self.faces()
        faces = self.written("FACE", len(begin)) + _faced(points[corners] + self.written("CORNER", len(corners)), begin)
        if not self.finer():
            points, faces = (_mixed(numbers + np.arange(len(numbers), dtype=np.uint64)) for numbers in (points, faces))
        return np.array([len(points), len(begin), self.finer(), points.sum(), _mixed(faces).sum()], np.uint64)

    def other_work(self):
        """Going back to a whole-file step can put the object's placement and even a face's material back too, though somebody changed them without leaving a step."""
        thing, mesh = self.thing, self.thing.data
        found = [np.array(thing.matrix_world).tobytes(), thing.active_shape_key_index, tuple(thing.color), tuple(slot.name for slot in thing.material_slots)]
        for one in thing, mesh:
            found.append((one.name, hash(repr(list(one.items())))))
        for one in mesh.attributes:
            if not len(one.data) or one.name.startswith(".sculpt_dyntopo_node_id_") or one.name in {"position", ".sculpt_mask", ".sculpt_face_set", ".corner_vert", mesh.color_attributes.active_color_name}:
                continue
            field = one.data[0].bl_rna.properties[1]
            if field.type == "STRING":
                values = tuple(v.value for v in one.data)
            else:
                kind = {"BOOLEAN": bool, "INT": np.int32, "FLOAT": np.float32}[field.type]
                rows = np.empty(len(one.data) * (field.array_length or 1), kind)
                one.data.foreach_get(field.identifier, rows)
                values = rows.tobytes()
            found.append((one.name, one.domain, one.data_type, hash(values)))
        return found

    def written(self, domain, many):
        """A number for all that brushes have left on each point, face or corner of a face, and 0 where they left nothing."""
        mesh, numbers = self.thing.data, np.zeros(many, np.uint64)
        for one in mesh.attributes:
            if one.domain == domain and one.name in {"position", ".sculpt_mask", ".sculpt_face_set", mesh.color_attributes.active_color_name} and one.data_type in WRITTEN:
                what, wide, kind = WRITTEN[one.data_type]
                values = np.empty(many * wide, kind)
                (self.thing.active_shape_key.data if mesh.shape_keys and one.name == "position" else one.data).foreach_get("co" if mesh.shape_keys and one.name == "position" else what, values)
                numbers += _numbers(values.reshape(many, wide) - (one.name == ".sculpt_face_set"), one.name)  # every face begins in set 1
        return numbers

    def faces(self):
        """The points of every face, and where each face begins among them."""
        mesh = self.thing.data
        corners, begin = np.empty(len(mesh.loops), np.int32), np.empty(len(mesh.polygons), np.int32)
        mesh.loops.foreach_get("vertex_index", corners)
        mesh.polygons.foreach_get("loop_start", begin)
        return corners, begin

    # Looking

    def like(self, picture, side=None, at=None, tall=None, over=None):
        """What it should look like: the file sight.py wrote, or one picture, with the side it shows as (degrees round, degrees up) and, unless that's all of the thing on a plain background, the place in its middle and how much it shows from top to bottom. over=False: it's right for forms and not for places, so from now on the clay never lies over it. A reference that's known already goes by its name for that."""
        import look
        import picture as pictures

        if over is not None:
            known = side is None and picture in self.references()[0]
            (self.apart.discard if over else self.apart.add)(picture if known else Path(picture).stem)
            if known:
                return
        path = Path(picture).absolute()
        if path.suffix.lower() == ".json":
            if not look.pictures(path):
                raise ValueError(f"{path} isn't what sight.py wrote")
            self.file = str(path)
            return
        if side is None or (at is None) != (tall is None):
            raise ValueError("say which side it shows, as (90, 0) for its left, and at= with tall= unless it shows the whole thing")
        art = pictures.artwork(path)
        crop, low, high = [0, 0, art.shape[1], art.shape[0]], 0, art.shape[0]
        middle = np.array(crop[2:]) / 2
        if tall is None:
            empty = pictures.paper(art)
            if not 0.03 < empty.mean() < 0.98:
                raise ValueError("it has no plain background to tell the thing by, so say at= and tall=, the place in its middle and how much it shows from top to bottom")
            ys, xs = np.nonzero(~empty)
            low, high = ys.min(), ys.max() + 1
            middle = np.array([xs.min() + xs.max() + 1, low + high]) / 2
        self.own[path.stem] = dict(art=str(path), crop=crop, side=side, at=at, tall=tall, high=float(high - low), pixel=middle)

    def references(self):
        """The camera of each reference there is, by its name, and what to say of those that are gone."""
        import look
        import measure
        import views

        file = self.file or bpy.data.filepath and look.measured(Path(bpy.data.filepath))
        found = dict(views.load(file)) if file else {}
        gone = [f"{found.pop(name).art}, from {Path(file).name}, isn't there any more" for name in [name for name, eye in found.items() if not os.path.isfile(eye.art)]]
        for eye in found.values():  # it's in metres, and a scene can count in something else
            eye.shift = eye.shift / measure.unit()
        for name, own in self.own.items():
            at, tall = own["at"], own["tall"]
            if tall is None:  # the whole thing, so it's as tall as all that stands there now
                at, (_, tall, _) = self.reach(_facing(own["side"]), whole=True)
            found[name] = views.straight(own["art"], own["crop"], own["side"], at, own["high"] / tall, own["pixel"])
        return found, gone

    def others(self):
        from measure import SOLID

        layer = self.layer()
        return [ob for ob in layer.objects if ob.type in SOLID and ob.name != self.name and ob.visible_get(view_layer=layer)]

    def across(self, tall):
        """How much a view has to show from top to bottom for this much to fit from side to side too, where it's higher than wide."""
        region = self.window()[2]
        return tall * max(1, region.height / region.width)

    def outer(self):
        """Places that all of the thing lies between: its own points, and its box where Multires or another modifier shows more than those. That can still be the box from before the last strokes."""
        more = self.points is None or any(change.show_viewport for change in self.thing.modifiers)
        return np.concatenate([*([] if self.points is None else [self.points]), *([_corners(self.thing)] if more else [])])

    def reach(self, axes, whole=False):
        """The middle of the thing as seen this way, and how far it goes from side to side, from top to bottom and in depth. whole: with all other meshes that show."""
        points = np.concatenate([self.outer(), *(_corners(ob) for ob in (self.others() if whole else ()))])
        flat = points @ axes.T
        low, high = flat.min(0), flat.max(0)
        return (low + high) / 2 @ axes, np.maximum(high - low, 1e-6)

    def close_together(self):
        """Whether everything else that shows reaches hardly farther than the clay, so that a look at all of it can hold that too without the clay getting small."""
        own, every = (np.linalg.norm(self.reach(np.eye(3), whole)[1]) for whole in (False, True))
        return every <= 1.5 * own

    def turn(self, axes, at=None, tall=None):
        """Turns the 3D view, without perspective, so that right, up and toward the eye are these. Returns the place in its middle, how much it shows from top to bottom, and how much of its width is needed."""
        _, _, region, space = self.window()
        wide = tall
        space.clip_end = max(space.clip_end, 4 * self.reach(axes, whole=True)[1].sum())  # what lies farther off isn't drawn, however large the scene is
        if at is None or tall is None:
            middle, (across, high, _) = self.reach(axes, whole=at is None and tall is None and self.close_together())
            wide = tall or max(across, 1e-6) * 1.12 + 2 * abs(axes[0] @ (np.array(middle if at is None else at) - middle))
            tall = tall or max(high, across * region.height / region.width) * 1.12
            at = middle if at is None else at
        right, above, toward = (Vector(axis) for axis in axes)
        eye = space.region_3d
        eye.view_perspective, eye.view_rotation, eye.view_location = "ORTHO", _turned(right, above, toward), Vector(at)
        eye.view_distance = tall
        eye.update()
        shows = region.height / ((self.pixel(Vector(at) + above * tall / 4) - self.pixel(at)).length * 4 / tall)
        eye.view_distance *= tall / shows
        eye.update()
        return np.array(at, float), tall, min(wide, tall * region.width / region.height)

    def pixel(self, place):
        """Where a place in the scene lies in the 3D view, from its bottom left corner."""
        _, _, region, space = self.window()
        return view3d_utils.location_3d_to_region_2d(region, space.region_3d, Vector(place))

    @contextlib.contextmanager
    def settled(self):
        """What strokes did is in whatever Blender draws and measures, which otherwise still has the clay from before them. With Multires that's so only outside sculpt mode, so that's left meanwhile."""
        change = self.multires() if self.thing.mode == "SCULPT" else None
        if not change:
            if not self.finer():  # there read() does it
                self.thing.data.update_tag()
            yield
            return
        name, levels, change.levels = change.name, change.levels, change.sculpt_levels
        with self.here():
            bpy.ops.object.mode_set(mode="OBJECT")
        try:
            yield
        finally:
            with self.here():
                bpy.ops.object.mode_set(mode="SCULPT")
            self.thing.modifiers[name].levels = levels

    def look(self, *views, **how):
        """look(path=None, *views, at=None, tall=None, alone=False, over=None, relief=None, inside=None, wide=1568)

        A picture of all these views, each with the reference from there and with how it was before the last change. Without any it goes close to what changed, from where it was worked on and from farther
        round, or shows the same views as last time if nothing ever has. Whatever against() named stands beside them. Without a path it's a new file each time.
        path: a new PNG, or one that such a look wrote. relief: once more in red and blue. One or two views where nothing changed have that anyway. over: how strongly the clay lies over its reference in one more, from 0 to 1.
        inside: True, or the names of hidden meshes, to see them through the clay. alone: nothing but the clay. wide: how many pixels the picture may have across."""
        if HELD.get(self.name) is not self or self.name not in bpy.data.objects or self.thing.mode not in ("SCULPT", "OBJECT"):
            self.ready()
        self.layer().update()  # code can have moved something just now
        with self.settled():
            return self.photograph(*views, **how)

    def photograph(self, path=None, *views, at=None, tall=None, alone=False, over=None, relief=None, inside=None, wide=WIDE):
        import picture
        from views import SIDES

        self.points, (seen, gone) = self.read(), self.references()
        if path is not None and (not isinstance(path, str) or path in seen):
            path, views = None, (path, *views)
        if len(views) > MOST:
            raise ValueError(f"{len(views)} views are too many for one picture. Take {MOST} at most")
        if over is not None and not 0 <= over <= 1:
            raise ValueError("over goes from 0, where nothing of the clay lies on its reference, to 1, where nothing of the reference shows")
        close, now, plain = [], self.state(), not (views or at is not None or tall)
        fresh, held = not alone and SEEN["last"].to(now), SEEN["last"].name
        if fresh:  # it's another shape than the last look had
            SEEN.update(was=SEEN["last"], moved=fresh)
        elif not alone and held != "before":
            fresh = {"said": f"nothing differs from {held} that anybody could see"}
        moved = None if alone else SEEN.get("moved")  # until something changes again, so that it can be seen from other sides and in other ways too
        views, framed = (list(views) or self.views, (at, tall)) if not plain else (self.views, getattr(self, "framed", (None, None)))
        at, tall = framed
        self.dress()
        path = _free(path or _new(), [eye.art for eye in seen.values()])
        hidden, larger = self.within()
        within = hidden if inside is True else [inside] if isinstance(inside, str) else list(inside or [])
        if inside and not within:
            raise ValueError(f"no hidden mesh lies inside {self.name}")
        if wrong := [name for name in within if getattr(bpy.data.objects.get(name), "type", None) != "MESH" or name == self.name]:
            raise ValueError(f"no other mesh is called {', '.join(wrong)}")
        asked = []
        for view in views:
            if isinstance(view, str) and view not in seen:
                raise ValueError(f"no reference is called {view}, only {', '.join(seen) or 'those that like() is told of, and there are none'}")
            own = self.own.get(view, {}) if isinstance(view, str) and at is None and tall is None else {}
            axes = _upright(seen[view].aim(self.reach(np.eye(3), tall is None and self.close_together())[0] if at is None else np.array(at, float))) if isinstance(view, str) else _facing(view)
            asked.append((view, view if isinstance(view, str) else "{:g}, {:g}".format(*view), axes, own.get("at", at), own.get("tall", tall)))
        self.views, self.framed = views, framed  # only now, since a name that's wrong would be asked for again otherwise
        if moved:
            near = self.across(moved["tall"])
            worked = self.worked if self.worked is not None else self.open([asked[0][2], *(_facing(way) for way in AROUND)], moved["spots"], near)
            close = [(None, f"where it changed, from {_named(worked)}", worked, moved["middle"], near)]
            if plain:  # nobody asked for anything else, so it's seen once more from where its height shows
                farther = self.beyond(worked, moved["spots"], near)
                close.append((None, f"the same place from farther round, {_named(farther)}", farther, moved["middle"], near))
                asked = []
            asked = close * bool(plain or fresh) + asked
        relief = not alone and (relief if relief is not None else not moved and len(asked) <= 2)
        best = None if alone else self.best()
        old = [kept for kept in (best, SEEN["was"] if moved else None) if kept and kept.other(now)]
        old = old[1:] if len(old) == 2 and not old[0].other(old[1]) else old
        tiles, ways = [], []
        for view, words, axes, spot, size in asked:
            ways.append(axes[2])
            middle, high, broad = self.turn(axes, spot, size)
            shot, like, said, off, bent, deep = self.shot(), None, None, 0, False, None if alone else self.deep()
            if not alone:
                like, off, said, bent = _nearest({view: seen[view]} if isinstance(view, str) else seen, axes, middle, high, broad) if seen else (None, 0, "no reference yet. like() takes one", False)
                if like and self.own.get(like[0], {"tall": 0})["tall"] is None and self.others():
                    said += ", as large as all meshes that show are together"
            olds = []
            for kept in old:
                with self.instead(kept, now):
                    olds.append(self.shot())
            through = self.through(within, shot) if within else None
            tiles.append(dict(deep=deep, off=off, bent=bent, view=view, words=words, shot=shot, olds=olds, through=through, axes=axes, eye=self.eye(), said=said, like=like, middle=middle, tall=high, where=None,
                              framed=False, all=spot is None and size is None, share=broad * shot.shape[0] / high / shot.shape[1], boxes=[]))
            if moved and high < 2 * near:  # so close that nobody could tell where on the whole thing this is
                tiles[-1]["where"] = self.whereabouts(axes, middle, high)
            elif moved and olds:
                tiles[-1]["framed"] = _framed(olds[-1], (moved["middle"] - middle) @ axes.T, moved["tall"], high)
        share = min(1, max(tile["share"] for tile in tiles))  # nothing stands to the sides of that, so it's left out
        tall, whole = tiles[0]["shot"].shape[:2]
        cut = max(1, round(whole * share))
        half = np.array([cut / tall, 1]) * 0.51
        away = {name: box for name, box in (fresh or {}).get("boxes", {}).items()
                if not any((np.abs((np.array([*itertools.product(*zip(*box))]) - tile["middle"]) @ tile["axes"][:2].T) < half * tile["tall"]).all() for tile in tiles)}
        outside = [ob.name for ob in self.others() if any(tile["all"] and (np.abs((_corners(ob) - tile["middle"]) @ tile["axes"][:2].T) > np.array([cut / tall, 1]) * tile["tall"] * 0.51).any() for tile in tiles)]
        lead = any(tile["like"] or tile["where"] is not None for tile in tiles)  # room in front of the clay for a reference, or for where that place lies
        for tile in tiles:  # why the clay isn't laid over its reference. None: it can be
            like = tile["like"]
            tile["why"] = "" if not like else ELSEWHERE if tile["off"] > SAME else FORMS if like[0] in self.apart else TOO_NEAR if over is None and tile["bent"] else None
        fit = any(tile["why"] is None for tile in tiles)
        forms, lens = (", ".join(dict.fromkeys(tile["like"][0] for tile in tiles if tile["why"] == why)) for why in (FORMS, TOO_NEAR))
        without = None  # why it doesn't lie over one, where somebody could wait for that
        if over and not fit:
            without = f"the clay isn't laid over {forms}, which like() was told is right for forms and not for places" if forms else f"the clay lies over no reference here, because none was taken from within {SAME} degrees of there"
        elif lens and not moved and len(tiles) <= 2:
            without = f"the clay isn't laid over {lens}, which was taken from so near that the two only agree in the middle. look.py --over sees the model through that very lens"
        over = (over if over is not None else 0 if moved or len(tiles) > 2 else THROUGH) * fit
        group = lead + len(old) + 1 + relief + bool(within) + (over > 0)
        room = HIGH * (1 if len(tiles) <= 2 else 2) * wide / WIDE
        # Either several views in one row, or one view on several rows with before and now still side by side, whichever makes them largest.
        layouts = [(group * many, math.ceil(len(tiles) / many), many) for many in range(1, len(tiles) + 1)] + [(many, len(tiles) * math.ceil(group / many), 0) for many in range(2, group) if lead // many == (lead + len(old)) // many]
        across, down, abreast = max(layouts, key=lambda one: min(wide / one[0] / cut, room / one[1] / tall))
        size = min(cut, (wide + 4) / across - 4, room / down * cut / tall)
        wide, high = max(1, int(size)), max(1, round(tall * size / cut))
        self.unseen = [side for side in (SIDES if self.unseen is None else self.unseen) if all(SIDES[side] @ way < math.cos(math.radians(ROUND)) for way in ways)]
        said = {} if alone else self.says(seen, tiles, hidden if not within else [], outside, fresh, away, without)
        broad = across * (wide + 4) - 4
        line = max(LINE, broad // 60)
        top = picture.banner("\n".join(said.values()), broad) if said else np.zeros((0, broad, 4), np.float32)
        sheet = np.zeros((len(top) + down * (high + line + 4) - 4, broad, 4), np.float32)
        sheet[..., 3] = 1
        sheet[: len(top)] = top
        left = (whole - cut) // 2
        for i, tile in enumerate(tiles):
            tile["share"], like = cut / whole, tile["like"]
            shown = lambda one: _small(one[:, left:][:, :cut], wide, high)  # noqa: E731
            clay = shown(tile["shot"])
            cells = []
            if lead:
                art = first = _shown(like[1], tile["axes"], tile["middle"], tile["tall"], wide, high) if like else None
                words = f"reference: {like[0]}{', %.0f degrees from there' % tile['off'] if tile['off'] >= 1 else ''}" if like else "no reference from here"
                if tile["where"] is not None and like:
                    words, first = f"{words}. In its corner: where this lies", _cornered(art.copy(), tile["where"])
                elif tile["where"] is not None:
                    words, first = "no reference from here, so this is where it lies" if seen else "where it lies", _within(tile["where"], wide, high)
                cells.append((words, first, False))
            olds = [shown(one) for one in tile["olds"]]
            cells += [(kept.name + ". What changed is in the frame" * (tile["framed"] and one is olds[-1]), one, False) for kept, one in zip(old, olds)]
            cells.append((f"now, {tile['words']}" if old else tile["words"], clay, True))
            if relief:
                cells.append(("red stands out, blue lies back", _relief(tile["deep"], left, cut, tile["tall"], wide, high), True))
            if within:
                cells.append(("what's inside", shown(tile["through"]), True))
            if over:
                if (why := tile["why"]) is None:
                    cells.append(("the clay over the reference, its lines in blue" + ". Only the middle can agree" * tile["bent"], _through(art, clay, over, tile["deep"], left, cut, tile["tall"]), True))
                else:
                    cells.append(("not over each other, " * bool(why) + why, None, True))
            for k, (words, one, ours) in enumerate(cells):
                row, column = (i // abreast, i % abreast * group + k) if abreast else (i * math.ceil(group / across) + k // across, k % across)
                y, x = len(top) + row * (high + line + 4), column * (wide + 4)
                sheet[y:, x:][:line, :wide] = picture.caption(words, wide, line)
                if one is not None:
                    sheet[y + line :, x:][:high, :wide] = one
                    if ours:
                        tile["boxes"].append((x, y + line, wide, high))
                    elif like and one is first:
                        tile["reference"] = x, y + line, wide, high
                    elif any(one is old_ for old_ in olds):
                        tile["before"] = x, y + line, wide, high
        _write(sheet, path)
        for tile in tiles:
            for name in ("deep", "shot", "olds", "through", "where"):
                del tile[name]
        self.tiles, self.worked = tiles, None if fresh else self.worked
        if not alone:
            SEEN["last"] = now
        told = {"picture": path, "size": [sheet.shape[1], sheet.shape[0]], "views": [tile["words"] if not tile["view"] else tile["view"] if isinstance(tile["view"], str) else list(tile["view"]) for tile in tiles],
                "points": len(self.points) if self.points is not None else None}
        if within:
            told["inside"] = {name: colour for name, colour in zip(within, itertools.cycle(INSIDE))}
            if inside is True and larger:
                told["not shown"] = f"{', '.join(larger[:6])}, hidden as well and much larger than {self.name}. inside=[\"NAME\"] shows them"
        print("picture: " + path)  # most live connections hand on what's printed, also when whoever called picks only some of the answer
        for words in said.values():
            print(words)
        return told if alone else dict(told, beside=[tile["said"] for tile in tiles] + gone, **self.card(), **said)

    # How it was before

    def state(self):
        """Everything that shows as it is now, to be shown again later."""
        graph, parts = self.graph(), {}
        for ob in (self.thing, *self.others()):
            if ob.name == self.name and self.points is not None and not any(change.show_viewport for change in ob.modifiers):
                parts[ob.name] = Kept(self.points, *self.faces(), _flat(ob.data))
            else:
                parts[ob.name] = _kept(ob.evaluated_get(graph))
        return Version("before", {name: kept for name, kept in parts.items() if kept.shows()})

    def against(self, what="start", name=None):
        """Which version stands beside what's there in every look from now on: a .blend, with the mesh in it if that isn't called the same, another mesh in this file, "start" for how everything was
        when something was first taken up here, or None for no other. The next look() shows where the two differ. Unless somebody says, it's the one that the card calls the best so far."""
        self.other = self.fetch(what, name) if what not in ("start", None) else None
        self.named_best = what
        SEEN["last"] = self.best() or SEEN["last"]  # so that the next look goes to where the two differ

    def fetch(self, what, name=None):
        """The version that a file holds, of the clay and of whatever else shows here and is called the same there, or another mesh here."""
        if what in bpy.data.objects:
            return Version(what, {self.name: _kept(bpy.data.objects[what].evaluated_get(self.graph()))}, all=False)
        path = os.path.abspath(bpy.path.abspath(what))
        if not os.path.isfile(path) or not path.endswith(".blend"):
            raise ValueError(f"{what} is neither a mesh in this file nor a .blend that's there")
        name, called = name or self.name, os.path.basename(path)
        taken = [bpy.data.filepath, *(bpy.path.abspath(library.filepath) for library in bpy.data.libraries)]
        with tempfile.TemporaryDirectory() as folder:
            if any(os.path.isfile(other) and os.path.samefile(path, other) for other in taken):  # Blender takes nothing out of the file that's open, and what the scene links from another has to stay
                path = shutil.copy(path, os.path.join(folder, called))
            return Version(called, self.taken_out(path, name))

    def taken_out(self, path, name):
        """How the mesh of this name was in another file, as the clay, and whatever else shows here and is called the same there."""
        import measure

        known = set(bpy.data.libraries)
        with bpy.data.libraries.load(path, link=True) as (there, here):
            if name not in there.objects:
                raise ValueError(f"no {name} in {os.path.basename(path)}, only {', '.join(there.objects)[:300]}. against(PATH, NAME) takes another")
            here.objects = [name, *(ob.name for ob in self.others() if ob.name in there.objects and ob.name != name)]
            here.scenes = there.scenes  # for what a length means there
        obs, own = here.objects, measure.unit(self.window()[0].scene)
        units = {measure.unit(scene) for scene in here.scenes if name in scene.objects} or {own}
        top, layer = self.window()[0].scene.collection, self.window()[0].view_layer
        try:
            if obs[0].type != "MESH":
                raise ValueError(f"{name} in {os.path.basename(path)} isn't a mesh")
            if len(units) > 1 and own not in units:
                raise ValueError(f"{name} stands in several scenes of {os.path.basename(path)}, which count in different units, so it can't be told how large it was. Compare with a copy that has only one of them")
            for ob in obs:
                top.objects.link(ob)
            layer.update()  # only then do they stand where their parents put them
            graph = self.graph()
            parts = {self.name if ob == obs[0] else ob.name: _kept(ob.evaluated_get(graph)) for ob in obs if ob.type in measure.SOLID}
            for kept in parts.values() if own not in units else ():
                kept.points *= np.float32(next(iter(units)) / own)
            for ob in obs:
                top.objects.unlink(ob)
        finally:
            for library in set(bpy.data.libraries) - known:
                bpy.data.libraries.remove(library)
        return {name: kept for name, kept in parts.items() if kept.shows()}

    def best(self):
        """The version to hold the clay against: what against() named, or else what its card calls the best so far."""
        import card

        if self.named_best == "start":
            return dataclasses.replace(SEEN["start"], name="the start")
        if self.named_best != "card":
            return self.other
        file = card.best(bpy.data.filepath, self.named) if self.named or bpy.data.filepath else None
        if file and self.carded != (key := (file, os.path.getmtime(file))):
            self.carded = key
            try:
                self.other = dataclasses.replace(self.fetch(file), name="best so far: " + os.path.basename(file))
            except (ValueError, OSError, RuntimeError):  # it can hold something else, and nobody asked for it here
                self.other = None
        return self.other if file else None

    @contextlib.contextmanager
    def instead(self, kept, now):
        """Shows everything that's different now the way it was in an earlier version."""
        window = self.window()[0]
        top, layer = window.scene.collection, window.view_layer
        picked = [ob.name for ob in layer.objects if ob.select_get(view_layer=layer)]
        names, meshes = kept.other(now), []
        try:
            for name in names:
                if name in now.parts:
                    layer.objects[name].hide_set(True, view_layer=layer)
                if name in kept.parts:
                    meshes.append(kept.parts[name].mesh())
                    top.objects.link(bpy.data.objects.new("before", meshes[-1]))
            yield
        finally:
            for mesh in meshes:
                bpy.data.meshes.remove(mesh)  # and what shows it goes with it
            layer.update()  # or it still has a place for that, with nothing in it
            for name in names:
                if name in now.parts:
                    layer.objects[name].hide_set(False, view_layer=layer)
                    layer.objects[name].select_set(name in picked, view_layer=layer)

    def whereabouts(self, axes, spot, size):
        """Everything with a frame around a place, or None where that place is most of it."""
        if size > 0.7 * self.reach(axes, whole=True)[1][:2].max():
            return None
        whole = np.concatenate([*(_corners(ob) for ob in (self.thing, *self.others())), [spot + size / 2 * way * sign for way in axes for sign in (1, -1)]]) @ axes.T
        region = self.window()[2]
        (across, up, _), middle = np.ptp(whole, axis=0) * 1.1, (whole.min(0) + whole.max(0)) / 2 @ axes
        middle, high, _ = self.turn(axes, middle, max(up, across * region.height / region.width))
        shot = self.shot()
        _framed(shot, (spot - middle) @ axes.T, size, high)
        (tall, wide), dots = shot.shape[:2], shot.shape[0] / high
        top, left = max(0, int((tall - up * dots) / 2)), max(0, int((wide - across * dots) / 2))
        return shot[top : tall - top, left : wide - left]

    def open(self, ways, spots, tall):
        """The first of these ways to look at some places from where nearly as many of them show as from any."""
        window = self.window()[0]
        graph = window.view_layer.depsgraph
        clear = [sum(not window.scene.ray_cast(graph, Vector(spot + way[2] * tall / 50), Vector(way[2]))[0] for spot in spots) for way in ways]
        return next(way for way, many in zip(ways, clear) if many >= 0.7 * max(clear))

    def beyond(self, axes, spots, tall):
        """Another way to look at a place, from far enough round to tell how high it stands."""
        round_, up = math.degrees(math.atan2(axes[2][0], -axes[2][1])), math.degrees(math.asin(np.clip(axes[2][2], -1, 1)))
        ways = [_facing((round_ + turn, up)) for turn in (60, -60)] + [_facing((round_, up + rise)) for rise in (55, -55) if abs(up + rise) <= 90]
        return self.open([way for way in ways if way[2] @ axes[2] < math.cos(math.radians(45))], spots, tall)  # from high up, going round changes little

    def says(self, seen, tiles, hidden, outside, moved, away, without):
        """What's new in this look and could change what its maker does, and nothing where nothing is. What would always read the same comes with the first look and then with every eighth."""
        self.looks += 1
        first, said = self.looks % 8 == 1, {}
        if moved:
            said["changed"] = moved["said"]
        if away:
            name, (low, high) = next(iter(away.items()))
            size = self.across(max(float(np.linalg.norm(high - low)) * 1.6, moved["tall"]))
            place = ", ".join(f"{round(float(v), 2 - math.floor(math.log10(size))) + 0:g}" for v in (low + high) / 2)
            said["not in this picture"] = f"{', '.join([*away][:6])}{f' and {len(away) - 6} more' * (len(away) > 6)}, changed as well. To see {name}: clay.look(at=({place}), tall={size:.3g})"
        said["not laid over"] = without
        said["next"] = self.next(seen, tiles, first)
        if hidden and (first or hidden != self.hidden):
            view = json.dumps(self.views[0]).replace("[", "(").replace("]", ")")
            said["hidden inside it"] = f"{', '.join(hidden[:6])}{' and more' * (len(hidden) > 6)} lies hidden inside the clay. To see where: clay.look({view}, inside=True)"
        if outside and (first or outside != self.outside):
            said["not all shown"] = f"these views of {self.name} don't hold all of {', '.join(outside[:6])}{' and more' * (len(outside) > 6)}. at=(x, y, z) with tall=, how much from top to bottom, holds more"
        self.hidden, self.outside = hidden, outside
        return {name: words for name, words in said.items() if words}

    def next(self, seen, tiles, first):
        """What this look leaves open, with the call that would show it. It's there to be weighed."""
        from views import SIDES

        if not seen:
            return 'there\'s nothing here to compare it with but your memory. clay.like("PICTURE", (0, 0)) adds what it should look like, with the side that shows'
        if self.unseen and self.steps and any(tile["view"] for tile in tiles):  # not when it only shows what changed
            views = ", ".join(_named([None, None, SIDES[side]]) for side in self.unseen[:4])
            return f"nobody has looked from these sides since the last stroke: clay.look({views})"
        if not any(tile["like"] for tile in tiles):
            if others := [json.dumps(name) for name in seen if name not in self.views][:2]:
                return f"no reference was taken from about here. These are where some were: clay.look({', '.join(others)})"
            return 'no reference shows this place. clay.like("PICTURE", (0, 0), at=(x, y, z), tall=.05) adds one, with the side it shows, what lies in its middle and how much it shows from top to bottom'
        return None

    def card(self):
        """What the card beside the open file says of the piece, in full at first, with every eighth look and when somebody has written on it, and otherwise only which question is open."""
        import card

        lines = card.told(bpy.data.filepath, self.named) if self.named or bpy.data.filepath else []
        if not lines:
            return {}
        lines, self.said = (lines[:1] if lines == self.said and self.looks % 8 != 1 else lines), lines
        return {"card": lines}

    def eye(self):
        eye = self.window()[3].region_3d
        return eye.view_rotation.copy(), eye.view_location.copy(), eye.view_distance

    def drawn(self, lens, coloured, **how):
        """The 3D view through a lens, as rows from the top down of colours or of depths from 0 to 1. It's drawn apart from the window, so it doesn't matter what lies over that or whether anybody can see it."""
        window, _, region, space = self.window()
        wide, high = region.width, region.height
        window.view_layer.update()
        with self.here():
            screen = gpu.types.GPUOffScreen(wide, high, format="RGBA8" if coloured else "RGBA32F")
            try:
                screen.draw_view3d(window.scene, window.view_layer, space, region, space.region_3d.view_matrix, lens, do_color_management=coloured, **how)
                with screen.bind():
                    frame = gpu.state.active_framebuffer_get()
                    rows = frame.read_color(0, 0, wide, high, 4, 0, "FLOAT") if coloured else frame.read_depth(0, 0, wide, high)
            finally:
                screen.free()
        rows.dimensions = wide * high * (4 if coloured else 1)
        rows = np.array(rows, np.float32)
        return (rows.reshape(high, wide, 4) if coloured else rows.reshape(high, wide))[::-1]

    def shot(self, **how):
        """The 3D view in colour, just what a brush would work in."""
        return self.drawn(self.window()[3].region_3d.window_matrix, True, **how)

    def deep(self):
        """How far away everything in the view is, and infinitely far where there's nothing."""
        eye = self.window()[3].region_3d
        seen, lens = eye.view_matrix.copy(), eye.window_matrix.copy()
        away = [-(seen @ ob.matrix_world @ Vector(corner)).z for ob in (self.thing, *self.others()) for corner in ob.bound_box]
        if self.points is not None:  # its box can still be the one from before the last strokes
            away += [float(v) for v in _ends(-(self.points @ np.array(seen)[2, :3]) - seen[2][3])]
        spare = 0.01 * (max(away) - min(away)) + 1e-6
        near, far = min(away) - spare, max(away) + spare
        lens[2][2], lens[2][3] = -2 / (far - near), -(far + near) / (far - near)  # as closely round them as can be, for the finest steps
        rows = self.drawn(lens, False).astype(np.float64)
        return np.where(rows < 1, near + rows * (far - near), np.inf)

    def within(self):
        """The hidden meshes whose middle lies in the box round the clay, and apart from them those that are much larger than it."""
        low, high = _ends(self.outer())
        layer = self.layer()
        found, larger, tools = [], [], {bone.custom_shape for ob in bpy.data.objects if ob.type == "ARMATURE" for bone in ob.pose.bones}  # what bones are drawn as isn't part of the thing
        for ob in self.window()[0].scene.objects:
            if ob.type == "MESH" and ob.name != self.name and ob not in tools and not ob.visible_get(view_layer=layer) and len(ob.data.polygons):
                a, b = _ends(_corners(ob))
                if ((a + b) / 2 > low).all() and ((a + b) / 2 < high).all():
                    (found if np.linalg.norm(b - a) <= np.linalg.norm(high - low) * 1.5 else larger).append(ob.name)
        return found, larger

    def through(self, names, clay):
        """The same view with these alone, in colours of their own, and the clay over them, see-through."""
        look = self.window()[3].shading
        those = [bpy.data.objects[name] for name in names]
        layer, top = self.window()[0].view_layer, self.window()[0].scene.collection
        kept = [(ob, tuple(ob.color), ob.name in layer.objects and ob.hide_get(view_layer=layer), ob.hide_viewport) for ob in (self.thing, *self.others(), *those)]
        lent = []
        try:
            for ob, *_ in kept:
                ob.color = 0, 0, 0, 0  # hiding what's being sculpted would end that
            for ob, colour in zip(those, itertools.cycle(INSIDE.values())):
                ob.color, ob.hide_viewport = colour, False
                if ob.name in layer.objects:
                    ob.hide_set(False, view_layer=layer)
                if not ob.visible_get(view_layer=layer):  # the collection it's in is hidden, so it's shown in the topmost one meanwhile
                    top.objects.link(ob)
                    lent.append(ob)
                    layer.update()
                    ob.hide_set(False, view_layer=layer)
            look.color_type = "OBJECT"
            bare = self.shot(draw_background=False)
            return clay * (1 - 0.7 * bare[..., 3:]) + 0.7 * bare
        finally:
            for ob in lent:
                top.objects.unlink(ob)
            layer.update()
            for ob, colour, hidden, off in kept:
                ob.color = colour
                if ob.name in layer.objects:
                    ob.hide_set(hidden, view_layer=layer)
                ob.hide_viewport = off
            look.color_type = "SINGLE"

    def light(self, round_=None):
        """A lamp so many degrees round from the thing's front that stands still while the view turns. Without a number the light comes along with the view."""
        look = self.window()[3].shading
        look.light = "STUDIO"
        with contextlib.suppress(TypeError):  # this one comes straight from the front, where it isn't turned
            look.studio_light = "basic.sl" if round_ is not None else "Default"
        look.use_world_space_lighting = round_ is not None
        if round_ is not None:
            look.studiolight_rotate_z = (math.pi - math.radians(round_)) % (2 * math.pi) - math.pi  # Blender turns it the other way round

    # Working

    def strokes(self, those):
        """One after the other, each as (brush, places, width) with a strength and a dict of settings after it if need be. A line for each."""
        said = []
        for i, (brush, places, wide, *more) in enumerate(those):
            strength, settings = next((v for v in more if not isinstance(v, dict)), None), next((v for v in more if isinstance(v, dict)), {})
            try:
                did = self.stroked(brush, places, wide, strength, **settings)
                said.append(f"{i} {brush}: moved {did['moved']}{f' at {tuple(landed)}' if (landed := did['landed']) else ''}{', ' * ('note' in did)}{did.get('note', '')}")
            except (ValueError, RuntimeError, AttributeError, TypeError) as error:
                said.append(f"{i} {brush}: {error}")
        self.marked()
        return said

    def began(self):
        """A place of our own in Blender's row. Once even that has been forgotten, any step's address could be somebody else's."""
        self.begin = "begin " + os.urandom(12).hex()
        self.undoing = False
        bpy.ops.ed.undo_push(message=self.begin)
        row = _row(self.begin)
        self.marks = [(self.bare(), row[-1], None)] if row else []
        self.besides = self.other_work()

    @contextlib.contextmanager
    def editing(self):
        """Know which step this stroke added, even if it didn't move a single point."""
        before = _row(self.begin)
        if not before or before != [step for _, step, _ in self.marks] or not np.array_equal(self.bare(), self.marks[-1][0]) or self.besides != self.other_work():
            self.began()  # code can change the clay without leaving a step. Taking this stroke back must put that clay back too
            before = _row(self.begin)
        yield
        after = _row(self.begin)
        if after and after == before:
            raise RuntimeError("Blender left no separate step for this stroke. Look at the clay before you go on")
        kept = len(after) - 1  # Blender can forget the oldest steps as it adds one
        if kept < 1 or after[:-1] != before[-kept:] or after[-1] in before:
            self.marks.clear()
        else:
            self.marks = self.marks[-kept:] + [(self.bare(), after[-1], None)]
            self.besides = self.other_work()

    def marked(self, back=False):
        """The finer points take seconds to read, so of several strokes at once only the last gets them."""
        if self.marks and self.multires() and (back or self.marks[-1][2] is None):
            bare, step, was = self.marks[-1]
            now = self.mark()
            if was is not None and not _alike(now, was):  # going back over the very first strokes can round the points a little
                return False
            self.marks[-1] = bare, step, now
        if back:
            self.besides = self.other_work()
        return True

    def stroke(self, brush, places, wide, strength=None, invert=False, press=1, **settings):
        """One stroke through places in the last picture."""
        did = self.stroked(brush, places, wide, strength, invert, press, **settings)
        self.marked()
        return did

    def stroked(self, brush, places, wide, strength=None, invert=False, press=1, **settings):
        self.ready()
        self.layer().update()
        self.points = self.read()  # somebody can have gone back by hand or moved the points directly
        tile, places = self.found(places)
        _, _, region, space = self.window()
        eye = space.region_3d
        if self.eye() != tile["eye"]:
            eye.view_perspective = "ORTHO"
            eye.view_rotation, eye.view_location, eye.view_distance = tile["eye"]
            eye.update()
        axes = np.array(eye.view_rotation.to_matrix()).T  # right, up and toward the eye
        dots = (self.pixel(eye.view_location + Vector(axes[1]) * wide) - self.pixel(eye.view_location)).length  # how many the brush is across
        ends = [np.array(view3d_utils.region_2d_to_origin_3d(region, eye, place)) for place in places]
        landed, inward = self.under(ends[0], axes, wide)
        if landed is None:
            raise ValueError(f"there's nothing of {self.name} under the first place, so nothing was done")
        places = [(x + inward[0] / wide * dots, y + inward[1] / wide * dots) for x, y in places]
        self.clear_of(landed, axes)
        if self.brush != brush or not self.holds(brush):
            self.take(brush)
        tool = self.tools().sculpt.brush
        shared = self.shared()
        size = max(1, round(dots if bpy.app.version >= (5, 0) else dots / 2))  # it used to be from the middle to the edge
        strength = self.strength if strength is None else strength
        kept = {name: _plain(getattr(tool, name)) for name in ("size", "strength", "use_locked_size", *settings)}
        before, sides = self.points, self.faces() if self.finer() else None
        try:
            for name, value in (("size", size), ("strength", strength), ("use_locked_size", "VIEW"), *settings.items()):
                setattr(tool, name, value)
            if unfit := self.unfit(tool):  # only now, since a setting can make another kind of brush of it
                raise ValueError(f"{unfit}, so nothing was done")
            shared.size, shared.strength = size, strength
            shared.use_unified_size = shared.use_unified_strength = True
            for axis in "xyz":
                setattr(self.thing.data, f"use_mirror_{axis}", axis.upper() in self.mirror.upper())
            path = _along(places, max(dots * tool.spacing / 100, 1), np.array(press) * _eased(tool))
            held = _holds(tool)
            start = self.struck(ends[0] + inward[0] * axes[0] + inward[1] * axes[1], axes) if held else None
            taken = self.thing.matrix_world.inverted() @ Vector(landed if start is None else start)
            stroke = [dict(name="", is_start=i == 0, location=taken, mouse=(x, y), mouse_event=(x, y), pressure=hard, size=size, x_tilt=0, y_tilt=0, time=i * 0.02) for i, (x, y, hard) in enumerate(path)]
            with self.here(), self.editing():
                bpy.ops.sculpt.brush_stroke("EXEC_DEFAULT", True, stroke=stroke, mode="INVERT" if invert else "NORMAL", override_location=not held)  # True: as from the interface, so that it can be taken back
            self.unseen, self.worked = None, axes
        finally:
            for name, value in kept.items():
                setattr(tool, name, value)
        self.points = self.read()
        self.redraw()
        said = self.moved(before, sides, ends, axes, wide, landed)
        drawn, hard = float(np.linalg.norm(ends[-1] - ends[0])), min(1, strength)
        if held and said["moved"] is not None and said["moved"] < drawn * hard / 2:
            said["note"] = "; ".join([f"drew {_length(drawn)}, {_length(said['moved'])} arrived" + self.masked(before, landed, wide), *filter(None, [said.get("note")])])
        return dict(brush=brush, landed=_short(landed) if landed is not ends[0] else None, **said)

    def unfit(self, tool):
        """Why Blender would end over a stroke with this brush on this clay, or couldn't take it back, or None. By hand it says no or gets ready for it first, and from code it does neither."""
        kind, many = _kind(tool), self.multires()
        if kind == "DRAW_FACE_SETS" and self.finer():
            return f"while fine() is on, Blender can't take back what {tool.name} does"
        if kind in ("PAINT", "SMEAR", "BLUR") and (many or self.finer()):
            return f"{tool.name} changes colours, and Blender can't do that {'with Multires' if many else 'while fine() is on'}"
        if kind == "MASK" and many:
            return "with Multires a mask that's painted from code ends Blender"
        if kind in ("DISPLACEMENT_ERASER", "DISPLACEMENT_SMEAR") and not many:
            return f"{tool.name} only works with Multires"
        return None

    def masked(self, before, landed, wide):
        """Says so where a mask holds the clay back."""
        mask = self.thing.data.attributes.get(".sculpt_mask")
        if mask is None or before is None or len(mask.data) != len(before):
            return ""
        near = np.linalg.norm(before - landed, axis=1) < wide / 2
        return ". A mask covers that place" if near.any() and np.array([mask.data[i].value for i in np.flatnonzero(near)]).mean() > 0.5 else ""

    def found(self, places):
        """The view of the last picture in whose clay these places lie, and where they are in the 3D view, from its bottom left."""
        if not self.tiles:
            raise ValueError("take a picture with look() first, since places are pixels in it")
        for tile, (left, top, wide, high) in ((tile, box) for tile in self.tiles for box in tile["boxes"]):
            if all(left <= x < left + wide and top <= y < top + high for x, y in places):
                region = self.window()[2]
                grown = region.width * tile["share"] / wide
                return tile, [(region.width / 2 + ((x - left) + 0.5 - wide / 2) * grown, region.height / 2 - ((y - top) + 0.5 - high / 2) * grown) for x, y in places]
        raise ValueError("a stroke has to begin and end in one view of the clay, and these places don't. A reference lies left of its clay")

    def under(self, start, axes, wide):
        """The foremost point near a line of sight, and how far right and up a stroke has to begin to be sure to hit the clay, where that's the very edge of it."""
        if self.points is None:
            return self.struck(start, axes), (0, 0)
        flat = (self.points - start) @ axes.T
        off = np.hypot(flat[:, 0], flat[:, 1])
        near = np.flatnonzero(off <= wide * 0.15)
        place = self.struck(start, axes)  # Blender may still have that from before the last strokes, so it only counts where the points don't say it better
        if place is not None and (not len(near) or (place - start) @ axes[2] > flat[near, 2].max() + wide / 4):  # in the middle of a large face
            return place, (0, 0)
        if not len(near) and (nearest := float(off.min(initial=math.inf))) < wide / 2:
            near = np.flatnonzero(off <= nearest + wide * 0.15)
        if not len(near):
            return None, (0, 0)
        round_ = np.sort(np.arctan2(flat[near, 1], flat[near, 0]))
        edge = np.diff(np.append(round_, round_[0] + 2 * math.pi)).max() > 2.8  # nearly half of what's around it is empty
        return self.points[near[flat[near, 2].argmax()]], flat[near, :2].mean(0) if edge else (0, 0)

    def struck(self, start, axes):
        """Where a line of sight meets the surface, or None."""
        thing = self.thing.evaluated_get(self.graph())
        far = 2 * max(self.thing.dimensions) + (Vector(start) - self.thing.matrix_world.translation).length
        into = thing.matrix_world.inverted()
        hit, place, _, _ = thing.ray_cast(into @ (Vector(start) + Vector(axes[2]) * far), (into.to_3x3() @ -Vector(axes[2])).normalized())
        return np.array(thing.matrix_world @ place) if hit else None

    def clear_of(self, landed, axes):
        """Stops where something else lies in front, since the picture shows that and the brush would go through it."""
        window = self.window()[0]
        start, toward, graph = Vector(landed), Vector(axes[2]), window.view_layer.depsgraph
        for _ in range(100):  # layers of its own can lie there too
            hit, place, _, _, ob, _ = window.scene.ray_cast(graph, start, toward)
            if not hit:
                return
            if ob.name != self.name:
                raise ValueError(f"{ob.name} lies in front of {self.name} there, so nothing was done. Hide it or look from another side")
            start = place + toward * max(1e-6, 1e-6 * place.length)

    def holds(self, brush):
        """Whether that's the brush in hand, and not somebody's own by the same name."""
        held = self.asset()
        return held is not None and held[0] == "ESSENTIALS" and held[2].replace("\\", "/") == f"{FILE}/Brush/{brush}"

    def take(self, brush):
        try:
            with self.here(), contextlib.redirect_stdout(io.StringIO()):
                bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=f"{FILE}/Brush/{brush}")
        except RuntimeError as error:
            if brush in brushes():
                raise RuntimeError(f"Blender can't take up {brush}, so nothing was done: {' '.join(str(error).split())}") from None
            near = difflib.get_close_matches(brush, brushes(), 4, 0.4)
            raise ValueError(f"no brush is called {brush}{', but ' * bool(near)}{', '.join(near)}. hands.brushes() has all of them") from None
        if not self.holds(brush):  # Blender only gives a warning then and leaves whichever brush was in hand
            raise RuntimeError(f"Blender is still reading its brushes, as after every file it opens, and only gets on with that while no code runs. So {brush} isn't there yet and nothing was done. Make this stroke again in your next call")
        self.brush, self.strength = brush, self.tools().sculpt.brush.strength

    def moved(self, before, sides, ends, axes, wide, landed):
        """How far the clay lies from where it was, and whether that reaches anything behind."""
        after = self.points
        if before is None or after is None:
            return dict(moved=None, note="how far can't be told with Multires or shape keys, so look")
        if sides is None and len(before) == len(after):
            far, at = np.linalg.norm(after - before, axis=1), before
        else:  # the points are others now, so it's the way from the new surface to the old one, everywhere below the stroke
            flat, old = after @ axes.T, before @ axes.T
            reach = np.array(ends) @ axes.T
            low, high = reach[:, :2].min(0) - wide, reach[:, :2].max(0) + wide
            inside = ((flat[:, :2] > low) & (flat[:, :2] < high)).all(1)
            corners, begin = sides
            first = old[corners[begin], :2]
            some = np.flatnonzero(((first > low - wide / 2) & (first < high + wide / 2)).all(1))
            end = np.concatenate([begin[1:], np.array([len(corners)], begin.dtype)])
            polygons = [corners[begin[i] : end[i]] for i in some]
            if not polygons:
                return dict(moved=0.0)
            used, where = np.unique(np.concatenate(polygons), return_inverse=True)
            cuts = np.cumsum([0] + [len(p) for p in polygons])
            tree = BVHTree.FromPolygons(before[used].tolist(), [where[a:b].tolist() for a, b in zip(cuts, cuts[1:])])
            at = after[inside]
            far = np.array([tree.find_nearest(place)[3] or 0 for place in at.tolist()])
        if not len(far) or (most := float(far.max())) < wide * 1e-4:
            return dict(moved=0.0)
        spots = at[far > most * 0.05]
        deep = float((landed @ axes[2]) - (spots @ axes[2]).min())
        across = float(np.linalg.norm(at[far.argmax()] - landed))
        said = dict(moved=float(f"{most:.3g}"))
        if self.mirror == "" and deep > max(wide, across) * 1.2:
            said["note"] = f"it also moved something that lies {deep:.2g} behind that, so look at the far side"
        return said

    def undo(self, times=1):
        self.ready()
        if not self.marks:
            raise RuntimeError("Blender's undo history can no longer be matched to these strokes. So nothing was done. Check that history before going back by hand")
        if not 1 <= times <= self.steps:
            raise ValueError(f"{self.steps} can be taken back, counting strokes and every time fine() went on or off. Check Blender's undo history before going farther")
        marks = list(self.marks)
        row = [step for _, step, _ in marks]
        stays = "So nothing was done. bpy.ops.ed.undo() goes back by one step, whoever made it"
        bare, _, finer = marks[-1]
        self.layer().update()
        if not np.array_equal(self.bare(), bare) or self.besides != self.other_work() or finer is not None and not np.array_equal(self.mark(), finer):
            raise RuntimeError(f"something else has changed {self.name} since the last stroke. So nothing was done. Save those changes before going back by hand, or make a new stroke to go on from here")
        # Check the whole way back before starting. Even a stroke that changed nothing has to have its own step.
        if _back not in bpy.app.handlers.undo_post or _row(self.begin) != row:
            raise RuntimeError(f"something else was done in this Blender since that stroke, or Blender forgot a step. {stays}")
        took, back, self.undoing = 0, False, True
        try:
            for _ in range(times):
                with self.here():
                    if bpy.ops.ed.undo() != {"FINISHED"}:
                        break
                if _row(self.begin) != row[:-took - 1]:  # FINISHED alone doesn't say whether Blender went back
                    break
                took += 1
            else:
                self.marks = marks[:-times]
                back = np.array_equal(self.bare(), self.marks[-1][0]) and self.marked(back=True)
        finally:
            self.undoing = False
            if not back:
                with self.here():
                    while took and _row(self.begin) == row[:-took]:
                        if bpy.ops.ed.redo() != {"FINISHED"}:
                            break
                        took -= 1
                self.marks = marks if _row(self.begin) == row else []
        if self.thing.mode != "SCULPT":
            with self.here():
                bpy.ops.object.mode_set(mode="SCULPT")
        self.brush, self.points = None, self.read()
        self.redraw()
        if not back:
            where = "Blender is back at the step it started from" if self.marks else "Blender couldn't be put back at the step it started from"
            raise RuntimeError(f"Blender didn't go back to the expected clay. {where}. Look at the scene and check Blender's undo history before going on")

    def fine(self, edge):
        """Dynamic topology: from now on clay under a brush is cut to edges of this length. None ends it."""
        self.ready()
        if edge is not None and any(change.type == "MULTIRES" for change in self.thing.modifiers):  # whose finer levels need the faces they were made on
            raise ValueError(f"{self.name} has Multires, and Blender can't cut clay finer under the brush with that, so nothing was done. One more level of it makes all of the clay finer")
        if self.finer() != (edge is not None):
            with self.here(), self.editing():
                bpy.ops.sculpt.dynamic_topology_toggle("EXEC_DEFAULT", True)
            self.marked()
        if edge is not None:
            sculpt = self.tools().sculpt
            sculpt.detail_type_method, sculpt.detail_refine_method = "CONSTANT", "SUBDIVIDE"
            sculpt.constant_detail_resolution = 1 / edge
        self.points = self.read()

    def done(self):
        for space in [space for screen in bpy.data.screens for area in screen.areas for space in area.spaces if space.as_pointer() in self.dressed]:  # only what's still there
            for where, name, value in self.dressed[space.as_pointer()]:
                setattr(getattr(space, where) if where else space, name, value)
        HELD.pop(self.name, None)
        lost, there = [], self.name in bpy.data.objects
        if self.kept:
            mirrors, shared, cuts, brush = self.kept
            if brush and brush != self.asset():
                with contextlib.suppress(RuntimeError, TypeError), self.here():
                    bpy.ops.brush.asset_activate(asset_library_type=brush[0], asset_library_identifier=brush[1], relative_asset_identifier=brush[2])
                if brush != self.asset():
                    lost.append(f"the brush {brush[2].rpartition('/')[2]}")
            for on, those in (self.shared(), shared), (self.tools().sculpt, cuts), (self.thing.data if there else None, mirrors if there else ()):
                for name, value in those:
                    setattr(on, name, value)
        if there and self.thing.mode == "SCULPT":
            with bpy.context.temp_override(window=self.window()[0], active_object=self.thing, object=self.thing):
                bpy.ops.object.mode_set(mode="OBJECT")
        layer = self.layer()
        for ob in layer.objects:
            ob.select_set(ob.name in self.chosen[0], view_layer=layer)
        layer.objects.active = active = layer.objects.get(self.chosen[1] or "")
        if self.name in layer.objects:
            layer.objects[self.name].hide_set(self.chosen[3], view_layer=layer)
        if active and self.chosen[2] != "OBJECT" and active.visible_get(view_layer=layer):
            with contextlib.suppress(RuntimeError), bpy.context.temp_override(window=self.window()[0], active_object=active, object=active):
                bpy.ops.object.mode_set(mode=self.chosen[2])
        if getattr(active, "mode", "OBJECT") != self.chosen[2]:  # it can also be hidden, gone or called something else by now
            lost.append(f"the mode of {self.chosen[1]}, which was {self.chosen[2]}")
        if lost:
            print(f"couldn't be put back the way it was: {', '.join(lost)}")


def _kept(ob):
    """How something with a surface is now, where it stands in the scene."""
    if ob.type != "MESH":  # its surface is only made when somebody asks
        found = _read(ob.to_mesh(), np.array(ob.matrix_world))
        ob.to_mesh_clear()
        return found
    return _read(ob.data, np.array(ob.matrix_world))


def _read(mesh, place):
    points, corners, begin = np.empty(len(mesh.vertices) * 3, np.float32), np.empty(len(mesh.loops), np.int32), np.empty(len(mesh.polygons), np.int32)
    mesh.vertices.foreach_get("co", points)
    mesh.loops.foreach_get("vertex_index", corners)
    mesh.polygons.foreach_get("loop_start", begin)
    return Kept((points.reshape(-1, 3) @ place[:3, :3].T + place[:3, 3]).astype(np.float32), corners, begin, _flat(mesh))


def _flat(mesh):
    """Which faces of a mesh are shaded flat, or None for none."""
    smooth = np.empty(len(mesh.polygons), bool)
    mesh.polygons.foreach_get("use_smooth", smooth)
    return None if smooth.all() else ~smooth


def _numbers(values, name):
    """One number for each row of what a mesh holds, so that rows with anything else in them get another one. Nothing but zeros is 0. name: what these are, so that the same value counts as something else elsewhere."""
    bits = values.view(np.uint32).astype(np.uint64)
    return bits @ (np.random.default_rng(zlib.crc32(name.encode())).integers(1, 2**64 - 1, bits.shape[1], np.uint64) | np.uint64(1))


def _mixed(numbers):
    """The same numbers stirred, so that sums of them tell apart what went into them."""
    numbers = (numbers ^ (numbers >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    numbers = (numbers ^ (numbers >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return numbers ^ (numbers >> np.uint64(31))


def _faced(numbers, begin):
    """One number for each face from those of its corners, the same at whichever of them it begins, and another where it's turned round."""
    if not len(begin):
        return np.zeros(0, np.uint64)
    return np.add.reduceat(_mixed(numbers + numbers[_after(begin, len(numbers))] * np.uint64(0x9E3779B97F4A7C15)), begin)


def _after(begin, many):
    """Which corner comes after each of them round the same face. begin: with which one every face begins, and many: how many there are."""
    after = np.arange(1, many + 1)
    after[begin + np.diff(begin, append=many) - 1] = begin
    return after


def _alike(one, other):
    """Whether two marks are of the same clay."""
    if one.shape != other.shape or one.dtype != other.dtype:
        return False
    if one.dtype == np.uint64:
        return np.array_equal(one, other)
    return one[0] == other[0] and np.array_equal(one[-2:], other[-2:]) and bool(np.abs(one[1:-2] - other[1:-2]).max() <= np.finfo(np.float32).eps * one[1])


def _named(axes):
    """A direction as degrees round and up."""
    x, y, z = axes[2]
    return str((round(math.degrees(math.atan2(x, 0.0 - y))) if math.hypot(x, y) > 1e-6 else 0, round(math.degrees(math.asin(np.clip(z, -1, 1))))))


def _plain(value):
    return value if isinstance(value, (str, int, float, bool)) or value is None else tuple(value)


def _through(art, clay, strength, deep, left, cut, tall):
    """The clay over its reference, in a colour of its own, and its own lines in another, because inside the outline nobody could tell else whose they are."""
    from over import FOLD, through

    lines, solid = _lines(deep, left, cut, tall, *clay.shape[1::-1])
    laid = through(art[..., :3], clay[..., :3], solid, strength)
    laid[lines & solid] = FOLD
    return np.dstack([laid, np.ones(solid.shape, np.float32)])


def _lines(deep, left, cut, tall, wide, high):
    """Where the clay folds or stands in front of itself, in a picture of this size, and where there's any of it."""
    import picture

    deep = deep[:, left:][:, :cut]
    solid = np.isfinite(deep)
    lines = picture.creases(np.where(solid, deep, 0), solid, tall / len(deep))
    both = _small(np.dstack([lines, solid, solid, solid]).astype(np.float32), wide, high)
    return both[..., 0] > 0.4, both[..., 1] > 0.5


def _relief(deep, left, cut, tall, wide, high):
    """What stands out of a view in red and what lies back in blue, from how far away everything in it is."""
    import picture

    deep = deep[:, left:][:, :cut]
    solid = np.isfinite(deep)
    return _small(np.dstack([picture.relief(np.where(solid, deep, 0), solid, tall / len(deep)), np.ones(solid.shape, np.float32)]).astype(np.float32), wide, high)


def _corners(ob):
    """The box round something, where that stands in the scene."""
    return np.array([ob.matrix_world @ Vector(corner) for corner in ob.bound_box])


def _ends(places):
    return places.min(0), places.max(0)


def _length(value):
    """A length of the scene in words."""
    import measure

    return measure.length(float(value) * measure.unit())


def _short(place):
    return [float(f"{v:.4g}") for v in place]


def _facing(view):
    """Right, up and toward the eye for (degrees round, degrees up)."""
    round_, up = (math.radians(v) for v in view)
    right, toward = np.array([math.cos(round_), math.sin(round_), 0]), np.array([math.sin(round_) * math.cos(up), -math.cos(round_) * math.cos(up), math.sin(up)])
    return np.stack([right, np.cross(toward, right), toward])


def _upright(axes):
    """The same direction, but level, however the camera was held. From nearly right above or below nothing is level, so there it stays."""
    toward = axes[2]
    if abs(toward[2]) > 0.98:
        return axes
    right = np.array([-toward[1], toward[0], 0]) / math.hypot(toward[0], toward[1])
    return np.stack([right, np.cross(toward, right), toward])


def _nearest(seen, axes, middle, tall, wide):
    """The reference that was taken from nearest to there and shows that place, as its name and camera, how many degrees from there, what to say of it, and whether it was taken from so near that its ends differ."""
    there = []
    for name, eye in seen.items():
        ahead = float((eye.rotation @ middle + eye.shift)[2])
        if ahead <= 0:
            continue
        dots, spot = eye.focal / ahead, eye.project(middle)[0]
        if not ((spot >= 0) & (spot <= [eye.width, eye.height])).all():
            continue
        half = np.array([wide, tall]) / 2 * dots
        inside = np.clip(np.minimum(spot + half, [eye.width, eye.height]) - np.maximum(spot - half, 0), 0, None).prod() / (4 * half.prod())
        off = math.degrees(math.acos(np.clip(eye.aim(middle)[2] @ axes[2], -1, 1)))
        there.append((off, inside, dots, name))
    if not there:
        return None, 0, "no reference shows this place", False
    off, _, _, name = min(there)
    near = [one for one in there if one[0] <= NEAR]
    if not near:
        return None, 0, f"no reference from there. The nearest is {name}, {off:.0f} degrees away, and it's one of the views you can ask for", False
    most = max(one[1] for one in near)
    off, _, _, name = min((one for one in near if one[1] > 0.7 * most), key=lambda one: (one[0] // 5, -one[2]))  # as near to there as can be, and of those the one that shows it largest
    close = tall / 2 / float((seen[name].rotation @ middle + seen[name].shift)[2])  # how much larger or smaller its ends come out than its middle, if it's as deep as it's tall
    said = f"{name}{f', taken {off:.0f} degrees from there' if off >= 1 else ', from just there'}"
    return (name, seen[name]), off, said + (", but from so near that only the middle can agree. Come closer, or have look.py --over look through its lens" if close > 0.15 else ""), bool(close > 0.15)


def _shown(eye, axes, middle, tall, wide, high):
    """What a reference shows of the place that the clay beside it does, equally large and as upright, however its camera was held."""
    from over import Frame

    spot, dots = eye.project(middle)[0], eye.focal / float((eye.rotation @ middle + eye.shift)[2])
    half = np.array([wide / high, 1]) * tall / 2 * dots
    right, up = axes[0] @ eye.aim(middle)[0], axes[0] @ eye.aim(middle)[1]
    rows = np.ones((high, wide, 4), np.float32)
    art, inside = Frame(eye, spot - half, spot + half, wide).art(math.atan2(up, right))
    rows[: len(art), :, :3] = np.where(inside[..., None], art, 0.05)[:high]  # dark where the picture ends
    return rows


def _new():
    """Where a picture goes that nobody has a place for, under a name that none has had yet in this Blender."""
    names = (os.path.join(bpy.app.tempdir, f"look-{number:03}.png") for number in itertools.count(1))
    return next(name for name in names if not os.path.lexists(name))


def _free(path, read):
    """Where a picture may go: a PNG, not through a link, and not over a reference or anything else that no look wrote."""
    from signing import untouched

    path = os.path.abspath(path)
    if not path.lower().endswith(".png"):
        raise ValueError(f"{path} has to be a .png")
    if os.path.islink(path) or os.path.isfile(path) and any(os.path.samefile(path, other) for other in read):
        raise ValueError(f"{path} is {'a link' if os.path.islink(path) else 'a reference'}, and it stays as it is. Give the picture another name")
    if os.path.lexists(path) and not untouched(path):
        raise ValueError(f"{path} is there already and isn't just what a look wrote, so it stays as it is. The first words are where the picture goes, unless a reference is called that")
    return path


def _framed(shot, place, size, high):
    """Draws a frame round a place into a view that shows this much from top to bottom. place: how far right and up of its middle that is. Says whether any of it is in there."""
    tall, wide = shot.shape[:2]
    x, y, half, line = place[0] / high * tall + wide / 2, tall / 2 - place[1] / high * tall, size / high * tall / 2, max(2, tall // 120)
    box = np.zeros((tall, wide), bool)
    for grow, on in (line, True), (0, False):
        top, left = max(0, int(y - half - grow)), max(0, int(x - half - grow))
        box[top : max(0, int(y + half + grow)), left : max(0, int(x + half + grow))] = on
    shot[box] = 0.1, 0.75, 1, 1
    return bool(box.any())


def _fitted(rows, wide, high):
    """Rows of colour as large as they fit into these."""
    share = min(wide / rows.shape[1], high / rows.shape[0])
    return _small(rows, max(1, round(rows.shape[1] * share)), max(1, round(rows.shape[0] * share)))


def _cornered(rows, small):
    """A picture with a small one in its lower left corner."""
    high, wide = rows.shape[:2]
    small = _fitted(small, wide * 0.36, high * 0.36)
    rows[high - len(small) - 2 :, : small.shape[1] + 2] = 0.9, 0.9, 0.9, 1
    rows[high - len(small) :, : small.shape[1]] = small
    return rows


def _within(rows, wide, high):
    """Rows of colour in the middle of these, as large as they fit."""
    rows = _fitted(rows, wide, high)
    sheet = np.zeros((high, wide, 4), np.float32)
    sheet[..., 3] = 1
    top, left = (high - rows.shape[0]) // 2, (wide - rows.shape[1]) // 2
    sheet[top:, left:][: rows.shape[0], : rows.shape[1]] = rows
    return sheet


def _small(rows, wide, high):
    """Rows of colour with no more dots than these."""
    if rows.shape[:2] == (high, wide):
        return rows
    image = bpy.data.images.new("small", rows.shape[1], rows.shape[0])
    image.pixels.foreach_set(np.ascontiguousarray(rows).ravel())
    image.scale(wide, high)
    rows = np.empty(wide * high * 4, np.float32)
    image.pixels.foreach_get(rows)
    bpy.data.images.remove(image)
    return rows.reshape(high, wide, 4)


def _turned(right, above, toward):
    from mathutils import Matrix

    return Matrix((right, above, toward)).transposed().to_quaternion()


def _eased(tool):
    """How much lighter Blender makes each dab of a hand's stroke because the next ones lie over it. For a stroke from code it leaves that out, which makes it several times too strong."""
    if not tool.use_space_attenuation or not tool.use_pressure_strength:
        return 1
    share = min(1, tool.spacing / 50)
    return (1 + share) / 2 if _kind(tool) in ("FILL", "SCRAPE", "FLATTEN", "PLANE", "NUDGE") else share


def _kind(tool):
    return tool.sculpt_brush_type if hasattr(tool, "sculpt_brush_type") else tool.sculpt_tool  # its name before Blender 5


def _holds(tool):
    """Whether a brush keeps hold of what it took at the start. Such a one goes on when it leaves the clay, and any other has to find the clay under every place."""
    kind = _kind(tool)
    return kind in ("GRAB", "ELASTIC_DEFORM", "SNAKE_HOOK", "THUMB", "ROTATE", "POSE", "BOUNDARY") or kind == "CLOTH" and tool.cloth_deform_type == "GRAB"


def _along(places, step, press):
    """Places on the way through these, evenly apart, each with how hard the brush is pressed there."""
    places = np.array(places, float)
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(places, axis=0), axis=1))])
    at = np.linspace(0, way[-1], max(2, math.ceil(way[-1] / step) + 1)) if way[-1] else np.zeros(1)
    hard = np.interp(at / max(way[-1], 1e-9), np.linspace(0, 1, np.size(press)), np.atleast_1d(press).astype(float))
    return np.stack([np.interp(at, way, places[:, 0]), np.interp(at, way, places[:, 1]), hard], 1).tolist()


def _write(rows, path):
    from signing import sign

    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = bpy.data.images.new("look", rows.shape[1], rows.shape[0], alpha=False)
    image.pixels.foreach_set(rows[::-1].ravel())
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
    bpy.data.images.remove(image)
    sign(Path(path))


if __name__ == "__main__":
    sys.exit(__doc__)
