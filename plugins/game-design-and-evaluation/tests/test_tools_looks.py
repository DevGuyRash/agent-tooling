"""Has every look that draws a model draw some whose heights, pieces, insides and joints are known, and lays out whole pages in it, for one model and for two."""

import copy
import html
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zlib

HERE = Path(__file__).resolve().parent / "looks"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
sys.path[:0] = [str(KIT), str(HERE), str(HERE.with_name("show"))]

import asking  # noqa: E402
from figures import every  # noqa: E402
from checks import laid  # noqa: E402
import laying  # noqa: E402
import looks  # noqa: E402
import made  # noqa: E402
from looks import colour  # noqa: E402
from looks.atlas import waters  # noqa: E402
from looks.atlas.sheet import called  # noqa: E402
from looks.comic.panels import apart_from, shout, stacked, whole  # noqa: E402
from looks.drawing import lines  # noqa: E402
from looks.drawing.boxes import Pairs, arranged, became, dealt, few  # noqa: E402
from looks.drawing.fitting import fills  # noqa: E402
from looks.kit.boxed import plastic  # noqa: E402
from looks.radiograph.films import Large  # noqa: E402
from paper import Page  # noqa: E402
from paper import type as letters  # noqa: E402

DRAWN = "atlas", "comic", "kit", "radiograph"
BROWSER = os.environ.get("BROWSER") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"))), None)
# Moves a pointer over the top step of the stairs, over the wall behind it and over the sea, and writes down what the map says of each. Then it moves a lens to the right.
HAND = """<script>addEventListener("load", () => setTimeout(() => {
  const said = [], land = document.querySelector('.s0 use[data-live*="height"]'), lens = document.querySelector(".s0 .lens");
  if (land) {
    const [x, y, wide, tall] = land.getAttribute("transform").match(/-?[\\d.]+/g).map(Number), room = JSON.parse(land.dataset.live).room;
    for (const [a, b] of [[0.5, 0.75], [0.875, 0.25], [1.05, 0.5]]) {
      const p = new DOMPoint(x + room + (wide - 2 * room) * a, y + room + (tall - 2 * room) * b).matrixTransform(land.ownerSVGElement.getScreenCTM());
      land.dispatchEvent(new PointerEvent("pointermove", { clientX: p.x, clientY: p.y, bubbles: true }));
      said.push(document.querySelector(".height").textContent);
    }
  }
  if (lens) {
    const at = () => Number(lens.parentNode.querySelector("circle").getAttribute("cx")), before = at();
    lens.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
    said.push(at() > before ? "moved" : "stays", document.querySelector(lens.parentNode.querySelector("use").getAttribute("href")) ? "there" : "missing");
  }
  document.body.append(Object.assign(document.createElement("output"), { textContent: said.join("|") }));
}, 50))</script>"""


