"""Changes one thing after another in a small made-up plugin, and sees which of its tests changed.py runs again."""

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPTS = "skills/game-assets/scripts"
FILES = {
    f"{SCRIPTS}/cups.py": '''"""Cups."""
from functools import lru_cache
from pathlib import Path

import tables
from tables import HANDLES

LISTED = {}


def listed(says):
    def on_it(make):
        LISTED[make.__name__] = says
        return make

    return on_it


class Cup:
    """Holds something."""

    deep = 3

    def full(self):
        """How much goes in."""
        return self.deep * 2


class Mug(Cup):
    pass


@listed(says="a small one")
def small():
    return Mug().full()


@listed(says="a large one")
def large():
    # as large as it gets
    return tables.SIZES["large"] * 2


@lru_cache(None)
def known():
    return handles()


def handles():
    return HANDLES + 1


def words():
    return Path(__file__).with_name("words.txt").read_text().split()


def saucers():
    return sorted(path.stem for path in Path(__file__).with_name("saucers").glob("*.txt"))
''',
    f"{SCRIPTS}/tables.py": 'SIZES = {"small": 1, "large": 9}\nHANDLES = 1\nUNUSED = 5\n',
    f"{SCRIPTS}/words.txt": "cup mug",
    f"{SCRIPTS}/saucers/blue.txt": "blue",
    f"{SCRIPTS}/run.py": "import sys\n\nimport cups\n\nprint(cups.small() if sys.argv[1] == 'small' else cups.large())\n",
    "tests/test_tools_cups.py": '''from pathlib import Path
import subprocess
import sys
import unittest

KIT = Path(__file__).resolve().parents[1] / "skills/game-assets/scripts"
sys.path.insert(0, str(KIT))
import cups


class Cups(unittest.TestCase):
    def test_small(self):
        self.assertGreater(cups.small(), 0)

    def test_large(self):
        self.assertGreater(cups.large(), 0)

    def test_large_from_outside(self):
        self.assertGreater(int(subprocess.run([sys.executable, KIT / "run.py", "large"], capture_output=True, text=True).stdout), 0)

    def test_known_one(self):
        self.assertGreater(cups.known(), 0)

    def test_known_two(self):
        self.assertGreater(cups.known(), 0)

    def test_words(self):
        self.assertTrue(cups.words())

    def test_saucers(self):
        self.assertTrue(cups.saucers())

    def test_list(self):
        self.assertTrue(all(cups.LISTED.values()))
''',
}
ALL = {"small", "large", "large_from_outside", "known_one", "known_two", "words", "saucers", "list"}


