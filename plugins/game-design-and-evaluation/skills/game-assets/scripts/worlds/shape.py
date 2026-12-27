"""Shapes as plain numbers: corners, the faces between them, and notes on each corner that a material can read.

Everything a place is built from starts here, from a pane of glass to a fern with its three thousand leaflets. Shapes are joined and copied while
they're still numbers, thousands at a time, and only then handed to Blender. Lengths are in metres and z is up.
"""
import math

import bpy
import numpy as np

AROUND = 2 * math.pi


class Shape:
    """points: a row of x, y, z for each corner. faces: rows of corner numbers, in a list of (rows, which material), one entry for each number of
    sides and material. notes: a number, or three, for each corner under a name, which nodes read with t.note(name)."""

    def __init__(self, points, faces, notes=None):
        self.points = np.asarray(points, np.float32).reshape(-1, 3)
        self.faces = [(np.asarray(rows, np.int32), made_of) for rows, made_of in (faces if isinstance(faces, list) else [(faces, 0)]) if len(rows)]
        self.notes = {name: np.asarray(values, np.float32) for name, values in (notes or {}).items()}

    def moved(self, by=(0, 0, 0), turn=None, size=1.0):
        """The same shape elsewhere. turn: a 3 x 3 turn, as from turns()."""
        points = self.points * np.asarray(size, np.float32)
        return Shape((points if turn is None else points @ np.asarray(turn, np.float32).reshape(3, 3).T) + np.asarray(by, np.float32), self.faces, self.notes)

    def made_of(self, which):
        """The same shape with every face of one material."""
        return Shape(self.points, [(rows, which) for rows, _ in self.faces], self.notes)

    def noted(self, **notes):
        """The same shape with more notes. One number stands for all its corners."""
        return Shape(self.points, self.faces, {**self.notes, **{name: np.broadcast_to(np.asarray(v, np.float32), (len(self.points),) if np.ndim(v) == 0 else np.shape(v)) for name, v in notes.items()}})

    def flipped(self):
        return Shape(self.points, [(rows[:, ::-1], made_of) for rows, made_of in self.faces], self.notes)

    def copies(self, at, turn=None, size=1.0, **notes):
        """Many of it as one shape. at: a place for each. turn: a 3 x 3 turn for each. size: a number or three for each. notes: a number for each copy, for all its corners."""
        at = np.asarray(at, np.float32).reshape(-1, 3)
        n, corners = len(at), len(self.points)
        size = np.asarray(size, np.float32)
        size = np.broadcast_to(size[:, None] if size.ndim == 1 and len(size) == n and n != 3 else size, (n, 3)) if size.ndim else np.full((n, 3), size, np.float32)
        points = self.points[None] * size[:, None]
        if turn is not None:
            points = np.einsum("nij,nkj->nki", np.asarray(turn, np.float32), points)
        step = (np.arange(n, dtype=np.int32) * corners)[:, None, None]
        faces = [((rows[None] + step).reshape(-1, rows.shape[1]), made_of) for rows, made_of in self.faces]
        said = {name: np.tile(v, (n,) + (1,) * (v.ndim - 1)) for name, v in self.notes.items()}
        said |= {name: np.repeat(np.asarray(v, np.float32), corners, 0) for name, v in notes.items()}
        return Shape((points + at[:, None]).reshape(-1, 3), faces, said)

    def mesh(self, name, smooth=True, sharp=None):
        """Handed to Blender. smooth: shaded round. sharp: except where two faces meet at more than so many degrees."""
        mesh = bpy.data.meshes.new(name)
        sides = [np.full(len(rows), rows.shape[1], np.int32) for rows, _ in self.faces]
        corners = np.concatenate([rows.ravel() for rows, _ in self.faces]) if self.faces else np.empty(0, np.int32)
        counts = np.concatenate(sides) if sides else np.empty(0, np.int32)
        mesh.vertices.add(len(self.points))
        mesh.vertices.foreach_set("co", self.points.ravel())
        mesh.loops.add(len(corners))
        mesh.loops.foreach_set("vertex_index", corners)
        mesh.polygons.add(len(counts))
        mesh.polygons.foreach_set("loop_start", np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.int32) if len(counts) else counts)
        mesh.polygons.foreach_set("material_index", np.concatenate([np.full(len(rows), made_of, np.int32) for rows, made_of in self.faces]) if self.faces else counts)
        mesh.polygons.foreach_set("use_smooth", np.full(len(counts), smooth))
        for name, values in self.notes.items():
            note = mesh.attributes.new(name, "FLOAT" if values.ndim == 1 else "FLOAT_VECTOR", "POINT")
            note.data.foreach_set("value" if values.ndim == 1 else "vector", values.ravel())
        mesh.update(calc_edges=True)
        if smooth and sharp is not None:
            mesh.set_sharp_from_angle(angle=math.radians(sharp))
        return mesh


