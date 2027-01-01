"""Stands boxes of known sizes in every background, and asks for backgrounds the way a person would."""

import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent / "worlds"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
sys.path.insert(0, str(KIT))

import worlds  # noqa: E402

HANDHELD, PERSON, TRAIN = "0.05x0.03x0.08", "0.6x0.4x1.8", "4x26x5@0.3"
WITHOUT = dict(os.environ, SHOW_PACKS=os.devnull)  # a machine that has nothing but the scripts


def ask(*args, ok=True, env=None):
    done = subprocess.run([sys.executable, KIT / "worlds", *map(str, args)], text=True, capture_output=True, timeout=1500, env=env)
    told = done.stdout + done.stderr
    if (done.returncode == 0) != ok:
        raise AssertionError(told)
    return told


class Told(unittest.TestCase):
    """What can be known without Blender."""

    def test_every_background_says_what_it_is(self):
        self.assertTrue(worlds.names())
        for name in worlds.names():
            told = worlds.about(name)
            with self.subTest(name):
                for key in ("title", "says", "light"):
                    self.assertIsInstance(told[key], str)
                    self.assertTrue(told[key].strip())
                self.assertTrue(told["shows"] and told["words"])
                self.assertTrue(12 <= told["seconds"] <= 30)
                small, large = told["sizes"]
                self.assertLessEqual(small, large)
                self.assertLessEqual({"round", "up", "lens", "fill"}, set(told["view"]))
                self.assertGreaterEqual(len(told["hides"]), 5)
                self.assertLessEqual(told["costs"]["memory"], 4, "too much for a modest graphics card")
                self.assertTrue(told["costs"]["build"] <= 60 and told["costs"]["picture"] <= 120)

    def test_the_words_people_use_find_the_right_one(self):
        for wanted, name in (("a desert with hard shadows", "sand-sea"), ("sunset", "sand-sea"), ("moonlight on sand", "sand-sea-by-night"), ("a black hole", "mirror-sea"),
                             ("how chrome reflects", "mirror-sea"), ("spooky forest at night", "old-one"), ("fog and moonlight", "old-one")):
            with self.subTest(wanted):
                self.assertEqual(worlds.find(wanted)[0][0], name)
        self.assertEqual(worlds.find("xylophone"), [])

    def test_a_wrong_name_is_answered_with_the_right_ones(self):
        self.assertIn("sand-sea", ask("sandsea", ok=False))
        self.assertIn("lighthouse", ask("sand-sea", __file__, "-o", "x.png", "--hidden", "lighthose", ok=False))
        with self.assertRaisesRegex(KeyError, "sand-sea"):
            worlds.about("sand")

    def test_what_is_hidden_can_be_read(self):
        told = ask("sand-sea")
        for name, what in worlds.about("sand-sea")["hides"].items():
            self.assertIn(f"{name}: {what}", told)

    def test_every_scan_a_place_can_use_is_in_the_list_of_a_pack(self):
        lists = [json.loads(path.read_text(encoding="utf-8")) for path in (KIT / "packs").glob("*.json")]
        things = {name: (parts, told["files"]) for told in lists for name, parts in told.get("things", {}).items()}
        for name in worlds.names():
            for thing in worlds.about(name).get("pack", ()):
                with self.subTest(place=name, thing=thing):
                    parts, files = things[thing]
                    self.assertEqual(set(parts), {"materials": {"diffuse", "rough", "displacement"}, "models": {"model"}, "skies": {"sky"}}[thing.split("/")[0]])
                    self.assertLessEqual(set(parts.values()), set(files))
                    for path, file in files.items():
                        if path.startswith(thing + "/"):
                            self.assertRegex(file["url"], r"^https://\S+$")
                            self.assertRegex(file["sha256"], r"^[0-9a-f]{64}$")
                            self.assertGreater(file["bytes"], 0)

    @unittest.skipUnless((KIT / "packs.py").exists(), "the packs come with the new page")
    def test_a_thing_of_which_something_is_missing_counts_as_not_there(self):
        import packs

        with tempfile.TemporaryDirectory() as folder:
            yard, here = Path(folder, "packs", "yard.json"), Path(folder, "here", "yard", "models", "fern")
            yard.parent.mkdir()
            here.mkdir(parents=True)
            files = {f"models/fern/{name}": dict(bytes=4, sha256="0" * 64, url="https://example.org/") for name in ("a.gltf", "a.bin")}
            yard.write_text(json.dumps(dict(says="", source="", licence="", page="", files=files, things={"models/fern": {"model": "models/fern/a.gltf"}})), encoding="utf-8")
            with mock.patch.object(packs, "HERE", Path(folder)), mock.patch.dict(os.environ, SHOW_PACKS=str(Path(folder, "here"))):
                (here / "a.gltf").write_bytes(b"fern")
                self.assertEqual(worlds.pack.missing(["models/fern", "models/oak"]), ["models/fern", "models/oak"])
                (here / "a.bin").write_bytes(b"leaf")
                self.assertEqual(worlds.pack.missing(["models/fern", "models/oak"]), ["models/oak"])
                self.assertEqual(worlds.pack.find("models/fern"), {"model": here / "a.gltf"})


