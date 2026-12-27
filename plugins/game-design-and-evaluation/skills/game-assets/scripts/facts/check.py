"""What is wrong with the way a glTF file is put together, by the rules every engine reads it by. An importer that is kind about them hides it.

The rules are those of https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html that a broken export breaks. Khronos' own validator knows many more."""
import struct

from .fact import Unsure, np
from .raw import KIND, WIDTH, kind_of

KINDS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WebP", "image/ktx2": "KTX2"}


def faults(file):
    """A short sentence for each. Where one part is broken the parts that rest on it aren't looked at."""
    found = [*_container(file)]
    try:
        found += _references(file)
        if not found:
            found += _stretches(file)
        for look in (_pieces, _skins, _clips, _pictures) if not found else ():
            try:
                found += look(file)
            except Unsure:  # squeezed, and then only an engine can tell
                continue
    except (KeyError, IndexError, TypeError, ValueError, struct.error, OSError) as error:
        found.append(f"it can't be followed any further: {type(error).__name__} {error}")
    return found


def _container(file):
    data = file.path.read_bytes()
    if data[:4] == b"glTF":
        version, length = struct.unpack_from("<II", data, 4)
        if version != 2:
            yield f"it's version {version}, and games read version 2"
        if length != len(data):
            yield f"it says it is {length:,} bytes long and has {len(data):,}, so it was cut off or added to"
    if file.told is None:
        yield "it has no description of what's in it"
    elif not str(file.told.get("asset", {}).get("version", "")).startswith("2."):
        yield "it doesn't say which version of glTF it is"


def _references(file):
    """Everything that points at something else has to point at something."""

    def there(what, i, of, name):
        if i is not None and not (isinstance(i, int) and 0 <= i < len(file.all(of))):
            yield f"{what} asks for {name} {i}, which isn't there"

    for i, scene in enumerate(file.all("scenes")):
        for n in scene.get("nodes", []):
            yield from there(f"scene {i}", n, "nodes", "node")
    parents = {}
    for i, node in enumerate(file.all("nodes")):
        for key, of in ("mesh", "meshes"), ("skin", "skins"), ("camera", "cameras"):
            yield from there(f"node {i}", node.get(key), of, key)
        for child in node.get("children", []):
            yield from there(f"node {i}", child, "nodes", "node")
            if child in parents:
                yield f"node {child} hangs on two others, {parents[child]} and {i}"
            parents[child] = i
    for start in parents:
        seen, at = set(), start
        while at in parents and at not in seen:
            seen.add(at)
            at = parents[at]
        if at == start:
            yield f"node {start} hangs on itself"
            break
    for i, mesh in enumerate(file.all("meshes")):
        for j, piece in enumerate(mesh["primitives"]):
            what = f"mesh {i} piece {j}"
            yield from there(what, piece.get("material"), "materials", "material")
            for accessor in (piece.get("indices"), *piece["attributes"].values(), *(a for target in piece.get("targets", []) for a in target.values())):
                yield from there(what, accessor, "accessors", "list")
            if "POSITION" not in piece["attributes"]:
                yield f"{what} has no positions"
    for i, texture in enumerate(file.all("textures")):
        yield from there(f"texture {i}", texture.get("source"), "images", "picture")
        yield from there(f"texture {i}", texture.get("sampler"), "samplers", "sampler")
    for i, _, used in textures(file):
        yield from there(f"material {i}", used.get("index"), "textures", "texture")
    for i, one in enumerate(file.all("accessors")):
        yield from there(f"list {i}", one.get("bufferView"), "bufferViews", "stretch")
    for i, view in enumerate(file.all("bufferViews")):
        yield from there(f"stretch {i}", view.get("buffer"), "buffers", "buffer")
    for i, image in enumerate(file.all("images")):
        yield from there(f"picture {i}", image.get("bufferView"), "bufferViews", "stretch")


def textures(file):
    """Every picture a material uses, as (the material's number, what for, the reference itself)."""

    def inside(block, name):
        for key, value in block.items():
            if key.endswith("Texture") and isinstance(value, dict):
                yield key, value
            elif isinstance(value, dict):
                yield from inside(value, key)

    for i, material in enumerate(file.all("materials")):
        for key, value in inside(material, ""):
            yield i, key, value


def _stretches(file):
    """Every list of numbers lies inside its stretch of a buffer, and that inside the buffer."""
    for i, (block, data) in enumerate(zip(file.all("buffers"), file._buffers)):
        if data is None or len(data) < block["byteLength"]:
            yield f"buffer {i} should hold {block['byteLength']:,} bytes and holds {len(data or b''):,}"
    for i, view in enumerate(file.all("bufferViews")):
        if view.get("byteOffset", 0) + view["byteLength"] > file.told["buffers"][view["buffer"]]["byteLength"]:
            yield f"stretch {i} runs past the end of its buffer"
    for i, one in enumerate(file.all("accessors")):
        if one["componentType"] not in KIND or one["type"] not in WIDTH or one["count"] < 1:
            yield f"list {i} holds {one['count']} of a kind that doesn't exist"
        elif "bufferView" in one:
            view = file.told["bufferViews"][one["bufferView"]]
            size = np.dtype(KIND[one["componentType"]]).itemsize * WIDTH[one["type"]]
            if one.get("byteOffset", 0) + (view.get("byteStride") or size) * (one["count"] - 1) + size > view["byteLength"]:
                yield f"list {i} runs past the end of its stretch"


