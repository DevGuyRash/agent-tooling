"""What belongs to a model: its own file, and which of the files that it names may be opened for it. And what tells one version of all that from the next.

A model can come from anybody, and its file can name any other on this computer. Whatever is opened for it can end up in a picture, a game file or a page that's passed on. So only what lies in the
model's own folder, or in one inside it, is opened, wherever links lead, and of that nothing but the pictures and the data that models are made of. A model may lie among somebody's downloads, so no text
is ever read for it. Whoever asked is told what else it names. A .blend isn't a parcel but the workshop that somebody works in. It wears pictures and borrows parts from wherever its maker keeps them,
as it does in Blender itself, and that's told as well: see borrowed().

What's under "in Blender" runs there. The rest is plain Python."""
from contextlib import contextmanager
from glob import escape
import mmap
import os
from pathlib import Path
import re
import stat
import time
from urllib.parse import quote, unquote

from record import fingerprint

GLTF = ".glb", ".gltf"
SCENES = ".blend", ".py"
FILES = (".blend", *GLTF, ".fbx", ".obj", ".ply", ".stl", ".usd", ".usda", ".usdc", ".usdz")
MODELS = (*FILES, ".py")
READS, TEXTS = "GeometryNodeImport", ("GeometryNodeImportText", "GeometryNodeImportCSV")  # what the kinds of nodes are called that read a file, and those that read a text
TILES = {"<UDIM>": "[0-9]" * 4, "<UVTILE>": "u[0-9]*_v[0-9]*"}  # what stands in the name of a picture that's cut into several files, and how those are called
NOWHERE = "not opened"  # a folder that isn't there, where whatever isn't opened is said to lie instead
DATA = ".bin", ".glbin", ".glbuf"  # how a file ends that holds the numbers of a .gltf, as its standard has it. What's in there can be anything
PICTURES = b"\x89PNG", b"\xff\xd8\xff", b"\xabKTX", b"BM", b"II*\0", b"MM\0*", b"v/1\x01", b"#?RADIANCE", b"GIF8", b"DDS ", b"\0\0\0\x0cjP"  # how pictures begin


def left_out(name, names):
    """What every command says when a model is taken without all that its file holds. names: what it was photographed on, as gde/door.py found it."""
    some = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
    return f"{name}: left out {some}, which {'looks' if len(names) == 1 else 'look'} like what it was photographed on. Only the size of the file still counts it. --ground keeps it"


class Stranger(Exception):
    """A model that can't do without a file that isn't its own. The text says which."""


# ---- which files are its own
def own(model, name):
    """Where something lies that a model names, or None if that's not in the model's own folder or in one inside it. Nor may it be hidden there, or anything but a file. It needn't be there at all."""
    home = os.path.dirname(os.path.abspath(model))
    try:
        real, place = os.path.realpath(home), os.path.normpath(os.path.join(home, name))
        if not (_inside(place, home) or _inside(place, real)):  # asked first, since only to look for a file on another computer already calls that one
            return None
        found = os.path.realpath(place)
        if not _inside(found, real) or not stat.S_ISREG(os.stat(found).st_mode):
            return None
    except (FileNotFoundError, NotADirectoryError):  # it would be its own, and is lost
        pass
    except (OSError, ValueError):  # no file can have such a name, or nobody may look
        return None
    return Path(place)


def _inside(path, folder):
    folder = os.path.normcase(folder).rstrip(os.sep) + os.sep
    return os.path.normcase(path).startswith(folder) and not any(part.startswith(".") for part in path[len(folder):].split(os.sep))


def lies_beside(uri):
    """The name of the file that an address in a glTF file leads to, or nothing where the address holds the data itself. It's read the way Blender reads it, which takes a backslash for a slash, as files
    from Windows have it, and takes data for a file where that isn't written the usual way."""
    return "" if uri.startswith("data:") and ";base64," in uri else unquote(uri.replace("\\", "/"))


def named(model, name, what):
    """Where something lies that a glTF file names among its "buffers" or its "images", or None if it isn't to be opened."""
    place = own(model, name)
    if place is None or what == "buffers":
        return place if place and place.suffix.lower() in DATA else None
    try:
        with open(place, "rb") as file:
            head = file.read(16)
    except OSError:  # it's lost, or can't be read
        return place
    return place if head.startswith(PICTURES) or head[8:12] == b"WEBP" or head[4:8] == b"ftyp" or place.suffix.lower() == ".tga" else None  # which is the only one that says nothing of itself


def lighter(model):
    """The lighter copies that lie beside a game file, for a game to take when it's far away, the nearest first."""
    path = Path(model)
    return [copy for copy in sorted(path.parent.glob(escape(path.stem) + "_lod*.glb")) if own(path, copy.name)]


def bumper(model):
    """The simple shape for players to bump into that belongs beside a game file, or None where only something that isn't its own is called so."""
    return own(model, Path(model).stem + "_collision.glb")


