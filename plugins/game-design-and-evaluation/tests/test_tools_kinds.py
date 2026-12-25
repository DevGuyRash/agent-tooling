"""Holds everything there is of each kind to what all of its kind have to fulfil. Whatever is added gets its tests here by being there, so only what's special about it needs one of its own. What backgrounds,
looks, parts and numbers have to fulfil is said in the script, in checks/, since --check holds somebody's own file to the same. For set-ups of light and coats it's said here."""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
sys.path.insert(0, str(KIT))

import asking  # noqa: E402
import checks  # noqa: E402
from checks import invented, laid, numbers, pages, systems  # noqa: E402
from facts import FACTS, STAGES  # noqa: E402
from figures import every  # noqa: E402
import laying  # noqa: E402
import looks  # noqa: E402
import menu  # noqa: E402
from photo import coats  # noqa: E402
from photo.work import Trouble, Works  # noqa: E402
import rigs  # noqa: E402

MANY = int(os.environ.get("THROWN", 150))  # pages that are thrown together by chance. THROWN=5000 looks further, for a few minutes



def ran(script, *args):
    """What a script in kinds/ found out inside Blender."""
    done = subprocess.run([sys.executable, KIT / "run.py", HERE / "kinds" / f"{script}.py", *args], text=True, capture_output=True, timeout=3000)
    said = [line.partition(" ")[2] for line in done.stdout.splitlines() if line.startswith(script.upper() + " ")]
    if done.returncode or not said:
        raise AssertionError(done.stdout + done.stderr)
    return json.loads(said[0])


class Systems(unittest.TestCase):
    def test_every_file_works_on_linux_on_a_mac_and_on_windows(self):
        """As far as that can be read off it. Where somebody's Blender lies is the one thing that has to be said for each."""
        found = [f"{file.relative_to(KIT)}, {one}" for file in sorted(KIT.rglob("*.py")) for one in systems.alone(file)]
        self.assertEqual([one for one in found if not one.startswith("look.py, ") or "Blender" not in one and "'/opt'" not in one], [])

    def test_what_only_one_system_has_is_seen(self):
        with tempfile.TemporaryDirectory() as folder:
            for text, says in (("import fcntl", "only some systems have fcntl"), ("import os\nos.fork()", "only some systems have os.fork"), ("x = '/tmp/x.png'", "'/tmp/x.png' is a place on one kind of computer"),
                               ("x = 'C:/x.png'", "is a place on one kind"), ("open('x')", "open() without an encoding"), ("p.read_text()", "read_text() without an encoding"), ("open('x', 'rb')", ""),
                               ("p.read_text(encoding='utf-8')", ""), ("try:\n    import fcntl\nexcept ImportError:\n    fcntl = None", ""), ("import os\nif os.name != 'nt':\n    os.fork()", ""),
                               ("import os\ndef go():\n    os.fork()\ngo()", "only some systems have os.fork"), ("import os\ndef go():\n    os.fork()\nif os.name != 'nt':\n    go()", ""), ("'It lies in /tmp/x.'", "")):
                with self.subTest(text):
                    file = Path(folder, "one.py")
                    file.write_text(text, encoding="utf-8")
                    found = list(systems.alone(file))
                    self.assertEqual(len(found), bool(says), found)
                    self.assertIn(says, "".join(found))


class Backgrounds(unittest.TestCase):
    """One test for each."""


class Parts(unittest.TestCase):
    """One test for each part of a page."""


class Looks(unittest.TestCase):
    """One test for each look."""


def held(kind, name):
    def test(self):
        with tempfile.TemporaryDirectory() as folder, Works(Path(folder), Path(folder), "draft", tell=lambda text: None) as works:
            for holds, against in checks.check(kind, name, works):
                with self.subTest(holds):
                    self.assertEqual(against, [])

    return test


for _tests, _kind in (Backgrounds, "worlds"), (Parts, "parts"), (Looks, "looks"):
    for _name in menu.kinds()[_kind]:
        if _name != "auto":
            setattr(_tests, "test_" + _name.replace("-", "_"), held(_kind, _name))


