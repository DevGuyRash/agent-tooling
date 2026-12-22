"""Everything a page has to know about a model before it can be laid out. Runs inside Blender, once for each version of a file."""
import os
from pathlib import Path
import re
import time

import bpy
from mathutils import Vector
import numpy as np

import belongings
from facts import FACTS
import joined
import measure
import record
import rigs
import scene
from gde import door

from . import upright

WAYS = 260  # how many directions the outline of a model is kept for. Seen from anywhere, it comes out within half a percent
POSES = 24  # how many moments of a movement are looked at


class Opened:
    """A model as it stands in its file, without the backdrop a Blender scene was photographed on."""

    def __init__(self, path):
        self.path = Path(path)
        self.subject = scene.Subject(self.path)
        if self.path.suffix.lower() == ".blend" and (stage := door.stage()):
            for ob in stage:
                ob.hide_render = True
            self.subject.read()
        self.clips = self.subject.clips
        low, high = self.subject.low, self.subject.high
        self.foot = np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]])  # the middle of the floor it stands on
        self.size, self.reach = high - low, self.subject.size
        self.scale = 1 / measure.unit()  # how many of the file's own units a metre has

    @staticmethod
    def showing():
        """The objects that a picture of it shows."""
        return [ob for ob in bpy.context.scene.objects if ob.type in measure.SOLID and not ob.hide_render and ob.visible_get()]

    def points(self):
        """Every corner of its surface as it is now, in metres from the middle of its floor."""
        parts = measure.collect()
        return np.concatenate([part.points[np.unique(part.corners)] for part in parts]) - self.foot

    def pose(self, clip="", at=0.0):
        """Holds it at a moment of a movement, or as it stands by itself."""
        if not clip:
            self.clips.reset()
            return
        start, end = self.clips.span(clip)
        self.clips.play(clip)
        self.clips.seek(start + (end - start) * at)

    def hold(self, clip="", at=0.0):
        """The same for good. Nothing in it moves any more, and the frames of the scene are free for whatever is built round it."""
        self.pose(clip, at)
        for kind in ("objects", "shape_keys", "armatures", "meshes", "curves", "lattices", "materials", "node_groups"):
            for block in getattr(bpy.data, kind):
                for one in (block, getattr(block, "node_tree", None)):
                    if moves := getattr(one, "animation_data", None):
                        moves.action, moves.use_nla = None, False
        bpy.context.view_layer.update()

    def to_the_middle(self):
        """Stands it on the floor at the middle of the scene, in metres, along with whatever moves it."""
        scene = bpy.context.scene
        whole = bpy.data.objects.new("the model", None)
        scene.collection.objects.link(whole)
        for ob in scene.objects:
            if ob.parent is None and ob is not whole:
                ob.parent = whole
        whole.location, whole.scale = -Vector(self.foot), (1 / self.scale,) * 3
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1.0
        bpy.context.view_layer.update()


def seen(graph):
    """Every solid thing that a picture of the scene shows as it is now, those that are strewn or repeated too, one after the other, as Blender hands them out."""
    for item in graph.object_instances:
        ob = item.object
        if ob.type in measure.SOLID and not ob.original.hide_render and item.show_self and not (item.is_instance and item.parent and item.parent.original.hide_render):
            yield item


def ways():
    """Directions spread evenly all round."""
    i = np.arange(WAYS) + 0.5
    up, turn = 1 - 2 * i / WAYS, np.pi * (1 + 5**0.5) * i
    flat = np.sqrt(1 - up * up)
    return np.stack([flat * np.cos(turn), flat * np.sin(turn), up], 1)


def outermost(points):
    """The few points that no other lies beyond, in some direction or other."""
    return points[np.unique((points @ ways().T).argmax(0))]


def rounded(points):
    return [[round(float(v), 5) for v in point] for point in points]