class Shapes(unittest.TestCase):
    def test_what_lies_outside_a_panel_is_cut_off(self):
        panel = [(0, 0), (10, 0), (10, 10), (0, 10)]
        self.assertEqual(sorted(lines.inside([(-5, 2), (5, 2), (5, 4), (-5, 4)], panel)), [(0, 2), (0, 4), (5, 2), (5, 4)])
        self.assertEqual(lines.inside([(20, 0), (30, 0), (30, 5)], panel), [])
        self.assertAlmostEqual(lines.area(lines.inside([(-10, -10), (30, -10), (30, 30), (-10, 30)], panel)), 100)

    def test_letters_as_shapes_are_as_wide_as_letters_as_words(self):
        for face in "black", "hand", "cast", "map", "lead", "typed":
            shapes, wide = lines.outlines("Äpfel 42", face, 100)
            self.assertAlmostEqual(wide, letters.width("Äpfel 42", face, 100))
            self.assertEqual(len(shapes), 7)
            every_ = [point for rings in shapes for ring in rings for point in ring]
            self.assertLess(max(x for x, _ in every_), wide + 12)
            self.assertLess(min(y for _, y in every_), -letters.face(face).capital * 95)

    def test_joints_and_parts_get_names_that_a_person_would_give_them(self):
        for name, says in {"Front.L.001": "Front left", "CarSeat": "Car seat", "DEF-spine.003": "Spine", "Wheels 40.001": "Wheels", "Eye-1": "Eye", "Lid | opens": "Lid", "mixamorig:LeftArm": "Left arm"}.items():
            self.assertEqual(called(name), says)

    def test_every_other_fact_is_there_in_full(self):
        """However narrow the page and however long a value."""
        facts = [("What its pictures tell", "colour 100%, relief 100%, roughness 100%, metal 100%"), ("Bones", "none"), ("Lighter copies from", "42.7 cm, then 1.49 m")] * 4
        for look in DRAWN:
            for wide in 280, 700, 1400:
                page, pairs = Page(1600, looks.named(look)), Pairs(facts, 380)
                pairs.put(page, 0, 0, wide)
                said = " ".join(mark.text for mark in page.marks if mark.kind == "words").split()
                self.assertEqual(sorted(said), sorted(" ".join(title + " " + value for title, value in facts).split()), (look, wide))
                self.assertLessEqual(max(mark.y for mark in page.marks if mark.kind == "words"), pairs.tall(page, wide))
                page = Page(1600, looks.named(look))
                Pairs([("Colours", "#cc873b 64%, #6b4709 36%")], 380).put(page, 0, 0, wide)
                first, second = [mark.form[3] for mark in page.marks if mark.kind == "shape" and mark.form[0] == "panel"]
                self.assertAlmostEqual(first / second, 64 / 36, delta=0.1)

    def test_a_place_in_the_sea_is_free_or_there_is_none(self):
        coast = [(x, y) for x in range(200, 800, 20) for y in range(100, 500, 20)]
        x, y = waters.free((0, 0, 1000, 600), [(0, 0, 200, 600)], coast, 80)
        self.assertGreater(x, 860)
        self.assertGreater(min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in coast), 79)
        self.assertIsNone(waters.free((0, 0, 1000, 600), [(0, 0, 200, 600)], coast, 130))

    def test_a_box_beside_a_rope_is_apart_from_it_whichever_way_the_rope_runs(self):
        rope = [(0, 0), (100, 0), (100, 100), (0, 100)]
        for ring in rope, rope[::-1]:
            self.assertAlmostEqual(apart_from(ring, (130, 20, 150, 40)), 30)
            self.assertLess(apart_from(ring, (90, 20, 150, 40)), 0)
            self.assertLess(apart_from(ring, (40, 40, 50, 50)), 0)

    def test_kits_beside_each_other_come_in_different_plastics_that_their_models_stand_out_from(self):
        class Orange:
            told, flat = dict(colours=[("#e8a544", 0.6), ("#db5634", 0.4)]), False

            def __init__(self, name):
                self.name, self.file = name, f"{name}.glb"

        page = SimpleNamespace(models=[Orange(name) for name in "ABCDE"])
        cast = [plastic(page, model) for model in page.models]
        self.assertEqual(len(set(cast)), 5)
        self.assertEqual([plastic(page, model) for model in reversed(page.models)], cast[::-1])
        self.assertEqual([plastic(page, copy.copy(model)) for model in page.models], cast)  # which is what a page of stages hands over
        self.assertGreater(colour.apart(cast[0], "#e8a544"), 0.15)
        grey = Orange("Engine")
        grey.told = dict(colours=[("#7b7b7b", 0.5), ("#0f1114", 0.5)])
        hue = colour.lch(plastic(SimpleNamespace(models=[grey]), grey))[2]
        self.assertTrue(hue < 95 or hue > 345, hue)

    def test_their_letters_can_be_read_and_are_there(self):
        for name in DRAWN:
            wears = looks.named(name)
            for part, least in ("ink", 4.5), ("soft", 4.5), ("type", 3.0):
                self.assertGreaterEqual(colour.contrast(wears.colours[part], wears.colours["ground"]), least, (name, part))
            for style in wears.styles.values():
                self.assertTrue((letters.FACES / f"{style.face}.ttf").is_file(), (name, style.face))
                self.assertLess((letters.FACES / f"{style.face}.ttf").stat().st_size, 100_000)
            parts = looks.known()[name]["parts"]
            self.assertEqual([part for part in parts if part not in every(name)], [])
            self.assertEqual(parts[0], "cover")
            self.assertLess({"match", "scene"}, set(parts))  # so that a drawing and a background that somebody gives come right after what opens the page
            self.assertEqual([part for part in looks.known()[name].get("covers", {}).values() if every(name)[part].look != name], [])  # only what it draws itself can stand for another

    def test_rows_are_as_even_as_they_can_be(self):
        """So that none ends in a hole. The first ones are the longer ones, and everything stays in its order."""
        for many, rows in (1, [1]), (4, [4]), (5, [3, 2]), (6, [3, 3]), (7, [4, 3]), (9, [3, 3, 3]), (0, []):
            some = dealt(list(range(many)), 4)
            self.assertEqual(([len(row) for row in some], [one for row in some for one in row]), (rows, list(range(many))))

    def test_a_long_name_is_heard_on_several_lines(self):
        for name, broken in ("Fox", ["Fox"]), ("The fox who sold a lighthouse to the sea", None), ("", [""]):
            some, size = stacked(name, 300, 60)
            self.assertEqual(" ".join(some), name)
            self.assertLessEqual(max(map(whole, some)) * size, 300.001)
            self.assertEqual(some, broken or some)
            self.assertGreaterEqual(size, 60 if broken else 1.8 * 300 / whole(name))  # nearly twice as large as it could be on one

    def test_loud_letters_that_no_face_has_are_still_there(self):
        page = Page(1600, looks.named("comic"))
        shout(page, "\u9f8d\u306e\u5263 & Fox", 800, 200, 120, "#ffffff", 900)
        said, = [mark for mark in page.marks if mark.kind == "words"]
        self.assertEqual(said.text, "\u9f8d\u306e\u5263 & FOX")
        self.assertLessEqual(said.wide, 901)
        page.legible()
        self.assertEqual(said.colour, "#ffffff")

    def test_whatever_lies_flat_or_stands_on_edge_has_a_size_from_everywhere(self):
        """A rug, a blade, a single triangle and a point, from every side."""
        rug = [(x, y, 0) for x in (-1, 1) for y in (-0.7, 0.7)]
        blade = [(x, 0, z) for x in (-0.06, 0.06) for z in (0, 1.1)]
        for points in rug, blade, [(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 0, 0)]:
            for around in 0, 45, 90, 200:
                for up in 0, 10, 90:
                    box = fills(points, around, up)
                    self.assertGreater(min(box.wide, box.tall), 0)
                    self.assertLess(max(box.shape, 1 / box.shape), 34)
                    unit = box.fit(300, 200)
                    self.assertLessEqual(box.wide * unit, 300.001)
                    self.assertLessEqual(box.tall * unit, 200.001)
        self.assertEqual(fills(rug, 0, 0).foot, 0)  # it still lies on its floor

    def test_a_folder_of_models_does_not_get_a_row_for_each_unless_somebody_asks(self):
        page, asked, models = SimpleNamespace(parts=["page"]), SimpleNamespace(parts=["cover", "around"]), [SimpleNamespace(flat=False, name=f"Model {i}") for i in range(40)]
        self.assertEqual(few("around")(page, models[:4]), "")
        self.assertIn("--parts around", few("around")(page, models))
        self.assertEqual(few("around")(asked, models), "")
        self.assertEqual(few("moves", lambda *_: "nothing in it moves")(page, models[:1]), "nothing in it moves")
        pairs = [SimpleNamespace(flat=False, name=f"Thing {i // 2} / {('Before', 'After')[i % 2]}") for i in range(20)]
        self.assertEqual(few("numbers", most=6, things=12)(page, pairs), "")
        self.assertIn("--parts numbers", few("numbers", most=6, things=9)(page, pairs))

    def test_versions_of_one_thing_stay_together_and_face_each_other(self):
        class Model:
            flat, told = False, {}

            def __init__(self, name):
                self.name = name

        page = SimpleNamespace(rows=lambda many: [many])
        pairs = [Model(f"{thing} / {version}") for thing in ("Lantern", "Chest", "Arch") for version in ("Before", "After")]
        rows = [[(thing, [name for _, name in some]) for thing, some in row] for row in arranged(page, pairs[::2] + pairs[1::2])]
        self.assertEqual(rows, [[("Lantern", ["Before", "After"]), ("Chest", ["Before", "After"])], [("Arch", ["Before", "After"])]])
        self.assertEqual([len(row) for row in arranged(page, pairs, narrow=True)], [1, 1, 1])
        self.assertEqual([[(thing, len(some)) for thing, some in row] for row in arranged(page, [Model("Lantern"), Model("Chest")])], [[("", 2)]])

    def test_what_became_of_a_thing_is_said_as_anybody_would(self):
        def model(name, triangles, memory):
            number = lambda name, said, value: dict(name=name, title=name, said=said, value=value, state="known", load=None, word="", wrong=False, note="", unit="", means="", stage="")
            return SimpleNamespace(flat=False, name=name, imperial=False, numbers=[number("triangles", f"{triangles:,}", triangles), number("memory", *memory)])

        chest = became([model("Chest / Before", 20000, ("none", 0)), model("Chest / After", 15000, ("2 MB", 2e6)), model("Lamp / Before", 5000, ("1 MB", 1e6)), model("Lamp / After", 5000, ("1 MB", 1e6))])
        self.assertEqual([(one.sentence, one.lighter) for one in chest["Chest"]], [("25% fewer triangles", True), ("2 MB texture memory, none before", False)])
        self.assertEqual([(one.sentence, one.lighter) for one in chest["Lamp"]], [("the same triangles", None), ("the same texture memory", None)])


