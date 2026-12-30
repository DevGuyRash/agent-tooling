"""What show.py works out before Blender starts: words, lines, colours, places for the camera and what a page is judged by. None of this needs Blender."""

import argparse
import ast
import functools
import hashlib
import html.parser
import http.server
import io
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
sys.path[:0] = str(KIT), str(HERE / "show"), str(HERE / "compare")

import asking  # noqa: E402
from facts import limits, say  # noqa: E402
import laying  # noqa: E402
import look  # noqa: E402
from figures import every, near  # noqa: E402
import checks  # noqa: E402
from checks import invented, laid, numbers  # noqa: E402
import facts  # noqa: E402
import looks  # noqa: E402
import own  # noqa: E402
import packing  # noqa: E402
import packs  # noqa: E402
from looks import colour  # noqa: E402
from paper import Page  # noqa: E402
from paper import type as letters  # noqa: E402
from paper import web  # noqa: E402
import photo  # noqa: E402
from photo import upright, work  # noqa: E402
import run  # noqa: E402
import show  # noqa: E402
import singles  # noqa: E402
import typed  # noqa: E402

CUBE = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (0, 1)]


class Words(unittest.TestCase):
    def test_every_line_fits_and_no_word_is_lost(self):
        text = "a lighthouse that learned to walk and keeps a garden on its roof, with an extraordinarily-long-hyphenated-word and Donaudampfschifffahrtsgesellschaft"
        for room in 90, 200, 640:
            lines = letters.lines(text, "text", 25, room)
            self.assertTrue(all(letters.width(line, "text", 25) <= room for line in lines), room)
            self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", ""))
        self.assertLessEqual(len(letters.balanced(text, "serif", 40, 640)), len(letters.lines(text, "serif", 40, 640)))
        self.assertEqual(letters.balanced("Treasure chest", "serif", 40, 260), ["Treasure", "chest"])  # and no word is broken only to make them even
        self.assertEqual(letters.lines("Wide", "text", 25, 3), [*"Wide"])  # with no room for a letter each has a line, so that it comes to an end

    def test_a_number_stays_with_what_stands_before_it(self):
        self.assertEqual([part for part, _ in letters.pieces("from -12 by GPT-5 and low-poly")], ["from", "-12", "by", "GPT-5", "and", "low-", "poly"])

    def test_words_that_are_cut_say_so(self):
        cut = letters.lines("one two three four five six seven eight nine ten", "text", 25, 120, most=2)
        self.assertEqual(len(cut), 2)
        self.assertTrue(cut[-1].endswith("…"))
        self.assertLessEqual(letters.width(cut[-1], "text", 25), 120)

    def test_what_is_read_from_right_to_left_stands_that_way(self):
        shalom, salam = "\u05e9\u05dc\u05d5\u05dd", "\u0633\u0644\u0627\u0645"
        self.assertEqual(letters.visual("fox (42)"), "fox (42)")
        self.assertEqual(letters.visual(f"{shalom} 42"), "42 " + shalom[::-1])  # its numbers still run to the right
        self.assertEqual(letters.visual(f"a ({shalom}) b"), f"a ({shalom[::-1]}) b")
        self.assertEqual(letters.visual(f"({shalom})"), f"({shalom[::-1]})")
        self.assertEqual(letters.visual(salam), "\ufee1\ufefc\ufeb3")  # and its letters take the shapes their neighbours give them, two of them as one


class Looks(unittest.TestCase):
    def test_everything_written_in_any_look_can_be_read(self):
        worn = {name: looks.named(name) for name in looks.LOOKS}
        worn.update({f"on {ground}": looks.plain(ground) for ground in (*looks.GROUNDS, "#000000", "#ffffff", "#808080", "#ff0000", "#00ff00")})
        for name, wears in worn.items():
            for where, one in (("page", wears), ("numbers", wears.on("numbers"))):
                under = one.colours["ground"]
                for part, least in ("ink", 4.5), ("soft", 4.5), ("type", 3.0):
                    with self.subTest(look=name, where=where, part=part):
                        self.assertGreaterEqual(colour.contrast(one.colours[part], under), least)
            for grade in range(5):
                self.assertGreaterEqual(colour.contrast(wears.on("numbers").colours[f"grade{grade}"], wears.on("numbers").colours["ground"]), 4.5, name)

    def test_words_can_be_read_where_the_light_falls_too(self):
        for name in (*looks.LOOKS, *looks.GROUNDS):
            page = Page(1600, looks.named(name) if name in looks.LOOKS else looks.plain(name))
            for x in range(0, 1500, 100):
                for y in range(40, 4000, 180):
                    page.words("Read me", x, y, "note")
                    page.words("And me", x, y + 80, "title")
            page.ground(0, 0, 1600, 4000, page.wears.ground)
            page.legible()
            for mark in page.marks[:-1]:
                under = page.under(mark, mark.x + mark.wide / 2, mark.y - mark.size * 0.35)
                self.assertGreaterEqual(colour.contrast(mark.colour, under), 3.0 if mark.text == "And me" else 4.45, (name, mark.x, mark.y))
            small = {colour.light(mark.colour) > 0.3 for mark in page.marks[:-1] if mark.text == "Read me"}
            self.assertEqual(len(small), 1, f"{name} has light words in one place and dark ones in another")

    def test_a_model_stands_out_from_the_ground_that_is_made_for_it(self):
        for palette in ([("#1c1412", 0.7), ("#3a2420", 0.3)], [("#f4efe6", 0.8), ("#d9c7a0", 0.2)], [("#1f6f7d", 0.5), ("#f3b765", 0.5)], [("#808080", 1.0)], [("#ffdd86", 1.0)]):
            ground = looks.dress([palette], taste="a name").colours["ground"]
            self.assertGreater(min(colour.apart(one, ground) for one, _ in palette), 0.13, (palette, ground))

    def test_a_look_is_the_same_every_time(self):
        palette = [[("#1f6f7d", 0.5), ("#f3b765", 0.5)]]
        self.assertEqual(looks.dress(palette, taste="Fox").colours, looks.dress(palette, taste="Fox").colours)


