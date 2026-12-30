"""A model in another shape than its own, standing where it stands: in rough blocks, melted down to its larger forms, with its pieces pulled apart, or with its skin peeled off and
laid flat. Runs inside Blender. The model itself is left as it is."""
import math

import bmesh
import bpy
from mathutils import Matrix
import numpy as np

import measure
import scene

from . import chance, solids

PAINTED = "look "  # what the name of everything begins with that a coat lays on a surface. Blender 4.5 keeps names such as density, color and heat for smoke and fire, and shows nothing of a surface's own


class Body:
    """The surface of a model as it stands right now, in plain meshes that nothing moves any more. They can be moved, cut and painted without touching the model. Its triangles lie in
    the order measure.collect() has them, so that whatever is known of each can be painted on them."""

    def __init__(self, called="the body"):
        """Takes whatever a render of the scene would show, so nothing but the model may be in it."""
        self.collection = bpy.data.collections.new(called)
        bpy.context.scene.collection.children.link(self.collection)
        graph, found = bpy.context.evaluated_depsgraph_get(), []
        for item in measure.shown(graph):
            ob = item.object
            mesh = bpy.data.meshes.new_from_object(ob, preserve_all_data_layers=True, depsgraph=graph)
            if not len(mesh.polygons):
                bpy.data.meshes.remove(mesh)
                continue
            key = ob.original.name, item.parent.original.name if item.parent else "", tuple(item.persistent_id)
            found.append((key, mesh, item.matrix_world.copy(), [slot.material and slot.material.original for slot in ob.material_slots], ob.original))
        found.sort(key=lambda one: one[0])
        self.objects, self.owners, self.places = [], [], []
        for key, mesh, place, worn, owner in found:
            piece = bpy.data.objects.new(called, mesh)
            piece.matrix_basis = place
            # A turned part under a stretched parent is slanted, and an object by itself can't be. So its mesh takes whatever is left over.
            held = piece.matrix_basis.copy()
            if not np.allclose(held, place, rtol=1e-5, atol=1e-6 * max(map(abs, held.to_scale()))):
                mesh.transform(held.inverted_safe() @ place)
                place = held
            for slot, material in zip(piece.material_slots, worn):  # what hangs on the object and not on its mesh
                slot.material = material
            self.collection.objects.link(piece)
            self.objects.append(piece)
            self.owners.append(owner)
            self.places.append(np.array(place))
        self._read()
        self.was = np.arange(len(self.points))  # which of the model's own points each one is, also once it has been cut

    def _read(self):
        points, corners, faces, loops = [], [], [], []
        self.points_at, self.faces_at, self.loops_at = [0], [0], [0]
        for piece, place in zip(self.objects, self.places):
            mesh = piece.data
            mesh.calc_loop_triangles()
            count = len(mesh.loop_triangles)
            at = read(mesh.vertices, "co", 3)
            points.append(at @ place[:3, :3].T + place[:3, 3])
            way = -1 if np.linalg.det(place[:3, :3]) < 0 else 1  # the faces of what's put there as its own mirror image are turned round, as measure.collect() has them
            corners.append(read(mesh.loop_triangles, "vertices", 3, np.int32)[:, ::way] + self.points_at[-1])
            faces.append(read(mesh.loop_triangles, "polygon_index", 1, np.int32).reshape(count) + self.faces_at[-1])
            loops.append(read(mesh.loop_triangles, "loops", 3, np.int32)[:, ::way] + self.loops_at[-1])
            self.points_at.append(self.points_at[-1] + len(mesh.vertices))
            self.faces_at.append(self.faces_at[-1] + len(mesh.polygons))
            self.loops_at.append(self.loops_at[-1] + len(mesh.loops))
        self.points, self.corners, self.face, self.loops = np.concatenate(points), np.concatenate(corners), np.concatenate(faces), np.concatenate(loops)

    def refine(self, step):
        """Cuts what's larger than a step into smaller faces, so that there are points to paint on everywhere, and not only at the corners of a wall. What facts know of its triangles no
        longer fits it then. step: in the scene's own units."""
        for piece in self.objects:
            mesh = piece.data
            grown = 1 / max(abs(piece.matrix_world.determinant()), 1e-30) ** (1 / 3)  # how long it is in the mesh's own space
            ends = read(mesh.vertices, "co", 3)[read(mesh.edges, "vertices", 2, np.int32)]
            if not (np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1) > step * grown).any():
                continue
            large = bmesh.new()
            held = mesh.attributes.new("shading", "FLOAT_VECTOR", "CORNER")
            held.data.foreach_set("vector", read(mesh.corner_normals, "vector", 3).ravel())
            large.from_mesh(mesh)
            for _ in range(12):
                long = [edge for edge in large.edges if edge.calc_length() > step * grown]
                if not long:
                    break
                bmesh.ops.subdivide_edges(large, edges=long, cuts=1)
                bmesh.ops.triangulate(large, faces=[face for face in large.faces if len(face.verts) > 4])
            large.to_mesh(mesh)
            large.free()
            mesh.normals_split_custom_set(read(mesh.attributes["shading"].data, "vector", 3))
            mesh.attributes.remove(mesh.attributes["shading"])
        self._read()

    def of_faces(self, values):
        """What's known of each triangle as the same for each face, where a face of four sides takes the mean of its two."""
        many = np.maximum(np.bincount(self.face, minlength=self.faces_at[-1]), 1)
        values = np.asarray(values, float)
        if values.ndim == 1:
            return np.bincount(self.face, values, self.faces_at[-1]) / many
        return np.stack([np.bincount(self.face, values[:, i], self.faces_at[-1]) / many for i in range(values.shape[1])], 1)

    def paint(self, name, colours, on="FACE"):
        """Gives every face, point or corner a colour of its own, as amounts of light, for a coat to show by that name."""
        ends = {"FACE": self.faces_at, "POINT": self.points_at, "CORNER": self.loops_at}[on]
        colours = np.concatenate([np.asarray(colours, np.float32)[:, :3], np.ones((len(colours), 1), np.float32)], 1)
        for piece, first, last in zip(self.objects, ends, ends[1:]):
            held = piece.data.attributes.get(PAINTED + name) or piece.data.attributes.new(PAINTED + name, "FLOAT_COLOR", on)
            held.data.foreach_set("color", colours[first:last].ravel())

    def stand(self, points):
        """Moves every point to a new place in the scene."""
        for piece, place, first, last in zip(self.objects, self.places, self.points_at, self.points_at[1:]):
            local = (points[first:last] - place[:3, 3]) @ np.linalg.inv(place[:3, :3]).T
            piece.data.vertices.foreach_set("co", local.astype(np.float32).ravel())
            piece.data.update()

    def vanish(self, triangles):
        """Lets some triangles shrink to nothing, so that they neither show nor throw shade. Every triangle keeps its place in the list."""
        gone = np.zeros(len(self.points), bool)
        gone[self.corners[triangles]] = True
        self.points[gone] = self.points[~gone].mean(0) if (~gone).any() else 0.0

    def cut(self, lies):
        """Cuts the surface wherever its layout is cut, so that every point lies in one place on its picture. lies: that place for each corner of each triangle, (triangles, 3, 2)."""
        places = np.full((self.loops_at[-1], 2), -9.0)
        places[self.loops.ravel()] = np.nan_to_num(lies, nan=-9.0).reshape(-1, 2)
        was = []
        for piece, first, last, start in zip(self.objects, self.loops_at, self.loops_at[1:], self.points_at):
            whole = piece.data
            piece.data, old = recut(whole, places[first:last])
            was.append(self.was[start + old])
            for slot, material in zip(piece.material_slots, [slot.material for slot in piece.material_slots]):
                slot.material = material
            bpy.data.meshes.remove(whole)
        self.was = np.concatenate(was)
        self._read()
        found = np.full((len(self.points), 2), -9.0)
        found[self.corners.ravel()] = places[self.loops.ravel()]
        return np.where(found > -8, found, np.nan)

    def remove(self):
        for piece in self.objects:
            mesh = piece.data
            bpy.data.objects.remove(piece)
            bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(self.collection)
        self.objects = []


