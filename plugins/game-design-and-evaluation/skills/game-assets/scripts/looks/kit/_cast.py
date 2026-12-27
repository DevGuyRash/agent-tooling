"""Casts a model as a plastic kit: its real pieces on one frame, all at one scale. Runs inside Blender."""
import math

import bpy
from mathutils import Matrix, Vector
import numpy as np

from looks import colour
from looks.drawing import bench as b
from looks.drawing import dots as d
from paper.paint import load
import studio
import ties

MOST = 34  # how many different pieces go on a frame: few enough that anybody can tell what each is
BAR, GATE, ROOM = 0.0155, 0.0052, 0.017  # how thick the frame is, how thick what holds a piece, and how much room there is round one, for a frame 1 wide
LENS = 120  # millimetres: long enough that the frame stays flat behind what stands in front of it
SAMPLES = {"draft": (24, 8), "good": (112, 28), "best": (320, 64)}  # on a graphics card and on a processor
SIDES = (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)


# --- its pieces --------------------------------------------------------------------------------------------------------------------------


def castings(opened):
    """What a page can say about its pieces: how many there are, how many go on the frame, and how many it takes for most of what anybody sees of it."""
    surface = opened.subject.surface
    piece, area = _split(surface)
    share = np.cumsum(np.sort(area)[::-1]) / max(area.sum(), 1e-12)
    return dict(many=int((area > 0).sum()), shown=int(sum(many for _, many in _kinds(surface, piece, area))), steps=[int(np.searchsorted(share, much)) + 1 for much in (0.5, 0.8, 0.95)])


def _split(surface):
    """Which piece each triangle belongs to, counted from the one with most surface, and how much surface each has. A model that somebody built out of parts which move by themselves
    comes in those, and any other in whatever hangs together. The shell of an outline that's drawn around it is no piece, and its triangles get -1."""
    parts = np.bincount(surface.origin[~surface.ink], surface.area[~surface.ink], len(surface.parts))
    by = surface.origin if 8 <= (parts > 0).sum() <= 3 * MOST and parts.max() < 0.62 * parts.sum() else surface.shell
    area = np.bincount(by[~surface.ink], surface.area[~surface.ink], by.max() + 1)
    order = ties.highest_first(area)
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    return np.where(surface.ink, -1, rank[by]), area[order]


def _kinds(surface, piece, area):
    """The different pieces that go on the frame, each as (which one, how many there are of it). The largest ones do, and of two about as large the one that has more to it than a plain
    board. Two are the same where they've as many triangles, as much surface and reach as far from their middle, however they lie."""
    mine, n = piece >= 0, len(area)
    many = np.bincount(piece[mine], minlength=n)
    middles, sizes = surface.points[surface.corners[mine]].mean(1), surface.area[mine]
    mean = lambda value: np.bincount(piece[mine], value * sizes, n) / np.maximum(area, 1e-12)
    middle = np.stack([mean(middles[:, k]) for k in range(3)], 1)
    reach = np.sqrt(mean(((middles - middle[piece[mine]]) ** 2).sum(1)))
    found = {}
    for i in ties.highest_first(area * np.maximum(many, 1) ** 0.4):
        if area[i] > 0:
            like = int(many[i]), round(math.log(area[i]) / 0.05), round(math.log(max(reach[i], 1e-9)) / 0.05)
            if like in found:
                found[like][1] += 1
            elif len(found) < MOST:
                found[like] = [int(i), 1]
    return [tuple(one) for one in found.values()]


def _shown(surface):
    """The pieces that go on the frame, each as its corners, its triangles and what stands on its tab: its place among all of them by size, which is when the instructions ask for it, and
    how often it's there."""
    piece, area = _split(surface)
    faces = np.argsort(piece, kind="stable")
    begins = np.searchsorted(piece[faces], np.arange(len(area) + 1))
    for i, many in _kinds(surface, piece, area):
        used, triangles = np.unique(surface.corners[faces[begins[i] : begins[i + 1]]], return_inverse=True)
        yield surface.points[used].astype(np.float64), triangles.reshape(-1, 3), f"{i + 1}" + (f" ×{many}" if many > 1 else "")