class Places(unittest.TestCase):
    def test_a_picture_from_far_away_holds_a_cube_exactly(self):
        for around in 0, 90, 180, 270:
            for got, want in zip(photo.bounds(CUBE, around, 0), (-0.5, 0, 0.5, 1)):
                self.assertAlmostEqual(got, want)
        for got, want in zip(photo.bounds(CUBE, 0, 90), (-0.5, -0.5, 0.5, 0.5)):  # from straight above, its front is at the foot of the picture
            self.assertAlmostEqual(got, want)

    def test_its_left_side_is_seen_from_its_left(self):
        nose = [(0, -1, 0)]  # its front points toward Blender's front view
        (from_its_left, _), = photo.landed(nose, 90, 0)
        self.assertAlmostEqual(from_its_left, -1)  # so its nose is on the left of a picture of its left side

    def test_what_is_nearer_looks_larger(self):
        left, _, right, _ = photo.bounds(CUBE, 0, 0, far=4)
        self.assertAlmostEqual(right - left, 4 / 3.5)


class Upright(unittest.TestCase):
    def test_the_side_that_is_named_comes_out_on_top(self):
        def turned(way, around, angle):
            """What becomes of a direction that's turned round a line, by Rodrigues' formula."""
            cos, sin, along = math.cos(math.radians(angle)), math.sin(math.radians(angle)), sum(a * b for a, b in zip(way, around))
            (a, b, c), (x, y, z) = around, way
            return [round(v * cos + k * sin + n * along * (1 - cos), 6) + 0.0 for v, k, n in zip(way, (b * z - c * y, c * x - a * z, a * y - b * x), around)]

        for side, way in upright.SIDES.items():
            with self.subTest(side=side):
                around, angle = upright.turn(side)
                self.assertEqual(turned(way, around, angle), [0, 0, 1])
                told = upright.rooted(dict(scenes=[dict(nodes=[0])], nodes=[dict(name="thing")]), side)
                *line, half = told["nodes"][1]["rotation"]
                x, y, z = way
                self.assertEqual(turned((x, z, -y), [v / math.sqrt(1 - half * half) for v in line], math.degrees(2 * math.acos(half))), [0, 1, 0])  # where y is up
                self.assertEqual((told["scenes"][0]["nodes"], told["nodes"][1]["children"]), ([1], [0]))


class Judging(unittest.TestCase):
    def page(self, *some, **more):
        """A page of models that are so many metres tall and have so many triangles."""
        models = []
        for i, (tall, triangles) in enumerate(some):
            box = [tuple(tall * v for v in point) for point in CUBE]
            model = asking.Model(f"{i}.glb", role=more.get("role", ""))
            fact = dict(name="triangles", title="Triangles", means="", stage="file", wrong=False, said=str(triangles), note="", value=triangles, state="known")
            model.meet(dict(size=(tall, tall, tall), reach=tall * 1.7, foot=(0, 0, 0), outline=box, clips=[], bones=0, facts=[fact]))
            models.append(model)
        page = asking.Page(models)
        page.settle()
        return page

    def test_what_is_lighter_never_looks_heavier(self):
        small, large = (0.3, 8954), (30.0, 70527)
        alone = [self.page(one).models[0].numbers[0]["load"] for one in (small, large)]
        self.assertGreater(alone[0], alone[1])  # each by itself is judged as something else, which is why
        page = self.page(small, large)
        light, heavy = (model.numbers[0]["load"] for model in page.models)
        self.assertLess(light, heavy)
        self.assertEqual(len(page.roles), 1)
        self.assertIn(limits.ROLES[page.roles[0]], page.judged)  # and the page says as what

    def test_what_somebody_says_it_is_for_counts(self):
        self.assertEqual(self.page((0.3, 5000), (30, 5000), role="character").roles, ["character"])


class Asked(unittest.TestCase):
    """What becomes of the files somebody names."""

    def names(self, *files):
        models = [dict(file=f"/work/{file}", name="") for file in files]
        asking.told_apart(models)
        return [asking.Model(**one).name for one in models]

    def test_files_of_the_same_name_are_told_apart_by_their_folders(self):
        self.assertEqual(self.names("lantern/before.glb", "lantern/after.glb", "chest/before.glb", "chest/after.glb"), ["Lantern / Before", "Lantern / After", "Chest / Before", "Chest / After"])
        self.assertEqual(self.names("fox/game/model.glb", "red-hen/game/model.glb"), ["Fox", "Red hen"])
        self.assertEqual(self.names("fox/model.glb", "hen/model.glb", "owl.glb"), ["Fox", "Hen", "Owl"])

    def test_several_things_in_the_same_versions_are_seen_by_their_names(self):
        self.assertEqual(self.names("lantern-before.glb", "lantern_after.glb", "chest-after.glb", "chest-before.glb"), ["Lantern / Before", "Lantern / After", "Chest / After", "Chest / Before"])
        for files in (("barrel-01.glb", "barrel-02.glb", "vase-01.glb", "vase-02.glb"), ("lantern-before.glb", "lantern-after.glb", "chest.glb"), ("lantern-before.glb", "lantern-after.glb")):
            self.assertFalse([name for name in self.names(*files) if "/" in name], files)

    def test_an_option_gives_back_the_files_it_swallowed(self):
        with tempfile.TemporaryDirectory() as folder:
            fox, hen = Path(folder, "fox.glb"), Path(folder, "hen.glb")
            for file in fox, hen:
                file.touch()
            asked = mock.Mock(spec=[], files=[], earlier=[f"blocking={hen}", str(fox)])
            self.assertEqual((asking.swallowed(asked), asked.earlier), ([str(fox)], [f"blocking={hen}"]))
            asked = mock.Mock(spec=[], files=[], parts=["cover", "numbers", str(fox), str(hen)])
            self.assertEqual((asking.swallowed(asked), asked.parts), ([str(fox), str(hen)], ["cover", "numbers"]))
            asked = show.parser().parse_args(["--dots", "300", "eye=400", f"Before={fox}", "--pictures", str(hen)])
            self.assertEqual((asking.swallowed(asked), asked.dots, asked.pictures), ([str(hen), f"Before={fox}"], ["300", "eye=400"], ""))