def recut(mesh, places):
    """A copy of a mesh in which corners that lie in different places are different points, with everything else a mesh can carry. And which point each of them was."""
    at, rows = read(mesh.loops, "vertex_index", 1, np.int32), np.round(places * 1e5).astype(np.int64)
    _, first, fresh = np.unique(np.c_[at, rows], axis=0, return_index=True, return_inverse=True)
    old, fresh = at[first], fresh.reshape(-1).astype(np.int32)
    out = bpy.data.meshes.new(mesh.name)
    out.vertices.add(len(old))
    out.vertices.foreach_set("co", read(mesh.vertices, "co", 3)[old].ravel())
    out.loops.add(len(at))
    out.loops.foreach_set("vertex_index", fresh)
    out.polygons.add(len(mesh.polygons))
    for name, kind in ("loop_start", np.int32), ("material_index", np.int32), ("use_smooth", bool):
        out.polygons.foreach_set(name, read(mesh.polygons, name, 1, kind))
    for layer in mesh.uv_layers:
        laid = out.uv_layers.new(name=layer.name, do_init=False)
        laid.uv.foreach_set("vector", read(layer.uv, "vector", 2).ravel())
        laid.active_render = layer.active_render
    for coat in mesh.color_attributes:
        held = out.color_attributes.new(coat.name, coat.data_type, coat.domain)
        dots = read(coat.data, "color", 4)
        held.data.foreach_set("color", (dots[old] if coat.domain == "POINT" else dots).ravel())
    for material in mesh.materials:
        out.materials.append(material)
    shading = read(mesh.corner_normals, "vector", 3)
    out.update(calc_edges=True)
    out.normals_split_custom_set(shading)
    return out, old


