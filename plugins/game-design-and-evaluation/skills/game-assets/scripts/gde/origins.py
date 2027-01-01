"""Which line of a program made what. It listens while the program runs in Blender, and every face then carries the number of the place in the code that it came from, which Blender keeps through a join,
a bevel or a mirror.

The model has to come out as it would without that. So a shape that the program edits gets a place for the numbers only while it has no faces, since that would take every face away that the program holds
on to. What can't be told stays so, and nothing is guessed. What the program saves doesn't keep the numbers, and those that another listening left somewhere go by another name."""
from contextlib import contextmanager, suppress
from functools import partial
from itertools import islice
import os
from pathlib import Path
import secrets
import sys
from types import ModuleType

import bmesh
import bpy
import numpy as np

from scene import Problem

OURS = Path(__file__).resolve().parents[1]
# Modules that leave Blender alone, so that a program which works with numbers and lists isn't held up. The other two run code of somebody's.
APART = (sys.stdlib_module_names | {"numpy", "mathutils"}) - {"runpy", "importlib"}
# What's done to a shape that matters here. Of the operations, the first put new faces behind all others, and the second leave the faces as they are. Every other one may do anything.
BEHIND = {"create_cube", "create_grid"}
STILL = {"translate", "rotate", "scale", "transform", "recalc_face_normals", "reverse_faces", "smooth_vert", "smooth_laplacian_vert", "find_doubles", "reverse_colors", "reverse_uvs", "rotate_uvs"}
MIXES = {"from_mesh", "from_object", "remove", "sort", "clear"}
READS = {"to_mesh", "copy", "update_edit_mesh"}
LASTING = {type(len), type(list.append), type}  # the kinds of things to call that stay the same whoever calls them
ADDING = "extrude", "inset", "duplicate", "spin", "solidify", "fill", "bridge", "contextual_create"  # in the names of what puts new faces beside others, which Blender gives the numbers of those
COPIES = {"copy", "duplicate", "duplicate_move", "duplicate_move_linked"}
MAKERS = {"NODES", "REMESH", "SKIN", "VOLUME_TO_MESH", "MESH_SEQUENCE_CACHE", "OCEAN", "FLUID", "EXPLODE", "PARTICLE_INSTANCE"}  # modifiers that can put other faces in the place of an object's own
UNKNOWN = 1  # the number of what somebody has looked at and can't tell
FEW = 200  # meshes that are all looked at after every call. Where there are more, only those that it can have been about
LOOKED = 30_000_000  # faces that are gone through in all to find which ones are new


def uids(blocks):
    """The numbers that Blender tells data-blocks by, whatever they're called."""
    there = np.empty(len(blocks), np.int32)
    blocks.foreach_get("session_uid", there)
    return there


def added(now, before):
    """Where in one list of them those are that weren't in another."""
    if len(now) == len(before) + 1:  # mostly it's a single one, and a program can make thousands of them one by one
        other = np.flatnonzero(now[:-1] != before)
        at = other[0] if len(other) else len(before)
        if np.array_equal(now[at + 1:], before[at:]):
            return [int(at)]
    return np.flatnonzero(~np.isin(now, before)).tolist()


def alive(block):
    try:
        return bool(block.session_uid)
    except ReferenceError:
        return False


def called(call):
    """The name of one of Blender's own calls. Some only say it as <bpy_func CollectionObjects.link()>."""
    if type(call).__name__ == "BPyOpFunction":
        return call.idname_py().rpartition(".")[2]
    return getattr(call, "__name__", "") or repr(call).rstrip("()>").rpartition(".")[2]


WAYS = lambda path: Path(os.path.abspath(path)), lambda path: Path(path).resolve()  # a file as it's called and as it is, since either can be a detour


class Shape:
    """A shape that a program edits face by face."""

    def __init__(self, edited, tidy=False, inside=False):
        self.edited, self.many, self.inside = edited, len(edited.faces), inside  # inside: whether it's a mesh in edit mode
        self.tidy = tidy  # whether new faces come behind all others, which ends as soon as one is taken away
        self.mixed = False  # whether the last call may have done anything to it
        self.runs = []  # what came since numbers were last written, as [place, how many]. None stands for every face without a number