def of_a_game_file(model):
    """Every file that goes with a .glb or .gltf, as {where it lies, whether it's there or not: whether it's opened for the model}: what it names, and what takes its place in a game."""
    from facts.raw import File

    home, simple = os.path.dirname(os.path.abspath(model)), Path(model).stem + "_collision.glb"
    found = {os.path.normpath(os.path.join(home, name)): bool(place) for name, place in File(model).outside()}
    return {**found, os.path.join(home, simple): bool(own(model, simple)), **{os.path.abspath(copy): True for copy in lighter(model)}}


# ---- which version it is
def marks(model, files, began=None):
    """What a model is made of, as {where each file lies from the model's folder: what tells its content from any other, "" where there's nothing, or None where it isn't opened for the model}. Its own
    file goes under "". files: the others, as drawn_on() has them. began: when somebody began to read all that, on time.time(). Nobody knows which state they got of a file that was changed since
    then, so it never counts as unchanged."""
    home = os.path.dirname(os.path.abspath(model))
    told = lambda file: mark(file) + " changed meanwhile" * (began is not None and _changed(file, began))
    return {"": told(model), **{near(file, home): told(file) if opens else None for file, opens in sorted(files.items())}}


def unchanged(model, was):
    """Whether a model is still made of the same, by what marks() gave. Every file is asked for again, since one that wasn't there, or wasn't opened, may have been put right."""
    if Path(model).suffix.lower() == ".py" or was.get("") != mark(model):
        return False
    home = os.path.dirname(os.path.abspath(model))
    places = {name: os.path.normpath(os.path.join(home, name)) for name in was if name}
    files = {place: was[name] is not None or bool(own(model, place)) for name, place in places.items()}
    if Path(model).suffix.lower() in GLTF:
        files.update(of_a_game_file(model))
    return marks(model, files) == was


def touched(model, names, since):
    """Whether anybody has changed a model since that moment, or anything it's made of, by the names that marks() gave. It may be as it was again by now, and still have been another one meanwhile."""
    home = os.path.dirname(os.path.abspath(model))
    return any(_changed(os.path.join(home, name) if name else model, since) for name in names)


def _changed(file, since):
    """Whether a file was changed after that moment. An archive tells the time without saying where, so what comes out of one can seem to be from tomorrow, which says nothing."""
    try:
        told = os.stat(file)
    except OSError:
        return False
    return any(since < at < time.time() + 60 for at in (told.st_mtime, told.st_ctime))


def mark(path):
    """What tells the content of a file from any other, or "" where there's none."""
    try:
        return fingerprint(path) if os.path.isfile(path) else ""
    except OSError:
        return ""


def near(path, folder=None):
    """A path as it's seen from a folder, or from here, and whole where no way leads there, as from one drive of Windows to another."""
    try:
        return os.path.relpath(path, folder)
    except ValueError:
        return os.path.abspath(path)


def way(path, folder):
    """The same for telling files of one name apart: it's equal whatever links somebody took there, and stays so when both move together."""
    return near(os.path.realpath(path), os.path.realpath(folder)).replace(os.sep, "/")


# ---- in Blender
strangers = {}  # what the model that was opened last names and didn't get, because it isn't its own: {what it calls it: where that is, unless its file says so itself}


@contextmanager
def only_its_own(model):
    """Goes round whatever opens a model, and sees to it that it gets no more than its own files. What it didn't get is in strangers, and is as good as missing in the scene."""
    strangers.clear()
    kind = Path(model).suffix.lower()
    for layer in _usd(model)[0] if kind.startswith(".usd") else ():  # which it's built of
        if not own(model, layer):
            strangers[layer] = layer
            raise Stranger(needs(model))
    try:
        yield
    except Exception as error:
        if strangers:
            raise Stranger(needs(model)) from error
        raise
    if kind == ".blend":
        _without_reading(model)
    elif kind not in GLTF:  # whose importer asks beforehand: see ask()
        _without_wearing(model)


def needs(model):
    """That a model can't be opened, and why."""
    return f"{Path(model).name} needs {next(iter(strangers))}, and only what models are made of is opened for one, inside its own folder. Put that there, or save the model as one file, such as a .glb"


def ask(gltf):
    """For Blender's importer of glTF files, before it opens any other file: has it look for a stranger where there's nothing."""
    for what in "buffers", "images":
        for one in getattr(gltf.data, what) or ():
            if one.uri and (name := lies_beside(one.uri)) and not named(gltf.filename, name, what):
                strangers[name] = ""
                one.uri = quote(f"{NOWHERE}/{Path(name).name or 'nameless'}")


def _without_wearing(model):
    import bpy

    for block in (*bpy.data.images, *bpy.data.volumes):
        if block.filepath and not block.packed_file:
            place = bpy.path.abspath(block.filepath, library=block.library)
            if any(os.path.exists(each) and not own(model, each) for each in _files(place)):
                strangers[place] = place
                if getattr(block, "source", "") == "TILED":  # what isn't there at all can't be written down in pieces
                    block.source = "FILE"
                block.filepath = os.path.join(os.path.dirname(os.path.abspath(model)), NOWHERE, os.path.basename(place))


