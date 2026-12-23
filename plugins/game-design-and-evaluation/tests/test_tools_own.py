"""Backgrounds, looks, parts and numbers of somebody's own, each in a file: that they stand beside ours everywhere, are held to the same, and are only ever run where the person has named them or put them into
the folder that's for them."""

import base64
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"
KINDS = {"place": "worlds", "look": "looks", "part": "parts", "number": "numbers"}
CALLED = {kind: f"my-{kind}" for kind in KINDS} | {"number": "my_number"}  # what the one in my_KIND.py is asked for by. A number has the name of its function
CUBE = "v -1 0 1\nv 1 0 1\nv 1 0 -1\nv -1 0 -1\nv -1 2 1\nv 1 2 1\nv 1 2 -1\nv -1 2 -1\nf 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n"
# What each of them does as soon as it's run: it leaves a word of it.
TELLS = "import os\nfrom pathlib import Path\nwith Path(os.environ['MARK']).open('a', encoding='utf-8') as file:\n    file.write(__name__ + '\\n')\n"


class Own(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.work, self.own, self.mark = Path(room.name, "work"), Path(room.name, "own"), Path(room.name, "ran.txt")
        self.work.mkdir()
        self.env = {**os.environ, "SHOW_OWN": str(self.own), "MARK": str(self.mark), "TMPDIR": str(Path(room.name, "scratch"))}
        Path(self.env["TMPDIR"]).mkdir()
        (self.work / "cube.obj").write_text(CUBE, encoding="utf-8")

    def show(self, *args, ok=True, script=KIT / "show.py"):
        done = subprocess.run([sys.executable, script, *map(str, args)], text=True, capture_output=True, cwd=self.work, env=self.env, timeout=1500)
        told = done.stdout + done.stderr
        self.assertEqual(done.returncode == 0, ok, told)
        self.assertNotIn("Traceback", told)
        self.assertEqual(os.listdir(self.env["TMPDIR"]), [], "something stays behind")
        return told

    def make(self, kind, name=None, tells=False):
        """One of that kind that works, in a file of the work folder."""
        file = self.work / (name or f"my_{kind}.py")
        self.show("--new", kind, file.name)
        if tells:
            text = file.read_text(encoding="utf-8")
            file.write_text(text + TELLS, encoding="utf-8")
        return file

    def ran(self):
        """What has been run of them since the last time somebody asked."""
        said = self.mark.read_text(encoding="utf-8").split() if self.mark.exists() else []
        self.mark.unlink(missing_ok=True)
        return set(said)

    def test_a_beginning_stands_in_the_lists_beside_ours_and_only_where_it_is_named(self):
        files = [self.make(kind) for kind in KINDS]
        for (kind, plural), file in zip(KINDS.items(), files):
            with self.subTest(kind):
                self.assertRegex(self.show("--list", plural, "--with", file.name), rf"(?m)^{CALLED[kind]} ")
                self.assertRegex(self.show("--list", plural, "--with", *[one.name for one in files]), rf"(?m)^{CALLED[kind]} ")
                self.assertNotIn(CALLED[kind], self.show("--list", plural))

    def test_somebody_can_learn_from_the_script_how_to_write_one(self):
        for kind, words in dict(place=("ABOUT", "build(place)", "place.loop", "Place.thing(", "worlds.shape", "block(", "size, tall, wide", "Place.hand\n"), look=("LOOK = dict(ground=", "covers"), part=("@figure(", "figures.kit", "Page.words(", "Words(text, style="), number=("@fact(", "m.parts", "square metres", "retopology", "Model.surface\n")).items():
            with self.subTest(kind):
                told = self.show("--new", kind)
                for word in words:
                    self.assertIn(word, told)
        self.make("place")
        self.assertIn("is there already", self.show("--new", "place", "my_place.py", ok=False))
        self.assertIn("something called night already", self.show("--new", "look", "night.py", ok=False))
        self.assertFalse((self.work / "night.py").exists())

    def test_it_runs_only_where_it_was_named_or_put_into_its_folder(self):
        """It's a program, and can do whatever somebody can who starts it. A model, a folder that was kept and a list of options may come from anybody."""
        kept = self.work / "cube.show"
        kept.mkdir()
        for file in [self.make(kind, tells=True) for kind in KINDS]:
            for beside in kept, kept / "worlds" / "places", kept / "looks", kept / "figures", kept / "facts":
                beside.mkdir(parents=True, exist_ok=True)
                shutil.copy(file, beside)
        (kept / "show.json").write_text(json.dumps(dict(models=["../cube.obj"], own=["my_look.py"], look="my-look")), encoding="utf-8")
        (self.work / "job.json").write_text(json.dumps({"models": ["cube.obj"], "own": ["my_look.py"], "with": ["my_look.py"], "look": "my-look"}), encoding="utf-8")
        for asked in ("--list", "looks"), ("--list", "parts"), ("--list", "worlds"), ("cube.obj", "--look", "my-look", "--explain"), ("cube.show", "--explain"), ("job.json", "--explain"), ("--new", "place"):
            with self.subTest(asked):
                subprocess.run([sys.executable, KIT / "show.py", *asked], capture_output=True, cwd=self.work, env=self.env, timeout=600)
                self.assertEqual(self.ran(), set())
        self.show("--list", "looks", "--with", "my_look.py")
        self.assertEqual(self.ran(), {"looks.my_look"})
        self.own.mkdir()
        shutil.copy(self.work / "my_part.py", self.own)
        self.assertRegex(self.show("--list", "parts"), r"(?m)^my-part ")
        self.assertEqual(self.ran(), {"figures.my_part"})

    def test_one_that_is_brought_every_time_says_where_it_lies_when_it_is_broken(self):
        self.own.mkdir()
        (self.own / "night_sky.py").write_text("LOOK = dict(", encoding="utf-8")
        told = self.show("--list", "looks", ok=False)
        self.assertIn("night_sky.py, line 1: this isn't Python", told)
        self.assertIn(str(self.own), told)

    def test_nothing_from_outside_can_bring_one_in(self):
        """The programs that these commands start find out from a setting where the copies lie. One that was there before says nothing."""
        look = self.make("look", tells=True)
        there = self.work / "elsewhere" / "looks"
        there.mkdir(parents=True)
        shutil.copy(look, there)
        self.env["SHOW_WITH"] = str(there.parent)
        self.assertNotIn("my-look", self.show("--list", "looks"))
        self.show("--check")
        self.assertEqual(self.ran(), set())

    def test_whoever_asks_for_one_that_is_not_there_reads_how_it_comes(self):
        """As with the folder of a page that was made with it."""
        for asked in ("--world", "yard"), ("--look", "dawn"), ("--parts", "facing"), ("--numbers", "my_rule"):
            with self.subTest(asked):
                self.assertRegex(self.show("cube.obj", *asked, "--explain", ok=False), r"error: .*\. One of your own is only there with --with and its file")

    def test_a_place_is_read_and_not_run_until_it_is_built(self):
        self.make("place", tells=True)
        self.show("--list", "worlds", "--with", "my_place.py")
        self.assertEqual(self.ran(), set())

    def test_what_is_wrong_with_a_file_is_said_with_its_line(self):
        for text, name, says in (("x = (", "a.py", r"a\.py, line 1: this isn't Python"), ("x = 1\n", "a.py", r"a\.py is none of these: a place, which has ABOUT and build\(place\)"), ("LOOK = {}\n", "A b.py", r"call it something like"),
                                 ("LOOK = {}\n", "night.py", r"there's something called night already"), ("LOOK = {}\n", "a.txt", r"files that end in \.py"), (None, "gone.py", r"there's no such file"),
                                 ("ABOUT = dict(a=1)\ndef build(place): pass\n", "a.py", r"a: what its ABOUT says has to be plain values"), ("from figures import figure\n@figure('b', '', 'b')\ndef b(ask, models): pass\n", "a.py", r"the name of its file, which is 'a'"),
                                 ("from figures import figure\nimport nothing_like_it\n@figure('a', '', 'a')\ndef a(ask, models): pass\n", "a.py", r"a\.py, line 2: ModuleNotFoundError")):
            with self.subTest(says):
                if text is not None:
                    (self.work / name).write_text(text, encoding="utf-8")
                self.assertRegex(self.show("--list", "looks", "--with", name, ok=False), says)

    def test_a_look_and_a_part_are_held_to_what_ours_have_to_fulfil(self):
        self.make("look"), self.make("part")
        told = self.show("--check", "my_look.py", "my_part.py")
        self.assertIn("my-look, one of the looks:", told)
        self.assertIn("my-part, one of the parts:", told)
        self.assertNotIn("wrong", told)
        self.assertRegex(told, r"(?m)^ready$")
        for file, old, new, says in ("my_look.py", 'type="#14655f"', 'type="#ecdfc5"', "ready"), ("my_part.py", "Gap(26)", "Gap(-90)", "lies on"), ("my_part.py", "from figures import figure\n", "from figures import figure\nimport fcntl\n", "only some systems have fcntl"):
            text = (self.work / file).read_text(encoding="utf-8")
            self.assertEqual(text.count(old), 1)
            (self.work / file).write_text(text.replace(old, new), encoding="utf-8")
            with self.subTest(says):
                self.assertIn(says, self.show("--check", file, ok=says == "ready"))
            (self.work / file).write_text(text, encoding="utf-8")

    def test_a_place_is_held_to_it_too_and_comes_out_in_pictures(self):
        """And a picture that was kept isn't taken for one of the file as it is now."""
        self.make("place")
        self.assertNotIn("wrong", self.show("--check", "my_place.py"))
        asked = "cube.obj", "--with", "my_place.py", "--world", "my-place", "--parts", "photo", "--quality", "draft", "--wide", "320", "--keep"
        self.show(*asked, "-o", "one.png")
        self.show(*asked, "-o", "again.png")
        text = (self.work / "my_place.py").read_text(encoding="utf-8")
        (self.work / "my_place.py").write_text(text.replace('"#6d675e", "#918a7e"', '"#205090", "#3060a0"'), encoding="utf-8")
        self.show(*asked, "-o", "one.png")
        self.assertNotEqual((self.work / "one.png").read_bytes(), (self.work / "again.png").read_bytes())

    def test_a_number_is_worked_out_told_and_shown_and_what_is_wrong_with_it_is_found(self):
        file = self.make("number")
        text = file.read_text(encoding="utf-8")
        self.assertNotIn("wrong", self.show("--check", file.name))
        for old, new, says in ("return Known(worn[most],", "return Known(m.low[0],", 'say goes_by=("place",)'), ("return Known(worn[most],", "return Known(m.size,", 'say goes_by=("size",)'), ("most = max(", "most = 1 / 0 or max(", "ZeroDivisionError"):
            with self.subTest(new):
                self.assertEqual(text.count(old), 1)
                file.write_text(text.replace(old, new), encoding="utf-8")
                self.assertIn(says, self.show("--check", file.name, ok=False))
        file.write_text(text.replace("MOST = 4", "MOST = 0"), encoding="utf-8")  # so one is too many
        (self.work / "leaf.mtl").write_text("newmtl leaf\nKd 0 0.6 0.1\n", encoding="utf-8")
        (self.work / "leaf.obj").write_text(f"mtllib leaf.mtl\nusemtl leaf\n{CUBE}", encoding="utf-8")
        done = subprocess.run([sys.executable, KIT / "facts", "leaf.obj", "--with", file.name, "--pick", "my_number"], text=True, capture_output=True, cwd=self.work, env=self.env, timeout=600)
        self.assertRegex(done.stdout, r"! my_number: 1, on leaf")
        self.show("leaf.obj", "--with", file.name, "--parts", "numbers", "--quality", "draft", "-o", "page.html")
        self.assertIn(">Materials on one piece<", (self.work / "page.html").read_text(encoding="utf-8"))
        self.show("leaf.obj", "--parts", "numbers", "--quality", "draft", "-o", "page.html")
        self.assertNotIn(">Materials on one piece<", (self.work / "page.html").read_text(encoding="utf-8"))

    def company(self):
        """A place that stands the other models to both sides of the model, and a blue and a green one to stand there."""
        file = self.make("place")
        text = file.read_text(encoding="utf-8")
        for old, new in ('    "hides": {},\n', '    "hides": {},\n    "others": "they stand to both sides of it",\n'), ("    tied = place.group(", """    for i, other in enumerate(place.others):
        place.copy_of(other, at=place.at((-0.95, 0.95)[i % 2] * place.size, (1 + i // 2) * 0.4 * place.size), size=0.5 * place.size / (other.high - other.low).max())
    place.note = f"beside it: {', '.join(one.name for one in place.others) or 'nobody'}"
    tied = place.group("""):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        file.write_text(text, encoding="utf-8")
        for name, (red, green, blue) in dict(sea=(0, 0.1, 0.9), leaf=(0, 0.6, 0.1)).items():
            (self.work / f"{name}.mtl").write_text(f"newmtl {name}\nKd {red} {green} {blue}\n", encoding="utf-8")
            (self.work / f"{name}.obj").write_text(f"mtllib {name}.mtl\nusemtl {name}\n{CUBE}", encoding="utf-8")
        return "--with", file.name, "--world", "my-place", "--quality", "draft"

    def test_a_place_that_has_a_use_for_other_models_has_to_leave_them_as_they_are(self):
        file = self.work / self.company()[1]
        told = self.show("--check", file.name)
        self.assertIn("ok     other models make a difference", told)
        self.assertNotIn("wrong", told)
        text = file.read_text(encoding="utf-8")
        for old, new, says in ("for i, other in enumerate(place.others):", "for i, other in enumerate([]):", "nothing is different with them there"), ("place.copy_of(other, ", "other.whole.location.x = place.copy_of(other, ", "it has changed them"):
            self.assertEqual(text.count(old), 1)
            file.write_text(text.replace(old, new).replace("other.whole.location.x = place.copy_of(other, ", "other.whole.location.x = 1; place.copy_of(other, "), encoding="utf-8")
            self.assertIn(says, self.show("--check", file.name, ok=False))

    def test_a_place_gets_the_other_models_of_a_page_where_it_has_a_use_for_them(self):
        """On a page, from the command for places and in a film. A place that says nothing of it never hears of them."""
        asked = self.company()
        told = self.show("cube.obj", "sea.obj", "leaf.obj", *asked, "--parts", "photo", "--wide", "320", "-o", "all.png")
        for others in "Sea, Leaf", "Cube, Leaf", "Cube, Sea":
            self.assertIn(f"beside it: {others}", told)
        self.assertIn("beside it: leaf", self.stood("cube.obj", "leaf.obj", *asked[:2]))
        self.assertEqual(self.colours("stood.png"), {"red", "green"})  # the balloon is red
        self.show("cube.obj", "sea.obj", *asked, "--seconds", "0.5", "--fps", "8", "--wide", "160", "-o", "film.mp4")

    def test_a_cartoon_in_its_outline_keeps_its_colours_where_it_is_one_of_the_others(self):
        asked = self.company()
        self.outlined("comic.gltf", (0, 0.6, 0.1))
        self.stood("cube.obj", "comic.gltf", *asked[:2])
        self.assertIn("green", self.colours("stood.png"))

    def stood(self, *args):
        """What the command for places says when it makes one picture of these models in that place, stood.png."""
        done = subprocess.run([sys.executable, KIT / "worlds", "my-place", *args, "--samples", "4", "--size", "320x180", "-o", "stood.png"], text=True, capture_output=True, cwd=self.work, env=self.env, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def colours(self, picture):
        """The strong colours that are seen in it."""
        done = subprocess.run([sys.executable, KIT / "run.py", Path(__file__).with_name("show") / "seen.py", self.work / picture], text=True, capture_output=True, env=self.env, timeout=600)
        return set(re.findall(r"SEEN (\w+)", done.stdout))

    def outlined(self, name, colour):
        """A cube in the outline of a cartoon as games draw it: a black shell round it that's turned inside out, and whose near side a game leaves out."""
        faces, corners = [], []
        for line in CUBE.splitlines():
            kind, *rest = line.split()
            if kind == "v":
                corners.append([float(value) for value in rest])
            else:
                a, b, c, d = (int(value) - 1 for value in rest)
                faces += [a, b, c, a, c, d]
        shell = [[x * 1.06, (y - 1) * 1.06 + 1, z * 1.06] for x, y, z in corners]
        data = b"".join([struct.pack("<36H", *faces), struct.pack("<36H", *reversed(faces)), *(struct.pack("<3f", *corner) for corner in corners + shell)])
        views = [dict(buffer=0, byteOffset=at, byteLength=long) for at, long in ((0, 72), (72, 72), (144, 96), (240, 96))]
        accessors = [dict(bufferView=i, componentType=5123, count=36, type="SCALAR") for i in (0, 1)]
        accessors += [dict(bufferView=2 + i, componentType=5126, count=8, type="VEC3", min=[min(one[k] for one in some) for k in range(3)], max=[max(one[k] for one in some) for k in range(3)]) for i, some in enumerate((corners, shell))]
        told = dict(
            asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0, 1])], nodes=[dict(mesh=0), dict(mesh=1)], accessors=accessors, bufferViews=views,
            meshes=[dict(primitives=[dict(attributes=dict(POSITION=2 + i), indices=i, material=i)]) for i in (0, 1)],
            materials=[dict(pbrMetallicRoughness=dict(baseColorFactor=[*tint, 1], metallicFactor=0)) for tint in (colour, (0, 0, 0))],
            buffers=[dict(byteLength=len(data), uri="data:application/octet-stream;base64," + base64.b64encode(data).decode())],
        )
        (self.work / name).write_text(json.dumps(told), encoding="utf-8")

    def test_whatever_a_place_does_wrong_is_found(self):
        """Many things at once, each of which has to be said."""
        yard = self.make("place", "bad_yard.py").read_text(encoding="utf-8")
        still = self.make("place", "still_yard.py").read_text(encoding="utf-8")
        for text, file, changes in (
            (yard, "bad_yard.py", (
                ('"#d9dcdf", "#9aa3ad"', '"#010101", "#010101"'), ('    "hides": {},', '    "hides": {"gnome": "a gnome behind the wall"},'), ("import math\n", "import math\nimport random\n\nimport bpy\n"),
                ("def build(place):\n", """def build(place):
    size = place.size
    place.thing(block((9 * size, 0.05 * size, 9 * size)), string, name="wall", at=place.at(0, -1.2 * size))
    place.thing(block((0.4 * size, 0.4 * size, 0.2 * size)), string, name="plinth", at=(0, 0, 0.1 * size))
    place.thing(block((0.1, 0.1, 0.1)), string, name="die", at=place.at(size * random.uniform(2, 9), size))
    bpy.ops.mesh.primitive_cube_add(location=(0, 50 * size, 0))
    gone = place.thing(block((0.1, 0.1, 0.1)), string, name="gone", at=place.at(3 * size, size))
    gone.keyframe_insert("location", frame=0)
    gone.location.x += size
    gone.keyframe_insert("location", frame=place.frames)
"""), ("from worlds.shape import ball, tube", "from worlds.shape import ball, block, tube"))),
            (still, "still_yard.py", (('"fill": 0.6', '"fill": 1.6'), ("    place.play(tied,", "    place.best = 99.0\n    0 and place.play(tied,"))),
            (self.make("place", "cat_yard.py").read_text(encoding="utf-8"), "cat_yard.py", (("def build(place):\n", "def build(place):\n    place.hid('a cat', (0, 0, 0))\n"),)),
        ):
            for old, new in changes:
                self.assertEqual(text.count(old), 1, old)
                text = text.replace(old, new)
            (self.work / file).write_text(text, encoding="utf-8")
        told = self.show("--check", "cat_yard.py", "bad_yard.py", "still_yard.py", ok=False)
        self.assertRegex(told, r"cat-yard: ABOUT says nothing under hides of 'a cat' \(cat_yard\.py, line \d+\)")
        bad, still = told.partition("still-yard, one of the worlds:")[::2]
        for says in ("bright in cycles, where 0 is black", "of the model shows. In front of it: wall", "of the model's size away from its feet", "the same seed gave two different places", "gnome is wanted, hidden, and isn't there",
                     "doesn't say that it's part of the stage", "stays behind when the place is taken away", "away from where it began"):
            with self.subTest(says):
                self.assertIn(says, bad)
        for says in "nothing in it moves", "isn't a second of its loop", "the best view cuts the model off":
            with self.subTest(says):
                self.assertIn(says, still)

    def test_the_packed_script_takes_them_as_well(self):
        self.show("--pack", "one.py")
        self.make("look")
        self.assertRegex(self.show("--list", "looks", "--with", "my_look.py", script=self.work / "one.py"), r"(?m)^my-look ")
        self.show("--new", "part", "other.py", script=self.work / "one.py")
        self.show("--new", "number", "rule.py", script=self.work / "one.py")
        told = self.show("--check", "other.py", "rule.py", script=self.work / "one.py")
        self.assertNotIn("wrong", told)
        self.assertRegex(told, r"(?m)^ready$")


if __name__ == "__main__":
    unittest.main()