def _halved(points, triangles, _):
    """A piece that's all there is of a model comes in two halves, the way kits do it, one from the front and one from the back."""
    middle = (points[:, 1].min() + points[:, 1].max()) / 2
    for front in (True, False):
        at, side = points.copy(), points[triangles][..., 1].mean(1) < middle
        at[:, 1] = np.minimum(at[:, 1], middle) if front else np.maximum(at[:, 1], middle)  # what crosses the cut is drawn back to it
        some = triangles[side == front]
        if len(some):
            used, some = np.unique(some, return_inverse=True)
            yield at[used], some.reshape(-1, 3), "1" if front else "2"


class Piece:
    """One of them as it hangs in the frame: turned to show the side that says most, as seen from outside, then so that it takes the least room, and last with its top a little away, so
    that a flat one shows how thick it is."""

    def __init__(self, points, triangles, tab, middle, least):
        self.tab = tab
        a, b_, c = (points[triangles[:, k]] for k in range(3))
        normal, centre = np.cross(b_ - a, c - a) / 2, (points.min(0) + points.max(0)) / 2
        out = (centre - middle) / max(np.linalg.norm(centre - middle), 1e-9)
        worth = lambda way: np.clip(normal @ way, 0, None).sum() * (1 + 0.4 * max(0, out @ way) + 0.15 * (way[1] < 0) + 0.08 * (way[2] >= 0))
        way = ties.best((np.array(side, float) for side in SIDES), worth)
        over = np.array((0, 0, 1.0)) if abs(way[2]) < 0.5 else np.array((0, 1.0 if way[2] > 0 else -1.0, 0))
        at = (points - centre) @ np.stack([np.cross(over, way), over, way], 1)
        turns = np.linspace(-math.pi / 2, math.pi / 2, 60, endpoint=False)
        ends = at[np.unique([ties.highest(at[:, 0] * math.cos(t) + at[:, 1] * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 120, endpoint=False)])][:, :2]
        box = lambda t: np.maximum(np.ptp(ends @ _turn(t), axis=0), least)
        room = [box(t).prod() for t in turns]
        if min(room) < 0.8 * box(0).prod():
            at[:, :2] = at[:, :2] @ _turn(turns[ties.highest(-np.array(room))])
        at -= (at.min(0) + at.max(0)) / 2
        flat, deep = np.ptp(at[:, 2]) < 0.5 * np.ptp(at[:, :2], axis=0).min(), at[:, 2]  # a thick one comes as a half with a flat back, as in any kit, or it would stand far out of the frame
        at[:, 2] = np.where(deep < 0, 0.2, min(1.0, 0.36 * np.ptp(at[:, :2], axis=0).min() / max(deep.max(), 1e-9))) * deep
        lean = math.radians(26 if flat else 13)
        at[:, 1], at[:, 2] = at[:, 1] * math.cos(lean) + at[:, 2] * math.sin(lean), at[:, 2] * math.cos(lean) - at[:, 1] * math.sin(lean)
        self.points, self.triangles = at - (at.min(0) + at.max(0)) / 2, triangles
        self.wide, self.tall = np.maximum(np.ptp(self.points[:, :2], axis=0), least)


def _turn(t):
    return np.array(((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t))))


# --- where they go -----------------------------------------------------------------------------------------------------------------------


def _packed(some, zones, size):
    """Fills zones with rows from the top, the tallest pieces first and small ones under each other. zones: (left, foot, right, top). The first is filled before the others, and those
    evenly, but no row is begun there that would stay half empty. Gives back the rows, each as its zone, its foot, how tall it is and its columns, or nothing where they don't all fit."""
    todo = ties.highest_first([one.tall for one in some]).tolist()
    wide, tall = {k: max(some[k].wide * size, tab_wide(some[k].tab)) for k in todo}, {k: max(some[k].tall * size, 0.012) for k in todo}
    rows, down = [], [zone[3] for zone in zones]

    def first(z):
        left, foot, right, _ = zones[z]
        return next((k for k in todo if wide[k] <= right - left - 2 * ROOM and down[z] - tall[k] - 3 * ROOM >= foot), None)

    while todo:
        z = 0 if first(0) is not None else max((z for z in range(1, len(zones)) if first(z) is not None), key=lambda z: down[z], default=None)
        if z is None:
            return None
        left, _, right, _ = zones[z]
        begins = first(z)
        if z == 0 and rows and len(zones) > 1 and sum(wide[k] + ROOM for k in todo if tall[k] <= tall[begins]) < 0.42 * (right - left):
            down[0] = -1.0  # nothing more goes there
            continue
        high, at, row = tall[begins], left + ROOM, []
        for k in [begins, *(k for k in todo if k != begins)]:
            if k not in todo or tall[k] > high or at + wide[k] + ROOM > right:
                continue
            column, filled = [k], tall[k]
            todo.remove(k)
            for other in list(todo):
                if wide[other] <= wide[k] * 1.05 and filled + 1.6 * ROOM + tall[other] <= high:
                    column.append(other)
                    filled += 1.6 * ROOM + tall[other]
                    todo.remove(other)
            row.append((column, wide[k], filled))
            at += wide[k] + ROOM
        down[z] -= high + 3 * ROOM
        rows.append((zones[z], down[z] + 1.5 * ROOM, high, row))
    return rows


