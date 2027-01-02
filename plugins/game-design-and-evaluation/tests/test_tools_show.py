"""Runs show.py the way a person would, on models whose sides, sizes and movements are known, and reads what comes out."""

import base64
import gzip
import html
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent / "show"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
QUICK = "--quality", "draft", "--wide", "800"
SIX = "--parts", "around", "--sides", "front", "left", "back", "right", "above", "below", "--look", "white", *QUICK  # of a die, each in a strong colour of its own
PLACE = "--parts", "photo", "--world", "sand-sea", "--quality", "draft", "--wide", "240"
# A look that draws its own page: a green square with one half cut off it by a shape that's larger than it, and a number that it has read out of the model itself.
STAMP = """
from figures import figure
from figures.kit import Drawing
from photo import Art

LOOK = dict(ground="#f4f4f2", type="#22262e", letters="bold", says="a green stamp", parts=("cover",),
            covers=dict.fromkeys(("around", "ring", "closest", "layers", "size", "moves", "numbers"), "cover"))


@figure("cover", "", "a stamp", look="stamp", reads=("looks.stamp._ink:corners",), edge=True)
def cover(ask, models):
    def draw(page, x, y, wide, tall):
        page.picture(Art("looks.stamp._ink:square", models[0].file, dict(hue=[0.0, 0.8, 0.1])), x, y, wide, tall, says="a stamp", cut=[(x - wide, y - tall), (x + 2 * wide, y - tall), (x - wide, y + 2 * tall)])
        page.words(f"{models[0].told['corners']} corners", x + wide * 0.6, y + tall * 0.9, "title")

    return Drawing(lambda wide: wide * 0.5, draw)
"""
INK = """
import bpy


def corners(opened):
    return sum(len(part.points) for part in opened.subject.parts)


def square(opened, path, dots, quality, engine, hue):
    image = bpy.data.images.new("stamp", *dots, alpha=True)
    image.pixels.foreach_set([*hue, 1.0] * (dots[0] * dots[1]))
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
"""
# Has Blender's preferences name a graphics card, whether there is one or not: the first kind that this Blender was built for.
NAMED = """if True:
    import bpy
    def named():
        cards = bpy.context.preferences.addons["cycles"].preferences
        for kind in "CUDA", "METAL", "HIP", "ONEAPI":
            try:
                cards.compute_device_type = kind
                return kind
            except TypeError:
                pass
"""
# Has no card that Cycles could use, and ends as soon as it's asked whether it can draw the way a game does.
ENDS = """if True:
    import os, sys
    sys.path.insert(0, os.environ["KIT"])
    from gde import look
    import studio
    print("Blender", file=open(os.environ["STARTED"], "a"))
    look.device = lambda *kinds: "CPU"
    studio.auto_engine = lambda work: os.abort()
"""
# Two cards that Cycles is offered, of which one is only imitated, and that one by itself. Says for whoever chooses cards here which ones it takes.
CARDS = """
from types import SimpleNamespace as Some
import bpy
from gde import look
import worlds.draw
for names in ("Apple M3 Max", "Apple Paravirtual device"), ("Apple Paravirtual device",):
    for choose in look.device, worlds.draw._card:
        live = [Some(id=name, name=name, type="METAL", use=False) for name in names]
        live.append(Some(id="old", name="Old driver", type="METAL", use=False, meets_driver_requirement=False))
        cards = live + [Some(id="gone", name="Unplugged", type="CUDA", use=False), Some(id="cpu", name="CPU", type="CPU", use=True)]
        some = Some(devices=cards, get_devices=lambda: None, get_devices_for_type=lambda kind: live, get_num_gpu_devices=lambda: sum(card.use for card in live), compute_device_type="")
        look.bpy = worlds.draw.bpy = Some(context=Some(scene=bpy.context.scene, preferences=Some(addons={"cycles": Some(preferences=some)})))
        chosen = choose() not in ("CPU", False)
        assert some.compute_device_type == ("METAL" if chosen else "NONE")
        print("TAKES", chosen, [card.name for card in cards if card.use and card.type != "CPU"])
for kinds, expected in [(("OPTIX",), "OPTIX"), (("OPTIX", "CUDA"), "CUDA")]:
    live[:] = [Some(id=kind, name=kind, type=kind, use=False) for kind in kinds]
    some.devices = live
    assert look.device() == expected
"""
# What takes the grain out of a small picture, a large one and a small one again, and after that once the card has given up on doing it.
GRAIN = """
import bpy
from photo import taking
scene = bpy.context.scene
scene.render.engine, scene.cycles.device, scene.cycles.denoising_use_gpu = "CYCLES", "GPU", True
room = taking.Room.__new__(taking.Room)
room.scene, room.quality, room.engine, room.notes = scene, "good", "gpu", []
def take(few, gives_up=False):
    print("GRAIN", "card" if scene.cycles.denoising_use_gpu else "processor")
    if gives_up:
        scene.cycles.denoising_use_gpu = False
        return "the graphics card gave up on it"
    return ""
for side in 800, 8192, 800:
    taking.rigs.take = take
    room.draw("/nowhere/one.png", side, side, 8)
taking.rigs.take = lambda few: take(few, True)
room.draw("/nowhere/one.png", 800, 800, 8)
taking.rigs.take = take
room.draw("/nowhere/one.png", 800, 800, 8)
"""
# And a card that draws as many pictures as AFTER says and gives up on the next, as one does that other programs fill meanwhile. Blender sets a card up for as long as the preferences name it, also where
# the processor is to draw. Nobody has listed its words, since Blender has some twenty for that and the makers of the cards have theirs.
GIVES_UP = NAMED + """
    import os, sys
    sys.path.insert(0, os.environ["KIT"])
    import cycles
    from gde import look
    from joined import library
    library("worlds")
    import worlds.draw
    look.device = worlds.draw._card = lambda: print("WANTED") or named()
    left = [int(os.environ["AFTER"])]
    def until(does):
        def do(engine, *told):
            print("LOOKS", told[0].scene_eval.cycles.samples)
            if bpy.context.preferences.addons["cycles"].preferences.compute_device_type != "NONE":
                left[0] -= 1
                if left[0] < 0:
                    engine.report({"ERROR"}, "Gone for a walk (Unknown error)")
                    return engine.error_set("Gone for a walk (Unknown error)")
            return does(engine, *told)
        return do
    cycles.engine.render, cycles.engine.bake = until(cycles.engine.render), until(cycles.engine.bake)
"""
BLENDER = os.environ.get("BLENDER", "blender")
BROWSER = os.environ.get("BROWSER") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"))), None)


