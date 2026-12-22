"""Skins that follow joints. A joint is an empty that hangs in the piece, so whatever can move an object moves the skin."""
from mathutils import Vector
import numpy as np

from . import sculpt


def toward(way, to):
    """The three angles that turn a joint so that what pointed one way points another."""
    return np.array(Vector(way).rotation_difference(Vector(to)).to_euler())


class Joints:
    """The joints of one piece by name, each hanging on the one it moves with. At rest none of them is turned."""

    def __init__(self, place, root):
        self.place, self.root, self.all, self.rest, self.on = place, root, {}, {}, {}

    def add(self, name, at, on=None):
        """A joint at a place in the piece. on: the name of the joint it moves with."""
        self.rest[name], self.on[name] = np.asarray(at, float), on
        self.all[name] = self.place.group(name, group=self.all[on] if on else self.root, at=tuple(self.hangs(name)))
        return self.all[name]

    def take(self, name, ob):
        """Something that hangs in the piece in a way of its own, as an eye in its socket does, so that movements turn it like a joint."""
        self.all[name], self.rest[name], self.on[name] = ob, np.zeros(3), None

    def hangs(self, name):
        """Where a joint is at rest, counted from the one it moves with."""
        on = self.on[name]
        return self.rest[name] - (self.rest[on] if on else 0)

    def __getitem__(self, name):
        return self.all[name]

    def wears(self, shape, shares, *made_of, name="skin", wind=None, swell=None, hangs=False, **more):
        """A shape as an object that bends with the joints. shares: by the name of each joint, how much each corner of the shape goes with it. For every corner they add up to 1.
        wind: (by how much of its own length, in how many seconds) what hangs loose on it swings to and fro, by its notes 'loose' and 'tip'. swell: (the name of a joint, over how many metres) it
        bulges round that joint by as many metres as the joint is larger than 1. hangs: by its notes 'root', where a corner's strand is fastened, and 'hang', from 0 to 1, how much
        that strand goes on hanging straight down when what it's fastened to turns."""
        names = [name_ for name_, share in shares.items() if np.any(share > 1e-4)]
        shape.notes |= {f"with {i}": np.asarray(shares[one], np.float32) for i, one in enumerate(names)}
        ob = self.place.thing(shape, *made_of, name=name, group=self.root, **more)

        def carried(t, spot):
            """Where the joints have taken a spot that was somewhere at rest."""
            there = None
            for i, one in enumerate(names):
                move = t.once(one, lambda: t.node("GeometryNodeObjectInfo", {"Object": self.all[one]}, transform_space="RELATIVE")["Transform"])
                part = t.node("FunctionNodeTransformPoint", {"Vector": spot - tuple(self.rest[one]), "Transform": move})[0] * t.note(f"with {i}")
                there = part if there is None else there + part
            return there

        def bend(t, given):
            here = t.here
            there = carried(t, here)
            if hangs:
                root = t.note("root", three=True)
                there = t.mix(t.note("hang"), there, carried(t, root) + (here - root))
            if swell:
                about = t.node("GeometryNodeObjectInfo", {"Object": self.all[swell[0]]}, transform_space="RELATIVE")
                off = there - about["Location"]
                there = there + t.unit(off) * ((about["Scale"].x - 1) * t.step(t.length(off), swell[1], swell[1] * 0.25))
            if wind:
                far, every = wind
                times, phase = self.place.times(every), t.note("which") * 6.0
                gust = t.sin(t.circling(times) + phase) * 0.6 + t.sin(t.circling(times * 2 + 1, 0.3) + phase * 2.3) * 0.3
                lift = t.sin(t.circling(times + 1, 0.6) + phase * 1.7) * 0.35
                there = there + t.vec(gust * 0.7, gust, lift) * (t.note("loose") * t.note("tip") ** 1.7 * far)
            return t.node("GeometryNodeSetPosition", {"Geometry": given, "Position": there})[0]

        return self.place.shaped(ob, "joints", bend)


def chain(along, stops, soft=1.0):
    """The shares of joints that lie one after the other, a row for each: how much each point goes with it, by how far along it is. stops: where each joint begins to turn what
    lies behind it. soft: how much of the way from one joint to the next the change takes, one for all or one for each."""
    along, stops = np.asarray(along, float), np.asarray(stops, float)
    behind, soft = [np.ones_like(along)], np.broadcast_to(soft, len(stops))
    for i in range(1, len(stops)):
        room = min(np.diff(stops[max(i - 1, 0) : i + 2]))
        t = np.clip((along - stops[i]) / (soft[i] * room) + 0.5, 0, 1)
        behind.append(t * t * (3 - 2 * t))
    behind.append(np.zeros_like(along))
    return np.array([a - b for a, b in zip(behind[:-1], behind[1:])])


def evened(shape, shares, rounds):
    """The same shares, each corner's evened out with its neighbours' so many times, for where one corner lies nearest to one bone and the next to another."""
    even = sculpt.spread(np.stack(list(shares.values()), -1), sculpt.beside(shape), rounds)
    return dict(zip(shares, even.T))
