"""A piece while it stands in a place: its parts, its joints, and its movements, which add up."""
from mathutils import Matrix
import numpy as np

from .joints import Joints
from .moves import turned_by

RESTS = dict(rotation_euler=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), color=(0.0, 0.0, 0.0, 0.0), energy=(0.0,))  # what a movement is added to. A location's is where the joint hangs


class Piece:
    """root: the empty that all of it hangs on, for whoever places it. joints: what turns in it, by name. parts: its objects, by name, of which "skin" is the main one.

    What a movement does is a number for every frame of the loop, added to what the movements before it did. So a creature can swim and leap, or walk and look about, in one loop."""

    def __init__(self, place, name, root):
        self.place, self.name, self.root = place, name, root
        self.joints, self.parts, self.sums, self.did = Joints(place, root), {}, {}, set()

    # -- what it's made of -------------------------------------------------------------------------------------------------------------------

    def thing(self, shape, *made_of, name, on=None, **more):
        """A part that keeps its shape. on: the name of the joint it moves with. The shape's lengths are those of the piece at rest."""
        if on:
            shape = shape.moved(-self.joints.rest[on])
        self.parts[name] = self.place.thing(shape, *made_of, name=f"{self.name} {name}", group=self.joints[on] if on else self.root, **more)
        return self.parts[name]

    def skin(self, shape, shares, *made_of, name="skin", **more):
        """A part that bends with the joints. shares: how much each of its corners goes with each joint, by name."""
        self.parts[name] = self.joints.wears(shape, shares, *made_of, name=f"{self.name} {name}", **more)
        return self.parts[name]

    # -- how it moves -----------------------------------------------------------------------------------------------------------------------------

    @property
    def share(self):
        """How far through the loop each of its frames is."""
        return np.arange(self.place.frames) / self.place.frames

    def since(self, start, long):
        """For something that takes `long` seconds and begins at that share of the loop: how many of them have gone by at every frame. In a loop too short for it, it hurries.
        With that, when() tells at which second of the loop each of its own seconds comes."""
        pace = min(1.0, self.place.loop / long)
        return (self.share - start) % 1.0 * self.place.loop / pace, lambda second: (start * self.place.loop + second * pace) % self.place.loop

    def cycles(self, times, start=0.0):
        """An angle for every frame that goes that many whole times round in the loop."""
        return 2 * np.pi * (times * self.share + start)

    def turn(self, joint, angle, axis=0):
        """Turns a joint by so many radians at every frame, round x, y or z."""
        self.add(joint, "rotation_euler", axis, angle)

    def shift(self, joint, far, axis):
        """Moves a joint by so many metres at every frame, along x, y or z."""
        self.add(joint, "location", axis, far)

    def add(self, joint, what, axis, amount):
        """The same for anything that a joint has. What Blender doesn't know, as how high a foot is lifted, is only for settle()."""
        key = joint, what, axis
        self.sums[key] = self.sums.get(key, 0.0) + np.asarray(amount, float)

    def total(self, joint, what="rotation_euler", axis=0):
        """What all its movements so far do to a joint."""
        return self.sums.get((joint, what, axis), 0.0) + np.zeros(self.place.frames)

    def posed(self, joint):
        """Where a joint is at every frame and how it's turned, as all its movements say: a spot in the piece and a 3 x 3 turn for each."""
        angle, off = (np.stack([self.total(joint, what, axis) for axis in range(3)], -1) for what in ("rotation_euler", "location"))
        spot, turn = off + self.joints.hangs(joint), turned_by(angle)
        if self.joints.on[joint] is None:
            return spot, turn
        by, way = self.posed(self.joints.on[joint])
        return by + np.einsum("nij,nj->ni", way, spot), way @ turn

    def settle(self):
        """What follows from all the movements together, as how its legs bend so that its feet stay where they stand. Gives back more of the same, which isn't kept."""
        return {}

    def play(self):
        """Has it move as all its movements together say. Every movement ends with this."""
        moves = dict(self.sums)
        for key, amount in self.settle().items():
            moves[key] = moves.get(key, 0.0) + amount
        for (joint, what, axis), amount in moves.items():
            if what == "location" or what in RESTS:
                rest = (self.joints.hangs(joint) if what == "location" else RESTS[what])[axis]
                thing, part = (self.joints[joint].data, -1) if what == "energy" else (self.joints[joint], axis)  # a lamp's power is one number
                curve(self.place, thing, what, part, np.broadcast_to(amount, self.place.frames) + rest)
        return self

    # -- where it is ------------------------------------------------------------------------------------------------------------------------------

    @property
    def stands(self):
        """The 4 x 4 matrix that takes the piece from where it was made to where it is in the place."""
        way, ob = Matrix(), self.root
        while ob is not None and ob is not self.place.root:
            way, ob = ob.matrix_basis @ way, ob.parent
        return np.array(way)

    @property
    def size(self):
        """How much larger it is in the place than it was made."""
        return float(np.linalg.norm(self.stands[:3, 0]))

    def spot(self, points):
        """Where spots of the piece at rest are in the place, in its metres. One, or a row for each."""
        way = self.stands
        return np.asarray(points, float) @ way[:3, :3].T + way[:3, 3]

    def own(self, points):
        """The other way round: where spots of the place are as the piece at rest counts them."""
        way = np.linalg.inv(self.stands)
        return np.asarray(points, float) @ way[:3, :3].T + way[:3, 3]


def kept(place, key, make):
    """What make() gives, made once for everybody in a place who asks with the same key. A second whale is another object in the same skin."""
    there = place.__dict__.setdefault("finished", {})
    if key not in there:
        there[key] = make()
    return there[key]


def curve(place, ob, what, axis, values):
    """Runs one number of an object through a value for every frame of the loop, which starts again after the last. axis: which one of several, or -1 if there's only one."""
    from ...place import curves

    place.keyed(ob, what, [(0, float(values[0]))], axis, "LINEAR")  # this makes the curve, and has Blender repeat it
    line = next(one for one in curves(ob.animation_data.action) if one.data_path == what and one.array_index == max(axis, 0))
    points = line.keyframe_points
    points.add(len(values) + 1 - len(points))
    frames = np.arange(len(values) + 1, dtype=np.float32)
    points.foreach_set("co", np.stack([frames, np.append(values, values[0])], -1).astype(np.float32).ravel())
    points.foreach_set("interpolation", np.ones(len(points), np.int32))  # straight from one to the next
    line.update()