class Typed(unittest.TestCase):
    """What the commands say to somebody who types something they don't know."""

    COMMANDS = {"look.py": ("--neer", "--near"), "game.py": ("--trs", "--tris"), "film.py": ("--pixls", "--pixels"), "move.py": ("--wlk", "--walk"), "sight.py": ("--outt", "--out"), "film.py ": ("--outt", "--out"), "show.py": ("--loook", "--look"),
                "facts": ("--pik", "--pick"), "worlds": ("--fnd", "--find")}

    def run_(self, *command, code=0, folder=KIT):
        done = subprocess.run([sys.executable, *command], cwd=folder, text=True, capture_output=True, timeout=120)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        return done.stdout if not code else done.stderr

    def test_a_slip_is_answered_with_what_was_meant_and_not_with_everything_there_is(self):
        for command, (typed_, meant) in self.COMMANDS.items():
            with self.subTest(command):
                told = self.run_(command.strip(), "a.glb", typed_, "3", code=2)  # also where the one that was meant can't be left out
                self.assertIn(f"there's no {typed_}. Did you mean {meant}?", told)
                self.assertLess(len(told.splitlines()), 25)
        self.assertIn("Did you mean person?", self.run_("show.py", "a.glb", "--eyes", "persn", code=2))
        self.assertIn("it's not clear what b.glb is for", self.run_("game.py", "a.glb", "b.glb", code=2))
        for word, says in ("covr", " Did you mean cover?"), ("cover,around", " Several go with a space between them and no comma: cover around."), ("xyzzy", ""), ("x,y", ""):
            self.assertEqual(typed.hint(word, ["", "cover", "around", "numbers"]), says)

    def test_a_part_that_does_not_exist_is_told_before_anything_is_read(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "fox.obj").write_text("v 0 0 0\n", encoding="utf-8")
            for asked, says in (("--parts", "covr"), "Did you mean cover?"), (("--sides", "frnt"), "Did you mean front?"), (("--near", "head@x900"), "x0.02 to x50"), (("--dots", "300"), "--dots says how large each file of --pictures is"), \
                               (("--pictures", "--dots", "many"), "give a number of dots"), (("--pictures", "--dots", "²"), "give a number of dots"), (("--pictures", "--dots", "eye=9"), "64 to 8192"), (("--skins", "cley"), "Did you mean clay?"), \
                               (("--stage", "uvv"), "Did you mean uv?"), (("--role", "charakter"), "Did you mean character?"), (("--up", "fron"), "Did you mean front?"), (("--list", "lok"), "Did you mean looks?"), (("--pictures", "shots.png"), "the name of a folder"), \
                               (("--pictures", "--inspect"), "bring pictures of their own"), (("--pictures", "--try", "looks"), "--look NAME --pictures"):
                with self.subTest(asked), mock.patch.object(work.Works, "read", side_effect=AssertionError("it was read")), mock.patch("sys.stderr", io.StringIO()) as told, mock.patch("sys.stdout", io.StringIO()):
                    self.assertEqual(show.main([str(Path(folder, "fox.obj")), *asked]), 1)
                    self.assertIn(says, told.getvalue())
            self.assertEqual([file.name for file in Path(folder).iterdir()], ["fox.obj"])

    def test_help_begins_with_a_few_commands_and_has_all_the_rest(self):
        short, whole = self.run_("show.py", "--help"), self.run_("show.py", "--help", "all")
        self.assertLess(len(short.splitlines()), 26)
        self.assertTrue(all(len(line) < 160 for line in short.splitlines()))
        for action in show.parser()._actions:
            name = max(action.option_strings, default="", key=len)
            with self.subTest(name or action.dest):
                self.assertTrue(action.help and action.help.strip(), "it says what it's for")
                self.assertIn(name, whole)
                if name:
                    self.assertTrue(self.asked("--help", name.lstrip("-")).startswith(action.option_strings[0]))
        self.assertIn("Did you mean near?", self.run_("show.py", "--help", "neer", code=2))

    def asked(self, *words):
        with mock.patch("sys.stdout", io.StringIO()) as told, self.assertRaises(SystemExit) as ended:
            show.parser().parse_args(words)
        self.assertEqual(ended.exception.code, 0)
        return told.getvalue()

    def test_every_command_that_the_help_shows_can_be_typed_like_that(self):
        some = [re.split(r" {3,}", line.strip())[0] for text in (show.__doc__, show.MORE) for line in text.splitlines() if re.match(r"  (python3 )?show\.py ", line)]
        self.assertGreater(len(some), 25)
        for command in some:
            with self.subTest(command):
                words = shlex.split(command.partition("show.py ")[2])
                if "--help" in words:
                    self.assertTrue(self.asked(*words))
                    continue
                args = show.parser().parse_args(words)
                singles.asked(args.dots)
                for text in args.near or ():
                    near.asked(text)
                parts = [*(args.parts or ()), *(args.worlds or ())]
                self.assertEqual([part for part in parts if part not in every() and part not in asking.PAGES], [])

    def test_a_copy_of_the_script_alone_says_what_it_lacks(self):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(KIT / "show.py", folder)
            told = self.run_("show.py", "fox.glb", code=1, folder=folder)
        self.assertRegex(told, r"show\.py can't work alone[\s\S]*https://github\.com/\S+/show-anywhere\.py")


