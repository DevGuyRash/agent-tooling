"""Cameras worked out from pictures, and real positions read through them, inside Blender's Python."""

import json
import math
from pathlib import Path
import sys

import numpy as np

CARELESS = 0.004  # how far off a mark usually is, as a share of the picture's width
GUESS = 0.2  # how far off a guessed position usually is, as a share of the whole thing's size
LENS = math.log(1.4), 0.5  # most pictures are taken about this many picture widths away from what fills them


def turn(w):
    angle = np.linalg.norm(w)
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = w / angle
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * cross @ cross


def facing(azimuth, elevation):
    """Right, down and ahead for a camera that stands at these angles. The front, -Y, is at 0."""
    a, e = math.radians(azimuth), math.radians(elevation)
    ahead = -np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
    right = np.array([math.cos(a), math.sin(a), 0])
    return np.stack([right, np.cross(ahead, right), ahead])


AROUND = [facing(a, e) for e in (-15, 10, 40, 75) for a in range(0, 360, 45)]


def settle(miss, start, steps=200):
    """Least squares that lets a few wild values go. Returns the cost, the answer and the slope there."""
    p = np.asarray(start, float)
    r, damp = miss(p), 1e-2
    cost = np.log1p(r * r).sum()
    while True:
        slope = np.stack([(miss(p + step) - r) / 1e-6 for step in np.eye(len(p)) * 1e-6], 1)
        weight = 1 / (1 + r * r)
        normal, down = slope.T * weight @ slope, slope.T * weight @ r
        while damp < 1e10:
            trial = p - np.linalg.solve(normal + damp * np.diag(np.diag(normal) + 1e-9), down)
            after = miss(trial)
            if (new := np.log1p(after * after).sum()) < cost:
                break
            damp *= 4
        else:
            return cost, p, normal
        p, r, gain, cost, damp = trial, after, cost - new, new, max(damp / 5, 1e-12)
        steps -= 1
        if gain < 1e-9 or not steps:
            return cost, p, normal


