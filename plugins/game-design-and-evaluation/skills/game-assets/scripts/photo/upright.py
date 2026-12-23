"""Which side of a model belongs on top. Some kinds of file, such as .obj, don't say which way is up, and then a model can come out lying on its back. It's shown the way it comes unless
somebody says otherwise, since a guess that's wrong would be worse. Plain Python, but for better()."""
import math

SIDES = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (1, 0, 0), "right": (-1, 0, 0), "below": (0, 0, -1)}  # which way each of them faces in Blender. Left and right are the model's own
SILENT = ".obj", ".ply", ".stl"  # kinds of file that don't say which way is up


def turn(side):
    """How a model has to be turned for this side of it to come out on top: round which line, and by how many degrees."""
    x, y, z = SIDES[side]
    return ((0, 1, 0), 180) if z else ((y, -x, 0), 90)


def rooted(told, side):
    """What a game file says of itself, once all of it hangs on one thing more that turns it. In such a file y is up, and z comes toward whoever looks."""
    (x, y, z), angle = turn(side)
    half, scene = math.radians(angle / 2), told["scenes"][told.get("scene", 0)]
    told["nodes"].append(dict(name="turned", children=scene["nodes"], rotation=[value * math.sin(half) for value in (x, z, -y)] + [math.cos(half)]))
    scene["nodes"] = [len(told["nodes"]) - 1]
    return told


def better(points, corners):
    """Which side would come out on top if it stood on the one that's flat to stand on, or nothing where it stands about as well as it can. For that, what it rests on now has to be poor:
    a line or a few spots near the middle, as of something that fell over. points, corners: its triangles, as arrays."""
    from mathutils.geometry import convex_hull_2d
    import numpy as np

    import ties

    a, b, c = (points[corners[:, i]] for i in range(3))
    across = np.cross(b - a, c - a)
    wide = np.linalg.norm(across, axis=1) / 2
    facing, near = across / np.maximum(2 * wide, 1e-30)[:, None], 0.003 * np.linalg.norm(np.ptp(points, 0))

    def footing(top):
        """What it has to stand on with this side on top, as shares of the room it takes up there: how much of that is flat ground, and how much what touches the ground goes round."""
        up = np.array(top, float)
        flat = np.flatnonzero((np.abs(facing @ up) > 0.95) & ((points @ up)[corners] < (points @ up).min() + near).all(1))
        level = points[:, np.flatnonzero(up == 0)]
        room = float(np.prod(np.ptp(level, 0)))
        if not len(flat) or not room:
            return 0.0, 0.0
        spots = level[np.unique(corners[flat])]
        x, y = spots[convex_hull_2d(spots.tolist())].T
        return float(wide[flat].sum()) / room, float(abs(x @ np.roll(y, 1) - y @ np.roll(x, 1))) / 2 / room

    flat, goes_round = footing((0, 0, 1))
    others = {side: footing(way) for side, way in SIDES.items()}
    best = ties.best(others, lambda side: min(others[side]))
    return best if goes_round < 0.3 < others[best][1] and others[best][0] > max(0.1, flat / 0.3) else ""