class Singles(unittest.TestCase):
    """The pictures of a page as files of their own."""

    def some(self, **more):
        both = [invented.model(3, name=name) for name in ("Before", "After")]
        return singles.found(both, laying.lay(invented.page(both, ["near"], near=["Head@-40,5", "Head@40,5", "gold*", "hand.L"], **more)))

    def test_each_is_called_by_what_it_shows(self):
        self.assertEqual([one.name for one in self.some()], [f"{place}-{which}" for place in ("head-minus-40-5", "head-40-5", "gold", "hand-l") for which in ("before", "half-of-each", "after")])

    def test_how_large_each_is_goes_by_its_name_and_what_is_said_last_goes(self):
        some = self.some()
        dots = lambda *words: {one.name: max(size[:2]) for one, size in zip(some, singles.sized(some, singles.asked(words)))}
        self.assertEqual(set(dots().values()), {singles.USUAL})
        self.assertEqual({name for name, many in dots("500", "gold*=900").items() if many == 900}, {"gold-before", "gold-half-of-each", "gold-after"})
        self.assertEqual({name for name, many in dots("Head=900", "head@40,5=300", "500").items() if many == 300}, {"head-40-5-before", "head-40-5-half-of-each", "head-40-5-after"})
        self.assertEqual({name for name, many in dots("near=900", "*after=300").items() if many == 300}, {name for name in dots() if name.endswith("after")})
        self.assertEqual([name for name, many in dots("gold-after=900").items() if many == 900], ["gold-after"])
        self.assertEqual(dots("hand.L=700")["hand-l-before"], 700)
        with self.assertRaisesRegex(work.Trouble, r"--dots hnd=: no picture is called that\..* There are head-minus-40-5-before"):
            dots("hnd=700")

    def test_the_name_of_one_picture_means_no_other_that_only_begins_like_it(self):
        fox = [invented.model(3, name="Fox")]
        for parts, more, name in (["around"], dict(sides=["front", "front left", "front right"]), "around-front"), (["near"], dict(near=["Head", "Head@left", "Head@x2"]), "head"):
            some = singles.found(fox, laying.lay(invented.page(fox, parts, **more)))
            self.assertEqual([one.name for one, size in zip(some, singles.sized(some, singles.asked(["512", f"{name}=4096"]))) if max(size[:2]) == 4096], [name])

    def test_what_has_no_letters_in_its_name_gets_one(self):
        fox = [invented.model(3, name="Fox")]
        self.assertEqual([one.name for one in singles.found(fox, laying.lay(invented.page(fox, ["near"], near=["*"])))], ["near"])

    def test_it_tells_where_the_paint_is_coarser_than_the_picture(self):
        """Then more dots show no more of its colours. Paint that's as fine as the picture is, or that nobody could measure, isn't worth a word."""
        one = self.some()[0]
        shot = next(mark for mark in one.marks if singles.taken(mark))
        wide = shot.source.frame[2] - shot.source.frame[0]
        for across, dots, says in (300, 2048, 300), (300, 320, 0), (4000, 2048, 0), (None, 2048, 0):
            shot.fine = across and across / wide
            self.assertEqual(singles.blurred([], one, dots / one.wide), says, (across, dots))
        fox = invented.model(3, name="Fox", painted=300 / max(invented.model(3).size))  # what isn't a place with a name goes by the paint of the whole model
        side, bare = singles.found([fox], laying.lay(invented.page([fox], ["layers"], skins=["own", "bare"])))
        self.assertAlmostEqual(singles.blurred([fox], side, 2048 / max(side.wide, side.tall)), 300, delta=60)
        self.assertEqual(singles.blurred([fox], bare, 2048 / max(bare.wide, bare.tall)), 0)  # which shows no paint


