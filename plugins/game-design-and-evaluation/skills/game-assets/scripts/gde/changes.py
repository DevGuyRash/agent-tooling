"""Where neighbouring versions differ. Distances and areas are in world mm and mm²."""
from typing import NamedTuple

from mathutils.bvhtree import BVHTree
import numpy as np

from cuts import say
import measure
from measure import Problem
import ties


class Side(NamedTuple):
    points: np.ndarray
    distances: np.ndarray
    areas: np.ndarray
    total: float
    peak: tuple
    spread: np.ndarray  # for each point of its surface how far it, or the middle of a face beside it, lies from the other version
    nearest: object  # gives the other version's nearest place, how far that is, and on which of its faces
    hides: object  # says whether the other version stands before a place, for who looks at it from some way


class Place(NamedTuple):
    far: float
    start: np.ndarray
    end: np.ndarray
    areas: list
    side: int  # 0 where the older version has it, 1 where the newer one does


def shared(points, faces, other, triangles):
    """Which corners and which faces the other surface has in the very same place, whatever order either keeps them in."""
    every = np.ascontiguousarray(np.concatenate([other, points]), np.float64) + 0.0  # which makes one zero of both
    _, number = np.unique(every.view(np.dtype((np.void, 24))).ravel(), return_inverse=True)
    number = number.ravel().astype(np.int64)
    there, here = number[:len(other)], number[len(other):]
    count = number.max() + 1

    def key(corners):
        a, b, c = np.sort(corners, axis=1).T
        _, pair = np.unique(a * count + b, return_inverse=True)
        return pair, c

    both = np.concatenate([there[triangles], here[faces]])
    pair, last = key(both)
    face = pair.ravel() * count + last
    return np.isin(here, there[np.unique(triangles)]), np.isin(face[len(triangles):], face[:len(triangles)])