class Pages(unittest.TestCase):
    """Whole pages about models that nobody made, laid out without Blender: that they come out at all, with what was asked for, who made it and the numbers on them."""

    def laid(self, look, models, **options):
        for wide in 1600, 760:
            ask = asking.Page(models, look=look, wide=wide, words=made.WORDS, **options)
            ask.settle()
            for part, some in laying.parts(ask):
                if part.first:
                    part.first(ask, some, made.Works(models), {})
            page = laying.lay(ask)
            yield wide, page, " ".join(mark.text for mark in page.marks if mark.kind == "words")

    def some(self, many, name="{}"):
        return [made.model(name.format(f"{thing} {i + 1}"), size) for i, (thing, size) in zip(range(many), itertools.cycle(made.SHAPES.items()))]

    def test_every_page_says_what_was_asked_for_who_made_it_and_the_numbers(self):
        for look in DRAWN:
            for many in 1, 2, 7:
                for wide, page, words in self.laid(look, self.some(many)):
                    with self.subTest(look=look, many=many, wide=wide):
                        for said in made.WORDS.split()[-1], made.MAKER, "5,000":
                            self.assertIn(said, words)

    def test_a_page_about_one_model_tells_each_thing_once_and_what_somebody_names_in_any_case(self):
        for look, gone in ("atlas", {"size", "layers"}), ("comic", {"size"}), ("kit", {"ring", "around", "layers", "paints"}), ("radiograph", {"size", "layers"}):
            for parts, there in ([], set()), (sorted(gone), gone):
                ask = asking.Page([made.model("Horse", made.SHAPES["Horse"])], look=look, parts=parts)
                ask.settle()
                self.assertEqual({part.name for part, _ in laying.parts(ask)} & gone, there, look)
            pairs = [made.model(f"{thing} / {way}", made.SHAPES[thing]) for thing in made.SHAPES for way in ("Before", "After")]
            for parts, told in ([], 1), (["page", "moved"], 2):
                ask = asking.Page(pairs, look=look, parts=parts)
                ask.settle()
                names = {part.name for part, _ in laying.parts(ask)}
                self.assertEqual(("moved" in names) + bool(names & {"pairs", "crowd"} - ({"crowd"} if look != "comic" else set())), told, (look, names))
        ask = asking.Page([made.model("Mug", made.SHAPES["Mug"], pieces=1)], look="kit")  # nothing to put together, so nothing on the table shows its sides
        ask.settle()
        self.assertLess({"ring", "layers", "paints"}, {part.name for part, _ in laying.parts(ask)})

    def test_somebody_who_names_sides_gets_those(self):
        for look in "atlas", "comic", "radiograph":
            for _, _, words in self.laid(look, self.some(1), sides=["back", "left"]):
                self.assertRegex(words.lower(), r"back\b.*\bleft", look)

    def test_a_stage_shows_the_front_of_a_map_too(self):
        """Since there's no large one over the small ones there."""
        ask = asking.Page(self.some(1), look="atlas", stages=["modelling"])
        ask.settle()
        part = every("atlas")["around"]
        part.first(ask, ask.models, made.Works(ask.models), {})
        for ask.stage, much in ("modelling", 5), ("", 4):
            page = Page(1600, looks.named("atlas"))
            part.draw(ask, ask.models).put(page, 0, 0, 1000)
            self.assertEqual(sum(mark.kind == "picture" for mark in page.marks), much)

    def test_long_names_stay_on_the_page_and_off_each_other(self):
        for look in DRAWN:
            for wide, page, _ in self.laid(look, self.some(8, "Animal crossing new leaf {}"), parts=["cover"]):
                lines = [mark for mark in page.marks if mark.kind == "words" and mark.text.strip()]
                box = lambda mark: (mark.x, mark.y - 0.7 * mark.size, mark.x + mark.wide, mark.y + 0.18 * mark.size)
                with self.subTest(look=look, wide=wide):
                    self.assertEqual([mark.text for mark in lines if mark.x < -1 or mark.x + mark.wide > wide + 1], [])
                    over = lambda a, b: min(a[2], b[2]) - max(a[0], b[0]) > 2 and min(a[3], b[3]) - max(a[1], b[1]) > 4
                    self.assertEqual([(one.text, other.text) for one, other in itertools.combinations(lines, 2) if over(box(one), box(other))], [])

    def test_names_on_a_map_stay_off_its_scale_and_its_frame(self):
        """Somebody who holds his arms out reaches as far as the scale."""
        one = made.model("Somebody", (1.7, 0.4, 1.7))
        one.places = [dict(name="Hips", at=(0, 0.9), on=None)]
        one.places += [dict(name=f"{side} {part}", at=(way * far, 1.27), on=0) for side, way in (("Left", 1), ("Right", -1)) for part, far in (("hand", 0.8), ("forearm", 0.5))]
        for wide, page, words in self.laid("atlas", [one], parts=["cover"]):
            with self.subTest(wide=wide):
                self.assertIn("Right hand", words)
                self.assertRegex(words, r"\b1\.80 m up\b")
                self.assertEqual(laid.faults(page), ([], []))
                self.assertEqual([line[4] for line in laid.lines(page) if line[0] < 62 or line[2] > wide - 62], [])  # which is where the paper ends and the frame round the sea

    def test_what_stands_under_the_numbers_of_two_keeps_to_its_column(self):
        """In whatever letters a look writes it."""
        pair = [made.model(f"Engine / {way}", size) for way, size in (("Before", (4.67, 3.74, 4.32)), ("After", (0.745, 0.951, 0.875)))]
        for model, size, wide, memory in zip(pair, ("4.32 m", "87.5 cm"), ("4.67 m wide, 3.74 m deep", "74.5 cm wide, 95.1 cm deep"), (("none", 0, "Plain colours only"), ("16.8 MB", 16.8, "12 pictures, the largest 4,096 px"))):
            model.numbers[0].update(said=size, note=wide)
            model.numbers.append(dict(made.number("memory", "Texture memory", *memory[:2]), note=memory[2]))
        for look in "kit", "radiograph", "night", "dusk":  # the others draw their numbers in a way of their own
            for wide, page, words in self.laid(look, pair, parts=["numbers"]):
                with self.subTest(look=look, wide=wide):
                    self.assertIn("Plain colours", words)
                    self.assertEqual(laid.faults(page), ([], []))

    def test_what_lies_flat_is_told_by_how_long_it_is(self):
        """As nobody learns anything about a rug from how tall it is, and a map of one has no contours."""
        for look in DRAWN:
            for wide, _, words in self.laid(look, [made.model("Rug", (2, 1.4, 0), pieces=1)], parts=["cover"]):
                with self.subTest(look=look, wide=wide):
                    self.assertNotRegex(words.lower(), r"\b0 c?m\b.*tall|line for every")
                    if look != "radiograph" and (look, wide) != ("comic", 760):  # on the films it's written by hand, and a comic on a phone has no room for it
                        self.assertRegex(words.lower(), r"2(\.00)? m long")

    def test_what_became_of_things_is_told_in_whole_sentences(self):
        """Under a seesaw and beside a staircase of metal there isn't room for everything."""
        models = [made.model(f"{thing} / {way} the new brush", made.SHAPES[thing]) for thing in ("Mug", "Horse", "Tower", "Sword") for way in ("Without", "With")]
        for i, model in enumerate(models):
            model.numbers += [made.number("memory", "Texture memory", f"{i + 1} MB", (i + 1) * 1e6), made.number("file", "File size", f"{i + 2} MB", (i + 2) * 1e6)]
            for number in model.numbers:
                if number["name"] == "triangles":
                    number["value"] = number["amount"] = 5000 + 1700 * i
        for look, part in ("comic", "cover"), ("radiograph", "pairs"):
            for wide, page, _ in self.laid(look, models, parts=[part]):
                told = [mark.text for mark in page.marks if mark.kind == "words" and re.search(r"times as|% (more|fewer|less)", mark.text)]
                self.assertGreater(len(told), 3, look)
                self.assertEqual([line for line in told if line.endswith("…")], [], (look, wide))

    def test_the_words_under_a_photograph_stay_on_its_paper(self):
        """However narrow what's on it is."""
        for name in made.SHAPES:
            for wide, page, _ in self.laid("radiograph", [made.model(name, made.SHAPES[name])], parts=["outside"]):
                said, = [mark for mark in page.marks if mark.kind == "words" and mark.text.startswith("As it looks")]
                paper = min((mark for mark in page.marks if mark.kind == "ground" and mark.x <= said.x and mark.y < said.y < mark.y + mark.tall), key=lambda mark: mark.wide)
                self.assertLess(said.x + said.wide, paper.x + paper.wide, (name, wide))

    def test_nobody_hides_a_model_on_the_films(self):
        """Somebody stands before those that are tall enough for them, and beside what's on them."""
        for tall, there in (0.5, False), (1.1, False), (2.4, True), (9, True):
            ask = asking.Page([made.model("Thing", (tall, tall, tall))], look="radiograph", parts=["cover"])
            ask.settle()
            wall, page = Large(ask, ask.models[0]), Page(1600, looks.named("radiograph"))
            wall.put(page, 0, 0, 1400)
            some = [ring for mark in page.marks if mark.kind == "shape" and mark.colour == "#1d2f3a" for ring in mark.rings]
            self.assertEqual(bool(some), there, tall)
            for x, y in (point for ring in some for point in ring):
                self.assertTrue(0 < x < 1400 and 0 < y < wall.tall(page, 1400), (tall, x, y))

    def test_what_has_no_height_and_what_has_no_width_get_a_page(self):
        for look in DRAWN:
            for size in (2, 1.4, 0), (0, 0.03, 1.1), (0.4, 0, 0):
                with self.subTest(look=look, size=size):
                    for _, page, _ in self.laid(look, [made.model("Flat", size, pieces=1)]):
                        self.assertGreater(page.tall, 400)

    def test_the_parts_that_stand_on_pages_of_stages_take_copies_of_models_and_keep_to_their_column(self):
        for look in ("mint", *DRAWN):
            for part in "steps", "paints", "slices":
                models = self.some(2)
                ask = asking.Page(models, look=look, words=made.WORDS, stages=["blocking"])
                ask.stage, page = "blocking", Page(1600, looks.named(look))
                box = every(look)[part].draw(ask, [copy.copy(model) for model in models])
                box.put(page, 600, 0, 900)  # what the stage says stands to the left of it
                self.assertGreater(sum(mark.kind == "picture" for mark in page.marks), 1, (look, part))
                self.assertEqual([mark for mark in page.marks if mark.kind in ("ground", "picture") and mark.x < 540], [], (look, part))