class View:
    """One picture, and the camera that took it. Positions are in metres, pixels count from the picture's top left."""

    def __init__(self, art, crop, rotation=None, shift=None, focal=None):
        self.art, self.crop = art, crop
        self.width, self.height = crop[2:]
        self.center = np.array([self.width, self.height]) / 2
        self.rotation, self.shift, self.focal = rotation, shift, focal

    def pose(self, p, start, mid, size):
        """Seven numbers, a turn, a shift and a focal length, as a camera. The subject stays where it is."""
        away, lens = (math.exp(min(max(v, -9), 9)) for v in p[5:7])  # a trial step can ask for the moon
        self.rotation, self.focal = turn(p[:3]) @ start, lens * self.width
        self.shift = np.array([p[3], p[4], away]) * size - self.rotation @ mid
        return self

    def project(self, points):
        at = np.asarray(points, float).reshape(-1, 3) @ self.rotation.T + self.shift
        return self.center + self.focal * at[:, :2] / np.maximum(at[:, 2:], 1e-6)

    def find(self, points, seen, starts, mid, size, loose=0.01):
        """The likeliest camera for points whose places are roughly known. Returns its numbers and its start."""

        def miss(p, start):
            gap = (self.pose(p, start, mid, size).project(points) - seen) / (loose * max(self.width, self.height))
            return np.append(gap.ravel(), (p[6] - LENS[0]) / LENS[1])

        found = []
        for i, start in enumerate(starts):
            flat = (points - mid) @ start[:2].T
            middle, spread = flat.mean(0), np.linalg.norm(flat - flat.mean(0))
            zoom = np.linalg.norm(seen - seen.mean(0)) / max(spread, 1e-9)
            for focal in (0.9, 1.8, 4):
                away = focal * self.width / zoom
                shift = ((seen.mean(0) - self.center) / zoom - middle) / size
                guess = [0, 0, 0, *shift, math.log(away / size), math.log(focal)]
                cost, p, _ = settle(lambda q, start=start: miss(q, start), guess, 60 if len(starts) > 1 else 200)
                found.append((cost, i, tuple(p)))
        _, i, p = min(found)
        self.pose(np.array(p), starts[i], mid, size)
        return np.array(p), starts[i]

    @property
    def place(self):
        return -self.rotation.T @ self.shift

    def toward(self, pixels):
        """Directions through pixels, as long as one metre straight ahead."""
        flat = (np.asarray(pixels, float).reshape(-1, 2) - self.center) / self.focal
        return np.concatenate([flat, np.ones((len(flat), 1))], 1) @ self.rotation

    def at(self, pixels, x=None, y=None, z=None):
        """Where pixels lie on a flat plane, such as y=-0.4. Give a list to use another plane for each pixel."""
        (axis, value), = ((i, v) for i, v in enumerate((x, y, z)) if v is not None)
        ray = self.toward(pixels)
        return self.place + ray * ((np.asarray(value, float) - self.place[axis]) / ray[:, axis])[:, None]

    def between(self, pixels, start, end):
        """A pipe, hose or limb traced in the picture, when you know how near its first and last pixel are."""
        near, far = ((np.asarray(p, float) @ self.rotation.T + self.shift)[2] for p in (start, end))
        steps = np.linalg.norm(np.diff(np.asarray(pixels, float), axis=0), axis=1)
        along = np.concatenate([[0], np.cumsum(steps)]) / max(steps.sum(), 1e-9)
        return self.place + self.toward(pixels) * (near + (far - near) * along)[:, None]

    def on(self, obs, pixels):
        """Where pixels hit what's already built. None where they miss."""
        import bpy
        from mathutils import Vector

        graph = bpy.context.evaluated_depsgraph_get()
        found = []
        for ray in self.toward(pixels):
            hits = []
            for ob in obs if isinstance(obs, (list, tuple)) else [obs]:
                into = ob.matrix_world.inverted()
                start = into @ Vector(self.place)
                hit, where, _, _ = ob.evaluated_get(graph).ray_cast(start, into.to_3x3() @ Vector(ray))
                if hit:
                    hits.append(np.array(ob.matrix_world @ where))
            found.append(min(hits, key=lambda p: np.linalg.norm(p - self.place)) if hits else None)
        return found

    def depth(self, pixels, parts):
        """How far away, in metres, these parts of the scene lie that the pixels show: the middle one of those that show something, or None. Whatever else is in it, such as a backdrop that's left out,
        is looked through."""
        import bpy
        from mathutils import Vector
        from measure import unit

        graph, scale, found = bpy.context.evaluated_depsgraph_get(), unit(), []
        counts = {part.owner.name for part in parts}
        for ray in self.toward(pixels):
            start, way = Vector(self.place / scale), Vector(ray).normalized()
            for _ in range(200):  # as many layers as there may be of what doesn't count
                hit, where, _, _, ob, _ = bpy.context.scene.ray_cast(graph, start, way)
                if not hit:
                    break
                if ob.original.name in counts:
                    found.append(np.array(where) * scale @ self.rotation[2] + self.shift[2])
                    break
                start = where + way * max((where - start).length, 1e-3) * 1e-4
        return float(np.median(found)) if found else None

    def size(self, pixels, at):
        """How long something is in metres, from its length in pixels and any position on it."""
        return pixels * (np.asarray(at, float) @ self.rotation[2] + self.shift[2]) / self.focal

    def camera(self, name="Picture"):
        """Add this camera to the Blender file and look through it."""
        import bpy
        from mathutils import Matrix

        lens = bpy.data.cameras.new(name)
        lens.sensor_fit, lens.angle = "HORIZONTAL", 2 * math.atan(self.width / 2 / self.focal)
        lens.clip_end = max(1000, 10 * float(np.linalg.norm(self.shift)))
        eye = bpy.data.objects.new(name, lens)
        world = np.eye(4)
        world[:3, :3] = self.rotation.T @ np.diag([1, -1, -1])
        world[:3, 3] = self.place
        eye.matrix_world = Matrix(world.tolist())
        bpy.context.scene.collection.objects.link(eye)
        bpy.context.scene.camera = eye
        render = bpy.context.scene.render
        render.resolution_x, render.resolution_y, render.resolution_percentage = self.width, self.height, 100
        render.pixel_aspect_x = render.pixel_aspect_y = 1
        return eye


class Seen(dict):
    """The views by name, and the points that were measured."""

    points = {}


