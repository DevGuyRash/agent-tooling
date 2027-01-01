"""Makes a model small enough to go inside a page: a .glb with everything it needs in it, and nothing else. Plain Python, but for what's asked of Blender: see handing.py.

A game file keeps every corner, bone and movement of whatever shows. Only its pictures get smaller, so what somebody turns in a browser is the file itself. Of any other model, and of one with
more triangles than a browser turns smoothly, Blender makes such a file first. Whoever is given the page gets all that's in here, so no file goes in that isn't the model's own (see
belongings.py), and none that doesn't show.
"""
import base64
import gzip
import json
from pathlib import Path
import struct
from typing import NamedTuple

from facts.check import textures
from facts.raw import File
from .upright import rooted

LARGEST = 1024  # dots along the longer side of a picture inside it
LEAVE = 3_000_000  # a file up to this many bytes goes in as it is
MOST = 300_000  # triangles that a browser turns smoothly on an ordinary computer or phone
KINDS = {"PNG": "image/png", "JPEG": "image/jpeg", "WebP": "image/webp"}  # of pictures that every browser shows
GONE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR42mP4z/AfAAQAAf8c9+lcAAAAAElFTkSuQmCC")  # one pink dot, for a picture that isn't to be had, as Blender shows it
CANT = {"KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_texture_basisu"}  # packed in ways the viewer can't read


def read(path):
    """A .glb or .gltf as what it says of itself and the data of each stretch of it, or nothing where it's packed in a way that only Blender can open. What nobody would see of it is left out."""
    file = File(Path(path))
    told = file.told
    if CANT & set(told.get("extensionsRequired", ())) or len(told.get("buffers", ())) != 1:
        return None
    shown = {node["mesh"] for node in file.reached() if "mesh" in node}
    for i, mesh in enumerate(told.get("meshes", ())):
        if i not in shown:
            mesh["primitives"] = []
    pieces = file.pieces()
    worn = {piece.get("material") for piece in pieces}
    told["materials"] = [material if i in worn else {} for i, material in enumerate(told.get("materials", ()))]
    used = {i for piece in pieces for some in (piece["attributes"], *piece.get("targets", ())) for i in some.values()} | {piece["indices"] for piece in pieces if "indices" in piece}
    used |= {skin["inverseBindMatrices"] for skin in told.get("skins", ()) if "inverseBindMatrices" in skin}
    used |= {sampler[end] for clip in told.get("animations", ()) for sampler in clip["samplers"] for end in ("input", "output")}
    lists = [told["accessors"][i] for i in used]
    views = {one.get("bufferView") for one in lists} | {one["sparse"][part]["bufferView"] for one in lists if "sparse" in one for part in ("indices", "values")}
    blobs = [file.view(i) if i in views else b"" for i in range(len(told.get("bufferViews", ())))]
    return (told, blobs) if dressed(file, blobs) else None


def dressed(file, blobs):
    """Leaves a file no pictures but those it wears, and puts each into a stretch of its own. Gives back whether a browser can show all of them."""
    told, pictures, laid = file.told, {}, {}  # which place each picture and each texture has now, by the one it had
    images, shown = [], []
    for use in [use for _, _, use in textures(file) if "index" in use]:
        if (at := use["index"]) not in laid:
            texture = dict(told["textures"][at])
            source = texture.pop("extensions", {}).get("EXT_texture_webp", {}).get("source", texture.get("source"))
            if source not in pictures:
                data, kind = file.picture(source) if source is not None else (b"", "")
                if data and kind not in KINDS:
                    return False
                data, kind = (data, kind) if data else (GONE, "PNG")
                pictures[source] = len(images)
                images.append(dict(mimeType=KINDS[kind], bufferView=len(blobs)))
                told["bufferViews"].append(dict(buffer=0, byteLength=len(data)))
                blobs.append(data)
            laid[at] = len(shown)
            shown.append(dict(texture, source=pictures[source]))
        use["index"] = laid[at]
    told["images"], told["textures"] = images, shown
    return True


def written(told, blobs):
    """The same as the bytes of a .glb."""
    data = bytearray()
    for view, blob in zip(told["bufferViews"], blobs):
        data += b"\0" * (-len(data) % 4)
        view.update(buffer=0, byteOffset=len(data), byteLength=len(blob))
        data += blob
    data += b"\0" * (-len(data) % 4)
    told["buffers"] = [dict(byteLength=len(data))]
    head = json.dumps(told, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    return struct.pack("<4sII", b"glTF", 2, 28 + len(head) + len(data)) + struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(data), b"BIN\0") + bytes(data)