class Heard:
    """What the last program did. Each place is the way there through the program's own files, from the outside in, as (file, line, function)."""

    def __init__(self, program):
        self.name = f".made by {secrets.token_hex(4)}"  # what the numbers are called on a mesh. A dot in front keeps them out of Blender's own lists
        self.folders = {path(program).parent for path in WAYS}
        self.places, self.numbers = [(), ()], {(): UNKNOWN}
        self.obs, self.meshes = np.empty(0, np.int32), np.empty(0, np.int32)  # those that there were when they were last looked at
        self.objects, self.copies = {}, {}  # which place made each object, for those whose faces can't say so, such as a text or a curve, and which place made a copy of another
        self.modifiers, self.modified = {}, None  # which place gave an object each of its modifiers, and the program's own variables where the last call gave one of them any
        self.sizes, self.empty = {}, {}  # how many faces each mesh had when it was last looked at, and the meshes that had none
        self.shapes = {}
        self.last, self.touched = None, []  # where the last call was made that can have made something, and the shapes it can have changed
        self.changed = ()  # the meshes that it can have changed, or None where that may be any of them
        self.copied, self.filled = False, False  # whether it made copies, and whether it put a shape into a mesh
        self.cloned = None  # the program's own variables where it made a copy of a shape
        self.held, self.looked = [], 0  # the faces that some shapes had before it
        self.editing = False  # whether any mesh is in edit mode, where the same calls change that one
        self.off = []  # what was taken off the meshes while a file is written
        self.files = {}  # whether each file of code is the program's own
        self.quiet = set()  # what can be called without anything coming of it that has to be noted
        self.spoiled = None  # a place where the program took the numbers for its own

    def own(self, file):
        if file not in self.files:
            around = {above for path in WAYS for above in path(file).parents}
            self.files[file] = not file.startswith("<") and bool(self.folders & around) and OURS not in around  # as <frozen runpy>, which is no file at all
        return self.files[file]

    def called(self, code, _, call, first):
        """Before each call that the program makes."""
        known = call if type(call) in LASTING else getattr(call, "__code__", None)
        if known in self.quiet and self.files.get(code.co_filename):  # a program can make millions of these
            return None
        if not self.own(code.co_filename):
            return sys.monitoring.DISABLE
        # The same place in the code can call something else the next time, so it's never told to keep quiet.
        while isinstance(call, partial):
            call, first = call.func, call.args[0] if call.args else first
        kind, blender, target = type(call).__name__, True, None
        if kind in ("builtin_function_or_method", "method_descriptor"):
            target = first if kind == "method_descriptor" else call.__self__  # a method comes without what it's called on, which is the first thing it's given then
            if type(target).__name__.startswith("BM") or getattr(target, "__name__", "").startswith("bmesh"):
                return self.shaping(target, call.__name__, first)
            if call in (exec, eval):
                blender = False
            elif not type(target).__name__.startswith("bpy_") and not isinstance(target, bpy.types.bpy_struct):
                if kind == "method_descriptor" or isinstance(target, ModuleType):
                    self.quiet.add(known)
                return None
        elif kind == "BMeshOpFunc":
            return self.shaping(call, called(call), first)
        elif kind not in ("BPyOpFunction", "bpy_func"):
            does = getattr(call, "__init__" if isinstance(call, type) else "__func__", call)
            does = getattr(does, "__wrapped__", does)  # where a function keeps what it found out the last time
            code = getattr(does, "__code__", None)
            if first is self or getattr(call, "__self__", None) is self:  # new() or from_edit_mesh(), which note what they give by themselves
                self.settle()
                self.last = None
                return None
            if code and self.own(code.co_filename) or (getattr(call, "__module__", None) or "").partition(".")[0] in APART:
                if known is not None:
                    self.quiet.add(known)
                return None  # since it makes calls of its own, or none that matter
            blender, target = False, getattr(call, "__self__", first)
        name = called(call)
        self.settle()
        for shape in list(self.shapes.values()):
            if shape.inside and self.alive(shape):
                self.written(shape)
                self.hold(name, shape)
        if isinstance(first, bmesh.types.BMesh):  # which somebody else's code is about to work on
            self.ready(first, mixes=True)
        self.last, self.touched = self.here(sys._getframe(1)), [] if blender else list(self.shapes.values())
        if name == "from_pydata" and isinstance(target, bpy.types.Mesh):
            self.changed = target,
        elif kind == "BPyOpFunction":
            self.changed = None if len(bpy.data.meshes) <= FEW else self.chosen()
        elif blender:
            self.changed = None if "MeshPolygons" in repr(call) or name == "clear_geometry" else ()
        else:
            self.changed = None
        self.copied = name in COPIES
        self.modified = sys._getframe(1) if name == "modifier_add" or name == "new" and "ObjectModifiers" in repr(call) else None
        if name == "write":  # some of it into a file, which Blender tells nobody
            self.bare()
        return None

    def shaping(self, owner, name, first):
        """Before a call that works on a shape. Only what makes, mixes or reads faces counts, so a program that asks each face something takes no longer."""
        kind = type(owner).__name__
        op = kind == "BMeshOpFunc" or getattr(owner, "__name__", "") == "bmesh.utils"
        if kind == "BMLayerCollection" and name == "verify" and owner.keys() == [self.name]:
            self.spoiled = self.here(sys._getframe(2))
        new = kind == "BMFaceSeq" and name == "new" or kind == "BMFace" and name == "copy"
        reads = kind == "BMesh" and name in READS or name == "update_edit_mesh"
        if not (new or reads or op and name not in STILL or not op and name in MIXES):
            return
        self.settle()
        place = self.here(sys._getframe(2))
        if self.cloned:  # a shape that nothing else tells of
            for one in self.cloned.f_locals.values():
                if type(one) is bmesh.types.BMesh and id(one) not in self.shapes:
                    self.ready(one, place=place)
        self.cloned = sys._getframe(2) if kind == "BMesh" and name == "copy" else None
        edited = next((one for one in (owner, first) if isinstance(one, bmesh.types.BMesh)), None)
        some = [edited] if edited is not None else [shape.edited for shape in self.shapes.values()]  # a list of faces doesn't say whose it is
        self.touched = [shape for shape in (self.ready(one, mixes=not (new or reads or op and name in BEHIND), reads=reads, brings=name in ("from_mesh", "from_object"), place=place) for one in some) if shape]
        self.last, self.changed, self.filled = place, (), name == "to_mesh"
        for shape in self.touched if op else ():
            self.hold(name, shape)
        if reads and any(shape.many and not self.layer(shape) for shape in self.touched):
            self.last = ()  # since nobody can tell where its faces are from, and not from here

    def ready(self, edited, mixes=False, reads=False, brings=False, place=None):
        """Before the faces of a shape change or are read."""
        shape = self.shapes.get(id(edited))
        if shape and not self.alive(shape) or not edited.is_valid:
            return None
        if not shape:  # a copy, which only the program knew of until now
            shape = self.shapes[id(edited)] = Shape(edited)
            shape.runs = [[(), None]]
        if mixes or reads or shape.runs and shape.runs[-1][0] != place and not (shape.tidy and shape.runs[-1][1]):
            self.written(shape)
        if mixes:
            shape.mixed, shape.tidy = True, shape.tidy and brings and not shape.many
        if not shape.many and not brings and not reads and not self.layer(shape):  # a mesh brings its own numbers along
            edited.faces.layers.int.new(self.name)
        return shape

    @staticmethod
    def chosen():
        """The meshes that an operator works on."""
        some = (*bpy.context.selected_objects, *bpy.context.objects_in_mode, bpy.context.view_layer.objects.active)
        return {ob.data for ob in some if ob and ob.type == "MESH"}

    def hold(self, name, shape):
        """Before something that gives new faces the numbers of those beside them."""
        if any(part in name for part in ADDING) and self.looked < LOOKED:
            self.looked += len(shape.edited.faces)
            self.held.append((shape, set(shape.edited.faces)))

    def alive(self, shape):
        """Whether a shape is still there. Blender does away with one that's freed or left, whoever holds it."""
        if not shape.edited.is_valid:
            self.shapes.pop(id(shape.edited), None)
        return shape.edited.is_valid

    def layer(self, shape):
        return shape.edited.faces.layers.int.get(self.name)

    def grown(self, shape):
        """Notes where the new faces of a shape are from. They're written down only once something may mix them up, or a program that adds them one by one would take for ever."""
        many, was = len(shape.edited.faces), shape.many
        shape.many = many
        if shape.mixed:
            shape.runs, shape.mixed = [[self.last, None]], False
        elif many > was:
            if not shape.runs or shape.runs[-1][0] != self.last:
                shape.runs.append([self.last, many - was])
            elif shape.runs[-1][1] is not None:
                shape.runs[-1][1] += many - was

    def written(self, shape):
        runs, layer = shape.runs, self.layer(shape)
        shape.runs = []
        if layer is None or not runs:
            return
        if all(many for _, many in runs):
            behind = shape.edited.faces[-sum(many for _, many in runs):]
            if shape.tidy or not any(face[layer] for face in behind):
                faces = iter(behind)
                for place, many in runs:
                    number = self.number(place)
                    for face in islice(faces, many):
                        face[layer] = number
                return
        number = self.number(runs[-1][0])
        for face in shape.edited.faces:
            if not face[layer]:
                face[layer] = number

    def here(self, frame):
        way = []
        while frame:
            if self.own(frame.f_code.co_filename):
                way.append((frame.f_code.co_filename, frame.f_lineno, frame.f_code.co_name))
            frame = frame.f_back
        return tuple(reversed(way))

    def number(self, place):
        if place not in self.numbers:
            self.numbers[place] = len(self.places)
            self.places.append(place)
        return self.numbers[place]

    def settle(self):
        """Whatever is there now and wasn't before the last call came from that one."""
        if self.off:
            self.back()
        if self.last is None:
            return
        for shape, old in self.held:
            if self.alive(shape) and (layer := self.layer(shape)):
                number = self.number(self.last)
                for face in shape.edited.faces:
                    if face not in old:
                        face[layer] = number
        for shape in self.touched:
            if not self.alive(shape):
                continue
            self.grown(shape)
            if sys.getrefcount(shape.edited) < 3:  # only this one still knows it, and Blender frees it once nobody does
                del self.shapes[id(shape.edited)]
        self.touched, self.held = [], []
        if len(bpy.data.objects) != len(self.obs):
            before, self.obs = self.obs, uids(bpy.data.objects)
            for at in added(self.obs, before):
                self.objects[int(self.obs[at])] = number = self.number(self.last)
                if self.copied:
                    self.copies[int(self.obs[at])] = number
        if self.modified:
            self.noted()
        some = bpy.data.meshes if self.changed is None else {*self.changed, *self.chosen()} if self.changed or self.editing else set()
        if len(bpy.data.meshes) != len(self.meshes):
            before, self.meshes = self.meshes, uids(bpy.data.meshes)
            if self.changed is not None:
                some = {*some, *(bpy.data.meshes[at] for at in added(self.meshes, before))}
        if self.filled:  # a mesh that had nothing in it, mostly
            some = [*some, *(mesh for mesh in self.empty.values() if alive(mesh) and len(mesh.polygons))] or bpy.data.meshes
        self.editing = False
        for mesh in some:
            with suppress(ReferenceError):  # one that the call did away with
                self.seen(mesh)
        self.filled = self.copied = False

    def noted(self):
        """Finds the modifiers that the last call gave to something."""
        known, number = len(self.modifiers), self.number(self.last)
        near = [one for one in self.modified.f_locals.values() if isinstance(one, bpy.types.Object)]  # mostly it's one of these, and to go through a thousand others takes long
        for some in near, bpy.data.objects:
            for ob in some:
                with suppress(ReferenceError):  # one that's been deleted
                    for one in ob.modifiers:
                        self.modifiers.setdefault((ob.session_uid, one.persistent_uid), number)
            if len(self.modifiers) > known:
                break
        self.modified = None

    def seen(self, mesh):
        """Writes down where those faces of a mesh are from that don't say so yet."""
        uid, many = mesh.session_uid, len(mesh.polygons)
        if mesh.is_editmode:
            self.editing = True
            shape = self.entered(mesh)
            shape.runs = [[self.last, None]]
            self.written(shape)
        elif uid not in self.sizes or self.sizes[uid] != many or self.changed:
            new = uid not in self.sizes
            self.sizes[uid] = many
            if not many:
                self.empty[uid] = mesh
                return
            self.empty.pop(uid, None)
            layer = mesh.attributes.get(self.name) or mesh.attributes.new(self.name, "INT", "FACE")
            come = np.empty(many, np.int32)
            layer.data.foreach_get("value", come)
            if new and self.copied:
                layer.data.foreach_set("value", self.copy(come, self.number(self.last)))
            elif not come.all():
                come[come == 0] = self.number(self.last)
                layer.data.foreach_set("value", come)

    def copy(self, numbers, number):
        """The numbers of faces that a place made a copy of. They say that place first and then where the others were made."""
        place, (kinds, which) = self.places[number], np.unique(numbers, return_inverse=True)
        ways = [self.places[kind] for kind in kinds]
        return np.array([self.number(way if way[:len(place)] == place else place + way) for way in ways], np.int32)[which]

    def entered(self, mesh):
        """The shape of a mesh in edit mode. It gets its place for the numbers before the program is given it for the first time."""
        edited = FROM_EDIT_MESH(mesh)
        shape = self.shapes.get(id(edited))
        if not shape or not self.alive(shape):
            shape = self.shapes[id(edited)] = Shape(edited, inside=True)
            if not self.layer(shape):
                edited.faces.layers.int.new(self.name)
        return shape

    def new(self, *args, **options):
        """In the place of bmesh.new, since nothing else says which shapes there are."""
        edited = NEW(*args, **options)
        shape = self.shapes[id(edited)] = Shape(edited, tidy=True)
        self.touched.append(shape)  # where a library asks for it, that's done by the last call
        return edited

    def from_edit_mesh(self, mesh):
        """The same for bmesh.from_edit_mesh."""
        return self.entered(mesh).edited

    def bare(self, *_):
        """Takes the numbers off while a file is written."""
        for mesh in bpy.data.meshes:
            if not mesh.is_editmode and (layer := mesh.attributes.get(self.name)):
                values = np.empty(len(layer.data), np.int32)
                layer.data.foreach_get("value", values)
                mesh.attributes.remove(layer)
                self.off.append((mesh, values))

    def back(self, *_):
        for mesh, values in self.off:
            mesh.attributes.new(self.name, "INT", "FACE").data.foreach_set("value", values)
        self.off = []


