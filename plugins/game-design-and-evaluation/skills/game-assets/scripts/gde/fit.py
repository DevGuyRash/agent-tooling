"""Air along parallel lines through two parts, and the depth of either surface inside the other."""
from __future__ import annotations

from bisect import bisect_right
from typing import NamedTuple

import numpy as np

from gde.changes import numbers
from gde.nearest import Surface
from gde.sections import frame, unit
import measure
from measure import Problem
from neighbours import Groups, allowance
import ties

COUNT = 129  # lines each way. Odd, so that the centre itself is measured, for instance at the pole of a ball


class Joint(NamedTuple):
    """How two parts meet. Lengths in mm."""

    parts: tuple  # the two of them
    surfaces: tuple
    closed: tuple  # whether each has an inside
    direction: np.ndarray
    low: np.ndarray  # where the lines begin, to the right and up on a plane that they stand on, as sections.frame gives it
    spacing: np.ndarray
    lines: np.ndarray  # the number of each line that meets both, counted upwards and then to the right
    points: np.ndarray  # on the first part, where the line comes nearest to the second
    ends: np.ndarray
    gaps: np.ndarray
    inside: np.ndarray  # whether they share any room there
    shared: np.ndarray  # and how much of the line lies in both
    limit: float  # what still counts as touching
    unresolved: int
    hidden: int  # lines left out because solid lies between the nearest places
    overlap: tuple | None  # how long the longest shared stretch is, and where it begins
    deepest: tuple | None  # how deep, where, the nearest place on the other and that one's name


def object_surface(parts, groups, name):
    ids = groups.resolve(name, "--between")
    if len(ids) != 1:
        raise Problem(f"{name!r} selects several objects. Give one name or @number")
    part = parts[next(iter(ids)) - 1]
    low, high = measure.bounds([part])
    mesh = measure.Surface([part], np.linalg.norm(high - low))
    if not mesh.area.any():
        raise Problem(f"{name!r} has no surface area")
    vertices, faces = np.unique(mesh.corners, return_inverse=True)
    return part, Surface(mesh.points[vertices] * 1000, faces.reshape(-1, 3)), bool((mesh.edges[2] == 2).all())


def crossings(surface, start, direction, step):
    """Heights in order. Step past the face just hit, including the other half of a split quad."""
    heights = []
    origin = start - surface.origin
    offset = 0.
    while True:
        hit, _, _, distance = surface.tree.ray_cast(origin + offset * direction, direction)
        if hit is None:
            return heights
        heights.append(offset + distance)
        offset += distance + step


def grid(left, right, direction):
    axes = frame(direction)[:2]
    # The common footprint, in a frame near the parts even far from world zero.
    centre = (left.origin + right.origin) / 2
    bounds = []
    for surface in left, right:
        flat = (surface.points + (surface.origin - centre)) @ axes.T
        bounds.append((flat.min(0), flat.max(0)))
    low, high = np.max([lo for lo, _ in bounds], axis=0), np.min([hi for _, hi in bounds], axis=0)
    if (high <= low).any():
        raise Problem("no common footprint. Try another --plane direction")
    width = max(left.size, right.size)
    reach = 2 * width + np.linalg.norm(left.origin - right.origin)

    spacing = (high - low) / COUNT
    places = low + (np.indices((COUNT, COUNT)).reshape(2, -1).T + .5) * spacing
    return centre + places @ axes - reach * direction, low + axes @ centre, spacing, reach * 1e-6


def trace(starts, direction, step, left, right, closed_a, closed_b, tolerance):
    """Keep the facing point on the first part, but check for buried surfaces in both directions."""
    gaps, buried, skipped, overlaps = [], [[], []], 0, []
    for line, start in enumerate(starts):
        x, y = [crossings(s, start, direction, step) for s in (left, right)]
        if not x or not y:
            continue
        if (closed_a and len(x) % 2) or (closed_b and len(y) % 2):
            skipped += 1  # a grazing line or two crossings too close to resolve
            continue
        # A line may cross several layers. Count air only at the closest meeting on it.
        gap, at, _ = ties.best(((abs(i - j), i, j) for i in x for j in y), key=lambda one: -one[0])
        inside, most = False, 0.
        if closed_a and closed_b:  # coincident ends can enclose shared solid with no buried endpoint
            for lo, hi in zip(x[::2], x[1::2]):
                for bottom, top in zip(y[::2], y[1::2]):
                    first, last = max(lo, bottom), min(hi, top)
                    if last - first > tolerance:
                        overlaps.append((last - first, start + first * direction))
                        inside, most = True, max(most, last - first)
        for k, (own, other, solid) in enumerate(((x, y, closed_b), (y, x, closed_a))):
            if solid:
                for h in own:
                    i = bisect_right(other, h)
                    if i % 2 and other[i - 1] + tolerance < h < other[i] - tolerance:
                        buried[k].append(start + h * direction)
                        inside = True
        gaps.append((start + at * direction, gap > tolerance and not inside, inside, most, line))
    if not gaps:
        raise Problem("no resolved lines through both parts. Try another --plane direction")
    return gaps, buried, skipped, overlaps


