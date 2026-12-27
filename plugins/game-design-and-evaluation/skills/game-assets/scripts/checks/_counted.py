"""Works numbers out for a toy that has a bit of everything, for the same toy again, twice as large and turned round elsewhere, and for three things that have next to nothing. Runs inside Blender."""
from pathlib import Path
import tempfile

import bpy

import facts
from facts.model import Model

from .toy import toy


def made(_, path):
    """Puts the toy there."""
    toy(Path(path))


def another(path, size=1.0, at=(0, 0, 0), turn=0.0):
    """The open file with all that's in it hung on something that's larger, elsewhere or turned."""
    whole = bpy.data.objects.new("Whole", None)
    bpy.context.scene.collection.objects.link(whole)
    for ob in [ob for ob in bpy.context.scene.objects if ob.parent is None and ob != whole]:
        ob.parent = whole
    whole.scale, whole.location, whole.rotation_euler.z = (size,) * 3, at, turn
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def counted(_, names):
    """These numbers for each of those, as {a number: {a model: [its value, its state, what it says with it]}}."""
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder)
        toy(home / "Toy.blend")
        another(home / "Large.blend", size=2.0)
        toy(home / "Toy.blend")
        another(home / "Elsewhere.blend", at=(3, -2, 0), turn=3.141592653589793)
        (home / "Toy_collision.glb").unlink()  # or only one of them would have something beside it
        for name, make in ("Ball", lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, calc_uvs=False)), ("Rug", lambda: bpy.ops.mesh.primitive_plane_add(size=2)), ("Nothing", lambda: None):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            make()
            bpy.ops.wm.save_as_mainfile(filepath=str(home / f"{name}.blend"))
        found = {}
        for says, file in ("toy", "Toy"), ("again", "Toy"), ("large", "Large"), ("elsewhere", "Elsewhere"), ("ball", "Ball"), ("rug", "Rug"), ("nothing", "Nothing"):
            model = Model(str(home / f"{file}.blend"))
            facts.known(model, ["size"])  # which opens it
            before = stands()
            for name in names:
                one = facts.known(model, [name])[name]
                now = stands()
                found.setdefault(name, {})[says] = [one.value, one.state, one.note, [*(f"{gone} is gone" for gone in before if gone not in now), *(f"{new} is new" for new in now if new not in before),
                                                                                    *(f"{ob} is otherwise" for ob in now if ob in before and now[ob] != before[ob])]]
                if now != before:  # or what comes after would be blamed for it
                    model.forget()
                    facts.known(model, ["size"])
    return found


def stands():
    """Everything in the scene, and how it is, for telling whether it's still so afterwards."""
    bpy.context.view_layer.update()
    return {ob.name: (ob.hide_render, ob.parent and ob.parent.name, [round(value, 5) for row in ob.matrix_world for value in row], len(getattr(ob.data, "vertices", ())), len(getattr(ob.data, "polygons", ())),
                      [slot.material and slot.material.name for slot in ob.material_slots], [mod.name for mod in ob.modifiers]) for ob in bpy.context.scene.objects}