def read(data, what, width, kind=np.float32):
    values = np.empty(len(data) * width, kind)
    data.foreach_get(what, values)
    return values.reshape(-1, width) if width > 1 else values


# --- its pieces, pulled apart -------------------------------------------------------------------------------------------------------------


def apart(body, shell, foot, much):
    """Every separate piece moved away from where the model stands, without being turned or changed. shell: which piece every point belongs to. much: how far, as a share of how far away
    it already is."""
    low, high = (np.full((shell.max() + 1, 3), fill) for fill in (np.inf, -np.inf))
    np.minimum.at(low, shell, body.points)
    np.maximum.at(high, shell, body.points)
    return body.points + much * ((low + high) / 2 - foot)[shell]


# --- its skeleton --------------------------------------------------------------------------------------------------------------------------


def skeleton(joints, reach, thick=1.0):
    """Bones as somebody draws them: a ball at every joint and a slim spike from each to the next. joints: as stages.joints() gives them. Gives the points, the faces, and for every point
    the number of the bone it belongs to."""
    least, most = 0.0042 * reach * thick, 0.017 * reach * thick
    points, faces, whose = [], [], []

    def add(some, sides, bone):
        faces.extend(tuple(i + sum(map(len, points)) for i in side) for side in sides)
        points.append(np.asarray(some, float))
        whose.extend([bone] * len(some))

    ball, sides, _ = _egg(None, 20)
    for i, joint in enumerate(joints):
        at, ends = np.array(joint["at"]), [np.array(end) for end in joint["to"]]
        long = max([np.linalg.norm(end - at) for end in ends], default=0.0)
        add(at + ball * np.clip(0.055 * long, least, most) * 1.05, sides, i)
        for end in ends:
            way = end - at
            far = np.linalg.norm(way)
            if far < least:
                continue
            way /= far
            side = np.cross(way, (0, 0, 1) if abs(way[2]) < 0.9 else (1, 0, 0))
            side /= np.linalg.norm(side)
            other = np.cross(way, side)
            wide = np.clip(0.075 * far, least, most)
            belt = at + way * min(0.16 * far, 3 * wide)
            add([at, *(belt + wide * (np.cos(t) * side + np.sin(t) * other) for t in np.arange(4) * np.pi / 2), end], [(0, 1 + (k + 1) % 4, 1 + k) for k in range(4)] + [(5, 1 + k, 1 + (k + 1) % 4) for k in range(4)], i)
    return np.concatenate(points), faces, np.array(whose)


