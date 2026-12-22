"""Runs show.py the way a person would and checks the page against models whose numbers are known."""

import hashlib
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
import zlib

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

    def read(self, script, *pages):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / script, *(self.work / page for page in pages)], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def apart(self, one, other):
        """The box in which two pages of one size differ, as left, top, right, bottom."""
        return tuple(map(int, re.search(r"APART (\d+) (\d+) (\d+) (\d+)", self.read("where.py", one, other)).groups()))

    def inside(self, page, *box):
        """A box of a page: its mean red, green and blue, and what share of it is red and what share blue."""
        return tuple(map(float, re.search(r"IN ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)", self.read("where.py", page, ",".join(map(str, box)))).groups()))

    def crossed(self, page, *box):
        """How many thin dark lines cross the middle row of a box of a page."""
        return int(re.search(r"CROSSED (\d+)", self.read("where.py", page, ",".join(map(str, box)))).group(1))

    def magenta(self, page):
        """How many of a page's dots are magenta."""
        return int(re.search(r"MAGENTA (\d+)", self.read("where.py", page)).group(1))

    def green(self, page):
        """The box that green fills on a page."""
        return tuple(map(int, re.search(r"BOX (\d+) (\d+) (\d+) (\d+)", self.read("where.py", page)).groups()))

    def picture(self, name, width, height, colour):
        """Writes a plain picture of one colour. A fourth number in the colour is how much of each dot it covers."""
        raw = b"".join(b"\x00" + bytes(colour) * width for _ in range(height))
        chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        head = struct.pack(">IIBBBBB", width, height, 8, 6 if len(colour) == 4 else 2, 0, 0, 0)
        (self.work / name).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))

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

    def test_all_the_pages_of_one_model(self):
        told = self.show("Crate.glb", "Heavy.blend", "-o", "wall.png", "--all", "--short", "--stats", "draws", "--words", "a crate", "a wall")
        pages = told.split("picture: ")
        self.assertIn("Crate.glb: draw calls 2 (good)", pages[0])
        self.assertIn("Heavy.blend: draw calls 40 (", pages[0])
        self.assertIn("Heavy.blend: draw calls 40\n", pages[1])  # no game loads a master, so nothing says whether that's good
        self.assertIn("its numbers aren't judged", pages[1])
        self.assertIn("Heavy.blend: draw calls 40\n", pages[2])
        self.assertRegex(pages[2], r"Heavy.glb: draw calls 1 \(good\), down from 40 in the master; unlike the master \d")
        self.assertEqual([self.size(f"wall{end}.png")[0] for end in ("", "-master", "-master-vs-game")], [2400] * 3)
        told = self.show("Crate.glb", "Heavy.blend", "-o", "plain.png", "--all", "--photo")
        self.assertEqual(re.sub("picture: .*", "", told).strip(), "")
        self.assertEqual([self.size(f"plain{end}.png") for end in ("", "-master", "-master-vs-game")], [(3210, 1600), (2400, 1600), (3210, 1600)])

    def test_only_the_copies_that_were_asked_for(self):
        self.show("Heavy.blend", "-o", "light.png", "--short")  # makes its game copy, unless it's there
        options = ("--short", "--stats", "draws", "--copies")
        lines = self.show("Heavier.blend", "game/Heavy.glb", "-o", "masters.png", *options, "master").splitlines()
        self.assertEqual(lines[:2], ["Heavier.blend: draw calls 48", "Heavy.blend: draw calls 40"])  # and neither is taken for the other's copy
        lines = self.show("game/Heavy.glb", "-o", "both.png", *options, "both").splitlines()
        self.assertEqual([line.split(",")[0] for line in lines[:2]], ["Heavy.blend: draw calls 40", "Heavy.glb: draw calls 1 (good)"])
        self.assertIn("takes one model", self.show("Crate.glb", "Turned.glb", "-o", "x.png", "--copies", "both", ok=False))

        moved = self.work / "moved-pair"
        shutil.copytree(self.work / "game", moved / "game")
        shutil.copy(self.work / "Heavier.blend", moved / "Heavy.blend")
        for mode in "master", "both":
            out = moved / f"{mode}.png"
            self.assertIn("no longer matches", self.show(moved / "game/Heavy.glb", "-o", out, "--copies", mode, ok=False))
            self.assertFalse(out.exists())

    def test_a_game_copy_never_passes_for_its_master(self):
        place = self.work / "moved"
        place.mkdir()
        shutil.copy(self.work / "Crate.glb", place / "Crate.glb")
        note = {"master": {}, "files": [{"file": "Crate.glb"}]}
        for known, says in ({}, "didn't note what it was made from"), ({"made_from": {"model": "../Gone.blend"}}, "which isn't there any more"):
            (place / "Crate.json").write_text(json.dumps({**note, **known}), encoding="utf-8")
            self.assertIn(says, self.show(place / "Crate.glb", "-o", "none.png", "--copies", "master", ok=False))

    def test_master_inputs_are_protected_before_any_page_is_drawn(self):
        copy = self.work / "Pair.glb"
        shutil.copy(self.work / "Crate.glb", copy)
        files = {name: hashlib.sha256((self.work / name).read_bytes()).hexdigest() for name in ("Crate.blend", "Green.png")}
        origin = {"model": "Crate.blend", "files": files, "asked": []}
        report = {"files": [{"file": copy.name}], "made_from": origin}
        copy.with_suffix(".json").write_text(json.dumps(report))
        for options in ("--copies", "master"), ("--copies", "both"), ("--all",):
            self.assertIn("stays as it is", self.show(copy, "-o", "Green.png", *options, ok=False))
        os.link(self.work / "Green.png", self.work / "extra-master.png")
        self.assertIn("stays as it is", self.show(copy, "-o", "extra.png", "--all", ok=False))
        self.assertFalse((self.work / "extra.png").exists())
        files["Green.png"] = "changed"
        copy.with_suffix(".json").write_text(json.dumps(report))
        self.assertIn("no longer matches", self.show(copy, "-o", "extra.png", "--all", ok=False))
        origin["asked"] = ["only"]
        copy.with_suffix(".json").write_text(json.dumps(report))
        self.assertIn("without --only", self.show(copy, "-o", "extra.png", "--copies", "both", ok=False))
        self.assertFalse((self.work / "extra.png").exists())

    def test_a_place_is_seen_through_its_own_camera_in_both_copies(self):
        self.show("Red yard.blend", "Blue yard.glb", "-o", "yards.png", "--short", "--for", "master", "place")  # blue, so that its picture can't be the master's
        self.assertIn("FOUND red|blue", self.read("halves.py", "yards.png"))
        self.show("Red yard.blend", "Blue yard.glb", "-o", "camera.png", "--short", "--for", "master", "place", "--big", "camera", "camera")
        self.assertIn("SAME", self.read("where.py", "yards.png", "camera.png"))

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

    def test_a_photo_has_nothing_but_the_model_on_it_and_the_name_it_was_given(self):
        self.assertEqual(self.show("Crate.glb", "-o", "photo.png", "--photo").splitlines(), [f"picture: {self.work.resolve() / 'photo.png'}"])
        self.assertEqual(self.size("photo.png"), (2400, 1600))
        for options in ("--names", "Before"), ("--copies", "master"):
            self.show("Crate.glb", "-o", "named.png", "--photo", *options)
            left, top, right, bottom = map(int, re.search(r"APART (\d+) (\d+) (\d+) (\d+)", self.read("where.py", "photo.png", "named.png")).groups())
            self.assertTrue(30 < left < right < 600 and 30 < top < bottom < 140, (left, top, right, bottom))

    def test_nothing_lies_over_the_large_picture(self):
        for file in "Crate.glb", "Crate.blend":
            self.show(file, "-o", "green.png", "--short", "--as-is", "--big", "Green.png", "--stats", "size")
            seen = float(re.search(r"GREEN ([\d.]+)", self.read("where.py", "green.png")).group(1))
            self.assertGreater(seen, 0.9995)  # all of it but its rounded corners, which are less than a name in one of them would take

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

    def test_more_models_than_fit_side_by_side_go_on_in_rows(self):
        names = [f"Row{i}.glb" for i in range(5)]
        for name in names:
            shutil.copy(self.work / "Crate.glb", self.work / name)
        options = ("--short", "--stats", "triangles")
        self.show(*names[:3], "-o", "three.png", *options)
        self.assertEqual(self.show(*names, "-o", "five.png", *options).count("triangles 12 (good)"), 5)
        (wide, tall), three = self.size("five.png"), self.size("three.png")
        self.assertEqual(wide, three[0])  # three and then two, so as wide as three
        # Each row has its own numbers under it. A number of the first model changes the page above the second row only,
        # and one of the last model changes it below the first row's table only.
        costs = lambda at, cost: ("--facts", *[""] * at, f"Cost=${cost}")
        for at, page in (0, "first"), (4, "last"):
            for cost in 1, 2:
                self.show(*names, "-o", f"{page}{cost}.png", *options, *costs(at, cost))
        self.assertEqual(self.size("first1.png"), self.size("last1.png"))
        height = self.size("first1.png")[1]
        self.assertLess(self.apart("first1.png", "first2.png")[3], height * 0.55)
        self.assertGreater(self.apart("last1.png", "last2.png")[1], height * 0.55)
        self.assertGreater(height, tall)  # and a table lists its own models' numbers: the cost stands in one table, not as an empty line in both
        self.show(*names, "-o", "pairs.png", *options, "--columns", "2")
        self.assertEqual(self.size("pairs.png")[0], 2400)  # as wide as two
        self.assertGreater(self.size("pairs.png")[1], tall)
        self.show("Crate.glb", "Heavy.blend", "-o", "stacked.png", "--all", "--photo", "--columns", "1")
        self.assertEqual(self.size("stacked.png")[0], 2400)  # one above the other, as asked
        self.assertEqual(self.size("stacked-master-vs-game.png"), (3210, 1600))  # while the master still stands beside its game copy

    def test_rows_are_as_even_as_they_come(self):
        rows = "import stats; print([stats.rows_of(n) for n in (4, 5, 13)], stats.rows_of(5, 2))"
        told = subprocess.run([sys.executable, "-c", rows], text=True, capture_output=True, cwd=KIT, check=True).stdout
        self.assertEqual(told.strip(), "[[4], [3, 2], [4, 3, 3, 3]] [2, 2, 1]")

    def test_pictures_stand_in_a_grid_under_headings_and_captions(self):
        grid = ("Crate.glb", "Turned.glb", "Crate.glb", "Green.png", "-o")
        self.show(*grid, "grid.png", "--photo", "--columns", "2")
        wide, tall = self.size("grid.png")
        self.assertEqual(wide, 3210)  # as wide as two
        self.assertGreater(tall, 1600)  # and a second row of them
        headed = lambda page, second, last: self.show(*grid, page, "--photo", "--columns", "2", "--across", "Before", second, "--down", "a crate", last)
        headed("headed.png", "After", "the same, and a plain green")
        headed("heading.png", "Later", "the same, and a plain green")
        headed("caption.png", "After", "another, and a plain green")
        self.assertEqual(self.size("headed.png")[0], wide)
        strips = self.size("headed.png")[1] - tall  # the words get strips of their own, so that nothing lies over a picture
        self.assertGreater(strips, 0)
        left, top, right, bottom = self.apart("headed.png", "heading.png")
        self.assertTrue(left > wide / 2 and bottom < strips, (left, top, right, bottom))  # the second heading stands over the second column, above every picture
        left, top, right, bottom = self.apart("headed.png", "caption.png")
        self.assertTrue(right < wide / 2 and top > 1600 and bottom < 1600 + strips, (left, top, right, bottom))  # and the second caption between the rows, at the left
        self.show("Heavy.blend", "-o", "copies.png", "--photo", "--copies", "both", "--across", "Master", "Game")
        self.assertEqual(self.size("copies.png")[0], 3210)  # a master and its game copy are two pictures, so two headings

    def test_a_picture_in_a_grid_carries_its_own_ground_to_the_edges_of_its_place(self):
        self.show("Green.png", "Crate.glb", "-o", "row.png", "--photo")  # twice as wide as it is tall, beside a picture that is square
        _, top, _, bottom = self.green("row.png")
        self.assertTrue(top > 300 and bottom < self.size("row.png")[1] - 300, (top, bottom))  # a single row stays as it always was, with the page above and below
        self.show("Green.png", "Crate.glb", "-o", "ground.png", "--photo", "--across", "Design", "Model")
        left, top, _, bottom = self.green("ground.png")
        height = self.size("ground.png")[1]
        self.assertEqual((left, bottom), (0, height - 1))  # under headings it fills its place down to the foot
        self.assertEqual(height - top, self.size("row.png")[1])  # and up to the strip the headings stand in

    def test_a_look_dresses_the_whole_page_and_a_ground_goes_under_its_pictures(self):
        corner = lambda page: float(re.search(r"CORNER ([\d.]+)", self.read("where.py", page)).group(1))
        self.show("Crate.glb", "-o", "night.png", "--short", "--stats", "size")
        self.show("Crate.glb", "-o", "porcelain.png", "--short", "--stats", "size", "--look", "porcelain")
        self.assertLess(corner("night.png"), 0.2)  # the page itself is dark unless you say
        self.assertGreater(corner("porcelain.png"), 0.8)
        self.show("Crate.glb", "-o", "lawn.png", "--photo", "--ground", "#00e619")
        self.assertEqual(self.green("lawn.png"), (0, 0, 2399, 1599))  # the ground fills the picture from corner to corner
        seen = float(re.search(r"GREEN ([\d.]+)", self.read("where.py", "lawn.png")).group(1))
        self.assertTrue(0.5 < seen < 0.99, seen)  # with the crate standing on it
        self.assertIn("no such ground", self.show("Crate.glb", "-o", "x.png", "--ground", "meadow", ok=False))

    def test_a_row_of_low_pictures_keeps_room_for_their_names(self):
        self.picture("Banner.png", 1600, 100, (0, 230, 25))
        self.show("Crate.glb", "Turned.glb", "Banner.png", "-o", "low.png", "--photo", "--columns", "2")
        self.assertEqual(self.size("low.png"), (3210, 1600 + 10 + 165))  # the low row is as tall as a name in its corner needs

    def test_what_a_page_says_and_measures_does_not_change_with_its_look(self):
        said = {}
        for look, ground in ("night", ()), ("porcelain", ("--ground", "#00e619")):
            told = self.show("Crate.blend", "Turned.glb", "-o", f"said-{look}.png", "--for", "master", "prop", "--look", look, *ground)
            said[look] = re.sub("picture: .*", "", told)
        self.assertIn("Turned.glb: ", said["night"])
        self.assertIn("unlike the master", said["night"])
        self.assertEqual(said["night"], said["porcelain"])  # which way each faces, how far the copy is off and every grade are read the same
        self.assertEqual(self.size("said-night.png"), self.size("said-porcelain.png"))

    def test_the_ground_goes_under_every_picture_of_a_page_and_nowhere_else(self):
        self.show("Crate.glb", "-o", "lawn-page.png", "--ground", "#00e619", "--stats", "size")
        left, top, right, bottom = self.green("lawn-page.png")
        self.assertEqual((left, right), (50, 2349))  # the large picture, from one edge of the page to the other
        self.assertGreater(bottom - top, 1150 + 400)  # and on down under the sides and the closer looks, which the studio must hand over clear of its own backdrop
        told = self.read("where.py", "lawn-page.png")
        self.assertLess(float(re.search(r"CORNER ([\d.]+)", told).group(1)), 0.2)  # and the page itself keeps its own
        self.assertTrue(0.3 < float(re.search(r"GREEN ([\d.]+)", told).group(1)) < 0.98, told)

    def test_a_grade_shows_in_the_number_its_word_and_its_meter(self):
        for use in "prop", "crowd":  # two parts to draw are light work for a prop and fair for one of a crowd
            told = self.show("Crate.glb", "-o", f"graded-{use}.png", "--short", "--as-is", "--stats", "draws", "--for", use)  # as it is: a lighter copy would be made for a crowd
            self.assertIn("draw calls 2 (%s)" % ("good" if use == "prop" else "fair"), told)
        width, height = self.size("graded-prop.png")
        self.assertEqual((width, height), self.size("graded-crowd.png"))
        left, top, right, bottom = self.apart("graded-prop.png", "graded-crowd.png")
        self.assertGreater(top, height - 320)  # nothing above the numbers changes
        self.assertGreater(right, width * 0.8)  # and the mark on the meter, at the far end of the line, moves with the grade

    def test_every_grade_reads_on_its_panel(self):
        check = (
            "import looks\n"
            "light = lambda c: sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), looks.colour(c)))\n"
            "apart = lambda a, b: (max(light(a), light(b)) + 0.05) / (min(light(a), light(b)) + 0.05)\n"
            "print(min(apart(grade, look['panel']) for look in looks.LOOKS.values() for grade in look['grades']))"
        )
        least = float(subprocess.run([sys.executable, "-c", check], text=True, capture_output=True, cwd=KIT, check=True).stdout)
        self.assertGreaterEqual(least, 4.5)  # what ordinary text needs to be read

    def test_a_page_shows_the_small_pictures_it_is_asked_for(self):
        usual = self.show("Crate.glb", "-o", "usual.png", "--stats", "size")
        self.assertIn("shows every side, then beside a person, without colour, its triangles", usual)
        few = ("front", "from below", "its paint alone", "its outline")
        self.assertIn("shows front, from below, then its paint alone, its outline", self.show("Crate.glb", "-o", "few.png", "--stats", "size", "--shots", *few))
        self.assertEqual(self.size("few.png")[0], self.size("usual.png")[0])
        self.assertEqual(self.size("few.png")[1] - self.size("usual.png")[1], 471 - 278)  # two places alone stand as large as closer looks, where six stand small
        self.show("Crate.glb", "-o", "other.png", "--stats", "size", "--shots", "front", "from below", "its paint alone", "which way its faces point")
        left, top, right, bottom = self.apart("few.png", "other.png")
        self.assertGreater(left, 700)  # only the second closer look differs: the crate's outline in one, its faces in the other
        # A look shows the same whatever else is asked for and in whatever order: beside a person the crate wears its own colours,
        # though its triangles were asked for first.
        self.show("Crate.glb", "-o", "wire-first.png", "--stats", "size", "--shots", "front", "its triangles", "beside a person")
        self.show("Crate.glb", "-o", "outline-first.png", "--stats", "size", "--shots", "front", "its outline", "beside a person")
        left, top, right, bottom = self.apart("wire-first.png", "outline-first.png")
        self.assertLess(right, 820)  # so only the first closer look differs
        # And its bare form is the same after its paint alone was taken, which changes what it is made of.
        self.show("Crate.glb", "-o", "paint-first.png", "--stats", "size", "--shots", "front", "its paint alone", "without colour")
        self.show("Crate.glb", "-o", "depth-first.png", "--stats", "size", "--shots", "front", "how deep it is", "without colour")
        left, top, right, bottom = self.apart("paint-first.png", "depth-first.png")
        self.assertLess(right, 820)
        every = self.show("Crate.glb", "-o", "every.png", "--stats", "size", "--shots", "front", "left side", "back", "back corner", "right side", "from above",
                          "front left corner", "front right corner", "back left corner", "from below", "looking up at it", "looking down on it", "underneath",
                          "beside a person", "without colour", "its triangles", "its paint alone", "which way its faces point", "how its texture is laid out",
                          "its outline", "how deep it is", "its separate pieces")
        self.assertIn("then beside a person, without colour, its triangles, its paint alone, which way its faces point, how its texture is laid out, its outline, "
                      "how deep it is, its separate pieces", every)
        self.assertGreater(self.size("every.png")[1], self.size("usual.png")[1] + 900)  # two more rows of sides and two more rows of closer looks
        self.assertIn("shows front, then moving", self.show("Hopper.glb", "-o", "hop.png", "--stats", "size", "--shots", "front", "moving"))
        still = self.show("Crate.glb", "-o", "still.png", "--stats", "size", "--shots", "front", "moving")  # nothing moves it
        self.assertIn("moving is left out", still)
        self.assertIn("shows front\n", still)
        # With nothing left to show, it says so and makes no page.
        self.assertIn("no movement that every model here has", self.show("Green.png", "Crate.glb", "-o", "none.png", "--shots", "moving", ok=False))
        self.assertFalse((self.work / "none.png").exists())
        # Every place for the camera on a page is drawn at one size, also one that stands in a row of its own.
        self.show("Crate.glb", "-o", "mixed.png", "--stats", "size", "--shots", "front", "back", "left side", "right side", "its outline", "from above")
        self.assertEqual(self.size("mixed.png")[1] - self.size("usual.png")[1], 278 + 10)  # one more row of small ones, and the seam above it
        self.assertIn("no such picture", self.show("Crate.glb", "-o", "x.png", "--shots", "sideways", ok=False))
        self.assertIn("leave out", self.show("Crate.glb", "-o", "x.png", "--short", "--shots", "front", ok=False))

    def test_small_pictures_come_in_the_order_asked_and_show_what_they_are_named_for(self):
        # In the order asked, whichever kind comes first.
        first = self.show("Signs.glb", "-o", "look-first.png", "--stats", "size", "--shots", "its outline", "front", "back")
        self.assertIn("shows its outline, then front, back", first)
        self.assertIn("shows front, back, then its outline", self.show("Signs.glb", "-o", "look-last.png", "--stats", "size", "--shots", "front", "back", "its outline"))
        self.assertEqual(self.size("look-first.png"), self.size("look-last.png"))
        left, top, right, bottom = self.apart("look-first.png", "look-last.png")
        self.assertLess(right, 1600)  # one closer look and two sides, each a third of the page wide, so the last third is the same in both
        self.assertGreater(bottom - top, 600)  # the two rows have changed places, so the pages differ down both of them
        # The block's underside is magenta and nothing else of it is, so only a camera below it shows any.
        for place, below in ("underneath", True), ("from below", True), ("looking up at it", True), ("from above", False), ("looking down on it", False), ("front", False):
            self.show("Signs.glb", "-o", "place.png", "--stats", "size", "--shots", place)
            self.assertEqual(self.magenta("place.png") > 500, below, place)
        # One closer look alone fills the first of three places under the portrait. Where it lies is read off two pages that differ only in it.
        self.show("Signs.glb", "-o", "deep.png", "--stats", "size", "--shots", "how deep it is")
        self.show("Signs.glb", "-o", "pieces.png", "--stats", "size", "--shots", "its separate pieces")
        left, top, right, bottom = self.apart("deep.png", "pieces.png")
        self.assertLess(left, 120)  # the two pages first differ in the letters of the look's name, in the corner of the first place
        x, y = 50, top - 21  # where that place begins: at the page's edge, and above its name by the name's own margin
        # From the front the small block stands nearer than the big one, low in the middle: it is drawn stronger, which in this look is lighter.
        near, far = self.inside("deep.png", x + 350, y + 380, x + 410, y + 430), self.inside("deep.png", x + 350, y + 70, x + 410, y + 120)
        self.assertGreater(sum(near[:3]) - sum(far[:3]), 0.45)
        # Two pieces, two colours: the big block the first of them and the small one the second, by their names.
        *_, red, blue = self.inside("pieces.png", x, y, x + 760, y + 471)
        self.assertGreater(red, 0.05)
        self.assertGreater(blue, 0.01)
        *_, red, blue = self.inside("deep.png", x, y, x + 760, y + 471)
        self.assertEqual((red, blue), (0.0, 0.0))  # and neither colour belongs to the picture of depth
        # An outline is drawn in whatever stands out on the ground under it: light on this look's dark ground, dark on a light one.
        self.show("Signs.glb", "-o", "outline.png", "--stats", "size", "--shots", "its outline")
        self.show("Signs.glb", "-o", "outline-light.png", "--stats", "size", "--shots", "its outline", "--ground", "porcelain")
        middle = x + 330, y + 200, x + 430, y + 300
        self.assertGreater(sum(self.inside("outline.png", *middle)[:3]), 2.4)
        self.assertLess(sum(self.inside("outline-light.png", *middle)[:3]), 0.6)
        self.assertIn("asked for twice", self.show("Signs.glb", "-o", "x.png", "--shots", "front", "front", ok=False))

    def test_each_look_starts_from_the_model_as_it_came(self):
        # Four looks change what a model is made of. Its paint is its paint after two of them too, though it comes third.
        self.show("Signs.glb", "-o", "paint-third.png", "--stats", "size", "--shots", "how deep it is", "its separate pieces", "its paint alone")
        self.show("Signs.glb", "-o", "paint-alone.png", "--stats", "size", "--shots", "which way its faces point", "how its texture is laid out", "its paint alone")
        left, top, right, bottom = self.apart("paint-third.png", "paint-alone.png")
        self.assertLess(right, 1590)  # only the first two places differ
        # And so it is on a model that nobody gave a material.
        self.show("Bare.glb", "-o", "bare-second.png", "--stats", "size", "--shots", "how deep it is", "its paint alone")
        self.show("Bare.glb", "-o", "bare-alone.png", "--stats", "size", "--shots", "which way its faces point", "its paint alone")
        left, top, right, bottom = self.apart("bare-second.png", "bare-alone.png")
        self.assertLess(right, 820)
        # Its pieces have the same colours whatever was taken before them.
        self.show("Signs.glb", "-o", "pieces-first.png", "--stats", "size", "--shots", "its separate pieces")
        self.show("Signs.glb", "-o", "pieces-second.png", "--stats", "size", "--shots", "beside a person", "its separate pieces")
        y = self.apart("pieces-first.png", "pieces-second.png")[1] - 21
        for one, other in zip(self.inside("pieces-first.png", 50, y, 810, y + 471), self.inside("pieces-second.png", 820, y, 1580, y + 471)):
            self.assertAlmostEqual(one, other, delta=0.01)

    def test_a_standing_figure_shows_how_deep_it_is(self):
        self.show("Tall.glb", "-o", "tall.png", "--stats", "size", "--shots", "how deep it is")
        self.show("Tall.glb", "-o", "tall-outline.png", "--stats", "size", "--shots", "its outline")
        x, y = 50, self.apart("tall.png", "tall-outline.png")[1] - 21
        held, body = self.inside("tall.png", x + 372, y + 245, x + 388, y + 275), self.inside("tall.png", x + 372, y + 90, x + 388, y + 120)
        self.assertGreater(sum(held[:3]) - sum(body[:3]), 0.5)  # what it holds out in front of it is drawn clearly nearer than its body
        self.show("Long.glb", "-o", "long.png", "--stats", "size", "--shots", "how deep it is")
        self.show("Long.glb", "-o", "long-outline.png", "--stats", "size", "--shots", "its outline")
        y = self.apart("long.png", "long-outline.png")[1] - 21
        lower, upper = self.inside("long.png", x + 372, y + 330, x + 388, y + 360), self.inside("long.png", x + 372, y + 130, x + 388, y + 160)
        self.assertGreater(sum(lower[:3]) - sum(upper[:3]), 0.1)  # both stand before its middle by more than it is wide, and still one is nearer

    def test_a_close_look_ends_where_its_picture_ends(self):
        told = self.show("Dense.glb", "-o", "dense.png", "--as-is", "--stats", "size", "--shots", "its triangles")
        self.assertIn("shows its triangles, close up", told)
        self.show("Dense.glb", "-o", "dense-outline.png", "--as-is", "--stats", "size", "--shots", "its outline")
        left, top, right, bottom = self.apart("dense.png", "dense-outline.png")
        x, y = 50, top - 21  # where the one small picture begins, as in the test of what small pictures show
        # Seen from close the ball fills its picture and is cut at the edge. Above it, beside its name, is the dark ground and not its lines drawn on upward.
        self.assertLess(sum(self.inside("dense.png", x + 480, y + 8, x + 740, y + 40)[:3]), 0.45)
        self.assertGreater(sum(self.inside("dense.png", x + 300, y + 200, x + 460, y + 330)[:3]), 0.9)  # and in its middle are the triangles

    def test_models_side_by_side_are_seen_from_the_same_closeness(self):
        # The line about what a page shows speaks of its first model. By itself the crate's twelve triangles are shown whole.
        self.assertIn("shows its triangles\n", self.show("Crate.glb", "-o", "alone.png", "--as-is", "--stats", "size", "--shots", "its triangles"))
        # Beside a ball of 81,920 triangles it is shown from as near as the ball needs, so that the two can be compared.
        pair = self.show("Crate.glb", "Dense.glb", "-o", "pair.png", "--as-is", "--stats", "size", "--shots", "its triangles", "--for", "prop", "prop")
        self.assertIn("shows its triangles, close up\n", pair)
        # And there is something to compare: the camera is aimed at a corner it can see, so edges of the crate's few triangles cross its picture.
        self.show("Crate.glb", "Dense.glb", "-o", "pair-outline.png", "--as-is", "--stats", "size", "--shots", "its outline", "--for", "prop", "prop")
        y = self.apart("pair.png", "pair-outline.png")[1] - 21
        wide = (self.size("pair.png")[0] - 100 - 40) // 2  # two columns between the page's edges, with the gap between them
        third = (wide - 20) // 3
        low = y + round(third * 0.74 * 0.85)  # a row low on the crate's sides
        self.assertGreaterEqual(self.crossed("pair.png", 50 + third // 5, low - 1, 50 + third * 4 // 5, low + 1), 3)  # an edge of the crate and a diagonal on either side of it

    def test_a_cut_out_picture_stands_on_the_ground(self):
        self.picture("Cutout.png", 400, 300, (230, 230, 230, 0))  # nothing in it covers anything
        self.show("Cutout.png", "-o", "cut.png", "--photo", "--ground", "#e60019")
        corner = float(re.search(r"CORNER ([\d.]+)", self.read("where.py", "cut.png")).group(1))
        self.assertTrue(0.25 < corner < 0.45, corner)  # the red ground shows through it, where it used to be laid on white

    def test_a_side_can_be_the_large_picture_to_hold_beside_a_drawing_of_it(self):
        self.show("Crate.glb", "Crate.glb", "-o", "sides.png", "--photo", "--big", "front", "back")
        self.assertIn("FOUND blue|red", self.read("halves.py", "sides.png"))  # the crate's front is blue and the rest of it red
        self.show("Crate.glb", "Crate.glb", "-o", "usual.png", "--photo")
        self.assertIn("FOUND neither|neither", self.read("halves.py", "usual.png"))  # the studio shows it from a corner, with both
        self.assertIn("a flat picture has no front", self.show("Green.png", "-o", "x.png", "--photo", "--big", "front", ok=False))
        self.assertIn("The sides are: front, left side, back", self.show("Crate.glb", "-o", "x.png", "--photo", "--big", "top", ok=False))

    def test_mistakes_are_named(self):
        for options in ("--copies", "both"), ("--all",):
            self.assertIn("separate portraits", self.show("Crate.glb", "-o", "x.png", *options, "--big", "Green.png", ok=False))
        self.assertIn("Leave --names out", self.show("Crate.glb", "-o", "x.png", "--copies", "both", "--names", "One", ok=False))
        self.assertIn("no such file", self.show("Missing.glb", "-o", "x.png", ok=False))
        self.assertIn("up to 6 of triangles", self.show("Crate.glb", "-o", "x.png", "--stats", "beauty", ok=False))
        self.assertIn("go with --photo", self.show("Crate.glb", "-o", "x.png", "--across", "One", ok=False))
        self.assertIn("2 entries for 1 columns", self.show("Crate.glb", "-o", "x.png", "--photo", "--across", "One", "Two", ok=False))
        self.assertIn("2 entries for 1 rows", self.show("Crate.glb", "Turned.glb", "-o", "x.png", "--photo", "--down", "One", "Two", ok=False))
        self.assertIn("1 or more", self.show("Crate.glb", "-o", "x.png", "--columns", "0", ok=False))
        self.assertFalse((self.work / "x.png").exists())


if __name__ == "__main__":
    unittest.main()
