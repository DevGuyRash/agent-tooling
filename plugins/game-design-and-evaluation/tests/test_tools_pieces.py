"""Builds every set piece by itself, and checks the promises that let a better one take its place: its name, its size, where it stands and what it can do."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent / "pieces"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
sys.path.insert(0, str(KIT))

from worlds import pieces  # noqa: E402


class Told(unittest.TestCase):
    """What can be known without Blender."""

    def test_every_piece_says_what_it_is(self):
        self.assertTrue(pieces.names())
        for name in pieces.names():
            told = pieces.about(name)
            with self.subTest(name):
                for key in ("title", "says", "stands"):
                    self.assertTrue(told[key].strip())
                low, high = told["box"]
                self.assertTrue(all(a < b for a, b in zip(low, high)))
                for what, says in told["does"].items():
                    self.assertTrue(says["says"].startswith(what + "("), f"{what} doesn't say how it's called")
                self.assertLessEqual(told["costs"]["triangles"], 700_000, "too much for one piece of a place")
                self.assertLessEqual(told["costs"]["build"], 20)

    def test_a_wrong_name_is_answered_with_the_right_ones(self):
        with self.assertRaisesRegex(KeyError, "whale"):
            pieces.about("wale")


class Built(unittest.TestCase):
    """What only holds once it's built: one test for each piece."""

    def built(self, name):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "stand.py", name], text=True, capture_output=True, timeout=1500)
        lines = [json.loads(line[5:]) for line in done.stdout.splitlines() if line.startswith("TOLD ")]
        self.assertEqual(len(lines), 1, done.stdout + done.stderr)
        told, about = lines[0], pieces.about(name)
        size = max(b - a for a, b in zip(*about["box"]))
        for real, said in zip(told["box"], about["box"]):
            for a, b in zip(real, said):
                self.assertAlmostEqual(a, b, delta=0.015 * size, msg=f"its size or the spot it stands on isn't what it says: {told['box']}")
        self.assertLess(told["moved"], 0.002 * size, "elsewhere it's another thing, or not where it says")
        self.assertLess(told["turned"], 0.002 * size)
        self.assertEqual(told["worked out"], 1, "two of a kind were worked out twice")
        self.assertLessEqual(told["triangles"], about["costs"]["triangles"] * 1.1)
        self.assertEqual(told["loose"], [], "parts without a material")
        self.assertEqual(told["missing"], [], "what it says it has and hasn't")
        self.assertEqual(told["left behind"], [])
        for what, did in told["does"].items():
            with self.subTest(piece=name, does=what):
                self.assertLess(did["jump"], 1e-3, "the loop doesn't end where it began")
                self.assertGreater(did["moves"], 0.002)
                self.assertLess(did["torn"], 0.004, "some of it hangs on a joint that isn't its own")
                self.assertLess(did["drawn"], 5e-4, "some of it is drawn out, as short strands are in too much wind")
                self.assertLess(did["sinks"], 0.01, "what it stands on runs into the ground")
                for real, said in zip(did["box"], about["does"][what].get("box", about["box"])):
                    for a, b in zip(real, said):
                        self.assertAlmostEqual(a, b, delta=0.03 * size, msg=f"it needs other room than it says: {did['box']}")
        if "looks" in told:
            self.assertLess(told["looks"]["off"], 8, "its eyes don't meet the spot it was told to look at")
            self.assertEqual(told["looks"]["glows"][0], 0, "its eyes light its face before it looks")
            self.assertGreater(told["looks"]["glows"][1], 0)
        for near, afar in zip(*(told["kinds"][one] for one in ("fine", "coarse"))) if "kinds" in told else ():
            self.assertLessEqual(near["triangles"], about["costs"]["triangles"] * 1.1)
            self.assertLess(afar["triangles"], near["triangles"] / 4, "seen from afar it costs as much as from close by")
            self.assertEqual(near["at"], [0, 0, 0])
            for a, b in zip(near["size"], afar["size"]):
                self.assertAlmostEqual(a, b, delta=0.1 * size, msg="from afar it's another one")
        if "kinds" in told:
            self.assertEqual(len({one["triangles"] for one in told["kinds"]["fine"]}), 4, "two kinds are alike")
        self.assertLess(told["together"]["jump"], 1e-3)
        self.assertLess(told["together"]["lost"], 1e-6, "one movement undid what another one did")


def _test(name):
    return lambda self: self.built(name)


for one in pieces.names():
    setattr(Built, "test_" + one.replace("-", "_"), _test(one))


if __name__ == "__main__":
    unittest.main()
