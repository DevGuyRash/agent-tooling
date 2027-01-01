"""A model built by a named program, through the same commands as a saved one."""
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from test_tools_facts import png

KIT = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"
BOX = """import bpy
bpy.ops.mesh.primitive_cube_add(size={})
"""
SHELF = """import sys
from pathlib import Path
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from dimensions import WIDE

bpy.ops.mesh.primitive_cube_add(size=1)
shelf = bpy.context.object
shelf.scale = WIDE, float(Path("deep.txt").read_text()), float(Path(__file__).with_suffix(".txt").read_text())
paint = bpy.data.materials.new("oak")
paint.use_nodes = True
grain = paint.node_tree.nodes.new("ShaderNodeTexImage")
grain.image = bpy.data.images.load(str(Path(__file__).with_name("oak.png")))
paint.node_tree.links.new(grain.outputs["Color"], paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
shelf.data.materials.append(paint)
"""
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

    def git(self, *words):
        done = subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *words], cwd=self.home, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_a_program_as_it_was_at_a_commit(self):
        """With what it takes in and what it reads as they were then, and nothing in the repository touched."""
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "low")
        (self.home / "before" / "rigs" / "reading.py").write_text("HEIGHT = 6\n", encoding="utf-8")
        (self.home / "name.txt").write_text("Vase", encoding="utf-8")
        self.git("tag", "low/first")
        self.git("commit", "-qam", "high")
        (self.home / "before" / "rigs" / "reading.py").write_text("HEIGHT = 8\n", encoding="utf-8")
        as_it_was = self.git("status", "--porcelain")
        states = f"{self.first}@low/first", f"{self.first}@HEAD", self.first
        told = json.loads(self.call("facts", *states, "--pick", "size", "--json"))["models"]
        self.assertEqual([max(one["known"]["size"]["value"]) for one in told], [2, 6, 8])
        said = self.call("facts", *states, "--pick", "size")
        self.assertIn("Cup.py@low/first", said)
        self.assertNotIn(tempfile.gettempdir() + "/gde-then", said)
        for state, name in zip(states, ("Bowl", "Vase", "Vase")):
            self.assertIn(name, self.call("look.py", state, "--seams"))
        cut = self.call("cuts.py", f"Old={states[0]}", f"New={states[1]}", "--stats", "spans", "--plane", "x")
        self.assertRegex(cut, r"Old: spans 2000, 2000 mm(.|\n)*New: spans 2000, 6000 mm")
        self.assertEqual(self.git("status", "--porcelain"), as_it_was)
        self.call("cuts.py", self.first, states[1])
        self.assertTrue((self.home / "before" / "Cup@HEAD.cuts.png").is_file())  # where somebody finds it, and not where the program was laid out
        for wrong, why in (f"{self.first}@nowhere", "no commit called nowhere"), ("before/Mug.py@HEAD", "before/Mug.py isn't a file in that commit"), (f"{self.first}@--all", "no commit called --all"):
            self.assertIn(why, self.call("facts", wrong, ok=False))

    def commit(self, name, **files):
        """Everything as it is now, and these files, under a name."""
        for file, text in files.items():
            self.put(file, text)
        self.git("add", "-A")
        self.git("commit", "-qm", name)

    def put(self, file, text):
        path = self.home / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text) if isinstance(text, bytes) else path.write_text(text, encoding="utf-8")

    def sizes(self, *files):
        return [[round(side, 3) for side in one["known"]["size"]["value"]] for one in json.loads(self.call("facts", *files, "--pick", "size", "--json"))["models"]]

    def test_moments_keep_apart_what_they_share(self):
        """The folder of helpers that several programs take in, what one reads beside itself and where it was started, and the pictures in what's saved of it."""
        self.git("init", "-q")
        self.commit("first", **{"models/shelf.py": SHELF, "models/shelf.txt": "4", "models/oak.png": png(8, 8, (160, 110, 60)), "lib/dimensions.py": "WIDE = 2\n", "deep.txt": "3"})
        self.commit("second", **{"models/shelf.txt": "7", "lib/dimensions.py": "WIDE = 5\n", "deep.txt": "6"})
        for file, text in {"models/shelf.txt": "10", "lib/dimensions.py": "WIDE = 8\n", "deep.txt": "9"}.items():
            self.put(file, text)
        first, second, now = "models/shelf.py@HEAD~1", "models/shelf.py@HEAD", "models/shelf.py"
        self.assertEqual(self.sizes(first, second, now, first), [[2, 3, 4], [5, 6, 7], [8, 9, 10], [2, 3, 4]])
        cut = self.call("cuts.py", first, second, now, "--stats", "spans", "--plane", "z=0")
        self.assertRegex(cut, r"2000, 3000 mm(.|\n)*5000, 6000 mm(.|\n)*8000, 9000 mm")
        self.put("moves.json", json.dumps({"joints": {"Shelf": {"at": [0, 0, 0], "parts": ["Cube"]}}, "clips": {"Turn": {"turn": {"Shelf": [[0, 0, 0, 0], [1, 0, 0, 5]]}}}}))
        self.call("move.py", first, "moves.json")
        saved = self.home / "models" / "shelf@HEAD~1-motion.blend"
        told = json.loads(self.call("facts", str(saved), "--pick", "size", "missing_files", "--json"))["models"][0]["known"]
        self.assertEqual(([round(side, 3) for side in told["size"]["value"]], told["missing_files"]["value"]), ([2, 3, 4], 0))
        self.git("tag", "release/1", "HEAD~1")
        self.git("tag", "release-1")
        for name in ("release/1", "release-1"):  # which are two names for files as well
            self.call("move.py", f"models/shelf.py@{name}", "moves.json")
        self.assertEqual(self.sizes("models/shelf@release%2F1-motion.blend", "models/shelf@release-1-motion.blend"), [[2, 3, 4], [5, 6, 7]])
        page = *SHOW, first, "--parts", "numbers", "--numbers", "size", "--wide", "800", "--quality", "draft", "--keep", "--earlier", f"blocking={second}"
        self.call(*page)
        made = sorted(path.name for path in self.home.glob("shelf*"))
        self.call(*page)
        self.assertEqual((made, sorted(path.name for path in self.home.glob("shelf*"))), (["shelf@HEAD~1.png", "shelf@HEAD~1.show"],) * 2)  # the same page again, and no second one
        self.call("game.py", first)
        self.assertEqual(self.sizes("models/game/shelf@HEAD~1.glb"), [[2, 3, 4]])

    def test_only_a_model_is_taken_back(self):
        """A file whose name has an @ in it, a name for a model, a note and a folder that's something else by now."""
        self.git("init", "-q")
        self.commit("first", **{"chair.py": BOX.format(2), "chair@HEAD.py": BOX.format(7), "table.py": BOX.format(2),
                                "kit=green/chair.py": BOX.format(4), "folder.py/inside.txt": "", "art/chair.py": BOX.format(3)})
        for name in ("rev@old", "stable.py", "before/v1", "before-v1"):
            self.git("tag", name)
        self.put("table.py@stable.py", BOX.format(7))
        self.put("art.from", "Ada")
        self.assertEqual([size[0] for size in self.sizes("chair.py@HEAD", "chair@HEAD.py@HEAD", "chair@HEAD.py", "chair.py@rev@old", "chair.py@HEAD@{0}", "kit=green/chair.py@HEAD", "art/chair.py",
                                                         "table.py@stable.py")], [2, 7, 7, 2, 2, 4, 3, 7])
        cut = self.call("cuts.py", "Live=table.py@stable.py", "Green=kit=green/chair.py@HEAD", "--stats", "spans", "--plane", "x")
        self.assertRegex(cut, r"Live: spans 7000, 7000 mm(.|\n)*Green: spans 4000, 4000 mm")
        said = self.call("facts", "chair.py@before/v1", "chair.py@before-v1", "--pick", "size")
        self.assertIn("chair.py@before/v1", said)
        self.assertIn("chair.py@before-v1", said)
        self.assertEqual(json.loads(self.call("look.py", "chair.py@HEAD", "--part", "Cube", "--seams"))["model"], str(Path(os.path.realpath(self.home), "chair.py")) + "@HEAD")
        self.call("facts", "chair.py", "--log", "sculpting", "note=chair.py@HEAD")
        self.assertIn("over and done with", self.call("facts", "chair.py@HEAD", "--log", "sculpting", ok=False))
        self.assertIn("folder.py isn't a file in that commit", self.call("facts", "folder.py@HEAD", ok=False))
        self.git("tag", "two=chair.py")
        self.put("art/chair@v1.py", BOX.format(9))  # which is a name that one of then would get too
        self.git("tag", "v1")
        self.put("moves.json", json.dumps({"joints": {"Root": {"at": [0, 0, 0], "parts": ["Cube"]}}, "clips": {"Turn": {"turn": {"Root": [[0, 0, 0, 0], [1, 0, 0, 5]]}}}}))
        for name in ("art/chair@v1.py", "art/chair.py@v1"):
            self.call("move.py", name, "moves.json")
        self.assertEqual([size[0] for size in self.sizes("art/chair@v1-motion.blend", "art/chair@@v1-motion.blend")], [9, 3])
        self.git("tag", "promo.png")  # which ends like a picture, and look.py takes those as well
        self.assertIn("game.py art/chair.py@promo.png --paint", self.call("look.py", "art/chair.py@promo.png", "--facts", ok=False))  # and what it says to type next can be typed
        self.assertRegex(self.call("cuts.py", "art/chair.py@two=chair.py", "--stats", "spans", "--plane", "x"), "spans 3000, 3000 mm")

    def test_a_moment_is_found_wherever_a_model_may_stand(self):
        """After an option that takes files of its own too, and with the reason said once where there's no such moment."""
        self.git("init", "-q")
        nested = "import sys\nfrom pathlib import Path\nsys.path.append(str(Path(__file__).parents[1]))\nfrom deep.er.still.size import W\nimport bpy\nbpy.ops.mesh.primitive_cube_add(size=W)\n"
        self.commit("first", **{"models/box.py": nested, "deep/er/still/size.py": "W = 2\n"})  # folders without an __init__.py, each of which asks the one around it where it lies
        self.put("deep/er/still/size.py", "W = 7\n")
        self.call("show.py", "--new", "number", "sides.py")
        for files in (("models/box.py@HEAD", "models/box.py"), ("models/box.py", "models/box.py@HEAD")) * 2:
            found = self.call("facts", "--with", "sides.py", *files, "--pick", "size")
            self.assertEqual(sorted(re.findall(r"(\d)\.00 m", found)[:2]), ["2", "7"], found)
        for words in (("facts", "--with", "sides.py", "models/box.py@gone"), ("show.py", "--with", "sides.py", "models/box.py@gone"), ("show.py", "--parts", "numbers", "models/box.py@gone"),
                      ("show.py", "models/box.py", "--earlier", "blocking=models/box.py@gone")):
            done = subprocess.run([sys.executable, KIT / words[0], *words[1:]], cwd=self.home, capture_output=True, text=True, timeout=600)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("no commit called gone", done.stderr)
            self.assertNotIn("Traceback", done.stderr)

    @unittest.skipIf(os.name == "nt", "not everybody may make a link there")
    def test_a_link_of_today_or_then_leads_nowhere_else(self):
        """Neither into another folder or repository for what stood in its place, nor out of the folder where a moment is laid out."""
        self.git("init", "-q")
        (self.home / "outside").mkdir()
        (self.home / "tools").symlink_to(self.home / "outside")
        (self.home / "now").symlink_to("old")
        self.git("config", "core.symlinks", "false")  # with which Git would write a link as a file that says where to
        self.commit("first", **{"old/chair.py": BOX.format(2), "older/chair.py": BOX.format(3), "live/chair.py": BOX.format(7), "leaf": "no folder yet", "stool.py": BOX.format(5)})
        (self.home / "chair.py").symlink_to("stool.py")
        other = self.home / "other"
        for name in ("old", "older"):
            self.git("rm", "-rq", name)
        (self.home / "old").symlink_to("live")
        (self.home / "older").symlink_to("other")
        (self.home / "now").unlink()
        (self.home / "now").symlink_to("live")
        for name in ("tools", "leaf"):
            (self.home / name).unlink()
            self.put(f"{name}/more/keep.txt", "")
        self.put(".gitignore", "other\n")
        self.commit("second")
        self.git("tag", "v1", "HEAD~1")
        self.put("other/chair.py", BOX.format(9))
        for words in (("init", "-q"), ("add", "."), ("commit", "-qm", "other"), ("tag", "v1")):
            self.git("-C", str(other), *words)
        self.assertEqual([size[0] for size in self.sizes("now/chair.py@v1", "now/chair.py@HEAD")], [2, 7])
        self.assertEqual([size[0] for size in self.sizes("old/chair.py@v1", "old/chair.py", "older/chair.py@v1", "older/chair.py@HEAD", "chair.py@HEAD")], [2, 7, 3, 9, 5])
        for folder in ("tools/more", "leaf/more"):  # which was a link out of there, or a file
            done = subprocess.run([sys.executable, KIT / "facts", "../../stool.py@v1", "--pick", "size"], cwd=self.home / folder, capture_output=True, text=True, timeout=600)
            self.assertIn("5.00 m", done.stdout, done.stderr)
        self.assertEqual(list((self.home / "outside").iterdir()), [])

    def test_what_holds_in_the_repository_today_changes_nothing(self):
        """Its rules for the ends of lines, its hooks and the packages that lie in it."""
        self.git("init", "-q")
        wide = "import sys\nfrom pathlib import Path\nsys.path.append(str(Path(__file__).parents[1] / 'site-packages'))\nimport wide\nimport bpy\n" \
               "bpy.ops.mesh.primitive_cube_add(size=1)\nbpy.context.object.scale = wide.WIDE, 1, len(Path(__file__).with_name('long.txt').read_bytes())\n"
        self.commit("first", **{"models/box.py": wide, "models/long.txt": "7\n", "site-packages/wide.py": "WIDE = 3\n"})
        self.commit("second", **{"site-packages/wide.py": "WIDE = 7\n", "site-packages/other-1.dist-info/RECORD": "other.py,,\n"})
        self.put(".gitattributes", "*.txt text eol=crlf\n")
        self.put(".git/hooks/post-index-change", "#!/bin/sh\ntouch seen-by-a-hook\n")
        (self.home / ".git/hooks/post-index-change").chmod(0o755)
        self.assertEqual(self.sizes("models/box.py@HEAD~1", "models/box.py@HEAD", "models/box.py@HEAD~1"), [[3, 1, 2], [7, 1, 2], [3, 1, 2]])
        self.assertFalse((self.home / "seen-by-a-hook").exists())
        self.put("site-packages/wide.py", "WIDE = 9\n")
        self.assertEqual([size[0] for size in self.sizes("models/box.py", "models/box.py@HEAD", "models/box.py@HEAD~1")], [9, 7, 3])
        self.put("gde-then-art/v1.json", "{}")  # which is called as if it were one of ours
        self.put("gde-then-art/v1/box.py", BOX.format(4))
        self.assertEqual(self.sizes("gde-then-art/v1/box.py"), [[4, 4, 4]])

    @unittest.skipIf(os.name == "nt", "nobody can be stopped there in this way")
    def test_nothing_is_left_of_a_moment_when_somebody_stops_it(self):
        self.git("init", "-q")
        room, begun = self.home / "room", self.home / "begun"
        room.mkdir()
        self.commit("first", **{"slow.py": f"import time\nfrom pathlib import Path\nPath({str(begun)!r}).touch()\ntime.sleep(300)\n", **{f"many/{i}.txt": str(i) for i in range(2000)}})
        for reached, how in ((lambda: list(room.glob("gde-then-*/1/many/*")), signal.SIGTERM), (begun.exists, signal.SIGINT)):  # while the files are laid out, and while the program runs
            work = subprocess.Popen([sys.executable, KIT / "cuts.py", "slow.py@HEAD", "slow.py@HEAD~0"], cwd=self.home, env=dict(os.environ, TMPDIR=str(room)), stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                until = time.monotonic() + 120
                while not reached() and work.poll() is None and time.monotonic() < until:
                    time.sleep(0.002)
                self.assertTrue(reached())
                os.killpg(work.pid, how)
                work.wait(60)
            finally:
                if work.poll() is None:
                    os.killpg(work.pid, signal.SIGKILL)
                    work.wait()
            self.assertEqual(list(room.glob("gde-then-*")), [])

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
