"""Who touches whom on a measured surface, and which neighbours to show. The graph needs no camera or Blender scene changes."""

from collections import deque
import colorsys
from fnmatch import fnmatchcase
import re

import bpy
from mathutils import Vector
from mathutils.geometry import closest_point_on_tri
import numpy as np

import measure
from measure import Problem
from ties import highest

GOLD = (15, 80)  # degrees of the hue wheel reserved for the outline
TOUCHING = 1e-3  # how much air may be between two parts that touch, as a share of the smaller one


def touching(a, b):
    """A corner of a little piece may touch the middle of a very large face."""
    candidates = [(p, closest_point_on_tri(p, *face)) for corners, face in ((a, b), (b, a)) for p in corners]
    p, q = candidates[highest([-np.linalg.norm(p - q) for p, q in candidates])]
    return (p + q) / 2


def allowance(smaller, extent):
    """Visible contact at the smaller object's scale, allowing for rounding far from world zero."""
    return TOUCHING * smaller + 1e-6 * extent


def met(surface, owner):
    """The contacts of the surface that are contacts for these two parts as well. The surface allows as much air as nobody can see in a picture of the whole, and in a wide scene that's a
    lot for a button. So one thing far away would join it to what it hovers over."""
    pairs, places = surface.contacts
    size = np.array([np.linalg.norm(np.ptp(part.points, axis=0)) if len(part.points) else 0 for part in surface.parts])
    limit = allowance(size[surface.origin[pairs]].min(1), np.abs(surface.points).max())
    keep = np.ones(len(pairs), bool)
    for i in np.flatnonzero((surface.origin[pairs[:, 0]] != surface.origin[pairs[:, 1]]) | (owner[pairs[:, 0]] != owner[pairs[:, 1]])).tolist():
        place = Vector(places[i])
        keep[i] = sum((closest_point_on_tri(place, *map(Vector, surface.points[corners])) - place).length for corners in surface.corners[pairs[i]]) <= limit[i]
    return pairs[keep], places[keep]


class Groups:
    """Name sets of whole objects before measuring distances. File structure suggests choices, never joins."""

    def __init__(self, parts, definitions=()):
        self.names = {i: part.name for i, part in enumerate(parts, 1)}
        self.ids = np.arange(1, len(parts) + 1)
        self.sets = {}
        self.parents, self.collections = {}, {}
        by_object = {}
        for i, part in enumerate(parts, 1):
            by_object.setdefault(part.owner, []).append(i)
            parent = part.owner.parent
            while parent:
                self.parents.setdefault(measure.called(parent), set()).add(i)
                parent = parent.parent
            if part.key[1]:  # an instancer can carry several copies of the same mesh
                self.parents.setdefault(part.key[1], set()).add(i)
        for collection in bpy.data.collections:
            members = {i for ob in collection.all_objects for i in by_object.get(ob, ())}
            if members:
                self.collections.setdefault(collection.name, set()).update(members)
        for name, *selectors in definitions:
            if not selectors or not name.strip():
                raise Problem("give --group a name and its objects, as --group Coat Collar Sleeves")
            if name in self.names.values() or re.fullmatch(r"@\d+", name):
                raise Problem(f"choose a new name for --group, {name!r} is already in use or reserved")
            members = sorted(set().union(*(self.resolve(selector) for selector in selectors)))
            group = len(self.names) + 1
            self.names[group] = name
            self.sets[name] = members
            for i in members:
                old = self.ids[i - 1]
                if old != i:
                    raise Problem(f"{self.names[i]!r} belongs to both {self.names[old]!r} and {name!r}. Choose one group")
                self.ids[i - 1] = group

    def resolve(self, selector, request="--group member"):
        kind, sep, name = selector.partition(":")
        objects = range(1, len(self.ids) + 1)
        if sep and kind in ("collection", "parent"):
            choices = self.collections if kind == "collection" else self.parents
            if name in choices:
                return choices[name]
        else:
            choices = [self.names[i] for i in objects]
            if sep and kind == "object":
                found = [i for i in objects if self.names[i] == name]
            elif re.fullmatch(r"@\d+", selector):
                found = [int(selector[1:])] if int(selector[1:]) in objects else []
            else:
                found = [i for i in objects if fnmatchcase(self.names[i], selector)]
            if found:
                return found
        raise Problem(f"nothing matches {request} {selector!r}. Choices: {measure.listing(sorted(set(choices)), 30) or 'none'}")

    def describe(self):
        return dict(objects=[dict(id=i, name=self.names[i]) for i in range(1, len(self.ids) + 1)],
                    collections={k: sorted(v) for k, v in self.collections.items()},
                    parents={k: sorted(v) for k, v in self.parents.items()}, groups=self.sets)


