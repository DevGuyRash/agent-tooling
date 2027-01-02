"""Fixed, off-centre photographs and their outline distances. Inside Blender for beside.py."""

from itertools import zip_longest
import json
import math
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import asking
import belongings
from gde import distance, door, grain, held, look, matched
from gde.matched import contour, crests
import looks
from looks.survey.gauge import fitted, step as even, told
import measure
import revisions
from measure import Problem, unit
from paper import Page, Words, paint
from photo.taking import Room
import picture
import scene
import studio
from studio import region
import views


def inside(box, many=9):
    """Places spread evenly over a rectangle."""
    x, y, w, h = box
    share = (np.arange(many) + 0.5) / many
    return np.stack(np.meshgrid(x + w * share, y + h * share), -1).reshape(-1, 2)


def size_at(view, subject, part):
    """How many mm a dot of a picture is where a part lies, or None where that's behind the camera."""
    deep = (region(subject.parts, part, subject.size)[0] @ view.rotation.T + view.shift)[2]
    return deep / view.focal * 1000 if deep > 0 else None


def traced(seen, asked, report, subject):
    """A frame round each shape that somebody traced in a picture, with what it is on the model in it too, if that's another place."""
    for name, v in seen.items():
        art = None
        for given in asked:
            if given[0] != name:
                continue
            if art is None:
                art = picture.load(v.art)[v.crop[1] : v.crop[1] + v.height, v.crop[0] : v.crop[0] + v.width].copy()
                art[..., :3] = art[..., :3] * art[..., 3:] + 1 - art[..., 3:]  # a clear dot may hold any colour
            trace = matched.settled(*given, art)
            low, high = trace.line.reshape(-1, 2).min(0), trace.line.reshape(-1, 2).max(0)
            mm, size = None, (high - low).max()
            if trace.part:
                try:
                    mm = size_at(v, subject, trace.part)
                    some = np.unique(measure.surface(subject.parts, trace.part).reshape(-1, 3), axis=0)
                    some = some[some @ v.rotation[2] + v.shift[2] > 0]
                    if trace.kind in matched.CLOSED and len(some):
                        there = v.project(some).clip(0, [v.width, v.height])
                        least, most = np.minimum(low, there.min(0)), np.maximum(high, there.max(0))
                        if (most - least).max() < 6 * size:  # more would leave too little of the shape to see
                            low, high = least, most
                except Problem:
                    pass  # a later version may have it
            else:
                deep = v.depth(matched.fewer(matched.stepped(trace.line, 1), 60), subject.parts)
                mm = deep and deep / v.focal * 1000
                if not mm:
                    report.append(f"{name}, {trace.name}: nothing of the model lies there, so it's measured in pixels")
            half = max((high - low).max() / 2 + size * 0.3, 12)
            (left, top), (right, foot) = (np.clip((low + high) / 2 + way * half, 0, [v.width, v.height]).round().astype(int).tolist() for way in (-1, 1))
            yield name, trace.name, (left, top, right - left, foot - top), None, mm, trace
    if strange := {given[0] for given in asked} - set(seen):
        raise ValueError(f"unknown view {min(strange)}, choose from {', '.join(seen)}")


def places(seen, specs, report, subject):
    """Resolve once, with the first version open. All rectangles are local to a sight view."""
    def scale(v, box):
        if not subject:
            return None
        deep = v.depth(inside(box), subject.parts)
        return deep and deep / v.focal * 1000

    if not specs:
        for name, v in seen.items():
            box = 0, 0, v.width, v.height
            yield name, held.WHOLE, box, None, scale(v, box)
    for spec in specs:
        fields = spec.split(",")
        name = fields[0]
        if len(fields) > 6 or not spec:
            raise ValueError(f"expected a place or VIEW,X,Y,W,H[,ZOOM], got {spec!r}")
        if len(fields) in (5, 6):
            if name not in seen:
                raise ValueError(f"unknown view {name}, choose from {', '.join(seen)}")
            box = tuple(map(int, fields[1:5]))
            yield name, "Detail", box, float(fields[5]) if len(fields) == 6 else None, scale(seen[name], box)
            continue
        if seen[next(iter(seen))].rotation is None:
            raise Problem(f"{spec}: nobody has measured this picture, so give --box {next(iter(seen))},X,Y,W,H in its own dots")
        size = subject.size * 0.06 if subject else np.ptp(list(seen.points.values()), axis=0).max() * 0.1 if seen.points else 1
        if len(fields) in (3, 4):
            center = np.array(fields[:3], float)
        elif name in seen.points:
            center = seen.points[name]
        elif not subject:
            raise ValueError(f"{spec}: without a model that's VIEW,X,Y,W,H, or a place that sight.py measured: {', '.join(seen.points) or 'none here'}")
        else:
            try:
                center, size = region(subject.parts, name, subject.size)
            except Problem as error:
                raise ValueError(f"{error}. Also accepts X,Y,Z or a sight point: {', '.join(seen.points)}") from None
        if len(fields) in (2, 4):
            size = float(fields[-1])
        if not np.isfinite(center).all() or not 0 < size < math.inf:
            raise ValueError("give finite coordinates and a positive radius in metres")
        found = False
        for key, v in seen.items():
            step = v.size(1, center)
            x, y = v.project(center)[0]
            if step <= 0 or not (0 <= x < v.width and 0 <= y < v.height):
                report.append(f"{key}: {spec} outside the picture")
                continue
            side = max(1, round(size * 2 / step))
            w, h = min(side, v.width), min(side, v.height)
            left = min(max(0, round(x - w / 2)), v.width - w)
            top = min(max(0, round(y - h / 2)), v.height - h)
            yield key, spec, (left, top, w, h), None, step * 1000
            found = True
        if not found:
            raise ValueError(f"{spec} is outside every picture")


CUT_OUT = 0.01  # the share of a picture that has to be clear before that says where its subject ends
GREY = {"grey", "clay", "mesh"}  # the looks that are held against the picture without its colours
OVER = {"color", "lines", "apart", "over", "edges", "together", "difference", "direction"}  # and with them
RIM, FRONT, SHADE = (0, 0.95, 1), (0.45, 1, 0.1), (0.96, 0.24, 0.58)  # its outline, the rim of what stands in front of the rest of it, and a strong change of shade