def sample(source, target, threshold):
    """One centre per triangle and extra samples by area, so even a hole in a large face can show. Corners count for distance alone."""
    points, faces = source
    other, triangles = target
    a, b, c = (points[faces[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    total = area.sum()
    if not total:
        raise Problem("no surface area to compare")
    still, same = shared(points, faces, other, triangles)
    area = np.where(same, 0, area)
    spread = np.zeros(len(points))
    if not area.any():
        return Side(points[:0], area[:0], area[:0], total, (0, points[0], points[0]), spread, lambda p: (p, 0.0, 0), lambda p, way: False)
    origin = (other.min(0) + other.max(0)) / 2
    tree = BVHTree.FromPolygons((other - origin).tolist(), triangles.tolist(), all_triangles=True)

    def far(sites):
        return np.fromiter((tree.find_nearest(p)[3] for p in (sites - origin).tolist()), float, count=len(sites))

    vertices = np.unique(faces[area > 0])
    vertices = vertices[~still[vertices]]
    spread[vertices] = corners = far(points[vertices])
    # Even steps across the area, with two irrational rotations inside each triangle.
    # Random clusters otherwise leave apparent holes and split a single changed face.
    cumulative = area.cumsum()
    sequence = np.arange(65536) + .5
    ids = cumulative.searchsorted(sequence * (cumulative[-1] / len(sequence)), side="right")
    u, v = np.sort((sequence[:, None] * np.sqrt([2, 3])) % 1, axis=1).T[:, :, None]
    inside = u * a[ids] + (v - u) * b[ids] + (1 - v) * c[ids]
    weights = area / (1 + np.bincount(ids, minlength=len(area)))
    # The middle of a small face is about as far off as its corners, and can't be further than the furthest by more than the face's size. It needs measuring only where one
    # of them lies on the other surface, so that what's between them settles whether the face counts.
    changed = np.flatnonzero(area)
    middles, each = points[faces[changed]].mean(1), spread[faces[changed]]
    wide = np.max([np.abs(p - q).max(1) for p, q in ((a, b), (b, c), (c, a))], axis=0)[changed]
    look = (wide > np.ptp(points[faces[changed]].reshape(-1, 3), axis=0).max() / 256) | (each.min(1) <= threshold)
    between = each.mean(1)
    between[look] = far(middles[look])
    np.maximum.at(spread, faces[changed[look]], between[look, None])
    sites = np.concatenate([middles, points[vertices], inside])
    area = np.concatenate([weights[changed], np.zeros(len(vertices)), weights[ids]])
    distances = np.concatenate([between, corners, far(inside)])
    if not np.isfinite(distances).all():
        raise Problem("no nearest triangle found. Check for collapsed faces")

    def nearest(point):
        found = tree.find_nearest(np.asarray(point) - origin)
        return origin + np.array(found[0]), found[3], found[2]

    def hides(point, way):
        way = np.asarray(way, float)
        return tree.ray_cast(np.asarray(point) - origin + way * 1e-3 * np.ptp(other, axis=0).max(), way)[0] is not None

    i = ties.highest(distances, 1e-6)
    keep = distances > threshold
    return Side(sites[keep], distances[keep], area[keep], total, (distances[i], sites[i], nearest(sites[i])[0]), spread, nearest, hides)


def finer(points, faces, side, most):
    """The surface of a version with every wide face that changed cut into pieces, and how far off each point is. Or a whole side of a box would look as if it had moved as far as its corners did."""
    far = side.spread.copy()
    corners = points[faces]
    wide = np.linalg.norm(corners - np.roll(corners, -1, 1), axis=2).max(1)
    split = (wide > most) & (far[faces] > 0).any(1)
    if not split.any():
        return points, faces, far
    made, done, left = [points], [faces[~split]], faces[split]
    again = [np.unique(left)]
    count = len(points)
    while len(left):
        corners = np.concatenate(made)[left]
        long = np.linalg.norm(corners - np.roll(corners, -1, 1), axis=2)
        at, each = long.argmax(1), np.arange(len(left))
        keep = long[each, at] <= most
        done.append(left[keep])
        at, left, corners = at[~keep], left[~keep], corners[~keep]
        each = np.arange(len(left))
        a, b, c = (left[each, (at + k) % 3] for k in range(3))
        made.append((corners[each, at] + corners[each, (at + 1) % 3]) / 2)  # halfway along its longest edge
        half = count + each
        again.append(half)
        count += len(left)
        left = np.concatenate([np.column_stack([a, half, c]), np.column_stack([half, b, c])])
    points, again = np.concatenate(made), np.concatenate(again)
    far = np.concatenate([far, np.zeros(count - len(far))])
    far[again] = [side.nearest(p)[1] for p in points[again]]
    return points, np.concatenate(done), far


def hills(tops, edges, own=0.7):
    """A number for each cube, the same for all on one hill. Going down from the highest, two hills that meet stay two if that's lower than so much of the smaller one, and are one otherwise."""
    beside = [[] for _ in tops]
    for a, b in edges.tolist():
        beside[a].append(b)
        beside[b].append(a)
    up = np.full(len(tops), -1)

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    for i in ties.highest_first(tops).tolist():
        near = sorted({top(j) for j in beside[i] if up[j] >= 0}, key=lambda j: (-tops[j], j))
        up[i] = near[0] if near else i
        for other in near[1:]:
            if tops[i] >= own * tops[other]:
                up[other] = near[0]
    return np.array([top(i) for i in range(len(tops))])


def numbers(values):
    return ", ".join(f"{v:.7g}" for v in values)


class Step:
    def __init__(self, models, i, args):
        self.first = i
        pair, names = [(one.points, one.faces) for one in models[i:i + 2]], [one.name for one in models]
        span = max(np.ptp(points, axis=0).max() for points, _ in pair)
        self.threshold = span * 1e-6 if args.above is None else args.above
        self.sides = [sample(*pair, self.threshold), sample(*pair[::-1], self.threshold)]
        which = ties.highest([side.peak[0] for side in self.sides], 1e-6)
        a, b = i + which, i + 1 - which
        far, start, end = self.sides[which].peak
        self.peak = Place(far, start, end, [], which)
        where = f"{names[a]} ({numbers(start)}) to {names[b]} ({numbers(end)})" if far else f"{names[a]} and {names[b]}"
        say(args, "gap", f"largest sampled 3D gap {far:.6g} mm: {where}")
        for j, side in enumerate(self.sides):
            say(args, "area", f"  {names[i+j]} above {self.threshold:.6g} mm: about {side.areas.sum():.6g} mm² of {side.total:.6g} mm² ({side.areas.sum()/side.total:.3%})")
        self.points, self.distances = (
            np.concatenate([side.points for side in self.sides]), np.concatenate([side.distances for side in self.sides]))
        self.count = 0
        self.places = self.group(span / 64, args) if len(self.points) else []

    def group(self, width, args):
        """Nearby samples in touching cubes, including the far side and inside, are one place. Where several changes run into each other, each is a place that has a hill of its own. Never add the two
        surfaces' areas together."""
        cells = np.floor((self.points - self.points.min(0)) / width).astype(np.int64)
        stride = np.cumprod([1, *(cells.max(0)[:2] + 3)])
        keys, back = np.unique(cells @ stride, return_inverse=True)
        edges = []
        for offset in np.ndindex(3, 3, 3):
            delta = (np.array(offset) - 1) @ stride
            if delta > 0:
                _, left, right = np.intersect1d(keys + delta, keys, assume_unique=True, return_indices=True)
                edges.append(np.column_stack([left, right]))
        tops = np.zeros(len(keys))
        np.maximum.at(tops, back.ravel(), self.distances)
        groups = hills(tops, np.concatenate(edges))[back.ravel()]
        areas = [np.bincount(ids, side.areas, minlength=len(keys)) for ids, side in zip(np.split(groups, [len(self.sides[0].points)]), self.sides)]
        order = ties.highest_first(self.distances)
        _, first = np.unique(groups[order], return_index=True)
        peaks = order[np.sort(first)]
        self.count = len(peaks)
        say(args, "places", f"  places: {len(peaks)}, told apart from {width:.5g} mm on, areas in file order")
        places = []
        for k, i in enumerate(peaks):
            if k == 24 and not args.all_places:
                say(args, "places", f"  {len(peaks)-k} more places. --all-places lists them here")
                break
            dist, point, sizes = self.distances[i], self.points[i], [area[groups[i]] for area in areas]
            say(args, "places", f"  {k+1}. peak {dist:.5g} mm at ({numbers(point)}), about {numbers(sizes)} mm²")
            if k < 9:
                side = int(i >= len(self.sides[0].points))
                places.append(Place(dist, point, self.sides[side].nearest(point)[0], sizes, side))
        return places