class Drawings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    @classmethod
    def said(cls):
        """What probe.py found, which draws everything once for all of these tests."""
        if not hasattr(cls, "found"):
            done = subprocess.run([sys.executable, KIT / "run.py", HERE / "probe.py", cls.work], text=True, capture_output=True, timeout=1200)
            if done.returncode:
                raise AssertionError(done.stdout + done.stderr)
            told = [json.loads(line[6:]) for line in done.stdout.splitlines() if line.startswith("PROBE ")]
            cls.found = {one.pop("name"): one for one in told}
        return cls.found

    def test_a_map_counts_heights_toward_whoever_looks(self):
        land = self.said()["survey"]
        self.assertAlmostEqual(land["top"], 1.0, places=3)
        self.assertAlmostEqual(land["shares"][0], 0.6, delta=0.01)  # the wall is the lowest that can be seen
        self.assertAlmostEqual(land["shares"][1], 1.0, delta=0.01)

    def test_a_map_is_coloured_by_height_and_ends_at_its_shore(self):
        from looks.atlas import BANDS

        island = self.said()["island"]
        near = lambda seen, band: sum(abs(a - b) for a, b in zip(seen, colour.rgb(band)))
        self.assertLess(near(island["stair"], BANDS[-1]), near(island["stair"], BANDS[4]))
        self.assertLess(near(island["wall"], BANDS[5]), near(island["wall"], BANDS[-1]))
        self.assertGreater(island["land"], 0.99)
        self.assertLess(island["sea"], 0.5)

    def test_without_the_colours_of_height_an_island_wears_its_own_and_the_sea_breaks_on_it(self):
        red, green, blue = self.said()["painted"]["stair"]
        self.assertGreater(blue, 1.5 * max(red, green))
        self.assertGreater(self.said()["painted"]["surf"], 0.15)
        self.assertLess(max(self.said()["shining"]["dark"]), 0.4)
        red, green, blue = self.said()["shining"]["lit"]  # and what gives off light by itself does so on a map as well
        self.assertGreater(red, 0.75)
        self.assertGreater(red, blue + 0.3)

    def test_joints_lie_on_a_map_where_they_are(self):
        places = {place["name"]: place for place in self.said()["places"]["places"]}
        self.assertEqual(set(places), {"Hip", "Knee", "Foot.R", "Head"})
        for name, across, up in ("Hip", 0.6, 0.3), ("Knee", 0.6, 1.7), ("Foot.R", -0.6, 1.7), ("Head", -0.8, 1.4):
            self.assertAlmostEqual(places[name]["at"][0], across, delta=0.01)
            self.assertAlmostEqual(places[name]["at"][1], up, delta=0.01)

    def test_a_kit_has_the_real_pieces_from_the_largest_on(self):
        self.assertEqual(self.said()["pieces"], dict(many=5, shown=5, steps=[1, 2, 3]))
        kit = self.said()["kit"]
        self.assertGreater(kit["red"], 0.02)  # the finished model stands there in its own colour
        self.assertGreater(kit["below"], 0.55)  # and in front of the foot of the frame
        self.assertEqual(self.said()["step"], dict(things=3, added=2))

    def test_pieces_that_are_the_same_hang_on_the_frame_once(self):
        """However they lie."""
        self.assertEqual(self.said()["kinds"]["table"], [[0, 1], [1, 4]])
        self.assertEqual({name: self.said()["kinds"]["counted"][name] for name in ("many", "shown")}, dict(many=5, shown=5))

    def test_what_is_thicker_comes_out_brighter_on_a_film(self):
        film = self.said()["film"]
        self.assertLess(film["nothing"], 0.06)
        self.assertGreater(film["once"], film["empty"] + 0.03)  # a box without a lid holds nothing in, so only its walls count
        self.assertGreater(film["twice"], film["once"] + 0.02)

    def test_what_was_there_before_lies_weaker_on_the_same_film(self):
        """Where the wall tips over to the left, its upper left corner was before, and it isn't any more."""
        film = self.said()["exposed"]
        self.assertGreater(film["before"], film["nothing"] + 0.03)
        self.assertGreater(film["both"], film["before"] + 0.03)

    def test_a_model_is_cut_where_there_is_most_of_it(self):
        """Half of all the outlines of five blocks lie lower than 37 cm, though the largest is a metre tall."""
        heights = self.said()["levels"]["heights"]
        self.assertEqual(heights, sorted(heights))
        self.assertAlmostEqual(heights[3], 0.317, delta=0.02)
        self.assertAlmostEqual(heights[4], 0.422, delta=0.02)

    def test_a_movement_is_told_by_the_moment_when_it_has_gone_farthest(self):
        walk = self.said()["acting"]["Walk"]
        self.assertAlmostEqual(walk["at"], 0.5, delta=0.05)
        (left, *_), (right, *_) = walk["box"]
        self.assertLess(left, -0.65)  # what moves most is the end that's farthest from the hip
        self.assertLess(right, 0.0)

    def test_a_fuller_jar_shows_more_of_its_paint(self):
        self.assertGreater(self.said()["pots"]["full"], 1.8 * self.said()["pots"]["low"])
        self.assertGreater(self.said()["pots"]["low"], 0.005)

    def test_bones_run_from_joint_to_joint_and_no_farther(self):
        bones = self.said()["bones"]
        for place in "shin", "across":
            self.assertGreater(bones[place], bones["beside"] + 0.08)
        self.assertLess(bones["beyond"], bones["beside"] + 0.05)

    def test_a_cut_shows_what_is_solid_and_what_lies_in_it(self):
        cut = self.said()["cut"]
        self.assertGreater(cut["solid"], cut["outside"] + 0.15)
        self.assertGreater(cut["both"], cut["solid"] + 0.03)
        self.assertLess(cut["lidless"], cut["outside"] + 0.06)

    def test_ink_keeps_the_colours_and_draws_the_outline(self):
        inked = self.said()["inked"]
        self.assertGreater(inked["blue"], 0.4)
        self.assertGreater(inked["black"], 0.01)
        self.assertEqual(inked["around"], 0)
        self.assertGreater(self.said()["wired"]["threads"], 10 * self.said()["inked"]["threads"])

    def test_an_earlier_moment_is_one_flat_colour_as_large_as_the_model(self):
        shadow = self.said()["shadow"]
        for found, there in zip(shadow["colour"], (0.8, 0, 0)):
            self.assertAlmostEqual(found, there, delta=0.01)
        self.assertAlmostEqual(shadow["filled"], 2.0 / (2.4 * 1.3), delta=0.01)

    def test_a_dark_edge_catches_the_colour_behind_it(self):
        self.assertGreater(self.said()["rim"]["edge"], 0.001)

    def test_the_length_of_an_edge_is_that_of_most(self):
        """A cube has twelve that are a metre long, and six across its sides."""
        self.assertAlmostEqual(self.said()["weave"]["long"], 1.0, places=3)

    def test_what_gives_off_light_is_printed_bright(self):
        glow = self.said()["glow"]
        self.assertLess(max(glow["dark"]), 0.35)
        red, green, blue = glow["lit"]
        self.assertGreater(red, 0.8)
        self.assertGreater(red, green + 0.2)
        self.assertGreater(green, blue)

    def test_a_close_up_shows_the_head_or_else_what_stands_out_in_front(self):
        (left, _, low), (right, _, high) = self.said()["face"]["held"]
        for found, there in (left, -1), (right, -0.5), (low, 1.5), (high, 2):
            self.assertAlmostEqual(found, there, delta=0.02)
        (left, front, low), (right, back, high) = self.said()["face"]["front"]
        self.assertLess(front, -0.2)
        self.assertGreater(high, 0.6)

    # --- whole pages ---------------------------------------------------------------------------------------------------------------------

    def page(self, name, look, *models):
        done = subprocess.run([sys.executable, KIT / "show.py", *models, "-o", f"{name}.html", f"{name}.png", "--look", look, "--quality", "draft", "--wide", "600", "--words", "a thing for my game"],
                              text=True, capture_output=True, cwd=self.work, timeout=1500)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual((self.work / f"{name}.png").read_bytes()[:4], b"\x89PNG")
        whole = (self.work / f"{name}.html").read_text(encoding="utf-8")
        wide = whole.split('<svg class="page p1"')[0]
        words = [html.unescape(line) for line in re.findall(r"<text[^>]*>([^<]*)</text>", wide)]
        return words, [html.unescape(told) for told in re.findall(r'<use [^>]*aria-label="([^"]*)"', wide)]

    def test_a_page_in_every_look(self):
        for look, model, words, pictures in (
            ("atlas", "Leg", ["LEG", "Knee", "Head", "its floor", "How near each part comes", "The far coast", "Comparative heights"], ["Leg as an island on a map"]),
            ("comic", "Leg", ["Up close!", "1 second, and round it goes.", "2.00 m", "Triangles!"], ["Leg, inked and printed as in a comic, in the middle of Walk"]),
            ("kit", "Table", ["Put together", "The paints", "Decals", "All 5 of its pieces, at one scale"], ["Table as a plastic kit"]),
            ("radiograph", "Leg", ["From the side", "As it looks from outside", "What it asks of a machine"], ["Leg, a radiograph of Walk, exposed four times", "Leg, cut across at 8 heights"]),
        ):
            with self.subTest(look=look):
                said, shown = self.page(look, look, f"{model}.glb")
                self.assertEqual([word for word in words if word not in said], [])
                self.assertEqual([picture for picture in pictures if not any(one.startswith(picture) for one in shown)], [])

    def test_what_has_no_thickness_is_drawn_in_every_look(self):
        """A rug that lies on its floor, and a single triangle that stands on it."""
        for look in DRAWN:
            for name in "Rug", "Shard":
                with self.subTest(look=look, name=name):
                    _, shown = self.page(f"{name}-{look}", look, f"{name}.glb", "--parts", "cover")
                    self.assertTrue(any(one.startswith(name) for one in shown), shown)

    def test_the_parts_of_no_look_in_particular_stand_on_a_page_of_any(self):
        words, pictures = self.page("mixed", "mint", "Blocks.glb", "--parts", "steps", "paints", "slices")
        for word in "Put together", "Pieces 4 to 5", "The paints", "Cut across, from its feet up. What’s filled is solid.":
            self.assertIn(word, words)
        self.assertEqual(sum(told.startswith("Blocks with its first") for told in pictures), 4)

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_a_browser_tells_heights_and_moves_a_lens(self):
        for look in "atlas", "radiograph":
            with self.subTest(look=look):
                done = subprocess.run([sys.executable, KIT / "show.py", "Stairs.glb", "-o", f"live-{look}.html", "--look", look, "--parts", "cover", "--quality", "draft"], text=True, capture_output=True,
                                      cwd=self.work, timeout=900)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                with open(self.work / f"live-{look}.html", "a", encoding="utf-8") as page:
                    page.write(HAND)
                with tempfile.TemporaryDirectory() as mine:
                    seen = subprocess.run([BROWSER, "--headless", "--no-sandbox", "--disable-gpu", f"--user-data-dir={mine}", "--window-size=1400,900", "--virtual-time-budget=4000", "--dump-dom",
                                           (self.work / f"live-{look}.html").as_uri()], text=True, capture_output=True, timeout=300)
                answers = re.findall(r"<output>([^<]*)</output>", seen.stdout)
                self.assertEqual(len(answers), 1, seen.stderr[-1500:])
                if look == "radiograph":
                    self.assertEqual(answers[0], "moved|there")
                    continue
                stair, wall, sea = answers[0].split("|")
                for said, up, far in (stair, 25, "1.00 m"), (wall, 75, "60.0 cm"):
                    found = re.fullmatch(r"([\d.]+) cm up, ([\d.]+ c?m) from its far side", said)
                    self.assertTrue(found, said)
                    self.assertAlmostEqual(float(found[1]), up, delta=1)
                    self.assertEqual(found[2], far)
                self.assertEqual(sea, "")

    def test_two_models_and_a_drawing_stand_side_by_side_in_every_look(self):
        piece = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        rows = b"".join(b"\0" + bytes((200, 30, 30)) * 60 for _ in range(40))
        (self.work / "drawn.png").write_bytes(b"\x89PNG\r\n\x1a\n" + piece(b"IHDR", struct.pack(">IIBBBBB", 60, 40, 8, 2, 0, 0, 0)) + piece(b"IDAT", zlib.compress(rows)) + piece(b"IEND", b""))
        for look in DRAWN:
            with self.subTest(look=look):
                _, shown = self.page(f"two-{look}", look, "First=Stairs.glb", "Second=Blocks.glb", "Drawn=drawn.png")
                for name in "First", "Second":
                    self.assertGreater(sum(told.startswith(name) for told in shown), 1)  # on the cover, and in the parts that follow
                self.assertEqual(shown.count("Drawn"), 1)


if __name__ == "__main__":
    unittest.main()