def rim(mask):
    """Inside pixels along an actual transition. The cut itself is never an edge."""
    return mask & picture.spread(~mask, 1)


def gaps(a, b, step, between):
    """How far apart two outlines are, and the widest gap from one to the other as places from the left and the top. between: where only one of the two has something, which such a gap has to cross.
    Otherwise a bright spot inside that was taken for a hole would be the widest."""
    def toward(one, other):
        which, far = matched.nearest(one, other)
        return one, other[which], far

    if not a.any() or not b.any():
        return None
    x, y = (np.argwhere(mask) * step for mask in (a, b))
    start, end, far = (np.concatenate(both) for both in zip(toward(x, y), toward(y, x)))
    median, most = np.percentile(far, [50, 95])
    # What's nearer to the rim than that may have its counterpart outside.
    good = far <= np.minimum(start, np.array(a.shape) * step - start).min(1)
    for share in np.linspace(0.15, 0.85, 8):
        row, column = ((start + (end - start) * share) / step).round().astype(int).T
        good &= between[row, column]
    i = int(np.argmax(np.where(good, far, -1)))
    return dict(median=median, most=most, far=far[i] if good[i] else 0.0, start=start[i][::-1], end=end[i][::-1])


def grey(rgb):
    """Only how light it is."""
    return np.repeat((rgb @ held.LIGHT)[..., None], 3, 2)


def steps(deep, solid, least):
    """The rim of whatever stands in front of something else of the model. deep: how far each dot is. A slope isn't a step, however steep, so what it drops by there doesn't count."""
    found = np.zeros(deep.shape, bool)
    for axis in (0, 1):
        ahead = np.roll(deep, -2, axis) - deep
        jump = abs(ahead) - 1.5 * np.maximum(abs(np.roll(ahead, 3, axis)), abs(np.roll(ahead, -3, axis)))
        whole = solid.copy()
        for by in range(-5, 6):
            whole &= np.roll(solid, by, axis)
        here = whole & (jump > least)
        found |= (here & (ahead > 0)) | np.roll(here & (ahead < 0), 2, axis)  # on the nearer side
    found[:5], found[-5:], found[:, :5], found[:, -5:] = False, False, False, False
    return found


