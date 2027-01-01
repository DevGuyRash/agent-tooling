"""A model built by a named program, through the same commands as a saved one."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_tools_facts import png

KIT = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"
BUILD = """import bpy
from rigs.reading import HEIGHT
from pathlib import Path

assert __name__ == "__main__" and Path(__file__).is_absolute()
assert not bpy.context.scene.objects
bpy.ops.mesh.primitive_cube_add(size=2)
cup = bpy.context.object
cup.name = Path("name.txt").read_text(encoding="utf-8")
cup.scale.z = HEIGHT / 2
cup.keyframe_insert("location", frame=1)
cup.location.z = 1
cup.keyframe_insert("location", frame=25)
bpy.context.scene.frame_end = 25
bpy.context.scene.frame_set(1)
"""
SHOW = "show.py", "--jobs", "1"


class Scripts(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.home = Path(room.name)
        self.first, self.last = "before/Cup.py", "after/Cup.py"
        (self.home / "name.txt").write_text("Bowl", encoding="utf-8")
        for file, height in ((self.first, 2), (self.last, 4)):
            path = self.home / file
            path.parent.mkdir()
            path.write_text(BUILD, encoding="utf-8")
            helpers = path.parent / "rigs"
            helpers.mkdir()
            (helpers / "__init__.py").touch()
            (helpers / "reading.py").write_text(f"HEIGHT = {height}\n", encoding="utf-8")

    def call(self, command, *args, ok=True):
        done = subprocess.run([sys.executable, KIT / command, *args], cwd=self.home, capture_output=True, text=True, timeout=600)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout if ok else done.stdout + done.stderr

    def test_help_names_the_program(self):
        for name in ("look.py", "show.py", "facts", "move.py", "film.py", "game.py", "worlds"):
            with self.subTest(name):
                self.assertRegex(" ".join(self.call(name, "--help").split()), r"\.py (model runs|builds).*trust")

    def test_two_builds_and_a_saved_scene(self):
        def inputs():
            return {path: path.read_bytes() if path.is_file() else None for path in self.home.rglob("*") if "before" in path.parts or "after" in path.parts}

        before = inputs()
        (self.home / "save.py").write_text(BUILD.replace("from rigs.reading import HEIGHT", "HEIGHT = 2").replace('Path("name.txt").read_text(encoding="utf-8")', '"Bowl"') +
                                            'bpy.ops.wm.save_as_mainfile(filepath=str(Path.cwd() / "Saved.blend"))\n', encoding="utf-8")
        self.call("run.py", "save.py")
        told = self.call("facts", self.first, "Saved.blend", self.last, "--against", self.first, "--pick", "size", "clips", "four_sided", "height_against_it", "can_be_changed", "rendered_with", "--json")
        first, saved, last = json.loads(told)["models"]
        self.assertEqual(Path(first["file"]).name, "Cup.py")
        self.assertEqual(first["known"], saved["known"])
        self.assertEqual(first["known"]["four_sided"]["value"], 1)
        self.assertTrue(first["known"]["can_be_changed"]["value"])
        self.assertEqual(last["known"]["height_against_it"]["value"], 2)
        part = json.loads(self.call("look.py", self.last, "--part", "Bowl", "--seams", "--clip", "Timeline", "--time", ".5"))
        self.assertEqual((part["part"], part["clip"], part["seconds"]), ("Bowl", "Timeline", .5))
        self.assertEqual(Path(part["model"]).name, "Cup.py")
        checked = self.call(*SHOW, "--check", self.first, "Saved.blend", self.last)
        for name, height in (("Cup.py", 2), ("Saved.blend", 2), ("Cup.py", 4)):
            self.assertIn(f"{name}: opens. 12 triangles, {height} m tall, movements: Timeline", checked)
        self.assertEqual(inputs(), before)

    def test_texture_and_extension(self):
        (self.home / "wood.png").write_bytes(png(8, 8, (0, 255, 0)))
        with (self.home / self.first).open("a", encoding="utf-8") as file:
            file.write("""material = bpy.data.materials.new("Paint")
material.use_nodes = True
material.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images.load("wood.png")
cup.data.materials.append(material)
raise SystemExit(0)
""")
        self.call(*SHOW, "--new", "look", "my_look.py")
        self.assertIn("Cup.py: opens", self.call(*SHOW, "--check", "--with", "my_look.py", self.first))

    def test_drawn_scene_survives_reopening(self):
        (self.home / "green.png").write_bytes(png(8, 8, (0, 255, 0)))
        (self.home / "shape.obj").write_text("v -1 0 -1\nv 1 0 -1\nv 0 0 1\nv 0 1 0\nf 1 2 3\nf 1 4 2\nf 2 4 3\nf 3 4 1\n", encoding="utf-8")
        (self.home / "library.py").write_text("""import bpy, os
bpy.ops.mesh.primitive_uv_sphere_add(location=(3, 0, 0))
bpy.context.object.name = "Ball"
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("library.blend"))
""", encoding="utf-8")
        self.call("run.py", "library.py")
        build = """import bpy, os
with bpy.data.libraries.load("library.blend", link=True) as (_, parts):
    parts.objects = ["Ball"]