def joined(*shapes):
    """Several shapes as one. A note that only some of them have is 0 on the rest."""
    shapes = [shape for shape in shapes if len(shape.points)]
    names = {name: values.ndim for shape in shapes for name, values in shape.notes.items()}
    first, faces = 0, {}
    for shape in shapes:
        for rows, made_of in shape.faces:
            faces.setdefault((rows.shape[1], made_of), []).append(rows + first)
        first += len(shape.points)
    notes = {name: np.concatenate([shape.notes.get(name, np.zeros((len(shape.points),) + (3,) * (many - 1), np.float32)) for shape in shapes]) for name, many in names.items()}
    return Shape(np.concatenate([shape.points for shape in shapes]) if shapes else [], [(np.concatenate(rows), made_of) for (_, made_of), rows in faces.items()], notes)


def turns(yaw=0.0, pitch=0.0, roll=0.0):
    """A 3 x 3 turn for each entry, in radians: first rolled round y, then pitched round x, then turned round z."""
    yaw, pitch, roll = np.broadcast_arrays(*(np.atleast_1d(np.asarray(v, np.float32)) for v in (yaw, pitch, roll)))
    (cy, sy), (cp, sp), (cr, sr) = ((np.cos(v), np.sin(v)) for v in (yaw, pitch, roll))
    rows = [cy * cr - sy * sp * sr, -sy * cp, cy * sr + sy * sp * cr, sy * cr + cy * sp * sr, cy * cp, sy * sr - cy * sp * cr, -cp * sr, sp, cp * cr]
    return np.stack(rows, -1).reshape(-1, 3, 3)


def pointing(ways, yaw=0.0):
    """A turn for each direction that takes z to it, after a turn of its own round z."""
    z = np.asarray(ways, np.float32).reshape(-1, 3)
    z = z / np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-9)
    side = np.where(np.abs(z[:, 2:]) > 0.999, [[1.0, 0, 0]], np.cross([[0, 0, 1.0]], z))
    x = side / np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    y = np.cross(z, x)
    return np.stack([x, y, z], -1) @ turns(np.broadcast_to(np.asarray(yaw, np.float32), len(z)))


def grid(across, along, closed=False):
    """Faces of four between neighbours in a sheet of `along` rows of `across` corners. closed: each row runs back into its own beginning."""
    a = np.arange(across if closed else across - 1)
    b = (a + 1) % across
    row = (np.arange(along - 1) * across)[:, None]
    return np.stack([row + a, row + b, row + across + b, row + across + a], -1).reshape(-1, 4)


def disc(rings, spokes, middle=(0.0, 0.0)):
    """A flat round floor. rings: how far out each ring of corners is, from the first to the last. spokes: how many, or the angle of each."""
    turn = np.asarray(spokes) if np.ndim(spokes) else np.arange(spokes) / spokes * AROUND
    spokes = len(turn)
    far = np.asarray(rings, np.float32)[:, None]
    points = np.stack([far * np.cos(turn) + middle[0], far * np.sin(turn) + middle[1], np.zeros((len(rings), spokes))], -1).reshape(-1, 3)
    hub = np.array([[*middle, 0.0]])
    fan = np.stack([np.arange(spokes), np.roll(np.arange(spokes), -1), np.full(spokes, len(points))], -1)
    return Shape(np.concatenate([points, hub]), [(grid(spokes, len(rings), closed=True)[:, ::-1], 0), (fan, 0)])


def frames(path):
    """Along, side and up for every point of a path, turning as little as they can from one to the next."""
    path = np.asarray(path, np.float32)
    along = np.gradient(path, axis=0)
    along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
    side = np.empty_like(along)
    first = np.cross(along[0], [0, 0, 1.0] if abs(along[0][2]) < 0.9 else [0, 1.0, 0])
    side[0] = first / np.linalg.norm(first)
    for i in range(1, len(path)):
        now = side[i - 1] - along[i] * (side[i - 1] @ along[i])
        side[i] = now / max(np.linalg.norm(now), 1e-9)
    return along, side, np.cross(side, along)


def tube(path, thick, sides=8, ends=True):
    """A pipe, a cable, a stem or a trunk along a path. thick: its radius, one for all or one for each point. Notes: 'along' in metres and 'round' from 0 to 1."""
    path = np.asarray(path, np.float32)
    _, side, up = frames(path)
    turn = np.arange(sides) / sides * AROUND
    thick = np.broadcast_to(np.asarray(thick, np.float32), len(path))[:, None, None]
    points = path[:, None] + thick * (np.cos(turn)[None, :, None] * side[:, None] + np.sin(turn)[None, :, None] * up[:, None])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    faces = [(grid(sides, len(path), closed=True)[:, ::-1], 0)]
    if ends:
        faces += [(np.arange(sides)[None], 0), (np.arange(sides)[None, ::-1] + (len(path) - 1) * sides, 0)]
    return Shape(points.reshape(-1, 3), faces, dict(along=np.repeat(far, sides), round=np.tile(turn / AROUND, len(path))))


