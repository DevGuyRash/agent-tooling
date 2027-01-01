"""Fixed, off-centre photographs and their outline distances. Inside Blender for beside.py."""

import json
import math
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

import bpy
from mathutils import Vector, kdtree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import asking
from gde import door, held, look
import looks
from looks.survey.gauge import told
from measure import Problem, unit
from paper import Page, Words, paint
from photo.taking import Room
import picture
import scene
import studio
from studio import region
import views


def places(seen, specs, report, subject):
    """Resolve once, with the first version open. All rectangles are local to a sight view."""
    if not specs:
        for name, v in seen.items():
            yield name, "Whole", (0, 0, v.width, v.height), None, None
    for spec in specs:
        fields = spec.split(",")
        name = fields[0]
        if len(fields) > 6 or not spec:
            raise ValueError(f"expected a place or VIEW,X,Y,W,H[,ZOOM], got {spec!r}")
        if len(fields) in (5, 6):
            if name not in seen:
                raise ValueError(f"unknown view {name}, choose from {', '.join(seen)}")
            yield name, "Detail", tuple(map(int, fields[1:5])), float(fields[5]) if len(fields) == 6 else None, None
            continue
        size = subject.size * 0.06
        if len(fields) in (3, 4):
            center = np.array(fields[:3], float)
        elif name in seen.points:
            center = seen.points[name]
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
RIM, FRONT, SHADE = (0, 0.95, 1), (0.45, 1, 0.1), (0.96, 0.24, 0.58)  # its outline, the rim of what stands in front of the rest of it, and a strong change of shade


def rim(mask):
    """Inside pixels along an actual transition. The cut itself is never an edge."""
    return mask & picture.spread(~mask, 1)


def gaps(a, b, step, between):
    """How far apart two outlines are, and the widest gap from one to the other as places from the left and the top. between: where only one of the two has something, which such a gap has to cross.
    Otherwise a bright spot inside that was taken for a hole would be the widest."""
    def toward(one, other):
        tree = kdtree.KDTree(len(other))
        for i, point in enumerate(other):
            tree.insert(point, i)
        tree.balance()
        found = [tree.find(p) for p in one]
        return np.array([p[:2] for p in one]), np.array([p[0][:2] for p in found]), np.array([p[2] for p in found])

    if not a.any() or not b.any():
        return None
    x, y = ([(i, j, 0) for i, j in np.argwhere(mask) * step] for mask in (a, b))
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
    return np.repeat((rgb @ np.float32([0.21, 0.72, 0.07]))[..., None], 3, 2)


def crests(strength, along, least):
    """Where something changes most, one dot wide. along: for each axis, where it changes that way."""
    found = np.zeros(strength.shape, bool)
    for axis, here in enumerate(along):
        found |= here & (strength > np.roll(strength, 1, axis)) & (strength >= np.roll(strength, -1, axis))
    return found & (strength > least)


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
    def __init__(self, work, index, view, name, label, box, zoom, mm, args):
        self.view, self.name, self.mm = view, name, mm
        self.place, self.title = label, f"{name}   /   {label}"
        self.box = x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x + w > view.width or y + h > view.height:
            raise ValueError(f"{box} must be inside {name} ({view.width} x {view.height})")
        scale = zoom if zoom is not None else args.size / max(w, h)
        self.width, self.height = round(w * scale), round(h * scale)
        if min(self.width, self.height) < 4 or max(self.width, self.height) > 4096:
            raise ValueError("choose a box and zoom giving 4 to 4096 pixels on either side")
        self.info = f"({x}, {y})  ·  {w} × {h} px  ·  {scale:.3g}×"
        if mm:
            self.info += f"  ·  ~{mm:.3g} mm/px"
        self.rows, self.takes, self.work, self.index, self.args = [], [], work, index, args
        left, top, width, height = view.crop
        art = picture.load(view.art)[top : top + height, left : left + width]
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
            background = picture.paper(plain, gaps=True)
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
        if {"color", "lines", "apart"} & set(args.looks):
            self.back = self.add(0, "picture", tile[..., :3], self.title, self.info, self.mask)
        if GREY & set(args.looks):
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
        (x, y, w, h), looks_ = self.box, self.args.looks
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
            if self.mm:
                note += f"  ·  ~{told(median * self.mm)} / {told(most * self.mm)} mm"
            if gap["far"]:
                across, down = gap["start"] + self.box[:2]
                widest = f"  ·  widest {gap['far']:.2f} px" + (f", ~{told(gap['far'] * self.mm)} mm," if self.mm else "") + f" at ({across:.0f}, {down:.0f})"
        report.append(f"{self.title} {self.box} / {label}: {note}{widest}")
        take = dict(gap=gap, note=note, looks={}, art=self.work / f"{self.index}-{len(self.takes)}-model.png", cover=self.work / f"{self.index}-{len(self.takes)}-cover.npy")
        look.save(take["art"], self.toned(self.on_ground(model), alpha[..., 0] >= 0.5))
        np.save(take["cover"], alpha[..., 0].astype(np.float32))
        self.takes.append(take)
        inside = np.zeros_like(edge)
        if "lines" in looks_ or not self.plain:
            # Strong changes of shade show details even inside a solid crop. Only the silhouette enters the measurement.
            lightness = model[..., :3] @ np.float32([0.21, 0.72, 0.07])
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
        if "grey" in looks_:
            take["looks"]["grey"] = self.add(4, f"{label}, grey", grey(over), f"{label}   /   grey", note, alpha[..., 0] >= 0.5)

    def dressed(self, room, sun, light, label, style):
        """The same in clay, with or without the lines of its mesh."""
        model = self.draw(room, sun, light)
        self.takes[-1]["looks"][style] = self.add(5 + (style == "mesh"), f"{label}, {style}", grey(self.on_ground(model)), f"{label}   /   {style}", "", model[..., 3] >= 0.5)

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
        rgb, thick = picture.artwork(self.back), max(1, round(max(self.width, self.height) / 900))
        for mask, colour in ((take["inside"] & ~picture.spread(take["front"], 2), SHADE), (take["front"], FRONT), (rim(solid), RIM)):
            line = picture.spread(mask, thick)
            if colour is not SHADE:
                rgb[picture.spread(line, 1)] = (0.02, 0.1, 0.15)
            rgb[line if colour is not SHADE else mask] = colour
        self.add(2, f"{label}, lines", rgb, f"{label}   /   lines", take["note"], None)