def _files(place):
    """The files that a path stands for: itself, or every piece of a picture that's cut into several."""
    for sign, name in TILES.items():
        if sign in place:
            folder, whole = os.path.split(place)
            return list(map(str, Path(folder).glob(name.join(map(escape, whole.split(sign))))))
    return [place]


def borrowed(model):
    """What the model that Blender has open is made of and that lies outside its own folder, which only a .blend may have, as seen from there. It's every file that this one names, such as pictures, shapes
    and other .blend files, whatever they're used for. Left out is what never shows: pictures that nothing uses, or only the sky and what somebody hung up to work by, and sounds and scripts."""
    import bpy

    if Path(model).suffix.lower() not in SCENES:
        return []
    users, worn = bpy.data.user_map(), lambda block: os.path.normpath(bpy.path.abspath(block.filepath, library=block.library))

    def shows(block):
        """Whether something that can be seen has to do with it, by whatever uses it, and what uses that."""
        found, left = set(), [block]
        while left:
            for one in users.get(left.pop(), ()):
                if isinstance(one, bpy.types.Object) and one.type not in ("EMPTY", "CAMERA"):
                    return True
                if one not in found and not isinstance(one, (bpy.types.Object, bpy.types.World, bpy.types.Camera)):
                    found.add(one)
                    left.append(one)
        return False

    shown = {worn(block) for block in bpy.data.images if shows(block)}
    never = {worn(block) for some in (bpy.data.images, bpy.data.sounds, bpy.data.texts) for block in some if block.filepath} - shown
    named = {os.path.normpath(place) for place in bpy.utils.blend_paths(absolute=True, packed=False, local=False)} - never
    home, blender = os.path.dirname(os.path.abspath(model)), os.path.realpath(bpy.utils.system_resource("DATAFILES"))  # whose own nodes and brushes anybody has
    files = sorted({each for place in named for each in _files(place) if os.path.isfile(each)})
    return [near(place, home) for place in files if not own(model, place) and not _inside(os.path.realpath(place), blender)]


def _without_reading(model):
    """Nodes can read any file and build a shape of it, or letters."""
    import bpy

    for tree in bpy.data.node_groups:
        for node in [node for node in tree.nodes if node.bl_idname.startswith(READS)]:
            path = node.inputs.get("Path")
            known = path is not None and not path.is_linked  # and not only once the nodes run
            place = bpy.path.abspath(path.default_value, library=tree.library) if known else ""
            text = node.bl_idname in TEXTS
            if not known or place and (text or not own(model, place)):
                strangers[path.default_value if known else f"what {node.name} in {tree.name} reads"] = "" if text else place  # a text isn't opened wherever it lies
                tree.nodes.remove(node)


def drawn_on(model):
    """Every other file that the model which Blender has open is made of, as {where it lies, whether it's there or not: whether it's opened for it}. Asked before anything else is opened beside it."""
    import bpy

    kind = Path(model).suffix.lower()
    if kind in GLTF:  # of which Blender keeps the pictures, and not where they came from
        return of_a_game_file(model)
    found = [place for place in bpy.utils.blend_paths(absolute=True, packed=False, local=False) if NOWHERE not in Path(place).parts]
    found += _materials(model) if kind == ".obj" else [place for some in _usd(model) for place in some] if kind.startswith(".usd") else []
    found += [bpy.path.abspath(node.inputs["Path"].default_value, library=tree.library) for tree in bpy.data.node_groups for node in tree.nodes if node.bl_idname.startswith(READS)]  # which 4.5 leaves out
    found += [each for place in found for each in _files(str(place)) if each != str(place)]
    own_file, shut = os.path.abspath(model), [os.path.abspath(place) for place in strangers.values() if place]
    return {**{place: True for place in map(os.path.abspath, found) if place != own_file and not os.path.isdir(place)}, **dict.fromkeys(shut, False)}


def _materials(model):
    """The files that an .obj has its colours from: those it names, and one that's called as it is, which Blender opens too."""
    names = [Path(model).with_suffix(".mtl").name]
    with open(model, "rb") as file:
        if os.fstat(file.fileno()).st_size:
            with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as text:
                names += [line.decode("utf-8", "replace").strip().strip('"') for line in re.findall(rb"(?m)^[ \t]*mtllib[ \t]+([^\r\n]+)", text)]
    return [os.path.join(os.path.dirname(os.path.abspath(model)), name) for name in names]


def _usd(model):
    """What a USD file is made of: the other USD files it's built of, and pictures and so on. Nothing where this Blender hasn't got what can tell."""
    try:
        from pxr import UsdUtils
    except ImportError:
        return [], []
    layers, others, lost = UsdUtils.ComputeAllDependencies(str(model))
    real = os.path.realpath(model)
    within = lambda path: path.partition("[")[0]  # what lies in a .usdz is called a.usdz[b.png]
    return [path for path in dict.fromkeys(within(layer.realPath) for layer in layers) if path and os.path.realpath(path) != real], [path for path in map(within, (*others, *lost)) if path]