def triangles(told):
    """How many triangles a game file has drawn."""
    each = [sum(told["accessors"][part.get("indices", part["attributes"].get("POSITION"))]["count"] // 3 for part in mesh["primitives"] if part.get("mode", 4) == 4) for mesh in told.get("meshes", ())]
    return sum(each[node["mesh"]] for node in told.get("nodes", ()) if "mesh" in node)


def moved(told, blobs, name, other, more):
    """A game file with the one movement that another of the same model has, by this name. What moves is found by its name and those of all it hangs on."""
    there = {i: way for way, i in ways(other).items()}
    here, movement, places, blobs = ways(told), dict((other.get("animations") or [{}])[0], name=name), {}, list(blobs)
    channels = [dict(channel, target=dict(channel["target"], node=here[there[channel["target"]["node"]]])) for channel in movement.get("channels", ()) if there.get(channel["target"].get("node")) in here]
    if not channels:
        return told, blobs
    movement["channels"] = channels
    for sampler in movement["samplers"]:
        for end in ("input", "output"):
            was = sampler[end]
            if was not in places:
                accessor = dict(other["accessors"][was])
                view = {key: value for key, value in other["bufferViews"][accessor["bufferView"]].items() if key == "byteStride"}
                blobs.append(more[accessor["bufferView"]])
                told["bufferViews"].append(dict(view, buffer=0, byteLength=len(blobs[-1])))
                told["accessors"].append(dict(accessor, bufferView=len(blobs) - 1))
                places[was] = len(told["accessors"]) - 1
            sampler[end] = places[was]
    told.setdefault("animations", []).append(movement)
    return told, blobs


def ways(told):
    """Every node of a game file by its name and those of all it hangs on, as {names from the top down: its number}."""
    nodes, out = told.get("nodes", ()), {}
    todo = [(i, ()) for i in told["scenes"][told.get("scene", 0)].get("nodes", ())]
    while todo:
        i, above = todo.pop()
        way = (*above, nodes[i].get("name", ""))
        out.setdefault(way, i)
        todo += [(child, way) for child in nodes[i].get("children", ())]
    return out


class Carried(NamedTuple):
    text: str = ""  # the model, as text that a page can hold. Nothing where a browser couldn't show it truly
    why: str = ""  # why that is
    left: int = 0  # how many triangles it has left where it had more than a browser turns smoothly, or 0 where it has them all
    middle: bool = False  # whether it stands at the middle of the scene in metres, and not where its own file has it


def carried(path, works, largest=LARGEST):
    """A model as it goes into a page."""
    path, left, middle, side = Path(path), 0, False, works.up.get(str(path))
    held = read(path) if path.suffix.lower() in (".glb", ".gltf") and not works.without.get(str(path)) else None
    if held is None or triangles(held[0]) > MOST:
        path, left, why = works.turnable(str(path))
        if why:
            return Carried(why=why)
        held, middle, side = read(path), True, ""  # which Blender has turned already
    told, blobs = held
    if side:
        told = rooted(told, side)
    if sum(map(len, blobs)) > LEAVE:
        folder = works.scratch / "carried"
        folder.mkdir(exist_ok=True)
        wants = {}
        for i, image in enumerate(told.get("images", ())):
            blob = blobs[image["bufferView"]]
            own = folder / f"{len(list(folder.iterdir()))}.{image['mimeType'].split('/')[1]}"
            own.write_bytes(blob)
            wants[f"m{i}"] = dict(source=str(own), most=largest)
        for name, (blob, kind) in works.press(wants).items() if wants else ():
            image = told["images"][int(name[1:])]
            if len(blob) < len(blobs[image["bufferView"]]):
                blobs[image["bufferView"]], image["mimeType"] = blob, kind
        for i, image in enumerate(told.get("images", ())):
            if image["mimeType"] == "image/webp":
                for texture in told.get("textures", ()):
                    if texture.get("source") == i:
                        texture["extensions"] = dict(EXT_texture_webp=dict(source=i))
    return Carried(base64.b64encode(gzip.compress(written(told, blobs), 9, mtime=0)).decode(), "", left, middle)
