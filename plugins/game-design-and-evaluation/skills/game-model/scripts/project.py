"""Paints a model for paint.py, inside Blender's Python. Runs on the CPU."""

import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

from mathutils import Euler
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas import Shift, layout, mix, raster, unwrap
from glb import Model
from measure import Problem
import picture
import studio

GRAZING = 0.25  # cosine of the flattest angle worth painting from
CORNERS = np.array([[0, 0], [1, 0], [0, 1], [1, 1]])
NOTHING = np.iinfo(np.uint64).max


class Solid:
    """Every triangle of the model, whether it gets painted or only stands in the way."""

    def __init__(self, parts):
        faces = [len(p.faces) for p in parts]
        self.xyz = np.concatenate([p.xyz for p in parts])
        self.part = np.repeat(np.arange(len(parts)), faces)
        normals = np.concatenate([p.normals * (-1 if p.mirrored else 1) for p in parts])
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)
        self.both = np.repeat([p.material.get("doubleSided", False) for p in parts], faces)


class View:
    """What one camera sees of a solid. The triangle behind every pixel, its part and how deep it lies."""

    def __init__(self, solid, matrix, clip, size):
        self.matrix, self.size = matrix, size
        self.pixel = 1 / np.linalg.norm(matrix[0, :3])
        # Like the guide, look through the backs of single-sided surfaces.
        self.facing = -(solid.normals @ matrix[2, :3])
        self.facing[solid.both] = np.abs(self.facing[solid.both])
        self.faces = np.flatnonzero(self.facing > 0)
        self.at = self.place(solid.xyz[self.faces])
        near, far = clip
        nearest = np.full(size * size, NOTHING, np.uint64)
        for (y, x), i, weights in self.samples():
            depth = np.einsum("ij,ij->i", weights, self.at[i, :, 2])
            ok = (depth > near) & (depth < far)
            # Depth fills the high bits, so the smallest number is the nearest triangle.
            level = ((depth[ok] - near) / (far - near) * 2**31).astype(np.uint64) << np.uint64(32)
            np.minimum.at(nearest, (y * size + x)[ok], level | i[ok].astype(np.uint64))
        nearest = nearest.reshape(size, size)
        self.solid = nearest != NOTHING
        self.index, self.face, self.part = np.full((3, size, size), -1)
        self.depth = np.full((size, size), np.inf)
        shown = nearest[self.solid]
        self.index[self.solid] = shown & np.uint64(0xFFFFFFFF)
        self.depth[self.solid] = (shown >> np.uint64(32)).astype(float) / 2**31 * (far - near) + near
        self.face[self.solid] = self.faces[self.index[self.solid]]
        self.part[self.solid] = solid.part[self.face[self.solid]]

    def place(self, points):
        """Column, row and depth."""
        return points @ self.matrix[:, :3].T + self.matrix[:, 3]

    def samples(self):
        return raster((self.at[..., :2] + 0.5) / self.size, self.size)

    def cuts(self):
        """Where a pixel and the next, down and to the right, show different parts or jump in depth."""
        b, c = (self.at[:, 1:] - self.at[:, :1]).transpose(1, 0, 2)
        with np.errstate(invalid="ignore", divide="ignore"):
            slopes = np.stack(
                [b[:, 0] * c[:, 2] - b[:, 2] * c[:, 0], b[:, 2] * c[:, 1] - b[:, 1] * c[:, 2]]
            ) / (b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0])
        steepest = 4 * self.pixel
        slopes = np.nan_to_num(slopes).clip(-steepest, steepest)
        for axis, slope in enumerate(slopes[:, self.index]):
            part, depth, after = (np.roll(a, -1, axis) for a in (self.part, self.depth, slope))
            with np.errstate(invalid="ignore"):
                step = depth - self.depth
                jump = np.minimum(np.abs(step - slope), np.abs(step - after))
            # Two sides of a crease may differ by half of their change in slope. More is a gap.
            cut = (part != self.part) | (jump > self.pixel + np.abs(slope - after) / 2)
            np.swapaxes(cut, 0, axis)[-1] = True
            yield cut

    def look(self, points, face, part):
        """The pixels around each point and how much of each to take. None where something hides it."""
        at = self.place(points)
        corner = np.floor(at[:, :2]).astype(int)[:, None] + CORNERS
        x, y = corner.clip(0, self.size - 1).transpose(2, 0, 1)
        cosine = self.facing[face].clip(GRAZING, 1)
        slack = self.pixel * (1 + 2 * np.sqrt(1 / cosine**2 - 1))
        same = (self.part[y, x] == part[:, None]) & (np.abs(self.depth[y, x] - at[:, 2:]) < slack[:, None])
        share = ((1 - np.abs(at[:, None, :2] - corner)).prod(2) + 1e-6) * same
        return (y, x), share / np.maximum(share.sum(1, keepdims=True), 1e-9)