def sheet(details, path):
    gap, across = 16, min(3, len(details))
    wide = max(460, max(d.width for d in details))
    page = Page((wide + gap) * across + gap, looks.plain("#15212e", "bold"))
    y = gap
    for d in details:
        d.rows.sort(key=lambda row: row[0])
    for start in range(0, len(details), across):
        group = details[start : start + across]
        for row in range(len(group[0].rows)):
            for i, d in enumerate(group):
                _, image, title, note, _ = d.rows[row]
                x = gap + i * (wide + gap)
                Words(title, colour="#66e0e5" if title.startswith(d.title) else "#ffffff", size=24, most=1).put(page, x, y, wide)
                Words(note, colour="#c2d0dc", size=18, most=1).put(page, x, y + 33, wide)
                page.picture(image, x + (wide - d.width) // 2, y + 64, d.width, d.height)
            y += max(d.height for d in group) + 64 + gap
        y += gap
    page.panel(0, 0, page.wide, y, "#15212e", z=-1)
    paint.paint(page.marks, page.wide, y, 1, path)


def dress(details, room, sun, lights, label, asked):
    """Every look that gives the model something else to wear. It takes each off again, so that none depends on what else was asked for."""
    styles = [style for style in ("clay", "mesh", "lines") if style in asked]
    if styles:
        studio.cover(bpy.data.materials.new("unpainted"))
    for style in styles:
        off = [studio.recoat(material, "depth" if style == "lines" else style) for material in bpy.data.materials if material.users]
        corners = np.array([ob.matrix_world @ Vector(corner) for ob in room.objects for corner in ob.bound_box])
        for detail in details:
            light = lights.get(detail.name, (-1, 1, 1))
            if style != "lines":
                detail.dressed(room, sun, light, label, style)
                continue
            away = corners @ detail.view.rotation[2] + detail.view.shift[2] / unit()
            near, far = max(0, away.min()), away.max()
            near -= max(far - near, 1e-3 * far) / 8  # nothing may come out black, which looks like a card that failed
            studio.stretch(near, far)
            detail.lines(room, sun, light, label, (far - near) * unit())
        for one in off:
            one()


def run(work, args):
    seen = views.load(args.measured)
    report = ["Outline gaps within each crop in source pixels. Approximate mm at the selected depth."]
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
    lights = {}
    for item in args.light:
        name, _, direction = item.partition("=")
        light = tuple(map(float, direction.split(",")))
        if name not in seen or len(light) != 3 or not 0 < math.hypot(*light) < math.inf:
            raise ValueError(f"give VIEW=RIGHT,UP,OUT with a nonzero direction for {', '.join(seen)}")
        lights[name] = light
    for i, model in enumerate(args.models):
        subject = scene.Subject(Path(model["file"]))
        if stage := door.set_aside(model["file"]):
            subject.read()
            report.append(f"{model['name'] or Path(model['file']).stem}: left out {', '.join(sorted(ob.name for ob in stage))} as what it was photographed on")
        if not i:
            details = [Detail(work, j, seen[key], key, *rest, args) for j, (key, *rest) in enumerate(places(seen, args.places_list, report, subject))]
            if not details:
                raise ValueError("no views in this file")
            report.extend(f"{d.title}: {d.info} ({d.method})" for d in details)
            if any(d.width < d.box[2] or d.height < d.box[3] for d in details):
                report.append("Gaps measured on reduced tiles. One tile pixel spans 1 / zoom source pixels.")
            if any(d.method == "plain rim estimate" for d in details):
                report.append("A plain rim estimates the background. Shadows and similar colours can change the outline.")
        del subject
        if args.engine == "auto":
            (work / "gpu").touch()
        room = Room(None, engine=args.engine)
        look._world((0.38, 0.38, 0.38))
        sun = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
        room.scene.collection.objects.link(sun)
        sun.data.energy, sun.data.angle = 3, 0.2
        label = model["name"] or Path(model["file"]).stem
        for detail in details:
            detail.measure(room, sun, lights.get(detail.name, (-1, 1, 1)), label, report)
        dress(details, room, sun, lights, label, args.looks)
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
    if args.pictures:
        (work / "tiles").mkdir()
        for detail in details:
            for _, path, _, _, what in detail.rows:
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
        result = f"error: check the sight.py measurements and places: {error}"
    (folder / "report.txt").write_text(result, encoding="utf-8")