def lathe(outline, sides=32):
    """Anything turned on a lathe, from an outline of (distance from the middle, height) from its foot to its top."""
    outline = np.asarray(outline, np.float32)
    turn = np.arange(sides) / sides * AROUND
    far, high = outline[:, :1], outline[:, 1:]
    points = np.stack([far * np.cos(turn), far * np.sin(turn), np.broadcast_to(high, (len(outline), sides))], -1).reshape(-1, 3)
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(outline, axis=0), axis=1))])
    faces = [(grid(sides, len(outline), closed=True), 0)]
    faces += [(np.arange(sides)[None, ::-1], 0)] if outline[0, 0] > 1e-6 else []
    faces += [(np.arange(sides)[None] + (len(outline) - 1) * sides, 0)] if outline[-1, 0] > 1e-6 else []
    return Shape(points, faces, dict(along=np.repeat(long, sides), round=np.tile(turn / AROUND, len(outline))))


def ball(size=1.0, sides=24, rings=12):
    """A ball round its own middle. size: its radius, or three."""
    lift = np.linspace(-math.pi / 2, math.pi / 2, rings + 1)
    shape = lathe(np.stack([np.maximum(np.cos(lift), 0), np.sin(lift)], -1), sides)
    return Shape(shape.points * np.asarray(size, np.float32), shape.faces, shape.notes)


def block(size, edge=0.0):
    """A box round its own middle. edge: how much of its edges is cut away, which is what catches the light."""
    half = np.asarray(size, np.float32) / 2
    signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], np.float32)
    if not edge:
        quads = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
        return outward(Shape(signs * half, np.array(quads)))
    edge = min(edge, half.min() * 0.99)
    points = np.repeat(signs * half, 3, 0)  # three corners where there was one, each on one of the three faces that met there
    for axis in range(3):
        others = [a for a in range(3) if a != axis]
        points[axis::3, others[0]] -= signs[:, others[0]] * edge
        points[axis::3, others[1]] -= signs[:, others[1]] * edge
    at = lambda corner, axis: corner * 3 + axis
    quads, thirds = [], []
    for axis in range(3):
        b, c = [a for a in range(3) if a != axis]
        for sign in (0, 1):
            ring = [next(i for i, s in enumerate(signs) if (s[axis] > 0) == sign and s[b] == p and s[c] == q) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            quads.append([at(i, axis) for i in ring])
    for axis in range(3):
        b, c = [a for a in range(3) if a != axis]
        for p in (-1, 1):
            for q in (-1, 1):
                low, high = (next(i for i, s in enumerate(signs) if s[axis] == e and s[b] == p and s[c] == q) for e in (-1, 1))
                quads.append([at(low, b), at(high, b), at(high, c), at(low, c)])
    for i in range(8):
        thirds.append([at(i, 0), at(i, 1), at(i, 2)])
    return outward(Shape(points, [(np.array(quads), 0), (np.array(thirds), 0)]))


def outward(shape):
    """Every face turned to look away from the middle, which is right for anything without hollows."""
    middle, faces = shape.points.mean(0), []
    for rows, made_of in shape.faces:
        a, b, c = (shape.points[rows[:, i]] for i in range(3))
        inside = np.einsum("ij,ij->i", np.cross(b - a, c - a), shape.points[rows].mean(1) - middle) < 0
        rows = rows.copy()
        rows[inside] = rows[inside, ::-1]
        faces.append((rows, made_of))
    return Shape(shape.points, faces, shape.notes)


def plate(outline, thick, edge=0.0):
    """A flat shape cut out of a board, from its outline of (x, y) anticlockwise. It stands on the floor and is `thick` high, with its upper edge cut away by `edge`."""
    outline = np.asarray(outline, np.float32)
    n = len(outline)
    layers = [(outline, 0.0), (outline, thick - edge)] + ([(shrunk(outline, edge), thick)] if edge else [])
    points = np.concatenate([np.column_stack([line, np.full(n, high)]) for line, high in layers])
    return Shape(points, [(grid(n, len(layers), closed=True), 0), (np.arange(n)[None, ::-1], 0), (np.arange(n)[None] + n * (len(layers) - 1), 0)])


def shrunk(outline, by):
    """An outline drawn in by so much on every side."""
    outline = np.asarray(outline, np.float32)
    along = np.roll(outline, -1, 0) - outline
    along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
    inward = np.column_stack([-along[:, 1], along[:, 0]])
    both = inward + np.roll(inward, 1, 0)
    return outline + both / np.maximum((both**2).sum(1, keepdims=True), 0.2) * 2 * by


def smooth(points, steps):
    """A path through points without corners."""
    points = np.asarray(points, np.float32)
    ends = np.concatenate([2 * points[:1] - points[1:2], points, 2 * points[-1:] - points[-2:-1]])
    at = np.linspace(0, len(points) - 1, steps)
    i = np.minimum(at.astype(int), len(points) - 2)
    t = (at - i)[:, None]
    a, b, c, d = (ends[i + k] for k in range(4))
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