def read_painting(guide, art, camera, solid):
    """A painting on its view, lined up with the model and clean where one part passes another."""
    paint, name = picture.load(art), Path(art).name
    width = camera["width_px"]
    if len(paint) != paint.shape[1]:
        raise Problem(f"{name} needs a square painting with the same framing as its guide")
    matrix = np.array(camera["world_to_pixel"], dtype=float)
    if matrix.shape != (3, 4) or not np.isfinite(matrix).all():
        raise Problem("draw the original guide again with look.py --view")
    size = len(paint)
    scale = size / width
    matrix[:2] *= scale
    matrix[:2, 3] += (scale - 1) / 2
    view = View(solid, matrix, camera["clip_m"], size)
    drawn = np.abs(picture.resize(picture.load(guide), size) - picture.to_srgb(np.array(studio.BACKDROP))).max(2)
    stray = (drawn > 0.1) & ~picture.spread(view.solid, 2)
    if not view.solid.any() or stray.sum() > 0.02 * view.solid.sum():
        raise Problem(f"{Path(guide).name} shows a different model or pose. Draw it again from this file")
    try:
        paint, subject, note = picture.fit(view.solid, paint)
    except Problem as problem:
        raise Problem(f"{name}: {problem}") from problem
    # Outlines inside the model slip too. Near one, a part takes its colour from a little further in.
    cuts = list(view.cuts())
    edge = cuts[0] | cuts[1] | np.roll(cuts[0], 1, 0) | np.roll(cuts[1], 1, 1)
    reach = max(1, round(size / 400))
    edge = picture.spread(edge, reach - 1)
    picture.pad(paint, subject & ~edge, 2 * reach, cuts)
    calm = ~picture.spread(edge, size // 100)
    paint = np.dstack([paint, picture.tone(paint, subject), subject, calm]).astype(np.float32)
    return SimpleNamespace(view=view, paint=paint, note=f"{name}: {note}")


def original(model, part, index, weights, images):
    """The colour these points already have."""
    pbr = part.material.get("pbrMetallicRoughness", {})
    attrs = part.primitive["attributes"]
    rgb = np.tile(pbr.get("baseColorFactor", [1] * 4)[:3], (len(index), 1)).astype(np.float32)
    faces = part.faces[index]
    if "COLOR_0" in attrs:
        rgb *= mix(model.floats(attrs["COLOR_0"])[:, :3], faces, weights)
    if "baseColorTexture" in pbr:
        info = pbr["baseColorTexture"]
        texture = model.doc["textures"][info["index"]]
        if info.get("extensions") or "source" not in texture:
            raise Problem("bake texture transforms and embed PNG or JPEG colours before painting")
        key = texture["source"]
        if key not in images:
            src = model.doc["images"][key]
            name = Path.cwd() / ("source.png" if src["mimeType"] == "image/png" else "source.jpg")
            name.write_bytes(model.view(src["bufferView"]))
            img = picture.load(name)
            images[key] = picture.to_linear(img)
        img = images[key]
        uv = mix(model.floats(attrs["TEXCOORD_" + str(info.get("texCoord", 0))]), faces, weights)
        sampler = model.doc["samplers"][texture["sampler"]] if "sampler" in texture else {}
        rgb *= picture.sample(img, uv * img.shape[1::-1] - 0.5, sampler)
    return picture.to_srgb(rgb)


def project(solid, paintings, face, weights, rgb):
    """Paint these surface points from the views that saw them.

    Returns which were reached, and which of those lie well away from any other part.
    """
    points = mix(solid.xyz, face, weights)
    best, total = np.zeros(len(face)), np.zeros(len(face))
    tones = np.zeros_like(rgb)
    sure = np.zeros(len(face), bool)
    for painting in paintings:
        view = painting.view
        col, row, _ = view.place(points).T
        facing = view.facing[face]
        border = np.minimum(np.minimum(col, view.size - 1 - col), np.minimum(row, view.size - 1 - row)) / view.size
        # Paint landing at a grazing angle smears. A close view fades out where its picture ends.
        score = facing**2 / view.pixel * (border / 0.05).clip(0, 1)
        ids = np.flatnonzero((score > 0) & (facing > GRAZING))
        (y, x), share = view.look(points[ids], face[ids], solid.part[face[ids]])
        color = np.einsum("ij,ijk->ik", share, painting.paint[y, x])
        keep = color[:, 6] > 0.95
        ids, color = ids[keep], color[keep]
        # Paintings differ in brightness. Views that look about as squarely share theirs, so none ends in a step.
        part = facing[ids] ** 8 * (border[ids] / 0.2).clip(0, 1)
        tones[ids] += color[:, 3:6] * part[:, None]
        total[ids] += part
        # One view supplies the detail. Averaging two paintings would draw every mark twice.
        wins = score[ids] > best[ids]
        ids, color = ids[wins], color[wins]
        rgb[ids] = color[:, :3] - color[:, 3:6]
        best[ids], sure[ids] = score[ids], color[:, 7] > 0.95
    hit = best > 0
    rgb[hit] = (rgb[hit] + tones[hit] / total[hit, None]).clip(0, 1)
    return hit, sure


def sides(solid, count):
    """What shows from each side look.py draws, whichever sides were painted."""
    for label, az, el in studio.SIDES + studio.CORNERS:
        basis = np.asarray(Euler((np.deg2rad(90 - el), 0, np.deg2rad(az))).to_matrix())
        points = solid.xyz @ basis
        low, high = points[:count].min((0, 1)), points[:count].max((0, 1))
        if np.min((high - low)[:2]) < 1e-7:
            continue
        right, up = 84 / (high - low)[:2]
        top = points[..., 2].max()
        matrix = np.column_stack(
            (basis.T * [[right], [-up], [-1]], (-low[0] * right - 0.5, high[1] * up - 0.5, top))
        )
        yield label.lower(), View(solid, matrix, (-1e-3, top - points[..., 2].min() + 1e-3), 84)


def coverage(views, count, uv, painted):
    """How much of what shows from each side has paint on it."""
    for label, view in views:
        seen = covered = 0
        for at, i, weights in view.samples():
            shown = (view.index[at] == i) & (view.faces[i] < count)
            spot = mix(uv, view.faces[i[shown]], weights[shown])
            x, y = (spot * len(painted)).astype(int).clip(0, len(painted) - 1).T
            seen += len(x)
            covered += painted[y, x].sum()
        if seen:
            yield label, covered / seen


def run(args, work):
    try:
        model = Model(args.model, args.only)
    except (KeyError, IndexError, TypeError, ValueError, struct.error) as error:
        raise Problem(f"can't read this file as a GLB ({type(error).__name__}: {error}). Export it again") from error
    size = args.size
    solid = Solid(model.targets + [p for p in model.parts if not p.selected])
    count = sum(len(p.faces) for p in model.targets)
    views = list(sides(solid, count))
    paintings = [read_painting(*pair, solid) for pair in args.view]
    uv = layout(model, size)
    kept = uv is not None
    if kept or not model.other_textures():
        model.channel = 0
    if not kept:
        shown = np.concatenate([view.face.ravel() for _, view in views])
        uv = unwrap(model.targets, size, np.isin(np.arange(count), shown))
    atlas = np.zeros((size, size, 3), np.float32)
    filled, reached = np.zeros((2, size, size), bool)
    shift, images, start = Shift(model.targets), {}, 0
    for part in model.targets:
        chart = uv[start : start + len(part.faces)]
        for at, index, weights in raster(chart, size, filled):
            old = original(model, part, index, weights, images)
            rgb = old.copy()
            reached[at], sure = project(solid, paintings, index + start, weights, rgb)
            shift.add(index + start, weights, old, rgb, sure)
            atlas[at], filled[at] = rgb, True
        model.set_uv(part, None if kept else chart)
        start += len(part.faces)
    if not reached.any():
        raise Problem("none of the paint reached the model, check the guides and the names after --only")
    tone = shift.spread()
    for at, face, weights in raster(uv, size):
        bare = ~reached[at]
        y, x = at[0][bare], at[1][bare]
        atlas[y, x] = (atlas[y, x] + tone(face[bare], weights[bare])).clip(0, 1)
    if kept:
        space = "the texture space it had"
    elif model.channel:
        space = (
            "beside the first, which its other textures use. Godot and some other engines read only one, "
            "so bake the others into this one for them"
        )
    else:
        space = "a new texture space, because the old one was missing, repeated or shared"
    lines = [painting.note for painting in paintings]
    lines.append(f"colour map: {size} px, TEXCOORD_{model.channel}, {space}")
    found = dict(coverage(views, count, uv, reached))
    lines.append("painted, of what shows from each side: " + ", ".join(f"{k} {v:.0%}" for k, v in found.items()))
    barest = [name for name in ("front", "left", "back", "right", "top") if found.get(name, 1) < 0.85]
    if barest:
        lines.append(f"barest: {', '.join(barest)}. Only a painting of that side gives it new detail")
    if any(p.material.get("alphaMode", "OPAQUE") != "OPAQUE" for p in model.parts):
        lines.append("left alone: see-through materials, and whatever they cover from the side it was painted")
    picture.pad(atlas, filled)
    path = work / "atlas.png"
    picture.save(atlas, path)
    model.save(path.read_bytes(), work / "out.glb")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    scratch = Path(sys.argv[-1])
    request = SimpleNamespace(**json.loads((scratch / "request.json").read_text(encoding="utf-8")))
    try:
        text = run(request, scratch)
    except (Problem, OSError) as error:
        text = f"error: {error}"
    (scratch / "report.txt").write_text(text, encoding="utf-8")
