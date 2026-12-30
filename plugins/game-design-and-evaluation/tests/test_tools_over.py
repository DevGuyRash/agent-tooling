"""Lays a model over its pictures with look.py --over, as a maker would, and checks that it says what's wrong with one that's known to be wrong. Where each picture was taken from comes from sight.py."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"


class Over(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        cls.run_in(KIT / "run.py", HERE / "over" / "thing.py", cls.work)
        cls.run_in(KIT / "sight.py", "points.txt", "-o", "measured.json")

    @classmethod
    def run_in(cls, *args, code=0):
        done = subprocess.run([sys.executable, *map(str, args)], text=True, capture_output=True, cwd=cls.work, timeout=600)
        told = done.stdout + done.stderr
        if code not in (done.returncode, None) or "Traceback" in told:
            raise AssertionError(told)
        return told

    def over(self, model, *args, code=0, by="measured.json"):
        """What it says of each picture, in the order it does, and the rest."""
        told = self.run_in(KIT / "look.py", f"{model}.blend", "--over", by, "--width", "800", "-o", f"{model}.png", *args, code=code)
        said, rest, name = {}, [], None
        for line in told.splitlines():
            if begin := re.match(r"(front|left), from ", line):
                name = begin[1]
                said[name] = [line]
            elif name and line.startswith("- "):
                said[name].append(line)
            else:
                rest.append(line)
        return said, "\n".join(rest)

    def picture(self, name):
        told = self.run_in(KIT / "run.py", HERE / "over" / "thing.py", "read", self.work / name)
        return json.loads(told.split("READ ")[1].splitlines()[0])

    def same(self, line):
        return int(re.search(r"outline (\d+)% the same", line)[1])

    def test_the_right_model_covers_its_pictures(self):
        said, rest = self.over("Right")
        self.assertEqual(list(said), ["front", "left"])
        for first, *gaps in said.values():
            self.assertGreaterEqual(self.same(first), 98)
            self.assertNotIn("if all of it went", first)
            self.assertEqual(gaps, [])
        self.assertIn("say nothing about the forms inside", rest)
        seen = self.picture("Right.png")
        self.assertEqual(seen["size"][0], 800)
        self.assertEqual((seen["red"][:2], seen["blue"][:2]), ([0, 0], [0, 0]), "only the last of the three has lines on it")
        self.assertEqual(seen["reddish"][0], 0)
        self.assertGreater(seen["reddish"][2], 5000, "and the model, in orange, see-through")
        self.over("Right", "--opacity", "0")
        self.assertLess(self.picture("Right.png")["reddish"][2], seen["reddish"][2] / 3)
        self.assertGreater(seen["red"][2], 300)
        self.assertGreater(seen["blue"][2], 50, "the knob stands in front of the body")

    def test_only_the_side_shows_how_deep_it_is(self):
        said, _ = self.over("Short")  # its tail ends 3 cm too early
        self.assertGreaterEqual(self.same(said["front"][0]), 98)
        self.assertEqual(said["front"][1:], [])
        much, where = re.fullmatch(r"- (\S+) cm too little at \S+ (\S+), \S+ on Tail, seen from there: the outline would have to go back", said["left"][1]).groups()
        self.assertAlmostEqual(float(much), 3, delta=0.6)
        self.assertAlmostEqual(float(where), 0.21, delta=0.025)

    def test_a_part_inside_the_outline_only_shows_from_the_side(self):
        said, _ = self.over("Low")
        self.assertGreaterEqual(self.same(said["front"][0]), 98)
        self.assertTrue(any("on Knob" in line and "down" not in line.split("too much")[0] for line in said["left"][1:]), said)

    def test_a_model_in_the_wrong_place_is_no_fault_of_its_form(self):
        said, _ = self.over("Moved")
        first, *gaps = said["left"]
        self.assertEqual(gaps, [])
        much = re.search(r"and (\d+)% if all of it went (\S+) cm forward\. So see to its place", first)
        self.assertGreaterEqual(int(much[1]), 97)
        self.assertAlmostEqual(float(much[2]), 4, delta=0.5)

    def test_one_place_comes_close_in_every_picture(self):
        said, rest = self.over("Short", "--near", "Tail", "--view", "left", "--grid", ".02")
        self.assertEqual(list(said), ["left"])
        self.assertRegex(said["left"][1], r"cm too little at .* on Tail, seen from there: the outline would have to go back")
        self.assertIn("squares: 2.0 cm wide where the thing you came close to is", rest)
        seen = self.picture("Short.png")
        self.assertEqual(seen["size"], [800, 354], "with three lines above that say what to do next")
        picture, model, laid = seen["yellow"]
        self.assertGreater(min(picture, model), 1000, "both have the squares")
        self.assertEqual(laid, 0, "and the one with the outline doesn't")
        said, _ = self.over("Short", "--near", "0,-.17,.2,.04")  # around the knob, where nothing is wrong
        self.assertEqual([len(lines) for lines in said.values()], [1, 1])

    def test_the_ordinary_look_has_them_too_where_they_lie_with_the_model(self):
        plain = lambda *args: self.run_in(KIT / "look.py", *args, "--width", "800", code=None)  # noqa: E731  it ends with 1 while anything is missing, such as paint
        told = plain("Short.blend", "-o", "ordinary.png")
        self.assertIn("from measured.json, which lies with the model, each row", told)
        self.assertRegex(told, r"left, from .*\n- \S+ cm too little at .* on Tail, seen from there: the outline would have to go back")
        self.assertNotIn("more: --over", told)
        self.assertGreater(self.picture("ordinary.png")["red"][2], 200)
        self.assertRegex(told, r"NEXT: open the picture .* outline is farthest off: python3 \S+look.py Short.blend --near Tail\n")
        self.assertIn("no picture in measured.json shows it from its right, behind, above, below", told)
        self.assertIn("NOT FINISHED. 2 things left", told)
        (self.work / "card.md").write_text("# Beast, question 3: big forms\n\n**to do now:** the tail\n**done** when it reaches as far as in left.png\n", encoding="utf-8")
        self.addCleanup((self.work / "card.md").unlink)
        told = plain("Short.blend", "-o", "ordinary.png")
        self.assertNotIn("NOT FINISHED", told)
        self.assertIn("for a later question than 3, which is the open one: movement, paint", told)
        self.assertIn("card.md: Beast, question 3: big forms\n- to do now: the tail\n- done when it reaches as far as in left.png\n", told)
        self.assertNotIn("card.md", plain("Short.blend", "--card", "none", "-o", "ordinary.png"))
        (self.work / "card.md").write_text("# Beast, question 1\n\nto do now: the look said NOT FINISHED\n", encoding="utf-8")
        self.assertIn("NOT FINISHED", self.run_in(KIT / "look.py", "Short.blend", "--width", "800", "-o", "ordinary.png", code=0))  # which is the card's word, and nothing that question 1 asks for is missing
        (self.work / "card.md").write_text("# Beast, question 3\n\nto do now: the tail\n", encoding="utf-8")
        told = plain("Short.blend", "--near", "Tail", "-o", "tail.png")
        self.assertRegex(told, r"left, from .*\n- \S+ cm too little at .* on Tail")
        self.assertIn("the rows below those: it, large", told)
        self.assertIn("NEXT: find what differs most there, and whether that comes from its form", told)
        told = plain("Short.blend", "--beside", "none", "-o", "none.png")
        self.assertNotIn("measured.json", told)
        self.assertNotIn("NEXT", told)
        told = plain("Gone.blend", "-o", "gone.png")
        self.assertIn("measured.json lies with the model, but the model stands somewhere else", told)

    def test_what_hides_a_part_is_no_picture_of_it(self):
        other = self.work / "hidden"
        other.mkdir()
        measured = json.loads((self.work / "measured.json").read_text(encoding="utf-8"))
        (other / "measured.json").write_text(json.dumps(measured), encoding="utf-8")
        (other / "Right.blend").write_bytes((self.work / "Right.blend").read_bytes())
        (other / "unrelated.json").write_text(json.dumps(dict(views=dict(one=dict(art=str(self.work / "front.png"))))), encoding="utf-8")
        look = lambda: self.run_in(KIT / "look.py", other / "Right.blend", "--near", "Tail", "--width", "800", "-o", "hidden.png", code=None)  # noqa: E731
        told = look()
        self.assertRegex(told, r"(?m)^left, from ")
        self.assertNotRegex(told, r"(?m)^front, from ")  # the body stands in front of the tail there
        measured["views"]["front"]["art"] = str(self.work / "lost.png")
        (other / "measured.json").write_text(json.dumps(measured), encoding="utf-8")
        self.assertIn("lost.png too, which isn't there any more", look())

    def test_a_background_full_of_colour_leaves_it_to_the_eyes(self):
        measured = json.loads((self.work / "measured.json").read_text(encoding="utf-8"))
        text = json.dumps(measured).replace("front.png", "busy.png")
        self.assertIn("busy.png", text)
        (self.work / "other").mkdir()  # not with the models, or else their ordinary look would take it
        (self.work / "other" / "busy.json").write_text(text, encoding="utf-8")
        said, _ = self.over("Low", by="other/busy.json")
        self.assertIn("only your eyes", said["front"][0])
        self.assertEqual(len(said["front"]), 1)

    def test_a_picture_nobody_measured_gets_the_call_that_measures_it(self):
        alone = self.work / "alone"
        alone.mkdir()
        for name in "front.png", "Right.blend":  # the picture first, since what a model was made from is older than the model
            (alone / name).write_bytes((self.work / name).read_bytes())
        os.utime(alone / "front.png", (1e9, 1e9))
        look = lambda: self.run_in(KIT / "look.py", "alone/Right.blend", "--width", "800", "-o", "alone.png", code=None)  # noqa: E731
        self.assertRegex(look(), r"NEXT: find out from where front.png was taken.* and run python3 \S+sight.py alone/points.txt -o alone/measured.json")
        (alone / "card.md").write_text("Beast, question 8\n", encoding="utf-8")
        (self.work / "beast.md").write_text("Beast, question 3\n", encoding="utf-8")
        self.assertIn("beast.md: Beast, question 3\n", self.run_in(KIT / "look.py", "alone/Right.blend", "--card", "beast.md", "--width", "800", "-o", "alone.png", code=None))
        self.assertNotIn("NEXT", look())

    def test_relief_shows_what_stands_out_and_what_lies_back(self):
        self.run_in(KIT / "look.py", "Plate.blend", "--as", "relief", "--view", "top", "--width", "800", "-o", "plate.png")
        seen = self.picture("plate.png")
        self.assertGreater(seen["reddish"][0], 5 * max(seen["reddish"][1:]), "a bump on the left")
        self.assertGreater(seen["bluish"][2], 5 * max(seen["bluish"][:2]), "a dent on the right, and nothing on the tilted plate between them")
        self.assertGreater(min(seen["reddish"][0], seen["bluish"][2]), 1000)

    def test_what_cannot_be_laid_over_is_said(self):
        for args, code, words in (
            (("Right.blend", "--over", "front.png"), 2, "the file that sight.py wrote"),
            (("Right.blend", "--grid", ".02"), 2, "--grid needs --over"),
            (("Right.blend", "--card", "none.md"), 2, "there's none at none.md"),
            (("Right.blend", "--over", "measured.json", "--opacity", "1.5"), 2, "from 0 to 1"),
            (("Right.blend", "--beside", "none", "--opacity", ".5"), 2, "--opacity needs --part, or pictures"),
            (("Right.blend", "--over", "measured.json", "--near", "0,0,.33,.01"), 1, "nothing of the model is at that place"),
            (("Right.blend", "--over", "measured.json", "--grid", "0"), 2, "a width in metres"),
            (("Right.blend", "--over", "measured.json", "--part", "Tail"), 2, "--over takes one model"),
            (("Right.blend", "--over", "measured.json", "--view", "back"), 1, "only front, left"),
            (("Right.blend", "--over", "measured.json", "--grid", ".00001"), 1, "Take larger ones"),
            (("Right.blend", "--over", "measured.json", "--near", "Tale"), 1, "Tail"),
            (("Gone.blend", "--over", "measured.json"), 1, "It has to stand where"),
            (("Right.blend", "--over", "measured.json", "-o", "left.png"), 1, "stays as it is"),
            (("Right.blend", "-o", "left.png"), 1, "stays as it is"),
            (("Right.blend", "--near", "Tail", "-o", "front.png"), 1, "stays as it is"),
        ):
            with self.subTest(args):
                told = self.run_in(KIT / "look.py", *args, code=code)
                self.assertIn(words, told)


if __name__ == "__main__":
    unittest.main()