class Graph:
    """One vertex per object instance or named set. A selection becomes vertex 0 and leaves the rest in place.
    selected: a mask in the original triangle order of measure.collect()."""

    def __init__(self, surface, selected=None, title=None, groups=None):
        self.surface = s = surface
        self.groups = groups or Groups(s.parts)
        self.owner = self.groups.ids[s.origin]
        if selected is not None:
            self.owner[selected[s.kept]] = 0
        self.names = {int(i): self.groups.names[i] if i else title for i in np.unique(self.owner)}
        self.contacts, self.places = met(s, self.owner)
        self.crossings = s.at_rest[1]
        if selected is not None:
            # Cutting a region out of one shell also exposes the edges it shares, whichever way the faces there are turned.
            order, _ = s._sides
            edges = s.edges[0].ravel()[order]
            a, b, edges = order[:-1], order[1:], np.where(edges[:-1] == edges[1:], edges[:-1], -1)
            use = (edges >= 0) & (self.owner[a // 3] != self.owner[b // 3])
            if use.any():
                self.contacts = np.vstack((self.contacts, np.stack((a[use], b[use]), 1) // 3))
                self.places = np.vstack((self.places, s.points[s.edges[1][edges[use]]].mean(1)))
        self.next = {i: set() for i in self.names}
        for pairs in self.contacts, self.crossings:
            ids = self.owner[pairs]
            for a, b in np.unique(ids[ids[:, 0] != ids[:, 1]], axis=0).tolist():
                self.next[a].add(b)
                self.next[b].add(a)
        self.distance = {}
        if 0 in self.names:
            self.distance[0] = 0
            queue = deque([0])
            while queue:
                i = queue.popleft()
                for j in self.next[i]:
                    if j not in self.distance:
                        self.distance[j] = self.distance[i] + 1
                        queue.append(j)

    def describe(self, styles=None):
        parts = [dict(id=i, name=name, distance=self.distance.get(i), **(styles or {}).get(i, {})) for i, name in self.names.items()]
        result = self.groups.describe()
        if self.groups.sets:
            # Keep the measured object pairs, including joins now inside a set.
            pairs = self.surface.origin[np.vstack((self.contacts, self.crossings))] + 1
            result["object_seams"] = np.unique(np.sort(pairs[pairs[:, 0] != pairs[:, 1]], axis=1), axis=0).tolist()
        return dict(parts=parts, seams=[[i, j] for i in self.names for j in sorted(self.next[i]) if i < j], **result)

    def near(self, distance):
        """Only what lies this many joins away at most, for a model of so many parts that the whole list would fill a book."""
        ids = {i for i, away in self.distance.items() if away <= distance}
        return dict(parts=[dict(id=i, name=name, distance=self.distance[i]) for i, name in self.names.items() if i in ids],
                    seams=[[i, j] for i in self.names if i in ids for j in sorted(self.next[i] & ids) if i < j], farther=len(self.names) - len(ids))

    def meetings(self, wanted=None):
        """Places to put a camera at the selected boundary, with the graph ID of the neighbour across it.
        wanted: restrict the other side to these triangles, for a named seam."""
        s = self.surface
        places, owners = [], []
        for pairs, points in ((self.contacts, self.places), (self.crossings, None)):
            roots = self.owner[pairs] == 0
            keep = roots[:, 0] != roots[:, 1]
            other = np.where(roots[:, 0], pairs[:, 1], pairs[:, 0])
            if wanted is not None:
                keep &= wanted[s.kept[other]]
            if not keep.any():
                continue
            owners.append(self.owner[other[keep]])
            if points is None:
                one, two = (s.points[s.corners[p]] for p in pairs[keep].T)
                points = measure.meeting(one, two).mean(1)
                # Tangent or coplanar triangles can touch without a line of intersection.
                missing = ~np.isfinite(points[:, 0])
                if missing.any():
                    points[missing] = [touching(a, b) for a, b in zip(one[missing], two[missing])]
                places.append(points)
            else:
                places.append(points[keep])
        if not owners:
            return np.empty((0, 3)), np.empty(0, int)
        return np.vstack(places), np.concatenate(owners)

    def find(self, name):
        if name.startswith("@") and name[1:].isdecimal() and int(name[1:]) in self.names and int(name[1:]):
            return int(name[1:])
        choices = [n for i, n in self.names.items() if i]
        title = measure.match(name, set(choices), "neighbour")
        ids = [i for i, n in self.names.items() if i and n == title]
        if len(ids) > 1:
            raise Problem(f"several objects called {title!r}. Choose " + " or ".join(f"@{i}" for i in ids[:10]))
        return ids[0]

    def styles(self, distance=None, only=(), opacity=(), colour=(), separate=True):
        """Apply the display choices after counting steps. None and 'all' include disconnected objects."""
        included = {self.find(name) for name in only}
        default, amounts, colours = 1.0, {}, {}
        for entry in opacity:
            name, sep, value = entry.rpartition("=")
            try:
                amount = float(value)
                if not 0 <= amount <= 1:
                    raise ValueError
            except ValueError:
                raise Problem("--opacity takes 0 to 1, as .25 or Coat=.25") from None
            if sep:
                amounts[self.find(name)] = amount
            else:
                default = amount
        for entry in colour:
            name, _, value = entry.rpartition("=")
            if not name or not re.fullmatch("#[0-9a-fA-F]{6}", value):
                raise Problem("--colour needs a name and six hex digits, as 'Coat=#8844ff'")
            hue, saturation, light = colorsys.rgb_to_hsv(*(v / 255 for v in bytes.fromhex(value[1:])))
            if GOLD[0] <= hue * 360 <= GOLD[1] and saturation > .3 and light > .4:
                raise Problem("gold is for the outline. Choose another --colour, as 'Coat=#8844ff'")
            colours[self.find(name)] = value
        styles = {0: dict(shown=True, opacity=1, colour=None)}
        for i in self.names:
            if not i:
                continue
            near = distance in (None, "all") or self.distance.get(i, np.inf) <= distance
            amount = amounts.get(i, default) if near and (not included or i in included) else 0
            # Spread the palette over the rest of the wheel, clear of the gold outline.
            hue = (GOLD[1] + (360 + GOLD[0] - GOLD[1]) * (i * 0.618034 % 1)) % 360
            rgb = colorsys.hsv_to_rgb(hue / 360, 0.68, 0.94)
            tint = colours.get(i, "#" + "".join(f"{round(channel * 255):02x}" for channel in rgb))
            styles[i] = dict(shown=amount > 0, opacity=amount, colour=tint if separate else "#4480a6")
        return styles