# --- its skin, peeled off and laid flat -----------------------------------------------------------------------------------------------------


class Flight:
    """The skin of a model on its way from the body to its sheet. Every patch of its layout knows where it sits on the body, where it belongs on the sheet and which turn leads from one
    to the other. Those nearest the sheet leave first."""

    WAVE = 0.42  # how much of the whole way one patch is on its own way

    def __init__(self, body, lies, patch, sheet, right, over, back, skin):
        """body: cut along its layout. lies: where every point lies on the sheet, from 0 to 1 across and up. patch: which patch every point belongs to. sheet: the lower left corner of
        the sheet and how long its side is. right, over, back: how it hangs, which is square to the camera. skin: how far above the body it begins."""
        self.stays = ~np.isfinite(lies).all(1)  # what has no place on the sheet never leaves
        lies = np.where(self.stays[:, None], 0.0, lies)
        self.points, self.patch, self.sheet, self.way = body.points + skin * solids.outward(body.points, body.corners), patch, sheet, (right, over, back)
        corner, side = sheet
        many = int(patch.max()) + 1
        count = np.maximum(np.bincount(patch, minlength=many), 1)
        mean = lambda values: np.stack([np.bincount(patch, values[:, i], many) for i in range(values.shape[1])], 1) / count[:, None]
        flat = np.outer(lies[:, 0], right) + np.outer(lies[:, 1], over)
        self.here, there = mean(self.points), mean(flat)
        self.there = corner + side * there
        self.round, flat = self.points - self.here[patch], flat - there[patch]
        reach = lambda values: np.sqrt(np.bincount(patch, (values**2).sum(1), many) / count)
        self.true = np.maximum(reach(self.round) / np.maximum(reach(flat), 1e-12), 1e-6 * side)  # how long the side of a sheet would be on which this patch lies at its own size
        flat = flat * self.true[patch][:, None]
        shared = np.stack([np.stack([np.bincount(patch, self.round[:, i] * flat[:, j], many) for i in range(3)], 1) for j in range(3)], 1)
        a, _, b = np.linalg.svd(shared)
        turn = np.eye(3)[None].repeat(many, 0)
        turn[:, 2, 2] = np.sign(np.linalg.det(a @ b)) + (np.linalg.det(a @ b) == 0)
        self.turn = a @ turn @ b
        self.pressed = np.einsum("nji,nj->ni", self.turn[patch], flat)  # its flat self, turned back to how it sits on the body
        self.spin = turned(self.turn)
        near = (self.here @ right).max() - self.here @ right
        rng = chance.dice(3)
        self.late = np.clip(near / max(float(np.ptp(self.here @ right)), 1e-9) * 0.86 + rng.random(many) * 0.14, 0, 1)
        self.stray = rng.normal(size=(many, 3))

    def rims(self, corners):
        """The ends of every line along which a patch was cut out, on the sheet. corners: the triangles of the body, cut."""
        a, b = corners.ravel().astype(np.int64), np.roll(corners, -1, axis=1).ravel().astype(np.int64)
        pair, first, count = np.unique(np.minimum(a, b) * len(self.points) + np.maximum(a, b), return_index=True, return_counts=True)
        rim = first[count == 1]
        rim = rim[~self.stays[a[rim]]]
        laid = self.at(1.0)
        return laid[a[rim]], laid[b[rim]]

    def at(self, much):
        """Where every point is when that much of it is done."""
        t = np.clip((much * (1 + self.WAVE) - self.late) / self.WAVE, 0, 1)
        gone, flat = smooth(t), smooth(np.clip(t / 0.62, 0, 1))
        _, side = self.sheet
        _, over, back = self.way
        rise = np.sin(np.pi * gone)
        middle = self.here + (self.there - self.here) * gone[:, None] + rise[:, None] * side * (0.16 * back + 0.05 * over + 0.045 * self.stray)
        size = 1 + (side / self.true - 1) * gone
        axis, angle = self.spin
        shape = self.round + (self.pressed - self.round) * flat[self.patch][:, None]
        out = middle[self.patch] + size[self.patch][:, None] * spun(shape, axis[self.patch], (angle * gone)[self.patch])
        return np.where(self.stays[:, None], self.points, out)


