"""Sculpts through hands.py in a Blender that has a window, on a virtual screen, and checks where strokes land and what they do. Nothing opens on anybody's own screen."""

import json
import math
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
sys.path.insert(0, str(KIT))

from look import find_blender  # noqa: E402


class Nowhere(unittest.TestCase):
    def test_it_says_that_brushes_need_a_window(self):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "hands" / "nowhere.py"], text=True, capture_output=True, timeout=300)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("brushes need a Blender with a window", done.stdout + done.stderr)


class Hands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("xvfb-run"):
            if os.environ.get("CI"):
                raise AssertionError("xvfb-run has to be here, or else nothing tests the brushes")
            raise unittest.SkipTest("needs xvfb-run, for a screen that nobody sees")
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        env = {"ALSOFT_DRIVERS": "null", **{name: value for name, value in os.environ.items() if name not in ("WAYLAND_DISPLAY", "DISPLAY")}}  # without a network it would wait for the sound server for ever
        command = ["xvfb-run", "-a", "-s", "-screen 0 1600x1000x24", find_blender(), "--factory-startup", "--python", HERE / "hands" / "strokes.py", "--", KIT, cls.work]
        # What Blender leaves as it quits goes in there too, or it would take the place of the last session of whoever works on this computer.
        done = subprocess.run(command, text=True, capture_output=True, timeout=1500, env=dict(env, XDG_SESSION_TYPE="x11", LIBGL_ALWAYS_SOFTWARE="1", TMPDIR=str(cls.work)))
        cls.said = done.stdout + done.stderr
        if not (cls.work / "told.json").is_file():
            raise AssertionError(cls.said[-4000:])
        cls.told = json.loads((cls.work / "told.json").read_text(encoding="utf-8"))
        if "error" in cls.told:
            raise AssertionError(cls.told["error"])

    def test_a_picture_holds_every_view(self):
        seen = self.told["look"]
        data = (self.work / "ball.png").read_bytes()
        self.assertEqual([int.from_bytes(data[at : at + 4], "big") for at in (16, 20)], seen["size"])
        self.assertEqual(seen["views"], [[0, 0], [90, 0], [0, 90]])
        self.assertNotIn("Draw window", self.said)

    def test_a_dab_lands_where_the_picture_shows_it(self):
        dab = self.told["dab"]
        place = 0.02, -math.sqrt(0.05**2 - 0.02**2 - 0.015**2), 0.015  # on the ball, as the front view shows it
        self.assertLess(math.dist(dab["middle"], place), 0.001)
        self.assertLess(math.dist(dab["landed"], place), 0.002)
        self.assertAlmostEqual(dab["moved"], dab["far"], delta=1e-5)
        self.assertLess(dab["reach"], 0.0062, "a brush 1 cm wide reaches 5 mm")
        self.assertGreater(dab["reach"], 0.003)

    def test_taking_back_leaves_nothing(self):
        self.assertEqual(self.told["undone"], 0)
        self.assertIn("0 can be taken back", self.told["too many"])

    def test_a_stroke_is_as_strong_as_by_hand_however_close_its_dabs(self):
        heights = self.told["spacing"].values()
        self.assertLess(max(heights) / min(heights), 1.5, self.told["spacing"])
        self.assertLess(max(heights), 0.002)

    def test_one_that_misses_does_not_stop_the_others(self):
        said = self.told["several"]
        self.assertEqual(len(said), 4)
        self.assertRegex(said[0], r"^0 Draw: moved 0\.000\d+ at \(-?0")
        self.assertIn("nothing of Root under the first place", said[1])
        self.assertRegex(said[2], r"^2 Smooth: moved")
        self.assertEqual(self.told["several reach"], [True, True])
        self.assertLess(self.told["inverted"], 0.0498, "turned round, it goes in")

    def test_the_very_edge_can_be_pulled(self):
        self.assertGreater(self.told["edge"], 0.003)
        for brush, far in self.told["past the edge"].items():
            self.assertAlmostEqual(far, 0.018, delta=0.002, msg=f"{brush} has to go on where the clay ends")

    def test_a_pull_that_hardly_arrived_says_how_far_it_was_drawn(self):
        self.assertEqual(self.told["masked"]["note"], "drew 2.0 cm, 0 m arrived. A mask covers that place")
        self.assertGreater(self.told["weak"]["moved"], 0.001)
        self.assertNotIn("note", self.told["weak"], "that was asked for")

    def test_what_was_there_before_is_put_back(self):
        self.assertEqual(self.told["modes"], ["EDIT_MESH", "Pin"])
        self.assertEqual(self.told["put back"], [True, True, "Smooth", "SCULPT"], "it was hidden, fine() was set to something else, and somebody was smoothing another mesh")

    def test_undo_leaves_what_somebody_else_did(self):
        for whose in "a step of somebody else's", "a stroke of somebody else's":
            said, off, *steps = self.told[whose]
            self.assertIn("So nothing was done", said or "")
            self.assertEqual(off, 0)
            self.assertIn(steps, ([], [1]))

    def test_a_brush_that_is_not_there_yet_is_never_another_one(self):
        self.assertGreater(self.told["opened again"], 1e-4, "the one that's in hand can be used right after a file was opened")
        said, steps, masked = self.told["too early"]
        if said is None:  # this Blender has read them already
            self.assertEqual((steps, masked), (2, True))
        else:
            self.assertIn("still reading its brushes", said)
            self.assertIn("Mask isn't there yet and nothing was done", said)
            self.assertEqual((steps, masked), (1, False))

    def test_a_brush_of_the_same_name_is_not_the_one_that_was_asked_for(self):
        theirs, moved, own = self.told["a brush of the same name"]
        self.assertEqual((theirs, own), ("LOCAL", "ESSENTIALS"))
        self.assertGreater(moved, 1e-5)

    def test_a_look_says_what_else_changed_and_where_that_is(self):
        for said, first, then, still in self.told["two at once"]:
            self.assertIn("Right, changed as well", said)
            self.assertLess(first, -0.2)
            self.assertAlmostEqual(then, 0.3, delta=0.01)
            self.assertIsNone(still)

    def test_a_look_holds_all_that_changed_or_shows(self):
        for _, middle, wide in self.told["with copies beside it"]:
            self.assertAlmostEqual(middle, 0.15, delta=0.002)
            self.assertGreater(wide, 0.4)
        higher, shown, said, then = self.told["higher than wide"]
        self.assertGreater(higher, 1.7)
        self.assertGreater(min(shown), 1, "all of the board, from side to side")
        self.assertIn("Shelf, changed as well", said)
        self.assertGreater(min(then), 1, "and all of the shelf from where it says")

    def test_a_look_says_so_when_only_the_middle_of_a_change_is_in_it(self):
        self.assertIn("Pair, changed as well. To see Pair: clay.look(at=(-0.3, 0, ", self.told["on both sides"] or "nothing")

    def test_a_look_sends_nobody_to_what_does_not_show(self):
        hidden, away, _ = self.told["hidden meanwhile"]
        self.assertIn("gone or hidden since the last look: Left, Right", hidden)
        self.assertIsNone(away)
        self.assertEqual(self.told["scaled to nothing"], [None, None, "new since the last look: Nothing", "gone or hidden since the last look: Nothing"])

    def test_whatever_cannot_be_put_back_is_said_to_the_next_one(self):
        self.assertIn("couldn't be put back the way it was: the mode of Left, which was EDIT", self.told["hidden meanwhile"][-1])
        printed, held = self.told["not put down"]
        self.assertIn("Board couldn't be put back the way it was: division by zero", printed)
        self.assertEqual(held, {})

    def test_a_wrong_word_costs_nothing(self):
        self.assertIn("no reference is called nobody", self.told["wrong name"][0])
        self.assertIsNone(self.told["wrong name"][1], "the next one doesn't ask for it again")
        self.assertIn("it stays as it is", self.told["their picture"][0])
        self.assertIn("over goes from 0", self.told["their picture"][1])

    def test_whatever_changed_is_noticed(self):
        said, before, tall = self.told["only shaded"]
        self.assertIn("nothing moved, and only the faces or their shading are others: Root, around (0, ", said)
        self.assertTrue(before, "and it can be seen")
        self.assertGreater(tall, 0.09, "all of it")
        self.assertIn("nothing moved, and only the faces or their shading are others: Root", self.told["turned round"])
        self.assertRegex(self.told["shaded and moved"], r"Pin moved by up to (10 mm|1\.0 cm)")
        self.assertIn("not moved, but with other faces or shading: Root", self.told["shaded and moved"])
        self.assertRegex(self.told["cut off"], r"Root moved by up to \d\.?\d* (cm|mm)")
        new, before, moved = self.told["a wire"]
        self.assertIn("new since the last look: Wire", new)
        self.assertIn("Wire lies in front of Root", before)
        self.assertIn("Wire moved by up to 2.0 cm", moved)

    def test_what_code_has_just_moved_is_where_the_picture_shows_it(self):
        said, there = self.told["moved by code"]
        self.assertIn("Root moved by up to 1", said or "")
        self.assertIsNotNone(there, "nothing but the ground")

    def test_a_scene_can_be_of_any_size_and_count_in_anything(self):
        self.assertEqual(self.told["in centimetres"], "nothing differs from changes.blend that anybody could see")
        self.assertAlmostEqual(self.told["very large"], math.pi * 0.05**2 / 0.12**2, delta=0.02)
        self.assertIn("by what it hangs on", self.told["pulled by its parent"])
        same, said = self.told["in two scenes"]
        self.assertEqual(same, "nothing differs from twice.blend that anybody could see", "one of the two counts as this one does")
        self.assertIn("so it can't be told how large it was", said)

    def test_a_picture_from_before_stays(self):
        self.assertEqual(self.told["kept"], [True, True], "also when somebody begins anew")

    def test_a_stroke_is_in_every_picture_and_can_be_taken_back_on_any_clay(self):
        for kind, (before, after, back, steps) in self.told["follows"].items():
            with self.subTest(kind):
                self.assertGreater(after, 3 * before, "red and blue show it as well")
                self.assertAlmostEqual(back, before, delta=before / 20)
                self.assertEqual(steps, kind == "finer", "turning fine() on can be taken back as well")

    def test_undo_knows_its_own_steps(self):
        on, off, steps = self.told["a mask"]
        self.assertEqual(self.told["mask kept"], 1)
        self.assertGreater(on, 0.1)
        self.assertEqual((off, steps), (0, 0))
        self.assertEqual(self.told["nothing between"], [0, 1])
        lamp, steps, said, still, off, first, none = self.told["nothing and a lamp"]
        self.assertEqual((lamp, steps), (1, 2), "a stroke that changed nothing takes nobody's lamp back")
        self.assertIn("So nothing was done. bpy.ops.ed.undo() goes back by one step", said or "")
        self.assertEqual((still, off), (1, 0))
        self.assertEqual((first, none), (0, 0), "after which it works again")
        self.assertEqual(self.told["gone back by hand"], [[0, 0]] * 2, "whoever takes strokes back otherwise doesn't stop it from taking back the rest")
        said, material, same = self.told["a material"]
        self.assertIn("something else has changed Root", said or "")
        self.assertEqual((material, same), (1, True))
        said, off = self.told["two swapped"]
        self.assertIn("something else has changed Root", said or "")
        self.assertEqual(off, 0)
        self.assertIn("something else has changed Sheet", self.told["in another order"] or "")
        (many, more, after), *back = self.told["finer and back"]
        self.assertGreater(more, many + 100)
        self.assertEqual(back, [[after, False, 3], [more, True, 2], [many, True, 1], [many, False, 0]])

    def test_a_missing_stroke_never_costs_somebody_their_lamp(self):
        for case in "empty then lamp plain", "empty then lamp Multires", "miss then lamp a key", "miss then lamp Multires", "lamp then miss":
            with self.subTest(case):
                before, said, after, same, *brushes = self.told[case]
                self.assertEqual((after, same), (before, True))
                self.assertTrue(said)
                if brushes:
                    self.assertIn("nothing of Root under the first place", brushes[0] or "")
                    for hit in brushes[1:]:
                        self.assertIn("Draw: moved", hit)

        said, still, off = self.told["only the hits"]
        self.assertIsNone(said)
        self.assertTrue(still)
        self.assertLess(off, 1e-12)

    def test_undo_stops_before_somebody_elses_face_sets(self):
        strokes, before, said, after, same = self.told["sets before several"]
        self.assertEqual(sum("Draw: moved" in line for line in strokes), 3)
        self.assertEqual((before, after, same), (2, 2, True))
        self.assertTrue(said)

    def test_a_small_stroke_far_from_the_origin_is_taken_back(self):
        moved, said, left = self.told["far away"]
        self.assertGreater(moved, 1e-6)
        self.assertIsNone(said)
        self.assertLess(left, 1e-12)

    def test_undo_and_the_next_stroke_go_by_where_the_clay_is_now(self):
        said, steps, off = self.told["back into several"]
        self.assertIsNone(said)
        self.assertEqual(steps, 1)
        self.assertLess(off, 1e-12)
        for moved, far, said, back in self.told["a new stroke"]:
            self.assertGreater(far, 1e-5)
            self.assertAlmostEqual(moved, far, delta=far * 0.005)
            self.assertIsNone(said)
            self.assertTrue(back)

    def test_it_works_in_the_window_that_has_the_clay(self):
        apart, moved, own, other, back, printed = self.told["another window"]
        self.assertTrue(apart, "that's another one than Blender takes by itself, and nobody has ever sculpted in its scene")
        self.assertGreater(moved, 1e-4)
        self.assertEqual((own, other, back), (True, True, True))
        self.assertIn("couldn't be put back the way it was: the brush Nobody's", printed)
        self.assertEqual(self.told["picked in another window"], [True, False, True, "Lid"])

    def test_a_picture_says_where_a_change_lies(self):
        small, before, now = self.told["framed"]
        self.assertGreater(small, 30, "in the small picture on its reference, where it's seen from near")
        self.assertGreater(before, 500, "and round what was there before, where it's seen from afar")
        self.assertEqual(now, 0, "never on the clay that somebody works on")
        self.assertEqual(self.told["not all shown"], ["these views of Root don't hold all of Lid, Pin. at=(x, y, z) with tall=, how much from top to bottom, holds more", None], "said once")

    def test_each_view_is_laid_over_its_own_reference_or_says_why_not(self):
        boxes, said = self.told["near and far"]
        self.assertEqual(boxes, [1, 2])
        self.assertIn("the clay isn't laid over near, which was taken from so near", said)
        small, laid = self.told["over a white one"]
        self.assertGreater(small, 30, "the reference has a small picture of where that is in its corner")
        self.assertLess(laid, 0.05, "and the clay lies over the reference alone")

    def test_what_the_scene_links_from_a_version_stays(self):
        self.assertEqual(self.told["linked"], [["Pin"], 1])
        self.assertEqual(self.told["forgotten"], ["OBJECT", {}, {}])

    def test_both_sides_at_once(self):
        right, left = self.told["mirrored"]
        self.assertGreater(min(right, left), 20)

    def test_clay_gets_finer_under_the_brush(self):
        moved, many, before = self.told["fine"]
        self.assertGreater(moved, 1e-4)
        self.assertGreater(many, before + 100)
        self.assertEqual(self.told["fine undone"], before)

    def test_it_refuses_a_brush_that_would_end_blender(self):
        """These did, in Blender 5.3.1. By hand it doesn't let anybody."""
        for said, why in zip(self.told["would end it"], [*["only works with Multires"] * 2, "can't do that while fine() is on"], strict=True):
            self.assertIn(f"{why}, so nothing was done", said or "nothing")
        for brush, (said, there) in self.told["would end it with Multires"].items():  # not every Blender has all of them
            why = f"no brush is called {brush}" if not there else "a mask that's painted from code ends Blender, so nothing was done" if brush == "Mask" else f"(can't do that with Multires|can't take up {brush}), so nothing was done"
            self.assertRegex(said or "nothing", why)
        before, after = self.told["settings of a refused one"]
        self.assertEqual(after, before, "nothing was done, so nothing is set otherwise either")
        said, sets, moved = self.told["not with fine()"]
        self.assertIn("can't do that while fine() is on, so nothing was done", said or "nothing", "also where a setting makes such a brush of another")
        self.assertIn("Blender can't take back what Face Set Paint does, so nothing was done", sets or "nothing")
        self.assertGreater(moved, 1e-5, "and it's the same brush as before")
        for said, *_ in self.told["with copies beside it"]:
            self.assertIn("has Multires, and Blender can't cut clay finer", said or "nothing")

    def test_it_refuses_what_would_do_something_else(self):
        for what, words in (("no mesh", "only Root"), ("before a look", "take a picture"), ("two views", "in one view"), ("no brush", "Clay Strips"), ("in front", "Lid lies in front")):
            with self.subTest(what):
                self.assertIn(words, self.told[what] or "nothing")
        self.assertGreater(self.told["beside it"], 1e-4)

    def test_a_look_has_the_reference_beside_the_clay(self):
        self.assertIn("like() takes one", self.told["none yet"][0])
        self.assertIn('clay.like("PICTURE", (0, 0))', self.told["none yet"][-1])
        seen = self.told["pairs"]
        self.assertEqual(seen["beside"][:2], ["front, from just there", "side, from just there"])
        self.assertRegex(seen["beside"][2], r"^no reference from there\. The nearest is \w+, \d+ degrees away")
        self.assertRegex(seen["beside"][3], r"^front, taken 10 degrees from there")
        X, Y, Z = 0.02, -0.043, 0.015  # where the red square is on the ball, 11 cm of which are shown
        for mark, (across, up) in zip(self.told["marks"], ((X / (1 + Y), Z / (1 + Y)), (Y, Z), (X / (1 + Y), Z / (1 + Y))), strict=True):
            self.assertAlmostEqual(mark[0], across / 0.11, delta=0.006)
            self.assertAlmostEqual(mark[1], up / 0.11, delta=0.006)

    def test_a_scene_in_centimetres_has_the_same_places_in_its_pictures(self):
        across, up, _, _ = self.told["other units"]
        self.assertAlmostEqual(across, 100 * (0.02 / (1 - 0.043) - 0.02), delta=0.05)
        self.assertAlmostEqual(up, 100 * (0.015 / (1 - 0.043) - 0.015), delta=0.05)

    def test_one_of_the_whole_thing_is_as_large_as_the_clay(self):
        self.assertEqual(self.told["whole"], ["above, from just there"])
        across, up, high, _ = self.told["whole marks"]
        self.assertAlmostEqual(high, 2 * 0.05 / self.told["whole high"], delta=0.01)
        self.assertAlmostEqual(across, 0, delta=0.01)
        self.assertAlmostEqual(up, 0, delta=0.01)

    def test_strokes_go_into_the_clay_and_not_into_the_reference(self):
        self.assertLess(math.dist(self.told["in a pair"], (0.05, 0, 0)), 0.002)
        self.assertLess(math.dist(self.told["in red and blue"], (0.05, 0, 0)), 0.002)
        self.assertIn("A reference lies left of its clay", self.told["on a reference"])

    def test_one_side_has_the_clay_on_top_of_its_reference(self):
        many, landed = self.told["on top"]
        self.assertEqual(many, 3)
        self.assertLess(math.dist(landed, (0, -0.05, 0)), 0.002)
        on, off = self.told["orange"]
        self.assertGreater(on, 0.15)
        self.assertAlmostEqual(off, 0, delta=0.02)
        self.assertEqual(self.told["not on top"], [3, 2, 2], "from about there, but not from 20 degrees round, and never over one that's wrong about places")

    def test_a_picture_in_red_and_blue_shows_what_stands_out(self):
        red, landed = self.told["raised"]
        self.assertLess(math.hypot(*red[:2]), 0.02, "the middle of the ball")
        self.assertGreater(red[2], 0.3)
        self.assertLess(math.dist(landed, (0, -0.05, 0)), 0.002, "and a stroke can go into it")

    def test_what_is_hidden_inside_shows_through_the_clay(self):
        said, those, through, plain, where, coloured, mode, wrong = self.told["inside"]
        self.assertIn("Bone lies hidden inside the clay", said)
        self.assertIn("clay.look((0, 0), inside=True)", said)
        self.assertEqual(those, {"Bone": "blue"})
        self.assertLess(math.hypot(*through[:2]), 0.02)
        self.assertAlmostEqual(through[2], 0.02 / 0.112, delta=0.02)
        self.assertIsNone(plain, "but only in the picture that's for it")
        self.assertEqual((where, coloured, mode), (["Under"], True, "SCULPT"), "all of it is as it was")
        self.assertIn("no other mesh is called Bonne", wrong)
        self.assertEqual(self.told["much larger"]["inside"], {"Pin": "blue"})
        self.assertIn("Bone, hidden as well and much larger than Root", self.told["much larger"]["not shown"])

    def test_a_look_ends_with_the_next_step(self):
        self.assertIn("nobody has looked from these sides since the last stroke: clay.look(", self.told["next"][0])
        self.assertIn(self.told["next"][0] + "\n", self.told["printed"], "whoever keeps only some of the answer still gets it")
        self.assertIsNotNone(self.told["above"], "and it stands on the picture")

    def test_a_view_can_be_asked_for_by_its_reference(self):
        self.assertEqual(self.told["named"], ["quarter, from just there"])
        half = 0.05 / math.sqrt(2)
        self.assertLess(math.dist(self.told["from there"], (half, -half, 0)), 0.002)
        self.assertIn("only front, quarter, side, above", self.told["no such"])

    def test_a_reference_asked_for_by_name_comes_upright_and_no_other(self):
        self.assertEqual(self.told["held askew"], ["turned, from just there"])
        across, up, _, _ = self.told["askew mark"]
        self.assertAlmostEqual(across, 0.02 / (1 - 0.043) / 0.11, delta=0.006)
        self.assertAlmostEqual(up, 0.015 / (1 - 0.043) / 0.11, delta=0.006)

    def test_a_picture_is_never_written_over_another_file(self):
        self.assertIn("is a reference, and it stays as it is", self.told["over a reference"])
        self.assertIn("has to be a .png", self.told["over a file"])
        self.assertTrue(self.told["reference kept"])

    def test_only_what_is_being_sculpted_is_ever_changed(self):
        for said in self.told["not the one"]:
            self.assertIn("Root isn't what's being sculpted any more, so nothing was done", said or "nothing")
        self.assertEqual(self.told["left alone"], [0, True, "OBJECT"])
        self.assertIn("Lid is scaled by [1.0, 1.0, 2.0]", self.told["scaled"])

    def test_only_its_own_strokes_are_taken_back(self):
        self.assertIn("something else has changed Root", self.told["somebody else's"])
        self.assertIn("can be taken back", self.told["undo nothing"])

    def test_a_large_flat_face_is_hit_too(self):
        self.assertIsNotNone(self.told["large faces"])
        self.assertAlmostEqual(self.told["large faces"][1], -0.09, delta=0.001)

    def test_the_clay_can_be_alone(self):
        self.assertEqual(self.told["alone"], [False, False])

    def test_what_sight_measured_is_found_with_the_file(self):
        self.assertEqual(self.told["found again"], ["front, from just there"])

    def test_a_look_says_what_the_card_asks_for(self):
        self.assertEqual(self.told["card"], [["card.md: root of a tree question 4, parts", "- to do now its ends"], ["card.md: root of a tree question 4, parts"]])
        self.assertEqual(self.told["next card"][0], "card.md: root of a tree question 5, joining")
        self.assertEqual(self.told["named card"][0], "ear.md: ear, question 3")

    def test_a_look_says_which_sides_nobody_has_seen_since_the_last_stroke(self):
        there = "nobody has looked from these sides since the last stroke: clay.look("
        self.assertEqual(self.told["unseen"][:2], [there + "(-90, 0), (180, 0), (0, 90), (0, -90))", there + "(0, 90), (0, -90))"])
        self.assertIn('no reference was taken from about here. These are where some were: clay.look("', self.told["unseen"][2])

    def test_a_look_after_a_change_shows_it_before_and_now(self):
        self.assertEqual(self.told["at first"], 3, "clay, the same in red and blue, and on top of its reference")
        said, far, middle, shown, tall, boxes = self.told["stroke"]
        self.assertEqual(said["views"], ["where it changed, from (0, 0)", "the same place from farther round, (60, 0)"])
        self.assertIn("since the last look Root moved by up to", said["changed"])
        self.assertAlmostEqual(float(re.search(r"up to ([\d.]+) mm", said["changed"])[1]) / 1000, far, delta=0.0001)
        self.assertLess(math.dist(middle, shown), 0.001, "the place that changed is in the middle")
        self.assertLess(tall, 0.03, "and fills the picture")
        self.assertEqual(boxes, 1)

    def test_before_stays_until_something_changes_again(self):
        told_again, apart, level, new = self.told["still there"]
        self.assertFalse(told_again, "it's said once")
        self.assertGreater(apart, 1e-5, "but both are still there from any side")
        self.assertTrue(level, "side by side")
        self.assertTrue(new, "and no picture is written over the last one")
        self.assertIn("Root moved by up to", self.told["taken back"])

    def test_a_change_by_code_is_noticed_and_looked_at_from_where_it_shows(self):
        said, toward, mode = self.told["by code"]
        self.assertIn("Root moved by up to 4 mm", said)
        self.assertGreater(toward[1], 0.5, "from behind")
        self.assertEqual(mode, "OBJECT")

    def test_other_meshes_are_noticed_too(self):
        said, chosen, there, lid, pin = self.told["others"]
        self.assertIn("new since the last look: Cap", said)
        self.assertIn("gone or hidden since the last look: Pin", said)
        self.assertRegex(said, r"moved: Lid by up to (1 cm|1\.0 cm|10 mm)")
        self.assertEqual((chosen, there, lid, pin), (True, ["Cap", "Lid", "Pin", "Root"], True, False), "and all of it is as it was")
        self.assertIn("since the last look Lid moved by up to 2 mm", self.told["only another"])
        self.assertIn("gone or hidden since the last look: Sheet", self.told["deleted"])
        self.assertIn("since the last look Cap moved by up to 3 mm", self.told["taken up after"])

    def test_what_changed_is_shown_whole_however_few_points_it_has(self):
        box, bent, lid, apart, face, doubled = ((0, 0, 0.2), 3**0.5, 2.4), ((-0.15, 0, 0.2), 3**0.5, 2.4), ((0, -0.55, 0), 0.4, 0.7), ((0.1, -1, 0.1), 4.2, 4.7), ((0.5, 0, 0.2), 2**0.5, 2.4), ((2.1, -1, 0.1), 0.2, 0.5)
        for (tall, middle), (where, least, most) in zip(self.told["few points"], [box, bent, lid, lid, apart, apart, face, doubled], strict=True):
            self.assertLess(math.dist(middle, where), 0.01)
            self.assertGreater(tall, least)  # as far as it goes from one corner to another, or from side to side
            self.assertLess(tall, most)

    def test_any_version_can_stand_beside_it(self):
        self.assertEqual(self.told["the same"], "nothing differs from changes.blend that anybody could see")
        for said, name in (self.told["the start"], "the start"), (self.told["a file"][0], "changes.blend"):
            self.assertIn(f"not there in {name}: Cap", said)
            self.assertIn("Lid by up to 1.2 cm", said)
        self.assertIn("only in the start: Pin", self.told["the start"])
        self.assertEqual(self.told["a file"][1:], [["Cap", "Lid", "Pin", "Root"], []], "and nothing of that file stays here")
        self.assertIn("neither a mesh in this file nor a .blend", self.told["no such version"][0])
        self.assertRegex(self.told["no such version"][1], r"no Rood in changes\.blend, only .*Root")
        self.assertGreater(self.told["best so far"], 0.001, "what the card calls the best stands there without being asked for")

    def test_multires_clay_is_read_without_losing_its_strokes(self):
        for x in "0.3", "0.7":
            said, still, levels = self.told[f"multires {x}"]
            self.assertIn("since the last look it moved by up to", said)
            self.assertEqual((still, levels), (True, 1))
        self.assertIn("it moved by up to", self.told["multires back"])
        self.assertEqual(self.told["face sets with Multires"], [2, 1, False, 1, True], "one after the other, the face sets first")

    def test_with_multires_nobody_elses_work_is_taken_back(self):
        said, back = self.told["nothing to see"]
        self.assertIsNone(said, "even an empty stroke has its own step")
        self.assertTrue(back, "after which it works again")
        for (said, *rest), why, sets in zip(self.told["after several at once"], ("something else was done in this Blender since that stroke", "something else has changed Many since the last stroke"), (1, 2), strict=True):
            self.assertIn(why, said or "")
            self.assertIn("othing was done", said)
            self.assertEqual(rest, [sets, True, True, 1, False, False, True], "what they did is still there, and once they take it back themselves, just as many strokes go as were asked for")

    def test_brushes_that_work_on_the_mesh_itself_work_as_without_multires(self):
        for moved, masked, said, left in self.told["without its levels"]:
            self.assertGreater(moved or 0, 0.0001)
            self.assertGreater(masked, 0.1)
            self.assertIn("it moved by up to", said)
            self.assertEqual(left, 0)

    def test_a_reference_that_cannot_be_placed_is_refused(self):
        self.assertIn("no plain background", self.told["no ground"])
        self.assertIn("which side it shows", self.told["no side"])
        self.assertIn("isn't what sight.py wrote", self.told["not measured"])

    def test_the_lamp_stands_where_it_is_asked_to(self):
        left, right = self.told["light right"]
        self.assertGreater(right, left + 0.1)
        left, right = self.told["light left"]
        self.assertGreater(left, right + 0.1)

    def test_afterwards_the_view_is_as_before(self):
        self.assertEqual(self.told["after"], self.told["shown"])
        self.assertEqual(self.told["mode"], "OBJECT")

    def test_it_goes_on_in_another_file(self):
        self.assertTrue(self.told["same again"])
        self.assertGreater(self.told["opened again"], 1e-4)


if __name__ == "__main__":
    unittest.main()