class Show(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def show(self, *args, ok=True, script=KIT / "show.py", cwd=None, env=None):
        done = subprocess.run([sys.executable, script, *map(str, args)], text=True, capture_output=True, cwd=cwd or self.work, env=env, timeout=1500)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def words(self, page):
        """Every line of words on a page for a browser, as laid out for a wide window."""
        wide = (self.work / page).read_text(encoding="utf-8").split('<svg class="page p1"')[0]
        return [html.unescape(line) for line in re.findall(r"<text[^>]*>([^<]*)</text>", wide)]

    def pictures(self, page):
        """What each picture on that page says it shows."""
        wide = (self.work / page).read_text(encoding="utf-8").split('<svg class="page p1"')[0]
        return [html.unescape(told) for told in re.findall(r'<use [^>]*aria-label="([^"]*)"', wide)]

    def looked(self, page):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "seen.py", self.work / page], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout.splitlines()

    def seen(self, page):
        """{a strong colour: how much of the page it covers, how far across there's most of it, and how far down}"""
        return {hue: tuple(map(float, rest)) for hue, *rest in (line.split()[1:] for line in self.looked(page) if line.startswith("SEEN"))}

    def six(self, page):
        """The colours of a die's sides on such a page, in the order they stand in."""
        seen = self.seen(page)
        halfway = sum(down for _, _, down in seen.values()) / len(seen)  # six of them stand in two rows
        return sorted(seen, key=lambda hue: (seen[hue][2] > halfway, seen[hue][1]))

    def white(self, page):
        """How much of a page is white."""
        return next(float(line.split()[1]) for line in self.looked(page) if line.startswith("WHITE"))

    def size(self, page):
        head = (self.work / page).read_bytes()[:24]
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")

    def test_one_file_makes_a_page_with_its_own_numbers(self):
        told = self.show("Crate.glb", "-o", "one.png", "one.html", *QUICK)
        self.assertEqual(self.size("one.png")[0], 800)
        words = self.words("one.html")
        for word in ("Crate", "12", "1.50 m", "Triangles", "All the way round", "The numbers"):
            self.assertIn(word, words)
        self.assertRegex(told, r"not on it: match, because .*--match; .*moves, because nothing in it moves")
        self.assertEqual(told.count("taking "), 1)  # both show the same pictures, one of them smaller
        self.assertRegex(told, r"settled by itself: --view=\S+ --look '#\w{6}' --role prop\. --explain")
        self.assertRegex(told, r"(?s)Crate:.*blocking: real size 1.50 m.*retopology: triangles 12 \(good\)")  # and for whoever can't read them off a picture

    def test_png_rows_keep_their_colours_across_strips(self):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "rows.py", self.work / "rows.png"], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_the_same_call_gives_the_same_page(self):
        """Made twice in different folders, at another time and with everything that Python shuffles shuffled another way."""
        asked = "Hopper.glb", "-o", "same.html", "same.png", "--parts", "cover", "moves", "numbers", "--words", "make it hop", *QUICK
        made = []
        for shuffled in "1", "2":
            with tempfile.TemporaryDirectory() as folder:
                shutil.copy(self.work / "Hopper.glb", folder)
                self.show(*asked, cwd=folder, env=dict(os.environ, PYTHONHASHSEED=shuffled))
                for name in "same.html", "same.png":
                    shutil.copy(Path(folder) / name, self.work / f"{shuffled}-{name}")
                page = (self.work / f"{shuffled}-same.html").read_text(encoding="utf-8")
                self.assertNotIn(folder, page)
                self.assertNotIn(tempfile.gettempdir(), page)
                made.append(re.sub(r"data:image/webp;base64,[A-Za-z0-9+/=]+", "a picture", page))
        self.assertGreater(made[0].count("a picture"), 10)
        self.assertTrue(made[0] == made[1], "the pages differ in more than their pictures")
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "alike.py", self.work / "1-same.png", self.work / "2-same.png"], text=True, capture_output=True, timeout=600)
        worst, mean = map(float, re.search(r"ALIKE (\S+) (\S+)", done.stdout).groups())
        self.assertLessEqual(worst, 6)  # what a graphics card adds up in another order comes out a step or two apart, in few places
        self.assertLess(mean, 0.05)

    def test_a_model_a_hundred_times_as_large_gets_the_same_page_with_every_length_a_hundred_times_as_long(self):
        for folder, much in ("small", 0.1), ("large", 10):
            (self.work / folder).mkdir()
            corners = [(x * much, y * much, z * much) for y in (0, 2) for x, z in ((-0.5, 0.5), (0.5, 0.5), (0.5, -0.5), (-0.5, -0.5))]
            (self.work / folder / "Block.obj").write_text("".join("v %g %g %g\n" % corner for corner in corners) + "f 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n", encoding="utf-8")
            self.show(f"{folder}/Block.obj", "-o", f"{folder}.html", "--parts", "cover", "around", "numbers", "--numbers", "size", "triangles", "draws", "--view=30,18", "--role", "prop", "--look", "white", *QUICK)
        metres = {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000}

        def told(page, much):
            """Its words, with every length in metres and divided by that."""
            return [re.sub(r"([\d.]+) (mm|cm|m|km)\b", lambda found: f"{float(found[1]) * metres[found[2]] / much:.3g}", line) for line in self.words(page)]

        self.assertIn("0.2", told("small.html", 1))
        self.assertEqual(told("small.html", 0.1), told("large.html", 10))
        self.assertEqual(self.pictures("small.html"), self.pictures("large.html"))

    def test_several_models_the_other_way_round_get_the_same_pictures_and_words(self):
        asked = "--view=30,18", "--parts", "around", "numbers", "--numbers", "size", "triangles", "draws", "--look", "white", "--title", "Three things", *QUICK
        files = ["Crate.glb", "Other.glb", "Dice.glb"]
        self.show(*files, "-o", "forth.html", *asked)
        self.show(*reversed(files), "-o", "back.html", *asked)
        for what in self.words, self.pictures:
            self.assertEqual(sorted(what("forth.html")), sorted(what("back.html")))
            self.assertNotEqual(what("forth.html"), what("back.html"))

    def test_each_side_is_where_it_says_it_is(self):
        self.show("Dice.glb", "-o", "dice.png", *SIX)
        self.assertEqual(self.six("dice.png"), ["blue", "green", "red", "yellow", "cyan", "magenta"])

    def test_several_models_are_seen_from_the_same_places_and_measured_alike(self):
        self.show("First=Crate.glb", "Second=Other.glb", "Dice.glb", "-o", "three.html", "--by", "Ada", "--took", "2 min", "3 min", "4 min", *QUICK)
        words, pictures = self.words("three.html"), self.pictures("three.html")
        many = [sum(told.startswith(name + ", ") for told in pictures) for name in ("First", "Second", "Dice")]
        self.assertEqual(many, [many[0]] * 3)
        self.assertGreater(many[0], 6)
        for name, took in ("First", "2 min"), ("Second", "3 min"), ("Dice", "4 min"):
            self.assertTrue(any(name in word for word in words))
            self.assertIn(f"Made by Ada, in {took}", " ".join(words))
        self.assertEqual(words.count("12"), 1)  # what's the same for all is said once

    def test_a_kept_page_changes_without_a_picture_taken_twice(self):
        asked = "a box for my 游戏"
        self.assertIn("taking", self.show("Crate.glb", "-o", "box.html", "--parts", "cover", "--keep", *QUICK))
        told = self.show("box.show", "-o", "again.html", "--look", "ember", "--words", asked, "--title", "Kiste")
        self.assertNotIn("taking", told)
        self.assertNotIn("reading", told)
        words = " ".join(self.words("again.html"))
        self.assertIn("Kiste", words)
        self.assertIn("游戏", words)
        kept = json.loads((self.work / "box.show" / "page.json").read_text(encoding="utf-8"))
        self.assertEqual((kept["look"], kept["title"], kept["models"][0]["words"]), ("ember", "Kiste", asked))
        self.assertEqual((self.work / "box.show" / kept["models"][0]["file"]).resolve(), (self.work / "Crate.glb").resolve())

    def test_a_changed_model_is_read_and_taken_anew(self):
        shutil.copy(self.work / "Crate.glb", self.work / "Same.glb")
        self.show("Same.glb", "-o", "same.html", "--parts", "cover", "--keep", *QUICK)
        shutil.copy(self.work / "Hopper.glb", self.work / "Same.glb")
        told = self.show("same.show", "--parts", "moves", "-o", "same.html")
        self.assertIn("reading 1 model", told)
        self.assertIn("Hop", self.words("same.html"))

    def test_the_studio_that_a_model_was_photographed_in_is_no_part_of_it(self):
        self.show("Staged.blend", "-o", "staged.html", "--parts", "cover", *QUICK)
        self.assertIn("1.00 m", self.words("staged.html"))
        done = subprocess.run([sys.executable, KIT / "look.py", "Staged.blend", "--facts"], text=True, capture_output=True, cwd=self.work, timeout=600)
        self.assertRegex(done.stdout, r"12 triangles")

    def test_the_ground_in_a_game_file_is_left_out_and_said_and_can_be_kept(self):
        asked = "--parts", "cover", "size", "--numbers", "triangles", "draws"
        told = self.show("Grounded.glb", "-o", "without.html", *asked, *QUICK)
        self.assertRegex(told, r"Grounded: left out Ground, .*--ground keeps it")
        self.assertRegex(told, r"triangles 120\b(.|\n)*draw calls 10\b")  # a block and nine knobs, of twelve triangles each
        shown = " ".join(self.words("without.html"))
        self.assertIn("1.00 m", shown)
        self.assertNotIn("40.00 m", shown)
        self.assertIn("without Ground", shown)
        told = self.show("Grounded.glb", "-o", "with.html", "--ground", "--keep", *asked, *QUICK)
        self.assertNotIn("left out", told)
        self.assertRegex(told, r"triangles 132\b(.|\n)*draw calls 11\b")
        self.assertIn("40.00 m wide, 1.10 m tall", self.words("with.html"))
        self.assertNotIn("left out", self.show("with.show", "-o", "with.html", "--title", "Again"))
        self.assertIn("40.00 m wide, 1.10 m tall", self.words("with.html"))
        self.assertIn("left out Ground", self.show("with.show", "-o", "with.html", "--no-ground"))

    def test_every_command_that_measures_leaves_out_the_same_ground(self):
        def told(*command):  # look.py doesn't end well as long as it has something to say
            done = subprocess.run([sys.executable, *command], text=True, capture_output=True, cwd=self.work, timeout=600)
            return done.stdout + done.stderr
        for command in (KIT / "look.py", "Grounded.glb", "--facts"), (KIT / "facts", "Grounded.glb", "--pick", "size", "triangles"):
            without, kept = told(*command), told(*command, "--ground")
            self.assertRegex(without, r"Grounded\.glb: left out Ground, .*--ground keeps it")
            self.assertRegex(without, r"\b120\b")
            self.assertNotIn("left out", kept)
            self.assertRegex(kept, r"\b132\b")
            self.assertRegex(kept, r"\b40(\.0+)? m wide")
        self.assertRegex(told(KIT / "facts", "Crate.glb", "--against", "Grounded.glb", "--pick", "missing_here"), r"Grounded\.glb: left out Ground, ")  # what it's held against is a model too
        self.assertRegex(told(KIT / "facts", "Staged.blend", "--pick", "triangles"), r"\b12\b(.|\n)*Staged\.blend: left out Cube, ")  # and so is what says of itself that it's a stage
        told(KIT / "look.py", "Grounded.glb", "--ground", "--as", "clay", "--width", "800", "-o", "clay.png")
        self.assertIn("green", self.seen("Grounded-plain.png"))  # the picture to paint over that it takes of its own accord
        self.assertRegex(told(KIT / "look.py", "Grounded.glb", "Crate.glb", "--near", "Ground", "-o", "two.png"), r"no part.*'Ground'(.|\n)*left out Ground, ")
        named = "look.py", "Grounded.glb", "--near", "Ground", "-o", "near.png"
        self.assertRegex(told(KIT / named[0], *named[1:]), r"no part.*'Ground'(.|\n)*left out Ground, .*--ground keeps it")
        told(KIT / named[0], *named[1:], "--ground")
        self.assertTrue((self.work / "near.png").is_file())

    def test_what_is_left_out_is_said_again_when_nothing_is_read_again(self):
        for reads in True, False:
            told = self.show("Grounded.glb", "--inspect", "--quality", "draft")
            self.assertEqual("reading" in told, reads)
            self.assertEqual(told.count("left out Ground"), 1, told)

    def test_large_flat_parts_that_nothing_stands_on_stay(self):
        for name, size in ("Switch", "4.00 m wide, 2.00 m tall"), ("Moth", "4.20 m wide, 20.0 cm tall"):
            told = self.show(f"{name}.glb", "-o", "flat.html", "--parts", "size", *QUICK)
            self.assertNotIn("left out", told)
            self.assertIn(size, self.words("flat.html"))

    def test_a_part_that_was_left_out_is_said_to_be_when_somebody_names_it(self):
        self.assertRegex(self.show("Grounded.glb", "--near", "Ground", *QUICK, ok=False), r"Ground was left out .*--ground keeps it")

    def test_something_flat_is_as_large_as_it_is_wide(self):
        self.show("Rug.glb", "-o", "rug.html", "--parts", "cover", "numbers", "--numbers", "size", *QUICK)
        said = self.words("rug.html")
        self.assertIn("1.00 m", said)
        self.assertNotIn("0 m", said)

    def test_sides_that_somebody_names_are_the_ones_on_the_page(self):
        self.show("Dice.glb", "-o", "sides.html", "--sides", "back", "left", *QUICK)
        said = self.words("sides.html")
        self.assertEqual([word for word in said if word in ("Front", "Back", "Left", "Right")], ["Back", "Left"])

    def test_something_plain_gets_a_close_look_only_when_somebody_asks(self):
        self.assertIn("closest, because", self.show("Veil.glb", "-o", "veil.html", *QUICK))
        self.show("Veil.glb", "Crate.glb", "-o", "close.html", "close.png", "--parts", "closest", *QUICK)
        page = (self.work / "close.html").read_text(encoding="utf-8")
        for name in "Veil", "Crate":
            self.assertRegex(page, rf"{name}, [a-z]+( \d)? close up")
        self.assertGreater(self.size("close.png")[1], 100)

    def test_a_close_look_finds_the_fine_work_wherever_it_is(self):
        self.show("Grounded.glb", "-o", "closest.png", "--parts", "closest", "--set", "closest.many=1", "--look", "white", *QUICK)
        seen = self.seen("closest.png")
        self.assertGreater(seen["red"][0], 0.05)  # which is under a hundredth of the whole side they're on
        self.assertNotIn("green", seen)

    def blender(self, first, **env):
        """What has the command work with a Blender in which something else happens first."""
        blender = self.work / "blender"
        blender.write_text(f"#!{sys.executable}\nimport os, sys\nat = sys.argv.index('-P')\nos.execvp({BLENDER!r}, ['blender', *sys.argv[1:at], '--python-expr', {first!r}, *sys.argv[at:]])\n", encoding="utf-8")
        blender.chmod(0o755)
        return {**os.environ, "BLENDER": str(blender), "KIT": str(KIT), **env}

    def giving_up(self, after=0):
        """One whose graphics card gives up after so many pictures."""
        return self.blender(GIVES_UP, AFTER=str(after))

    def test_a_blender_that_ends_when_it_is_asked_for_graphics_draws_all_the_same(self):
        """As it does under Windows without a graphics card. What it has said of itself until then holds, and it's asked only once, since each time costs another Blender."""
        started, small = self.work / "started.txt", ("--quality", "draft", "--wide", "160", "--jobs", "1")
        env = self.blender(ENDS, STARTED=str(started))
        for asked in ("--check", "Dice.glb"), ("Dice.glb", "-o", "dice.mp4", "--seconds", "0.5", "--fps", "4", *small), ("Dice.glb", "-o", "dice.png", "--parts", "cover", *small):
            with self.subTest(asked[-1]):
                told = self.show(*asked, env=env)
                self.assertEqual(len(started.read_text().split()), 2)  # the one that ends, and another that goes on without asking
                started.unlink()
                if asked[0] == "--check":
                    self.assertIn("ready", told.splitlines())
                    self.assertRegex(told, r"(?m)^Blender: \d+\.\d+\.\d+ at .*couldn't say what it draws with")

    def test_check_reports_selection_and_obeys_the_engine(self):
        told = self.show("--check", "--engine", "cpu", "--jobs", "1")
        self.assertIn("Cycles selected the processor", told)
        self.assertNotIn("It draws with", self.show("--check", "--jobs", "1"))
        self.show("--new", "place", "check_place.py")
        mark = self.work / "queried"
        first = GIVES_UP + """
    import studio
    from pathlib import Path
    def queried(*args):
        Path(os.environ["QUERIED"]).touch()
        return "cpu"
    studio.auto_engine = worlds.draw._card = queried
"""
        told = self.show("--check", "check_place.py", "--engine", "cpu", "--jobs", "1", env=self.blender(first, AFTER="0", QUERIED=str(mark)))
        self.assertIn("ready", told.splitlines())
        self.assertFalse(mark.exists())

    def test_a_card_that_is_only_imitated_is_left_alone(self):
        """As a Mac inside another computer has one, which Cycles waits for without end."""
        (self.work / "cards.py").write_text(CARDS, encoding="utf-8")
        done = subprocess.run([sys.executable, KIT / "run.py", self.work / "cards.py"], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual([line for line in done.stdout.splitlines() if line.startswith("TAKES")], ["TAKES True ['Apple M3 Max']"] * 2 + ["TAKES False []"] * 2, done.stdout + done.stderr)

    def test_the_processor_takes_the_grain_out_of_what_is_too_large_for_a_card(self):
        """Or the card would give up on it, and all of it be drawn a second time. Once it has given up on a small one, that stays with the processor too."""
        (self.work / "grain.py").write_text(GRAIN, encoding="utf-8")
        done = subprocess.run([sys.executable, KIT / "run.py", self.work / "grain.py"], text=True, capture_output=True, timeout=600)
        self.assertEqual([line for line in done.stdout.splitlines() if line.startswith("GRAIN")], [f"GRAIN {who}" for who in ("card", "processor", "card", "card", "processor")], done.stdout + done.stderr)

    def test_a_picture_that_the_graphics_card_gives_up_on_is_drawn_by_the_processor(self):
        for after in 0, 1:
            with self.subTest(after=after):
                told = self.show("Dice.glb", "-o", "walk.png", *SIX, env=self.giving_up(after))
                self.assertIn("(Gone for a walk (Unknown error)), so the processor drew it", told)
                self.assertEqual(self.six("walk.png"), ["blue", "green", "red", "yellow", "cyan", "magenta"])

    def test_so_is_a_picture_in_a_place(self):
        told = self.show("Dice.glb", "-o", "far.png", *PLACE, "--trace", env=self.giving_up())
        self.assertIn("Gone for a walk", told)
        self.assertTrue(self.seen("far.png"))

    def test_a_picture_of_noise_has_as_much_of_it_as_it_says_whatever_draws_it(self):
        """The processor looks at each dot less often than a graphics card does, but not where that's what a picture shows."""
        told = self.show("Dice.glb", "-o", "noise.png", "--parts", "noise", "around", *QUICK, "--trace", env=self.giving_up())
        looks = list(map(int, re.findall(r"^LOOKS (\d+)", told, re.M)))
        self.assertLessEqual({1, 4, 16, 64}, set(looks))
        ordinary = [look for look in looks if look not in (1, 16, 64)]
        self.assertGreater(len(ordinary), 12)
        self.assertLessEqual(ordinary.count(max(ordinary)), 2, looks)  # the first of each Blender's, which the card was still asked for

    def test_whoever_asks_for_the_processor_gets_nothing_else(self):
        """Nobody even asks whether there is a card: for a place and what a model wears that has to be printed before a browser can turn it, for the survey of a map, and for the plan of a film."""
        env, small = self.giving_up(), ("--quality", "draft", "--wide", "240", "--engine", "cpu", "--trace")
        for name, *asked in (["slow.html", "Toy.blend", "--parts", "cover", "scene", "--world", "sand-sea"], ["slow.png", "Dice.glb", "--parts", "cover", "--look", "atlas"],
                             ["slow.mp4", "Dice.glb", "--light", "catalogue", "--seconds", "0.5", "--fps", "4"]):
            with self.subTest(name=name):
                told = self.show(*asked, "-o", name, *small, env=env)
                self.assertIn("LOOKS", told)
                self.assertNotIn("WANTED", told)
        self.assertIn('data-model="m0"', (self.work / "slow.html").read_text(encoding="utf-8"))

    def test_a_graphics_card_that_is_taken_away_for_real_is_done_without(self):
        """What a stand-in can't tell is how Blender itself goes on after that. The card is only taken away from this one."""
        if sys.platform != "linux" or not shutil.which("cc"):
            self.skipTest("it takes Linux and a C compiler")
        taker, asked = self.work / "retain.so", self.work / "asked"
        subprocess.run(["cc", "-shared", "-fPIC", "-o", taker, HERE / "retain.c", "-ldl"], check=True, capture_output=True, timeout=600)
        for given in 0, 1:  # to neither of two Blenders, or to one
            with self.subTest(given=given):
                asked.unlink(missing_ok=True)
                told = self.show("Crate.glb", "Dice.glb", "-o", "taken.png", *SIX, "--jobs", "2", env={**os.environ, "LD_PRELOAD": str(taker), "RETAINED": str(asked), "GIVEN": str(given)})
                if not asked.exists():
                    self.skipTest("Blender finds no graphics card here that it uses through CUDA")
                self.assertGreater(asked.stat().st_size, given)
                self.assertIn("so the processor drew it", told)
                self.assertLessEqual({"blue", "green", "red", "yellow", "cyan", "magenta"}, set(self.seen("taken.png")))

    def test_nobody_finds_their_graphics_card_put_away(self):
        """Where it runs inside somebody's own Blender, with preferences that name a card, those are the same afterwards. Blender may save them by itself when it's closed."""
        own = self.work / "own"
        (own / "config").mkdir(parents=True)  # or Blender would read those of whoever runs this
        env = {**self.giving_up(), "BLENDER_USER_RESOURCES": str(own)}
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python-expr", NAMED + "    print(named(), bpy.ops.wm.save_userpref())"], env=env, check=True, capture_output=True, timeout=600)
        kept = lambda: {path.relative_to(own): (path.read_bytes(), path.stat().st_mtime_ns) for path in own.rglob("*") if path.is_file()}
        before = kept()
        self.assertIn(Path("config", "userpref.blend"), before)
        self.show("--pack", "anywhere.py")
        done = subprocess.run([BLENDER, "-b", "-P", self.work / "anywhere.py", "--", "Dice.glb", "-o", "own.png", *SIX], text=True, capture_output=True, cwd=self.work, env=env, timeout=1500)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("so the processor drew it", done.stdout + done.stderr)
        self.assertEqual(kept(), before)

    def test_a_missing_picture_is_said(self):
        self.assertRegex(self.show("Torn.blend", "-o", "torn.png", "--parts", "cover", *QUICK), r"Torn: 1 of its pictures can't be found.*Bark.png")

    def test_everything_about_a_page_can_be_found_out_and_had_otherwise(self):
        told = self.show("Hopper.glb", "--explain")
        self.assertRegex(told, r"(?m)^view: .*\. The side that says most about it\. --view ROUND,UP")
        self.assertRegex(told, r"(?m)^movements: Hop, Jump\.|^movements: Jump, Hop\.")
        self.assertRegex(told, r"moves\.many=8")
        self.assertNotIn("taking", told)
        self.show("Hopper.glb", "-o", "few.html", "--parts", "moves", "--clips", "hop", "--set", "moves.many=3", *QUICK)
        self.assertEqual(sum("in the middle of Hop" in one for one in self.pictures("few.html")), 3)
        self.assertIn("Of moves there are many, clips", self.show("Hopper.glb", "--set", "moves.mny=3", ok=False))
        self.assertIn("many takes a whole number, as 8", self.show("Hopper.glb", "--set", "moves.many=few", ok=False))

    def test_feet_and_inches(self):
        self.show("Crate.glb", "-o", "feet.html", "--parts", "numbers", "--units", "imperial", *QUICK)
        self.assertIn("4 ft 11 in", self.words("feet.html"))

    def test_explaining_a_wall_lists_the_first_forty_picture_names(self):
        told = self.show(*(["Box=Crate.glb"] * 43), "--parts", "wall", "--view", "front", "--look", "white", "--explain", "--jobs", "1")
        names = ["wall-front-box", *(f"wall-front-box-{i}" for i in range(2, 41))]
        self.assertIn("pictures: " + ", ".join(names) + " and 3 more.", told)
        self.assertIn("--dots wall-front-box=4096", told)

    def test_a_folder_of_any_size_goes_on_a_wall(self):
        yard = self.work / "yard"
        yard.mkdir()
        for i in range(13):
            shutil.copy(self.work / ("Crate.glb" if i % 2 else "Other.glb"), yard / f"Box {i:02}.glb")
        told = self.show("yard", "-o", "wall.html", "wall.png", "--parts", "wall", *QUICK)
        self.assertEqual([word for word in self.words("wall.html") if word.startswith("Box ")], [f"Box {i:02}" for i in range(13)])
        self.assertIn("reading 13 models", told)

    def test_a_page_never_takes_the_place_of_something_it_did_not_make(self):
        here = self.work / "drawer"
        here.mkdir()
        shutil.copy(self.work / "Crate.glb", here)
        shutil.copy(self.work / "Other.glb", here)
        mine = here / "Crate.png"
        mine.write_bytes(b"somebody's picture")
        page = "--parts", "cover", *QUICK
        told = self.show("Crate.glb", *page, cwd=here)
        self.assertIn("Crate-page.png: 800 x", told)
        self.assertIn("Crate.png is a picture that these commands didn't make, so it stays", told)
        self.assertIn("didn't make it, so it stays", self.show("Crate.glb", "-o", "Crate.png", *page, cwd=here, ok=False))
        self.assertEqual(mine.read_bytes(), b"somebody's picture")
        self.assertIn("Crate-page.png: 800 x", self.show("Crate.glb", *page, cwd=here))  # its own older page it does replace
        self.assertIn("before-after.png: 800 x", self.show("Before=Crate.glb", "After=Other.glb", *page, cwd=here))
        self.assertIn("before-after-2.png: 800 x", self.show("Before=Other.glb", "After=Crate.glb", *page, cwd=here))
        self.assertEqual(sorted(one.name for one in here.iterdir()), ["Crate-page.png", "Crate.glb", "Crate.png", "Other.glb", "before-after-2.png", "before-after.png"])

    def test_a_file_that_cannot_be_opened_leaves_the_others_their_page(self):
        some = self.work / "some"
        some.mkdir()
        for name in "Crate.glb", "Other.glb":
            shutil.copy(self.work / name, some)
        (some / "Broken.glb").write_bytes((self.work / "Dice.glb").read_bytes()[:900])
        told = self.show("some", "-o", "some.html", "--parts", "cover", *QUICK)
        self.assertRegex(told, r"left out: Broken.glb: \S")
        self.assertEqual([word for word in self.words("some.html") if word in ("Crate", "Other", "Broken")], ["Crate", "Other"])
        self.assertIn("Broken.glb", self.show("some/Broken.glb", "-o", "none.png", *QUICK, ok=False))

    def test_a_long_page_goes_on_in_another_picture(self):
        told = self.show("Crate.glb", "-o", "long.png", "--parts", "cover", "layers", "numbers", "--tall", "900", *QUICK)
        sizes = [self.size(name) for name in re.findall(r"long(?:-\d)?\.png(?=: 800 x)", told)]
        self.assertGreater(len(sizes), 1)
        self.assertTrue(all(wide == 800 and tall <= 900 for wide, tall in sizes), sizes)
        self.show("Crate.glb", "-o", "whole.png", "--parts", "cover", "layers", "numbers", "--tall", "0", *QUICK)
        self.assertAlmostEqual(self.size("whole.png")[1], sum(tall for _, tall in sizes), delta=len(sizes))

    def test_an_agent_is_told_how_to_get_a_page_that_it_can_read(self):
        asked = "Crate.glb", "-o", "large.png", "--parts", "cover", "around", "layers", "size", "numbers", "--quality", "draft"
        told = self.show(*asked)
        self.assertEqual(self.size("large.png")[0], 2400)  # which is what a person gets
        more = re.search(r"The same command with (--eyes agent -o \S+) at its end", told).group(1).split()
        told = self.show(*asked, *more)
        self.assertNotIn("for an agent", told)
        sheets = re.findall(r"large-to-read(?:-\d)?\.png(?=: )", told)
        self.assertGreater(len(sheets), 1)
        for sheet in sheets:
            self.assertLessEqual(max(self.size(sheet)), 2000)

    def browsed(self, page, script="", picture=None, still=False):
        """What a page is once its models have come, or a picture of it. script: what somebody does with it, which can leave something in the page's title. still: without its scripts."""
        used, text = self.work / f"used-{page}", (self.work / page).read_text(encoding="utf-8")
        # A browser's clock runs ahead of its work in this mode, so something has to hold it up.
        hold = "setInterval(() => { let k = 0; for (let i = 0; i < 6e7; i++) k += i; window.k = k; }, 100);"
        wrong = "addEventListener('error', (e) => { document.documentElement.dataset.wrong = e.message; });"
        used.write_text(re.sub(r"(?s)<script.*?</script>", "", text) if still else text.replace("<head>", f"<head><script>{wrong}</script>") + f"<script>{hold}{script}</script>", encoding="utf-8")
        with tempfile.TemporaryDirectory() as mine:
            done = subprocess.run([BROWSER, "--headless", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--force-prefers-reduced-motion", f"--user-data-dir={mine}",
                                   "--window-size=1200,900", "--virtual-time-budget=40000", f"--screenshot={picture}" if picture else "--dump-dom", used.as_uri()], text=True, capture_output=True, timeout=300)
        self.assertNotIn('data-wrong="', done.stdout)
        return done.stdout or done.stderr[-2000:]

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_a_browser_shows_the_models_themselves_and_their_pictures_where_it_cannot(self):
        self.show("Hopper.glb", "Other.glb", "-o", "live.html", "--parts", "cover", *QUICK)
        dom = self.browsed("live.html", """(async () => {
            const live = () => [...document.querySelectorAll('canvas.there')].length;
            const still = () => [...document.querySelectorAll('use[data-live*=turn]')].filter((one) => one.style.visibility !== 'hidden' && one.closest('.sheet').offsetParent).length;
            const said = [], until = async (when) => { for (let i = 0; i < 150 && !when(); i++) await new Promise((go) => setTimeout(go, 100)); said.push(`${live()} live, ${still()} still`); };
            await until(() => live() === 2 && still() === 0);
            for (const one of document.querySelectorAll('canvas')) one.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext();  // as a browser does that runs out of memory
            await until(() => live() === 0);
            await until(() => live() === 2 && still() === 0);
            document.title = said.join(' | ');
        })();""")
        self.assertIn("<title>2 live, 0 still | 0 live, 2 still | 2 live, 0 still</title>", dom)
        self.assertEqual(re.findall(r"<button[^>]*>([^<]*)</button>", dom), ["Finished", "Clay", "Triangles", "Hop", "Jump"])

    def test_a_picture_holds_what_hangs_under_the_middle_of_something_wide(self):
        """It sticks out in so few directions that none of those a model was measured in need be one of them."""
        self.show("Tray.glb", "-o", "tray.png", "--parts", "cover", "--view", "0,0", "--look", "white", *QUICK)
        self.assertGreater(self.seen("tray.png").get("red", (0,))[0], 0.002)  # its lowest quarter, in the shade

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_a_character_stands_and_moves_as_its_file_has_it(self):
        """Not as its skin was bound: this one was bound with its arm out, and saved with the arm up. That's what every engine shows, and a browser too."""
        self.show("Waving.glb", "-o", "waving.html", "--parts", "cover", "--look", "white", *QUICK)
        self.show("Waving.glb", "-o", "moves.png", "--parts", "moves", "--set", "moves.many=1", "--look", "white", *QUICK)
        for name in "still", "live":
            self.browsed("waving.html", picture=self.work / f"{name}.png", still=name == "still")
        still, live, moves = (self.seen(f"{name}.png") for name in ("still", "live", "moves"))
        for name, seen in ("still", still), ("live", live), ("moves", moves):
            with self.subTest(name):
                self.assertAlmostEqual(seen["red"][1], seen["blue"][1], delta=0.01)  # one right over the other
                self.assertLess(seen["red"][2], seen["blue"][2])
        for hue in "red", "blue":
            for i in 1, 2:
                self.assertAlmostEqual(still[hue][i], live[hue][i], delta=0.02)

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_what_is_made_of_nothing_stays_as_white_as_in_its_picture(self):
        """A browser would take it for metal, which is what these files mean where they don't say."""
        self.show("Bare.stl", "-o", "bare.html", "--parts", "cover", "--look", "cobalt", *QUICK)
        for name in "still", "live":
            self.browsed("bare.html", picture=self.work / f"{name}.png", still=name == "still")
        still, live = (self.white(f"{name}.png") for name in ("still", "live"))
        self.assertGreater(still, 0.02)
        self.assertAlmostEqual(live / still, 1, delta=0.3)

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_a_model_in_the_middle_of_the_work_turns_as_its_picture_shows_it(self):
        """With modifiers, colours that nodes mix, a mirrored copy, a shape of its own and things that nodes strew."""
        self.show("Toy.blend", "-o", "toy.html", "--parts", "cover", "--look", "white", *QUICK)
        for name in "still", "live":
            self.browsed("toy.html", picture=self.work / f"{name}.png", still=name == "still")
        still, live = self.seen("still.png"), self.seen("live.png")
        self.assertEqual(set(still), {"green", "magenta", "cyan", "yellow", "blue", "red"})
        self.assertEqual(set(live), set(still))
        del still["yellow"]  # its feet are there, but in the dark under it, which is darker in the picture
        for hue, (much, across, down) in still.items():
            with self.subTest(hue):
                self.assertAlmostEqual(live[hue][0] / much, 1, delta=0.3)
                self.assertAlmostEqual(live[hue][1], across, delta=0.02)
                self.assertAlmostEqual(live[hue][2], down, delta=0.02)
        self.assertNotEqual((self.work / "still.png").read_bytes(), (self.work / "live.png").read_bytes())
        self.assertIn(">Timeline</button>", self.browsed("toy.html"))

    def test_a_model_is_looked_over_once_for_everybody(self):
        """Two who ask at the same moment share the work, and whoever comes later has it at once, until the model is another one."""
        shutil.copy(self.work / "Hopper.glb", self.work / "Toad.glb")
        asked = "Toad.glb", "--inspect", "--quality", "draft"
        both = [subprocess.Popen([sys.executable, KIT / "show.py", *asked], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=self.work) for _ in range(2)]
        said = [one.communicate(timeout=1500)[0] for one in both]
        self.assertEqual([one.returncode for one in both], [0, 0], said)
        self.assertEqual(sum("reading 1 model" in one for one in said), 1, said)
        home = self.work / "Toad-inspected"
        told = json.loads((home / "inspected.json").read_text(encoding="utf-8"))
        numbers = [one["number"] for one in told["moments"]]
        self.assertGreater(len(numbers), 5)
        self.assertEqual(numbers, sorted(set(numbers)))
        self.assertTrue(all(one["name"] and one["why"] for one in told["moments"]))
        for sheet in told["sheets"]:
            wide, tall = self.size(home / sheet)
            self.assertEqual(wide, 1600)
            self.assertLessEqual(tall, 2000)  # an agent sees no more than that unshrunk
        self.assertNotIn("reading", self.show(*asked))
        self.show(*asked[:1], "--frames", numbers[1], "--quality", "draft")
        self.assertEqual(self.size(home / f"frame-{numbers[1]}.png")[0], 1600)
        shutil.copy(self.work / "Crate.glb", self.work / "Toad.glb")
        self.assertIn("reading 1 model", self.show(*asked))
        (self.work / "Broken.glb").write_bytes(b"this is no model")
        self.show("Broken.glb", "--inspect", ok=False)
        self.assertFalse((self.work / "Broken-inspected").exists())

    def test_what_bones_move_is_seen_to_move_when_it_is_looked_over(self):
        """It bows, which brings its arm down. Opened to be measured, its bones are held at rest, where no movement shows."""
        for model in "Bowing.glb", "Led.blend":  # by itself, and because its bones follow something that moves
            with self.subTest(model):
                asked = model, "--inspect", "--quality", "draft"
                self.show(*asked)
                home = self.work / f"{Path(model).stem}-inspected"
                told = json.loads((home / "inspected.json").read_text(encoding="utf-8"))["moments"]
                moments = [one["number"] for one in told if "Bow, " in one["name"] or one["kind"] == "how it moves"]
                self.assertGreater(len(moments), 1)
                for number in moments:
                    self.show(*asked, "--frames", number)
                heights = [seen["blue"][2] - seen["red"][2] for seen in (self.seen(home / f"frame-{number}.png") for number in moments)]
                self.assertGreater(max(heights) - min(heights), 0.05, heights)

    def test_two_versions_are_looked_over_side_by_side(self):
        self.show("Old=Crate.glb", "New=Other.glb", "--inspect", "--quality", "draft", "-o", "both")
        told = json.loads((self.work / "both" / "inspected.json").read_text(encoding="utf-8"))
        colours = self.seen("both/sheet.png")
        for hue in "blue", "red", "green", "yellow":  # the first is blue in front and red all round, the second green and yellow
            self.assertIn(hue, colours)
        self.assertEqual(len(told["files"]), 2)

    def test_every_look_there_is_can_be_chosen_by_eye(self):
        told = self.show("Crate.glb", "--try", "looks", "-o", "looks.html", *QUICK)
        words, pictures = self.words("looks.html"), self.pictures("looks.html")
        names = [line.split()[0] for line in self.show("--list", "looks").splitlines() if line[:1].isalpha()]
        self.assertGreater(len(names), 20)
        for name in names:
            self.assertTrue({name, f"--look {name}"} & set(words), name)
        self.assertGreaterEqual(told.count("drawing its cover as"), 4)
        self.assertGreater(len(pictures), len(names) - 5)

    def test_the_finished_picture_comes_by_itself(self):
        told = self.show("Crate.glb", "-o", "with.html", "--parts", "numbers", "--photo", "alone.png", "--shape", "2:1", *QUICK)
        self.assertEqual(self.size("alone.png"), (3840, 1920))
        self.assertIn("alone.png: 3840 x 1920", told)
        seen = self.seen("alone.png")
        self.assertGreater(seen["blue"][0], 0.05)  # its front
        self.assertAlmostEqual(seen["blue"][1], 0.5, delta=0.15)  # stands in the middle

    def test_a_page_of_stages_shows_each_with_its_pictures_and_its_numbers(self):
        told = self.show("Hopper.glb", "-o", "stages.html", "--stage", "animation", "simulation", "rigging", "--earlier", "blocking=Crate.glb", *QUICK)
        words = self.words("stages.html")
        for word in ("Hopper", "Animation", "How it moves", "Hop", "Movements", "Rigging", "Nothing to show for"):
            self.assertIn(word, words)
        self.assertRegex(" ".join(words), "Looked for, and none found: [^.]*bones")  # and no row of its own for what isn't there
        for word in ("The numbers", "All the way round", "Triangles"):
            self.assertNotIn(word, words)
        self.assertRegex(told, r"animation: movements 2,")
        self.assertRegex(told, r"nothing to show for: simulation, ")
        self.assertIn("Name one of its stages: blocking,", self.show("Hopper.glb", "--stage", "all", "--earlier", "shape=Crate.glb", ok=False))
        self.assertIn("no stage is called 'paint'", self.show("Hopper.glb", "--stage", "paint", ok=False))

    def test_a_single_face_gets_through_the_stages_of_its_shape_and_its_skin(self):
        """Nothing on it tells more than the rest, so there's no place to look at from close by, and hardly anything about it can be measured."""
        self.show("Rug.glb", "-o", "rug.html", "--stage", "modelling", "sculpting", "retopology", "uv", "baking", "camera", "rendering", *QUICK)
        words = self.words("rug.html")
        for word in ("Rug", "Through three lenses", "A picture out of noise", "Its triangles"):
            self.assertIn(word, words)

    def test_a_model_that_lies_on_its_back_is_stood_up_when_somebody_asks(self):
        shot = "--parts", "photo", "--view", "front", "--shape", "1:1", "--wide", "300", "--quality", "draft"
        told = self.show("Bottle.obj", "-o", "lies.png", *shot)
        self.assertIn("Bottle may be lying down", told)
        self.assertIn("--up front stands it up", told)
        self.assertLessEqual({"red", "blue"}, set(self.seen("lies.png")))  # its neck points at whoever looks, with its body behind it
        told = self.show("Bottle.obj", "--up", "front", "-o", "stands.png", *shot)
        self.assertNotIn("lying", told)
        self.assertRegex(told, "real size 1.20 m")
        seen = self.seen("stands.png")
        self.assertLess(seen["red"][2], seen["blue"][2])  # its neck above its body
        self.assertNotIn("lying", self.show("Crate.glb", "--explain"))
        self.show("Crate.glb", "--up", "left", "-o", "tipped.html", "--parts", "cover", *QUICK)  # the game file goes into the page as it is, but for what turns it
        held = re.search(r'data-model="m0">([^<]*)<', (self.work / "tipped.html").read_text(encoding="utf-8")).group(1)
        data = gzip.decompress(base64.b64decode(held))
        inside = json.loads(data[20 : 20 + int.from_bytes(data[12:16], "little")])
        self.assertEqual([inside["nodes"][i]["name"] for i in inside["scenes"][0]["nodes"]], ["turned"])

    def test_a_picture_stands_beside_the_side_that_it_shows(self):
        """Every side of this model has the same outline and a colour of its own, so only its colours can tell."""
        self.show("Dice.glb", "-o", "left.png", "--parts", "photo", "--view", "left", "--look", "white", "--quality", "draft", "--wide", "500")
        self.show("Dice.glb", "-o", "beside.png", "--match", "left.png", "--parts", "match", "--look", "white", *QUICK)
        seen = self.seen("beside.png")
        self.assertEqual(max(seen, key=lambda hue: seen[hue][0]), "green")
        self.assertAlmostEqual(seen["green"][1], 0.5, delta=0.1)  # on both halves of the page alike

    def test_a_look_in_a_folder_of_its_own_draws_its_page_and_travels_with_the_rest_in_one_file(self):
        kit, away = self.work / "kit", self.work / "away"
        shutil.copytree(KIT, kit, ignore=shutil.ignore_patterns("__pycache__"))
        look = kit / "looks" / "stamp"
        look.mkdir()
        (look / "__init__.py").write_text(STAMP, encoding="utf-8")
        (look / "_ink.py").write_text(INK, encoding="utf-8")
        away.mkdir()
        shutil.copy(self.work / "Crate.glb", away / "Fox.glb")
        self.assertRegex(self.show("--list", "looks", script=kit / "show.py"), r"(?m)^stamp +a green stamp$")
        self.show("--pack", "one.py", script=kit / "show.py")
        shutil.move(self.work / "one.py", away)
        shutil.rmtree(kit)
        with tempfile.TemporaryDirectory() as empty:
            alone = dict({name: os.environ[name] for name in ("PATH", "BLENDER", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS") if name in os.environ}, HOME=empty, TMPDIR=empty)
            self.show("Fox.glb", "-o", "fox.html", "fox.png", "--look", "stamp", *QUICK, script=away / "one.py", cwd=away, env=alone)
            self.assertEqual([one for one in os.listdir(empty) if one not in (".cache", ".nv")], [])  # where drivers keep what they made ready for the graphics card
        shutil.move(away / "fox.html", self.work)
        self.assertEqual(self.words("fox.html"), ["24 corners"])  # a game file has one at each corner of the box for each of the three faces that meet there
        self.assertEqual(self.pictures("fox.html"), ["a stamp"])
        shutil.move(away / "fox.png", self.work)
        seen = self.seen("fox.png")
        self.assertAlmostEqual(seen["green"][0], 0.5, delta=0.06)  # half of the picture was cut away
        self.assertLess(seen["green"][1], 0.5)

    def test_a_film_loops_and_goes_on_where_it_was_stopped(self):
        asked = "Hopper.glb", "-o", "hop.mp4", "--clips", "hop", "--seconds", "2", "--fps", "8", "--wide", "320", "--quality", "draft", "--keep"
        told = self.show(*asked)
        self.assertRegex(told, r"filming 16 pictures for 2 s")
        self.assertRegex(told, r"(?m)hop.mp4: 320 x 180, a loop of 2 s, .*It plays Hop$")
        self.assertEqual((self.work / "hop.mp4").read_bytes()[4:8], b"ftyp")
        frames = sorted((self.work / "hop.show").glob("films/*/*.png"))
        self.assertEqual(len(frames), 16)
        frames[5].unlink()
        frames[11].unlink()
        self.assertRegex(self.show(*asked), r"filming 2 pictures for 2 s, 14 here already")
        self.assertIn("a film shows one model", self.show("Crate.glb", "Other.glb", "-o", "two.mp4", ok=False))

    def test_a_model_is_shown_and_filmed_by_the_light_of_a_set_up(self):
        told = self.show("Crate.glb", "-o", "lit.png", "--parts", "photo", "--light", "outline", "--view", "front", "--shape", "1:1", "--quality", "draft", "--wide", "300")
        self.assertIn("lit.png: 300 x 300", told)
        self.assertEqual(self.seen("lit.png"), {})  # black on white, whatever its colours are
        told = self.show("Crate.glb", "-o", "lit.mp4", "--light", "catalogue", "--seconds", "1", "--fps", "6", "--wide", "160", "--quality", "draft")
        self.assertRegex(told, r"filming 6 pictures for 1 s")
        self.assertIn("lit.mp4: 160 x 90, a loop of 1 s", told)
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "lifted.py", self.work / "lit.mp4", self.work / "lifted.png"], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.size("lifted.png"), (160, 90))
        self.assertGreater(self.white("lifted.png"), 0.6)  # the light backdrop of a catalogue goes to every edge, and isn't a small picture in a black frame

    def test_mistakes_are_named(self):
        for args, says in (
            (["Gone.glb"], "no such file"),
            (["Crate.glb", "-o", "Crate.glb"], "ends in .png or .html"),
            (["Crate.glb", "--world", "moon"], "--world moon: there are"),
            (["Crate.glb", "--parts", "covr"], "no page and no part is called 'covr'"),
            (["Crate.glb", "--sides", "front", "bakc"], "--sides bakc: Did you mean back? There are front,"),
            (["Crate.glb", "--skins", "caly"], "no shape is called 'caly'. Did you mean clay? Coats: own, clay,"),
            (["Hopper.glb", "--clips", "Hopp"], "--clips hopp: there are "),
            (["Crate.glb", "--parts", "moves"], "nothing in it moves"),
            (["Crate.glb", "--look", "duskk"], "--look duskk: Did you mean dusk? There are auto, "),
            (["Crate.glb", "Other.glb", "Dice.glb", "--by", "Ada", "Bo"], "so 1 or 3, not 2"),
            (["Crate.glb", "--match", "gone.png"], "no such picture"),
            (["--list", "thngs"], "nothing to list is called 'thngs'"),
            ([], "name a model to show"),
        ):
            with self.subTest(" ".join(args)):
                told = self.show(*args, ok=False)
                self.assertIn(says, told)
                self.assertNotIn("Traceback", told)
                self.assertEqual(told.count("error: "), 1)

    @unittest.skipIf(os.name == "nt", "signals work another way there")
    def test_whoever_stops_it_finds_nothing_left_behind(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = dict(os.environ, TMPDIR=temporary)
            running = subprocess.Popen([sys.executable, KIT / "show.py", "Crate.glb", "-o", "stopped.png", "--quality", "best"], cwd=self.work, env=env, text=True, stdout=subprocess.PIPE)
            for line in running.stdout:
                if line.startswith("taking"):
                    break
            time.sleep(3)
            running.send_signal(signal.SIGTERM)
            running.stdout.close()
            self.assertEqual(running.wait(60), 128 + signal.SIGTERM)
            time.sleep(1)
            self.assertEqual(os.listdir(temporary), [])
            self.assertFalse((self.work / "stopped.png").exists())
            left = subprocess.run(["pgrep", "-f", temporary], text=True, capture_output=True).stdout.split()
            self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
