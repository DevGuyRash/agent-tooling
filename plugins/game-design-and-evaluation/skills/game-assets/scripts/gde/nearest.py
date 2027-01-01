"""How far places lie from a surface, and how high over a plane. Blender finds what's near, and that's gone over once more in double precision. By itself its search is off by up to a
hundredth of the model beside long thin triangles, such as cutting a hole leaves round it, and every one of them would count as a change."""
from functools import cached_property

from mathutils.bvhtree import BVHTree
import numpy as np

OFF = 2.5e-4  # of the model's size: how far the search may be off at most
FLAT = 1e-6  # of it: what's no higher than that is no more than an edge of the triangles beside it


def exactly(points, corners):
    """For each point the place on its own triangle that's nearest to it, and how far that is."""
    a, b, c = corners.transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    square = (normal * normal).sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        best = points - normal * (((points - a) * normal).sum(1) / square)[:, None]
    inside = square > 0
    for p, q in (a, b), (b, c), (c, a):
        inside &= (np.cross(q - p, best - p) * normal).sum(1) >= 0
    far = np.where(inside, np.linalg.norm(points - best, axis=1), np.inf)
    for p, q in (a, b), (b, c), (c, a):
        along = q - p
        share = np.clip(((points - p) * along).sum(1) / np.maximum((along * along).sum(1), 1e-300), 0, 1)
        on = p + along * share[:, None]
        away = np.linalg.norm(points - on, axis=1)
        nearer = away < far
        best[nearer], far[nearer] = on[nearer], away[nearer]
    return best, far


def level(points, axes, height):
    """How high each point is over a plane. What lies in it is 0, so that rounding can't put half of a flat face above it."""
    high = points @ axes[2] - height
    return np.where(abs(high) < np.ptp(points, axis=0).max() * 1e-6, 0, high)


def halved(points, faces, wide):
    """The triangles with each one cut across its longest edge, over and over, for as long as `wide` says so of its corners and the lengths of its edges. The points come first as they were, and last is
    which triangle each piece is of."""
    made, done, of, left, whose, count = [points], [], [], faces, np.arange(len(faces)), len(points)
    while len(left):
        corners = np.concatenate(made)[left]
        long = np.linalg.norm(corners - np.roll(corners, -1, 1), axis=2)
        cut = wide(corners, long)
        done.append(left[~cut])
        of.append(whose[~cut])
        at, left, corners, whose = long.argmax(1)[cut], left[cut], corners[cut], whose[cut]
        each = np.arange(len(left))
        a, b, c = (left[each, (at + k) % 3] for k in range(3))
        made.append((corners[each, at] + corners[each, (at + 1) % 3]) / 2)
        half = count + each
        count += len(left)
        left, whose = np.concatenate([np.column_stack([a, half, c]), np.column_stack([half, b, c])]), np.tile(whose, 2)
    return np.concatenate(made), np.concatenate(done), np.concatenate(of)


class Surface:
    """least: what's no further off than that counts as on it, and isn't gone over again."""

    def __init__(self, points, triangles, least=0):
        self.triangles, self.least = triangles, least
        self.origin = (points.min(0) + points.max(0)) / 2
        self.points = points - self.origin
        self.size = np.ptp(points, axis=0).max()

    @cached_property
    def pieces(self):
        """What's searched: the triangles, and the long thin ones in pieces that are short enough for its single precision."""
        self.off = self.size * 1e-6  # how far the search really may be off here, by its coordinates and by the worst of the triangles

        def wide(corners, long):
            longest = long.max(1)
            high = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1) / np.maximum(longest, 1e-300)
            off = np.where(high > self.size * FLAT, 2 * np.finfo(np.float32).eps * longest**3 / np.maximum(high, 1e-150)**2, 0)
            cut = off > self.size * OFF
            self.off = max(self.off, off[~cut].max(initial=0))
            return cut

        points, faces, self.of = halved(self.points, self.triangles, wide)
        return points, faces

    @cached_property
    def tree(self):
        points, faces = self.pieces
        return BVHTree.FromPolygons(points.tolist(), faces.tolist(), all_triangles=True)

    def find(self, places):
        """The nearest place on it to each, how far that is, and on which triangle."""
        places = np.asarray(places, float) - self.origin
        found = [self.tree.find_nearest(p) for p in places.tolist()]
        if not all(one[0] for one in found):
            raise ValueError("no nearest triangle found. Check for collapsed faces")
        best, far = np.array([one[0] for one in found], float), np.array([one[3] for one in found], float)
        which = self.of[np.array([one[2] for one in found], int)]
        unsure = np.flatnonzero((far > max(self.least, self.size * 1e-9)) & (far < 8 * self.off))  # further away the error is small beside the distance
        if len(unsure):
            near = [[one[2] for one in self.tree.find_nearest_range(p, reach)] for p, reach in zip(places[unsure].tolist(), (far[unsure] + 2 * self.off).tolist())]
            many = np.array([len(some) for some in near])
            on, at = np.repeat(np.arange(len(unsure)), many), self.of[np.fromiter((i for some in near for i in some), int, many.sum())]
            closest, away = exactly(places[unsure[on]], self.points[self.triangles[at]])
            order = np.lexsort([away, on])
            first = order[np.searchsorted(on[order], np.arange(len(unsure)))]
            best[unsure], far[unsure], which[unsure] = closest[first], away[first], at[first]
        return best + self.origin, far, which

    def far(self, places):
        return self.find(places)[1] if len(places) else np.zeros(0)

    def nearest(self, place):
        return tuple(one[0] for one in self.find([place]))

    def hides(self, place, way):
        """Whether it stands before a place, for who looks at it from some way."""
        way = np.asarray(way, float)
        return self.tree.ray_cast(np.asarray(place) - self.origin + way * 1e-3 * self.size, way)[0] is not None