class Frame:
    """What's cast in one piece: bars, what holds the pieces, the pieces, and the name. Everything is in the plane of the frame, 1 wide, with its foot at 0."""

    def __init__(self, coat):
        self.points, self.triangles, self.many = [], [], 0
        self.coat = coat

    def lay(self, points, triangles):
        self.points.append(np.asarray(points, np.float32))
        self.triangles.append(np.asarray(triangles, np.int64) + self.many)
        self.many += len(points)

    def bar(self, a, b_, thick, end=None, many=14):
        """A round bar from one place to another, or a cone where its end is told."""
        a, b_ = np.asarray(a, float), np.asarray(b_, float)
        along = b_ - a
        long = np.linalg.norm(along)
        if long < 1e-6:
            return
        along /= long
        side = np.cross(along, (0, 0, 1.0) if abs(along[2]) < 0.9 else (1.0, 0, 0))
        side /= np.linalg.norm(side)
        turn = np.linspace(0, 2 * math.pi, many, endpoint=False)
        ring = np.cos(turn)[:, None] * side + np.sin(turn)[:, None] * np.cross(along, side)
        k = np.arange(many)
        self.lay(np.concatenate([a + ring * thick / 2, b_ + ring * (end or thick) / 2, [a, b_]]),
                 np.concatenate([np.stack([k, (k + 1) % many, many + (k + 1) % many], 1), np.stack([k, many + (k + 1) % many, many + k], 1),
                                 np.stack([(k + 1) % many, k, np.full(many, 2 * many)], 1), np.stack([many + k, many + (k + 1) % many, np.full(many, 2 * many + 1)], 1)]))

    def plate(self, x, y, wide, tall, thick):
        """A small flat plate with its edges taken off, for a number."""
        cut = 0.0018
        ring = lambda less, z: [(x + sx * (wide / 2 - less), y + sy * (tall / 2 - less), z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        points = ring(0, 0) + ring(0, thick - cut) + ring(cut, thick)
        faces = [(4 * r + k, 4 * r + (k + 1) % 4, 4 * r + 4 + (k + 1) % 4, 4 * r + 4 + k) for r in range(2) for k in range(4)] + [(8, 9, 10, 11)]
        self.lay(points, [t for a, b_, c, e in faces for t in ((a, b_, c), (a, c, e))])

    def text(self, words, face, size, x, y, thick, z=0.0):
        """Raised letters, with the middle of their line at x and their foot at y."""
        points, triangles, wide = b.lettering(words, face, 0.0, thick / size, min(0.016, 0.3 * thick / size))
        if len(points):
            self.lay(points * size + (x - wide * size / 2, y, z + thick / 2), triangles)
        return wide * size

    def finished(self):
        shape = b.mesh("frame", np.concatenate(self.points), np.concatenate(self.triangles))
        shape.polygons.foreach_set("use_smooth", np.ones(len(shape.polygons), bool))
        shape.set_sharp_from_angle(angle=math.radians(36))
        shape.materials.append(self.coat)
        return shape


def cast(some, name, coat, tall, opening):
    """The whole frame. opening: how wide and how tall the gate is that the finished thing stands in."""
    made = Frame(coat)
    long = max(b.letters.line(name, "cast")[1], 1e-6) if name else 0
    head = min(0.23, max(0.15, 0.80 / long * b.letters.face("cast").capital + 0.06)) if name else 0  # what the name takes of it, which is more for a short one
    gate_wide, gate_tall = opening
    sides = bool((1 - gate_wide) / 2 > 0.13)
    left, right = ((1 - gate_wide) / 2, (1 + gate_wide) / 2) if sides else (0.0, 1.0)
    top = tall - BAR - head
    zones = [(BAR, gate_tall + BAR, 1 - BAR, top)] + [(BAR, BAR, left - BAR / 2, gate_tall), (right + BAR / 2, BAR, 1 - BAR, gate_tall)] * sides
    size, rows = 1.2 / max(piece.wide for piece in some), None
    while not rows and size > 1e-9:  # the largest at which all of them fit. One size may do where a smaller one doesn't, because rows fill differently
        size *= 0.97
        rows = _packed(some, zones, size)
    # The outer bars, and those round the gate.
    for a, b_ in (((BAR / 2, 0), (BAR / 2, tall)), ((1 - BAR / 2, 0), (1 - BAR / 2, tall)), ((0, tall - BAR / 2), (1, tall - BAR / 2)), ((0, top + BAR / 2), (1, top + BAR / 2)),
                  ((0, gate_tall + BAR / 2), (1, gate_tall + BAR / 2))):
        made.bar((*a, 0), (*b_, 0), BAR)
    if sides:
        for a, b_ in ((left, 0), (left, gate_tall)), ((right, 0), (right, gate_tall)), ((0, BAR / 2), (left, BAR / 2)), ((right, BAR / 2), (1, BAR / 2)):
            made.bar((*a, 0), (*b_, 0), BAR)
    levels = [tall - BAR / 2, top + BAR / 2, gate_tall + BAR / 2] + [BAR / 2] * sides
    for x, y in {(x, y) for x in (BAR / 2, 1 - BAR / 2) for y in levels} | {(x, y) for x in (left, right) for y in (gate_tall + BAR / 2, BAR / 2) if sides}:
        made.bar((x, y, -0.62 * BAR), (x, y, 0.62 * BAR), 1.55 * BAR, many=28)  # a round stud wherever bars meet
    for zone in zones:
        mine = [row for row in rows if row[0] is zone]
        if not mine:
            continue
        x0, y0, x1, y1 = zone
        spare = max(0.0, mine[-1][1] - 1.5 * ROOM - y0) / len(mine)
        above = y1 + BAR / 2
        for r, (_, foot, high_, row) in enumerate(mine):
            foot = foot - spare * (r + 0.5)
            under = y0 - BAR / 2 if r == len(mine) - 1 else foot - 1.5 * ROOM - spare / 2
            if r < len(mine) - 1:
                made.bar((x0, under, 0), (x1, under, 0), BAR * 0.8)
            loose = (x1 - x0 - ROOM - sum(wide + ROOM for _, wide, _ in row)) / len(row)
            at = x0 + ROOM
            for column, wide, filled in row:
                middle, last = at + loose / 2 + wide / 2, above
                between = (high_ - filled) / len(column)
                y = foot + high_
                for n, k in enumerate(column):
                    piece, y = some[k], y - between / 2
                    points = piece.points * size + (middle, y - max(piece.tall * size, 0.012) / 2, 0)
                    made.lay(points, piece.triangles)
                    _held(made, points, piece.triangles, last, 1)
                    stick = middle if np.ptp(points[:, 0]) < 0.09 else points[:, 0].min() + 0.2 * np.ptp(points[:, 0])
                    if n == len(column) - 1:
                        end, forward = _held(made, points, piece.triangles, under, -1)
                        low = under + BAR * 0.4 + 0.0105
                        _numbered(made, piece.tab, stick, low, max(0.0, forward * (low + 0.0105 - under) / max(end - under, 1e-6)))  # a stick that leans forward would stick out through its number
                    else:
                        _numbered(made, piece.tab, stick, points[:, 1].min() - 0.0135)
                    last, y = points[:, 1].min(), y - max(piece.tall * size, 0.012) - between / 2 - 1.6 * ROOM
                at += wide + ROOM + loose
            above = under
    if name:
        high = min(0.64 * head, 0.86 / long * b.letters.face("cast").capital)
        foot = top + (head - BAR - high) / 2 + BAR / 2
        across = made.text(name, "cast", high / b.letters.face("cast").capital, 0.5, foot, 0.03, z=-0.015)
        for share in (-0.44, -0.15, 0.15, 0.44):
            x = 0.5 + across * share
            made.bar((x, tall - BAR, 0), (x, foot + 0.7 * high, 0), GATE * 1.9)
            made.bar((x, top + BAR, 0), (x, foot + 0.3 * high, 0), GATE * 1.9)
    return made.finished()


def _held(made, points, triangles, bar, way):
    """What holds a piece to a bar above it, way 1, or below it, -1: one thin stick, or two for a wide piece. Each ends where the outline of the piece is over or under its place. Gives
    back how high and how far forward the first one ends."""
    left, right = points[:, 0].min(), points[:, 0].max()
    edges = np.concatenate([triangles[:, (0, 1)], triangles[:, (1, 2)], triangles[:, (2, 0)]])
    a, c = points[edges[:, 0]], points[edges[:, 1]]
    ended = []
    for x in ((left + right) / 2,) if right - left < 0.09 else (left + 0.2 * (right - left), right - 0.2 * (right - left)):
        crossed = (a[:, 0] <= x) != (c[:, 0] <= x)
        begins, ends = a[crossed], c[crossed]
        at = begins + (ends - begins) * ((x - begins[:, :1]) / (ends[:, :1] - begins[:, :1]))
        if len(at):
            _, y, z = at[ties.highest(at[:, 1] * way)]
            ended.append((y, float(np.clip(z, -0.03, 0.03))))
            made.bar((x, bar, 0), (x, y - way * 0.004, ended[-1][1]), GATE * 1.3, GATE * 0.7, many=10)
    return ended[0] if ended else (bar, 0.0)


def tab_wide(tab):
    return max(0.030, 0.0135 * len(tab) + 0.008)


def _numbered(made, tab, x, y, z=0.0):
    """A tab on the stick under a piece, with its number."""
    made.plate(x, y, tab_wide(tab), 0.021, z + 0.006)
    made.text(tab, "cast", 0.0205, x, y - 0.0071, 0.003, z=z + 0.0058)


# --- the picture -------------------------------------------------------------------------------------------------------------------------


def frame(opened, path, dots, quality, engine, name, plastic, ground, around, tall, span, hero, fades=0.0):
    """The frame against a wall of its own colour, and the finished thing in the gate that its pieces make. tall: of the frame, which is 1 wide. span: how wide the picture is.
    hero: (how wide, how tall) the finished thing may stand. fades: over how much of its height the floor runs out into nothing at the foot, so that a page can go on from there."""
    bench = b.Bench(opened, engine)
    surface, scale = opened.subject.surface, opened.scale
    least = 0.006 * opened.reach
    middle = (opened.subject.low + opened.subject.high) / 2
    shapes = list(_shown(surface))
    if len(shapes) == 1:
        shapes = list(_halved(*shapes[0]))
    some = [Piece(*shape, middle, least) for shape in shapes]
    foot = Vector(opened.foot * scale)
    # The finished thing, turned as asked and as large as the gate lets it be.
    turn = Matrix.Rotation(math.radians(-around), 4, "Z")
    from photo.reading import outermost

    seen = np.array([turn @ Vector(point) for point in outermost(opened.points())])
    grow = min(room / max(np.ptp(seen[:, k]), 1e-9) for room, k in zip(hero, (0, 2)))
    away, high_up, whole = span * LENS / 36, 0.50, span * dots[1] / dots[0]  # how far the eye stands off and how high, and how tall the picture is
    runs_out = 0.85 * fades * whole
    most = whole - tall - 0.04 - runs_out  # how much there can be under the frame
    for _ in range(40):  # what stands in front reaches farther down in the picture the nearer it comes, so it's made smaller until its feet are in it
        near = (seen[:, 1] - seen[:, 1].max()) * grow - 0.05
        under = 0.05 - (high_up + (seen[:, 2] * grow - high_up) * away / (away + near)).min()
        if under <= most:
            break
        grow *= 0.97
    wide, high = np.ptp(seen[:, 0]) * grow, np.ptp(seen[:, 2]) * grow
    coat, wall = _plastic(plastic), _paper(ground)
    lean = math.radians(3.2)
    made = bench.add(bpy.data.objects.new("frame", cast(some, name, coat, tall, (min(wide * 1.10 + 0.05, 1.0), high * 1.07 + 0.045))))
    made.matrix_world = Matrix.Translation((-0.5, 0, 0)) @ Matrix.Rotation(math.pi / 2 - lean, 4, "X")
    at = np.empty(3 * len(made.data.vertices), np.float32)
    made.data.vertices.foreach_get("co", at)
    behind = at.reshape(-1, 3) @ (0, math.sin(lean), -math.cos(lean))
    _cove(bench, wall, max(tall * math.sin(lean) + 0.05, float(behind.max()) + 0.012))  # it leans on the wall, or its thickest piece does
    off = seen[:, 0].min() + np.ptp(seen[:, 0]) / 2
    stand = Matrix.Translation((-off * grow, -(seen[:, 1].max() * grow) - 0.05, 0.0012)) @ Matrix.Scale(grow / scale, 4) @ turn @ Matrix.Translation(-foot)
    for ob in list(bench.scene.objects):
        if ob.parent is None and ob not in (made, bench.eye) and ob.name != "cove":
            ob.matrix_world = stand @ ob.matrix_world
    _lit(bench)
    eye = bench.eye
    eye.data.type, eye.data.lens, eye.data.sensor_fit, eye.data.sensor_width = "PERSP", LENS, "HORIZONTAL", 36
    eye.matrix_world = Matrix.Translation((0, -away, high_up)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    eye.data.shift_y = (whole / 2 - max(under, 0.10) - runs_out - high_up) / span
    eye.data.clip_start, eye.data.clip_end = 0.01, 100
    _drawn(bench, path, dots, quality)
    if fades:
        picture, down = load(path)[..., :3], 1 - np.arange(dots[1], dtype=np.float32) / dots[1]
        d.save(path, picture, np.repeat(d.smooth(down, 0, fades)[:, None], dots[0], 1))


def _coated(name, **values):
    """A material with everything as Blender has it but for these, by the names of their slots with _ for a space."""
    made = bpy.data.materials.new(name)
    studio.wire_up(made)
    coat = next(node for node in made.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    for slot, value in values.items():
        coat.inputs[slot.replace("_", " ")].default_value = value
    return made


def _plastic(tint):
    return _coated("plastic", Base_Color=(*colour.in_light(tint), 1), Roughness=0.30, Subsurface_Weight=0.12, Subsurface_Scale=0.012, Coat_Weight=0.35, Coat_Roughness=0.10)


def _paper(tint):
    return _coated("paper", Base_Color=(*colour.in_light(tint), 1), Roughness=0.62, Specular_IOR_Level=0.22)


def _glass():
    """Clear glass that throws next to no shadow, so that what's in it stays as bright as it is."""
    made = _coated("glass", Base_Color=(1, 1, 1, 1), Roughness=0.02, Transmission_Weight=1.0, IOR=1.30)
    nodes, link = made.node_tree.nodes, made.node_tree.links.new
    end = next(node for node in nodes if node.type == "OUTPUT_MATERIAL").inputs["Surface"]
    clear, either = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeMixShader")
    clear.inputs[0].default_value = (0.96, 0.96, 0.96, 1)
    link(nodes.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], either.inputs[0])
    link(end.links[0].from_socket, either.inputs[1])
    link(clear.outputs[0], either.inputs[2])
    link(either.outputs[0], end)
    return made


def _cove(bench, coat, back, round_=0.16):
    """A floor that runs up into a wall."""
    line = [(-9.0, 0.0)] + [(back - round_ + round_ * math.sin(t), round_ - round_ * math.cos(t)) for t in np.linspace(0, math.pi / 2, 24)] + [(back, 9.0)]
    points = [(x, y, z) for y, z in line for x in (-9.0, 9.0)]
    shape = b.mesh("cove", points, [t for i in range(len(line) - 1) for t in ((2 * i, 2 * i + 1, 2 * i + 3), (2 * i, 2 * i + 3, 2 * i + 2))])
    shape.polygons.foreach_set("use_smooth", np.ones(len(shape.polygons), bool))
    shape.materials.append(coat)
    bench.add(bpy.data.objects.new("cove", shape))


def _lit(bench):
    """A window high on the left whose light throws every piece's shadow on the wall, a pale side to fill it, and some sky."""
    for at, aim, power, wide, tall, tint in (((-1.75, -1.9, 2.55), (0, 0, 0.6), 74, 0.55, 0.55, (1, 0.965, 0.92)), ((2.6, -2.2, 1.3), (0, 0, 0.5), 17, 1.6, 2.4, (0.92, 0.96, 1)),
                                             ((-0.4, -2.6, 0.9), (0, 0, 0.4), 5, 2.0, 1.2, (1, 1, 1))):
        lamp = bpy.data.lights.new("lamp", "AREA")
        lamp.shape, lamp.size, lamp.size_y, lamp.energy, lamp.color = "RECTANGLE", wide, tall, power, tint
        ob = bench.add(bpy.data.objects.new("lamp", lamp))
        ob.matrix_world = Matrix.Translation(at) @ (Vector(at) - Vector(aim)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    bench.scene.world = b.world(bpy.data.worlds.new("sky"), (0.86, 0.90, 1.0), 0.42)


def _drawn(bench, path, dots, quality, bounces=7):
    """Has Blender draw what stands there, as a photograph. bounces: how often light may turn, which has to be more often where there's glass."""
    many, few = SAMPLES[quality]
    rays = bench.scene.cycles
    rays.use_denoising, rays.use_adaptive_sampling, rays.max_bounces = True, True, bounces
    rays.pixel_filter_type, rays.filter_width = "BLACKMAN_HARRIS", 1.5
    bench.scene.render.film_transparent = False
    bench.draw(path, *dots, few if bench.engine == "cpu" else many)


# --- the instructions --------------------------------------------------------------------------------------------------------------------


def step(opened, path, dots, quality, engine, around, up, frame, far, before, now, tint, units):
    """The first so many of its pieces, put together. Those that were there before are white, and the ones that this step adds are in a colour. Drawn in lines, as instructions are."""
    bench = b.Bench(opened, engine)
    bench.aim(around, up, frame, far)
    surface, scale = opened.subject.surface, opened.scale
    mine, _ = _split(surface)
    kept = (mine >= 0) & (mine < now)
    for ob in bench.objects:
        ob.hide_render = True
    shape = b.mesh("step", surface.points * scale, surface.corners[kept])
    b.tell(shape, "added", mine[kept] >= before)
    b.tell(shape, "which", mine[kept] * 0.618034 % 1)
    shape.materials.append(studio.matte("card", (0.8, 0.8, 0.8)))
    whole = bench.add(bpy.data.objects.new("step", shape))
    bench.objects = [whole]
    fine = bench.finer(dots, quality)
    seen = bench.measured(fine, path, sun=(-0.5, 0.65, 0.6), paint=False)

    def told(nodes, link):
        both = nodes.new("ShaderNodeCombineXYZ")
        for slot, name in (0, "added"), (1, "which"):
            link(b.told(nodes, name), both.inputs[slot])
        return b.glowing(nodes, link, both.outputs[0])

    shape.materials[0] = b.material("told", told)
    got = bench.exposed(fine, path, 1, (), (".Combined.R", ".Combined.G"), "32")
    added, which = got["Combined.R"] > 0.5, got["Combined.G"]
    unit, on = fine[0] / units, seen.on
    reach = max(1, round(0.7 * unit))
    breaks, folds = d.creases(seen, reach)
    other = np.max([np.abs(d.shifted(which, down, across) - which) for down, across in ((0, reach), (reach, 0), (reach, reach), (reach, -reach))], 0) > 1e-4  # another piece
    deep = float(np.ptp(seen.high[on])) if on.any() else 1.0
    ink_ = np.max([d.along(d.slope(on.astype(np.float32)) > 0, 1.7 * unit), d.along((breaks > 0.012 * deep) & on, 1.05 * unit), d.along(other & (folds > 0.01) & on, 0.75 * unit),
                   0.75 * d.along((folds > 0.5) & on, 0.5 * unit)], 0)
    lit = d.smooth(d.softened(d.spread(seen.light, on, 3 * unit), 1.0 * unit), 0.16, 0.20)
    folded = 1 - 0.34 * np.clip(1.2 * (1 - d.softened(np.where(on, seen.open, 1), 1.8 * unit)), 0, 1)
    l, c, h = colour.lch(tint)
    white, grey, bright, dark = (d.tint(one) for one in ("#ffffff", "#dcdedd", tint, colour.make(l - 0.13, c, h - 4)))
    shown = np.where(added[..., None], d.over(dark, bright, lit), d.over(grey, white, lit)) * folded[..., None]
    d.save(path, d.over(shown, d.tint("#191b1f"), ink_), np.maximum(on, ink_), dots)


# --- the paints --------------------------------------------------------------------------------------------------------------------------


def pots(opened, path, dots, quality, engine, paints, lids, size):
    """A row of small jars of glass on white, where their colours are true, each filled as high as its paint is used. paints: (colour, how full from 0 to 1). lids: their colour. size: how
    wide a jar is, as a share of the picture."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bench = b.Bench(None, engine)
    many = len(paints)
    glass, lid = _glass(), _plastic(lids)
    each = 1.0 / many

    def turned(name, rings, material, x, round_=4.0, turns=64):
        """A body with a rounded square outline. rings: (how wide, how high)."""
        angle = np.linspace(0, 2 * math.pi, turns, endpoint=False)
        c, s = np.cos(angle), np.sin(angle)
        out = (np.abs(c) ** round_ + np.abs(s) ** round_) ** (-1 / round_)
        points = np.concatenate([np.stack([c * out * wide, s * out * wide, np.full(turns, high)], 1) for wide, high in rings])
        i, k = np.meshgrid(np.arange(len(rings) - 1), np.arange(turns), indexing="ij")
        a, e = (i * turns + k).ravel(), (i * turns + (k + 1) % turns).ravel()
        shape = b.mesh(name, points * size + (x, 0, 0), np.concatenate([np.stack([a, e, e + turns], 1), np.stack([a, e + turns, a + turns], 1)]))
        shape.polygons.foreach_set("use_smooth", np.ones(len(shape.polygons), bool))
        shape.set_sharp_from_angle(angle=math.radians(40))
        shape.materials.append(material)
        bench.add(bpy.data.objects.new(name, shape))

    for i, (tint, full) in enumerate(paints):
        x = (i + 0.5) * each - 0.5
        turned("jar", [(0.0, 0.0), (0.44, 0.0), (0.48, 0.03), (0.49, 0.10), (0.49, 0.70), (0.45, 0.80), (0.38, 0.86), (0.38, 0.94), (0.34, 0.94), (0.34, 0.85), (0.42, 0.77), (0.455, 0.69), (0.455, 0.10), (0.42, 0.06), (0.0, 0.06)], glass, x)
        level = 0.11 + 0.60 * full
        paint = _coated("paint", Base_Color=(*colour.in_light(tint), 1), Roughness=0.30, Coat_Weight=0.35, Coat_Roughness=0.10)
        turned("paint", [(0.0, 0.066), (0.41, 0.066), (0.448, 0.105), (0.448, level), (0.0, level)], paint, x)
        ribs = [(0.0, 1.22), (0.37, 1.22), (0.40, 1.19), (0.40, 0.92), (0.0, 0.92)]
        turned("lid", ribs, lid, x, 2.0)
        turned("spot", [(0.0, 1.2215), (0.25, 1.2215), (0.25, 1.232), (0.0, 1.232)], paint, x, 2.0)
    _cove(bench, _paper("#f7f5ef"), 0.42, 0.2)
    _lit(bench)
    eye = bench.eye
    eye.data.type, eye.data.lens, eye.data.sensor_fit, eye.data.sensor_width = "PERSP", 90, "HORIZONTAL", 36
    away, lean = 1.04 * 90 / 36, math.radians(11)
    eye.matrix_world = Matrix.Translation((0, -away * math.cos(lean), away * math.sin(lean) + 0.55 * size)) @ Matrix.Rotation(math.pi / 2 - lean, 4, "X")
    eye.data.clip_start, eye.data.clip_end = 0.01, 100
    _drawn(bench, path, dots, quality, 14)