def smooth(t):
    return t * t * (3 - 2 * t)


def turned(matrices):
    """The axis and the angle of many turns."""
    m = matrices
    angle = np.arccos(np.clip((np.trace(m, axis1=1, axis2=2) - 1) / 2, -1, 1))
    axis = np.stack([m[:, 2, 1] - m[:, 1, 2], m[:, 0, 2] - m[:, 2, 0], m[:, 1, 0] - m[:, 0, 1]], 1)
    long = np.linalg.norm(axis, axis=1)
    half = long < 1e-4  # none at all, or half round, where the axis has to be found another way
    if half.any():
        both = (m[half] + np.eye(3)) / 2
        pick = both.diagonal(axis1=1, axis2=2).argmax(1)
        axis[half] = both[np.arange(len(both)), pick]
        long = np.linalg.norm(axis, axis=1)
    return axis / np.maximum(long, 1e-12)[:, None], angle


def spun(points, axis, angle):
    """Points turned about an axis through the origin, each about its own."""
    c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
    return points * c + np.cross(axis, points) * s + axis * ((points * axis).sum(1)[:, None] * (1 - c))


def bumper(file):
    """A simple shape for players and bullets to bump into, brought in where its file has it, and a thousandth larger. It often lies just on the surface of what it's for, and where two surfaces
    are one a renderer shows either, as it happens."""
    before = set(bpy.data.objects)
    scene.import_gltf(str(file))
    fresh = [ob for ob in bpy.data.objects if ob not in before]
    for ob in fresh:
        ob.hide_render = ob.type not in measure.SOLID
    solid = [ob for ob in fresh if ob.type in measure.SOLID]
    for mesh in {ob.data for ob in solid if ob.type == "MESH"}:
        points = read(mesh.vertices, "co", 3)
        if len(points):
            mesh.vertices.foreach_set("co", (points + read(mesh.vertices, "normal", 3) * np.linalg.norm(np.ptp(points, 0)) * 0.001).ravel())
            mesh.update()
    return solid


def sheet(material, scale, foot):
    """A square metre that wears a material the way its picture lies: the whole of the picture once, seen from the front, above the middle of the floor."""
    mesh = bpy.data.meshes.new("sheet")
    mesh.from_pydata([(-0.5, 0, 0), (0.5, 0, 0), (0.5, 0, 1), (-0.5, 0, 1)], [], [(0, 1, 2, 3)])
    names = [node.uv_map for node in measure.nodes_behind(material.node_tree) if node.type == "UVMAP"] if material and material.node_tree else []
    for name in dict.fromkeys([*filter(None, names), "UVMap"]):
        mesh.uv_layers.new(name=name).uv.foreach_set("vector", [0, 0, 1, 0, 1, 1, 0, 1])
    mesh.materials.append(material)
    ob = bpy.data.objects.new("sheet", mesh)
    ob.matrix_world = Matrix.Translation(foot) @ Matrix.Scale(scale, 4)
    return ob


def paper(sheet, right, over, back, margin=0.035, behind=0.006):
    """The sheet itself, a little larger than what will lie on it and just behind that."""
    corner, side = sheet
    low, high = -margin * side, (1 + margin) * side
    mesh = bpy.data.meshes.new("paper")
    mesh.from_pydata([tuple(corner + right * x + over * y - back * behind * side) for x, y in ((low, low), (high, low), (high, high), (low, high))], [], [(0, 1, 2, 3)])
    return bpy.data.objects.new("paper", mesh)


