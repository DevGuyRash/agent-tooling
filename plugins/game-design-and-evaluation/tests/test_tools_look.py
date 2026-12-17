"""Runs look.py the way a maker would and checks what it calls unfinished, against models that are known to lack something."""

import os
from pathlib import Path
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
        done = subprocess.run([sys.executable, KIT / "look.py", *args, *["--facts"] * facts], text=True, capture_output=True, cwd=self.work, timeout=600)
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
        told = self.look("build/Sides.glb", "-o", "build/sheet.png", code=1, facts=False)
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
