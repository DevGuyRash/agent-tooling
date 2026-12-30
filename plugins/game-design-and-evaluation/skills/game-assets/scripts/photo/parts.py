"""Prepare a part for inspection in a private Blender scene.

A box used as the part cuts the surface before contacts are measured. The
second, optional cut for --reach only limits what goes into the pictures.
Face masks follow Blender polygons. Triangle masks index the measured surface.
"""

from dataclasses import replace

import bmesh
import bpy
import numpy as np

import measure
from measure import Problem, listing, spot
from . import shapes

KINDS = {"object": "parts", "bone": "bones", "group": "groups", "material": "materials", "set": "sets"}


def strands():
    """Give the mesh reader and the camera the same temporary surface. Follow the evaluated curves even when a clip moves them."""
    proxies, notes = {}, []
    scene = bpy.context.scene
    instanced = {measure.called(item.object.original) for item in bpy.context.evaluated_depsgraph_get().object_instances
                 if item.is_instance and item.object.type == "CURVES" and item.show_self}
    if instanced:
        notes.append(f"Instanced hair curves omitted: {listing(sorted(instanced), 10)}. Realize the instances first.")
    for ob in list(bpy.context.view_layer.objects):
        if ob.hide_render:
            continue
        name = measure.called(ob)
        if any(system.settings.type == "HAIR" for system in getattr(ob, "particle_systems", ())):
            notes.append(f"{name}: particle hair omitted. Convert it to curves or a mesh to inspect it.")
        if ob.type != "CURVES":
            continue
        proxy = bpy.data.objects.new("look strands", bpy.data.meshes.new("look strands"))
        scene.collection.objects.link(proxy)
        measure.keep_name(proxy, name)
        nodes = bpy.data.node_groups.new("look strands", "GeometryNodeTree")
        nodes.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        add, link = nodes.nodes.new, nodes.links.new
        source = add("GeometryNodeObjectInfo")
        source.inputs["Object"].default_value = ob
        source.transform_space = "RELATIVE"
        profile = add("GeometryNodeCurvePrimitiveCircle")
        profile.inputs["Resolution"].default_value = 4
        tube = add("GeometryNodeCurveToMesh")
        # Older Blender versions apply each strand's radius automatically.
        if "Scale" in tube.inputs:
            link(add("GeometryNodeInputRadius").outputs["Radius"], tube.inputs["Scale"])
        resolution = add("GeometryNodeSetSplineResolution")
        resolution.inputs["Resolution"].default_value = 2
        link(source.outputs["Geometry"], resolution.inputs["Geometry"])
        link(resolution.outputs["Geometry"], tube.inputs["Curve"])
        link(profile.outputs["Curve"], tube.inputs["Profile Curve"])
        link(tube.outputs["Mesh"], add("NodeGroupOutput").inputs["Geometry"])
        proxy.modifiers.new("strands", "NODES").node_group = nodes
        proxies[proxy] = ob
    return proxies, notes


def sources(subject):
    """Report missing curves and look up collections and parents on the original objects."""
    notes = subject.notes
    found = {part.owner for part in subject.parts}
    for proxy, original in subject.strands.items():
        name = measure.called(original)
        if proxy in found:
            notes.append(f"{name}: hair curves shown and measured as four-sided tubes. Contacts and coverage are approximate.")
        else:
            notes.append(f"{name}: hair curves omitted. No tube faces at this pose. Check the strands and their radii.")
    return [replace(p, owner=subject.strands[p.owner]) if p.owner in subject.strands else p for p in subject.parts]


def named(parts, request, groups):
    """Which triangles belong. A material stops at the seam even if the next face shares every point with it."""
    kind, sep, name = request.partition(":")
    wanted = KINDS.get(kind) if sep else None
    if not wanted:
        name = request
    choices = {}
    if wanted in (None, "sets"):
        for title, members in groups.sets.items():
            choices[title] = [("sets", i - 1, None) for i in members]
    for title, what, i, indices in measure.regions(parts, faint=True):
        if what != "materials" and wanted in (None, what):
            choices.setdefault(title, []).append((what, i, indices))
    for i, part in enumerate(parts):
        for slot, material in enumerate(part.materials):
            if material and wanted in (None, "materials") and (part.paint == slot).any():
                choices.setdefault(measure.called(material), []).append(("materials", i, slot))
    if not name:
        raise Problem(f"give a name after {kind}: {listing(sorted(choices), 30)}")
    title = measure.match(name, choices, kind if wanted else "object, bone, group or material")
    kinds = {what for what, _, _ in choices[title]}
    if len(kinds) > 1:
        raise Problem(f"several things are called {title!r}. Choose " + " or ".join(f"{k}:{title}" for k in KINDS if KINDS[k] in kinds))
    taken = [np.zeros(len(part.corners), bool) for part in parts]
    for what, i, indices in choices[title]:
        part = parts[i]
        if what == "materials":
            taken[i] |= part.paint == indices
        elif what in ("parts", "sets"):
            taken[i][:] = True
        else:
            held = np.zeros(len(part.points), bool)
            held[indices] = True
            count = held[part.corners].sum(1)
            taken[i] |= count >= (2 if (count >= 2).any() else 1)
    kind = next(key for key, value in KINDS.items() if value in kinds)
    return title, kind, np.concatenate(taken)