bpy.context.scene.collection.objects.link(parts.objects[0])
red = bpy.data.images.new("Red", 8, 8)
red.pixels = [1, 0, 0, 1] * 64
for x, image in [(-3, red), (0, bpy.data.images.load("green.png"))]:
    bpy.ops.mesh.primitive_cube_add(location=(x, 0, 0))
    material = bpy.data.materials.new("Paint")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    material.node_tree.links.new(texture.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    bpy.context.object.data.materials.append(material)
if hasattr(bpy.types, "GeometryNodeImportOBJ"):
    bpy.ops.mesh.primitive_plane_add(location=(6, 0, 0))
    tree = bpy.data.node_groups.new("Shape", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    source = tree.nodes.new("GeometryNodeImportOBJ")
    source.inputs["Path"].default_value = os.path.abspath("shape.obj")
    realize = tree.nodes.new("GeometryNodeRealizeInstances")
    tree.links.new(source.outputs[0], realize.inputs[0])
    tree.links.new(realize.outputs[0], tree.nodes.new("NodeGroupOutput").inputs[0])
    bpy.context.object.modifiers.new("Shape", "NODES").node_group = tree
"""
        (self.home / "Study.py").write_text(build, encoding="utf-8")
        reference = build.replace('"library.blend"', 'os.path.abspath("library.blend")').replace('"green.png"', 'os.path.abspath("green.png")')
        (self.home / "save.py").write_text(reference + 'red.pack()\nbpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("Study.blend"))\n', encoding="utf-8")
        self.call("run.py", "save.py")
        for kind in ("blend", "py"):
            self.call(*SHOW, "Study." + kind, "--parts", "cover", "--view", "front", "--quality", "draft", "--wide", "640", "-o", kind + ".png")
        (self.home / "compare.py").write_text("""import numpy as np
from paper.paint import load
saved, built = [load(name)[..., :3] for name in ("blend.png", "py.png")]
for first, second in [(0, 1), (1, 0)]:
    assert (saved[..., first] - np.maximum(saved[..., second], saved[..., 2]) > .4).mean() > .01
assert saved.shape == built.shape
for strip in np.array_split(np.abs(saved - built), 4, axis=1):
    assert strip.mean() < .01, strip.mean()
""", encoding="utf-8")
        self.call("run.py", "compare.py")

    def test_one_build_for_both_readings_and_the_scene_size(self):
        with (self.home / self.first).open("a", encoding="utf-8") as file:
            file.write("""with Path("builds.txt").open("a", encoding="utf-8") as log:
    log.write(bpy.app.version_string + "\\n")
""")
        self.call(*SHOW, "--check", self.first, self.first)
        version, = (self.home / "builds.txt").read_text(encoding="utf-8").splitlines()
        facts = json.loads(self.call("facts", self.first, "--pick", "file", "made_with", "--json"))["models"][0]["known"]
        self.assertEqual(facts["made_with"]["value"], "Blender " + version)
        self.assertGreater(facts["file"]["value"] * 1e6, (self.home / self.first).stat().st_size)
        self.assertIn("scene", facts["file"]["note"])

    def test_a_python_driver_cannot_disappear_silently(self):
        (self.home / "Driven.py").write_text("""import bpy
bpy.app.driver_namespace["tall"] = lambda frame: 3
bpy.ops.mesh.primitive_cube_add()
driver = bpy.context.object.driver_add("scale", 2).driver
driver.expression = "tall(frame)"
""", encoding="utf-8")
        self.assertIn("tall(frame)", self.call(*SHOW, "Driven.py", "--parts", "cover", "--quality", "draft", "--wide", "320", ok=False))
        self.assertFalse((self.home / "Driven.png").exists())
        self.assertIn("tall(frame)", self.call(*SHOW, "--check", "Driven.py", ok=False))
        (self.home / "Driven.py").write_text("""import bpy
bpy.ops.mesh.primitive_cube_add()
driver = bpy.context.object.driver_add("scale", 2).driver
driver.expression = "frame % 24 + 1"
""", encoding="utf-8")
        self.assertIn("4 m tall", self.call(*SHOW, "--check", "Driven.py"))

    def test_kept_pictures_follow_a_change_to_an_import(self):
        args = *SHOW, self.first, "--parts", "cover", "--wide", "320", "--quality", "draft", "--keep"
        self.call(*args)
        page = self.home / "Cup.png"
        before = page.read_bytes()
        pictures = self.home / "Cup.show/pictures"
        original = {one.read_bytes() for one in pictures.glob("*.png")}
        (self.home / "before/rigs/reading.py").write_text("HEIGHT = 6\n", encoding="utf-8")
        self.assertIn("6.00 m", self.call(*args))
        self.assertNotEqual(before, page.read_bytes())
        self.assertTrue({one.read_bytes() for one in pictures.glob("*.png")} - original)
        self.assertIn("program", self.call(*SHOW, "Cup.show", ok=False))

    def test_a_program_must_be_named(self):
        ran = self.home / "ran"
        (self.home / "before/other.py").write_text(f"from pathlib import Path\nPath({str(ran)!r}).touch()\n", encoding="utf-8")
        (self.home / "before/flat.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
        told = self.call(*SHOW, "--check", "before")
        self.assertIn("flat.obj: opens", told)
        self.assertNotIn("Cup.py", told)
        (self.home / "page.json").write_text(json.dumps(dict(models=[dict(file="before/flat.obj", earlier=dict(blocking="before/other.py"))])), encoding="utf-8")
        self.assertIn("program", self.call(*SHOW, "page.json", ok=False))
        self.assertFalse(ran.exists())

    def test_errors_survive_comparisons_and_checks(self):
        (self.home / "bad.py").write_text('import bpy\nraise ValueError("missing handle")\n', encoding="utf-8")
        for command in (("look.py", "bad.py", "--facts"), ("facts", "bad.py", "--pick", "size"), ("facts", self.first, "--against", "bad.py", "--pick", "height_against_it"),
                        (*SHOW, "--check", "bad.py"), (*SHOW, "Before=" + self.first, "After=bad.py", "--explain"), ("move.py", "bad.py")):
            with self.subTest(command):
                self.assertIn("bad.py, line 2: ValueError: missing handle", self.call(*command, ok=False))