NEW, FROM_EDIT_MESH = bmesh.new, bmesh.from_edit_mesh
heard = None  # of the program that ran last


@contextmanager
def listening(path):
    """Listens to the program that runs in here. Only its own files count, which lie beside it or deeper."""
    global heard
    watch = getattr(sys, "monitoring", None)
    if watch is None:
        raise Problem("which line made what can only be told in a Blender whose Python is 3.12 or newer, such as Blender 5.3")
    heard = mine = Heard(path)
    tool = next((i for i in range(6) if watch.get_tool(i) is None), None)
    if tool is None:
        raise Problem("other tools already listen to all that Python does here")
    before, after = bpy.app.handlers.persistent(lambda *_: mine.bare()), bpy.app.handlers.persistent(lambda *_: mine.back())
    bpy.app.handlers.save_pre.append(before)
    bpy.app.handlers.save_post.insert(0, after)
    bmesh.new, bmesh.from_edit_mesh = mine.new, mine.from_edit_mesh
    watch.use_tool_id(tool, "made by")
    watch.restart_events()
    watch.register_callback(tool, watch.events.CALL, mine.called)
    watch.set_events(tool, watch.events.CALL)
    try:
        try:
            yield mine
        except SystemExit as error:
            if error.code not in (None, 0):
                raise
            mine.settle()  # it has ended where it wanted to
            raise
        mine.settle()
        if mine.spoiled:
            file, line, _ = mine.spoiled[-1]
            raise Problem(f"{Path(file).name}, line {line}: faces.layers.int.verify() takes whichever layer comes first, which is the one that notes the lines here. Name yours with .new() or .get() and ask again")
    finally:
        watch.set_events(tool, 0)
        watch.register_callback(tool, watch.events.CALL, None)
        watch.free_tool_id(tool)
        bmesh.new, bmesh.from_edit_mesh = NEW, FROM_EDIT_MESH
        for group, one in (bpy.app.handlers.save_pre, before), (bpy.app.handlers.save_post, after):
            if one in group:
                group.remove(one)