def cuts(body, at, widths):
    """Keep the original face number through the cuts, even on one very large sheet."""
    carried = []
    for i, (ob, matrix) in enumerate(zip(body.objects, body.places)):
        start, end = body.faces_at[i:i + 2]
        carried.append((None, start, end))
        turn, by = matrix[:3, :3] * measure.unit(), matrix[:3, 3] * measure.unit()
        points = shapes.read(ob.data.vertices, "co", 3) @ turn.T + by
        low, high = points.min(0), points.max(0)
        if (high < at - widths[-1]).any() or (low > at + widths[-1]).any():
            continue
        if (low >= at - widths[0]).all() and (high <= at + widths[0]).all():
            continue
        mark = ob.data.attributes.new("look face", "INT", "FACE")
        carried[-1] = (mark.name, start, end)
        mark.data.foreach_set("value", np.arange(start, end, dtype=np.int32))
        mesh = bmesh.new()
        mesh.from_mesh(ob.data)
        for axis, normal in enumerate(turn):
            for edge in (at[axis] + sign * half[axis] for half in widths for sign in (-1, 1)):
                if low[axis] < edge < high[axis]:
                    place = normal * ((edge - by[axis]) / (normal @ normal))
                    bmesh.ops.bisect_plane(mesh, geom=[*mesh.verts, *mesh.edges, *mesh.faces], plane_co=place, plane_no=normal)
        mesh.to_mesh(ob.data)
        mesh.free()
    body._read()
    return np.concatenate([shapes.read(ob.data.attributes[key].data, "value", 1, np.int32) if key else np.arange(start, end)
                           for ob, (key, start, end) in zip(body.objects, carried)])


class Patch:
    """Two distances from the selected bounds. Trim the pictures, leaving the graph of the uncut model intact."""

    def __init__(self, body, selected, reach, boundary):
        self.boundary = boundary
        points = body.points[np.unique(body.corners[selected])] * measure.unit()
        self.centre = (points.min(0) + points.max(0)) / 2
        self.half = np.ptp(points, axis=0) / 2 + reach
        self.outer = self.half + reach
        self.original = cuts(body, self.centre, [self.half, self.outer])
        middle = body.points[body.corners].mean(1) * measure.unit()
        self.level = np.empty(len(self.original), np.int8)
        self.level[body.face] = np.where(self.inside(middle), 0, np.where(self.inside(middle, self.outer), 1, 2))

    def limit(self, body, selected, ids, shown, graph, styles, notes):
        """Keep the graph's distances and record which neighbours each stretch includes."""
        level = self.level[body.face]
        extended = shown & (level <= 1)
        shown = shown & (level == 0)
        for style in styles.values():
            style["in_patch"] = False
            style["across"] = False
        for i in np.unique(ids[shown]):
            styles[i]["in_patch"] = True
        for i in np.unique(ids[extended]):
            styles[i]["across"] = True
        outside = [graph.names[i] for i, style in styles.items()
                   if style["shown"] and not style["in_patch"] and graph.distance.get(i) == 1]
        if outside:
            notes.append(f"Within the model's contact tolerance but outside PATCH: {listing(outside, 10)}. Widen --reach.")
        if not (shown & ~selected).any():
            notes.append("No visible neighbours within --reach. Widen it or check the filters.")
        if np.array_equal(extended, shown):
            notes.append("No more visible surface in the next stretch. ACROSS omitted.")
        return shown, extended

    def inside(self, points, width=None):
        return (np.abs(points - self.centre) <= (self.half if width is None else width)).all(axis=1)


def faces_of(body, chosen, kind):
    share = body.of_faces(chosen)
    faces = share > 0.5
    if not faces.any() and kind in ("group", "bone"):
        faces = share > 0
    return faces