class Packed(unittest.TestCase):
    """The one file that somebody gets who has nothing else, with a Python that has nothing else either."""

    @classmethod
    def setUpClass(cls):
        room = tempfile.TemporaryDirectory()
        cls.addClassCleanup(room.cleanup)
        cls.home, cls.mark = Path(room.name, "downloads"), Path(room.name, "ran.txt")
        cls.home.mkdir()
        packing.pack(cls.home / "one.py")

    def show(self, *args, **env):
        done = subprocess.run([sys.executable, "one.py", *args], cwd=self.home, env={**os.environ, "MARK": str(self.mark), "SHOW_OWN": str(self.home / "none"), **env}, text=True, capture_output=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_its_help_calls_it_by_its_own_name(self):
        for asked in ("--help",), ("--help", "all"):
            told = self.show(*asked)
            self.assertIn("one.py lantern.glb", told)
            self.assertNotIn("show.py", told)

    def test_nothing_that_lies_beside_it_is_ever_run(self):
        """It may lie where downloads go, beside a program that somebody else has written and called zipfile.py."""
        ours = {path.stem for path in KIT.iterdir()}
        for name in {*sys.stdlib_module_names, *ours, "numpy", "bpy", "mathutils", "yaml"} - {"show-anywhere"}:
            (self.home / f"{name}.py").write_text(f"import os\nwith open(os.environ['MARK'], 'a') as file:\n    file.write('{name} ')\n", encoding="utf-8")
        self.assertIn("ember", self.show("--list", "looks"))
        self.assertIn("ABOUT", self.show("--new", "place"))
        self.assertFalse(self.mark.exists(), self.mark.exists() and self.mark.read_text(encoding="utf-8"))

    def test_it_needs_nothing_that_python_does_not_bring(self):
        """Whatever has to have numpy runs inside Blender, which brings it."""
        lacks = self.home.parent / "lacks"
        lacks.mkdir()
        (lacks / "numpy.py").write_text("raise ImportError('there is no numpy here')\n", encoding="utf-8")
        for asked in ("--help",), ("--list",), ("--list", "numbers"), ("--list", "worlds"), ("--packs",), ("--new", "place"), ("--new", "number", "mine.py"), ("--list", "numbers", "--with", "mine.py"):
            with self.subTest(asked):
                self.assertTrue(self.show(*asked, PYTHONPATH=os.pathsep.join([str(lacks), os.environ.get("PYTHONPATH", "")])))


class Beginnings(unittest.TestCase):
    def test_one_can_be_read_wherever_it_lies(self):
        """Its first lines name it as it's typed in a command, and under Windows there are backslashes in that."""
        for way, sep, typed in (r"C:\Users\new\yard.py", "\\", "C:/Users/new/yard.py"), (r"..\my things\yard.py", "\\", '"../my things/yard.py"'), ("odd\\name/yard.py", "/", "odd\\name/yard.py"):
            for kind in own.KINDS:
                with self.subTest(kind=kind, way=way), tempfile.TemporaryDirectory() as folder, mock.patch.object(own, "near", lambda _: way), mock.patch.object(own.os, "sep", sep), mock.patch.object(own, "COMMAND", "show me.py"):
                    file = Path(folder, "yard.py")
                    own.begun(kind, file)
                    text = file.read_text(encoding="utf-8")
                    compile(text, "yard.py", "exec")
                    self.assertRegex(ast.get_docstring(ast.parse(text)), rf'(?m)^ +python3 "show me\.py" .*{re.escape(typed)}')
                    self.assertIn(typed.replace("\\", "\\\\"), text)  # since that's what somebody copies


class Rounded(unittest.TestCase):
    def test_a_number_has_no_more_figures_than_say_something(self):
        for value, unit, says in (7.288469195401093, "count", "7.29"), (7.288469195401093, "", "7.29"), (1234567, "count", "1,234,567"), (True, "", "yes"), ([0.123456, 2], "", "0.123, 2"), ("oak", "", "oak"), (0, "count", "0"):
            self.assertEqual(say.UNITS[unit](value, False), says)


class Held(unittest.TestCase):
    def test_a_number_that_comes_out_otherwise_or_loses_one_of_its_parts_is_found(self):
        one = facts.FACTS["size"]
        self.assertEqual(numbers.differs(one, [1.0, 2.0], [2.0, 4.0], 2, "twice as large"), [])
        self.assertRegex(" ".join(numbers.differs(one, [1.0, 2.0], [1.0, 2.5], 1, "the second time")), r"it's 2 .*, and 2\.5 where it should be 2: the second time")
        self.assertRegex(" ".join(numbers.differs(one, 1.0, None, 1, "the second time")), "it's 1 .*, and None")
        self.assertEqual(numbers.differs(one, [1.0, 2.0], [1.0], 1, "the second time"), ["it's a list of 2, and of 1 the second time"])

    def test_a_hint_is_said_and_stops_nobody(self):
        lines, found = [], [("it moves", [checks.Hint("nothing in it does")]), ("it can be seen", ["it's too dark", checks.Hint("and small")]), ("it's lit", [])]
        with mock.patch.object(checks, "check", lambda *_: iter(found)):
            self.assertEqual(checks.told(["ember"], None, lines.append), ["ember: it's too dark"])
        self.assertEqual("\n".join(lines).splitlines()[1:], ["  hint   it moves", "           nothing in it does", "  wrong  it can be seen", "           it's too dark", "           and small", "  ok     it's lit"])


class Started(unittest.TestCase):
    """In a sandbox without a network, such as Codex's own, a Blender that has reached for the computer's sound server never ends. Most computers that run these tests have neither, so nothing would stand still
    on them whatever it's given. That's why this looks at what each Blender is started with."""

    def given(self):
        """What each place here that starts a Blender puts into its environment."""
        class Caught(Exception):
            pass

        with tempfile.TemporaryDirectory() as room, mock.patch.object(look, "find_blender", lambda: "blender"), mock.patch.object(subprocess, "Popen", side_effect=Caught) as popen:
            for start in lambda: look.run_blender(argparse.Namespace(), Path(room), "scene.py"), lambda: run.play("pass"), lambda: work.Hand("blender", room, False):
                self.assertRaises(Caught, start)
        return [one.kwargs["env"].get("ALSOFT_DRIVERS") for one in popen.call_args_list]

    def test_each_is_kept_off_the_sound_server_unless_somebody_wants_another_one(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("ALSOFT_DRIVERS", None)
            self.assertEqual(self.given(), ["null"] * 3)
            os.environ["ALSOFT_DRIVERS"] = "pulse"
            self.assertEqual(self.given(), ["pulse"] * 3)

    def test_nothing_is_started_anywhere_else(self):
        """A new command that starts a Blender does it with look.started(), which gives it what the others get. The two others here are no Blenders."""
        starts = re.compile(r"\bsubprocess\.(?!PIPE|STDOUT|DEVNULL|\w+Error|TimeoutExpired|CREATE_)\w+|\b(?:from subprocess|import subprocess as)\b|\bos\.(?:system|popen|startfile|(?:exec|spawn|posix_spawn)\w*)\b")
        found = [(path.relative_to(KIT).as_posix(), one) for path in sorted(KIT.rglob("*.py")) for one in starts.findall(path.read_text(encoding="utf-8"))]
        self.assertEqual(found, [("look.py", "subprocess.Popen"), ("paper/faces/lettering.py", "subprocess.run"), ("rigs/taking.py", "subprocess.Popen")])


class Again(unittest.TestCase):
    def works(self, engine, does, **more):
        """Works that somebody asked to draw with that engine, whose Blenders do what this says. It's given the job and what to tell with, and gives back whether it's still there."""
        class Blender:
            worn = busy = False
            tail = ["Bye"]
            do = staticmethod(lambda job, heard, tell: does(job, heard))
            leave = staticmethod(lambda: None)

        works = work.Works.__new__(work.Works)
        works.__dict__.update(engine=engine, at_once=1, lock=threading.Lock(), again=threading.Lock(), hands=[], seed=0, up={}, tell=lambda line: None, fresh=False, quality="draft", taken=set(), restless=set(), slow=set(), can=None, over=False, **more)
        works.hand = lambda: works.hands.append(Blender()) or works.hands[-1]
        return works

    def test_a_job_that_stopped_goes_on_where_it_was(self):
        """What's done is what Blender has said is done, and not what lies there, which may be older."""
        with tempfile.TemporaryDirectory() as folder:
            done, left, shade = (str(Path(folder, name)) for name in ("done.png", "left.png", "shade.png"))
            Path(left).touch()
            shots = [dict(path=done), dict(path=done, shade=shade), dict(path=left)]
            job = work.rest(dict(kind="take", models=[dict(model="a", shots=shots), dict(model="b", shots=shots[:1])]), {done})
            self.assertEqual(job["models"], [dict(model="a", shots=shots[1:])])
            self.assertEqual(work.rest(dict(kind="film", folder=folder, frames=[0, 1, 2]), {1})["frames"], [0, 2])
            job = work.rest(dict(kind="read", models=[dict(file="a", out=done), dict(file="b", out=left)]), {done})
            self.assertEqual([one["file"] for one in job["models"]], ["b"])

    def test_what_a_graphics_card_gives_up_on_is_drawn_by_the_processor_unless_somebody_wants_that_card(self):
        """Pictures and the pictures of a film, which say what draws them, and what a function of somebody's own draws or measures while a model is read, which doesn't."""
        asked = []

        def does(job, heard):
            asked.append((job["asked"], [Path(one["path"]).name for some in job.get("models", ()) for one in some.get("shots", ())]))
            if job["asked"] == "cpu":
                return True
            for some in job.get("models", ()):  # its card has room for the first picture and for no other
                heard(dict(kind="took", done=some["shots"][0]["path"])) if "shots" in some else None
            heard(dict(kind="failed", file="a", why=f"RuntimeError: {work.LOST}: out of memory"))
            return True

        shots = [dict(path=f"/nowhere/{name}.png") for name in ("one", "two")]
        jobs = dict(take=dict(kind="take", models=[dict(model="a", shots=shots)]), film=dict(kind="film", frames=[0]))
        for kind, told in {**jobs, "call": dict(kind="call", kept=dict(engine="auto")), "read": dict(kind="read", models=[])}.items():
            for engine in "auto", "gpu":
                with self.subTest(kind=kind, engine=engine):
                    faults = self.works(engine, does).together([dict(told, engine=engine) if kind in jobs else told], lambda said, job: None)
                    self.assertEqual((len(faults), [by for by, _ in asked]), (0, ["auto", "cpu"]) if engine == "auto" else (1, ["gpu"]))
                    if kind == "take":
                        self.assertEqual([names for _, names in asked], [["one.png", "two.png"], ["two.png"]][: len(asked)])
                    asked.clear()

    def test_whoever_stops_it_does_not_wait_for_what_was_left_to_do(self):
        """A Blender that's stopped isn't one that went down, so no other goes on with its work."""
        begun, stopped = [], threading.Event()

        def does(job, heard):
            begun.append(job["frames"])
            if job["frames"] == [0]:  # which is somebody at the keyboard, once the other is at work
                while len(begun) < 2:
                    time.sleep(0.01)
                raise KeyboardInterrupt
            self.assertTrue(stopped.wait(20))
            return False

        works = self.works("auto", does)
        works.at_once = 2
        whole = work.Works.__exit__
        with mock.patch.object(work.Works, "__exit__", lambda works, *_: (whole(works), stopped.set())), self.assertRaises(KeyboardInterrupt):
            works.together([dict(kind="film", frames=[0]), dict(kind="film", frames=[1])], lambda *_: None)
        self.assertEqual(begun, [[0], [1]])

    def test_a_ctrl_c_is_heard_under_windows_however_long_a_blender_takes(self):
        """There nobody can interrupt a wait, so none that the main program is held up by may last longer than somebody at the keyboard likes to wait."""
        waits, whole = [], threading.Condition.wait

        def wait(condition, timeout=None):
            began = time.monotonic()
            try:
                return whole(condition, timeout)
            finally:
                if threading.current_thread() is threading.main_thread():
                    waits.append(time.monotonic() - began)

        works = self.works("auto", lambda job, heard: time.sleep(2.5) or True)
        with mock.patch.object(threading.Condition, "wait", wait):
            self.assertEqual(works.together([dict(kind="film", frames=[0])], lambda *_: None), [])
        self.assertGreater(len(waits), 3)
        self.assertLess(max(waits), 1.5)

    def test_whether_it_can_draw_as_a_game_does_is_asked_once(self):
        """A Blender that ends over it has answered as well. No other is asked after it, whatever it's to draw, and none is kept from a card that Cycles can use."""
        asked = []

        def does(answer):
            def one(job, heard):
                asked.append((job["kind"], job["asked"]))
                if job["asked"] == "gpu":  # it looks for a card, and doesn't ask
                    return True
                heard(dict(kind="asks"))
                if answer is None:
                    return False
                heard(dict(kind="quick", quick=answer))
                return True

            return one

        for answer in True, False, None:
            works = self.works("auto", does(answer))
            self.assertEqual([works.quick(), works.quick()], [bool(answer)] * 2)
            self.assertEqual(works.together([dict(kind="film", frames=[0]), dict(kind="film", frames=[1])], lambda *_: None), [])
            self.assertEqual(asked, [("quick", "auto")] + [("film", "auto" if answer else "gpu")] * 2)
            asked.clear()
        works = self.works("auto", does(None))
        self.assertEqual(works.together([dict(kind="take", models=[]), dict(kind="take", models=[])], lambda *_: None), [])
        self.assertEqual(asked, [("take", "auto"), ("take", "gpu"), ("take", "gpu")])

    def test_the_last_try_of_a_blender_that_goes_down_is_without_the_graphics_card(self):
        """Without a word that anybody knows, since a Blender that a card takes down may say anything or nothing."""
        for engine, faults, tries in ("auto", 0, ["auto", "auto", "cpu"]), ("gpu", 1, ["gpu"] * 3):  # what somebody asked for by name stays
            asked = []
            works = self.works(engine, lambda job, heard: asked.append(job["asked"]) or job["asked"] == "cpu")
            self.assertEqual(len(works.together([dict(kind="film", engine=engine, frames=[0])], lambda told, job: None)), faults)
            self.assertEqual(asked, tries)

    def test_what_neither_can_draw_is_said_as_the_processor_said_it_last_and_as_it_began(self):
        first = f"{work.LOST}: no camera. Before that the graphics card gave up on it: Bye"
        for last, says in ("the disk is full", f"the disk is full\nBefore that: {first}"), (first, first):
            def does(job, heard):
                for file in ("a", "came out after all") if job["asked"] == "auto" else ("a",):
                    heard(dict(kind="failed", file=file, why=first if job["asked"] == "auto" else last))
                return True

            faults = self.works("auto", does).together([dict(kind="take", engine="auto", models=[])], lambda told, job: None)
            self.assertEqual([(told["file"], told["why"]) for told in faults], [("a", says)])

    def test_a_film_that_the_graphics_give_up_on_is_drawn_anew_from_its_beginning(self):
        """Where nobody asked for the way a game draws. What it has drawn so far looks different from what the processor draws, so none of it may stay, and nor may it be mixed later on."""
        drew = []

        def together(jobs, heard):
            for job in jobs:
                drew.append((job["engine"], job["frames"]))
                for i in job["frames"][: 2 if job["engine"] == "quick" else None]:
                    Path(job["folder"], f"{i:05d}.png").write_bytes(job["engine"].encode())
                    heard(dict(kind="took", done=i), job)
            return [dict(kind="failed", file="a", why="gone")] if jobs[0]["engine"] == "quick" else []

        with tempfile.TemporaryDirectory() as folder:
            works = self.works("auto", None, shelf=work.Shelf(Path(folder, "kept"), "0" * 16, folder), identity=lambda file: "a", quick=lambda: True, steady=lambda file: True, together=together)
            told = dict(model="a", frames=4, seconds=1)
            made = works.frames(told, [3])
            self.assertEqual(works.frames(told), made)
            self.assertEqual(drew, [("quick", [3]), ("cpu", [3]), ("cpu", [0, 1, 2])])
            works.slow.clear()
            (made / "00002.png").unlink()
            works.frames(told)
            self.assertEqual(drew[3:], [("quick", [2]), ("cpu", [0, 1, 2, 3])])
            self.assertEqual({path.read_bytes() for path in made.iterdir()}, {b"cpu"})
            works.engine = "quick"  # and this is what somebody asked for
            (made / "00002.png").unlink()
            works.fresh, works.taken = True, set()
            with self.assertRaises(work.Trouble):
                works.frames(told)

    def test_a_film_that_is_put_aside_twice_is_whole_the_second_time(self):
        """An inspection takes some pictures of a film first and then all of them, and none are kept where somebody saves the model meanwhile."""
        with tempfile.TemporaryDirectory() as folder:
            works = work.Works.__new__(work.Works)
            works.scratch = Path(folder)
            for names in ("3.png",), ("1.png", "2.png", "3.png"):
                film = Path(folder, "films", "one")
                film.mkdir(parents=True)
                for name in names:
                    (film / name).touch()
                self.assertEqual(sorted(path.name for path in works.aside(film).iterdir()), list(names))
                self.assertFalse(film.exists())


class Brief(unittest.TestCase):
    """Which numbers a page shows that nobody asked for any."""

    @staticmethod
    def number(name, value, said=None, load=None, wrong=False, stage="modelling", state="known"):
        return dict(name=name, value=value, said=said or str(value), load=load, wrong=wrong, stage=stage, state=state)

    def test_what_is_not_there_gets_no_row_and_what_stands_out_does(self):
        light, heavy = asking.Model("light.glb"), asking.Model("heavy.glb")
        light.numbers = [self.number("size", (1, 1, 1)), self.number("triangles", 900, load=0.1), self.number("bones", 0, "none"), self.number("materials", 2, load=0.2), self.number("lamps", None, "–", state="none")]
        heavy.numbers = [self.number("size", (1, 1, 1)), self.number("triangles", 9e6, load=0.95), self.number("bones", 0, "none"), self.number("materials", 90, load=0.9), self.number("inside_out", 4, wrong=True), self.number("Tries", None, "3", stage="")]
        shown = lambda *models, **asked: [[number["name"] for number in model.numbers] for model in asking.Page(models, **asked).brief(models)]
        self.assertEqual(shown(light, named=False), [["size", "triangles"]])
        self.assertEqual(shown(heavy, named=False), [["size", "triangles", "materials", "inside_out", "Tries"]])
        self.assertEqual(shown(light, heavy, named=False), [["size", "triangles", "materials"], ["size", "triangles", "materials", "inside_out", "Tries"]])  # so that both have the same rows
        self.assertEqual(shown(light), [[number["name"] for number in light.numbers]])
        light.numbers.append(self.number("opens", False, "no", wrong=True))  # what's missing and should be there is news
        self.assertEqual(shown(light, named=False), [["size", "triangles", "opens"]])


class Pages(unittest.TestCase):
    """The pages that somebody gets who asks for nothing in particular, laid out for models that nobody made: of every shape, and with names of every length."""

    REQUEST = "i want something that carries a whole market on its back. no wheels and no wings. its a game about fog, and it should look kind, and tired, and a little bit proud"

    def test_no_words_run_into_each_other_or_off_the_page(self):
        for wide, window in (asking.WIDE, 0), (760, 0), *asking.WINDOWS:
            for some in [(i,) for i in range(12)] + [(0, 6), (3, 9), (1, 2, 8), (4, 5, 6, 7, 10)]:
                with self.subTest(wide=wide, window=window, models=some):
                    ask = asking.Page([invented.model(i) for i in some], wide=wide, named=False, words=self.REQUEST)
                    ask.window = window
                    ask.settle()
                    self.assertEqual(laid.faults(laying.lay(ask)), ([], []))


    def test_whatever_a_name_is_made_of_it_reaches_the_browser_whole(self):
        name, told = """The "cook's" <b>&amp; knife's edge""", {}

        class Reader(html.parser.HTMLParser):
            def handle_starttag(self, tag, attrs):
                told.update((key, value) for key, value in attrs if key in ("aria-label", "data-live"))

            def handle_data(self, data):
                told.setdefault(self.lasttag, data)

        page = Page(1600, looks.named("night"))
        page.words(name, 100, 100)
        page.picture("knife.png", 0, 0, 10, 10, says=name, live=dict(kind="cut", name=name))
        page.ground(0, 0, 1600, 900, page.wears.ground)
        page.tall = 900
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder, "page.html")
            web.write(out, name, [page], ({id(mark): "i0" for mark in page.marks}, {"i0": (b"", "image/webp")}), parts={"cut": dict(told=name)})
            Reader().feed(out.read_text(encoding="utf-8"))
        self.assertEqual((told["title"], told["text"].replace("\u2019", "'"), told["aria-label"], json.loads(told["data-live"])["name"]), (name,) * 4)
        self.assertEqual(json.loads(told["script"])["told"], name)


    def test_below_a_short_page_a_browser_goes_on_with_the_ground_at_its_foot(self):
        page = Page(1600, looks.named("night"))
        page.ground(0, 0, 1600, 300, looks.named("butter").ground, z=-5)  # a bright sheet at the top, that was laid first
        page.ground(0, 0, 1600, 900, page.wears.ground)
        page.tall = 900
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder, "page.html")
            web.write(out, "Night", [page], ({}, {}))
            tint = re.search(r"html\{background:#(\w{6})\}", out.read_text(encoding="utf-8")).group(1)
        self.assertLess(max(bytes.fromhex(tint)), 90)


