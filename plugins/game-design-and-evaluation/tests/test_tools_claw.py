"""Plays the claw machine: as numbers with things of awkward forms, and by its command, as somebody would who wants to win for once."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "claw"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
CUBE = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\nf 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n"


class Round(unittest.TestCase):
    """What has to hold in every round, whatever the claw is after."""

    @classmethod
    def setUpClass(cls):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "play.py"], text=True, capture_output=True, timeout=1500)
        cls.said = done.stdout + done.stderr
        cls.rounds = [json.loads(line[6:]) for line in done.stdout.splitlines() if line.startswith("ROUND ")]
        cls.same = next((json.loads(line[5:]) for line in done.stdout.splitlines() if line.startswith("SAME ")), None)

    def setUp(self):
        self.assertEqual(len(self.rounds), 22, self.said)

    def test_nothing_goes_through_a_wall_or_the_floor(self):
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertLess(one["wide"], 1.03)
                self.assertLess(one["deep"], 0.58)
                self.assertGreater(one["lowest"], -0.04)
                self.assertLess(one["highest"], 1.8)

    def test_it_ends_where_it_began_and_lies_still_there(self):
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertEqual(one["ends"], 0)
                self.assertLess(one["still"], 0.008, "it's still moving when the round is over")

    def test_the_claw_closes_round_it_and_not_on_air(self):
        """Even if a sword or an arm is in the way that's raised above it."""
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertGreater(one["grips"], 0.05)

    def test_on_the_rim_it_leans_slowly(self):
        """What somebody's hand does would be seen at once if it jerked. Before it was calmed down it went up to 190 degrees a second."""
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertLess(one["sways"], 110)

    def test_nothing_jumps(self):
        """In a 24th of a second something that falls the height of the machine gets no farther than 25 cm."""
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertLess(one["fastest"], 0.25)

    def test_what_falls_back_doesnt_fly(self):
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertLess(one["flies"], 0.5 if one["thing"] == "an arch" else 0.2)  # that one has a leg on either side of the rim, so it has to hop

    def test_in_the_best_moment_it_hangs_where_the_camera_looks(self):
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                for real, wanted in zip(one["best"], (-0.20, -0.20, 1.0)):
                    self.assertAlmostEqual(real, wanted, delta=0.09)

    def test_who_loses_ends_among_the_toys_and_who_wins_is_followed_by_another(self):
        for one in self.rounds:
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertLess(one["over"], 0.6 if one["thing"] == "an arch" else 0.05, "part of it hangs over the chute")  # an arch can stay on the rim, with a leg on either side
                self.assertGreater(one["gives"], 0.03, "the toys don't feel it")

    def test_a_prize_lies_in_the_chute_for_a_while(self):
        for one in filter(lambda one: one["wins"], self.rounds):
            with self.subTest(thing=one["thing"], wins=one["wins"]):
                self.assertGreater(one["inside"], 0.98, "a part of it is outside, and goes through the wall when the floor opens")
                self.assertTrue(-0.06 < one["floor"][0] <= one["floor"][1] < 0.12, one["floor"])
                self.assertLess(one["won"] + 1.1, one["drops"][0], "the next one drops before anybody has seen what was won")

    def test_the_same_seed_is_the_same_round(self):
        self.assertTrue(self.same["same"])
        self.assertGreater(self.same["other"], 0.001, "another seed changes nothing")

    def test_a_film_of_six_pictures_is_a_round_too(self):
        self.assertEqual((self.same["few"], self.same["sound"]), (6, True))


