"""The flat picture a model wears. Finds or makes its layout and walks its pixels."""

import bpy
import numpy as np

from measure import Problem


def mix(values, corners, weights):
    """Blend what a triangle's three corners have."""
    return np.einsum("ij,ijk->ik", weights, values[corners])


def raster(triangles, size, filled=None):
    """Batches of pixels with the triangle each lies in and the weights of its corners.

    Triangles come in units of the picture's width. Pixels count from the top left.
    """
    hit = np.zeros(len(triangles), bool)
    a, b, c = (triangles.astype(float) * size - 0.5).transpose(1, 0, 2)
    b, c = b - a, c - a
    det = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
    low = np.ceil(triangles.min(1) * size - 0.5).astype(int).clip(0, size)
    high = np.floor(triangles.max(1) * size - 0.5).astype(int).clip(-1, size - 1)
    width, height = (high - low + 1).clip(0).T
    end = np.cumsum(width * height, dtype=np.int64)
    total = int((width * height).sum())
    for start in range(0, total, 300000):
        step = np.arange(start, min(total, start + 300000))
        i = np.searchsorted(end, step, side="right")
        row, col = np.divmod(step - end[i], width[i])
        x, y = low[i, 0] + col, high[i, 1] + 1 + row
        dx, dy = x - a[i, 0], y - a[i, 1]
        with np.errstate(invalid="ignore", divide="ignore"):
            u = (dx * c[i, 1] - dy * c[i, 0]) / det[i]
            v = (dy * b[i, 0] - dx * b[i, 1]) / det[i]
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        if inside.any():
            hit[i[inside]] = True
            yield (y[inside], x[inside]), i[inside], np.stack([1 - u - v, u, v], 1)[inside]

    if filled is not None:
        # Even a whole narrow bevel can fall between pixel centres. Seed its gutter.
        unseen = np.flatnonzero(~hit)
        x, y = (triangles[unseen].mean(1) * size).astype(int).clip(0, size - 1).T
        empty = ~filled[y, x]
        if empty.any():
            yield (y[empty], x[empty]), unseen[empty], np.full((empty.sum(), 3), 1 / 3)


def layout(model, size):
    """The texture space the model came with, if every painted part has some of its own there."""
    charts = []
    for part in model.targets:
        coord = part.primitive["attributes"].get("TEXCOORD_0")
        if coord is None:
            return
        uv = model.floats(coord)[part.faces]
        if uv.min() < 0 or uv.max() > 1 or np.ptp(uv, axis=(0, 1)).min() * size < 2:
            return
        charts.append(uv)
    uv = np.concatenate(charts)
    b, c = (uv[:, 1:] - uv[:, :1]).astype(float).transpose(1, 0, 2)
    room = np.abs(b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]) / 2
    area = np.linalg.norm(np.concatenate([p.normals for p in model.targets]), axis=1)
    # Any real layout has a few flat triangles and shared pixels. Repeats and mirrored halves have far more.
    if room.sum() > 1 or area[room == 0].sum() > 0.01 * area.sum():
        return
    used = np.zeros((size, size), np.int32)
    for at, _, weights in raster(uv, size):
        np.add.at(used, at, weights.min(1) > 1e-6)
    if (used > 1).sum() <= 0.01 * (used > 0).sum():
        return uv


def unwrap(parts, size, seen):
    """Give every part texture space of its own, without splitting or welding the model."""
    vertices, faces, start = [], [], 0
    offset = 0
    for part in parts:
        # Keep buried surfaces, but spend more pixels on faces seen from outside.
        coords, indices = np.unique(part.xyz.reshape(-1, 3), axis=0, return_inverse=True)
        indices = indices.reshape(-1, 3)
        visible = np.zeros(len(coords), bool)
        visible[indices[seen[offset : offset + len(part.xyz)]]] = True
        # Keep neighbouring bevels with the faces that show from some side.
        buried = ~visible[indices].any(1)
        offset += len(part.xyz)
        split = indices + buried[:, None] * len(coords)
        unique, ids = np.unique(split, return_inverse=True)
        points = coords[unique % len(coords)] * np.where(unique[:, None] < len(coords), 1.0, 0.32)
        vertices.append(points)
        faces.append(ids.reshape(-1, 3) + start)
        start += len(points)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Paint")
    mesh.from_pydata(np.concatenate(vertices).tolist(), [], np.concatenate(faces).tolist())
    obj = bpy.data.objects.new("Paint", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    mesh.uv_layers.new()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=1.0, margin_method="FRACTION", island_margin=2 / size, correct_aspect=False
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    if len(uv) != 6 * offset or not np.isfinite(uv).all():
        raise Problem("clean up degenerate triangles or supply separate UV islands")
    return uv.reshape(-1, 3, 2)


class Shift:
    """How far the paint moved the old colours, carried along the surface to where no paint went."""

    def __init__(self, parts):
        owner = np.repeat(np.arange(len(parts)), [3 * len(p.faces) for p in parts])
        points = np.concatenate([p.xyz for p in parts]).reshape(-1, 3)
        # Corners in the same place on one part are one corner, whatever seams the file has there.
        spots = np.column_stack((owner, np.round(points * 1e5)))
        _, first, corner = np.unique(spots, axis=0, return_index=True, return_inverse=True)
        self.corner = corner.reshape(-1, 3)
        self.old, self.change = np.zeros((len(first), 5)), np.zeros((len(first), 4))

    def add(self, face, weights, old, rgb, sure):
        """Note the colours these points had, and what became of the ones surely painted as themselves."""
        old_and_square = np.column_stack((old, (old**2).sum(1)))
        for total, values, use in ((self.old, old_and_square, slice(None)), (self.change, rgb - old, sure)):
            for corner, weight in zip(self.corner[face[use]].T, weights[use].T):
                for c, value in enumerate((*values[use].T, 1)):
                    total[:, c] += np.bincount(corner, weight * value, len(total))

    def spread(self):
        old, shift = (total[:, :-1] / np.maximum(total[:, -1:], 1e-9) for total in (self.old, self.change))
        old, square = old[:, :3], old[:, 3]
        known = self.change[:, 3] > 0.5
        # Far from any paint, expect what became of the same old colour elsewhere.
        kind = np.unique(np.round(old * 4), axis=0, return_inverse=True)[1].ravel()
        total = np.stack([np.bincount(kind[known], part[known], kind.max() + 1) for part in self.change.T], 1)
        shift[~known] = (total[:, :3] / np.maximum(total[:, 3:], 1e-9))[kind[~known]]
        a, b = self.corner[:, [0, 1, 2, 1, 2, 0]].ravel(), self.corner[:, [1, 2, 0, 0, 1, 2]].ravel()
        # A red wing turning darker says nothing about a blue arm, so only like colours pull on each other.
        alike = np.exp(-((old[a] - old[b]) ** 2).sum(1) / 0.01)
        hold = 0.01
        start, links = hold * shift, hold + np.bincount(a, alike, len(old))
        for _ in range(200):
            near = np.stack([np.bincount(a, alike * shift[b, c], len(old)) for c in range(3)], 1)
            shift[~known] = ((near + start) / links[:, None])[~known]
        # Only plain places take the tone. Detail that was there before stays as it was.
        shift *= np.exp(((old**2).sum(1) - square) / 0.01)[:, None]
        return lambda face, weights: mix(shift, self.corner[face], weights)
