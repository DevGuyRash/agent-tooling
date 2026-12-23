"""Changes one thing after another in a small made-up plugin, and sees which of its tests fail then and which of them changed.py runs again."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPTS = "skills/game-assets/scripts"
CUPS, TABLES, LATE, MORE = (f"{SCRIPTS}/{name}.py" for name in ("cups", "tables", "late", "more"))
TEST = "tests/test_tools_cups.py"
FILES = {
    CUPS: '''"""Cups."""
import colorsys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from more import MORE
import tables
from tables import HANDLES

LISTED, SETS = {}, {"tea": 2}
SETS.update(MORE)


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


class Plate(NamedTuple):
    wide: int = 20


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


def deepest():
    from tables import DEEP as D
    return D


def words():
    return Path(__file__).with_name("words.txt").read_text().split()


def saucers():
    return sorted(path.stem for path in Path(__file__).with_name("saucers").glob("*.txt"))
''',
    TABLES: 'SIZES = {"small": 1, "large": 9}\nHANDLES = 1\nDEEP = 7\nUNUSED = 5\n',
    LATE: 'MADE = {}\n\n\ndef made(make):\n    MADE[make.__name__] = 1\n    return make\n\n\n@made\ndef lid():\n    return 4\n\n\nVALUE = 3\n',
    MORE: 'MORE = {"coffee": 6}\n',
    "tests/tables.py": "SIZES = {}\n",  # which is passed by, since ours comes first
    f"{SCRIPTS}/words.txt": "cup mug",
    f"{SCRIPTS}/saucers/blue.txt": "blue",
    f"{SCRIPTS}/run.py": "import sys\n\nimport cups\n\nprint(cups.small() if sys.argv[1] == 'small' else cups.large())\n",
    TEST: '''from pathlib import Path
import subprocess
import sys
import unittest

KIT = Path(__file__).resolve().parents[1] / "skills/game-assets/scripts"
sys.path.insert(0, str(KIT))
import cups


class Cups(unittest.TestCase):
    def test_deepest(self):
        self.assertEqual(cups.deepest(), 7)

    def test_known_one(self):
        self.assertEqual(cups.known(), 2)

    def test_known_two(self):
        self.assertEqual(cups.known(), 2)

    def test_large(self):
        self.assertEqual(cups.large(), 18)

    def test_large_from_outside(self):
        self.assertEqual(int(subprocess.run([sys.executable, KIT / "run.py", "large"], capture_output=True, text=True).stdout), 18)

    def test_late_one(self):
        import late
        self.assertEqual(late.VALUE, 3)

    def test_late_two(self):
        import late
        self.assertEqual((late.VALUE, late.MADE), (3, {"lid": 1}))

    def test_list(self):
        self.assertEqual(list(cups.LISTED), ["small", "large"])

    def test_plate(self):
        self.assertEqual(cups.Plate().wide, 20)

    def test_saucers(self):
        self.assertEqual(cups.saucers(), ["blue"])

    def test_sets(self):
        self.assertEqual(cups.SETS["coffee"], 6)

    def test_sizes(self):
        self.assertEqual(next(iter(cups.tables.SIZES)), "small")

    def test_small(self):
        self.assertEqual(cups.small(), 6)
        self.assertTrue(cups.Mug())

    def test_words(self):
        self.assertEqual(cups.words(), ["cup", "mug"])


another_name_for_it = Cups
''',
}
ALL = set(re.findall(r"def test_(\w+)", FILES[TEST]))


class Changed(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.home = Path(room.name).resolve() / "plugin"
        for name, text in FILES.items():
            self.write(name, text)
        shutil.copy(HERE / "changed.py", self.home / "tests")
        shutil.copytree(HERE / "reach", self.home / "tests" / "reach", ignore=shutil.ignore_patterns("__pycache__"))
        self.env = dict(os.environ, REACH_KEPT=str(self.home.parent / "kept"), PYTHONDONTWRITEBYTECODE="1")

    def write(self, name, text):
        (self.home / name).parent.mkdir(parents=True, exist_ok=True)
        (self.home / name).write_text(text, encoding="utf-8")

    @contextmanager
    def changed(self, *changes):
        """Has it otherwise for as long as this lasts. changes: pairs of what was there and what's there now, each after the name of its file."""
        before = {name: (self.home / name).read_text(encoding="utf-8") if (self.home / name).exists() else None for name in changes[::3]}
        for name, old, new in zip(changes[::3], changes[1::3], changes[2::3]):
            text = before[name] or ""
            self.assertEqual(text.count(old), 1 if old else text.count(old), old)
            self.write(name, text.replace(old, new) if old else text + new)
        try:
            yield
        finally:
            for name, text in before.items():
                self.write(name, text) if text is not None else (self.home / name).unlink()

    def go(self, *args, ok=True, **env):
        done = subprocess.run([sys.executable, self.home / "tests" / "changed.py", *args], capture_output=True, text=True, env={**self.env, **env}, timeout=300)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout

    def reached(self, **env):
        """The tests that it would run now."""
        asks = "import json, changed\nfiles = changed.Files()\nprint(json.dumps([test for test in changed.every() if not any(one['with'] == changed.about(one['blender']) and not changed.why(one, files) for one in changed.records(test))]))"
        done = subprocess.run([sys.executable, "-c", asks], cwd=self.home / "tests", capture_output=True, text=True, env={**self.env, **env}, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr)
        names = json.loads(done.stdout)
        return ALL if any("_FailedTest" in name for name in names) else {name.rpartition(".test_")[2] for name in names}  # the whole file can't be taken in, and that's one failure

    def failing(self):
        """The tests that really fail now."""
        done = subprocess.run([sys.executable, "-m", "unittest", "test_tools_cups"], cwd=self.home / "tests", capture_output=True, text=True, env=self.env, timeout=300)
        return ALL if "_FailedTest" in done.stderr or "\nRan " not in done.stderr else set(re.findall(r"(?m)^(?:FAIL|ERROR): test_(\w+) ", done.stderr)) | (ALL if re.search(r"(?m)^ERROR: setUpClass", done.stderr) else set())

    def test_what_a_function_does_counts_for_those_who_go_through_it(self):
        self.write(".gitignore", ".DS_Store\n")
        subprocess.run(["git", "init", "-q", self.home], check=True)
        self.assertIn(f"{len(ALL)} passed and 0 failed", self.go())
        self.assertIn(f"0 of {len(ALL)} tests can come out otherwise", self.go())
        for what, change, wanted, fails in (
            ("a function", (CUPS, "Mug().full()", "Mug().full() + 1"), {"small"}, {"small"}),
            ("a method", (CUPS, "self.deep * 2", "self.deep * 3"), {"small"}, {"small"}),
            ("what one says about itself", (CUPS, "How much goes in.", "How much it holds."), {"small"}, set()),
            ("a comment", (CUPS, "as large as it gets", "larger than that"), set(), set()),
            ("one that's asked only once", (CUPS, "HANDLES + 1", "HANDLES + 2"), {"known_one", "known_two"}, {"known_one", "known_two"}),
            ("a test", (TEST, 'cups.words(), ["cup", "mug"]', 'len(cups.words()), 3'), {"words"}, {"words"}),
            ("a text", (f"{SCRIPTS}/words.txt", "cup mug", "cup mug jug"), {"words"}, {"words"}),
            ("another file in a folder", (f"{SCRIPTS}/saucers/red.txt", "", "red"), {"saucers"}, {"saucers"}),
            ("one with a dot in front of its name", (f"{SCRIPTS}/saucers/.red.txt", "", "red"), {"saucers"}, {"saucers"}),
            ("one that git leaves out", (f"{SCRIPTS}/saucers/.DS_Store", "", "a Mac was here"), set(), set()),
        ):
            with self.subTest(what), self.changed(*change):
                self.assertEqual((self.reached(), self.failing()), (wanted, fails))
        self.assertEqual(self.reached(), set(), "it's as it was, and that has passed already")

    def test_anything_else_in_a_file_counts_for_all_that_take_it_in(self):
        """Each of these makes a test fail that nobody would have thought of from what it goes through."""
        self.go()
        for what, change in (
            ("a constructor, which nobody calls by its name", (CUPS, "class Mug(Cup):\n    pass", "class Mug(Cup):\n    def __init__(self):\n        raise ValueError")),
            ("whether something counts as true", (CUPS, "class Mug(Cup):\n    pass", "class Mug(Cup):\n    def __bool__(self):\n        return False")),
            ("a method that takes the place of an inherited one", (CUPS, "class Mug(Cup):\n    pass", "class Mug(Cup):\n    def full(self):\n        return 5")),
            ("an import that nobody uses, of something that isn't there", (CUPS, "import tables\n", "import tables\nimport nothing_like_it\n")),
            ("a function that has to be waited for now", (CUPS, "def small():", "async def small():")),
            ("a function that gives back one thing after the other now", (CUPS, "return Mug().full()", "yield Mug().full()")),
            ("what stands over a function", (CUPS, '@listed(says="a small one")\n', "")),
            ("what a function takes", (CUPS, "def handles():", "def handles(more):")),
            ("a value in a class", (CUPS, "deep = 3", "deep = 4")),
            ("the usual value of a field", (CUPS, "wide: int = 20", "wide: int = 21")),
            ("the order of a table", (TABLES, '"small": 1, "large": 9', '"large": 9, "small": 1')),
            ("a value that a function takes in under another name", (TABLES, "DEEP = 7", "DEEP = 8")),
            ("a value that goes into another at the top of a file", (MORE, '"coffee": 6', '"coffee": 7')),
            ("what's done before each test", (TEST, "class Cups(unittest.TestCase):\n", "class Cups(unittest.TestCase):\n    def setUp(self):\n        raise ValueError\n\n")),
            ("a file of ours that takes the place of one of Python's", (f"{SCRIPTS}/colorsys.py", "", "raise ValueError\n")),
            ("a folder that takes the place of a file", (f"{SCRIPTS}/tables/__init__.py", "", "")),
        ):
            with self.subTest(what), self.changed(*change):
                fails = self.failing()
                self.assertTrue(fails)
                self.assertLessEqual(fails, self.reached())
                self.assertRegex(self.go(ok=False), r"(?m)^FAILED ")
        self.go()
        for what, change in (
            ("a value", (LATE, "VALUE = 3", "VALUE = 4")),
            ("what puts something on a list", (LATE, "MADE[make.__name__] = 1", "MADE[make.__name__] = 2")),
            ("something that can be read and not run, in a function that nobody calls,", (LATE, "return 4", "break")),
        ):
            with self.subTest(f"{what} in a file that only the first of two tests takes in"), self.changed(*change):
                self.assertIn("late_two", self.failing())
                self.assertLessEqual(self.failing(), self.reached())
        with self.changed(TABLES, "UNUSED = 5", "UNUSED = 6"):
            self.assertEqual(self.reached(), ALL, "nobody can tell that it's used nowhere")
        self.assertEqual(self.reached(THROWN="5000"), ALL, "a setting that makes other tests of them")

    def test_what_fails_runs_again_and_what_nobody_tests_is_said(self):
        self.go()
        with self.changed(CUPS, 'tables.SIZES["large"] * 2', '-tables.SIZES["large"]'):
            told = self.go(ok=False)
            self.assertRegex(told, r"(?m)^FAILED test_tools_cups\.Cups\.test_large$")
            self.assertIn("0 passed and 2 failed", told)
            self.assertIn(f"{len(ALL) - 2} left out", told)
            self.assertIn(f"2 of {len(ALL)}", self.go(ok=False))
        self.write(CUPS, (self.home / CUPS).read_text(encoding="utf-8") + "\n\ndef lid():\n    return 1\n")
        told = self.go()
        self.assertIn(f"{len(ALL)} passed", told)
        self.assertRegex(told, r"no test goes through these 1, .*: cups\.py: lid\n")
        self.assertNotIn("no test goes through", self.go())

    def test_what_goes_wrong_round_the_tests_is_a_failure_and_nothing_is_kept_of_them(self):
        for what, change in (
            ("clearing up", "    @classmethod\n    def tearDownClass(cls):\n        raise ValueError\n\n"),
            ("the end of the program", "    def tearDown(self):\n        import atexit, os\n        atexit.register(os._exit, 3)\n\n"),
            ("an end that looks as if all was well", "    def tearDown(self):\n        import os\n        os._exit(0)\n\n"),
        ):
            with self.subTest(what), self.changed(TEST, "class Cups(unittest.TestCase):\n", "class Cups(unittest.TestCase):\n" + change):
                self.assertRegex(self.go(ok=False), r"(?m)^FAILED test_tools_cups\.Cups$")
                self.assertEqual(self.reached(), ALL)

    def test_a_program_that_says_nothing_of_itself_has_its_test_run_again(self):
        """Such as a Python that's told to leave out whatever it's asked to take in, or a Blender whose start goes wrong. However it's started, by a file or by a line."""
        blender, other = self.home / "blender", self.home / "b3d"
        for file in blender, other:
            file.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            file.chmod(0o755)
        self.env["BLENDER"] = str(other)
        for what, command in (
            ("a python", '[sys.executable, "-I", "-c", "1"]'),
            ("a blender", f'[{str(blender)!r}, "-b", "--python-expr", "1"]'),
            ("one that is run by a blender", f'[{str(blender)!r}, "-b", "-P", "one.py"]'),
            ("a blender that goes by another name", f'[{str(other)!r}, "-b"]'),
            ("a blender beside a python that nobody has counted", f'[{str(blender)!r}, "-b"]); subprocess.run(["sh", "-c", f"exec {{sys.executable}} -c 1"]'),
        ):
            if os.name == "nt" and what != "a python":
                continue
            with self.subTest(what), self.changed(TEST, "        self.assertEqual(cups.small(), 6)\n", f"        self.assertEqual(cups.small(), 6)\n        subprocess.run({command})\n"):
                self.assertRegex(self.go("cups.Cups.test_small", "cups.Cups.test_plate"), r"(?m)^1 that passed run again the next time, since a program that they started can't say what it goes through")
                self.assertIn("small", self.reached())
                self.assertNotIn("plate", self.reached())

    def test_a_copy_that_was_unpacked_elsewhere_counts_as_ours(self):
        """That's how the packed script runs. It's unpacked while somebody is watching already, into a folder in a folder that's called much the same."""
        for name in "show.py", "photo/worker.py":
            self.write(f"{SCRIPTS}/{name}", "import cups\nprint(cups.large())\n")
        self.write("tests/unpack.py", "import shutil, sys, tempfile\nfrom pathlib import Path\nwith tempfile.TemporaryDirectory(prefix='show-test-') as folder:\n    home = Path(folder, 'show-1')\n"
                                      "    shutil.copytree(sys.argv[1], home)\n    sys.path.insert(0, str(home))\n    import show\n")
        whole = "        self.assertEqual(cups.small(), 6)\n"
        with self.changed(TEST, whole, whole + "        self.assertEqual(subprocess.check_output([sys.executable, Path(__file__).with_name('unpack.py'), KIT], text=True).strip(), '18')\n"):
            self.go()
            self.assertEqual(self.reached(), set())
            with self.changed(CUPS, '["large"] * 2', '["large"] * 3'):
                self.assertEqual(self.reached(), {"large", "large_from_outside", "small"})
            with self.changed(f"{SCRIPTS}/show.py", "print(", "print(1 + "):
                self.assertEqual(self.reached(), {"small"})

    def test_what_passed_while_somebody_changed_what_it_goes_through_runs_again(self):
        """Nobody can say then which of the two it saw."""
        with self.changed(TEST, "        self.assertEqual(cups.small(), 6)\n", f"        self.assertEqual(cups.small(), 6)\n        (KIT / 'tables.py').write_text({FILES[TABLES].replace('9', '8')!r})\n"):
            self.assertRegex(self.go("cups.Cups.test_small", "cups.Cups.test_plate"), r"(?m)^2 that passed run again the next time, since a file that they go through was changed meanwhile$")
            self.assertEqual(self.reached() & {"small", "plate"}, {"small", "plate"})

    def test_it_ends_in_time(self):
        self.assertIn(f"{len(ALL)} left out, since the time was up", self.go("--minutes", "0"))


if __name__ == "__main__":
    unittest.main()
