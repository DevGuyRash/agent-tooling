"""Everything a page has to know about a model before it can be laid out. Runs inside Blender, once for each version of a file."""
import os
from pathlib import Path
import re
import time

import bmesh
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
import ties
from gde import door
from rigs.reading import farthest

from . import upright

WAYS = 260  # how many directions the outline of a model is kept for
SPARE = 0.005  # how far anything may stick out of that outline, as a share of how large the model is. Pictures have a little more room than that round it
POSES = 24  # how many moments of a movement are looked at


class Opened:
    """A model as it stands in its file, without the ground or the backdrop it was photographed on."""

    def __init__(self, path):
        self.path = Path(path)
        self.subject = scene.Subject(self.path, reopen=True)  # check and measure what the other workers will open
        known = [ob for ob in bpy.data.objects if ob.type in measure.SOLID and ob.get("stage") is True and not door.KEEPS]  # a studio that says so itself
        self.subject.aside = door.set_aside(self.path)
        self.guessed = [ob.name for ob in self.subject.aside]
        self.aside = [ob.name for ob in known] + self.guessed
        if self.guessed:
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
        """Stands it on the floor at the middle of the scene, in metres, along with whatever moves it. All of it hangs on `whole` then."""
        scene = bpy.context.scene
        self.whole = whole = bpy.data.objects.new("the model", None)
        scene.collection.objects.link(whole)
        for ob in scene.objects:
            if ob.parent is None and ob is not whole:
                ob.parent = whole
        whole.location, whole.scale = -Vector(self.foot), (1 / self.scale,) * 3
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1.0
        bpy.context.view_layer.update()


def outermost(points):
    """The few points that everything else lies between, so that what holds these in a picture holds all of it, from whichever side that's taken."""
    return points[outer(points)]


def outer(points):
    """Which ones those are, by number: the farthest in so many directions, and whatever sticks out between two of those. What hangs from the middle of something wide does, however many
    directions there are."""
    kept, left = np.unique(farthest(points, WAYS)), np.arange(len(points))
    least, large = SPARE * float(np.linalg.norm(np.ptp(points[kept], axis=0))), 2 * float(np.abs(points[kept]).max(initial=0))
    for _ in range(8):
        ways, far = sides(points[kept])
        if not len(ways):
            break
        each, over, which, stay = np.arange(len(ways)), np.full(len(ways), least), np.full(len(ways), -1), []
        for start in range(0, len(left), 8192):
            some = left[start : start + 8192]
            out = points[some] @ ways.T - far
            stay.append(some[out.max(1) > least])
            at = ties.even(out, large).argmax(0)
            more = out[at, each] > over
            over[more], which[more] = out[at, each][more], some[at[more]]
        left = np.concatenate(stay)
        if not len(left):
            break
        kept = np.union1d(kept, which[which >= 0])
    return kept


def sides(points):
    """The sides of the smallest thing without a dent that holds these points, as (which way each faces, how far out it lies)."""
    form = bmesh.new()
    for point in points:
        form.verts.new(point)
    bmesh.ops.convex_hull(form, input=form.verts)
    form.normal_update()
    ways, at = (np.array(some, float).reshape(-1, 3) for some in ([face.normal for face in form.faces], [face.verts[0].co for face in form.faces]))
    form.free()
    far = (ways * at).sum(1)
    outward = np.where(ways @ points.mean(0) > far, -1.0, 1.0)
    return ways * outward[:, None], far * outward


def rounded(points):
    return [[round(float(v), 5) for v in point] for point in points]


def movement(model, clip):
    """How long it takes, how far it reaches, and the moments that tell it best: evenly along the way its surface goes and not along the clock, so that standing still
    takes up no room."""
    start, end = model.clips.span(clip)
    shares = np.linspace(0, 1, POSES + 1)
    still = model.points()
    rim, poses, far = outer(still), [], []
    for share in shares:
        model.pose(clip, float(share))
        points = model.points()
        far.append(points[np.union1d(rim, farthest(points, WAYS)) if len(points) == len(still) else outer(points)])  # what sticks out when it stands still does so when it moves, mostly
        poses.append(points[:: max(1, len(points) // 4000)])
    model.pose()
    alike = len({len(pose) for pose in poses}) == 1
    steps = np.array([np.linalg.norm(b - a, axis=1).mean() for a, b in zip(poses, poses[1:])]) if alike else np.ones(POSES)
    away = np.concatenate([[0], np.cumsum(steps)])
    closes = bool(alike and np.linalg.norm(poses[-1] - poses[0], axis=1).mean() < 0.02 * max(away[-1], 1e-9) + 1e-4 * model.reach)
    rest = still[:: max(1, len(still) // 4000)] if alike else None
    apart = [float(np.linalg.norm(pose - rest, axis=1).mean()) for pose in poses] if alike and len(rest) == len(poses[0]) else [0.0] * len(poses)
    return dict(
        name=clip,
        seconds=(end - start) / measure.fps(),
        outline=rounded(outermost(np.concatenate(far))),
        along=[round(float(v / max(away[-1], 1e-9)), 4) for v in away],  # how much of the way is done at each moment
        moves=float(away[-1] / model.reach),
        closes=closes,  # whether it ends as it began, as a walk does
        most=float(shares[ties.highest(apart)]),  # when it's farthest from standing still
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
        aside=model.aside,  # what it was photographed on, which isn't shown or counted,
        guessed=model.guessed,  # and which of that only looks like it
        missing=missing(),
        strangers=list(belongings.strangers),  # what it names and didn't get
        borrowed=belongings.borrowed(path),  # what it wears from elsewhere, as a .blend may
        beside=beside,
        began=began,
        clips=[movement(model, clip) for clip in model.clips.entries],
    )
    model.pose()
    told["plays"] = [list(one) for one in rigs.movements(model.showing())]
    told["facts"] = joined.measured(model, names, imperial, picture)
    model.pose()
    return model, told