def lines(starts, ends, thick, called="lines"):
    """Straight lines from one point to another as round threads, any number of them, as a list of what has to stand in the scene for that. thick: how wide each is, one for all or one
    for each."""
    if not len(starts):  # a bundle without a thread makes Blender crash
        return []
    held = bpy.data.hair_curves.new(called)
    held.add_curves([2] * len(starts))
    held.attributes["position"].data.foreach_set("vector", np.stack([starts, ends], 1).astype(np.float32).ravel())
    wide = held.attributes.get("radius") or held.attributes.new("radius", "FLOAT", "POINT")
    wide.data.foreach_set("value", np.repeat(np.broadcast_to(np.asarray(thick, np.float32) / 2, len(starts)), 2).astype(np.float32))
    render = bpy.context.scene.render  # what draws the way a game does would leave them as thin as a hair. Before Blender 5 it knew them only as strips that face the camera
    render.hair_type = "CYLINDER" if "CYLINDER" in render.bl_rna.properties["hair_type"].enum_items else "STRIP"
    return [bpy.data.objects.new(called, held)]


# --- rough blocks and melted forms --------------------------------------------------------------------------------------------------------


def build(blocks, scale, foot, called="blocks"):
    """Blocks as things in the scene, in the order they're given. scale, foot: how long a metre is there and where the middle of the floor is."""
    size = max(float(np.linalg.norm(block.half)) for block in blocks) * scale
    out = []
    for block in blocks:
        points, faces, smooth = SOLIDS[block.kind](block)
        mesh = bpy.data.meshes.new(called)
        mesh.from_pydata((block.middle + (points * block.half) @ block.axes).tolist(), [], faces)
        ob = bpy.data.objects.new(called, mesh)
        ob.matrix_world = Matrix.Translation(foot) @ Matrix.Scale(scale, 4)
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
        if block.kind != "egg":
            edge = ob.modifiers.new("edge", "BEVEL")
            edge.width, edge.segments, edge.limit_method, edge.angle_limit, edge.harden_normals = min(float(block.half.min()) * 0.22, size / scale * 0.02), 3, "ANGLE", math.radians(50), False
            mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
            mesh.set_sharp_from_angle(angle=math.radians(50))
        out.append(ob)
    return out


def _box(block):
    a, b = 1 - block.taper, 1 + block.taper
    points = [(-a, -a, -1), (a, -a, -1), (a, a, -1), (-a, a, -1), (-b, -b, 1), (b, -b, 1), (b, b, 1), (-b, b, 1)]
    return np.array(points, float), [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], False


def _drum(block, many=64):
    turn = np.arange(many) / many * 2 * np.pi
    ring = np.stack([np.cos(turn), np.sin(turn)], 1)
    points = np.concatenate([np.c_[ring * (1 + side * block.taper), np.full(many, side)] for side in (-1, 1)])
    return points, [tuple(range(many))[::-1], tuple(range(many, 2 * many)), *((i, (i + 1) % many, many + (i + 1) % many, many + i) for i in range(many))], True


def _egg(_, many=48):
    up = np.arange(1, many // 2) / (many // 2) * np.pi
    turn = np.arange(many) / many * 2 * np.pi
    rings = [np.stack([np.cos(turn) * np.sin(u), np.sin(turn) * np.sin(u), np.full(many, -np.cos(u))], 1) for u in up]
    points = np.concatenate([[(0, 0, -1)], *rings, [(0, 0, 1)]])
    last = len(points) - 1
    faces = [(0, 1 + (i + 1) % many, 1 + i) for i in range(many)] + [(last, last - many + i, last - many + (i + 1) % many) for i in range(many)]
    for k in range(len(rings) - 1):
        a, b = 1 + k * many, 1 + (k + 1) * many
        faces += [(a + i, a + (i + 1) % many, b + (i + 1) % many, b + i) for i in range(many)]
    return points, faces, True


SOLIDS = {"box": _box, "drum": _drum, "egg": _egg}


def melted(grid, much, scale, foot):
    """What's left of the model once every form smaller than much, in metres, has run into the next, as one thing in the scene."""
    points, faces = solids.melted(grid, much)
    mesh = bpy.data.meshes.new("melted")
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", (points * scale + foot).astype(np.float32).ravel())
    mesh.loops.add(4 * len(faces))
    mesh.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, 4 * len(faces), 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    mesh.update(calc_edges=True)
    return [bpy.data.objects.new("melted", mesh)]