class Changed(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.home = Path(room.name).resolve() / "plugin"
        for name, text in FILES.items():
            self.write(name, text)
        shutil.copy(HERE / "changed.py", self.home / "tests")
        shutil.copytree(HERE / "reach", self.home / "tests" / "reach", ignore=shutil.ignore_patterns("__pycache__"))
        self.env = dict(os.environ, REACH_KEPT=str(self.home.parent / "kept"))

    def write(self, name, text):
        (self.home / name).parent.mkdir(parents=True, exist_ok=True)
        (self.home / name).write_text(text, encoding="utf-8")

    @contextmanager
    def changed(self, name, old, new):
        """Has it otherwise for as long as this lasts."""
        text = (self.home / name).read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1, old)
        self.write(name, text.replace(old, new))
        try:
            yield
        finally:
            self.write(name, text)

    def go(self, *args, ok=True):
        done = subprocess.run([sys.executable, self.home / "tests" / "changed.py", *args], capture_output=True, text=True, env=self.env, timeout=300)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout

    def reached(self, *args):
        """The tests that --say names, one by one. It shows one for each reason, so each is asked for by itself."""
        return {name for name in ALL if not self.go("--say", *args, f"cups.Cups.test_{name}").startswith("0 of 1 ")}

    def test_only_what_a_change_can_reach_runs_again(self):
        self.assertIn("8 passed and 0 failed", self.go())
        self.assertIn("0 of 8 tests can come out otherwise", self.go())
        cups, tables = f"{SCRIPTS}/cups.py", f"{SCRIPTS}/tables.py"
        for what, change, wanted in (
            ("a function", (cups, "Mug().full()", "Mug().full() + 1"), {"small"}),
            ("what a function says about itself, and a comment", (cups, "How much goes in.", "How much it holds.\n        # Or so."), set()),
            ("a value in a class", (cups, "deep = 3", "deep = 4"), {"small"}),
            ("a method that takes the place of an inherited one", (cups, "class Mug(Cup):\n    pass", "class Mug(Cup):\n    def full(self):\n        return 5"), {"small"}),
            ("what somebody used to ask for only once", (cups, "HANDLES + 1", "HANDLES + 2"), {"known_one", "known_two"}),
            ("a value from another file", (tables, "HANDLES = 1", "HANDLES = 2"), {"known_one", "known_two"}),
            ("a value that nobody uses", (tables, "UNUSED = 5", "UNUSED = 6"), set()),
            ("a text", (f"{SCRIPTS}/words.txt", "cup mug", "cup mug jug"), {"words"}),
            ("a test", ("tests/test_tools_cups.py", "assertTrue(cups.words())", "assertEqual(len(cups.words()), 2)"), {"words"}),
            ("where a value comes from", (cups, "from tables import HANDLES", "from tables import UNUSED as HANDLES"), {"known_one", "known_two"}),
            ("what's done when a file is taken in", (cups, "LISTED = {}", 'LISTED = {}\nprint("cups")'), ALL),
        ):
            with self.subTest(what), self.changed(*change):
                self.assertEqual(self.reached(), wanted)
        self.assertEqual(self.reached(), set(), "it's as it was, and that has passed already")
        for what, change, near, far in (
            ("one of several in a table", (tables, '"large": 9', '"large": 8'), {"large", "large_from_outside"}, set()),
            ("one that's new in a table", (tables, '"large": 9', '"large": 9, "huge": 20'), set(), {"large", "large_from_outside"}),
            ("what's said of something on a list", (cups, "a large one", "a very large one"), {"large", "large_from_outside"}, {"list"}),
        ):
            with self.subTest(what), self.changed(*change):
                self.assertEqual(self.reached("--near"), near)
                self.assertEqual(self.reached(), near | far)
        self.write(f"{SCRIPTS}/saucers/red.txt", "red")
        self.assertEqual((self.reached("--near"), self.reached()), (set(), {"saucers"}))

    def test_what_fails_runs_again_and_what_nobody_tests_is_said(self):
        self.go()
        with self.changed(f"{SCRIPTS}/cups.py", 'tables.SIZES["large"] * 2', '-tables.SIZES["large"]'):
            told = self.go(ok=False)
            self.assertRegex(told, r"(?m)^FAILED test_tools_cups\.Cups\.test_large$")
            self.assertIn("0 passed and 2 failed", told)
            self.assertIn("6 left out", told)
            self.assertIn("2 of 8", self.go(ok=False))
        self.write(f"{SCRIPTS}/cups.py", (self.home / SCRIPTS / "cups.py").read_text(encoding="utf-8") + "\n\ndef lid():\n    return 1\n")
        told = self.go()
        self.assertIn("0 of 8", told)
        self.assertRegex(told, r"no test goes through these 1, .*: cups\.py: lid\n")

    def test_what_passed_while_somebody_changed_what_it_goes_through_runs_again(self):
        """Nobody can say then which of the two it saw."""
        with self.changed("tests/test_tools_cups.py", "        self.assertGreater(cups.small(), 0)", f"        self.assertGreater(cups.small(), 0)\n        (KIT / 'tables.py').write_text({FILES[f'{SCRIPTS}/tables.py'].replace('9', '8')!r})"):
            self.assertRegex(self.go("cups.Cups.test_small", "cups.Cups.test_large"), r"(?m)^2 that passed run again the next time, since a file that they go through was changed meanwhile$")
            self.assertIn("2 of 2 tests can come out otherwise", self.go("--say", "cups.Cups.test_small", "cups.Cups.test_large"))

    def test_it_ends_in_time(self):
        self.assertIn("8 left out, since the time was up", self.go("--minutes", "0"))


if __name__ == "__main__":
    unittest.main()