def clearance(gaps, left, right, closed, direction, step, tolerance):
    """How far apart they are on each line, and how many lines are left out. A slanted or curved joint can look much wider along the line than it really is, so the nearest place on the other part counts.
    Where the way there leads through solid, the two don't face each other, and no number would say how far apart they are."""
    points, air, inside, shared, lines = map(np.asarray, zip(*gaps))
    distances, ends, faces = np.zeros(len(gaps)), np.zeros_like(points), np.ones(len(gaps), bool)
    if air.any():
        ends[air], distances[air], _ = right.find(points[air])
        distances[distances <= tolerance] = 0
    for i in np.flatnonzero(distances):
        faces[i] = not any(solid and len(crossings(part, points[i] + (ends[i] - points[i]) * share, direction, step)) % 2 for part, solid in zip((left, right), closed) for share in (.25, .5, .75))
    if not faces.any():
        raise Problem("the two face each other on no line. Try another --plane direction")
    return *(one[faces] for one in (points, ends, distances, inside, shared, lines)), int((~faces).sum())


def measured(parts, names, plane):
    groups = Groups(parts)
    (a, left, closed_a), (b, right, closed_b) = [object_surface(parts, groups, name) for name in names]
    if a is b:
        raise Problem("--between needs two different objects")
    direction = unit(np.asarray(plane[0])) if plane else np.eye(3)[ties.highest(abs(right.origin - left.origin))]
    starts, low, spacing, step = grid(left, right, direction)
    smaller = min(np.linalg.norm(np.ptp(s.points, axis=0)) for s in (left, right))
    extent = max(np.abs(s.points + s.origin).max() for s in (left, right))
    tolerance = max(step, allowance(0, extent))
    gaps, buried, skipped, overlaps = trace(starts, direction, step, left, right, closed_a, closed_b, tolerance)
    points, ends, distances, inside, shared, lines, hidden = clearance(gaps, left, right, (closed_a, closed_b), direction, step, tolerance)
    peaks = []
    for some, target, name in ((buried[0], right, b.name), (buried[1], left, a.name)):
        if some:
            near, depth, _ = target.find(some)
            i = ties.highest(depth, 1e-6)
            peaks.append((depth[i], some[i], near[i], name))
    return Joint((a, b), (left, right), (closed_a, closed_b), direction, low, spacing, lines, points, ends, distances, inside, shared, max(tolerance, allowance(smaller, extent)), skipped, hidden,
                 ties.best(overlaps, key=lambda one: one[0]) if overlaps else None, ties.best(peaks, key=lambda one: one[0]) if peaks else None)


def touches(joint):
    return (joint.gaps <= joint.limit) & ~joint.inside


def say(joint):
    a, b = joint.parts
    contact, many = np.count_nonzero(touches(joint)), len(joint.lines)
    print(f"{a.name} to {b.name} along ({numbers(joint.direction)}), spacing {numbers(joint.spacing)} mm, {many} lines, {joint.unresolved} unresolved")
    print(f"contact {100*contact/many:.4g}% ({contact}) within {joint.limit:.5g} mm")
    i = ties.highest(joint.gaps, 1e-6)
    median, high = np.percentile(joint.gaps, [50, 95])
    print(f"gap median, p95 {median:.6g}, {high:.6g} mm, largest gap {joint.gaps.max():.6g} mm" +
          (f" at ({numbers(joint.points[i])}) to ({numbers(joint.ends[i])})" if joint.gaps[i] else ""))
    if joint.overlap:
        thick, point = joint.overlap
        print(f"longest shared solid along a line {thick:.6g} mm from ({numbers(point)})")
    if joint.hidden:
        print(f"{joint.hidden} lines left out, where the nearest way to the other part leads through solid")
    for part, closed in zip(joint.parts, joint.closed):
        if not closed:
            print(f"{part.name} is open or non-manifold. No inside measured for it")
    if joint.deepest:
        depth, point, near, name = joint.deepest
        print(f"deepest inside {depth:.6g} mm at ({numbers(point)}), nearest {name} ({numbers(near)})")
    elif any(joint.closed):
        print("deepest inside 0 mm for " + " and ".join(part.name for part, closed in zip(joint.parts, joint.closed) if closed))
