"""Runs look.py the way a maker would and checks what it calls unfinished, against models that are known to lack something."""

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
from unittest.mock import patch

from test_tools_facts import png

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"


class Finished(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def look(self, *args, code, facts=True):
        """facts: ask for words alone. A picture comes out small, because without graphics hardware its size is what takes the time."""
        small = [] if str(args[0]).endswith(".png") or {"--to-paint", "--width"}.intersection(map(str, args)) else ["--width", "800"]
        done = subprocess.run([sys.executable, KIT / "look.py", *args, *(["--facts"] if facts else small)], text=True, capture_output=True, cwd=self.work, timeout=600)
        told = done.stdout + done.stderr
        self.assertEqual(done.returncode, code, told)
        return told

    def test_a_bare_model_is_not_finished(self):
        told = self.look("Light.glb", code=1)
        self.assertIn("NOT FINISHED. 2 things left", told)
        self.assertIn("MOVEMENT.", told)
        self.assertIn("PAINT.", told)

    def test_leaving_something_out_takes_a_reason_and_is_passed_on(self):
        self.assertIn("say why", self.look("Light.glb", "--meant", "still", code=2))
        told = self.look("Light.glb", "--meant", "still=they want a statue", "--meant", "plain=their picture is one grey", code=0)
        self.assertIn("so tell them: movement, because they want a statue", told)
        self.assertIn("so tell them: paint, because their picture is one grey", told)

    def test_no_reason_excuses_a_file_too_heavy_for_a_game(self):
        told = self.look("Heavy.glb", "--meant", "still=they want a statue", "--meant", "plain=their picture is one grey", "--meant", "pieces=it falls apart", code=1)
        self.assertIn("NOT FINISHED. 1 thing left", told)
        self.assertIn("GAME FILE. This is still the heavy original.", told)

    def test_a_picture_in_place_of_a_normal_map_is_caught(self):
        self.assertIn("RELIEF. Grey wears an ordinary picture", self.look("Bumped.glb", code=1))
        self.assertNotIn("RELIEF", self.look("Dented.glb", code=1))

    def test_the_design_stands_beside_the_model_unasked(self):
        build = self.work / "build"
        build.mkdir()
        drawing = shutil.copy(self.work / "Three views.png", build / "some name.png")
        os.utime(drawing, (1e9, 1e9))  # there before anything was built
        for name in ("Sides.glb", "Sides.blend"):
            shutil.copy(self.work / name, build)
        told = self.look("build/Sides.glb", "-o", "build/sheet.png", "--width", "1200", code=1, facts=False)  # in a smaller one, where red meets blue it's purple
        self.assertIn("the design, some name.png (the oldest picture here", told)
        self.assertIn("as the camera in Sides.blend sees it", told)
        # From the front and its right it shows red. Bare shapes have no colour. Its camera stands on the blue side. Turned, it shows some of the red and some of the green.
        self.assertEqual(self.colours(build / "sheet.png", 6), [
            "All of it: red", "All of it, without its paint:", "The design: yellow", "As built: blue", "Turned 20° one way: blue red", "Turned 20° the other way: blue green"])
        self.assertNotIn("the design", self.look("build/Sides.glb", "--beside", "none", "-o", "build/sheet.png", code=1, facts=False))
        os.remove(drawing)
        os.utime(build / "sheet.png", (1e9, 1e9))  # what these commands drew is no design
        self.assertNotIn("the design", self.look("build/Sides.glb", "-o", "build/again.png", code=1, facts=False))
        self.assertIn("Name the design it was built from", self.look("build/sheet.png", code=1, facts=False))

    def colours(self, sheet, many):
        return [line[6:] for line in self.read(sheet, many) if line.startswith("FOUND")]

    def read(self, sheet, many):
        return subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "row.py", sheet, str(many)], encoding="utf-8", capture_output=True, timeout=600).stdout.splitlines()

    def test_a_design_comes_with_the_words_for_drawing_its_other_sides(self):
        told = self.look("Three views.png", code=0, facts=False)
        self.assertIn("draw its other sides from Three views.png", told)
        self.assertIn("from the front, from its left side and from the back", told)

    def test_the_bare_model_is_measured_against_its_drawn_sides(self):
        # Its head large and from its left, all of it, and its three sides. Drawn on green, the painted model in its colours, and bare ones with none but the red outline.
        for name, drawn, ground, seen, turned in (
            ("Beast", "row.png", "green", ("blue red", "blue red", "blue red"), ["with that outline"] * 3),
            # Whichever way it faces and wherever the sides are. Its drawn head takes the place of the painted one.
            ("Turned", "column.png", "green yellow", ("purple", "blue green", "blue red"), [f"{side} in the file" for side in ("Left", "Back", "Right")]),
        ):
            with self.subTest(model=name):
                place = self.work / ("against " + name)
                place.mkdir()
                shutil.copy(self.work / drawn, place / "turnaround v2.png")  # whatever it's called
                shutil.copy(self.work / (name + ".glb"), place)
                told = self.look(place / (name + ".glb"), "-o", place / "look.png", "--width", "1200", code=1, facts=False)
                self.assertRegex(told, r"left side (9\d|100)% the same")
                found = told.split("worth a look at why:\n")[1].split("\nview:")[0].splitlines()
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"from the front, (19|20)(\.\d)? cm too narrow toward its left, 0% to 3[89]% of the way up")
                painted = [line for name, colours in zip(("Its head", "From its left", "Between front and left"), seen) for line in (f"{name}: {colours}", f"{name}, without its paint:")]
                sides = [line for name, built in zip(("Front", "Left side", "Back"), turned) for line in (f"{name}, as drawn: {ground}", f"{name}, As built, {built}: red")]
                self.assertEqual(self.colours(place / "look.png", 12), painted + sides)

    def test_light_that_covers_nothing_is_seen(self):
        for model, engine in ("Flame", "auto"), ("Flame", "cpu"), ("Borrowed", "eevee"):
            with self.subTest(model=model, engine=engine):
                self.look(f"{model}.blend", "--beside", "none", "--engine", engine, "-o", "flame-look.png", code=1, facts=False)
                self.assertEqual(self.colours(self.work / "flame-look.png", 1), ["All of it: blue yellow"])

    def test_a_face_in_pieces_is_shown_whole_and_alone(self):
        self.look("Pieces.glb", "--beside", "none", "-o", "pieces-look.png", "--width", "1200", code=1, facts=False)
        # From its left the other one would stand in the way.
        self.assertEqual(self.colours(self.work / "pieces-look.png", 3)[::2], ["Its head: blue yellow", "From its left: blue yellow"])

    def test_a_comparison_hides_nothing_of_anybody(self):
        self.look("Hidden.glb", *["Beast.glb"] * 5, "--as", "flat", "-o", "six.png", code=1, facts=False)
        read = self.read(self.work / "six.png", 48)
        seen = dict(line[5:].split(": ") for line in reversed(read) if line.startswith("DOTS"))  # the first of each name stays
        share, uneven = map(float, seen["1. Hidden.glb, Front"].split())
        self.assertGreater(share, 0.3)
        self.assertLess(uneven, 0.01)  # no line of the ruler runs over its panel
        found = [line[6:] for line in read if line.startswith("FOUND")]
        self.assertEqual(found[:8], ["1. Hidden.glb, " + line for line in ("Front:", "Left:", "Back:", "Right:", "Front-left, above: red", "Back-right, above: red", "Top: red", "Under:")])
        self.assertEqual(len(found), 48)
        self.look("Beast.glb", "Turned.glb", "--near", "Head", "--width", "1200", "-o", "heads.png", code=1, facts=False)
        self.assertEqual([line.split(": ")[1] for line in self.colours(self.work / "heads.png", 10)], ["blue red"] * 10)

    def test_a_guide_keeps_what_the_model_stood_before(self):
        self.look("Hidden.glb", "--view", "front", "--as", "flat", "-o", "guide.png", code=0, facts=False)
        self.look("Hidden.glb", "--view", "guide.png", "-o", "again.png", code=0, facts=False)
        first, again = (self.read_ground(self.work / name) for name in ("guide.png", "again.png"))
        self.assertEqual(first, again)
        self.assertEqual(first, "#26313a")  # both others are on it

    def read_ground(self, path):
        with patch.object(sys, "path", [str(KIT), *sys.path]):
            import look

            return look.read_camera(path)["ground"]

    def test_bare_leaves_only_pictures_and_their_names(self):
        sides = "Front", "Left", "Back", "Right"
        self.look("Beast.glb", "--bare", "--beside", "none", "--sides", "none", "-o", "bare.png", code=1, facts=False)
        names = [line.split(":")[0] for line in self.colours(self.work / "bare.png", 99)]
        self.assertEqual(names, ["Its head", "Its head, without its paint", "From its left", "From its left, without its paint", *sides, *(f"{side}, without its paint" for side in sides),
                                 "Front-left, above", "Back-right, above", "Top, front to the left", "Under"])
        self.assertIn("one bare picture already", self.look("Beast.glb", "--bare", "--view", "front", code=2, facts=False))

    def test_a_drawing_wider_than_the_model_counts_whole(self):
        told = self.look("Beast.glb", "--sides", "broad.png", "-o", "broad-look.png", code=1, facts=False)
        self.assertLess(int(re.search(r"left side (\d+)% the same", told)[1]), 60)  # 52% as drawn
        short = [float(cm) for cm in re.findall(r"from the left side, ([\d.]+) cm too narrow toward its (?:front|back), [01]% to 7\d% of the way up", told)]
        self.assertAlmostEqual(sum(short), 120, delta=6, msg=told)  # drawn 2.4 m long and built 1.2 m

    def test_drawings_that_lie_there_by_chance(self):
        place = self.work / "shelf"
        place.mkdir()
        for name in ("Sides.glb", "Beast.glb"):
            shutil.copy(self.work / name, place)
        (place / "broken.png").write_bytes(b"not a picture at all, however it's called")
        shutil.copy(self.work / "row.png", place / "Beast turnaround.png")
        for name in ("broken.png", "Beast turnaround.png"):
            os.utime(place / name, (1e9, 1e9))
        told = self.look(place / "Sides.glb", "-o", place / "look.png", code=1, facts=False)
        self.assertNotIn("turnaround", told)  # it's called after another model
        self.assertIn("the same. Furthest off", self.look(place / "Beast.glb", "-o", place / "look.png", code=1, facts=False))
        os.rename(place / "Beast turnaround.png", place / "turnaround.png")
        told = self.look(place / "Sides.glb", "-o", place / "look.png", code=1, facts=False)
        self.assertIn("so it's taken for a drawing of something else", told)
        self.assertNotIn("the design", told)

    def test_what_somebody_names_is_used_or_refused(self):
        told = self.look("Beast.glb", "--near", "Head", "--beside", "row.png", "--crop", "0,0,200,300", "-o", "near.png", code=1, facts=False)
        self.assertIn("top row: the design, row.png", told)
        self.assertIn("crop", self.look("Beast.glb", "--near", "Head", "--beside", "row.png", "--crop", "900,0,200,300", "-o", "near.png", code=1, facts=False))
        self.assertIn("no other view or style", self.look("Beast.glb", "--sides", "row.png", "--as", "clay", code=2, facts=False))
        self.assertIn("lies flat", self.look("Rug.glb", "--sides", "row.png", "-o", "rug.png", code=1, facts=False))

    def test_inspection_checks_eevee_and_retries_a_failure_with_cycles(self):
        start = subprocess.Popen

        def graphics(command, **options):
            at = command.index("-P")
            options["env"].update(KIT=str(KIT), FAIL_EEVEE=fail)
            return start([*command[:at], "-P", HERE / "film" / "graphics.py", *command[at:]], **options)

        with patch.object(sys, "path", [str(KIT), *sys.path]):
            import look

            for fail, note in (("no", "part of the model was missing"), ("yes", "retried with Cycles"), ("crash", "retried on the CPU"),
                               ("none", "drawing on the processor"), ("both", "the camera is missing"), ("black", "BLENDER_EEVEE")):
                with self.subTest(fail=fail), tempfile.TemporaryDirectory() as folder, patch.object(subprocess, "Popen", graphics):
                    args = look.parse([str(self.work / "Light.glb"), "--view", "front", "--width", "800", "--beside", "none"])
                    if fail == "both":
                        with self.assertRaisesRegex(RuntimeError, note):
                            look.run_blender(args, Path(folder), "scene.py")
                        continue
                    if fail == "none":
                        args = look.parse([str(self.work / name) for name in ("Light.glb", "Beast.glb")] + ["--width", "800", "--beside", "none"])
                    told = look.run_blender(args, Path(folder), "scene.py")
                    self.assertIn(note, told)
                    if fail == "none":
                        self.assertEqual(told.count(note), 1)
                    if fail == "black":
                        self.assertNotIn("retried", told)
                    self.assertTrue(Path(folder, "sheet.png").is_file())

    def test_the_paint_guide_keeps_the_requested_engine(self):
        with patch.object(sys, "path", [str(KIT), *sys.path]):
            import look

            with patch.object(look, "inspect", wraps=look.inspect) as jobs, patch("builtins.print"):
                result = look.main([str(self.work / "Light.glb"), "--engine", "cpu", "--as", "clay", "--width", "800",
                                    "--beside", "none", "-o", str(self.work / "cpu.png")])
            self.assertEqual(result, 1)  # a model without paint is unfinished
            self.assertEqual([(call.args[0].to_paint, call.args[0].engine) for call in jobs.call_args_list], [(False, "cpu"), (True, "cpu")])
            self.assertTrue((self.work / "Light-plain.png").is_file())

    def test_the_photograph_takes_the_place_of_nothing_somebody_made(self):
        place = self.work / "photographed"
        place.mkdir()
        shutil.copy(self.work / "Light.glb", place)
        theirs = Path(shutil.copy(self.work / "Three views.png", place / "Light-plain.png"))
        before = theirs.read_bytes()
        self.look(place / "Light.glb", code=1)
        self.assertEqual(len(list(place.iterdir())), 2)  # the numbers alone write nothing
        for _ in range(2):  # its own earlier one it does replace
            self.assertIn("Light-plain-2.png", self.look(place / "Light.glb", "--beside", "none", "-o", "light-look.png", code=1, facts=False))
        self.assertEqual(theirs.read_bytes(), before)
        self.assertEqual(sorted(path.name for path in place.iterdir()), ["Light-plain-2.png", "Light-plain.png", "Light.glb"])
        painted = place / "Light-plain-2.png"
        data = painted.read_bytes()
        painted.write_bytes(data[:60] + bytes([data[60] ^ 1]) + data[61:])  # by a program that keeps the notes in a picture
        kept = painted.read_bytes()
        self.assertIn("Light-plain-3.png", self.look(place / "Light.glb", "--beside", "none", "-o", "light-look.png", code=1, facts=False))
        self.assertEqual(painted.read_bytes(), kept)

    @unittest.skipIf(os.name == "nt" or getattr(os, "geteuid", lambda: 1)() == 0, "nothing is closed to them")
    def test_a_folder_nobody_may_write_in_still_gets_its_report(self):
        place = self.work / "closed"
        place.mkdir()
        shutil.copy(self.work / "Light.glb", place)
        place.chmod(0o555)
        self.addCleanup(place.chmod, 0o755)
        told = self.look(place / "Light.glb", "-o", "closed.png", code=1, facts=False)
        self.assertIn("Photograph it with --to-paint", told)
        self.assertIn("picture: ", told)

    def test_clay_keeps_what_a_picture_cuts_out(self):
        for style in ("flat", "clay"):
            self.look("Leaf.glb", "--view", "front", "--as", style, "-o", f"leaf-{style}.png", code=0, facts=False)
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "covered.py", self.work / "leaf-flat.png", self.work / "leaf-clay.png"], text=True, capture_output=True, timeout=600)
        flat, clay = (float(line.split()[1]) for line in done.stdout.splitlines() if line.startswith("COVERED"))
        self.assertAlmostEqual(flat, clay, delta=0.02)
        self.assertLess(clay, 0.5)

    def test_a_lost_picture_is_not_finished_whatever_else_is_meant(self):
        self.assertIn("PICTURES. lost.png can't be found", self.look("Lost.blend", "--meant", "still=they want a statue", "--meant", "plain=their picture is one grey", code=1))


