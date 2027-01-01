"""A model built by a named program, through the same commands as a saved one."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_tools_originals import png

KIT = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"
BUILD = """import bpy
from scene import HEIGHT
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
        for file, height in ((self.first, 2), (self.last, 4)):
            path = self.home / file
            path.parent.mkdir()
            path.write_text(BUILD, encoding="utf-8")
            path.with_name("scene.py").write_text(f"HEIGHT = {height}\n", encoding="utf-8")
            path.with_name("name.txt").write_text("Bowl", encoding="utf-8")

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
            return {path: path.read_bytes() for path in self.home.glob("*/*") if path.parent.name in ("before", "after")}

        before = inputs()
        (self.home / "save.py").write_text(BUILD.replace("from scene import HEIGHT", "HEIGHT = 2").replace('Path("name.txt").read_text(encoding="utf-8")', '"Bowl"') +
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
        png(self.home / "before/wood.png")
        with (self.home / self.first).open("a", encoding="utf-8") as file:
            file.write("""material = bpy.data.materials.new("Paint")
material.use_nodes = True
material.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images.load("wood.png")
cup.data.materials.append(material)
raise SystemExit(0)
""")
        self.call(*SHOW, "--new", "look", "my_look.py")
        self.assertIn("Cup.py: opens", self.call(*SHOW, "--check", "--with", "my_look.py", self.first))

    def test_kept_pictures_follow_a_change_to_an_import(self):
        args = *SHOW, self.first, "--parts", "cover", "--wide", "320", "--quality", "draft", "--keep"
        self.call(*args)
        page = self.home / "Cup.png"
        before = page.read_bytes()
        pictures = self.home / "Cup.show/pictures"
        original = {one.read_bytes() for one in pictures.glob("*.png")}
        (self.home / "before/scene.py").write_text("HEIGHT = 6\n", encoding="utf-8")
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
