"""Runs look.py the way a maker would and checks what it calls unfinished, against models that are known to lack something."""

from pathlib import Path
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

    def look(self, *args, code):
        done = subprocess.run([sys.executable, KIT / "look.py", *args, "--facts"], text=True, capture_output=True, cwd=self.work, timeout=600)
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

    def test_a_lost_picture_is_not_finished_whatever_else_is_meant(self):
        self.assertIn("PICTURES. lost.png can't be found", self.look("Lost.blend", "--meant", "still=they want a statue", "--meant", "plain=their picture is one grey", code=1))


if __name__ == "__main__":
    unittest.main()