class Thrown(unittest.TestCase):
    """Pages thrown together by chance, out of whatever somebody can ask for."""

    LONG = "a very small lighthouse keeper who has never once in his life seen the sea by day, and is not in a hurry to"

    def asked(self, seed):
        """What one of them is asked for, as (its parts, its models, its look, how wide it is, and more), the same every time."""
        dice = random.Random(seed)
        look = dice.choice(["auto", *pages.drawn(), *looks.LOOKS, "#24403f", "#f3d9b1"])
        models = [invented.model(dice.randrange(1000)) for _ in range(dice.choice([1, 1, 1, 2, 2, 3, 4, 6, 9, 14]))]
        parts = dice.sample([name for name, one in every(look).items() if not one.alone], dice.choice([1, 2, 3, 5])) if dice.random() < 0.6 else [dice.choice(["page", "cover", "short", "sides", "proof"])]
        settings = [((part, name), value) for part, some in asking.every_setting(look).items() for name, (value, _) in some.items()]
        otherwise = lambda value: not value if isinstance(value, bool) else value if isinstance(value, str) else type(value)(value * dice.choice([0.4, 0.7, 1.5, 3])) or type(value)(1)
        more = dict(
            title=dice.choice(["Die Truhe", "我的宝箱", self.LONG, "صندوق", "W"]), words=self.LONG, target=dice.choice(["phone", "pc"]), letters=dice.choice([*looks.VOICES]), columns=dice.randrange(1, 7),
            view=(dice.randrange(-180, 180), dice.randrange(-20, 80)), sides=dice.sample([*rigs.SIDES], dice.randrange(1, 6)), skins=dice.sample([*coats.SKINS], dice.randrange(1, 7)),
            settings={name: otherwise(value) for name, value in dice.sample(settings, dice.randrange(1, 5))}, light="", stages=dice.sample([*STAGES], dice.choice([1, 2, 4])),
        )
        return parts, models, look, dice.choice(asking.WINDOWS)[0], {name: more[name] for name in dice.sample([*more], dice.randrange(1, 4))}

    def test_whatever_is_asked_for_comes_out_or_says_why_not(self):
        for seed in range(MANY):
            parts, models, look, wide, more = self.asked(seed)
            with self.subTest(seed=seed, parts=parts, models=len(models), look=look, wide=wide, **more):
                try:
                    page = pages.lay([] if "stages" in more else parts, models, look, wide, **more)
                except (laying.Cannot, Trouble) as why:
                    self.assertTrue(str(why).strip())
                    continue
                self.assertEqual([*laid.wrong(page, len(models)), *pages.apart(models, page)], [])


class Lights(unittest.TestCase):
    """One test for each set-up of camera, light and ground."""

    def held(self, name):
        made = rigs.SETUPS[name]
        lights = [made.light] if isinstance(made.light, str) else made.light
        self.assertTrue(made.words and made.words[0].islower(), "it says what it is, for a list")
        self.assertIn(made.camera, rigs.CAMERAS)
        self.assertIn(made.move, rigs.MOVES)
        self.assertEqual([light for light in lights if light and light not in rigs.LIGHTS] + [stage for stage in made.stages if stage not in STAGES], [])
        for what, seen in ran("lit", name).items():
            with self.subTest(what):
                self.assertLess(seen["out"], 0.002, "all of it is in the picture")
                # Where a set-up brings no lamp, only what glows is seen. And up close, nothing may be seen of a lamp but its light.
                if "most" in seen and (rigs.CAMERAS[made.camera][0].on == "all" if what == "a lamp" else all(not light or rigs.LIGHTS[light].lamps for light in lights)):
                    self.assertGreater(seen["most"] - seen["dark"], 0.12, "something can be told apart")
                self.assertLessEqual(seen["jump"], 1.2 * seen["step"] + 1e-4, "its film goes on where it began")
                self.assertEqual(seen["stays"], [], "nothing is left of it")


# What a coat shows that a plain ball doesn't have, in the words that somebody reads who asks for it all the same.
LACKS = {"texels": "wears no pictures", "weights": "has no skeleton", "face": "can't take any shapes", "bumper": "no simple shape to bump into"}


class Coats(unittest.TestCase):
    """One test for each way that a model can be shown. All of them are taken in one go."""

    @classmethod
    def setUpClass(cls):
        cls.seen = ran("worn")

    def held(self, name):
        self.assertTrue(coats.SKINS[name].strip(), "it says what it is, for a list")
        for model, seen in self.seen[name].items():
            with self.subTest(model):
                if model == "Ball" and name in LACKS:
                    self.assertRegex(seen, LACKS[name], "it says what's missing")
                    continue
                self.assertIsInstance(seen, list, seen)
                covers, differs = seen
                self.assertGreater(covers, 0.05, "there's something in the picture")
                self.assertLess(differs, 0.05, "it's the same after all the others")


class Numbers(unittest.TestCase):
    """One test for each number that's told of a model by itself. All of them are worked out in one go."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder, Works(Path(folder), Path(folder), tell=lambda text: None) as works:
            cls.seen = works.call("checks._counted:counted", (), dict(names=[name for name, one in FACTS.items() if numbers.tried(one)]))

    def held(self, name):
        for holds, against in ("it says what it is", numbers.said(FACTS[name])), *numbers.worked_out(FACTS[name], self.seen[name]):
            with self.subTest(holds):
                self.assertEqual(against, [])


for _tests, _names in (Lights, rigs.SETUPS), (Coats, coats.SKINS), (Numbers, [name for name, one in FACTS.items() if numbers.tried(one)]):
    for _name in _names:
        setattr(_tests, "test_" + _name.replace("-", "_"), lambda self, name=_name: self.held(name))
del _tests  # or the last of them would be found twice, since it's a name for that too


if __name__ == "__main__":
    unittest.main()