def movement(model, clip):
    """How long it takes, how far it reaches, and the moments that tell it best: evenly along the way its surface goes and not along the clock, so that standing still
    takes up no room."""
    start, end = model.clips.span(clip)
    shares = np.linspace(0, 1, POSES + 1)
    poses, far = [], []
    for share in shares:
        model.pose(clip, float(share))
        points = model.points()
        far.append(outermost(points))
        poses.append(points[:: max(1, len(points) // 4000)])
    model.pose()
    alike = len({len(pose) for pose in poses}) == 1
    steps = np.array([np.linalg.norm(b - a, axis=1).mean() for a, b in zip(poses, poses[1:])]) if alike else np.ones(POSES)
    away = np.concatenate([[0], np.cumsum(steps)])
    closes = bool(alike and np.linalg.norm(poses[-1] - poses[0], axis=1).mean() < 0.02 * max(away[-1], 1e-9) + 1e-4 * model.reach)
    rest = model.points()[:: max(1, len(model.points()) // 4000)] if alike else None
    apart = [float(np.linalg.norm(pose - rest, axis=1).mean()) for pose in poses] if alike and len(rest) == len(poses[0]) else [0.0] * len(poses)
    return dict(
        name=clip,
        seconds=(end - start) / measure.fps(),
        outline=rounded(outermost(np.concatenate(far))),
        along=[round(float(v / max(away[-1], 1e-9)), 4) for v in away],  # how much of the way is done at each moment
        moves=float(away[-1] / model.reach),
        closes=closes,  # whether it ends as it began, as a walk does
        most=float(shares[int(np.argmax(apart))]),  # when it's farthest from standing still
    )


def missing():
    """Pictures the model asks for that aren't there."""
    out = []
    for image in bpy.data.images:
        if image.source in ("FILE", "SEQUENCE", "TILED") and image.users and not image.packed_file:
            path = bpy.path.abspath(image.filepath, library=image.library)
            if belongings.NOWHERE not in Path(path).parts and not os.path.exists(re.sub("<UDIM>", "1001", path)):
                out.append(os.path.basename(path) or image.name)
    return sorted(set(out))


def borrowed(model):
    """What can be seen of it that lies outside its own folder, which only a .blend may have: pictures that it wears, and other .blend files that parts of it are in."""
    parts = model.subject.parts
    seen = {bpy.path.abspath(image.filepath, library=image.library) for image in measure.surfaces(parts)[1] if image.filepath and not image.packed_file}
    seen |= {bpy.path.abspath(block.library.filepath) for part in parts for block in (part.owner, part.owner.data, *part.materials) if block and block.library}
    return [belongings.near(place, model.path.parent) for place in sorted(seen) if os.path.isfile(place) and not belongings.own(model.path, place)]


def read(path, names=(), imperial=False, picture=""):
    """The model, and what a page is planned from. names: the numbers to work out as well. picture: what it was made from."""
    began = time.time()
    model = Opened(path)
    subject, beside = model.subject, belongings.drawn_on(path)
    if any(name in FACTS and FACTS[name].stage == "making" for name in names):  # those come from a file that every command adds to
        beside[str(record.place_of(path) or record.beside(path))] = True
    told = dict(
        file=str(path),
        size=[float(v) for v in model.size],
        foot=[float(v) for v in model.foot],
        reach=float(model.reach),
        outline=rounded(outermost(model.points())),
        triangles=int(sum(len(part.corners) for part in subject.parts)),
        bones=int(sum(len(rig.data.bones) for rig in model.clips.rigs)),
        lies=upright.better(subject.surface.points, subject.surface.corners) if model.path.suffix.lower() in upright.SILENT and str(path) not in scene.TURNED else "",
        missing=missing(),
        strangers=list(belongings.strangers),  # what it names and didn't get
        borrowed=borrowed(model),
        beside=beside,
        began=began,
        clips=[movement(model, clip) for clip in model.clips.entries],
    )
    model.pose()
    told["plays"] = [list(one) for one in rigs.movements(model.showing())]
    told["facts"] = joined.measured(model, names, imperial, picture)
    model.pose()
    return model, told
