"""Air along parallel lines through two parts, and the depth of either surface inside the other."""
from bisect import bisect_right

import numpy as np

from gde.changes import numbers
from gde.nearest import Surface
from gde.sections import frame, unit
import measure
from measure import Problem
from neighbours import Groups, allowance
import ties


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

    # Odd so the centre itself is measured, for instance at the pole of a ball.
    count = 129
    spacing = (high - low) / count
    places = low + (np.indices((count, count)).reshape(2, -1).T + .5) * spacing
    return centre + places @ axes - reach * direction, spacing, reach * 1e-6


def trace(starts, direction, step, left, right, closed_a, closed_b, tolerance):
    """Keep the facing point on the first part, but check for buried surfaces in both directions."""
    gaps, buried, skipped, overlaps = [], [[], []], 0, []
    for start in starts:
        x, y = [crossings(s, start, direction, step) for s in (left, right)]
        if not x or not y:
            continue
        if (closed_a and len(x) % 2) or (closed_b and len(y) % 2):
            skipped += 1  # a grazing line or two crossings too close to resolve
            continue
        # A line may cross several layers. Count air only at the closest meeting on it.
        gap, at, _ = ties.best(((abs(i - j), i, j) for i in x for j in y), key=lambda one: -one[0])
        inside = False
        if closed_a and closed_b:  # coincident ends can enclose shared solid with no buried endpoint
            for lo, hi in zip(x[::2], x[1::2]):
                for bottom, top in zip(y[::2], y[1::2]):
                    first, last = max(lo, bottom), min(hi, top)
                    if last - first > tolerance:
                        overlaps.append((last - first, start + first * direction))
                        inside = True
        for k, (own, other, solid) in enumerate(((x, y, closed_b), (y, x, closed_a))):
            if solid:
                for h in own:
                    i = bisect_right(other, h)
                    if i % 2 and other[i - 1] + tolerance < h < other[i] - tolerance:
                        buried[k].append(start + h * direction)
                        inside = True
        gaps.append((start + at * direction, gap > tolerance and not inside, inside))
    if not gaps:
        raise Problem("no resolved lines through both parts. Try another --plane direction")
    return gaps, buried, skipped, overlaps


def clearance(gaps, right, tolerance, contact_limit):
    # A slanted or curved joint can look much wider along the line than it really is.
    points, air, inside = map(np.asarray, zip(*gaps))
    distances = np.zeros(len(gaps))
    ends = np.zeros_like(points)
    if air.any():
        ends[air], distances[air], _ = right.find(points[air])
        distances[distances <= tolerance] = 0
    contact = np.count_nonzero((distances <= contact_limit) & ~inside)
    return points, ends, distances, contact


def report(parts, names, plane):
    groups = Groups(parts)
    (a, left, closed_a), (b, right, closed_b) = [object_surface(parts, groups, name) for name in names]
    if a is b:
        raise Problem("--between needs two different objects")
    direction = unit(np.asarray(plane[0])) if plane else np.eye(3)[ties.highest(abs(right.origin - left.origin))]
    starts, spacing, step = grid(left, right, direction)
    smaller = min(np.linalg.norm(np.ptp(s.points, axis=0)) for s in (left, right))
    extent = max(np.abs(s.points + s.origin).max() for s in (left, right))
    tolerance = max(step, allowance(0, extent))
    contact_limit = max(tolerance, allowance(smaller, extent))
    gaps, buried, skipped, overlaps = trace(starts, direction, step, left, right, closed_a, closed_b, tolerance)
    points, ends, distances, contact = clearance(gaps, right, tolerance, contact_limit)
    print(f"{a.name} to {b.name} along ({numbers(direction)}), spacing {numbers(spacing)} mm, {len(gaps)} lines, {skipped} unresolved")
    print(f"contact {100*contact/len(gaps):.4g}% ({contact}) within {contact_limit:.5g} mm")
    i = ties.highest(distances, 1e-6)
    median, high = np.percentile(distances, [50, 95])
    print(f"gap median, p95 {median:.6g}, {high:.6g} mm, largest gap {distances.max():.6g} mm" +
          (f" at ({numbers(points[i])}) to ({numbers(ends[i])})" if distances[i] else ""))
    if overlaps:
        thick, point = ties.best(overlaps, key=lambda one: one[0])
        print(f"longest shared solid along a line {thick:.6g} mm from ({numbers(point)})")
    for part, closed in ((a, closed_a), (b, closed_b)):
        if not closed:
            print(f"{part.name} is open or non-manifold. No inside measured for it")
    if not (closed_a or closed_b):
        return
    peaks = []
    for points, target, name in ((buried[0], right, b.name), (buried[1], left, a.name)):
        if points:
            near, depth, _ = target.find(points)
            i = ties.highest(depth, 1e-6)
            peaks.append((depth[i], points[i], near[i], name))
    if peaks:
        depth, point, near, name = ties.best(peaks, key=lambda one: one[0])
        print(f"deepest inside {depth:.6g} mm at ({numbers(point)}), nearest {name} ({numbers(near)})")
    else:
        print("deepest inside 0 mm for " + " and ".join(part.name for part, closed in ((a, closed_a), (b, closed_b)) if closed))
