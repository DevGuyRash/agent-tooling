"""Runs show.py the way a person would and checks the page against models whose numbers are known."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "show"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"


class Show(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def show(self, *args, ok=True):
        done = subprocess.run([sys.executable, KIT / "show.py", *args], text=True, capture_output=True, cwd=self.work, timeout=900)
        told = done.stdout + done.stderr
        self.assertEqual(done.returncode == 0, ok, told)
        return told

    def size(self, page):
        head = (self.work / page).read_bytes()[:24]
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")

    def test_one_file_makes_a_page_with_its_own_numbers(self):
        told = self.show("Crate.glb", "-o", "one.png", "--stats", "triangles,draws,materials,size")
        for fact in ("triangles 12 (good)", "draw calls 2 (good)", "materials 2 (good)", "real size 1.50 m"):
            self.assertIn(fact, told)
        self.assertEqual(self.size("one.png")[0], 2400)

    def test_feet_and_inches(self):
        self.assertIn("real size 4 ft 11 in", self.show("Crate.glb", "-o", "feet.png", "--short", "--stats", "size", "--units", "imperial"))

    def test_two_files_face_the_same_way(self):
        self.assertIn("Turned.glb: turned", self.show("Turned.glb", "Crate.glb", "-o", "two.png", "--short"))

    def test_a_movement_is_shown_only_where_all_have_it(self):
        self.assertIn("beside a person, moving: jump, its triangles", self.show("Hopper.glb", "Jumper.glb", "-o", "both.png"))
        self.assertIn("beside a person, moving: hop, its triangles", self.show("Jumper.glb", "Hopper.glb", "-o", "both.png"))
        self.assertIn("beside a person, without colour, its triangles", self.show("Crate.glb", "Hopper.glb", "-o", "one-of-two.png"))

    def test_a_master_alone_points_to_the_copy_a_game_needs(self):
        self.assertIn("A game needs the lighter copy that game.py makes", self.show("Crate.blend", "-o", "alone.png", "--short", "--for", "master"))

    def test_a_master_is_not_judged_and_its_copy_is_compared(self):
        told = self.show("Crate.blend", "Crate.glb", "-o", "copy.png", "--short", "--for", "master", "prop")
        master, copy = (next(line for line in told.splitlines() if line.startswith(name)) for name in ("Crate.blend", "Crate.glb"))
        self.assertNotIn("(good)", master)
        self.assertIn("triangles 12 (good)", copy)
        self.assertIn("unlike the master 0.0%", copy)

    def test_a_game_copy_says_what_it_came_down_from_wherever_it_stands(self):
        shutil.copy(self.work / "Crate.glb", self.work / "Light.glb")
        master = {"triangles": 4000, "draws": 2, "materials": 9, "memory": 85.3, "images": [[4096, 4096]]}
        (self.work / "Light.json").write_text(json.dumps({"master": master}), encoding="utf-8")
        before, after = self.show("Turned.glb", "Light.glb", "-o", "copy-after.png", "--short", "--stats", "triangles,draws,materials").splitlines()[1:3]
        self.assertNotIn("master", before)
        self.assertIn("triangles 12 (good), down from 4,000 in the master", after)
        self.assertIn("materials 2 (good), down from 9 in the master", after)
        self.assertIn("draw calls 2 (good);", after)

    def test_somebody_elses_notes_beside_a_model_are_left_alone(self):
        names = []
        for notes in '{"master": {"triangles": 5}}', '["shopping"]', "not even json":
            names.append(f"Noted{len(names)}.glb")
            shutil.copy(self.work / "Crate.glb", self.work / names[-1])
            (self.work / names[-1]).with_suffix(".json").write_text(notes, encoding="utf-8")
        told = self.show(*names, "-o", "noted.png", "--short", "--stats", "triangles")
        self.assertEqual(told.count("triangles 12 (good)"), 3)
        self.assertNotIn("master", told)

    def test_requests_go_to_all_or_to_each(self):
        self.show("Crate.glb", "Turned.glb", "-o", "said.png", "--short", "--words", "a red crate", "a red crate, the other way round")
        self.assertIn("so 1 or 2", self.show("Crate.glb", "Turned.glb", "-o", "said.png", "--words", "one", "two", "three", ok=False))

    def test_a_photo_has_nothing_but_the_model_on_it(self):
        self.assertEqual(self.show("Crate.glb", "-o", "photo.png", "--photo").splitlines(), [f"picture: {self.work.resolve() / 'photo.png'}"])
        self.assertEqual(self.size("photo.png"), (2400, 1600))
        self.assertIn("takes one model", self.show("Crate.glb", "Turned.glb", "-o", "x.png", "--photo", ok=False))

    def test_it_says_which_model_made_each_and_how_hard_it_thought(self):
        told = self.show("Crate.glb", "Turned.glb", "-o", "made.png", "--short", "--model", "Opus", "Astra", "--effort", "25", "high", "--under", "", "old version")
        self.assertIn("Crate.glb by Opus, effort 25: ", told)
        self.assertIn("Turned.glb by Astra, high effort, old version: ", told)

    def test_a_heavy_model_is_shown_as_the_light_copy_made_of_it(self):
        told = self.show("Heavy.blend", "-o", "light.png", "--short", "--big", "camera")  # which only the original has
        self.assertIn("Heavy.glb: ", told)
        self.assertIn("draw calls 1 (good), down from 40 in the master", told)
        self.assertTrue((self.work / "game" / "Heavy_lod2.glb").is_file())
        self.assertNotIn("Making", self.show("Heavy.blend", "-o", "light.png", "--short"))  # it's there already
        self.assertIn("draw calls 40", self.show("Heavy.blend", "-o", "own.png", "--short", "--as-is"))

    def test_the_light_copy_takes_the_place_of_nothing_else(self):
        place = self.work / "mine"
        (place / "game").mkdir(parents=True)
        shutil.copy(self.work / "Heavy.blend", place / "Heavy.blend")
        shutil.copy(self.work / "Crate.glb", place / "game" / "Heavy.glb")
        self.show("Crate.glb", "-o", place / "game" / "before-after.png", "--photo")
        # What the first version of game.py wrote: not what a copy was made of, nor whether it turned out the same.
        (place / "game" / "Heavy.json").write_text(json.dumps({"name": "Heavy", "master": {"triangles": 480, "draws": 40}, "game_triangles": 12, "files": [{"file": "Heavy.glb", "triangles": 12}]}), encoding="utf-8")
        theirs = {path: path.read_bytes() for path in (place / "game").iterdir()}

        def down_to(file, *more):
            told = self.show(place / file, "-o", place / "page.png", "--short", "--stats", "draws", *more)
            self.assertEqual({path: path.read_bytes() for path in theirs}, theirs)
            return next(line for line in told.splitlines() if "down from" in line and "master" in line), told

        self.assertIn("down from 40", down_to("Heavy.blend", "--picture", place / "game" / "before-after.png")[0])
        self.assertTrue((place / "game-2" / "Heavy.glb").is_file())
        shutil.copy(self.work / "Heavier.glb", place / "Heavy.glb")  # another model of the same name
        self.assertIn("down from 48", down_to("Heavy.glb")[0])
        self.assertTrue((place / "game-3" / "Heavy.glb").is_file())
        shutil.copy(self.work / "Heavier.blend", place / "Heavy.blend")  # built on since, so its copy is made again
        self.assertIn("down from 48", down_to("Heavy.blend")[0])
        self.assertFalse((place / "game-4").exists())
        self.assertNotIn("Making", down_to("Heavy.blend")[1])
        edited = place / "game-2" / "Heavy.blend"
        os.utime(edited, (edited.stat().st_mtime + 60,) * 2)  # and worked on by somebody
        self.assertIn("Making", down_to("Heavy.blend")[1])
        self.assertTrue((place / "game-4" / "Heavy.glb").is_file())

    def test_mistakes_are_named(self):
        self.assertIn("no such file", self.show("Missing.glb", "-o", "x.png", ok=False))
        self.assertIn("up to 6 of triangles", self.show("Crate.glb", "-o", "x.png", "--stats", "beauty", ok=False))
        self.assertFalse((self.work / "x.png").exists())


if __name__ == "__main__":
    unittest.main()
