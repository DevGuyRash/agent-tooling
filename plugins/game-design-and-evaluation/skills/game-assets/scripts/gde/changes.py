"""Where neighbouring versions differ. Distances and areas are in world mm and mm²."""
from typing import NamedTuple

from mathutils.bvhtree import BVHTree
import numpy as np

import measure
from measure import Problem
import ties


class Side(NamedTuple):
    points: np.ndarray
    distances: np.ndarray
    areas: np.ndarray
    total: float
    peak: tuple


def sample(source, target, threshold):
    """One centre per triangle and extra samples by area, so even a hole in a large face can show. Corners count for distance alone."""
    points, faces = source
    other, triangles = target
    a, b, c = (points[faces[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    total = area.sum()
    if not total:
        raise Problem("no surface area to compare")
    vertices = np.unique(faces)
    if np.array_equal(faces, triangles) and points.shape == other.shape:
        # Every point of an unchanged triangle has an exact match, however the rest moved.
        moved = np.any(points != other, axis=1)
        vertices = vertices[moved[vertices]]
        area = area * moved[faces].any(1)
    if not area.any():
        return Side(points[:0], area[:0], area[:0], total, (0, points[0], points[0]))
    cumulative = area.cumsum()
    # Even steps across the area, with two irrational rotations inside each triangle.
    # Random clusters otherwise leave apparent holes and split a single changed face.
    sequence = np.arange(65536) + .5
    ids = cumulative.searchsorted(sequence * (cumulative[-1] / len(sequence)), side="right")
    u, v = np.sort((sequence[:, None] * np.sqrt([2, 3])) % 1, axis=1).T[:, :, None]
    inside = u * a[ids] + (v - u) * b[ids] + (1 - v) * c[ids]
    weights = area / (1 + np.bincount(ids, minlength=len(area)))
    sites = np.concatenate([points[faces[area > 0]].mean(1), points[vertices], inside])
    area = np.concatenate([weights[area > 0], np.zeros(len(vertices)), weights[ids]])
    origin = (other.min(0) + other.max(0)) / 2
    tree = BVHTree.FromPolygons((other - origin).tolist(), triangles.tolist(), all_triangles=True)
    distances = np.fromiter((tree.find_nearest(p)[3] for p in sites - origin), float, count=len(sites))
    if not np.isfinite(distances).all():
        raise Problem("no nearest triangle found. Check for collapsed faces")
    i = ties.highest(distances, 1e-6)
    end = origin + tree.find_nearest(sites[i] - origin)[0]
    keep = distances > threshold
    return Side(sites[keep], distances[keep], area[keep], total, (distances[i], sites[i], end))


def numbers(values):
    return ", ".join(f"{v:.7g}" for v in values)


class Step:
    def __init__(self, models, names, i, args):
        self.first = i
        pair = models[i:i + 2]
        span = max(np.ptp(points, axis=0).max() for points, _ in pair)
        self.threshold = span * 1e-6 if args.above is None else args.above
        self.sides = [sample(*pair, self.threshold), sample(*pair[::-1], self.threshold)]
        which = ties.highest([side.peak[0] for side in self.sides], 1e-6)
        a, b = i + which, i + 1 - which
        far, start, end = self.sides[which].peak
        self.peak = far, start, end, a, b
        where = f"{names[a]} ({numbers(start)}) to {names[b]} ({numbers(end)})" if far else f"{names[a]} and {names[b]}"
        print(f"largest sampled 3D gap {far:.6g} mm: {where}")
        for j, side in enumerate(self.sides):
            print(f"  {names[i+j]} above {self.threshold:.6g} mm: about {side.areas.sum():.6g} mm² of {side.total:.6g} mm² ({side.areas.sum()/side.total:.3%})")
        self.points, self.distances = (
            np.concatenate([side.points for side in self.sides]), np.concatenate([side.distances for side in self.sides]))
        self.count = 0
        self.places = self.group(span / 64, args.all_places) if len(self.points) else []

    def group(self, width, all_places):
        """Group nearby samples in touching cubes, including the far side and inside. Never add the two surfaces' areas together."""
        cells = np.floor((self.points - self.points.min(0)) / width).astype(np.int64)
        stride = np.cumprod([1, *(cells.max(0)[:2] + 3)])
        keys, back = np.unique(cells @ stride, return_inverse=True)
        edges = []
        for offset in np.ndindex(3, 3, 3):
            delta = (np.array(offset) - 1) @ stride
            if delta > 0:
                _, left, right = np.intersect1d(keys + delta, keys, assume_unique=True, return_indices=True)
                edges.append(np.column_stack([left, right]))
        groups = measure.connected(len(keys), *edges)[back.ravel()]
        areas = [np.bincount(ids, side.areas, minlength=len(keys)) for ids, side in zip(np.split(groups, [len(self.sides[0].points)]), self.sides)]
        order = ties.highest_first(self.distances)
        _, first = np.unique(groups[order], return_index=True)
        peaks = order[np.sort(first)]
        self.count = len(peaks)
        print(f"  places: {len(peaks)} (touching {width:.5g} mm cubes), areas in file order")
        places = []
        for k, i in enumerate(peaks):
            if k == 24 and not all_places:
                print(f"  {len(peaks)-k} more places on the maps. --all-places lists them here")
                break
            dist, point, sizes = self.distances[i], self.points[i], [area[groups[i]] for area in areas]
            print(f"  {k+1}. peak {dist:.5g} mm at ({numbers(point)}), about {numbers(sizes)} mm²")
            if k < 5:
                places.append((dist, point, sizes))
        return places