class Seen(unittest.TestCase):
    """What's awkward about a model that somebody brings, in the whole place and not only as numbers."""

    @classmethod
    def setUpClass(cls):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "seen.py"], text=True, capture_output=True, timeout=1500)
        cls.said = done.stdout + done.stderr
        cls.told = {line.split(" ", 1)[0]: json.loads(line.split(" ", 1)[1]) for line in done.stdout.splitlines() if line.startswith(("WINS ", "EDGES ", "BROKE ", "SHOWN ", "FLAT ", "FLOOR "))}

    def setUp(self):
        self.assertEqual(set(self.told), {"WINS", "EDGES", "BROKE", "SHOWN", "FLAT", "FLOOR"}, self.said)

    def test_a_card_without_thickness_leaves_the_machine_in_the_picture(self):
        self.assertEqual(len(self.told["FLAT"]), 3)
        for flat, off in zip("xyz", self.told["FLAT"]):
            with self.subTest(flat=flat):
                self.assertLess(off, 5e-5, "the camera stands elsewhere than for one that's all but flat")

    def test_what_is_won_lies_in_the_real_machine_for_a_second(self):
        self.assertGreater(self.told["WINS"]["seconds"], 1.0)
        self.assertLess(self.told["WINS"]["still"], 0.008, "it's still bouncing half a second after it has landed")  # a last little rocking is as it should be

    def test_a_point_that_nobody_sees_changes_nothing(self):
        self.assertLess(self.told["WINS"]["loose"], 1e-4)

    def test_what_somebody_has_put_aside_is_shown_nowhere(self):
        """The sign shows the model a second time, and in the same file there may be an older version in a collection that's left out."""
        self.assertGreater(self.told["SHOWN"]["model"], 1, "the sign doesn't show it")
        self.assertEqual(self.told["SHOWN"]["aside"], 0)

    def test_everybody_in_the_heap_stands_on_the_floor_and_not_in_it(self):
        """Also somebody tall on thin legs, who once stood in it up to the knees, and also while the model lies on them. Plush gives way a little."""
        for whose, least in ("toys", 20), ("others", 2):
            deep = self.told["FLOOR"][whose]
            self.assertGreaterEqual(len(deep), least, self.said)
            self.assertLess(max(deep.values()), 0.04, max(deep, key=deep.get))

    def test_it_says_both_how_it_ended_and_who_isnt_in_the_heap(self):
        self.assertIn("--seed", self.told["FLOOR"]["note"])
        self.assertIn("nobody", self.told["FLOOR"]["note"])

    def test_it_ends_alike_whatever_stands_beside_it(self):
        """A picture is drawn with a box round all the models, and a film with one round the first. Both have to name the same seed."""
        self.assertIn("--seed", self.told["SHOWN"]["notes"][0])
        self.assertEqual(*self.told["SHOWN"]["notes"])

    def test_a_model_without_a_surface_is_refused_in_words(self):
        self.assertIn("no surface", self.told["EDGES"]["said"])
        self.assertTrue(self.told["EDGES"]["parent"], "it still hangs on a place that's gone")

    def test_a_build_that_breaks_off_leaves_no_picture_behind(self):
        self.assertEqual(self.told["BROKE"], dict(broke=True, left={}))


class Workers(unittest.TestCase):
    def test_two_blenders_that_draw_one_film_play_the_same_round(self):
        def printed(threads):
            done = subprocess.run([sys.executable, KIT / "run.py", HERE / "play.py", "--print"], text=True, capture_output=True, timeout=1500, env=dict(os.environ, OMP_NUM_THREADS=threads, OPENBLAS_NUM_THREADS=threads))
            return [line for line in done.stdout.splitlines() if line.startswith("PRINT ")] or done.stdout + done.stderr

        with ThreadPoolExecutor(2) as pool:
            one, other = pool.map(printed, "14")
        self.assertEqual(len(one), 1, one)
        self.assertEqual(one, other)


class Asked(unittest.TestCase):
    """The command. It says which seed ends the other way, and that has to be true."""

    def test_the_seed_it_names_ends_the_other_way(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder, "box.obj")
            model.write_text(CUBE)

            def ask(*more, place="claw-machine"):
                done = subprocess.run([sys.executable, KIT / "worlds", place, model, "-o", Path(folder, "x.blend"), "--loop", "1", "--fps", "6", "--detail", "0.2", *more], text=True, capture_output=True, timeout=1500)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                return done.stdout

            told = ask()
            other = re.search(r"With --seed (\d+) it (gets away|falls into the chute)", told)
            self.assertIsNotNone(other, told)
            self.assertIn({"gets away": "It got away this time", "falls into the chute": "It fell into the chute"}[other[2]], ask("--seed", other[1]))
            self.assertNotIn("--seed", ask(place="claw-machine-that-wins"), "nothing is left to chance when somebody asks for an ending")


if __name__ == "__main__":
    unittest.main()