class Part(unittest.TestCase):
    """Run through the public command and check what Blender can read back from each column."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        cls.blender(cls.work)

    @classmethod
    def blender(cls, folder):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "parts.py", folder], capture_output=True, text=True, timeout=600)
        if done.returncode:
            raise AssertionError(done.stdout + done.stderr)
        return [json.loads(line[5:]) for line in done.stdout.splitlines() if line.startswith("PAIR ")]

    def look(self, model, part, *args, code=0):
        folder = self.work / self._testMethodName
        done = subprocess.run([sys.executable, KIT / "look.py", model, "--part", part, "--width", "800", "-o", folder, *args],
                              cwd=self.work, text=True, capture_output=True, timeout=600)
        told = done.stdout + done.stderr
        self.assertEqual(done.returncode, code, told)
        self.assertNotIn("Traceback", told)
        if code:
            return told
        self.assertNotIn("NOT FINISHED", told)
        self.assertIn("unseen", told)
        self.assertIn(f"index: {folder / 'part.json'}", told)
        index = json.loads((folder / "part.json").read_text(encoding="utf-8"))
        self.assertEqual(index["columns"], ["alone", "in_place"])
        self.assertCountEqual([page["file"] for page in index["pictures"]], [path.name for path in folder.glob("*.png")])
        for page in index["pictures"]:
            path = folder / page["file"]
            self.assertIn(f"picture: {path}", told)
            data = path.read_bytes()
            self.assertEqual(struct.unpack(">II", data[16:24]), tuple(page["size"]))
            self.assertEqual(page["size"][0], 800)
            self.assertIn(b"game-assets", data[-70:])
        return index, [row for page in index["pictures"] for row in page["rows"]], folder

    def test_hair_in_inventory(self):
        done = subprocess.run([sys.executable, KIT / "look.py", "Fur.blend", "--seams"], cwd=self.work, text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr)
        graph = json.loads(done.stdout)
        self.assertEqual({p["name"] for p in graph["parts"]}, {"Skin", "Coat"})
        self.assertEqual(len(graph["seams"]), 1)
        self.assertIn("Coat", " ".join(graph["notes"]))

    def stretch(self, model, name, *args):
        index, rows, folder = self.look(model, "material:Ear", "--reach", ".5", "--only", name, *args)
        self.assertEqual(index["triangles"], 10)
        self.assertEqual(index["reach_m"], .5)
        self.assertIn("in_place", index["unseen_percent"])
        self.assertLess(max(row["width_m"] for row in rows), 6)
        self.assertTrue(any(name in row["labels"] for row in rows))
        pairs = self.blender(folder)
        local = [p["blue"] for p in pairs if p["view"].startswith("Patch")]
        across = [p["blue"] for p in pairs if p["view"].startswith("Across")]
        self.assertTrue(local and len(local) == len(across))
        self.assertGreater(max(local), .003)
        self.assertGreater(max(across), .003)
        # A longer stretch needs a wider frame. Compare the projected blue area in square metres across the two scales.
        patch = [row["width_m"] for row in rows if row["view"].startswith("Patch")]
        wide = [row["width_m"] for row in rows if row["view"].startswith("Across")]
        self.assertTrue(all(b > a for a, b in zip(patch, wide)))
        self.assertGreater(sum(b * w**2 for b, w in zip(across, wide)), sum(b * w**2 for b, w in zip(local, patch)))
        return index, rows

    def test_frame_follows_a_one_sided_stretch(self):
        # The extra surface is all to the right of Seed. With a fixed centre the opposite side stays empty.
        _, _, folder = self.look("Chain.blend", "Seed", "--only", "Link", "--colour", "Link=#2288ff", "--reach", ".45")
        pairs = [p for p in self.blender(folder) if p["bounds"]]
        self.assertEqual(len(pairs), 4)
        for pair in pairs:
            bounds = pair["bounds"]
            x, y, right, bottom = bounds["both"]
            self.assertGreater(max(right - x, bottom - y), .85, pair)
            self.assertLess(max(abs(1 - x - right), abs(1 - y - bottom)), .03, pair)
            self.assertTrue(all(abs(a - b) < .015 for a, b in zip(bounds["clay"], bounds["outline"])), pair)

    def test_local_skin(self):
        index, rows = self.stretch("Skin.blend", "Skin", "--colour", "Skin=#2288ff", "--join", "Skin")
        self.assertTrue(index["contact_found"])
        self.assertTrue(any(row["neighbour"] == "Skin" for row in rows))

    def test_local_curves(self):
        index, _ = self.stretch("Fur.blend", "Coat", "--colour", "Coat=#2288ff")
        self.assertIn("Coat", " ".join(index["notes"]))
        self.assertGreater(index["unseen_percent"]["in_place"], 0)
        self.assertTrue(index["unseen_points_m"]["in_place"])
        for x, y, z in index["unseen_points_m"]["in_place"]:
            self.assertTrue(abs(x) <= .251 and abs(y) <= .401 and 0 <= z <= .891)

    def test_beyond_reach(self):
        self.assertIn("outside --reach", self.look("Chain.blend", "Seed", "--join", "End", "--reach", ".2", code=1))
        self.assertIn("--reach", self.look("Chain.blend", "Seed", "--reach", "nan", code=2))
        index, rows, _ = self.look("Chain.blend", "Seed", "--only", "End", "--reach", ".2")
        self.assertIn("Across omitted", " ".join(index["notes"]))
        self.assertFalse(any(row["across"] for row in rows))
        self.assertFalse(next(p for p in index["parts"] if p["name"] == "End")["in_patch"])

    def test_within_contact_tolerance_but_outside_patch(self):
        # Link touches End. Nearly is .002 m off Loose, close enough for the graph and outside even the wider view.
        index, rows, _ = self.look("Chain.blend", "Middle", "--group", "Middle", "End", "Loose", "--reach", ".0001")
        nearly = next(p for p in index["parts"] if p["name"] == "Nearly")
        self.assertEqual(nearly["distance"], 1)
        self.assertFalse(nearly["across"])
        self.assertIn("Nearly", " ".join(index["notes"]))
        self.assertEqual({row["neighbour"] for row in rows if row["neighbour"]}, {"Link"})

    def test_local_strips(self):
        self.stretch("Strips.blend", "Strips", "--colour", "Strips=#2288ff")

    def test_local_scales(self):
        self.stretch("Scales.blend", "Scales", "--group", "Scales", "Scale*", "--colour", "Scales=#2288ff")

    def test_inside_another(self):
        index, rows, folder = self.look("Closed.blend", "secret")
        self.assertEqual(index["style"], "clay")
        self.assertEqual(index["part"], "Secret")
        self.assertEqual(index["unseen_percent"]["in_place"], 100)
        self.assertLess(index["unseen_percent"]["alone"], 0.5)
        self.assertEqual({row["up"] for row in rows if abs(row["up"]) == 90}, {-90, 90})
        self.assertEqual({row["around"] for row in rows if row["up"] == 0}, {0, 90, 180, 270})
        self.assertTrue(all(row["visible_percent"] == 0 and row["neighbour"] is None for row in rows))
        self.assertTrue(any(row["width_m"] > 3 for row in rows))
        pairs = self.blender(folder)
        self.assertEqual(len(rows), len(pairs))
        for pair in pairs:
            wide = pair["view"].startswith("Whole")
            self.assertGreater(pair["spread"], 0.01 if wide else 0.025, pair)
            self.assertGreater(pair["gold"], 150 if wide else 400, pair)
            self.assertGreater(pair["blue"], 0.25 if wide else 0.9, pair)
            self.assertEqual(pair["red"], 0, pair)

    def test_seams_without_pictures(self):
        for args in ([], ["--part", "Seed"]):
            done = subprocess.run([sys.executable, KIT / "look.py", "Chain.blend", "--seams", *args], cwd=self.work, text=True, capture_output=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr)
            graph = json.loads(done.stdout)
            names = {p["id"]: p["name"] for p in graph["parts"]}
            self.assertCountEqual([sorted([names[a], names[b]]) for a, b in graph["seams"]], [["Link", "Seed"], ["End", "Link"], ["Loose", "Nearly"]])
            if args:
                self.assertEqual({p["name"]: p["distance"] for p in graph["parts"]}, dict(Seed=0, Link=1, End=2, Loose=None, Nearly=None))

    def test_one_neighbour_across_several_objects(self):
        for members in ([], ["strand_*"], ["collection:Locks"], ["parent:Ribbon"], ["strand_1", "strand_2"], ["@4", "object:strand_2"]):
            args = ["--group", "Hair", *members, "--group", "Tie", "Bow", "Knot"] if members else []
            if members != ["parent:Ribbon"]:
                args.extend(["--part", "Ear"])
            done = subprocess.run([sys.executable, KIT / "look.py", "Braid.blend", "--seams", *args],
                                  cwd=self.work, text=True, capture_output=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr)
            graph = json.loads(done.stdout)
            names = {p["id"]: p["name"] for p in graph["parts"]}
            steps = {p["name"]: p["distance"] for p in graph["parts"]}
            if not members:
                self.assertEqual(steps["Knot"], 4)
                continue
            self.assertCountEqual([sorted([names[a], names[b]]) for a, b in graph["seams"]], [["Ear", "Hair"], ["Hair", "Tie"]])
            if "--part" in args:
                self.assertEqual(steps, dict(Ear=0, Hair=1, Tie=2))
            objects = {p["id"]: p["name"] for p in graph["objects"]}
            self.assertCountEqual([objects[i] for i in graph["collections"]["Locks"]], ["strand_1", "strand_2"])
            self.assertCountEqual([objects[i] for i in graph["parents"]["Ribbon"]], ["strand_1", "strand_2"])
            raw = [sorted([objects[a], objects[b]]) for a, b in graph["object_seams"]]
            self.assertCountEqual(raw, [["Ear", "strand_1"], ["strand_1", "strand_2"], ["Bow", "strand_2"], ["Bow", "Knot"]])

    def test_group_in_both_columns(self):
        index, rows, folder = self.look("Braid.blend", "set:Hair", "--group", "Hair", "strand_*", "--group", "Tie", "Bow", "Knot",
                                        "--join", "Tie", "--only", "Tie", "--colour", "Tie=#ff0000", "--opacity", "Tie=.4")
        self.assertEqual(index["triangles"], 24)
        self.assertEqual({p["name"]: p["opacity"] for p in index["parts"] if p["shown"]}, dict(Hair=1, Tie=.4))
        self.assertEqual({row["neighbour"] for row in rows if row["neighbour"]}, {"Tie"})
        tie = next(p["id"] for p in index["parts"] if p["name"] == "Tie")
        self.assertEqual({row["neighbour_id"] for row in rows if row["neighbour"]}, {tie})
        self.assertTrue(any("Tie" in row["labels"] for row in rows))
        self.assertGreater(self.blender(folder)[0]["warm"], .04)

    def test_bad_groups(self):
        self.assertIn("strand_1", self.look("Braid.blend", "Ear", "--group", "Hair", "strand_1", "strand_9", code=1))
        self.assertIn("Hair", self.look("Braid.blend", "Ear", "--group", "Hair", "strand_*", "--group", "Tip", "strand_2", code=1))

    def test_neighbours_leave_gold_to_the_outline(self):
        self.assertIn("outline", self.look("Chain.blend", "Link", "--colour", "Seed=#ffad0a", code=1))
        index, _, _ = self.look("Chain.blend", "Link", "--distance", "all")
        for part in index["parts"]:
            if part["colour"]:
                r, g, b = bytes.fromhex(part["colour"][1:])
                self.assertFalse(r > 190 and g > 120 and b < 120, part)

    def test_in_place_opacity(self):
        # The red cover would completely hide the ball and leave almost no green in the centre.
        index, rows, folder = self.look("Closed.blend", "Secret", "--distance", "all", "--opacity", ".15", "--colour", "Case=#ff0000")
        self.assertEqual(index["unseen_percent"]["in_place"], 100)
        self.assertIn("Case", rows[0]["labels"])
        self.assertGreater(self.blender(folder)[0]["centre"], .25)

    def test_cannot_guess_at_the_neighbour(self):
        self.assertIn("Link", self.look("Chain.blend", "Seed", "--only", "Lost", code=1))
        self.assertIn("--opacity", self.look("Chain.blend", "Seed", "--opacity", "nan", code=1))
        self.assertIn("--distance", self.look("Chain.blend", "Seed", "--distance", "-1", code=2))

    def test_rings(self):
        index, rows, folder = self.look("Chain.blend", "Seed", "--distance", "2", "--colour", "End=#ff0000", "--opacity", "Link=0")
        self.assertEqual({p["name"] for p in index["parts"] if p["shown"]}, {"Seed", "End"})
        self.assertFalse(any(row["neighbour"] for row in rows))
        self.assertTrue(any("End" in row["labels"] for row in rows))
        self.assertTrue(any(pair["warm"] > 0.01 for pair in self.blender(folder)))

    def test_distant_parts_stay_out(self):
        index, rows, _ = self.look("Chain.blend", "Seed", "--distance", "1")
        self.assertEqual({p["name"] for p in index["parts"] if p["shown"]}, {"Seed", "Link"})
        self.assertEqual({row["neighbour"] for row in rows if row["neighbour"]}, {"Link"})

    def test_choose_across_rings(self):
        index, rows, _ = self.look("Chain.blend", "Seed", "--only", "Link", "--only", "Loose", "--opacity", ".25", "--opacity", "Link=.5")
        self.assertEqual({p["name"]: p["opacity"] for p in index["parts"] if p["shown"]}, dict(Seed=1, Link=.5, Loose=.25))
        self.assertTrue(any(row["neighbour"] == "Link" for row in rows))

    def test_both_neighbours(self):
        index, rows, folder = self.look("Joins.blend", "Case")
        self.assertEqual(index["unseen_percent"]["in_place"], 100)
        joins = [row for row in rows if row["neighbour"]]
        self.assertEqual({row["neighbour"] for row in joins}, {"East", "West"})
        for row in joins:
            x, y, z = row["centre_m"]
            self.assertAlmostEqual(x, 1 if row["neighbour"] == "East" else -1)
            self.assertLessEqual(max(abs(y), abs(z)), 0.201)
        for pair in self.blender(folder):
            if pair["view"].startswith("Join"):
                self.assertTrue(0.05 < pair["blue"] < 0.9, pair)  # both pieces, even though a cover hides the entire assembly

    def test_in_the_shadow_of_a_neighbour(self):
        _, rows, folder = self.look("Pin.blend", "Pin")
        joins = [pair for pair in self.blender(folder) if pair["view"].startswith("Join")]
        self.assertTrue(joins)
        for pair in joins:
            self.assertGreater(pair["lit"], 0.08, pair)
        # There must be a view of the pin from end to end against the plate, beside the details.
        fits = [row for row in rows if row["neighbour"] == "Plate" and row["width_m"] > 1.1]
        self.assertTrue(fits)
        self.assertTrue(any(row["width_m"] < 1 for row in rows if row["neighbour"] == "Plate"))

    def test_ask_for_one_neighbour(self):
        index, rows, folder = self.look("Joins.blend", "Case", "--join", "West")
        self.assertEqual(rows[0]["neighbour"], "West")
        self.assertEqual({row["neighbour"] for row in rows}, {"West", None})
        self.assertEqual(index["unseen_percent"]["in_place"], 100)
        self.assertTrue(any(0.05 < pair["blue"] < 0.9 for pair in self.blender(folder) if pair["view"].startswith("Join")))

    def test_join_needs_a_second_part(self):
        self.assertIn("East", self.look("Joins.blend", "Case", "--join", "Lost", code=1))
        self.assertIn("Case", self.look("Joins.blend", "Case", "--join", "Case", code=1))

    def test_a_missing_contact_stays_missing(self):
        index, rows, _ = self.look("Joins.blend", "West", "--join", "East")
        self.assertFalse(index["contact_found"])
        self.assertTrue(any(row["view"] == "Nearest" for row in rows))
        self.assertFalse(any(row["view"].startswith("Join") for row in rows))

    def test_a_slanted_part_keeps_its_shape(self):
        index, _, folder = self.look("Slant.blend", "Handle")
        self.assertAlmostEqual(next(p for p in self.blender(folder) if p["view"] == "Top")["shape"], 4, delta=.15)
        self.assertEqual(index["part"], "Handle")

    def test_a_property_that_only_looks_like_ours(self):
        done = subprocess.run([sys.executable, KIT / "look.py", "Odd.blend", "--seams"], cwd=self.work, text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([p["name"] for p in json.loads(done.stdout)["parts"]], ["Handle"])

    def test_a_small_thing_away_from_the_middle_hides_nothing(self):
        self.assertEqual(self.look("Tooth.blend", "Tooth")[0]["unseen_percent"], {"alone": 0, "in_place": 0})

    def test_a_thing_far_from_the_middle_hides_nothing(self):
        self.assertEqual(self.look("Crate.blend", "Crate")[0]["unseen_percent"], {"alone": 0, "in_place": 0})

    def test_a_curve_and_a_text_are_one_part_each(self):
        index, _, _ = self.look("Cable.blend", "Hook", "--distance", "1", "--only", "Cable")
        self.assertEqual(sorted(p["name"] for p in index["parts"]), ["Cable", "Hook", "Word"])

    def test_seams_stop_where_asked(self):
        done = subprocess.run([sys.executable, KIT / "look.py", "Chain.blend", "--part", "Seed", "--seams", "--distance", "1"], cwd=self.work, text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr)
        graph = json.loads(done.stdout)
        self.assertEqual([p["name"] for p in graph["parts"]], ["Seed", "Link"])
        self.assertEqual((len(graph["seams"]), graph["farther"]), (1, 3))

    def hangs(self, model):
        index, rows, _ = self.look(model, "Button", "--join", "Skin")
        self.assertFalse(index["contact_found"])
        self.assertAlmostEqual(index["gap_m"], .04, delta=.002)
        self.assertIsNone(next(p for p in index["parts"] if p["name"] == "Skin")["distance"])
        self.assertEqual(index["seams"], [])
        self.assertTrue(any(row["view"] == "Nearest" for row in rows))

    def test_a_button_in_the_air(self):
        self.hangs("Button.blend")

    def test_something_far_away_joins_nothing(self):
        self.hangs("Button far.blend")

    def test_joins_close_together_are_shown_or_named(self):
        index, rows, _ = self.look("Bolts.blend", "Base")
        shown = {row["neighbour"] for row in rows if row["neighbour"]}
        self.assertEqual(len(shown), 4)
        self.assertEqual(shown | set(index["joins_not_shown"]), {f"Bolt{i}" for i in range(6)})
        self.assertTrue(index["more_joins"])

    def test_an_edge_joins_a_face_that_is_inside_out(self):
        index, _, _ = self.look("Flipped.blend", "material:Left", "--join", "material:Right")
        self.assertTrue(index["contact_found"])

    def test_a_seam_inside_one_mesh(self):
        index, rows, _ = self.look("Case.blend", "material:Badge", "--join", "bone:Cap")
        self.assertTrue(index["contact_found"])
        self.assertEqual(rows[0]["neighbour"], "Cap")
        for row in rows:
            if row["view"].startswith("Join"):
                self.assertEqual(row["centre_m"][1:], [-1, 1])

    def test_join_at_a_spot_cut_out_of_a_face(self):
        index, rows, _ = self.look("Case.blend", "0,-1,0,.125", "--join", "material:Badge")
        self.assertTrue(index["contact_found"])
        self.assertEqual(rows[0]["neighbour"], "Badge")

    def test_material_stops_at_shared_edges(self):
        index, rows, folder = self.look("Case.blend", "material:Badge", "--as", "flat")
        self.assertEqual(index["triangles"], 2)
        self.assertEqual(index["style"], "flat")
        self.assertEqual(rows[0]["centre_m"], [0, -1, 0])
        joins = [row for row in rows if row["neighbour"]]
        self.assertTrue(joins)
        for join in joins:
            self.assertLess(join["width_m"], rows[0]["width_m"])
            self.assertEqual(join["centre_m"][1], -1)
            self.assertEqual(max(map(abs, join["centre_m"])), 1)
        pairs = self.blender(folder)
        self.assertGreater(pairs[0]["red"], 0.55)
        for pair in pairs:
            self.assertGreater(pair["spread"], 0.02, pair)
            if pair["view"].startswith("Join"):
                self.assertGreater(pair["blue"], 0.1, pair)

    def test_weighted_group(self):
        index, rows, _ = self.look("Case.blend", "Face, centre")
        self.assertEqual(index["triangles"], 2)
        self.assertEqual(rows[0]["centre_m"], [0, -1, 0])

    def test_bone(self):
        index, rows, _ = self.look("Case.blend", "bone:Cap", "--clip", "Timeline", "--time", "1")
        self.assertEqual(index["triangles"], 2)
        self.assertEqual(rows[0]["centre_m"], [0.5, 0, 1])

    def test_between_vertices(self):
        index, rows, _ = self.look("Case.blend", "0,-1,0,.125")
        self.assertEqual(index["kind"], "box")
        self.assertEqual(rows[0]["centre_m"], [0, -1, 0])
        self.assertAlmostEqual(rows[0]["width_m"], 0.3125, places=5)

    def test_whole_and_originals(self):
        before = (self.work / "Bare.blend").read_bytes()
        index, rows, folder = self.look("Bare.blend", "Case")
        self.assertEqual(index["triangles"], 12)
        self.assertEqual(index["unseen_percent"], dict(alone=0, in_place=0))
        self.assertFalse(any(row["neighbour"] for row in rows))
        self.assertEqual((self.work / "Bare.blend").read_bytes(), before)
        first = folder / "01.png"
        first.write_bytes(b"someone drew on this")
        self.assertIn("new folder", self.look("Bare.blend", "Case", code=2))
        self.assertEqual(first.read_bytes(), b"someone drew on this")

    def test_no_such_part(self):
        for name in "Absent", "0,0,0,.05":
            told = self.look("Case.blend", name, code=1)
            for choice in ("Badge", "Cap", "Case", "Face, centre"):
                self.assertIn(choice, told)
        self.assertFalse((self.work / self._testMethodName).exists())
        self.assertIn("one model", self.look("Case.blend", "Cap", "--facts", code=2))


class Stills(unittest.TestCase):
    def test_only_independent_meshes_can_be_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "guards.py"], cwd=folder, capture_output=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_all_sizes_use_one_finished_mesh_only_for_a_fixed_model(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            seen = work / "renders"
            env = dict(os.environ, BLENDER_SYSTEM_SCRIPTS=str(HERE / "look" / "stills"), GDE_RENDERS=str(seen))
            subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "rounded.py", work], cwd=work, check=True, capture_output=True, timeout=120)
            # Two disjoint cubes, each with 6 * 4**2 quads and two more vertices than faces.
            finished, live = "196", "8 MIRROR SUBSURF"
            turn = ["--turn", "--fps", "1", "--size", "96x96"]
            boxes = [(x, 20, w, 120, (100, 100, 100)) for x, w in [(20, 240), (300, 100), (440, 240)]]
            (work / "sides.png").write_bytes(png(700, 160, (0, 255, 0), *boxes))
            sheet = ["--sides", "sides.png", "--width", "800", "--meant", "still=they want a statue", "--meant", "plain=they want one solid colour"]
            around = ["--jobs", "1", "--fresh", "--engine", (work / "engine").read_text(), "--parts", "around", "--quality", "draft", "--wide", "480"]
            for command, options, name, model, expected in [
                ("look.py", sheet, "sheet.png", "still.blend", finished),
                ("look.py", ["--to-paint"], "guide.png", "moving.blend", live),
                ("look.py", ["--to-paint"], "guide.png", "pattern.blend", live),
                ("film.py", turn, "turn.gif", "still.blend", finished),
                ("show.py", around, "around.png", "paint.blend", finished),
            ]:
                with self.subTest(command=command, model=model):
                    seen.write_bytes(b"")
                    original = (work / model).read_bytes()
                    out = work / name
                    out.unlink(missing_ok=True)
                    done = subprocess.run([sys.executable, KIT / command, model, *options, "-o", out], cwd=work, env=env, capture_output=True, timeout=600)
                    self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                    if options == sheet:
                        self.assertIn(b"the outline in red is from sides.png", done.stdout)
                    self.assertEqual((work / model).read_bytes(), original)
                    self.assertGreater(out.stat().st_size, 100)
                    events = seen.read_text(encoding="utf-8").splitlines()
                    self.assertGreaterEqual(len(events), 4)
                    for event in events:
                        engine, shape = event.split(" ", 1)
                        # Without EEVEE the processor draws it, from the model as it is: Cycles keeps its data from picture to picture.
                        self.assertEqual(shape, live if command == "show.py" and engine == "CYCLES" else expected)


if __name__ == "__main__":
    unittest.main()