class Selection:
    """The target faces and, optionally, a specific surface on the other side of the join."""

    def __init__(self, subject, groups, request, join):
        body = shapes.Body()
        requested = neighbour = None
        if join:
            requested, what, which = named(subject.parts, join, groups)
            neighbour = faces_of(body, which, what)
        values = request.split(",")
        try:
            place = np.array([float(v) for v in values]) if len(values) in (3, 4) else None
        except ValueError:
            place = None
        if place is not None:
            half = place[3] if len(place) == 4 else subject.size * 0.06
            if not np.isfinite(place).all() or half <= 0:
                raise Problem("--part needs finite X,Y,Z and a positive half-width in metres")
            title, kind = spot([*place[:3], half]), "box"
            original = cuts(body, place[:3], [np.full(3, half)])
            if neighbour is not None:
                neighbour = neighbour[original]
            middle = body.points[body.corners].mean(1) * measure.unit()
            chosen = (np.abs(middle - place[:3]) <= half).all(1)
        else:
            title, kind, chosen = named(subject.parts, request, groups)
        faces = faces_of(body, chosen, kind)
        selected = faces[body.face]
        if not selected.any():
            names = sorted({name for name, *_ in measure.regions(subject.parts, faint=True)})
            raise Problem(f"no faces in {request!r}. Try a larger region or one of: {listing(names, 30)}")
        if neighbour is not None:
            neighbour &= ~faces
            if not neighbour.any():
                raise Problem(f"{requested!r} has no surface outside {title!r}. Give --join a different part")
        if kind == "box":
            # The box cut made new faces. Measure those surfaces, preserving their names and materials.
            parts = []
            for i, (ob, part) in enumerate(zip(body.objects, subject.parts)):
                start, end = body.points_at[i:i + 2]
                first, last = body.faces_at[i:i + 2]
                keep = (body.face >= first) & (body.face < last)
                paint = shapes.read(ob.data.polygons, "material_index", 1, np.int32)[body.face[keep] - first]
                parts.append(replace(part, points=body.points[start:end] * measure.unit(), corners=body.corners[keep] - start, paint=paint))
            surface = measure.Surface(parts, subject.size)
        else:
            surface = subject.surface
        self.body, self.surface = body, surface
        self.title, self.kind = title, kind
        self.faces = faces
        self.requested, self.neighbour = requested, neighbour

    @property
    def selected(self):
        return self.faces[self.body.face]

    @property
    def wanted(self):
        return self.neighbour[self.body.face] if self.neighbour is not None else None

    def trim(self, reach, graph, styles):
        # Meetings are still measured on the original surface. Keep its mask before cutting.
        boundary = self.wanted
        if boundary is None:
            boundary = np.zeros(len(self.body.face), bool)
            boundary[self.surface.kept] = np.isin(graph.owner, [i for i, style in styles.items() if i and style["shown"]])
        patch = Patch(self.body, self.selected, reach, boundary)
        self.faces = self.faces[patch.original]
        if self.neighbour is not None:
            self.neighbour = self.neighbour[patch.original] & (patch.level == 0)
            if not self.neighbour.any():
                raise Problem(f"{self.requested!r} lies outside --reach. Widen it or omit --reach")
        return patch

    def separate(self, ids, patch):
        """Split into surfaces that can be hidden independently, including from shadows and reflections."""
        body = self.body
        for i, ob in enumerate(body.objects):
            start, end = body.faces_at[i:i + 2]
            mine = self.faces[start:end]
            other = ~mine
            pieces = []
            if patch:
                # Leave everything outside both stretches out of every picture.
                level = patch.level[start:end]
                pieces.append(("across", level == 1))
                other = other & (level == 0)
            if self.neighbour is not None:
                join = self.neighbour[start:end]
                pieces.append(("context", other & ~join))
                other = other & join
            pieces.extend((("join", other), ("part", mine)))
            pieces = [(role, mask) for role, mask in pieces if mask.any()]
            if not pieces:
                ob.hide_render = True
            for n, (role, mask) in enumerate(pieces):
                piece = ob
                if n < len(pieces) - 1:
                    piece = ob.copy()
                    piece.data = ob.data.copy()
                    body.collection.objects.link(piece)
                if not mask.all():
                    retain(piece.data, mask)
                if role != "part":
                    yield int(ids[i]), piece, role


def retain(mesh, mask):
    """Keep the shading across a cut even where the next face has gone."""
    cut = bmesh.new()
    normals = mesh.attributes.new("look normals", "FLOAT_VECTOR", "CORNER")
    saved = normals.name
    normals.data.foreach_set("vector", shapes.read(mesh.corner_normals, "vector", 3).ravel())
    cut.from_mesh(mesh)
    bmesh.ops.delete(cut, geom=[face for face in cut.faces if not mask[face.index]], context="FACES")
    cut.to_mesh(mesh)
    cut.free()
    mesh.normals_split_custom_set(shapes.read(mesh.attributes[saved].data, "vector", 3))
    mesh.attributes.remove(mesh.attributes[saved])
