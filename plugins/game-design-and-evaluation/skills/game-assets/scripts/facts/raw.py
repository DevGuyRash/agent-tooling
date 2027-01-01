"""A glTF file as it lies on the disk. An importer hides how it's put together, and that is what a game has to load. Plain Python, with numpy for reading its numbers."""
import base64
from functools import cached_property
import json
import os
import struct

from belongings import lies_beside, named
from .fact import Unsure, np

WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
EMPTY = "data:;base64,"  # an address that holds nothing
KIND = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}


class File:
    """What a .glb or .gltf file says about itself, and the bytes it brings."""

    def __init__(self, path, aside=()):
        """aside: the nodes whose meshes aren't part of the model, by their numbers. Nothing here counts what only they show, but for the size of the file."""
        self.path, self.told, self._data = path, None, None
        with open(path, "rb") as file:
            self.bytes = os.fstat(file.fileno()).st_size
            if file.read(4) != b"glTF":
                file.seek(0)
                self.told = json.loads(file.read())
                self._leave(aside)
                return
            at = 12
            while at + 8 <= self.bytes:
                file.seek(at)
                size, kind = struct.unpack("<II", file.read(8))
                if kind == 0x4E4F534A and self.told is None:
                    self.told = json.loads(file.read(size))
                elif kind == 0x004E4942 and self._data is None:
                    self._data = at + 8, size
                at += 8 + size
        self._leave(aside)

    def _leave(self, aside):
        shown = [(i, node["mesh"]) for i, node in enumerate(self.all("nodes")) if "mesh" in node]
        kept = {mesh for i, mesh in shown if i not in aside}
        for i, mesh in shown:
            if i in aside:
                del self.told["nodes"][i]["mesh"]
                if mesh not in kept:
                    self.told["meshes"][mesh]["primitives"] = []

    @cached_property
    def binary(self):
        """The data that a .glb holds itself, which nobody has to wait for who only wants to know what it says."""
        if self._data is None:
            return None
        with open(self.path, "rb") as file:
            file.seek(self._data[0])
            return file.read(self._data[1])

    def all(self, what):
        return self.told.get(what, [])

    def outside(self):
        """The files it names, as (name, where that is). One that isn't to be opened is nowhere: see belongings.py."""
        found = [(name, what) for what in ("buffers", "images") for block in self.all(what) if (name := lies_beside(block.get("uri") or EMPTY))]
        return [(name, named(self.path, name, what)) for name, what in dict(found).items()]

    def _fetched(self, uri, what):
        """The bytes that an address leads to, or None where there are none, or none to be opened. what: whether it's one of its "buffers" or "images"."""
        if name := lies_beside(uri):
            place = named(self.path, name, what)
            return place.read_bytes() if place and place.is_file() else None
        return base64.b64decode(uri.partition(";base64,")[2])

    @cached_property
    def _buffers(self):
        return [self._fetched(block["uri"], "buffers") if block.get("uri") else self.binary for block in self.all("buffers")]

    def view(self, i):
        """The bytes of one stretch of a buffer."""
        view = self.told["bufferViews"][i]
        start, data = view.get("byteOffset", 0), self._buffers[view["buffer"]]
        if data is None:
            raise Unsure("its numbers lie in a file that isn't there, or isn't opened for it")
        return data[start : start + view["byteLength"]]

    def numbers(self, i):
        """One of its lists of numbers, (count, width), as they are stored, with whole numbers that stand for shares turned into those."""
        one = self.told["accessors"][i]
        view = self.told["bufferViews"][one["bufferView"]] if "bufferView" in one else {}
        if "EXT_meshopt_compression" in view.get("extensions", {}) or "bufferView" not in one and "sparse" not in one and "KHR_draco_mesh_compression" in self.all("extensionsUsed"):
            raise Unsure("its numbers are squeezed in a way only an engine can undo")
        kind, width, count = np.dtype(KIND[one["componentType"]]), WIDTH[one["type"]], one["count"]
        values = np.zeros((count, width), kind)
        if "bufferView" in one:
            data, step = self.view(one["bufferView"]), self.told["bufferViews"][one["bufferView"]].get("byteStride") or kind.itemsize * width
            values = np.ndarray((count, width), kind, data, one.get("byteOffset", 0), (step, kind.itemsize)).copy()
        if sparse := one.get("sparse"):
            some, new = sparse["indices"], sparse["values"]
            rows = np.frombuffer(self.view(some["bufferView"]), KIND[some["componentType"]], sparse["count"], some.get("byteOffset", 0))
            values[rows] = np.frombuffer(self.view(new["bufferView"]), kind, sparse["count"] * width, new.get("byteOffset", 0)).reshape(-1, width)
        return np.maximum(values / np.iinfo(kind).max, -1) if one.get("normalized") else values

    def sources(self, texture):
        """The pictures a texture can be read from. An extension may offer another kind beside the plain one."""
        one = self.told["textures"][texture]
        return [found["source"] for found in (one, *one.get("extensions", {}).values()) if "source" in found]

    def pieces(self):
        """Every mesh piece in it, once however often it's placed."""
        return [piece for mesh in self.all("meshes") for piece in mesh["primitives"]]

    def _roots(self):
        """The nodes its scene begins with, or where it has no scene those that hang on no other."""
        nodes, scenes = self.all("nodes"), self.all("scenes")
        below = {child for node in nodes for child in node.get("children", [])}
        return scenes[self.told.get("scene", 0)].get("nodes", []) if scenes else [i for i in range(len(nodes)) if i not in below]

    def reached(self):
        """Every node its scene holds."""
        pending, found = list(self._roots()), []
        while pending:
            node = self.told["nodes"][pending.pop()]
            pending += node.get("children", [])
            found.append(node)
        return found

    def placed(self):
        """Every mesh piece it puts on the screen, as often as it does."""
        return [piece for node in self.reached() if "mesh" in node for piece in self.told["meshes"][node["mesh"]]["primitives"]]

    def _begins(self, clip):
        """What the first moment of a movement sets each node to, as {its number: {"rotation": ..., and so on}}."""
        found = {}
        for one in self.all("animations"):
            for channel in one["channels"] if one.get("name") == clip else ():
                sampler, target = one["samplers"][channel["sampler"]], channel["target"]
                if "node" in target and target["path"] != "weights":
                    row = 1 if sampler.get("interpolation") == "CUBICSPLINE" else 0  # such a key brings a slope before it and one after
                    found.setdefault(target["node"], {})[target["path"]] = self.numbers(sampler["output"])[row].tolist()
        return found

    def _walk(self, clip=None):
        """Every node its scene holds, with the matrix that puts it there: as it was saved, or as it stands when a movement begins."""
        pending, begins = [(i, np.eye(4)) for i in reversed(self._roots())], self._begins(clip) if clip else {}
        while pending:
            i, up = pending.pop()
            node = {**self.told["nodes"][i], **begins.get(i, {})}
            if "matrix" in node:
                own = np.array(node["matrix"], float).reshape(4, 4).T
            else:
                x, y, z, w = node.get("rotation", (0, 0, 0, 1))
                own = np.eye(4)
                own[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * node.get("scale", (1, 1, 1))
                own[:3, 3] = node.get("translation", (0, 0, 0))
            yield node, up @ own
            pending += [(child, up @ own) for child in reversed(node.get("children", []))]

    def places(self):
        """The matrix that puts each node there, by its name, for those whose name is their own."""
        if "KHR_mesh_quantization" in self.all("extensionsUsed"):
            raise Unsure("its nodes also stretch its rounded numbers back to size, so they don't tell where a part stands")
        found = {}
        for node, place in self._walk():
            if node.get("name"):
                found[node["name"]] = None if node["name"] in found else place
        return {name: place for name, place in found.items() if place is not None}

    def world(self, clip=None):
        """The corners of every triangle it puts on the screen, (triangles, 3, 3), as Blender counts: metres, Z up and the front toward -Y. Skin stands as it was bound. clip: a
        movement, to have the parts stand as they do when it begins."""
        found = []
        for node, place in self._walk(clip):
            for piece in self.told["meshes"][node["mesh"]]["primitives"] if "mesh" in node else ():
                if (kind := piece.get("mode", 4)) in (5, 6):
                    raise Unsure("it holds strips or fans of triangles, which this can't read")
                if kind != 4:  # lines and points
                    continue
                points = self.numbers(piece["attributes"]["POSITION"]).astype(float)
                if "skin" not in node:  # the place of a node that carries skin counts for nothing
                    points = points @ place[:3, :3].T + place[:3, 3]
                corners = self.numbers(piece["indices"])[:, 0].astype(np.int64) if "indices" in piece else np.arange(len(points))
                found.append(points[corners[: len(corners) // 3 * 3]].reshape(-1, 3, 3))
        if not found:
            raise Unsure("it holds no triangles")
        whole = np.concatenate(found)
        return np.stack([whole[..., 0], -whole[..., 2], whole[..., 1]], -1)

    def triangles(self):
        """How many triangles it stores."""
        return self._count(self.pieces())

    def drawn(self):
        """How many it puts on the screen, where a mesh that is placed twice counts twice."""
        return self._count(self.placed())

    def unused(self):
        """How many corners it stores that no triangle, line or point uses."""
        used = {}  # several pieces may share one list of corners, and each use some of it
        for piece in self.pieces():
            used.setdefault(piece["attributes"]["POSITION"], set()).add(piece.get("indices"))
        return sum(self.told["accessors"][places]["count"] - len(np.unique(np.concatenate([self.numbers(i) for i in lists]))) for places, lists in used.items() if None not in lists)

    def unheld(self):
        """The names of its nodes with skin, and how many of the corners of each hang on no bone at all."""
        found = {}
        for i, node in enumerate(self.all("nodes")):
            for piece in self.told["meshes"][node["mesh"]]["primitives"] if "mesh" in node and "skin" in node else ():
                pulls = [self.numbers(a).sum(1, dtype=float) for name, a in piece["attributes"].items() if name.startswith("WEIGHTS_")]
                loose = int((sum(pulls) <= 1e-6).sum()) if pulls else self.told["accessors"][piece["attributes"]["POSITION"]]["count"]
                if loose:
                    found[node.get("name", f"node {i}")] = found.get(node.get("name", f"node {i}"), 0) + loose
        return found

    def _count(self, pieces):
        """Strips and fans count as what they're drawn as, and lines and points as none."""
        total = 0
        for piece in pieces:
            count = self.told["accessors"][piece["indices"] if "indices" in piece else piece["attributes"]["POSITION"]]["count"]
            total += {4: count // 3, 5: max(count - 2, 0), 6: max(count - 2, 0)}.get(piece.get("mode", 4), 0)
        return total

    def picture(self, i):
        """A picture's bytes and what kind they are. No bytes where its file is gone, or isn't opened for it."""
        image = self.told["images"][i]
        data = self.view(image["bufferView"]) if "bufferView" in image else self._fetched(image.get("uri") or EMPTY, "images") or b""
        return data, kind_of(data)


def kind_of(data):
    """What sort of picture some bytes are."""
    marks = {b"\x89PNG": "PNG", b"\xff\xd8\xff": "JPEG", b"\xabKTX": "KTX2"}
    return next((kind for mark, kind in marks.items() if data.startswith(mark)), "WebP" if data[8:12] == b"WEBP" else "")