class Told(unittest.TestCase):
    def test_no_look_leaves_out_what_there_is_to_tell(self):
        for many in 1, 3, 9, 60:
            models = [asking.Model(f"/nowhere/{i}.obj", f"Thing {i}") for i in range(many)]
            plain = laying.brings(asking.Page(models), "page")
            for name in looks.known():
                with self.subTest(look=name, many=many):
                    told = laying.brings(asking.Page(models, look=name), "page")
                    self.assertLessEqual(set(plain), set(told))
                    self.assertEqual((told[-1], len(told)), ("numbers", len(set(told))))

    def test_a_page_tells_each_thing_once(self):
        """What a look of its own tells already stays away, unless that has nothing to show, or somebody asks for the other by name."""
        there = lambda ask, models: ""
        drawn = lambda name, needs=there: every("")["around"]._replace(name=name, needs=needs, look="mine")
        with mock.patch.dict(looks.LOOKS, mine=dict(ground="#101010", type="#ffffff", parts=("cover", "turned"), covers={"around": "turned", "layers": "peeled"})):
            looks.known.cache_clear()
            self.addCleanup(looks.known.cache_clear)
            for needs, parts, shown in ((there, [], {"turned", "layers"}), (lambda ask, models: "it has no sides", [], {"around", "layers"}), (there, ["page", "around"], {"turned", "around", "layers"})):
                with mock.patch.object(laying, "every", lambda look, needs=needs: {**every(look), "turned": drawn("turned", needs)}):
                    names = {part.name for part, _ in laying.parts(asking.Page([asking.Model("/nowhere/a.obj")], look="mine", parts=parts))}
                self.assertEqual(names & {"turned", "around", "layers"}, shown)
            with mock.patch.object(laying, "every", lambda look: {**every(look), "turned": drawn("turned")}):
                ask = asking.Page([asking.Model("/nowhere/a.obj")], look="mine", sides=["left"])  # an option of a part names it as well
                self.assertLessEqual({"turned", "around"}, {part.name for part, _ in laying.parts(ask)})


