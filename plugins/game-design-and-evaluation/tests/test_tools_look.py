"""Runs look.py the way a maker would and checks what it calls unfinished, against models that are known to lack something."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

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
        # Bare shapes have no colour. Its camera stands on the blue side. Turned, it shows some of the red and some of the green.
        self.assertEqual(self.colours(build / "sheet.png", 3), ["red|", "yellow|blue|blue red|blue green", "blue||blue red|"])
        self.assertNotIn("the design", self.look("build/Sides.glb", "--beside", "none", "-o", "build/sheet.png", code=1, facts=False))
        os.remove(drawing)
        os.utime(build / "sheet.png", (1e9, 1e9))  # what these commands drew is no design
        self.assertNotIn("the design", self.look("build/Sides.glb", "-o", "build/again.png", code=1, facts=False))
        self.assertIn("Name the design it was built from", self.look("build/sheet.png", code=1, facts=False))

    def colours(self, sheet, rows):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "look" / "row.py", sheet, str(rows)], text=True, capture_output=True, timeout=600)
        return [line[6:] for line in done.stdout.splitlines() if line.startswith("FOUND")]

    def test_a_design_comes_with_the_words_for_drawing_its_other_sides(self):
        told = self.look("Three views.png", code=0, facts=False)
        self.assertIn("draw its other sides from Three views.png", told)
        self.assertIn("from the front, from its left side and from the back", told)

    def test_the_bare_model_is_measured_against_its_drawn_sides(self):
        # Its head large and then from its left, and its three sides. Drawn on green, the painted model in its colours, and bare ones with none but the red outline.
        for name, drawn, rows in (
            ("Beast", "row.png", ["blue red|", "blue red||green|red", "green|red|green|red"]),
            # Whichever way it faces and wherever the sides are. Its drawn head takes the place of the painted one.
            ("Turned", "column.png", ["purple|", "blue green||green yellow|red", "green yellow|red|green yellow|red"]),
        ):
            with self.subTest(model=name):
                place = self.work / ("against " + name)
                place.mkdir()
                shutil.copy(self.work / drawn, place / "turnaround v2.png")  # whatever it's called
                shutil.copy(self.work / (name + ".glb"), place)
                told = self.look(place / (name + ".glb"), "-o", place / "look.png", code=1, facts=False)
                self.assertRegex(told, r"left side (9\d|100)% the same")
                found = told.split("worth a look at why:\n")[1].split("\nview:")[0].splitlines()
                self.assertEqual(len(found), 1, found)
                self.assertRegex(found[0], r"from the front, (19|20)(\.\d)? cm too narrow toward its left, 0% to 3[89]% of the way up")
                self.assertEqual(self.colours(place / "look.png", 3), rows)

    def test_a_drawing_wider_than_the_model_counts_whole(self):
        told = self.look("Beast.glb", "--sides", "broad.png", "-o", "broad-look.png", code=1, facts=False)
        self.assertLess(int(re.search(r"left side (\d+)% the same", told)[1]), 60)  # 52% as drawn
        short = [float(cm) for cm in re.findall(r"from the left side, ([\d.]+) cm too narrow toward its (?:front|back), 0% to 7\d% of the way up", told)]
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


if __name__ == "__main__":
    unittest.main()
