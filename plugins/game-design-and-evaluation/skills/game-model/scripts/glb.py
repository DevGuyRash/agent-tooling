"""Append a colour atlas without round-tripping rig, animation, materials or geometry through an exporter."""

from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path
import struct

from mathutils import Matrix, Quaternion, Vector
import numpy as np

from measure import Problem


@dataclass
class Part:
    primitive: dict
    material: dict
    faces: np.ndarray
    xyz: np.ndarray
    selected: bool
    mirrored: bool

    @property
    def normals(self):
        """Perpendicular to each triangle and twice as long as its area."""
        return np.cross(self.xyz[:, 1] - self.xyz[:, 0], self.xyz[:, 2] - self.xyz[:, 0])


def append(items, item):
    items.append(item)
    return len(items) - 1


def walk(item):
    """Every object inside a piece of the document."""
    if isinstance(item, dict):
        yield item
    for child in item.values() if isinstance(item, dict) else item if isinstance(item, list) else ():
        yield from walk(child)


class Model:
    def __init__(self, path, only):
        raw = Path(path).read_bytes()
        magic, version, length, size, tag = struct.unpack_from("<4sIII4s", raw)
        if (magic, version, length, tag) != (b"glTF", 2, len(raw), b"JSON") or raw[
            24 + size : 28 + size
        ] != b"BIN\0":
            raise Problem("export a GLB 2.0 file with its data inside")
        d = self.doc = json.loads(raw[20 : 20 + size])
        self.binary = raw[28 + size :]
        if len(self.binary) != struct.unpack_from("<I", raw, 20 + size)[0]:
            raise Problem("export a complete GLB with one binary chunk")
        self.extra = bytearray()
        blocked = {
            "KHR_draco_mesh_compression",
            "EXT_meshopt_compression",
            "EXT_mesh_gpu_instancing",
            "KHR_mesh_quantization",
            "KHR_materials_variants",
            "KHR_animation_pointer",
        }
        if blocked.intersection(d.get("extensionsUsed", [])) or len(d["scenes"]) != 1 or len(d["buffers"]) != 1:
            raise Problem("export one uncompressed scene with ordinary mesh nodes and materials")
        materials = d.setdefault("materials", [])
        if any("material" not in p for m in d["meshes"] for p in m["primitives"]):
            default = append(materials, {"name": "Default"})
            for m in d["meshes"]:
                for p in m["primitives"]:
                    p.setdefault("material", default)
        self.parts = []
        used = set()

        def paintable(mat):
            return (not only or mat.get("name") in only) and mat.get("alphaMode", "OPAQUE") == "OPAQUE"

        def visit(i, parent):
            node = d["nodes"][i]
            if "matrix" in node:
                local = np.array(node["matrix"]).reshape(4, 4).T
            else:
                x, y, z, w = node.get("rotation", (0, 0, 0, 1))
                local = Matrix.LocRotScale(
                    Vector(node.get("translation", [0] * 3)),
                    Quaternion((w, x, y, z)),
                    Vector(node.get("scale", [1] * 3)),
                )
            world = parent @ np.asarray(local)
            for child in node.get("children", []):
                visit(child, world)
            if "mesh" not in node:
                return
            mesh = d["meshes"][node["mesh"]]
            if node["mesh"] in used and any(paintable(materials[p["material"]]) for p in mesh["primitives"]):
                mesh = deepcopy(mesh)
                node["mesh"] = append(d["meshes"], mesh)
            used.add(node["mesh"])
            if any(node.get("weights", mesh.get("weights", []))):
                raise Problem("set the default morph weights to zero and draw fresh guides")
            for p in mesh["primitives"]:
                if p.get("mode", 4) != 4:
                    raise Problem("triangulate the export first")
                mat = materials[p["material"]]
                selected = paintable(mat)
                if selected and "COLOR_1" in p["attributes"]:
                    raise Problem("export one vertex colour set per painted surface")

                points = self.array(p["attributes"]["POSITION"])
                # In the rest pose a skinned primitive is in bind space. The mesh node transform is ignored.
                if "skin" not in node:
                    points = points @ world[:3, :3].T + world[:3, 3]
                faces = (
                    self.array(p["indices"]).reshape(-1, 3)
                    if "indices" in p
                    else np.arange(len(points)).reshape(-1, 3)
                )
                mirrored = "skin" not in node and np.linalg.det(world[:3, :3]) < 0
                xyz = points[faces][:, :, [0, 2, 1]] * [1, -1, 1]
                self.parts.append(Part(p, mat, faces, xyz, selected, mirrored))

        for root in d["scenes"][0]["nodes"]:
            visit(root, np.eye(4))
        self.targets = [p for p in self.parts if p.selected]
        names = {p.material.get("name", "") for p in self.targets}
        if not self.targets or set(only or ()) - names:
            raise Problem(
                "select opaque materials with --only. Available: "
                + ", ".join(
                    sorted(
                        {
                            p.material.get("name", "")
                            for p in self.parts
                            if p.material.get("alphaMode", "OPAQUE") == "OPAQUE"
                        }
                    )
                )
            )
        self.channel = max(
            sum(k.startswith("TEXCOORD_") for k in p.primitive["attributes"]) for p in self.targets
        )

    def other_textures(self):
        """Whether painted materials have textures besides the colour that the paint replaces."""
        return any(
            key.endswith("Texture") and key != "baseColorTexture"
            for part in self.targets
            for item in walk(part.material)
            for key in item
        )

    def view(self, index):
        v = self.doc["bufferViews"][index]
        start = v.get("byteOffset", 0)
        return memoryview(self.binary)[start : start + v["byteLength"]]

    def array(self, index):
        a = self.doc["accessors"][index]
        if "sparse" in a:
            raise Problem("export without sparse accessors")
        v = self.doc["bufferViews"][a["bufferView"]]
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        dtype = np.dtype(
            {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        )
        return np.ndarray(
            (a["count"], n),
            dtype,
            self.view(a["bufferView"]),
            a.get("byteOffset", 0),
            (v.get("byteStride", n * dtype.itemsize), dtype.itemsize),
        )

    def floats(self, index):
        data = self.array(index)
        return data / np.iinfo(data.dtype).max if self.doc["accessors"][index].get("normalized") else data

    def store(self, raw):
        start = len(self.binary) + len(self.extra)
        self.extra.extend(raw)
        self.extra.extend(bytes(-len(self.extra) % 4))
        return append(self.doc["bufferViews"], dict(buffer=0, byteOffset=start, byteLength=len(raw)))

    def attribute(self, array, **metadata):
        # Vertex attributes in a GLB start on four-byte boundaries, even for custom byte data.
        rows = np.ascontiguousarray(array).view("u1").reshape(len(array), -1)
        padding = -rows.shape[1] % 4 if array.ndim > 1 else 0
        if padding:
            rows = np.pad(rows, ((0, 0), (0, padding)))
        index = self.store(rows.tobytes())
        if padding:
            self.doc["bufferViews"][index]["byteStride"] = rows.shape[1]
        metadata.update(count=len(array), bufferView=index, byteOffset=0)
        return append(self.doc["accessors"], metadata)

    def set_uv(self, part, uv):
        """A GLB has one index for all attributes. Copy even skin weights and morph deltas at new seams."""
        p = part.primitive
        attrs = p["attributes"]
        attrs.pop("COLOR_0", None)  # baked into the replacement colour, including the unpainted areas
        if uv is None:
            return
        keys = np.column_stack((part.faces.ravel(), uv.reshape(-1, 2)))
        unique, remap = np.unique(keys, axis=0, return_inverse=True)
        old = unique[:, 0].astype(int)
        if not np.array_equal(old, np.arange(len(self.array(attrs["POSITION"])))):
            for attributes in [attrs] + p.get("targets", []):
                for name, index in attributes.items():
                    data = self.array(index)[old]
                    meta = self.doc["accessors"][index].copy()
                    if "min" in meta:
                        meta.update(min=data.min(0).tolist(), max=data.max(0).tolist())
                    attributes[name] = self.attribute(data, **meta)
            small = len(old) < 65536
            p["indices"] = self.attribute(
                remap.ravel().astype("<u2" if small else "<u4"),
                type="SCALAR",
                componentType=5123 if small else 5125,
            )
        index = self.attribute(unique[:, 1:].astype("<f4"), type="VEC2", componentType=5126)
        if not self.channel:
            for name in [name for name in attrs if name.startswith("TEXCOORD_")]:
                del attrs[name]
        for i in range(self.channel + 1):
            attrs.setdefault(f"TEXCOORD_{i}", index)

    def prune(self):
        """Drop the colours and vertices that the paint replaced, so the game never loads them."""
        d = self.doc
        known = ("KHR_materials_", "KHR_texture_", "KHR_lights_", "EXT_texture_")
        if not all(name.startswith(known) for name in d.get("extensionsUsed", [])):
            return  # An unknown extension could point at data in its own way.

        def keep(kind, users):
            used = sorted({holder[key] for holder, key in users})
            for holder, key in users:
                holder[key] = used.index(holder[key])
            d[kind] = [d[kind][i] for i in used]

        shapes = [p for m in d["meshes"] for p in m["primitives"]]
        clips = [s for a in d.get("animations", []) for s in a["samplers"]]
        keep("textures", [(v, "index") for m in walk(d["materials"]) for k, v in m.items() if k.endswith("Texture")])
        keep("images", [(t, "source") for t in walk(d["textures"]) if "source" in t])
        keep(
            "accessors",
            [(a, k) for p in shapes for a in (p["attributes"], *p.get("targets", [])) for k in a]
            + [(p, "indices") for p in shapes if "indices" in p]
            + [(s, "inverseBindMatrices") for s in d.get("skins", []) if "inverseBindMatrices" in s]
            + [(s, k) for s in clips for k in ("input", "output")],
        )
        keep("bufferViews", [(v, "bufferView") for v in walk([d["accessors"], d["images"]]) if "bufferView" in v])

    def save(self, atlas, output):
        d = self.doc
        image = append(
            d.setdefault("images", []), dict(bufferView=self.store(atlas), mimeType="image/png", name="Paint")
        )
        texture = append(d.setdefault("textures", []), dict(source=image))
        for part in self.targets:
            pbr = part.material.setdefault("pbrMetallicRoughness", {})
            pbr.pop("baseColorFactor", None)
            pbr["baseColorTexture"] = dict(index=texture, texCoord=self.channel)
        self.prune()
        old, self.binary, self.extra = self.binary + self.extra, b"", bytearray()
        for view in d["bufferViews"]:
            start = view.get("byteOffset", 0)
            view["byteOffset"] = len(self.extra)
            self.extra.extend(old[start : start + view["byteLength"]])
            self.extra.extend(bytes(-len(self.extra) % 4))
        d["buffers"][0]["byteLength"] = size = len(self.extra)
        data = json.dumps(d, separators=(",", ":"), allow_nan=False).encode()
        data += b" " * (-len(data) % 4)
        with output.open("wb") as out:
            out.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(data) + size, len(data), b"JSON"))
            out.write(data)
            out.write(struct.pack("<I4s", size, b"BIN\0"))
            out.write(self.extra)