class Packs(unittest.TestCase):
    """A pack of three files, served from this computer."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        shelf = self.work / "shelf"
        shelf.mkdir()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(shelf)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.held = {"rocks/a.bin": b"a rock" * 1000, "rocks/b.bin": b"another" * 900, "skies/c.hdr": b"a sky" * 5000}
        files = {}
        for path, data in self.held.items():
            (shelf / path.replace("/", "-")).write_bytes(data)
            files[path] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), url=f"http://127.0.0.1:{server.server_port}/{path.replace('/', '-')}")
        self.shelf, self.said = shelf, []
        (self.work / "packs").mkdir()
        (self.work / "packs" / "yard.json").write_text(json.dumps(dict(says="rocks and a sky", source="Somebody", licence="CC0", page="https://example.org", files=files)), encoding="utf-8")
        for patch in mock.patch.object(packs, "HERE", self.work), mock.patch.dict(os.environ, SHOW_PACKS=str(self.work / "here")):
            patch.start()
            self.addCleanup(patch.stop)

    def files(self):
        return sorted(path.relative_to(self.work / "here" / "yard").as_posix() for path in (self.work / "here").rglob("*") if path.is_file())

    def test_nothing_is_fetched_before_somebody_says_yes(self):
        self.assertFalse(packs.get("yard", False, self.said.append))
        self.assertFalse((self.work / "here").exists())
        for word in "0.1 MB", "Somebody", "CC0", "https://example.org", "--yes":
            self.assertIn(word, " ".join(self.said))
        self.assertIn("not here", packs.told("yard"))

    def test_with_a_yes_it_comes_whole_and_only_what_was_asked_for(self):
        self.assertTrue(packs.get("yard", True, self.said.append, only=["skies"]))
        self.assertEqual(self.files(), ["skies/c.hdr"])
        self.assertIn("1 of 3 files here", packs.told("yard"))
        self.assertTrue(packs.get("yard", True, self.said.append))
        self.assertEqual(self.files(), sorted(self.held))
        self.assertEqual((self.work / "here" / "yard" / "rocks" / "a.bin").read_bytes(), self.held["rocks/a.bin"])
        self.assertIn("here, all of it", packs.told("yard"))

    def test_a_file_that_is_not_what_it_should_be_never_takes_its_place(self):
        (self.shelf / "rocks-a.bin").write_bytes(b"A ROCK" * 1000)  # as large as it should be, and something else
        (self.shelf / "rocks-b.bin").write_bytes(self.held["rocks/b.bin"] + b"and more")
        self.assertFalse(packs.get("yard", True, self.said.append))
        self.assertEqual(self.files(), ["skies/c.hdr"])
        for name in "rocks-a.bin", "rocks-b.bin":  # once it's right again, the same command gets what's missing
            (self.shelf / name).write_bytes(self.held[name.replace("-", "/")])
        self.assertTrue(packs.get("yard", True, self.said.append))
        self.assertEqual(packs.checked("yard"), [])

    def test_a_file_that_was_changed_here_is_found(self):
        packs.get("yard", True, self.said.append)
        (self.work / "here" / "yard" / "rocks" / "a.bin").write_bytes(b"A ROCK" * 1000)
        self.assertEqual(packs.checked("yard"), ["rocks/a.bin"])


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Menu(unittest.TestCase):
    def test_every_part_can_be_found_and_says_what_it_shows(self):
        done = subprocess.run([sys.executable, KIT / "show.py", "--list", "parts"], text=True, capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        for name, part in every().items():
            self.assertRegex(done.stdout, rf"(?m)^{name} +\S.{{20,}}")


if __name__ == "__main__":
    unittest.main()