def load(path):
    """What sight.py measured."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    seen = Seen(
        (name, View(v["art"], v["crop"], np.array(v["rotation"]), np.array(v["shift"]), v["focal_px"]))
        for name, v in data["views"].items()
    )
    seen.points = {name: np.array(p) for name, p in data["points"].items()}
    return seen


def solve(request):
    """Every camera and every point at once, from rough positions, what's known for sure, and marks."""
    names = list(request["points"])
    slots, start = {}, []

    def slot(name, axis, trail=()):
        """Where a coordinate lives: a fixed value, or the number of the unknown it shares."""
        if (name, axis) in trail:
            raise ValueError(f"{name} is tied to itself")
        if (name, axis) not in slots:
            sure, value = request["points"][name][axis]
            if isinstance(value, str):
                slots[name, axis] = slot(value, axis, (*trail, (name, axis)))
            elif sure:
                slots[name, axis] = float(value)
            else:
                slots[name, axis] = len(start)
                start.append(value)
        return slots[name, axis]

    layout = [[slot(name, axis) for axis in range(3)] for name in names]
    which = np.array([[s if isinstance(s, int) else -1 for s in row] for row in layout])
    fixed = np.array([[0 if isinstance(s, int) else s for s in row] for row in layout])
    start = np.array(start)

    def places(free):
        return np.where(which >= 0, np.append(free, 0)[which], fixed)

    rough = places(start)
    low, high = rough.min(0), rough.max(0)
    mid, size = (low + high) / 2, float(np.linalg.norm(high - low))
    if size < 1e-9:
        raise ValueError("every point sits in the same place, give each a rough position of its own")
    flip = np.array([-1, 1, 1])
    views, poses, marks = Seen(), [], []
    for name, v in request["views"].items():
        rows = [m for m in request["marks"] if m["view"] == name]
        who = np.array([names.index(m["point"]) for m in rows])
        side = np.array([flip if m["twin"] else [1, 1, 1] for m in rows])
        seen = np.array([m["pixel"] for m in rows], float)
        view = views[name] = View(v["art"], v["crop"])
        poses.append(view.find(rough[who] * side, seen, AROUND, mid, size, 0.02))
        marks.append((view, who, side, seen, rows))
    cams = len(poses)

    def miss(p):
        free = p[7 * cams :] * size
        at = places(free)
        out = [(p[7 * cams :] - start / size) / GUESS]
        for i, (view, who, side, seen, _) in enumerate(marks):
            view.pose(p[7 * i : 7 * i + 7], poses[i][1], mid, size)
            out.append(((view.project(at[who] * side) - seen) / (CARELESS * view.width)).ravel())
            out.append([(p[7 * i + 6] - LENS[0]) / LENS[1]])
        return np.concatenate(out)

    _, p, normal = settle(miss, np.concatenate([*(q for q, _ in poses), start / size]))
    miss(p)  # leaves every view at its final camera
    spread = np.sqrt(np.diag(np.linalg.pinv(normal)))[7 * cams :] if len(start) else np.zeros(0)
    at = places(p[7 * cams :] * size)
    doubt = np.where(which >= 0, np.append(spread, 0)[which], 0) if len(start) else np.zeros_like(at)
    views.points = dict(zip(names, at))
    lines = []
    for view, who, side, seen, rows in marks:
        back = view.project(at[who] * side)
        off = np.linalg.norm(back - seen, axis=1)
        view.marks = [(*here, *there, row["line"]) for here, there, row in zip(seen, back, rows)]
        wide = 2 * math.degrees(math.atan(view.width / 2 / view.focal))
        spot = ", ".join(f"{v:.2f}" for v in view.place)
        lines.append(f"{rows[0]['view']}: taken from {spot}, {wide:.0f} degrees wide, marks fit to {np.median(off):.1f} px")
        if np.median(off) > 0.012 * view.width:
            lines.append("  these marks can't all be right, so this camera can't be trusted yet. Look where they landed first")
        for i in np.argsort(-off)[:4]:
            if off[i] > max(3 * np.median(off), 0.01 * view.width):
                lines.append(f"  look again at line {rows[i]['line']}, {rows[i]['point']}: the rest puts it {off[i]:.0f} px away")
    lines.append("positions, with ? where the marks don't settle it and your guess still decides")
    for name, row, vague in zip(names, at, doubt):
        numbers = "  ".join(f"{v:8.3f}{'?' if d > 0.4 * GUESS else ' '}" for v, d in zip(row, vague))
        lines.append(f"  {name:16}{numbers}" + (f"  within {vague.max() * size:.3f}" if vague.max() else ""))
    return views, "\n".join(lines) + "\n"


def draw(views, path):
    """Every picture with its marks, numbered by their lines."""
    import picture

    shown = []
    for view in views:
        left, top, width, height = view.crop
        art = picture.artwork(view.art)[top : top + height, left : left + width]
        shown.append((art, view.marks))
    picture.save(picture.chart(shown), path)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    folder = Path(sys.argv[-1])
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    try:
        views, report = solve(request)
        data = {
            "views": {
                name: {
                    "art": v.art,
                    "crop": v.crop,
                    "rotation": v.rotation.tolist(),
                    "shift": v.shift.tolist(),
                    "focal_px": float(v.focal),
                }
                for name, v in views.items()
            },
            "points": {name: p.tolist() for name, p in views.points.items()},
        }
        Path(request["out"]).write_text(json.dumps(data, indent=1), encoding="utf-8")
        draw(views.values(), Path(request["out"]).with_suffix(".png"))
    except (ValueError, OSError, np.linalg.LinAlgError) as error:
        report = f"error: {error}"
    (folder / "report.txt").write_text(report, encoding="utf-8")
