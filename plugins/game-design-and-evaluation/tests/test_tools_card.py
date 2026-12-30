"""What the commands take from the card beside a piece. None of this needs Blender."""

import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "game-assets" / "scripts"))

import card  # noqa: E402
import wants  # noqa: E402

EXAMPLE = (HERE.parent / "skills" / "game-assets" / "SKILL.md").read_text(encoding="utf-8")


class Card(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.model = self.work / "hook" / "hook.blend"
        self.model.parent.mkdir()
        self.model.write_bytes(b"")

    def write(self, text, folder="hook"):
        path = self.work / folder / "card.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_the_card_in_the_guide_is_read(self):
        block = EXAMPLE.split("    postman ›")[1].split("\n\n- **")[0]
        self.write("    postman ›" + block)
        for name in re.findall(r"[\w/-]+\.blend", card.best_line(self.model.parent / "card.md")):
            (self.model.parent / name).parent.mkdir(exist_ok=True)
            (self.model.parent / name).touch()
        self.assertEqual(card.question(self.model), 4)
        first, *more = card.told(self.model)
        self.assertRegex(first, r"^card\.md: postman › crane arm › hook question 4, parts round 7$")
        self.assertEqual([line.split(" ")[1] for line in more], ["to", "seen", "sent", "done"])
        self.assertIn("the tongue looks like rubber", more[0])

    def test_other_ways_to_write_one(self):
        for text, number in (("# Pot\n\n**Question 3** Big forms", 3), ("Pot. Stop at Q2 for my review", 2), ("question: 7", 7), ("Pot, no number", None), ("", None), ("questions 12", None)):
            with self.subTest(text):
                self.write(text)
                self.assertEqual(card.question(self.model), number)
                self.assertEqual(len(card.told(self.model)), 2 if number else 0)
                if number:
                    self.assertIn("open it, because no line on it begins with to do now, ", card.told(self.model)[1])

    def test_a_piece_goes_by_the_nearest_card(self):
        self.assertEqual((card.question(self.model), card.told(self.model)), (None, []))
        self.write("the whole, question 5", ".")
        self.assertEqual(card.question(self.model), 5)
        self.write("the hook, question 4")
        self.assertEqual(card.question(self.model), 4)

    def test_a_card_can_be_named(self):
        self.write("the whole, question 5", ".")
        path = self.work / "latch.md"
        path.write_text("the latch, question 3\nto do now the tongue", encoding="utf-8")
        self.assertEqual((card.question(self.model, path), card.told(self.model, path)), (3, ["latch.md: the latch, question 3", "- to do now the tongue"]))
        with self.assertRaisesRegex(ValueError, "no card at"):
            card.question(self.model, self.work / "gone.md")

    def test_a_card_that_fell_behind_is_asked_about(self):
        path = self.write("the hook, question 4\nto do now the eye")
        saved = self.model.stat().st_mtime
        os.utime(path, (saved - 3000, saved - 3000))
        self.assertIn("last written 50 minutes before this file was saved. Does it still say", card.told(self.model)[-1])
        os.utime(path, (saved + 3000, saved + 3000))
        self.assertEqual(len(card.told(self.model)), 2)

    def test_fresh_eyes_can_be_spared_the_card(self):
        self.write("the hook, question 4\nto do now the eye")
        self.assertEqual((card.question(self.model, "none"), card.told(self.model, "none"), card.best(self.model, "none")), (None, [], None))

    def test_the_best_so_far_is_found_where_the_card_says(self):
        kept = self.work / "hook" / "kept ones"
        kept.mkdir()
        for name in "round 6.blend", "6.blend":
            (kept / name).write_bytes(b"")
        self.write("the hook, question 4\nto do now the eye\nbest so far  round 6, in `kept ones/round 6.blend`, for its eye")
        self.assertEqual(Path(card.best(self.model)).name, "round 6.blend")
        self.assertEqual(len(card.told(self.model)), 2)
        self.write("the hook, question 4\nto do now the eye\nbest so far  round 5, in kept/round 5.blend")
        self.assertIsNone(card.best(self.model))
        self.assertIn("there's no such file as the one it calls the best so far: best so far round 5, in kept/round 5.blend", re.sub(r"\s+", " ", card.told(self.model)[-1]))
        (self.work / "hook" / "6.blend").write_bytes(b"")
        for quote in "`", '"', "'":
            self.write(f"the hook, question 4\nto do now the eye\nbest so far  {quote}round 6.blend{quote}, for its eye")
            self.assertIsNone(card.best(self.model), "the end of a name isn't the name")
            self.assertIn("there's no such file", card.told(self.model)[-1])
            self.write(f"the hook, question 4\nto do now the eye\nbest so far  {quote}6.blend copy.blend{quote}, for its eye")
            self.assertIsNone(card.best(self.model), "and neither is its beginning")
        self.write("the hook, question 4\nto do now the eye\nbest so far  none yet")
        self.assertEqual((card.best(self.model), len(card.told(self.model))), (None, 2))

    def test_a_long_line_is_cut(self):
        self.write("question 4\nto do now " + "word " * 200)
        self.assertLess(len(card.told(self.model)[1]), 320)

    def test_only_what_the_open_question_asks_is_missing(self):
        todo = ["PAINT. It's plain. More", "MOVEMENT. Nothing moves", "RELIEF. Wrong way round"]
        self.assertEqual(wants.left(todo)[0], "NOT FINISHED. 3 things left:")
        self.assertEqual(wants.left(todo, 3), ["NOT FINISHED. 1 thing left:", "  1. RELIEF. Wrong way round", "for a later question than 3, which is the open one: paint, movement"])
        self.assertEqual(wants.left(todo, 7)[-1], "for a later question than 7, which is the open one: movement")
        self.assertEqual(wants.left(todo, 9), wants.left(todo))
        self.assertEqual(wants.left([], 3), [])


if __name__ == "__main__":
    unittest.main()