class Detail:
    def __init__(self, work, index, view, name, label, box, zoom, mm, trace, args):
        self.view, self.name, self.args = view, name, args
        self.counted = args.unit == "px"  # whether its ruler has the picture's own dots on it
        self.scaled(mm)
        self.place, self.title, self.trace = label, f"{name}   /   {label}", trace
        self.looks = [] if trace and not args.asked else args.looks  # a traced shape has a look of its own
        self.box = x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > view.width or y + h > view.height:
            raise ValueError(f"{box} must be inside {name} ({view.width} x {view.height})")
        scale = zoom if zoom is not None else args.size / max(w, h)
        self.width, self.height = round(w * scale), round(h * scale)
        if min(self.width, self.height) < 4 or max(self.width, self.height) > 4096:
            raise ValueError("choose a box and zoom giving 4 to 4096 pixels on either side")
        self.info = f"({x}, {y})  ·  {w} × {h} px  ·  {scale:.3g}×"
        if self.unit != "px":
            self.info += f"  ·  ~{self.each:.3g} {self.unit}/px"
        self.rows, self.takes, self.work, self.index = [], [], work, index
        left, top, width, height = view.crop
        art = picture.load(view.art)
        art_size = art.shape[1::-1]
        art = art[top : top + height, left : left + width]
        if min(left, top) < 0 or art.shape[:2] != (height, width):
            raise ValueError(f"{name}: sight's crop doesn't fit {view.art}")
        clear = art[..., 3] < 0.5
        if clear.mean() > CUT_OUT:
            mask, method = ~clear, "alpha"
        else:  # a few clear dots are the round corners of a screenshot
            edge = np.ones_like(clear)
            edge[1:-1, 1:-1] = False
            plain = art[..., :3].copy()
            plain[clear] = np.median(plain[edge & ~clear], 0) if (edge & ~clear).any() else 1
            background = picture.ground(plain)
            mask, method = ~background, "plain rim estimate" if background.any() else "no plain background"
        crop = np.s_[y : y + h, x : x + w]
        tile = art[crop].copy()
        tile[..., :3] = tile[..., :3] * tile[..., 3:] + 1 - tile[..., 3:]
        tile[..., 3] = mask[crop]
        rows = paint.squeezed(tile, self.height, 0, h)
        tile = paint.squeezed(rows.swapaxes(0, 1), self.width, 0, w).swapaxes(0, 1).clip(0, 1)
        self.photo, self.mask, self.plain = work / f"photo{index}.npy", tile[..., 3] >= 0.5, method != "no plain background"
        np.save(self.photo, tile[..., :3].astype(np.float32))
        self.ground = work / f"ground{index}.png"
        look.save(self.ground, self.toned(tile[..., :3], self.mask))
        # The model stands on what the picture has round it, so that the two differ in nothing else.
        self.round = np.median(tile[..., :3][~self.mask], 0) if self.plain and not self.mask.all() else np.ones(3)
        self.reference = work / f"ref{index}.npy"
        np.save(self.reference, rim(tile[..., 3] >= 0.5))
        self.method = method
        self.scale = np.array([self.width / w, self.height / h])
        self.maps = []  # pictures for other programs, which no sheet shows
        self.partners = {}  # what stands beside the model where that isn't the picture as it is
        self.also = {}  # and what there's to say of it besides what it is
        if trace and not args.stats:
            self.line = (trace.line - [x, y]) * self.scale
            given = (trace.points - [x, y]) * self.scale
            self.partners["traced"] = self.add(0, "traced", held.drawn(tile[..., :3], [("gone", self.line, None)], given if trace.kind != "inside" else None), self.title, self.info, self.mask)
        elif OVER & set(self.looks) or not args.models:
            self.add(0, "picture", tile[..., :3], self.title, self.info, self.mask)
        if "edges" in self.looks:
            self.own = matched.own_lines(tile[..., :3])
        if "levels" in self.looks:
            self.partners["levels"] = self.add(3.5, "picture, levels", held.levels(tile[..., :3], self.mask), f"{self.title}   /   levels of light", self.info, None)
        if "distance" in self.looks:
            if name in args.depths:
                value = distance.read(args.depths[name], art_size, view.crop)
                self.far_off, self.value = value, distance.resized(value[crop], self.width, self.height)
            else:
                self.looks = [one for one in self.looks if one != "distance"]
        if "direction" in self.looks:
            self.runs = self.grain(tile[..., :3], self.mask if self.plain else np.ones_like(self.mask), "picture")
            if not args.stats:
                self.partners["direction"] = self.add(12, "picture, direction", grain.drawn(held.pale(tile[..., :3], self.mask), self.runs), f"{self.title}   /   which way its detail runs", self.info, None)
        if GREY & set(self.looks):
            self.grey = self.add(3, "picture, grey", grey(tile[..., :3]), f"{self.title}   /   grey", self.info, self.mask)

    def toned(self, rgb, subject):
        """As --contrast wants it. subject: where the tones are that it stretches, or nothing."""
        if not self.args.contrast or subject is None:
            return rgb
        low, high = np.percentile(rgb[subject] if subject.any() else rgb, [1, 99])
        # Limit the gain on nearly flat surfaces, where the last few levels are grain.
        return np.clip((rgb - (low + high) / 2) / max(high - low, 0.25) + 0.5, 0, 1)

    def add(self, order, what, rgb, title, note, subject):
        """One more tile. order: where it goes among the rows. subject: see toned."""
        path = self.work / f"{self.index}-{len(self.rows)}.png"
        look.save(path, self.toned(rgb, subject))
        self.rows.append((order, path, title, note, f"{self.index + 1} {self.place} {self.name} {what}"))
        return path

    def grain(self, rgb, subject, whose):
        """Which way the detail in a tile runs. It's as fine in the model's as in the picture's, or one of them would show more of it."""
        way = grain.grain(rgb, subject, max(1, self.scale.mean(), max(self.width, self.height) / 900))
        if self.args.pictures:
            path = self.work / f"{self.index}-{len(self.maps)}-map.png"
            look.save(path, grain.mapped(way))
            self.maps.append((path, f"{self.index + 1} {self.place} {self.name} {whose}, direction map"))
        return way

    def scaled(self, mm):
        """Take in how many mm a dot of the picture is, or None for lengths in dots. Everything that gives one goes by each and unit."""
        self.each, self.unit = (mm / self.args.long, self.args.unit) if mm and not self.counted else (1, "px")

    def told(self, much):
        """A length in dots of the picture, in words."""
        return f"{told(much * self.each)} {self.unit}"

    def draw(self, room, sun, light, samples=16, **how):
        """The model as it stands now, from where the picture was taken."""
        v, (x, y, w, h) = self.view, self.box
        eye = v.camera()
        lens = eye.data
        eye.location /= unit()
        lens.clip_end /= unit()
        # A window into the original film. Turning the camera to centre a detail would change perspective.
        focal = v.focal / w
        lens.sensor_width = min(36, 5000 / focal)
        lens.lens = focal * lens.sensor_width
        if not math.isclose(lens.lens / lens.sensor_width, focal, rel_tol=1e-5):
            raise ValueError(f"{self.name}: lens outside Blender's range, try a wider box")
        shift = (x + w / 2 - v.center[0]) / w, (v.center[1] - y - h / 2) / w
        lens.shift_x, lens.shift_y = shift
        lens.clip_start = max(0.000001, min(0.01, np.linalg.norm(v.shift) * 0.0001) / unit())
        if not np.allclose([lens.shift_x, lens.shift_y], shift):
            raise ValueError(f"{self.name}: shift outside Blender's range, try a wider box")
        ratio = self.width * h / (self.height * w)
        room.scene.render.pixel_aspect_x = max(1, 1 / ratio)
        room.scene.render.pixel_aspect_y = max(1, ratio)
        sun.rotation_euler = (eye.matrix_world.to_3x3() @ Vector(light)).to_track_quat("Z", "Y").to_euler()
        path = self.work / "take.png"
        if path.exists():
            path.unlink()
        room.draw(path, self.width, self.height, samples, **how)
        bpy.data.objects.remove(eye, do_unlink=True)
        return picture.load(path)

    def on_ground(self, model):
        return model[..., :3] * model[..., 3:] + self.round * (1 - model[..., 3:])

    def measure(self, room, sun, light, label, report):
        (x, y, w, h), looks_ = self.box, self.looks
        model = self.draw(room, sun, light)
        alpha = model[..., 3:]
        if room.engine == "gpu" and alpha.any() and not model[..., :3].any():
            report.append(f"{self.title} / {label}: black render checked again on the CPU")
        edge = rim(alpha[..., 0] >= 0.5)
        gap = gaps(np.load(self.reference), edge, (h / self.height, w / self.width), held.solid(self.mask != (alpha[..., 0] >= 0.5)) > 0.3)
        note = "No plain background in the reference" if self.method == "no plain background" else "No pair of outlines in this crop"
        widest = ""  # for the printed numbers alone, since a small tile has no room for it
        if gap is not None:
            median, most = gap["median"], gap["most"]
            note = f"Median {median:.2f} · p95 {most:.2f} px"
            if self.unit != "px":
                note += f"  ·  ~{told(median * self.each)} / {self.told(most)}"
            if gap["far"]:
                across, down = gap["start"] + self.box[:2]
                widest = f"  ·  widest {gap['far']:.2f} px" + (f", ~{self.told(gap['far'])}," if self.unit != "px" else "") + f" at ({across:.0f}, {down:.0f})"
        report.append(f"{self.title} {self.box} / {label}: {note}{widest}")
        outline = contour(alpha[..., 0], 0.5) / self.scale
        fit = self.fitted(outline)
        if fit:
            report.append(f"  the model's outline: {matched.put(fit, self.each, self.unit)}")
        take = dict(gap=gap, note=note, looks={}, outline=outline, fit=fit, art=self.work / f"{self.index}-{len(self.takes)}-model.png", cover=self.work / f"{self.index}-{len(self.takes)}-cover.npy")
        look.save(take["art"], self.toned(self.on_ground(model), alpha[..., 0] >= 0.5))
        np.save(take["cover"], alpha[..., 0].astype(np.float32))
        self.takes.append(take)
        inside = np.zeros_like(edge)
        if "lines" in looks_ or not self.plain:
            # Strong changes of shade show details even inside a solid crop. Only the silhouette enters the measurement.
            lightness = model[..., :3] @ held.LIGHT
            fine = max(1, round(max(self.width, self.height) / 512))  # a larger tile shows more grain, which isn't a detail of its form
            dy, dx = np.gradient(picture.blur(lightness, fine) * fine)
            strength = np.hypot(dx, dy)
            inside = crests(strength, (abs(dy) >= abs(dx), abs(dx) > abs(dy)), 0.035) & (alpha[..., 0] >= 0.5)
        take["inside"], take["front"] = inside, np.zeros_like(edge)
        over = self.on_ground(model)
        if "apart" in looks_:
            path = self.work / f"{self.index}-{len(self.takes)}-apart.png"
            self.add(7, f"{label}, apart", picture.artwork(held.apart(self, take, path, False, gap)), f"{label}   /   red: only the model, yellow: only the picture" if self.plain else f"{label}   /   over the picture", note, None)
        if "color" in looks_:
            self.add(1, label, over, label, note, alpha[..., 0] >= 0.5)
        photo = np.load(self.photo) if {"over", "edges", "difference"} & set(looks_) else None
        solid = alpha[..., 0] >= 0.5
        if "over" in looks_:
            take["looks"]["over"] = self.add(8, f"{label}, over", held.over(photo, over, alpha[..., 0]), f"{label}   /   laid over the picture", note, None)
        if "edges" in looks_:
            ours = matched.own_lines(over)
            art, both, reach, half = held.edges(photo, self.own, ours)
            says = f"{100 * both:.0f} % of the picture's lines lie within {self.told(reach / self.scale.mean())} of the model's, half within {self.told(half / self.scale.mean())}" if half is not None else "one of them has no lines here"
            report.append(f"  {says}")
            take["looks"]["edges"] = self.add(9, f"{label}, edges", art, f"{label}   /   red: only its lines, yellow: only the picture's, dark: both, as near as it says", says, None)
            take["edges"] = says
        if "levels" in looks_:
            take["looks"]["levels"] = self.add(5.5, f"{label}, levels", held.levels(over, alpha[..., 0] >= 0.5), f"{label}   /   levels of light", note, None)
        if "difference" in looks_:
            art, much = held.difference(photo, over, self.mask & (alpha[..., 0] >= 0.5) if self.plain else alpha[..., 0] >= 0.5)
            says = f"half of it within {100 * much:.0f} % of the picture's range of light" if much is not None else "nothing to compare, since the model lies nowhere on what the picture shows"
            report.append(f"  lighter or darker: {says}")
            take["looks"]["difference"] = self.add(10, f"{label}, difference", art, f"{label}   /   lighter or darker than the picture", says, None)
            take["difference"] = f"lighter or darker than the picture, {says}"
        if "direction" in looks_:
            ours, both = self.grain(over, solid, label), self.mask & solid if self.plain else solid
            found = grain.held(self.runs, ours, both)
            says = self.ways(found)
            report.append(f"  direction: {says}")
            take["looks"]["direction"] = self.add(13, f"{label}, direction", grain.parted(held.pale(over, solid), self.runs, ours, both, found.worst and found.worst[0]), f"{label}   /   dark: as in the picture, red: another way, yellow: only the picture's, grey: only its own", says, None) if not self.args.stats else None
            take["direction"] = says
        if "grey" in looks_:
            take["looks"]["grey"] = self.add(4, f"{label}, grey", grey(over), f"{label}   /   grey", note, alpha[..., 0] >= 0.5)

    def ways(self, held_):
        """In words: how the model's directions lie to the picture's."""
        bare = f"on {100 * held_.bare:.0f} % of what runs clearly in the picture the model has no direction of its own"
        if held_.half is None:
            return bare if held_.bare else "nothing in the picture runs clearly one way here"
        says = f"half within {held_.half:.0f}° of the picture's, {100 * held_.apart:.0f} % more than {grain.APART}° off"
        if held_.worst:
            (x, y), far = held_.worst
            x, y = np.array([x, y]) / self.scale + self.box[:2]
            says += f". Furthest near ({x:.0f}, {y:.0f}), about {far:.0f}° off"
        return says + (f". {bare[0].upper()}{bare[1:]}" if held_.bare >= 0.05 else "")

    def fitted(self, outline):
        """How the model's outline lies on the picture's, where both are in the frame as a whole."""
        if not self.plain or not self.mask.any() or not len(outline):
            return None
        theirs = contour(self.mask, 0.5) / self.scale
        if not len(theirs):  # the picture's subject fills the frame
            return None
        size = np.array(self.box[2:])
        if any((line.min((0, 1)) < 2 / self.scale.min() + 0.5).any() or (line.max((0, 1)) > size - 2 / self.scale.min() - 0.5).any() for line in (theirs, outline)):
            return None
        return matched.compared(matched.lines(*(matched.stepped(line, 0.5) for line in (theirs, outline)), True), "area")

    def match(self, room, sun, light, label, part, report):
        """What somebody traced in the picture beside the same on the model: the edge of a part, if they said which, or whichever of its own lines lie nearest. part: its triangles."""
        trace, take, (x, y, w, h) = self.trace, self.takes[-1], self.box
        theirs, marks, hidden, free, seen = matched.stepped((trace.line - [x, y]), 0.5), None, False, None, None
        line = np.zeros((0, 2, 2))
        if trace.part and part is None:
            report.append(f"  {trace.name}: {label} has no {trace.part}")
        elif trace.part:
            line, covered, behind = self.edge(room, sun, light, part)
            line, hidden = line / self.scale, bool(len(line)) and covered.all()
            if hidden:
                report.append(f"  {trace.name}: {trace.part} is out of sight in {label}")
                covered[:], behind[:] = False, False
            j, i = np.clip(theirs * self.scale, 0, [self.width - 1, self.height - 1]).astype(int).T
            free = ~behind[i, j]
        else:
            marks = matched.own_lines(picture.load(take["art"])[..., :3])
            line = take["outline"]
        if trace.part and len(line):
            ours = [matched.stepped(line[one], 0.5) if one.any() else np.zeros((0, 2)) for one in (~covered, covered)]
            seen, ours, line = np.arange(len(ours[0]) + len(ours[1])) < len(ours[0]), np.concatenate(ours), line[~covered]
        else:
            ours = matched.stepped(line, 0.5) if len(line) else np.zeros((0, 2))
        if marks is not None:
            ours = np.concatenate([ours, (np.argwhere(marks)[:, ::-1] + 0.5) / self.scale])
        says, much, fit = "nothing of it in this frame", "", None
        if len(ours):
            two = matched.lines(theirs, ours, bool(trace.part) and trace.kind in matched.CLOSED, free, seen)
            a, b, far = matched.paired(two)
            good = far <= (np.inf if trace.part else 0.25 * max(w, h))
            if len(far) and good.mean() > 0.5:
                i = int(np.argmax(np.where(good, far, -1)))
                start, end = two.theirs[a[i]], two.ours[b[i]]
                take["match"] = dict(median=np.median(far[good]), most=np.percentile(far[good], 95), far=far[i], start=start, end=end)
                fit = matched.compared(two, trace.kind)
                much, half = self.told(far[i]), self.told(take["match"]["median"])
                if fit and not trace.part and fit.left > 0.02 * np.ptp(theirs, axis=0).max():
                    fit, says = None, "unclear, its lines there have another shape. Say which part it is"
                else:
                    says = matched.put(fit, self.each, self.unit) if fit else f"half within {half}"
                if hidden:
                    says = f"hidden by something else. As if it weren't: {says}"
                report.append(f"  {trace.name}, {label}: median {half}, p95 {self.told(take['match']['most'])}, widest {much} at ({start[0] + x:.0f}, {start[1] + y:.0f}). {says[0].upper()}{says[1:]}")
                if not trace.part:  # only the lines it was held against
                    near = matched.nearest(ours, theirs)[1] <= max(3 * np.median(far), 2)
                    marks &= np.isin(np.arange(marks.size), np.flatnonzero(marks)[near[len(ours) - marks.sum():]]).reshape(marks.shape)
                    line = line[matched.nearest(line.mean(1), theirs)[1] <= max(3 * np.median(far), 2)]
        if "match" not in take:
            report.append(f"  {trace.name}, {label}: {says}")
        take.update(told=says, much=f"widest {much}" if much else "", fits=fit)
        if self.args.stats:
            return
        crosses = [("gone", self.line.mean((0, 1)))] + ([("new", self.line.mean((0, 1)) + np.array([fit.right, fit.down]) * self.scale)] if fit else []) if trace.kind in matched.CLOSED else []
        art = held.drawn(picture.load(take["art"])[..., :3], [("gone", self.line, None), ("new", line * self.scale, marks)], None, crosses)
        take["looks"]["traced"] = self.add(1, f"{label}, traced", art, f"{label}   /   yellow: as traced, red: the model's{', ' * bool(much)}{take['much']}", says, None)

    def edge(self, room, sun, light, part):
        """The edge of a part as it would be if nothing stood before it, in dots, which pieces of that are covered, and where on the picture it's covered."""
        cover, deep = self.deep
        mesh = bpy.data.meshes.new("part")
        mesh.from_pydata((part.reshape(-1, 3) / unit()).tolist(), [], np.arange(len(part) * 3).reshape(-1, 3).tolist())
        mesh.materials.append(room.coat)
        others = [one for one in bpy.data.objects if not one.hide_render]  # the empties too, since some hang copies of a whole collection in the scene
        ob = bpy.data.objects.new("part", mesh)
        room.scene.collection.objects.link(ob)
        for one in others:
            one.hide_render = True
        alone = self.draw(room, sun, light, look_="Raw", depth="16")
        for one in others:
            one.hide_render = False
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        whole = alone[..., 3]
        behind = (whole >= 0.5) & (cover >= 0.5) & (deep < alone[..., 0] - 0.004)
        line = contour(whole, 0.5)
        beside = picture.spread(behind, max(2, round(max(self.width, self.height) / 150)))
        if behind.sum() > 0.98 * (whole >= 0.5).sum():
            return line, np.ones(len(line), bool), beside
        i, j = np.minimum(line.mean(1).astype(int), [self.width - 1, self.height - 1]).T[::-1]
        return line, beside[i, j], beside

    def depths(self, room, sun, light):
        """How far each dot of the model is, from 0 to 1. By now it wears the coat that tells that."""
        model = self.draw(room, sun, light, look_="Raw", depth="16")
        self.deep = model[..., 3], model[..., 0]

    def together(self, labels):
        """Every version's outline over one picture, each in a colour of its own."""
        names = [label + (f", half within {self.told(take['gap']['median'])}" + (f", widest {self.told(take['gap']['far'])}" if take["gap"]["far"] else "") if take["gap"] else "") for label, take in zip(labels, self.takes)]
        art = held.together(np.load(self.photo), [take["outline"] * self.scale for take in self.takes])
        plain = self.partners["together"] = self.add(11, "together", art, "all of them over the picture", "", None)
        # By itself a tile has to say which is which.
        each, line = max(1, self.width // 500), 34
        tall = self.height + line * math.ceil(len(names) / each) + 12
        page = Page(self.width, looks.named("survey"))
        page.panel(0, 0, self.width, tall, page.wears.colours["ground"], z=-1)
        page.picture(plain, 0, 0, self.width, self.height)
        for i, ((_, colour), name) in enumerate(zip(held.VERSIONS, names)):
            x, y = i % each * self.width / each + 8, self.height + 10 + i // each * line
            page.panel(x, y + 7, 30, 12, colour)
            name, size = fitted(name, page.style("label").face, 20, self.width / each - 58)
            Words(name, "label", size=size, most=1).put(page, x + 42, y, self.width / each - 58)
        order, _, *rest = self.rows[-1]
        keyed = plain.with_name(f"{plain.stem}-keyed.png")
        paint.paint(page.marks, self.width, tall, 1, str(keyed))
        self.rows[-1] = order, keyed, *rest
        return "together: " + ", ".join(f"{colour} {label}" for (colour, _), label in zip(held.VERSIONS, labels))

    def dressed(self, room, sun, light, label, style):
        """The same in clay, with or without the lines of its mesh."""
        model = self.draw(room, sun, light)
        self.takes[-1]["looks"][style] = self.add(5 + (style == "mesh"), f"{label}, {style}", grey(self.on_ground(model)), f"{label}   /   {style}", "", model[..., 3] >= 0.5)

    def distance(self, room, sun, light, label, near, far, points, size, report):
        """Where the model is nearer or farther than some other program took the picture to be. By now it wears the coat that tells how far away it is, from 0 to 1 between near and far metres.
        points: what sight.py measured. size: of the whole model, in metres."""
        named = "distance" if self.only else f"{self.title}, {label}, distance"  # by now every place has said the rest
        room.scene.cycles.use_denoising = False  # see lines
        model = self.draw(room, sun, light, look_="Raw", depth="16")
        room.scene.cycles.use_denoising = True
        solid = np.load(self.takes[-1]["cover"]) >= 0.5
        deep = np.where(solid, near + model[..., 0] * (far - near), far)
        both = solid & np.isfinite(self.value) & ~picture.spread(~solid, max(2, max(self.width, self.height) // 200))  # a guess blurs at an outline
        if self.plain:
            both &= ~picture.spread(~self.mask, max(2, max(self.width, self.height) // 200))
        if both.sum() < 64:
            report.append(f"  {named}: nothing of both in this frame")
            return
        v = self.view
        away = points @ v.rotation[2] + v.shift[2]
        places = v.project(points)
        inside_ = (away > 0) & (places >= 0).all(1) & (places < [v.width, v.height]).all(1)
        scales, many = distance.by_points(self.far_off, places[inside_], away[inside_], size)
        if scales:
            scale, unsure = distance.nearer(scales, self.value, deep, both)
            by = f"to scale by {many} of {inside_.sum()} measured points"
            by += ". They lie too close together in depth to say whether the file has distances or one divided by them, so that goes by the model" * unsure
        else:
            scale = distance.by_model(self.value, deep, both)
            by = "to scale by the model itself, so this can't tell if all of it is too flat or too deep"
        guess = scale.metres(self.value) if scale else self.value
        both &= np.isfinite(guess)
        if not scale or both.sum() < 64:
            report.append(f"  {named}: the file says the same for all of it")
            return
        off, found = distance.parted(guess, deep, both, 0.002 * size)
        unit_ = "mm" if self.counted else self.args.unit  # no picture's dots go into its depth
        long = 1000 / self.args.long
        says = [f"half within {told(found.half * long)} {unit_} of it, 95 % within {told(found.most * long)}"]
        for what, one in ("near", found.near), ("far", found.far):
            if one:
                x, y = np.array(one[0]) / self.scale + self.box[:2]
                says.append(f"{told(one[1] * long)} {unit_} too {what} around ({x:.0f}, {y:.0f})")
        if abs(found.deep - 1) >= 0.03 and scales:
            says.append(f"From front to back {100 * found.deep:.0f} % as deep as the picture")
        says = ". ".join([*says, by[0].upper() + by[1:]])
        report.append(f"  {named}: {says}")
        if self.args.stats:
            return
        if "distance" not in self.partners:  # the levels of the first version go for all
            low, high = np.percentile(np.concatenate([deep[both], guess[both]]), [1, 99])
            self.steps = low, high, (step := even((high - low) * long, 14) / long)
            shown = np.isfinite(self.value) & (self.mask if self.plain else solid)
            self.also["distance"] = f", a line every {told(step * long)} {unit_}"
            self.partners["distance"] = self.add(14, "picture, distance", distance.levels(np.where(shown, np.nan_to_num(guess), high), shown, low, high, step), f"{self.title}   /   how far away, as the file has it", f"a line every {told(step * long)} {unit_}", None)
        self.takes[-1]["parted"] = label, says, (off, deep, solid, both, *self.steps), max(found.most, 0.01 * size), long, unit_

    def parted(self):
        """Draw how far each version parts from the distances in the file, all by one scale, so that the redder one is further off."""
        full = max((take["parted"][3] for take in self.takes if "parted" in take), default=0)
        for take in self.takes:
            if "parted" in take:
                label, says, drawn, _, long, unit_ = take.pop("parted")
                from_ = f"rom {told(full * long)} {unit_} on"
                take["looks"]["distance"] = self.add(15, f"{label}, distance", distance.painted(*drawn, full), f"{label}   /   red: nearer than the picture, yellow: farther, fully f{from_}", says, None)
                take["distance"] = f"{says}. Full colour f{from_}"

    def lines(self, room, sun, light, label, size):
        """The model's lines over the picture. By now it wears the coat that tells how far away it is, from 0 to 1 over size metres."""
        room.scene.cycles.use_denoising = False  # it has no grain, and the filter would put a pattern on it that reads as steps
        model = self.draw(room, sun, light, look_="Raw", depth="16")
        room.scene.cycles.use_denoising = True
        take = self.takes[-1]
        solid = np.load(take["cover"]) >= 0.5  # the outline that was measured, and no other
        deep = np.where(solid, model[..., 0], 0) * size
        if solid.any():
            near, far = np.percentile(deep[solid], [2, 98])
            take["front"] = steps(deep, solid, max(0.02 * (far - near), 0.002 * size))
        rgb, thick = self.toned(np.load(self.photo), self.mask).copy(), max(1, round(max(self.width, self.height) / 900))
        for mask, colour in ((take["inside"] & ~picture.spread(take["front"], 2), SHADE), (take["front"], FRONT), (rim(solid), RIM)):
            line = picture.spread(mask, thick)
            if colour is not SHADE:
                rgb[picture.spread(line, 1)] = (0.02, 0.1, 0.15)
            rgb[line if colour is not SHADE else mask] = colour
        self.add(2, f"{label}, lines", rgb, f"{label}   /   lines", take["note"], None)


def sheet(details, path):
    """The tiles alone: a column for each place, or one place's tiles side by side. Traced shapes have others than places, and rows of their own."""
    counted = any(d.counted for d in details)
    gap, rows = 64 if counted else 16, []
    for some in ([d for d in details if not d.trace], [d for d in details if d.trace]):
        some = [d for d in some if d.rows]
        for d in some:
            d.rows.sort(key=lambda row: row[0])
        if len(some) == 1:
            one, = some
            many = min(max(round(math.sqrt(len(one.rows) * one.height / one.width)), 1), 4, len(one.rows))
            rows += [[(one, row) for row in one.rows[i : i + many]] for i in range(0, len(one.rows), many)]
        for start in range(0, len(some) if len(some) > 1 else 0, 3):
            # One that has fewer, such as a view that another program guessed no distance for, leaves its place empty.
            rows += [[(d, row) if row else None for d, row in zip(some[start : start + 3], across)] for across in zip_longest(*(d.rows for d in some[start : start + 3]))]
            rows.append([])
    if not any(rows):
        raise Problem("none of these places has anything to draw with this --as")
    wide, across = max(460, max(d.width for d in details)), max(map(len, rows))
    page = Page((wide + gap) * across + gap, looks.named("survey"))
    tall = {image: asking.picture_size(image)[1] for d in details for _, image, *_ in d.rows}  # one with a key under it is taller
    y = gap
    for row in rows:
        row = [(i, *cell) for i, cell in enumerate(row) if cell]
        notes = [Words(one[3], "note", size=18, most=3) for *_, one in row]
        head = math.ceil(40 + 14 * counted + max((note.tall(page, wide) for note in notes), default=0))
        for (i, d, (_, image, title, _, _)), note in zip(row, notes):
            x = gap + i * (wide + gap)
            title, size = fitted(title, page.style(style := "title" if title.startswith(d.title) else "label").face, 24, wide)
            Words(title, style, size=size, most=1).put(page, x, y, wide)
            note.put(page, x, y + 33, wide)
            page.picture(image, x + (wide - d.width) // 2, y + head, d.width, tall[image], z=2)
            if counted:
                held.framed(page, d.box, d.each, d.counted, x + (wide - d.width) // 2, y + head, d.width, 7)
        y += max(tall[one[1]] for *_, one in row) + head + gap if row else gap
    page.panel(0, 0, page.wide, y, page.wears.colours["ground"], z=-1)
    paint.paint(page.marks, page.wide, y, 1, path)


def depths(details, room, sun, lights, parts, label, report):
    """Hold each traced shape against the model. Whatever is a part of it has to be told from what stands before it, which takes how deep everything lies."""
    some = [detail for detail in details if detail.trace]  # how deep everything lies goes by the part alone, since a lid may lie close on it
    if any(parts.get(detail.trace.part) is not None for detail in some):
        room.coat = studio.plain_material("depth")
        studio.cover(room.coat)
        off = [studio.recoat(material, "depth") for material in bpy.data.materials if material.users and material is not room.coat]
        room.scene.cycles.use_denoising = False  # see lines
    for detail in some:
        light, part = lights.get(detail.name, (-1, 1, 1)), parts.get(detail.trace.part)
        if part is not None:
            stretched(detail.view, part.reshape(-1, 3) / unit())
            detail.depths(room, sun, light)
        detail.match(room, sun, light, label, part, report)
    if any(parts.get(detail.trace.part) is not None for detail in some):
        room.scene.cycles.use_denoising = True
        for one in off:
            one()


def stretched(view, corners):
    """Have the coat that tells depth go from black to white over these places, as seen from there. Gives how many metres away black and white are."""
    away = corners @ view.rotation[2] + view.shift[2] / unit()
    near, far = max(0, away.min()), away.max()
    near, far = (near + far) / 2 + np.array([-0.5, 0.5]) * max(far - near, 1e-2 * far)  # a flat one still needs a little room
    near -= (far - near) / 8  # nothing may come out black, which looks like a card that failed
    studio.stretch(near, far)
    return near * unit(), far * unit()


def dress(details, room, sun, lights, label, asked, points, size, report):
    """Every look that gives the model something else to wear. It takes each off again, so that none depends on what else was asked for."""
    styles = [style for style in ("clay", "mesh", "lines", "distance") if style in asked]
    if styles:
        studio.cover(bpy.data.materials.new("unpainted"))
    for style in styles:
        off = [studio.recoat(material, "depth" if style in ("lines", "distance") else style) for material in bpy.data.materials if material.users]
        for detail in details:
            if style not in detail.looks:
                continue
            light = lights.get(detail.name, (-1, 1, 1))
            if style in ("clay", "mesh"):
                detail.dressed(room, sun, light, label, style)
                continue
            near, far = stretched(detail.view, np.array([ob.matrix_world @ Vector(corner) for ob in room.objects for corner in ob.bound_box]))
            if style == "lines":
                detail.lines(room, sun, light, label, far - near)
            else:
                detail.distance(room, sun, light, label, near, far, points, size, report)
        for one in off:
            one()


def alone(path):
    """A picture that nobody has measured yet, as the only view."""
    tall, wide = picture.load(path).shape[:2]
    return views.Seen({Path(path).stem: views.View(path, [0, 0, wide, tall])})


def run(work, args):
    seen = views.load(args.measured) if args.measured.lower().endswith(".json") else alone(args.measured)
    report = [f"Outline gaps within each crop in source pixels. Approximate {args.unit} at the selected depth."] * bool(args.models)
    for v in seen.values():
        art = Path(v.art)
        if not art.is_absolute():
            art = Path(args.measured).parent / art
        if not art.exists():
            art = Path(args.measured).parent / art.name
        v.art = str(art)
        if not args.stats and Path(args.out).exists() and art.samefile(args.out):
            raise ValueError(f"{art} is a reference and stays as it is")
    (work / "read.json").write_text(json.dumps([v.art for v in seen.values()]), encoding="utf-8")
    if not args.models:
        details = [Detail(work, j, seen[key], key, *rest, None, args) for j, (key, *rest) in enumerate(places(seen, args.places_list, report, None))]
        report += [f"{d.title}: {d.info}" for d in details]
    if strange := set(args.depths) - set(seen):
        raise ValueError(f"--depth {min(strange)}=...: choose from {', '.join(seen)}")
    lights, missing = {}, ()
    for item in args.light:
        name, _, direction = item.partition("=")
        light = tuple(map(float, direction.split(",")))
        if name not in seen or len(light) != 3 or not 0 < math.hypot(*light) < math.inf:
            raise ValueError(f"give VIEW=RIGHT,UP,OUT with a nonzero direction for {', '.join(seen)}")
        lights[name] = light
    door.KEEPS = args.ground
    for i, model in enumerate(args.models):
        subject = scene.Subject(Path(model["file"]))
        if subject.aside:
            report.append(belongings.left_out(model["name"] or revisions.beside(model["file"]).stem, sorted(ob.name for ob in subject.aside)))
        if not i:
            found = [(*one, None) for one in places(seen, args.places_list, report, subject)] if args.places_list or not args.traces else []
            found += traced(seen, list(matched.read(args.traces)), report, subject) if args.traces else []
            details = [Detail(work, j, seen[key], key, *rest, args) for j, (key, *rest) in enumerate(found)]
            missing, why = {detail.trace.part for detail in details if detail.trace and detail.trace.part}, {}
            if not details:
                raise ValueError("no views in this file")
            if unused := set(args.depths) - {detail.name for detail in details}:
                raise Problem(f"--depth {min(unused)}=...: none of the places you ask for is in that view")
            for detail in details:
                detail.only = len(details) == 1
            report.extend(f"{d.title}: {d.info} ({d.method})" for d in details)
            if any(d.width < d.box[2] or d.height < d.box[3] for d in details):
                report.append("Gaps measured on reduced tiles. One tile pixel spans 1 / zoom source pixels.")
            if any(d.method == "plain rim estimate" for d in details):
                report.append("A plain rim estimates the background. Shadows and similar colours can change the outline.")
        parts = {}
        for name in {detail.trace.part for detail in details if detail.trace and detail.trace.part}:
            try:
                parts[name] = measure.surface(subject.parts, name)
                missing.discard(name)
            except Problem as error:
                parts[name] = None  # this version has none
                why[name] = error
        for detail in details:
            if detail.unit == "px" and detail.trace and parts.get(detail.trace.part) is not None:
                detail.scaled(size_at(detail.view, subject, detail.trace.part))
        size = subject.size
        del subject
        if args.engine == "auto":
            (work / "gpu").touch()
        room = Room(None, engine=args.engine)
        look._world((0.38, 0.38, 0.38))
        sun = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
        room.scene.collection.objects.link(sun)
        sun.data.energy, sun.data.angle = 3, 0.2
        label = model["name"] or revisions.beside(model["file"]).stem
        for detail in details:
            detail.measure(room, sun, lights.get(detail.name, (-1, 1, 1)), label, report)
        depths(details, room, sun, lights, parts, label, report)
        dress(details, room, sun, lights, label, args.looks, np.array(list(seen.points.values()), float).reshape(-1, 3), size, report)
        (work / "gpu").unlink(missing_ok=True)
        report.extend(room.notes)
        device = "GPU (EEVEE)" if room.engine == "quick" else "CPU"
        if room.engine == "gpu" and room.scene.cycles.device == "GPU":
            prefs = bpy.context.preferences.addons["cycles"].preferences
            cards = [d.name for d in prefs.devices if d.use and d.type == prefs.compute_device_type]
            if not cards:
                raise RuntimeError("no active Cycles card")
            device = f"GPU {prefs.compute_device_type} {', '.join(cards)}"
        report.append(f"{label}: {device}")
    for name in sorted(missing):
        raise ValueError(f"no version has that part: {why[name]}")
    for detail in details:
        detail.parted()
        if "together" in detail.looks:
            report.append(f"{detail.title}, {detail.together([model['name'] or revisions.beside(model['file']).stem for model in args.models])}")
    if args.pictures:
        (work / "tiles").mkdir()
        for detail in details:
            for path, what in [(path, what) for _, path, _, _, what in detail.rows] + detail.maps:
                name = asking.slug(what)
                while (work / "tiles" / f"{name}.png").exists():
                    name += "-again"
                shutil.copyfile(path, work / "tiles" / f"{name}.png")
    if args.stats:
        pass
    elif args.bare:
        sheet(details, work / "sheet.png")
    else:
        labels = [model["name"] or held.said(model["file"]) for model in args.models]
        held.draw(details, labels, str(work / "sheet.png"), work, args)
    return "\n".join(report) + "\n"


if __name__ == "__main__":
    folder = Path(sys.argv[-1])
    try:
        result = run(folder, SimpleNamespace(**json.loads((folder / "request.json").read_text(encoding="utf-8"))))
    except RuntimeError as error:
        if (folder / "gpu").exists():
            raise  # look.run_blender retries a failed graphics context in a fresh process
        result = f"error: {error}"
    except (OSError, Problem) as error:
        result = f"error: {error}"
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, ArithmeticError) as error:
        result = f"error: check the measurements, places and traces: {error}"
    (folder / "report.txt").write_text(result, encoding="utf-8")