class Stood(unittest.TestCase):
    """What only holds once it's built: one test for each background."""

    def stood(self, name):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "stand.py", name, HANDHELD, PERSON, TRAIN], text=True, capture_output=True, timeout=3000)
        lines = [json.loads(line[5:]) for line in done.stdout.splitlines() if line.startswith("TOLD ")]
        self.assertEqual(len(lines), 3, done.stdout + done.stderr)
        (small, large), left = next(json.loads(line[4:]) for line in done.stdout.splitlines() if line.startswith("ROW "))
        self.assertLess(max(small, large), 0.06, "in a row the ground buries the feet of one of them")
        self.assertEqual(left, [], "a build that failed left something behind")
        for told in lines:
            with self.subTest(place=name, size=told["size"]):
                self.assertAlmostEqual(told["seen from"], 90, delta=0.5)
                for eye, (share, met) in told["seen"].items():
                    self.assertGreater(share, 0.85, f"{eye}: between the camera and the model there's {', '.join(met) or 'nothing'}")
                for engine, bright in told["light"].items():
                    self.assertTrue(0.1 < bright < 0.9, f"a grey ball is {bright:.2f} bright in {engine}")
                self.assertEqual(told["cut off"], [])
                self.assertLess(told["floor"], 0.03)
                self.assertEqual((told["loop"], told["frames"]), (182 / 25, 182))  # 7.3 seconds, to the nearest whole frame
                self.assertTrue(0 <= told["best"] < told["loop"])
                self.assertLess(told["jump"], 2e-3, "the loop doesn't end where it began")
                self.assertGreater(told["moves"], 1e-2, "nothing moves")
                self.assertEqual({one["name"] for one in told["secrets"]}, set(worlds.about(name)["hides"]))
                self.assertEqual(set(told["took"]), set(worlds.about(name).get("pack", ())) - set(worlds.lacking(name)))
                self.assertEqual(told["bare"], [])
                self.assertEqual(told["unmarked"], [])
                self.assertEqual(told["left behind"], [])
                self.assertTrue(told["put back"])


for _name in worlds.names():
    if not worlds.about(_name).get("carries"):  # those have no ground and can be open to one side only. test_tools_kinds stands models in them
        setattr(Stood, "test_" + _name.replace("-", "_"), lambda self, name=_name: self.stood(name))


class Drawn(unittest.TestCase):
    """The command, from a model to a picture and to a scene to go on with."""

    def test_a_model_in_a_place(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder, "box.obj")
            model.write_text("v -.3 0 .2\nv .3 0 .2\nv .3 0 -.2\nv -.3 0 -.2\nv -.3 1.8 .2\nv .3 1.8 .2\nv .3 1.8 -.2\nv -.3 1.8 -.2\nf 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n")
            told = ask("sand-sea", model, "-o", Path(folder, "box.png"), "--size", "128x72", "--samples", "4", "--detail", "0.2", env=WITHOUT)
            head = Path(folder, "box.png").read_bytes()[:24]
            self.assertEqual(struct.unpack(">II", head[16:]), (128, 72))
            self.assertIn("hidden: lighthouse", told)
            told = ask("sand-sea", model, "-o", Path(folder, "box.blend"), "--loop", "2", "--fps", "10", "--hidden", "none", "--detail", "0.2", "--engine", "cpu")
            self.assertGreater(os.path.getsize(Path(folder, "box.blend")), 1000)
            self.assertNotIn("hidden:", told)
            self.assertIn("2 s loop", told)

    def test_a_film_of_a_few_pictures_can_be_made_anywhere(self):
        """To see how one will come out, before anybody waits for all of it."""
        for name in worlds.files.names(worlds.places.__path__):
            with self.subTest(place=name), tempfile.TemporaryDirectory() as folder:
                Path(folder, "box.obj").write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\nf 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n")
                self.assertIn("1 s loop", ask(name, Path(folder, "box.obj"), "-o", Path(folder, "box.blend"), "--loop", "1", "--fps", "6", "--detail", "0.2"))


if __name__ == "__main__":
    unittest.main()