def _pieces(file):
    needs = {}
    for i, _, used in textures(file):
        needs.setdefault(i, set()).add(used.get("extensions", {}).get("KHR_texture_transform", {}).get("texCoord", used.get("texCoord", 0)))
    for i, mesh in enumerate(file.all("meshes")):
        for j, piece in enumerate(mesh["primitives"]):
            what, has = f"mesh {mesh.get('name', i)} piece {j}", piece["attributes"]
            for number in sorted(needs.get(piece.get("material"), ())):
                if f"TEXCOORD_{number}" not in has:
                    yield f"{what} wears a picture and has no layout for it"
            corners = file.told["accessors"][has["POSITION"]]["count"]
            if any(file.told["accessors"][a]["count"] != corners for a in has.values()):
                yield f"{what} has a different number of corners in each of its lists"
                continue
            for name, a in has.items():
                values = file.numbers(a)
                if values.dtype.kind == "f" and not np.isfinite(values).all():
                    yield f"{what} has {name.lower()} that isn't a number"
                elif name == "NORMAL" and len(values) and (off := np.abs(np.linalg.norm(values, axis=1) - 1) > 0.02).any():
                    yield f"{what} has {off.sum():,} normals that aren't one long"
                elif name == "POSITION":
                    told = file.told["accessors"][a]
                    unit = np.iinfo(KIND[told["componentType"]]).max if told.get("normalized") else 1  # both are given as the whole numbers it stores
                    if "min" not in told or "max" not in told:
                        yield f"{what} doesn't say how large it is"
                    elif np.abs(np.stack([values.min(0) - np.array(told["min"]) / unit, values.max(0) - np.array(told["max"]) / unit])).max() > 1e-4 * max(float(np.ptp(values, 0).max()), 1e-6):
                        yield f"{what} says it's another size than it is"
            if "indices" in piece and (top := int(file.numbers(piece["indices"]).max())) >= corners:
                yield f"{what} asks for corner {top:,} and has {corners:,}"


def _skins(file):
    for i, node in enumerate(file.all("nodes")):
        if "skin" not in node or "mesh" not in node:
            continue
        joints = len(file.told["skins"][node["skin"]]["joints"])
        for j, piece in enumerate(file.told["meshes"][node["mesh"]]["primitives"]):
            what, has = f"node {node.get('name', i)} piece {j}", piece["attributes"]
            weights = [file.numbers(has[name]) for name in sorted(has) if name.startswith("WEIGHTS_")]
            bones = [file.numbers(has[name]) for name in sorted(has) if name.startswith("JOINTS_")]
            if not weights or len(weights) != len(bones):
                yield f"{what} hangs on a skeleton and doesn't say which bones pull it"
                continue
            total = sum(w.sum(1, dtype=float) for w in weights)
            if (off := np.abs(total - 1) > 0.01).any():
                yield f"{what} has {off.sum():,} corners whose bones don't pull with one whole strength"
            if max(int(b[w > 0].max(initial=0)) for b, w in zip(bones, weights)) >= joints:
                yield f"{what} is pulled by a bone that isn't there"


def _clips(file):
    for i, clip in enumerate(file.all("animations")):
        what = f"clip {clip.get('name', i)}"
        for sampler in clip["samplers"]:
            times = file.numbers(sampler["input"])[:, 0]
            if not np.isfinite(times).all() or (np.diff(times) <= 0).any():
                yield f"{what} has times that don't run forward"
                break
        for channel in clip["channels"]:
            sampler = clip["samplers"][channel["sampler"]]
            times, values = (file.told["accessors"][sampler[key]]["count"] for key in ("input", "output"))
            each = 3 if sampler.get("interpolation") == "CUBICSPLINE" else 1
            if channel["target"]["path"] == "weights":
                node = file.told["nodes"][channel["target"]["node"]]
                each *= len(file.told["meshes"][node["mesh"]]["primitives"][0].get("targets", []))
            if values != times * each:
                yield f"{what} has {values:,} values for {times:,} times"
                break


def _pictures(file):
    for i, image in enumerate(file.all("images")):
        data, _ = file.picture(i)
        kind, name = kind_of(data), image.get("name") or image.get("uri") or i
        if data and not kind:
            yield f"picture {name} is of no kind a game can read"
        elif data and KINDS.get(image.get("mimeType"), kind) != kind:
            yield f"picture {name} says it's {KINDS[image['mimeType']]} and is {kind}"
