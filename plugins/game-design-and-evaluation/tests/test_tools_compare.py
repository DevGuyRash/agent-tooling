"""Any number of models on one page: that it can be read however many there are, and that what it says about them is so."""

import base64
import html
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
sys.path[:0] = str(KIT), str(HERE / "compare"), str(HERE / "show")

import asking  # noqa: E402
import browsing  # noqa: E402
import compare  # noqa: E402
from compare import cards  # noqa: E402
import facts  # noqa: E402
from figures import every, near, numbers  # noqa: E402
from checks import invented  # noqa: E402
from checks import laid, pages  # noqa: E402
import explaining  # noqa: E402
import laying  # noqa: E402
import looks  # noqa: E402
import show  # noqa: E402
from photo import landed, Shot  # noqa: E402
from photo.work import Trouble  # noqa: E402

WIDE, PHONE = 1600, 760
BROWSER = os.environ.get("BROWSER") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"))), None)
DOT = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")  # a picture of one dot
ANY = "crowd", "index", "size", "budget", "spread", "numbers"  # parts that say something about any number of models


class AnyNumber(unittest.TestCase):
    def test_nothing_runs_into_anything_else_or_off_the_page(self):
        for many in 2, 3, 5, 6, 7, 11, 24, 40, 41, 90, 220:
            models = [invented.model(i) for i in range(many)]
            for wide, name in itertools.product((WIDE, PHONE), ANY):
                ask = invented.page(models, [name], wide)
                if (why := every()[name].needs) and why(ask, models):
                    continue
                with self.subTest(f"{name} of {many} models on a page {wide} wide"):
                    self.fits(laying.lay(ask))

    def test_a_few_stand_on_a_screen_in_as_many_rows_as_show_them_largest(self):
        models = [invented.model(3, name=f"Lamp {i}") for i in range(5)]
        ask = invented.page(models, ["cover"])

        def rows(wide, window):
            ask.wide, ask.window = wide, window
            floors = [round(mark.y + mark.tall) for mark in laying.lay(ask).marks if mark.kind == "picture" and mark.z]
            return [floors.count(floor) for floor in dict.fromkeys(floors)]

        self.assertEqual(rows(1600, 0.0), [3, 2])  # a picture
        self.assertEqual(rows(1600, 0.5), [5])  # a window
        self.assertGreater(len(rows(PHONE, 1.7)), 1)

    def test_posters_in_one_row_are_equally_tall_and_the_next_row_goes_by_its_own(self):
        models = [invented.model(3, name=f"{thing} / {version}") for thing in ("Lantern", "Chest", "Spider", "Robot") for version in ("Before", "After")]
        for model in models[4:]:
            model.numbers = [number for number in model.numbers if number["name"] == "triangles"]
        ask = invented.page(models, ["pairs"])
        laying.lay(ask)
        posters = every()["pairs"].draw(ask, models).boxes[-1]
        rows = [[poster.tall(ask.paper, 694) for poster in row.boxes[:2]] for row in posters.rows(1408)]
        self.assertEqual([len(set(row)) for row in rows], [1, 1], rows)
        self.assertLess(rows[1][0], rows[0][0] - 100)

    def test_it_all_fits_in_wider_letters_too(self):
        """A look can have letters of its own, and some run wide."""
        wide = {name: style._replace(spread=style.spread + 0.05, size=style.size * 1.06) for name, style in looks.VOICES["serif"].items()}
        for many, name in itertools.product((5, 24, 220), ANY):
            ask = invented.page([invented.model(i) for i in range(many)], [name], PHONE, letters=wide)
            if (why := every()[name].needs) and why(ask, ask.models):
                continue
            with self.subTest(f"{name} of {many} models"):
                self.fits(laying.lay(ask))

    def test_small_words_are_large_enough_to_read_on_a_phone(self):
        """It shows a page 760 units wide on about 390 pixels, and words of 11 of those can just be read. Numbers get smaller where a column has no room for them."""
        for many in 2, 5, 9, 24, 60, 220:
            models = [invented.model(i) for i in range(many)]
            for name in ANY:
                ask = invented.page(models, [name], PHONE)
                if name == "cover" and many > 24 or (why := every()[name].needs) and why(ask, models):
                    continue
                small = {(mark.text, round(mark.size, 1)) for mark in laying.lay(ask).marks if mark.kind == "words" and mark.size * 390 / PHONE < 11}
                self.assertEqual(small, set(), f"{name} of {many} models")

    def fits(self, page):
        self.assertEqual(laid.faults(page), ([], []))
        self.assertEqual([mark.says for mark in page.marks if isinstance(getattr(mark, "source", None), Shot) and not -2 <= mark.x <= mark.x + mark.wide <= page.wide + 2], [])

    def test_several_comparisons_fit_as_well(self):
        for things, many in (2, 2), (9, 2), (7, 4), (60, 2):
            versions = ("Without any help at all", "With it", "A third one", "Once more")[:many]
            models = [invented.model(5 * i + k, name=f"{invented.NAMES[i % len(invented.NAMES)]} {i} / {version}") for i in range(things) for k, version in enumerate(versions)]
            del models[-1]  # one of them isn't there
            for wide in WIDE, PHONE:
                with self.subTest(f"{things} things in {many} versions on a page {wide} wide"):
                    page = laying.lay(invented.page(models, ["crowd", "pairs"], wide))
                    self.fits(page)
                    self.assertIn("not here", [mark.text for mark in page.marks if mark.kind == "words"])

    def test_sums_say_what_they_leave_out(self):
        """Three versions of one thing beside two of another."""
        models = [invented.model(i, name=name) for i, name in enumerate(("Lantern / A", "Lantern / B", "Lantern / C", "Chest / A", "Chest / B"))]
        for wide in WIDE, PHONE:
            page = laying.lay(invented.page(models, ["crowd", "pairs"], wide))
            self.fits(page)
            self.assertIn("Added up over the 1 of 2 that come in every version.", " ".join(mark.text for mark in page.marks if mark.kind == "words"))

    def test_everybody_is_there(self):
        for many in 9, 60, 220:
            models = [invented.model(i) for i in range(many)]
            for wide, name in itertools.product((WIDE, PHONE), ("crowd", "index", "size", "spread", "budget")):
                with self.subTest(f"{name} of {many} models on a page {wide} wide"):
                    page = laying.lay(invented.page(models, [name], wide))
                    self.assertEqual({mark.source.model for mark in page.marks if isinstance(getattr(mark, "source", None), Shot)}, {model.file for model in models})

    def test_everybody_is_seen_from_one_side(self):
        """The one that was asked for. Without that a few follow the cover, which shows the first of them from its best side, and many don't."""
        for many, given, best, seen in (3, (90, 20), None, 90), (3, None, [45.0, 9.0], 45), (50, (90, 20), [45.0, 9.0], 90), (50, None, [45.0, 9.0], -28):
            models = [invented.model(i, **(dict(side=best) if best else {})) for i in range(many)]
            for name in "crowd", "index", "size", "budget", "spread", "numbers":
                ask = invented.page(models, [name], view=given)
                if (why := every()[name].needs) and why(ask, models):
                    continue
                with self.subTest(f"{name} of {many} models, asked for {given}"):
                    self.assertLessEqual({mark.source.around for mark in laying.lay(ask).marks if isinstance(getattr(mark, "source", None), Shot)}, {seen})

    def test_what_is_larger_looks_larger_in_the_photograph(self):
        models = [invented.model(i) for i in range(60)]
        for sizes, wanted in (0.34, 1), (0.0, 0):
            page = laying.lay(invented.page(models, ["crowd"], settings={("crowd", "sizes"): sizes}))
            large = {mark.source.model: max(mark.wide, mark.tall) for mark in page.marks if isinstance(getattr(mark, "source", None), Shot)}
            true = {model.file: max(cards.framed(model, (-28, 9))[2] - cards.framed(model, (-28, 9))[0], cards.framed(model, (-28, 9))[3] - cards.framed(model, (-28, 9))[1]) for model in models}
            order = sorted(true, key=true.get)
            shown = [large[file] for file in order]
            self.assertTrue(all(b >= a - 0.5 for a, b in zip(shown, shown[1:])), sizes)
            self.assertEqual(shown[-1] > shown[0] * 1.5, bool(wanted))
            floors = {mark.source.model: mark.y + mark.tall for mark in page.marks if isinstance(getattr(mark, "source", None), Shot)}
            if wanted:  # and the largest stand farther back than the smallest
                self.assertLess(sum(floors[file] for file in order[-6:]) / 6, sum(floors[file] for file in order[:6]) / 6 - 60)

    def test_a_thousand_models_take_seconds_to_lay_out(self):
        models = [invented.model(i) for i in range(1000)]
        began = time.monotonic()
        page = laying.lay(invented.page(models, ["page"]))
        self.assertLess(time.monotonic() - began, 60)
        self.assertEqual(laid.faults(page)[1], [])

    def test_a_model_is_photographed_once_however_often_it_is_shown(self):
        models = [invented.model(i) for i in range(50)]
        page = laying.lay(invented.page(models, ["page"]))
        shots = {source for source in laying.wanted([page], 1.5) if isinstance(source, Shot)}
        self.assertEqual(len(shots), 50)
        self.assertGreater(sum(isinstance(getattr(mark, "source", None), Shot) for mark in page.marks), 200)


class Cover(unittest.TestCase):
    """What a page about a few models begins with."""

    THIN = dict(size=(0.06, 0.02, 1.0), outline=[(x, y, z) for x in (-0.03, 0.03) for y in (-0.01, 0.01) for z in (0.0, 1.0)])  # a katana, which leaves hardly any room under it

    def lines(self, models, wide, **more):
        """Every line of words on its cover, and how far down the last picture reaches."""
        page = laying.lay(invented.page(models, ["cover"], wide, **more))
        AnyNumber.fits(self, page)
        return [mark.text for mark in page.marks if mark.kind == "words"], max(mark.y + mark.tall for mark in page.marks if isinstance(getattr(mark, "source", None), Shot))

    def test_every_name_is_written_whole_however_thin_its_model_is(self):
        names = "Katana", "Treasure chest", "A cold-storage container for backpacks", "Magnifying glass", "The elephant in the bath, take two", "Spoon"
        for many, wide in itertools.product((2, 3, 4, 5, 6), (WIDE, PHONE)):
            with self.subTest(f"{many} models on a page {wide} wide"):
                said = " ".join(self.lines([invented.model(i, name=name, **self.THIN) for i, name in enumerate(names[:many])], wide)[0])
                for name in names[:many]:
                    self.assertIn(name, said)  # neither cut short nor with a broken word

    def test_what_was_asked_for_is_shown_for_all_of_them_or_for_each(self):
        models = [invented.model(i) for i in range(3)]
        for wide in WIDE, PHONE:
            said = " ".join(self.lines(models, wide, words="A lantern that is kind to moths")[0])
            self.assertEqual(said.count("A lantern that is kind to moths"), 1)
        for model, words in zip(models, ("a lantern", "a chest", "a whale")):
            model.words = words
        said = " ".join(self.lines(models, WIDE)[0])
        for words in "a lantern", "a chest", "a whale":
            self.assertIn(f"“{words}”", said)

    def test_the_first_screen_holds_the_models_and_their_names(self):
        for many, wide, window in (2, WIDE, 0.5), (4, WIDE, 0.5), (3, PHONE, 1.7), (6, PHONE, 1.7):
            models = [invented.model(i) for i in range(many)]
            ask = invented.page(models, ["cover"], wide)
            ask.window = window
            page = laying.lay(ask)
            lowest = max(mark.y for mark in page.marks if mark.kind == "words")
            self.assertLess(lowest, window * wide - 60, (many, wide))  # and leaves the keys their place


class WhichPage(unittest.TestCase):
    """What a page shows unless somebody names its parts goes by how many models there are and whether they're versions of one thing."""

    def parts(self, models, asked=("page",), **more):
        return [figure.name for figure, _ in laying.parts(invented.page(models, [*asked], **more))]

    def test_no_ring_round_a_place_that_changed_runs_through_words(self):
        """However near the edge of its picture that lies, in two versions and in more."""
        first = invented.model(1)
        foot, top, side = 0.0, first.size[2], max(first.size)
        spots = [dict(view=view, at=[0, high], reach=0.2 * side, edges=0.1, bare=bare, own=0.2, much=0.1, point=[0, 0, high], seen=[True] * 11) for view, bare, high in ((1, 0.1, foot), (7, 0.0, 0.5 * top), (3, 0.0, top))]
        for many, look in itertools.product((2, 3), ("auto", "atlas", "comic", "kit", "radiograph")):  # which write with letters of their own
            for wide in WIDE, PHONE:
                ask = invented.page([first] + [invented.model(1, name=f"Later {i}") for i in range(many - 1)], ["changed"], wide, look=look)
                views = [(45 * turn, 9, (-side, foot - 0.05 * side, side, top + 0.05 * side)) for turn in range(11)]
                ask.changed = dict(share=[0.4] * (many - 1), spots=spots, moved=[(0, 0, 0)] * many, times=[1.0] * many, views=views, prints=[""] * many)
                page = laying.lay(ask)
                self.assertEqual((laid.crossed(page), laid.faults(page)), ([], ([], [])), (many, wide, look))
                self.assertEqual(sum(mark.kind == "shape" and mark.form[0] == "line" and len(mark.form[1]) == 64 for mark in page.marks), 3 * (2 if many == 2 else 1))

    def test_a_version_in_another_size_is_one_all_the_same(self):
        """Where its name says that it's a version. A scale that's a hundred times too small is a common slip."""
        first = invented.model(1, name="Before")
        small = lambda times, **more: invented.model(1, size=tuple(value * times for value in first.size), outline=[tuple(value * times for value in point) for point in first.outline], **more)
        for times in 0.01, 0.37, 2.0, 40.0:
            both = [first, small(times, name="After")]
            self.assertTrue(compare.versions(both), times)
            self.assertAlmostEqual(compare.grown(*both), 1 / times)
            for wide in WIDE, PHONE:
                page = laying.lay(invented.page(both, ["halves"], wide))
                large = [mark.wide for mark in page.marks if isinstance(getattr(mark, "source", None), Shot) and not mark.source.floor.startswith("only")]
                self.assertAlmostEqual(large[0], large[1], delta=0.01 * large[0])
                self.assertIn("shown as large as Before", " ".join(mark.text for mark in page.marks if mark.kind == "words"))
        self.assertEqual(compare.grown(first, small(1.04, name="After")), 1.0)  # nobody would call that another size
        self.assertFalse(compare.versions([first, small(0.01, name="Ferret")]))
        other = invented.model(2, name="After")
        self.assertEqual(compare.grown(first, other), 1.0)

    def person(self, name, size=(0.6, 0.5, 1.7), at=0.0):
        """Somebody with a face that looks to the front, whose middle lies that far to one side of the middle of the whole."""
        spot = dict(name="face", at=[at, -0.1, 1.5], reach=0.15, toward=[0.02, -1, 0], front=0.0)
        return invented.model(3, name=name, size=size, closeup=[spot], side=[30.0, 10.0])

    def cut(self, both, **asked):
        """From where two are seen that are cut into one, and how far the cut lies from the middle of the whole, in metres."""
        page = laying.lay(invented.page(both, ["halves"], **asked))
        shot = next(mark for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot) and mark.source.model == both[0].file)
        line = next(mark.form[1][0][0] for mark in page.marks if mark.kind == "shape" and mark.form[0] == "line" and mark.within is None and mark.form[1][0][0] == mark.form[1][1][0])
        left, _, right, _ = shot.source.frame
        return (shot.source.around, shot.source.up), left + (line - shot.x) / shot.wide * (right - left)

    def test_two_with_a_face_are_cut_right_through_it(self):
        both = [self.person("Before", at=0.06), self.person("After", at=0.06)]
        view, at = self.cut(both)
        self.assertEqual(view, (0, 4))
        self.assertAlmostEqual(at, 0.06, delta=0.005)
        self.assertEqual(self.cut(both, view=(60, 10))[0], (60, 10))  # what somebody asked for
        self.assertAlmostEqual(self.cut(both, view=(0, 4))[1], 0.06, delta=0.005)
        self.assertAlmostEqual(self.cut(both, view=(360, 0))[1], 0.06, delta=0.005)
        faceless = self.person("Before")
        faceless.told["closeup"] = [dict(name="", at=[0, 0, 1], reach=0.1, toward=[1, 0, 0], front=0.0)]
        view, at = self.cut([faceless, self.person("After", at=0.06)])  # one that had no face to speak of
        self.assertEqual(view, (0, 4))
        self.assertAlmostEqual(at, 0.06, delta=0.005)

    def test_what_only_has_a_part_called_like_one_stays_at_an_angle(self):
        """A horse is too long to be known from the front, and a plane with a nose or a chest with a skull on it is no person."""
        for says, size in ("a horse", (0.6, 2.4, 1.7)), ("a plane", (11.0, 8.0, 3.0)), ("a chest", (3.0, 1.8, 2.0)):
            with self.subTest(says):
                self.assertEqual(self.cut([self.person(name, size=size) for name in ("Before", "After")])[0], (30, 10))
        low = [self.person(name, size=(1.0, 1.0, 1.7)) for name in ("Before", "After")]
        for model in low:
            model.told["closeup"][0]["at"] = [0, -0.5, 0.6]  # a crate with a plate on it
        self.assertEqual(self.cut(low)[0], (30, 10))

    def test_a_place_is_found_by_its_name(self):
        lamp, other = invented.model(3, name="Before"), invented.model(3, name="After")
        other.told["named"] = [dict(one, name=one["name"].replace("Head", "face_head")) for one in other.told["named"]]
        spot = {one["name"]: (tuple(one["low"]), tuple(one["high"])) for one in lamp.told["named"]}
        whole = tuple(map(min, spot["gold_chain_R"][0], spot["gold_ring"][0])), tuple(map(max, spot["gold_chain_L"][1], spot["gold_ring"][1]))
        for text, title, boxes in (
            ("hand.L", "hand.L", [spot["hand.L"]] * 2), ("HAND.l", "HAND.l", [spot["hand.L"]] * 2), ("gold*", "gold", [whole] * 2), ("gold", "gold", [whole] * 2), ("ring", "ring", [spot["gold_ring"]] * 2),
            ("Iron", "Iron", [spot["Iron"]] * 2), ("hand", "hand", [(spot["hand.R"][0], spot["hand.L"][1])] * 2),
            ("face_head", "face_head", [None, spot["Head"]]), ("Before=Head,After=face_head", "Head", [spot["Head"]] * 2),
        ):
            with self.subTest(text):
                self.assertEqual(near.chosen(text, [lamp, other]), (title, boxes))
        lamp.told["named"].append(dict(lamp.told["named"][0], name="Shade.001"))
        lamp.told["named"].append(dict(lamp.told["named"][0], name="shade", kind="bones"))
        self.assertEqual([one["name"] for one in near.meant("Shade", lamp, "Shade")], ["Shade.001"])  # as Blender calls the second one, where its file isn't a game file
        for text, says in (("hand,gold", "Several go with a space between them and no comma: hand gold"), ("Head,hand.L", "Several go with a space between them and no comma: Head hand.L"), ("hnd.L", "Did you mean hand.L"), ("Head@lfet", "After an @ stands a side"), ("chain", "Before has 2 places like that: gold_chain_L, gold_chain_R"), ("tail", r"nothing has that name.*gold\* \(3\)"), ("Old=Head", "once for each model, as Before=PLACE,After=PLACE"), ("Before=Head,After=tail", "nothing has that name in After"),
                           ("Before=Head", "once for each model"), ("Before=Head,Before=Iron,After=Iron", "once for each model")):
            with self.subTest(text), self.assertRaisesRegex(Trouble, says):
                near.chosen(text, [lamp, other])

    def test_a_place_can_have_a_side_and_a_distance_of_its_own(self):
        for text, spot in (("Head", ("Head", None, 1)), ("Head@left", ("Head", (90, 4), 1)), ("Head@-40,5@x2.5", ("Head", (-40, 5), 2.5)), ("Head@x.5@front left", ("Head", (45, 4), 0.5)), ("a@b", ("a@b", None, 1)),
                           ("Before=Head,After=face_head@40,5", ("Before=Head,After=face_head", (40, 5), 1))):
            with self.subTest(text):
                self.assertEqual(tuple(near.asked(text)), spot)
        for text, says in ("Head@x90", "x0.02 to x50"), ("Head@left@right", "'Head@left' 'Head@right'"), ("Head@40,5@x2@back", "'Head@40,5' 'Head@back'"):
            with self.subTest(text), self.assertRaisesRegex(Trouble, says):
                near.asked(text)
        both = [invented.model(3, name=name) for name in ("Before", "After")]
        page = laying.lay(invented.page(both, ["near"], near=["Head@left", "Head@left@x2", "Head@-40,5"], view=(10, 10)))
        self.assertEqual(laid.faults(page), ([], []))
        shots = [mark.source for mark in page.marks if mark.kind == "picture"][::4]
        self.assertEqual([(shot.around, shot.up) for shot in shots], [(90, 4), (90, 4), (-40, 5)])  # and not from where the rest of the page is
        whole, half = ([(shot.frame[0] + shot.frame[2]) / 2, (shot.frame[1] + shot.frame[3]) / 2, shot.frame[2] - shot.frame[0]] for shot in shots[:2])
        for one, other, much in zip(whole, half, (1, 1, 2)):  # the same middle, and half as much round it
            self.assertAlmostEqual(one, other * much, places=4)
        self.assertEqual([mark.text for mark in page.marks if mark.kind == "words" and mark.text.startswith("Head")], ["Head, left", "Head, left, 2 times as close", "Head, -40° round and 5° up"])

    def test_every_name_that_two_versions_share_can_be_found_out(self):
        both = [self.person(name) for name in ("Before", "After")]
        for model in both:
            model.told["named"] = [dict(name=name, kind=kind, low=[0, 0, 0], high=[1, 1, 1]) for kind, some in (
                ("parts", ["Body"]), ("bones", [f"{bone}.{side}" for bone in "abcdefghijklmnopqrstuvwxyz" for side in "LR"]), ("materials", ["Skin", "Cloth"])) for name in some]
        ask = invented.page(both, ["cover"])
        told = "\n".join(explaining.explained(ask, laying.lay(ask), 2400, 0))
        self.assertRegex(told, r"in all of them parts Body, bones a\.L, .* and 12 more, materials Skin, Cloth\. Before: nothing else")
        ask.near = ["*"]
        self.assertIn("z.L, z.R, materials Skin, Cloth", "\n".join(explaining.explained(ask, laying.lay(ask), 2400, 0)))

    def test_whoever_asks_a_kept_page_for_other_parts_gets_no_close_ups_of_it(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "Lamp.obj").write_text("v 0 0 0\n", encoding="utf-8")
            Path(folder, "page.json").write_text(json.dumps(dict(parts=["near"], near=["Head"], models=[dict(file="Lamp.obj", name="Lamp")])), encoding="utf-8")
            given = lambda *more: asking.gathered(show.parser().parse_args([str(Path(folder, "page.json")), *more]), print)[1]
            self.assertEqual(given()["near"], ["Head"])
            self.assertEqual((given("--parts", "numbers")["parts"], given("--parts", "numbers")["near"]), (["numbers"], []))
            self.assertEqual(given("--parts", "numbers", "--near", "Shade")["near"], ["Shade"])

    def test_the_names_of_a_skeleton_from_elsewhere_can_be_told_apart(self):
        rig = invented.model(3)
        rig.told["named"] = [dict(rig.told["named"][0], name=f"mixamorig:{name}", kind="bones") for name in ("Head", "LeftHand", "LeftHandIndex1", "LeftHandThumb1", "RightHand", "Spine", "Spine1", "Spine2")]
        self.assertEqual(near.names(rig), "bones mixamorig:Head, LeftHand* (3), mixamorig:RightHand, Spine* (3)")
        for text, many in ("Head", 1), ("lefthand", 1), ("LeftHand*", 3), ("Spine*", 3), ("mixamorig:LeftHandIndex1", 1):
            with self.subTest(text):
                self.assertEqual(len(near.wanted(text, [rig])[0]), many)

    def test_explaining_names_the_side_of_the_split_and_never_an_option_that_would_turn_it(self):
        ask = invented.page([self.person("Before"), self.person("After")], ["halves"], near=["gold*"])
        page = laying.lay(ask)
        self.assertIn("split: 0 degrees round, 4 up", "\n".join(explaining.explained(ask, page, 2400, 0)))
        self.assertIn("--near gold*: in Before parts gold_chain_L, gold_chain_R, gold_ring (and not bones gold_dust); in After parts gold_chain_L", "\n".join(explaining.explained(ask, page, 2400, 0)))
        self.assertNotIn("--view", explaining.chosen(ask))
        for look in pages.drawn():  # these show both on a cover of their own, which goes by --view like everything else
            with self.subTest(look):
                both = [self.person("Before"), self.person("After")]
                ask, works = invented.page(both, ["halves"], look=look), invented.Works(both)
                for part, some in laying.every_part(ask):
                    if part.first:
                        part.first(ask, some, works, dict.fromkeys(works.models, ""))
                page = laying.lay(ask)
                self.assertNotIn("split:", "\n".join(explaining.explained(ask, page, 2400, 0)))
                self.assertIn("--view=30,10", explaining.chosen(ask))
        self.assertIn("photo.stages:closeup", laying.reads(asking.Page([asking.Model(f"/nowhere/{i}.obj") for i in range(2)])))  # known before anything is read, so that nothing is read twice

    def test_places_that_somebody_names_stand_close_up_after_the_first_of_the_page(self):
        both = [invented.model(3, name=name) for name in ("Before", "After")]
        self.assertNotIn("near", self.parts(both))
        self.assertEqual(self.parts(both, near=["Head"])[:2], ["halves", "near"])
        self.assertEqual(self.parts(both, near=["Head"], asked=["numbers"]), ["numbers", "near"])
        for look in pages.drawn():
            self.assertEqual(self.parts(both[:1], near=["Head"], look=look)[1], "near", look)
        for models, wide in itertools.product((both[:1], both, [invented.model(i) for i in range(3)]), (WIDE, PHONE)):
            with self.subTest(models=len(models), wide=wide):
                page = laying.lay(invented.page(models, ["near"], wide, near=["hand.L", "gold*"]))
                self.assertEqual(laid.faults(page), ([], []))
                shots = [mark.source for mark in page.marks if mark.kind == "picture"]
                self.assertEqual(len(shots), 2 * (4 if models is both else len(models)))  # of two versions each whole, and half of each
                low, high = next((one["low"], one["high"]) for one in models[0].told["named"] if one["name"] == "hand.L")
                left, foot, right, top = shots[0].frame
                (x, y), = landed([[(a + b) / 2 for a, b in zip(low, high)]], shots[0].around, shots[0].up)
                self.assertAlmostEqual((left + right) / 2, x, places=4)
                self.assertAlmostEqual((foot + top) / 2, y, places=4)
                self.assertGreater(shots[0].around, 0)  # it hangs on its own left side, so that's where it's seen from

    def test_a_few_stand_in_the_order_they_were_named_in(self):
        """The name over two of them may be made of theirs, and then it says which is which."""
        for names in ("Before", "After"), ("After", "Before"), ("C", "A", "B"), ("Late", "Early", "Middle"):
            with self.subTest(names):
                page = laying.lay(invented.page([invented.model(3, name=name) for name in names], ["crowd"]))
                stands = [(mark.x, mark.says.partition(";")[0]) for mark in page.marks if mark.kind == "picture" and mark.says]
                self.assertEqual(tuple(name for _, name in sorted(stands)), names)

    def test_versions_of_one_thing_are_held_against_each_other(self):
        same = invented.model(1)
        lighter = invented.model(1, triangles=same.told["triangles"] // 9, name="Its light copy")
        self.assertEqual(self.parts([same, lighter])[:2], ["halves", "changed"])
        self.assertIn("changed", self.parts([same, lighter, lighter]))
        self.assertNotIn("changed", self.parts([same, invented.model(2)]))

    def test_versions_are_known_wherever_they_lie_in_their_files(self):
        same, moved = invented.model(1), invented.model(1, foot=(4.0, -2.0, 1.0))
        self.assertTrue(compare.versions([same, moved]))
        self.assertEqual(compare.laid_over(same, moved)[1], (0.0, 0.0, 0.0))

    def test_what_was_added_to_a_thing_leaves_the_rest_of_it_in_its_place(self):
        thing = invented.model(1, foot=(0.0, 0.0, 0.0))
        wide, deep, tall = thing.size
        half = wide * 0.3  # it reaches farther to the right now, and with that the middle of its floor has moved
        longer = invented.model(1, size=(wide + half, deep, tall), foot=(half / 2, 0.0, 0.0), outline=[(x - half / 2, y, z) for x, y, z in thing.outline] + [(wide / 2 + half / 2, 0.0, tall / 2)])
        apart, moved = compare.laid_over(thing, longer)
        self.assertEqual(moved, (half / 2, 0.0, 0.0))
        self.assertLess(apart, 0.1)

    def test_names_can_say_that_several_things_come_in_the_same_versions(self):
        named = lambda *names: [invented.model(i, name=name) for i, name in enumerate(names)]
        both = named("Lantern / Before", "Lantern / After", "Chest / Before", "Chest / After")
        self.assertEqual({thing: list(some) for thing, some in compare.sets(both).items()}, {"Lantern": ["Before", "After"], "Chest": ["Before", "After"]})
        self.assertEqual(compare.called(both), "Before & After")
        self.assertEqual(self.parts(both), ["crowd", "pairs", "numbers"])
        for others in named("Lantern", "Chest"), named("Lantern / Before", "Lantern / After"), named("1 / 2 inch bolt", "Nut"), named("A / Before", "A / Before", "B / After"):
            self.assertEqual((compare.sets(others), compare.called(others)), ({}, ""))

    def test_it_can_be_asked_for_before_any_model_was_read(self):
        """That's when it's settled which numbers will be worked out. Whether they're versions of one thing isn't known then."""
        for many in 2, 8, 50:
            unread = asking.Page([asking.Model(f"/nowhere/{i}.obj", f"Old {i}") for i in range(many)], parts=["page"], names=["triangles", "memory"])
            self.assertIn("numbers", compare.page(unread))
            self.assertEqual(laying.counted(unread), ["triangles", "memory"])  # its table has all that were asked for

    def test_the_page_goes_by_the_question_and_not_only_by_how_many_there_are(self):
        """Eight answers to one request get what one about a few has, and a collection of eight things doesn't."""
        few = ["cover", "closest", "around", "layers", "size", "moves", "numbers"]
        plain = lambda **more: [invented.model(i, **more) for i in range(8)]
        for model in (collection := plain()):
            model.by = ""
        self.assertEqual(self.parts(collection)[0], "crowd")
        self.assertIn("around, layers and moves", compare.left_out(invented.page(collection, ["page"]))[0][0])  # and says what isn't there
        self.assertEqual([figure.name for figure, _ in laying.parts(invented.page(collection, ["page"], words="A lantern"))], few)
        for model in (tries := plain()):
            model.by = "Ada"
        self.assertEqual(self.parts(tries), few)
        self.assertEqual(compare.left_out(invented.page(tries, ["page"])), [])
        words = [mark.text for mark in laying.lay(invented.page(tries, ["numbers"])).marks if mark.kind == "words"]
        self.assertNotIn("All together", words)  # nobody takes all of them

    def test_what_was_said_of_a_model_stays_on_the_page_of_many(self):
        models = [invented.model(i) for i in range(30)]
        for model in models:
            model.by, model.effort = ("Ada", "high") if model is models[4] else ("", "")
        words = " ".join(mark.text for mark in laying.lay(invented.page(models, ["crowd", "index"], words="Things for a night market")).marks if mark.kind == "words")
        self.assertIn("Ada, high", words)
        self.assertIn("“Things for a night market”", words)

    def test_the_few_numbers_that_many_models_get_are_all_known(self):
        self.assertEqual(set(facts.choose(compare.NUMBERS, "model")), set(compare.NUMBERS))

    def test_a_collection_gets_a_page_of_its_own(self):
        self.assertEqual(self.parts([invented.model(i) for i in range(20)]), ["crowd", "index", "size", "budget", "numbers"])
        self.assertEqual(self.parts([invented.model(i) for i in range(60)]), ["crowd", "index", "spread", "size", "budget", "numbers"])


class Numbers(unittest.TestCase):
    def test_a_change_is_said_the_way_people_say_it(self):
        number = lambda amount, name="triangles": dict(name=name, amount=amount, said=str(amount))
        for before, after, says in (
            (100, 25, "75% fewer"), (100, 135, "35% more"), (100, 200, "2 times as many"), (13198, 105584, "8 times as many"), (10.0, 5.0, "50% less"), (1000, 999, "under 1% fewer"), (1000, 4, "99.6% fewer"), (100000, 4, "over 99.9% fewer"),
            (0, 3, "new"), (3, 0, "none any more"), (7, 7, "the same"),
        ):
            self.assertEqual(numbers.change(number(before), number(after)), says, (before, after))
        self.assertEqual(numbers.change(number(1.0, "size"), number(3.0, "size")), "3 times as tall")
        share = lambda amount: dict(name="glows", amount=amount, said=f"{amount:.0%}")
        self.assertEqual([numbers.change(share(0.13), share(after)) for after in (0.15, 0.142, 0.05, 0.128)], ["2 points more", "1 point more", "8 points less", "under 1 point less"])

    def test_what_is_the_same_for_all_is_said_once(self):
        models = [invented.model(i) for i in range(5)]
        page = laying.lay(invented.page(models, ["numbers"]))
        words = [mark.text for mark in page.marks if mark.kind == "words"]
        self.assertEqual(words.count("Materials"), 1)  # each of them has one
        self.assertEqual(words[words.index("Materials") - 1], "The same for all")
        self.assertEqual(sum(f"{model.told['triangles']:,}" in words for model in models), 5)

    def test_what_somebody_says_of_a_model_never_hides_what_was_measured(self):
        models = [invented.model(3, name=f"Lamp {i}") for i in range(2)]
        for model, own in zip(models, ("Small", "Large")):
            model.numbers = model.numbers + [asking.as_told("size", own), asking.as_told("triangles", own)]
        words = [mark.text for mark in laying.lay(invented.page(models, ["numbers"])).marks if mark.kind == "words"]
        for word in "Small", "Large":
            self.assertEqual(words.count(word), 2, words)
        for measured in "Real size", "Triangles":
            self.assertIn(measured, words)

    def test_nothing_is_called_the_most_where_words_are_all_that_differs(self):
        said = lambda own: " ".join(mark.text for mark in laying.lay(invented.page([self.with_own(i, own) for i in range(7)], ["numbers"])).marks if mark.kind == "words")
        self.assertNotIn("The most", said(True))
        self.assertIn("The most", said(False))

    @staticmethod
    def with_own(i, own):
        """One of several that are the same but for what somebody said of them, or that all differ."""
        model = invented.model(3 if own else i, name=f"Lamp {i}")
        model.numbers = model.numbers + [asking.as_told("Cost", f"${i}")]
        return model

    def test_what_counts_as_the_same(self):
        row = lambda name, *some: [dict(name=name, value=value, amount=amount, said=said, note=note) for value, amount, said, note in some]
        self.assertTrue(numbers.same(row("missing_files", (0, 0, "0", "of 3"), (0, 0, "0", "it has none beside it"))))
        self.assertTrue(numbers.same(row("depth", (0.993, 0.993, "0.993x", ""), (0.997, 0.997, "0.997x", ""))))
        self.assertFalse(numbers.same(row("triangles", (1000, 1000, "1,000", ""), (1001, 1001, "1,001", ""))))
        self.assertTrue(numbers.same(row("size", ([1.0, 1.0, 2.0], 2.0, "2.00 m", "1.00 m wide"), ([1.004, 1.0, 2.0], 2.0, "2.00 m", "1.00 m wide"))))
        self.assertFalse(numbers.same(row("size", ([1.0, 1.0, 2.0], 2.0, "2.00 m", "1.00 m wide"), ([3.0, 1.0, 2.0], 2.0, "2.00 m", "3.00 m wide"))))
        self.assertFalse(numbers.same(row("clips", (1, 1, "1", "Walk 1.50 s"), (1, 1, "1", "Run 1.50 s"))))
        self.assertFalse(numbers.same(row("colours", (["#cc873c"], None, "#cc873c 56%, #174e54 20%", ""), (["#cb863b"], None, "#cb863b 66%, #6b4709 15%", ""))))  # words have no amount to go by
        self.assertTrue(numbers.same(row("lamps", (None, None, "none", ""), (None, None, "none", ""))))

    def test_what_cannot_be_told_says_why(self):
        for many in 5, 12, 60:
            models = [invented.model(i) for i in range(many)]
            still = [model.name for model in models if not model.clips]
            with self.subTest(f"{many} models"):
                words = [mark.text for mark in laying.lay(invented.page(models, ["numbers"])).marks if mark.kind == "words"]
                whole = " ".join(words)
                self.assertIn("Strays from it, Missing here: it takes another model to hold it against", whole)
                self.assertNotIn("Strays from it", words)  # and nowhere else, with a dash
                self.assertIn(f"{', '.join(still) if len(still) <= 6 else f'{len(still)} of the {many}'}: it has no movements", whole)

    def test_what_takes_another_model_is_told_of_each_later_version(self):
        def shown(*feet):
            """What the page says of versions of one thing whose floors lie so many metres to the side in their files."""
            models = [invented.model(3, name=name, foot=(foot, 0.0, 0.0)) for name, foot in zip(("Old", "New", "Newest"), feet)]
            for model in models:
                model.numbers = [dict(number, name={"strays": "strays_from_it", "missing": "movements_lost"}.get(number["name"], number["name"])) for number in model.numbers]
            ask = invented.page(models, ["numbers"], names=["triangles", "strays_from_it", "movements_lost"])
            asked = []
            none = dict(value=None, said="–", note="there were none", state="none")
            works = SimpleNamespace(call=lambda by, files, kept: asked.append((by, len(files), kept["names"])) or [
                dict(strays_from_it=dict(value=0.002, said=f"{i + 2} mm", note="", state="known"), movements_lost=none) for i in range(len(files) - 1)])
            every()["numbers"].first(ask, models, works, {})
            return asked, " ".join(mark.text for mark in laying.lay(ask).marks if mark.kind == "words")

        asked, words = shown(0.0, 0.0, 0.0005)  # half a millimetre is what a lighter copy is easily off
        self.assertEqual(asked, [("compare._differ:held", 3, ["strays_from_it", "movements_lost"])])
        self.assertRegex(words, "Strays from it.*2 mm 3 mm.*Missing here: there were none.*Old: it’s what the others are held against")
        asked, words = shown(0.0, 0.0, 9.0)
        self.assertEqual(asked[0][1], 2)
        self.assertRegex(words, "2 mm.*Newest: it stands elsewhere in its file than the first one")
        asked, words = shown(0.0, 9.0)
        self.assertEqual(asked, [])
        self.assertIn("Strays from it, Missing here: they stand in different places in their files", words)

    def test_the_versions_of_a_thing_stand_together_and_are_not_added_up(self):
        models = [invented.model(i * 7 + k, name=f"{thing} / {version}") for i, thing in enumerate(("Lantern", "Chest", "Spider", "Robot")) for k, version in enumerate(("Before", "After"))]
        words = [mark.text for mark in laying.lay(invented.page(models, ["numbers"])).marks if mark.kind == "words"]
        things = [(words[i - 1], words[i]) for i in range(1, len(words)) if words[i] in ("Before", "After")]
        self.assertEqual([version for _, version in things], ["Before", "After"] * 4)
        self.assertTrue(all(things[i][0] == things[i + 1][0] for i in range(0, 8, 2)), things)
        self.assertNotIn("All together", words)

    def test_a_long_name_never_loses_the_version_it_ends_in(self):
        things = "Spider monster of the deep", "Treasure chest", "Lamp", "Tray"
        for many, wide in itertools.product((2, 3, 4), (WIDE, PHONE)):  # a column for each of four or of six, and a line for each of eight
            models = [invented.model(i, name=f"{thing} / {version}") for i, (thing, version) in enumerate(itertools.product(things[:many], ("Before", "After")))]
            page = laying.lay(invented.page(models, ["numbers"], wide))
            words = [mark.text for mark in page.marks if mark.kind == "words" and mark.y > page.areas[-1]["y"]]
            before, after = (sum(word.endswith(version) for word in words) for version in ("Before", "After"))
            self.assertTrue(before == after >= many, f"{many} on a page {wide} wide: {words}")  # the lines go on in a second list, with all of them again

    def test_all_together_is_what_they_add_up_to(self):
        models = [invented.model(i) for i in range(12)]
        words = [mark.text for mark in laying.lay(invented.page(models, ["numbers"])).marks if mark.kind == "words"]
        self.assertIn(f"{sum(model.told['triangles'] for model in models):,}", words)

    def test_the_heaviest_comes_first(self):
        models = [invented.model(i) for i in range(12)]
        words = [mark.text for mark in laying.lay(invented.page(models, ["numbers"])).marks if mark.kind == "words"]
        said = [f"{model.told['triangles']:,}" for model in sorted(models, key=lambda model: -model.told["triangles"])]
        self.assertEqual([word for word in words if word in said], said)


class NoWorks:
    """Stands in for the Blender that would take the pictures."""

    def take(self, wanted):
        return {pair: Path("dot.png") for pair in wanted}

    def press(self, wants):
        return {name: (DOT, "image/png") for name in wants}


# What goes wrong on a page, as window.wrong has it. It comes before any other script.
WATCH = "<script>window.wrong = []; addEventListener('error', (e) => wrong.push(e.message)); addEventListener('unhandledrejection', (e) => wrong.push(String(e.reason)));</script>"
# Another part of a page that knows of models in its own way, as the one that lets a model be turned does.
STRANGER = '<script type="application/json" data-part="stranger">{"told": {"models": {"somewhere.glb": {"left": 0}}, "numbers": 3}, "pictures": {}, "places": []}</script>'


def watched(file, first=""):
    """A page that keeps what goes wrong on it. first: what stands before everything else in it."""
    page = file.read_text(encoding="utf-8")
    assert page.count("<title>") == 1
    file.write_text(page.replace("<title>", WATCH + first + "<title>"), encoding="utf-8")


@unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
class InABrowser(unittest.TestCase):
    """What a page answers when somebody uses it, with nothing going wrong on it."""

    def ask(self, models, parts, script, wide=1280):
        """Opens a page and does something with it. script: JavaScript that gives back what came of it."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "page.html")
            ask = invented.page(models, [parts] if isinstance(parts, str) else parts, settings={("page", "live"): False})
            browsing.for_browser(ask, NoWorks(), file)
            watched(file, STRANGER)
            with open(file, "a", encoding="utf-8") as page:
                page.write(f"<pre id=came></pre><script>addEventListener('load', async () => {{ const came = await (async () => {{ {script} }})(); document.querySelector('#came').textContent = JSON.stringify([came, wrong]); }});</script>")
            done = subprocess.run([BROWSER, "--headless", "--no-sandbox", "--disable-gpu", "--force-prefers-reduced-motion", f"--user-data-dir={folder}/own", f"--window-size={wide},900", "--virtual-time-budget=9000", "--dump-dom", file.as_uri()],
                                  text=True, capture_output=True, timeout=300)
        came = re.search(r'<pre id="?came"?>(.*?)</pre>', done.stdout, re.DOTALL)
        self.assertTrue(came and came[1], done.stderr[-2000:])
        came, wrong = json.loads(came[1].replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))
        self.assertEqual(wrong, [])
        return came

    CARDS = "const cards = () => [...document.querySelectorAll('.index')].find((one) => one.offsetParent).querySelectorAll('.one:not(.gone)'), name = (one) => one.dataset.name, named = () => [...cards()].map(name); " \
            "const find = (words) => { const box = [...document.querySelectorAll('.index-tools input')].find((one) => one.offsetParent); box.value = words; box.dispatchEvent(new Event('input')); }; " \
            "const press = (words) => [...document.querySelectorAll('button')].find((one) => one.textContent === words && one.offsetParent).click(); " \
            "const order = (words) => { const list = [...document.querySelectorAll('.index-tools select')].find((one) => one.offsetParent); list.value = [...list.options].find((one) => one.textContent === words).value; list.dispatchEvent(new Event('change')); }; "

    def test_a_model_is_found_among_many_by_its_name_and_by_a_word_for_its_weight(self):
        models = [invented.model(i) for i in range(60)]
        for wide in 1280, 400:  # a window and a phone
            everybody, some, heavy, nobody, says = self.ask(models, "index", self.CARDS + "const out = [named()]; find('ladder'); out.push(named()); find('heavy'); out.push(named()); find('no such thing'); out.push(named());"
                                                            " return [...out, document.querySelector('.none').textContent];", wide)
            heaviest = sorted(models, key=lambda model: -model.told["triangles"])
            self.assertEqual(everybody, [model.name for model in heaviest])  # those to do something about come first
            self.assertEqual(some, [model.name for model in heaviest if "ladder" in model.name.lower()])
            self.assertEqual(heavy, [model.name for model in heaviest if next(number for number in model.numbers if number["name"] == "triangles")["word"] == "heavy"])
            self.assertGreater(len(heavy), 3)
            self.assertEqual(nobody, [])
            self.assertIn("no such thing", says)

    def test_they_can_be_put_in_order_and_spread_out_by_any_number(self):
        models = [invented.model(i) for i in range(40)]
        largest, said, spread = self.ask(models, "index", self.CARDS + "order('Texture memory'); const out = [named(), cards()[0].querySelector('small').textContent]; order('Triangles'); press('Spread');"
                                         " return [...out, [...cards()].map((one) => [name(one), new DOMMatrix(getComputedStyle(one).transform).e])];")
        most = sorted(models, key=lambda model: -model.told["memory"])
        self.assertEqual(largest, [model.name for model in most])
        self.assertIn(next(number["said"] for number in most[0].numbers if number["name"] == "memory"), said)  # under its name stands what they're in order by
        self.assertEqual([name for name, _ in spread], [model.name for model in sorted(models, key=lambda model: -model.told["triangles"])])
        along = [x for _, x in spread]
        self.assertEqual(along, sorted(along, reverse=True))  # the heavier, the farther to the right
        self.assertGreater(along[0] - along[-1], 700)

    def test_two_that_are_picked_stand_side_by_side(self):
        models = [invented.model(i) for i in range(12)]
        opened, words = self.ask(models, "index", self.CARDS + f"const card = (words) => [...cards()].find((one) => name(one) === words); card('{models[3].name}').click(); const out = [document.querySelector('dialog').textContent]; press('Compare it');"
                                 f" card('{models[7].name}').click(); press('Hold them side by side');"
                                 " return [...out, [...document.querySelectorAll('dialog .beside > *')].map((one) => one.textContent)];")
        self.assertIn(models[3].name, opened)
        self.assertIn(f"{models[3].told['triangles']:,}", opened)
        for model in models[3], models[7]:
            self.assertIn(model.name, words)
            self.assertTrue(any(word.startswith(f"{model.told['triangles']:,}") for word in words), words)
        self.assertNotIn(models[4].name, words)

    def test_two_stand_at_their_true_size(self):
        lamp = dict(size=(0.5, 0.5, 3.9), outline=[(x, y, z) for x in (-0.25, 0.25) for y in (-0.25, 0.25) for z in (0.0, 3.9)], name="Lamp")
        child = dict(size=(0.9, 0.5, 1.3), outline=[(x, y, z) for x in (-0.45, 0.45) for y in (-0.25, 0.25) for z in (0.0, 1.3)], name="Child")
        models = [invented.model(0, **lamp), invented.model(1, **child), *(invented.model(i) for i in range(2, 8))]
        tall = self.ask(models, "index", self.CARDS + "const card = (words) => [...cards()].find((one) => name(one) === words); card('Lamp').click(); press('Compare it'); card('Child').click(); press('Hold them side by side');"
                                         " press('At their true size'); return [...document.querySelectorAll('.beside .stand img')].map((one) => one.getBoundingClientRect().width / models[one.alt]);"
                                         .replace("const card", "const models = " + json.dumps({model.name: shot.frame[2] - shot.frame[0] for model in models[:2] for shot in [cards.seen(model, (-28, 9))]}) + "; const card"))
        self.assertAlmostEqual(tall[0] / tall[1], 1, delta=0.02)  # a metre of either is as long as a metre of the other

    def test_six_fit_side_by_side_on_a_phone(self):
        models = [invented.model(i) for i in range(12)]
        wide = self.ask(models, "index", self.CARDS + "for (const one of [...cards()].slice(0, 6)) document.querySelector('dialog[open]') || one.click(), document.querySelector('dialog[open]') && press('Compare it');"
                                         " press('Hold them side by side'); return [...document.querySelectorAll('.beside .stand')].map((one) => one.offsetWidth);", 400)
        self.assertEqual(len(wide), 6)
        self.assertGreaterEqual(min(wide), 80)  # and whoever wants the last of them moves the table along

    def test_a_name_on_the_wall_keeps_its_version(self):
        models = [invented.model(i, name=f"{thing} / {version}") for i, (thing, version) in enumerate(itertools.product([f"Spider monster of the deep {i}" for i in range(30)], ("Old", "New")))]
        for wide in 1280, 400:
            names = self.ask(models, "index", "await document.fonts.ready; await new Promise((then) => setTimeout(then, 60)); return [...document.querySelectorAll('.index .one span')].filter((one) => one.getBoundingClientRect().width).map((one) => [one.textContent, one.scrollHeight - one.clientHeight]);", wide)
            self.assertEqual(len(names), 60)
            self.assertEqual([(name, over) for name, over in names if not name.endswith(("Old", "New")) or over > 1], [], wide)

    def test_the_browser_says_of_a_change_what_the_page_says(self):
        """The same words come from Python for the page and from JavaScript for what somebody picks, so both are held to the same cases."""
        counted = (100, 25), (100, 135), (100, 200), (13198, 105584), (1000, 999), (1000, 4), (100000, 4), (0, 3), (3, 0), (7, 7), (3, 5), (1000, 1995), (1000, 1994), (1, 99500)
        measured = (10.0, 5.0), (1.5, 1.5), (0.04, 4.54), (4.54, 0.35), (0.0, 3.2), (200.0, 0.1), (1.0, 1.004)
        shares = (0.13, 0.15), (0.13, 0.142), (0.13, 0.05), (0.13, 0.128)
        number = lambda name, amount, said: dict(name=name, amount=amount, said=said)
        cases = [(number(name, a, f"{a:.0%}" if name == "glows" else str(a)), number(name, b, f"{b:.0%}" if name == "glows" else str(b))) for name, some in (("triangles", counted), ("memory", measured), ("size", measured), ("glows", shares)) for a, b in some]
        asked = [[[one["said"], one["amount"]] for one in pair] + [pair[0]["name"] == "triangles", pair[0]["name"] == "size"] for pair in cases]
        lines = [1, 2, 5, 9], [20, 300, 4000, 3139162], [0, 3, 140], [0.05, 0.4, 844.0], [-2.0, 1.0, 5.0]  # and so do the places along a line
        said, places = self.ask([invented.model(i) for i in range(8)], "index", f"return [{json.dumps(asked)}.map((one) => showCards.change(...one)), {json.dumps(lines)}.map((some) => some.map(showCards.placing(some).at))];")
        self.assertEqual(said, [numbers.change(*pair) for pair in cases])
        for some, found in zip(lines, places):
            for value, share in zip(some, found):
                self.assertAlmostEqual(share, numbers.placing(some)(value), places=6, msg=(some, value))

    def test_nobody_heavy_stands_over_what_is_fair(self):
        models = [invented.model(i) for i in range(60)]
        stands = self.ask(models, "index", self.CARDS + "press('Spread'); const lines = [...document.querySelectorAll('.axis em')].map((one) => one.getBoundingClientRect().x);"
                                           " return [...cards()].map((one) => { const box = one.getBoundingClientRect(); return [name(one), lines.filter((x) => box.x + box.width / 2 >= x).length]; });")
        words = {model.name: next(number for number in model.numbers if number["name"] == "triangles")["word"] for model in models}
        self.assertEqual([(name, ("good", "fair", "heavy")[zone]) for name, zone in stands], [(name, words[name]) for name, _ in stands])

    POINT = "const click = (one) => { const box = one.getBoundingClientRect(); one.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: box.x + box.width / 2, clientY: box.y + box.height / 2 })); };"

    def test_a_click_on_somebody_in_the_photograph_opens_that_model(self):
        models = [invented.model(i) for i in range(9)]
        for part in "crowd", "spread":
            told = self.ask(models, [part, "index"], self.POINT + f"const one = [...document.querySelectorAll('use[data-part={part}][role=img]')].find((use) => use.getAttribute('aria-label').startsWith('V8;')); one.scrollIntoView(); click(one);"
                                                                  " return document.querySelector('dialog[open]')?.textContent;")
            self.assertIn("V8", told)
            self.assertIn(f"{models[3].told['triangles']:,}", told)

    def test_a_click_on_a_thing_holds_its_versions_side_by_side(self):
        models = [invented.model(3 * i + k, name=f"{thing} / {version}") for i, thing in enumerate(("Lantern", "Chest")) for k, version in enumerate(("Before", "After"))]
        words = self.ask(models, "pairs", "document.querySelector('.pair[aria-label^=Chest]').click(); return [...document.querySelectorAll('dialog[open] .beside > *')].map((one) => one.textContent);")
        self.assertIn("Chest / Before", words)
        self.assertIn("Chest / After", words)
        self.assertNotIn("Lantern / Before", words)
        self.assertTrue(any(word.startswith(f"{models[3].told['triangles']:,}") for word in words), words)

    def test_the_keys_of_the_cut_cover_no_words(self):
        models = [invented.model(1, name="Before"), invented.model(1, name="After", triangles=60)]
        for wide in 1280, 400:
            over = self.ask(models, "halves", "const keys = document.querySelector('.cut-keys').getBoundingClientRect(); return [...document.querySelectorAll('svg.page text')].map((one) => [one.textContent, one.getBoundingClientRect()])"
                                              ".filter(([, box]) => box.width && box.bottom > keys.top + 2 && box.top < keys.bottom - 2 && box.right > keys.left && box.left < keys.right).map(([words]) => words);", wide)
            self.assertEqual(over, [], wide)

    def test_the_handle_of_the_cut_covers_no_key(self):
        """It's as large in every window, while the room between the models and the keys shrinks with the page."""
        for wide in 1600, 1024, 400:
            over = self.ask([invented.model(1, name="Before"), invented.model(1, name="After", triangles=60)], "halves",
                            "const ball = document.querySelector('.cut i').getBoundingClientRect(); return [...document.querySelectorAll('.cut-keys button')].map((one) => [one.textContent, one.getBoundingClientRect()])"
                            ".filter(([, box]) => box.right > ball.left && box.left < ball.right && box.bottom > ball.top && box.top < ball.bottom).map(([words]) => words);", wide)
            self.assertEqual(over, [], wide)

    def test_the_cut_between_two_versions_can_be_moved(self):
        models = [invented.model(1, name="Old"), invented.model(1, name="New", triangles=60)]
        begun, moved, old, new = self.ask(models, "halves", "const grip = document.querySelector('.cut'), sides = () => [...document.querySelectorAll('.s0 clipPath rect')].map((one) => [+one.getAttribute('x'), +one.getAttribute('width')]);"
                                          " const key = (name) => grip.dispatchEvent(new KeyboardEvent('keydown', { key: name }));"
                                          " const out = [sides()]; key('ArrowRight'); out.push(sides()); const press = (words) => [...document.querySelectorAll('.cut-keys button')].find((one) => one.textContent === words).click();"
                                          " for (const version of ['Old', 'New']) { press(version); out.push([sides(), grip.ariaValueText]); } return out;")
        edge = lambda some: {round(x + across) for x, across in some if x == 0} | {round(x) for x, _ in some if x > 0}
        self.assertEqual(len(edge(begun)), 1)  # what's left of the cut ends where the rest begins
        self.assertEqual(len(edge(moved)), 1)
        self.assertGreater(min(edge(moved)), min(edge(begun)))
        self.assertEqual((old[1], new[1]), ("Old", "New"))
        self.assertGreater(min(edge(old[0])), min(edge(moved)))
        self.assertLess(min(edge(new[0])), min(edge(begun)))


class WithBlender(unittest.TestCase):
    """What show.py says and shows of models whose differences are known."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "compare" / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def show(self, *args):
        done = subprocess.run([sys.executable, KIT / "show.py", *map(str, args), "--quality", "draft"], text=True, capture_output=True, cwd=self.work, timeout=1500)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def words(self, page):
        """Every line of words on a page for a browser, as laid out for a wide window, and what each of its pictures shows."""
        wide = (self.work / page).read_text(encoding="utf-8").split('<svg class="page p1"')[0]
        return [html.unescape(line) for line in re.findall(r"<text[^>]*>([^<]*)</text>", wide)], [html.unescape(told) for told in re.findall(r'<use [^>]*aria-label="([^"]*)"', wide)]

    def changed(self, before, after):
        """What a page says about what changed between two of the models, and what was found out for it."""
        self.show(f"Before={before}.glb", f"After={after}.glb", "-o", f"{after}.html", "--parts", "changed", "--numbers", "triangles", "--keep")
        return *self.words(f"{after}.html"), next(one for one in self.found(after) if isinstance(one, dict))

    def found(self, page):
        """What was found out in Blender for a page that was kept, beside what was read of each model. It's kept as a list of one, since finding nothing is an answer too."""
        kept = [json.loads(file.read_text(encoding="utf-8")) for file in (self.work / f"{page}.show" / "readings").glob("*.json")]
        return [one[0] for one in kept if isinstance(one, list)]

    def test_what_was_added_is_found_where_it_is(self):
        words, pictures, found = self.changed("Plain", "Knob")
        first = found["spots"][0]
        self.assertLess(max(abs(a - b) for a, b in zip(first["point"], (0.58, 0.1, 0.75))), 0.16, first)
        self.assertTrue(first["edges"] > 0.05, first)  # it sticks out
        self.assertRegex(" ".join(words), r"After looks different on [1-9]% of what you see")
        self.assertTrue(any(word.startswith("Its outline") for word in words), words)
        self.assertEqual(sum(told == "Before, close up" for told in pictures), len(found["spots"]))
        self.assertEqual(sum(told == "After, close up" for told in pictures), len(found["spots"]))

    def test_another_colour_is_told_from_another_form(self):
        words, _, found = self.changed("Plain", "Painted")
        self.assertLess(found["spots"][0]["point"][1], -0.3)  # the front was painted
        self.assertIn("Its colours", words)
        self.assertFalse(any(word.startswith("Its outline") or "form" in word for word in words), words)

    def test_one_that_came_out_in_another_size_is_held_against_the_first_at_the_same_size(self):
        """Or everything would be somewhere else, and nobody could see what changed."""
        words, pictures, found = self.changed("Plain", "Shrunk")
        self.assertIn("After is 30.0 cm tall and Before 1.00 m. At the same size it looks different on", " ".join(words))
        first = found["spots"][0]
        self.assertAlmostEqual(found["share"][0], 0.05, delta=0.04)
        self.assertLess(max(abs(a - b) for a, b in zip(first["point"], (0.58, 0.1, 0.75))), 0.16, first)  # where the knob is on the first one, in its metres
        self.assertGreater(first["edges"], 0.05)
        self.assertEqual(sum(told == "After, close up" for told in pictures), len(found["spots"]))

    def test_a_version_is_held_against_the_first_one(self):
        """How far it strays from it and how far apart their colours are can only be told beside it."""
        asked = "strays_from_it", "same_outline", "colour_apart"
        for after in "Knob", "Painted", "Moved":
            self.show("Before=Plain.glb", f"After={after}.glb", "-o", f"{after}-held.html", "--parts", "numbers", "--numbers", *asked, "--keep")
        read = lambda after: next((one[0] for one in self.found(f"{after}-held") if isinstance(one, list) and isinstance(one[0], dict)), None)
        knob, painted = read("Knob"), read("Painted")
        # The knob's faces have 0.0256 square metres each. One lies 0.16 m off, four 0.08 m on average and one touches, out of 6.15 square metres, and from the other side nothing is off.
        self.assertAlmostEqual(knob["strays_from_it"]["value"], (0.0256 * 0.16 + 4 * 0.0256 * 0.08) / 6.1536 / 2, delta=0.0002)
        self.assertLess(knob["same_outline"]["value"], 0.995)
        self.assertLess(painted["strays_from_it"]["value"], 1e-4)
        self.assertGreater(painted["same_outline"]["value"], 0.999)
        self.assertGreater(painted["colour_apart"]["value"], knob["colour_apart"]["value"] + 1)
        words = " ".join(self.words("Knob-held.html")[0])
        self.assertIn(knob["strays_from_it"]["said"], words)
        self.assertIn("Before: it’s what the other one is held against", words)
        self.assertIsNone(read("Moved"))  # it can't be told how far one strays that stands somewhere else
        self.assertIn("Strays from it, Same outline, Colour apart: they stand in different places in their files", " ".join(self.words("Moved-held.html")[0]))

    def test_the_same_thing_elsewhere_in_its_file_looks_the_same(self):
        words, _, found = self.changed("Plain", "Moved")
        self.assertIn("After looks the same.", words)
        self.assertEqual(found["spots"], [])

    def test_whatever_is_shown_of_versions_can_be_explained_first(self):
        """Some parts find something out by looking at several models at once, and what's settled can only be told after that."""
        pairs = "Plain / Before=Plain.glb", "Plain / After=Plain.glb", "Knob / Before=Knob.glb", "Knob / After=Painted.glb", "Shop / Before=Shop.glb", "Shop / After=Shop turned.glb"
        two, several = ("Before=Plain.glb", "After=Knob.glb"), pairs
        for models, parts in (two, []), (two, ["changed"]), (several, ["crowd"]), (several, ["pairs"]), (several, ["moved"]):
            with self.subTest(parts=parts, models=len(models)):
                told = self.show(*models, *["--parts"] * bool(parts), *parts, "--explain")
                self.assertRegex(told, rf"(?m)^parts: .*\b{parts[0] if parts else 'changed'}\b")
                self.assertNotIn("taking", told)

    def test_a_place_is_shown_by_its_name_and_told_by_explain(self):
        told = self.show("Before=Plain.glb", "After=Knob.glb", "--parts", "halves", "--explain")
        self.assertRegex(told, r"(?m)^places to name: in all of them .*\bred\b.*After: .*\bgreen\b.*--near NAME")
        self.show("Before=Plain.glb", "After=Knob.glb", "-o", "near.html", "--parts", "near", "--near", "green", "--keep")
        words, pictures = self.words("near.html")
        self.assertIn("Nothing here has that name. This is the same place.", " ".join(words))
        self.assertEqual(pictures, ["Before, green close up", "Before, green close up, left half", "After, green close up, right half", "After, green close up"])
        read = [json.loads(file.read_text(encoding="utf-8")) for file in (self.work / "near.show" / "readings").glob("*.json")]
        knob = next(place for one in read if isinstance(one, dict) for place in one["named"] if place["name"] == "green")
        for name, corner in ("low", (0.5, 0.02, 0.67)), ("high", (0.66, 0.18, 0.83)):  # from the middle of its floor, which the knob moved
            foot = next(one["foot"] for one in read if isinstance(one, dict) and any(place["name"] == "green" for place in one["named"]))
            for found, right, off in zip(knob[name], corner, foot):
                self.assertAlmostEqual(found + off, right, places=3)

    def test_something_tiny_far_from_the_middle_is_in_its_own_picture(self):
        """The camera of a picture so small could stand inside the model, with the thing behind it."""
        for view in "front", "20,10":
            with self.subTest(view):
                self.show("Button.glb", "-o", "button.html", "--parts", "near", "--near", "green", "--view", view, "--numbers", "triangles", "--fresh", "--keep")
                picture = max((self.work / "button.show" / "pictures").glob("*.png"), key=lambda file: file.stat().st_mtime)
                told = subprocess.run([sys.executable, KIT / "run.py", HERE / "show" / "seen.py", picture], text=True, capture_output=True, timeout=600).stdout
                green = next(float(line.split()[2]) for line in told.splitlines() if line.startswith("SEEN green"))
                self.assertGreater(green, 0.4, told)

    def test_the_fingers_belong_to_a_hand(self):
        """Each has a bone of its own, and whoever asks for the hand means them too. A long ribbon that's tied to it is another thing."""
        self.show("Hand.glb", "-o", "hand.html", "--near", "hand", "--numbers", "triangles", "--parts", "near", "--keep")
        read = next(json.loads(file.read_text(encoding="utf-8")) for file in (self.work / "hand.show" / "readings").glob("*.json"))
        hand = next(one for one in read["named"] if one["name"] == "hand" and one["kind"] == "bones")
        for found, right in zip([hand["low"][2] + read["foot"][2], hand["high"][2] + read["foot"][2]], (0.8, 1.38)):
            self.assertAlmostEqual(found, right, places=3)
        self.assertEqual(self.words("hand.html")[1], ["Hand, hand close up"])

    def hues(self, picture):
        """How much of a picture each strong colour covers."""
        told = subprocess.run([sys.executable, KIT / "run.py", HERE / "show" / "seen.py", self.work / picture], text=True, capture_output=True, timeout=600).stdout
        return {line.split()[1]: float(line.split()[2]) for line in told.splitlines() if line.startswith("SEEN")}

    def test_every_picture_can_be_a_file_of_its_own_each_as_large_as_asked(self):
        """By the names that the files themselves have for their parts, whatever Blender makes of those."""
        told = self.show("Before=Doll.glb", "After=Doll after.glb", "--near", "Head@front", "head@left@x0.5", "--pictures", "shots", "--dots", "200", "head-front=320", "--look", "white")
        size = lambda name: asking.picture_size(self.work / "shots" / f"{name}.png")
        three = "before", "half-of-each", "after"
        self.assertEqual({file.name for file in (self.work / "shots").iterdir()}, {f"{place}-{one}.png" for place in ("head-front", "head-left-x0-5") for one in three})
        self.assertEqual({size(f"head-front-{one}") for one in three} | {size(f"head-left-x0-5-{one}") for one in three}, {(320, 320), (200, 200)})
        self.assertEqual(size("head-front-after"), (320, 320))
        self.assertFalse(list(self.work.glob("before-after*")) + list(self.work.glob("doll*")), told)  # no page that nobody asked for
        before, both, after = (self.hues(f"shots/head-front-{one}.png") for one in three)
        self.assertGreater(before["red"], 0.5)  # the head alone fills it. With the braid, which hangs on the bone head, it would be a tenth
        self.assertGreater(after["green"], 0.5)
        self.assertAlmostEqual(both["red"], before["red"] / 2, delta=0.03)
        self.assertAlmostEqual(both["green"], after["green"] / 2, delta=0.03)
        # What's called head and not Head is the bone, with the braid on it, which is 2 m long. Half as close as that a picture is 4.7 m wide, and from the side a braid 10 cm wide covers 0.9% of it.
        self.assertAlmostEqual(self.hues("shots/head-left-x0-5-before.png")["yellow"], 0.009, delta=0.004)
        (self.work / "shots" / "head-front-after.png").write_bytes(DOT)  # somebody's own by now
        done = subprocess.run([sys.executable, KIT / "show.py", "Doll.glb", "After=Doll after.glb", "--near", "Head@front", "--pictures", "shots", "--quality", "draft"], text=True, capture_output=True, cwd=self.work, timeout=600)
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("head-front-after.png is there already", done.stderr)
        self.assertEqual((self.work / "shots" / "head-front-after.png").read_bytes(), DOT)

    def test_a_whole_page_comes_apart_too_beside_the_page_itself(self):
        self.show("Shop.glb", "-o", "shop.png", "--pictures", "--dots", "150", "around=90", "--parts", "cover", "around", "--sides", "front", "left", "--wide", "480")
        self.assertTrue((self.work / "shop.png").is_file())
        self.assertEqual({file.name: max(asking.picture_size(file)) for file in (self.work / "shop-pictures").iterdir()}, {"cover.png": 150, "around-front.png": 90, "around-left.png": 90})

    def test_it_says_where_the_paint_ends_before_the_dots_do(self):
        """64 dots lie along each side of this crate, which is a metre wide. Seen from 4° above its front it's cos 4° + sin 4° = 1.067 m tall. Close up a picture holds 1.18 times that, and on a page a little more
        than all of it."""
        for asked, least, most in (("--near", "Crate@front"), 80, 82), (("--parts", "around", "--sides", "front"), 64, 80):
            with self.subTest(asked):
                told = self.show("Crate.glb", *asked, "--pictures", "crate", "--dots", "256")
                many = re.search(r"the paint on it has only about (\d+) dots across that picture", told)
                self.assertTrue(many, told)
                self.assertTrue(least <= int(many[1]) <= most, told)
        self.assertNotIn("the paint on", self.show("Crate.glb", "--near", "Crate@front", "--pictures", "crate", "--dots", "90"))

    def test_a_model_too_large_to_measure_its_paint_keeps_its_places(self):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "compare" / "large.py", self.work / "Crate.glb"], text=True, capture_output=True, timeout=300)
        told = json.loads(next(line for line in done.stdout.splitlines() if line.startswith("LARGE ")).partition(" ")[2])
        self.assertEqual(({one["name"]: one["fine"] for one in told["named"]}, told["painted"]), ({"Crate": None, "white": None}, None))

    def test_parts_that_share_a_name_stay_apart(self):
        """A file can call as many of them as it likes the same. Whoever names one of them, measures them or follows them has to get each."""
        self.assertRegex(self.show("Cart.glb", "--parts", "cover", "--explain"), r"places to name: parts Wheel\* \(4\)")
        self.show("Cart.glb", "-o", "paths.html", "--parts", "paths")  # says why where nothing moves
        self.show("Cart.glb", "--near", "Wheel.002@front", "--pictures", "wheel", "--dots", "100")
        self.assertGreater(self.hues("wheel/wheel-002-front.png")["red"], 0.5)
        told = json.loads(subprocess.run([sys.executable, KIT / "facts", self.work / "Cart.glb", "--pick", "what_each_covers", "--json"], text=True, capture_output=True, timeout=300).stdout)
        self.assertEqual(told["models"][0]["known"]["what_each_covers"]["value"], 0.25)  # every wheel wears a paint of its own, and two of those have one name

    def test_the_two_pictures_of_one_change_have_the_same_number(self):
        self.show("Before=Plain.glb", "After=Knob.glb", "--parts", "changed", "--pictures", "changes", "--dots", "100", "--keep")
        names = {file.stem for file in (self.work / "changes").iterdir()}
        many = len(next(one for one in self.found("before-after") if isinstance(one, dict))["spots"])
        self.assertGreater(many, 0)
        self.assertEqual({name for name in names if re.match(r"changed-\d", name)}, {f"changed-{i + 1}-{which}" for i in range(many) for which in ("before", "after")})
        self.assertTrue(all(name.endswith("-after") for name in names if not re.match(r"changed-\d", name)), names)  # from two sides, lit up

    def test_the_pictures_of_another_model_stay_and_nothing_is_told_or_kept_that_nobody_asked_for(self):
        (self.work / "Plain.png").write_bytes(DOT)  # somebody's own, where a page would go
        told = self.show("Plain.glb", "--near", "red", "--pictures", "shared", "--dots", "100", "--keep")
        self.assertNotIn("the page goes to", told)
        kept = json.loads((self.work / "Plain.show" / asking.KEPT).read_text(encoding="utf-8"))
        self.assertNotIn("parts", kept)
        was = (self.work / "shared" / "red.png").read_bytes()
        self.show("Plain.glb", "--near", "red", "--pictures", "shared", "--dots", "80")  # its own can be replaced
        self.assertNotEqual((self.work / "shared" / "red.png").read_bytes(), was)
        was = (self.work / "shared" / "red.png").read_bytes()
        done = subprocess.run([sys.executable, KIT / "show.py", "Knob.glb", "--near", "red", "--pictures", "shared", "--quality", "draft"], text=True, capture_output=True, cwd=self.work, timeout=600)
        self.assertEqual((done.returncode, (self.work / "shared" / "red.png").read_bytes() == was), (1, True), done.stdout)
        self.assertRegex(done.stderr, "it belongs to another page, so it stays. Name another folder with --pictures")

    def test_a_page_beside_them_changes_nothing_about_close_ups(self):
        self.show("Shop.glb", "-o", "red.png", "--near", "red", "--pictures", "red-ones", "--dots", "100", "--wide", "480")
        self.assertEqual([file.name for file in (self.work / "red-ones").iterdir()], ["red.png"])

    def test_no_picture_takes_the_place_of_the_page_or_of_something_that_was_read(self):
        """Not even one that these commands made themselves and may replace otherwise."""
        fails = lambda *args: subprocess.run([sys.executable, KIT / "show.py", "Shop.glb", "--parts", "around", "--sides", "front", "--pictures", "apart", *args, "--quality", "draft"], text=True, capture_output=True, cwd=self.work, timeout=600)
        done = fails("-o", "apart/around-front.png")
        self.assertEqual((done.returncode, (self.work / "apart").exists()), (1, False), done.stdout)
        self.assertIn("would be the page and one of its pictures at once", done.stderr)
        self.show("Shop.glb", "-o", "apart/around-front.png", "--parts", "cover", "--wide", "240")
        drawn = (self.work / "apart" / "around-front.png").read_bytes()
        done = fails("--match", "apart/around-front.png")
        self.assertEqual((done.returncode, (self.work / "apart" / "around-front.png").read_bytes() == drawn), (1, True), done.stdout)
        self.assertIn("is a file this reads", done.stderr)

    def test_numbers_of_your_own_are_for_all_models_or_for_each(self):
        self.show("One=Plain.glb", "Two=Knob.glb", "-o", "own.html", "--parts", "numbers", "--fact", "Studio=North", "Cost=$2.76", "--fact", "Cost=$16.81", "--keep")
        kept = json.loads((self.work / "own.show" / asking.KEPT).read_text(encoding="utf-8"))
        self.assertEqual([one["facts"] for one in kept["models"]], [{"Studio": "North", "Cost": "$2.76"}, {"Studio": "North", "Cost": "$16.81"}])
        words = self.words("own.html")[0]
        for word in "Cost", "$2.76", "$16.81", "Studio":
            self.assertIn(word, words)

    def test_a_collection_comes_as_a_picture_and_for_a_browser_with_each_model_photographed_once(self):
        told = self.show("many", "-o", "many.png", "many.html", "--title", "Things")
        words, _ = self.words("many.html")
        for i in range(18):
            self.assertIn(f"Thing {i:02}", words)
        self.assertEqual((self.work / "many.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        taken = [int(many) for many in re.findall(r"taking (\d+) picture", told)]
        self.assertLessEqual(taken[0], 2 * 18, told)  # itself and the shade it throws

    def test_what_was_built_facing_another_way_is_turned(self):
        self.show("Shop / One=Shop.glb", "Shop / Two=Shop turned.glb", "Knob / One=Knob.glb", "Knob / Two=Knob.glb", "-o", "pairs.html", "--parts", "pairs", "--numbers", "triangles", "--keep")
        self.assertEqual(sorted(one for one in self.found("pairs") if isinstance(one, list)), [[0, 0], [0, 90]])  # its door was to the side
        self.assertIn("What was built facing another way is turned.", " ".join(self.words("pairs.html")[0]))

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_both_halves_are_the_models_themselves(self):
        self.show("Before=Plain.glb", "After=Knob.glb", "-o", "halves.html", "--parts", "halves", "numbers", "--numbers", "triangles")
        watched(self.work / "halves.html")
        with open(self.work / "halves.html", "a", encoding="utf-8") as page:  # the browser's clock runs ahead of its work, so something has to hold it up
            page.write("<script>setInterval(() => { let k = 0; for (let i = 0; i < 6e7; i++) k += i; window.k = k; document.title = wrong.join() || 'nothing wrong'; }, 100)</script>")
        with tempfile.TemporaryDirectory() as mine:
            done = subprocess.run([BROWSER, "--headless", "--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", f"--user-data-dir={mine}", "--window-size=1200,900",
                                   "--virtual-time-budget=20000", "--dump-dom", (self.work / "halves.html").as_uri()], text=True, capture_output=True, timeout=300)
        cut = re.findall(r'<canvas[^>]*clip-path: inset\(([^)]*)\)', done.stdout)
        self.assertEqual(len(cut), 2, done.stderr[-2000:])
        self.assertTrue(cut[0].endswith(("0px 0px", "0 0")) and not cut[1].endswith(("0px 0px", "0 0")), cut)  # one loses its right side and the other its left
        self.assertEqual(re.findall(r"<button[^>]*>([^<]*)</button>", done.stdout)[:4], ["Before", "Half and half", "After", "Blink"])
        self.assertIn("<title>nothing wrong</title>", done.stdout)


class Sections(unittest.TestCase):
    """Millimetres in one world frame, even when something disappears."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def box(self, name, half, centre=0):
        # OBJ is Y up. A second box is far enough away to change both framing and choice of cut.
        vertices = [(centre + x * half, y * half, z * half) for x, y, z in itertools.product((-1, 1), repeat=3)]
        return f"o {name}\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in vertices) + (
            "f -8 -7 -5 -6\nf -4 -2 -1 -3\nf -8 -4 -3 -7\nf -6 -5 -1 -2\nf -8 -6 -2 -4\nf -7 -3 -1 -5\n"
        )

    def cut(self, *args, fails=False):
        done = subprocess.run([sys.executable, KIT / "cuts.py", *args], cwd=self.work, text=True, capture_output=True, timeout=600)
        self.assertEqual(bool(done.returncode), fails, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def seen(self, picture):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "compare" / "sections.py", self.work / picture], text=True, capture_output=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return json.loads(re.search(r"SEEN (.*)", done.stdout)[1])

    def test_first_and_only_measure_the_requested_side_of_the_boundary(self):
        for name, x, y in (("base", 0, 1), ("edit", .003, 1), ("last", .003, 1.007)):
            (self.work / f"{name}.obj").write_text(self.box("tab", .01, x) + self.box("body", .01, y), encoding="utf-8")
        files = "base.obj", "edit.obj", "last.obj"
        ball = "0", "0", "0", "25"
        said = self.cut(*files, "--first", "--within", *ball, "--stats", "gap")
        gaps = re.findall(r"3D gap (\S+) mm", said)
        self.assertEqual(len(gaps), 2)
        for gap in gaps:
            self.assertAlmostEqual(float(gap), 3, delta=.001)
        self.assertIn("Base", said.split("3D gap")[-1])
        self.assertIn("outside: 0 places", self.cut(*files[:2], "--only", *ball, "--stats"))
        said = self.cut(*files, "--only", *ball, "--above", ".1", "--stats", fails=True)
        self.assertIn("outside: 0 places", said)
        peak = re.search(r"peak (\S+) mm at \(([^,]+)", said)
        self.assertAlmostEqual(float(peak[1]), 7, delta=.001)
        self.assertGreater(float(peak[2]), 980)
        self.assertIn("outside: 0 places", self.cut(*files[1:], "--only", *ball, "--above", "8", "--stats"))
        # A step that changed nothing is there as well.
        (self.work / "same.obj").write_bytes((self.work / "base.obj").read_bytes())
        said = self.cut("base.obj", "edit.obj", "same.obj", "--first", "--stats", "places")
        self.assertEqual([int(many) for many in re.findall(r"places: (\d+)", said)], [1, 0], said)
        self.assertFalse(list(self.work.glob("*.png")))

    def test_tiny_sphere_and_a_missing_step(self):
        # Far smaller than the spacing on a broad face. Only the original face reaches the sphere.
        for name, x in (("a", 0), ("b", .002), ("c", .003), ("d", 0)):
            (self.work / f"{name}.obj").write_text(self.box("block", .1, x), encoding="utf-8")
        said = self.cut("a.obj", "b.obj", "c.obj", "d.obj", "--within", "100", "11", "12", ".001", "--stats", "gap")
        self.assertIn("neither has a surface", said)
        self.assertEqual([round(float(n), 3) for n in re.findall(r"3D gap (\S+) mm", said)], [2, 3])

    def test_a_gap_is_never_measured_through_solid(self):
        # A plate 10 mm thick between two blocks of one clip: a large one 12 mm below it and a small one 1.5 mm above. Beside the small one the nearest way to it from the plate's underside leads through the plate.
        def block(low, high, half):  # OBJ is Y up
            places = [(x * half, y, z * half) for x in (-1, 1) for y in (low, high) for z in (-1, 1)]
            return "".join(f"v {x} {y} {z}\n" for x, y, z in places) + "f -8 -7 -5 -6\nf -4 -2 -1 -3\nf -8 -4 -3 -7\nf -6 -5 -1 -2\nf -8 -6 -2 -4\nf -7 -3 -1 -5\n"

        for small, hidden in ("", False), (block(.0115, .02, .01), True):
            (self.work / "clip.obj").write_text(f"o plate\n{block(0, .01, .05)}o clip\n{block(-.03, -.012, .05)}{small}", encoding="utf-8")
            said = self.cut("clip.obj", "--between", "plate", "clip", "--plane", "z", "--stats")
            self.assertEqual("lines left out" in said, hidden, said)
            self.assertAlmostEqual(float(re.search(r"largest gap (\S+) mm", said)[1]), 12, delta=.01)
        for odd in ("--places", "5"), ("--count", "4"), ("--all-places",):
            self.assertIn("--between takes one file", self.cut("clip.obj", "--between", "plate", "clip", *odd, fails=True))

    def test_slant_and_open_surfaces(self):
        # Parallel sheets separated by 10 mm vertically, so 10/sqrt(2) mm along their normal.
        obj = ""
        for name, high in (("small", 0), ("large", .01)):
            size = .1 if high else .05
            obj += f"o {name}\n" + "".join(f"v {x} {x + high} {z}\n" for x, z in ((-size, -size), (size, -size), (size, size), (-size, size))) + "f -4 -3 -2 -1\n"
        (self.work / "layers.obj").write_text(obj, encoding="utf-8")
        said = self.cut("layers.obj", "--between", "small", "large", "--plane", "z", "--stats")
        self.assertAlmostEqual(float(re.search(r"largest gap (\S+) mm", said)[1]), 10 / math.sqrt(2), delta=.001)
        self.assertEqual(said.count("No inside measured"), 2)
        self.assertNotIn("deepest inside 0", said)

    def test_touching_separated_and_buried_boxes(self):
        for x, gap, depth in ((.03, 0, 0), (.041, 11, 0), (0, 0, 10)):
            (self.work / "fit.obj").write_text(self.box("outer", .02) + self.box("inner", .01, x), encoding="utf-8")
            said = self.cut("fit.obj", "--between", "inner", "outer", "--plane", "x", "--stats")
            self.assertAlmostEqual(float(re.search(r"largest gap (\S+) mm", said)[1]), gap, delta=.001)
            self.assertAlmostEqual(float(re.search(r"deepest inside (\S+) mm", said)[1]), depth, delta=.001)
            self.assertIn("contact 100%" if x == .03 else "contact 0%", said)

        (self.work / "far.obj").write_text(self.box("one", .01, 5) + self.box("two", .01, 5.02), encoding="utf-8")
        self.assertIn("contact 100%", self.cut("far.obj", "--between", "one", "two", "--stats"))
        self.assertIn("nothing matches --between", self.cut("far.obj", "--between", "one", "typo", "--stats", fails=True))

    def test_ball_in_plate_and_sheet_bridging_a_recess(self):
        said = self.cut(str(HERE / "compare" / "fit.py"), "--between", "Ball", "Plate", "--ground", "--stats")
        depth = re.search(r"deepest inside (\S+) mm at \(([^)]+)\)", said)
        self.assertAlmostEqual(float(depth[1]), 2, delta=.01)
        self.assertLess(math.dist(tuple(map(float, depth[2].split(","))), (0, 0, -2)), .01)
        said = self.cut(str(HERE / "compare" / "fit.py"), "--between", "Sheet", "Tray", "--stats")
        gap = re.search(r"largest gap (\S+) mm at \(([^)]+)\)", said)
        self.assertAlmostEqual(float(gap[1]), 4, delta=.001)
        x, y, z = map(float, gap[2].split(","))
        self.assertLess(max(abs(x - 100), abs(y)), 6.01)
        self.assertAlmostEqual(z, 0, delta=.001)
        self.assertIn("deepest inside 0 mm", said)
        self.assertRegex(said, r"contact 7[45][.\d]*%")

    def test_how_two_parts_meet_as_a_picture(self):
        # A ball sunk 2 mm into a plate does both, and a sheet over a recess only gapes, over a quarter of its surface, and rests on the rest.
        fit = str(HERE / "compare" / "fit.py")
        self.cut(fit, "--between", "Ball", "Plate", "--ground", "-o", "ball.png")
        self.cut(fit, "--between", "Sheet", "Tray", "--bare", "-o", "sheet.png")
        ball, sheet = self.seen("ball.png"), self.seen("sheet.png")
        self.assertGreater(ball["new"][0], 1000)
        self.assertEqual(sheet["new"][0], 0)
        self.assertGreater(sheet["gone"][0], 1000)
        self.assertGreater(sheet["kept"][0], 2.9 * sheet["gone"][0])
        self.assertLess(sheet["size"][1], self.seen("ball.png")["size"][1])

    def test_what_stayed_what_is_new_and_what_is_gone_in_either_direction(self):
        for name, half in (("big", .5), ("small", .25)):
            (self.work / f"{name}.obj").write_text(self.box("body", half), encoding="utf-8")
        said = self.cut("Before=big.obj", "small.obj", "--plane", "y=0", "--bare", "--places", "0")
        # The farthest corners are 250 mm away along each of three axes.
        self.assertIn("largest sampled 3D gap 433.013 mm", said)
        self.assertIn("Before: spans 1000, 1000 mm", said)
        self.assertIn("Small: spans 500, 500 mm", said)
        shrunk = self.seen("small.cuts.png")
        self.cut("small.obj", "After=big.obj", "--plane", "y=0", "--bare", "--places", "0")
        grown = self.seen("big.cuts.png")
        # Half as wide and half as high is a quarter of the cut, so three quarters go, or come back.
        for found, much, none in ((shrunk, "gone", "new"), (grown, "new", "gone")):
            self.assertAlmostEqual(found[much][0] / found["kept"][0], 3, delta=.1)
            self.assertEqual(found[none][0], 0)

    def test_a_move_is_drawn_on_the_side_that_it_went_to(self):
        for name, centre in (("left", 0), ("right", .5)):
            (self.work / f"{name}.obj").write_text(self.box("body", .5, centre), encoding="utf-8")
        self.cut("left.obj", "right.obj", "--plane", "y=0", "--bare", "--places", "0")
        found = self.seen("right.cuts.png")
        self.assertAlmostEqual(found["new"][0] / found["gone"][0], 1, delta=.05)
        self.assertAlmostEqual(found["new"][0] / found["kept"][0], 1, delta=.05)
        self.assertLess(found["gone"][1] + .2, found["kept"][1])
        self.assertLess(found["kept"][1] + .2, found["new"][1])

    def test_a_small_change_is_large_enough_to_see(self):
        for name, centre in (("left", 0), ("right", .001)):
            (self.work / f"{name}.obj").write_text(self.box("body", 1, centre), encoding="utf-8")
        said = self.cut("left.obj", "right.obj", "--bare", "--places", "1")
        self.assertAlmostEqual(float(re.search(r"gap ([^ ]+) mm", said)[1]), 1, places=3)
        self.assertNotIn("outside this cut", said)
        # One mm of two metres is under a dot of the whole cut. Up close it's a broad band.
        found = self.seen("right.cuts.png")
        self.assertGreater(found["new"][0] + found["gone"][0], .01 * found["size"][0] * found["size"][1])

    def test_what_a_drawing_is_read_by(self):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "compare" / "marks.py"], text=True, capture_output=True, timeout=600)
        self.assertIn("MARKS", done.stdout, done.stdout + done.stderr)

    def test_three_versions_and_what_only_the_last_one_has(self):
        for name, text in dict(start=self.box("body", .5), added=self.box("body", .5) + self.box("button", .1, 1), removed=self.box("body", .5)).items():
            (self.work / f"{name}.obj").write_text(text, encoding="utf-8")
        told = self.cut("start.obj", "added.obj", "removed.obj", "--bare", "--places", "1")
        self.assertIn("places: 1, from Added to Removed,", told)
        found = self.seen("removed.cuts.png")  # what came in the one step and went in the other
        self.assertGreater(found["new"][0], 1000)
        self.assertGreater(found["gone"][0], 1000)
        # The largest change is between the first two, and the plane only goes through the last.
        (self.work / "far.obj").write_text(self.box("body", .5, 5), encoding="utf-8")
        (self.work / "farther.obj").write_text(self.box("body", .5, 5.25), encoding="utf-8")
        told = self.cut("start.obj", "far.obj", "farther.obj", "--plane", "x=5600", "--stats", "crossings")
        self.assertIn("  Farther, between them (mm): 1000", told)
        self.assertNotIn("Far, ", told)
        # Both ends of a gap are in its close-up, however long it is. Here the large cut only shows what's gone.
        self.cut("start.obj", "far.obj", "--bare", "--places", "1")
        self.assertGreater(self.seen("far.cuts.png")["new"][0], 1000)

    def test_a_line_that_only_crosses_the_frame_and_a_picture_of_somebody_else(self):
        for name, shift in ("before", 0), ("after", .004):
            (self.work / f"{name}.obj").write_text(f"v -2 {shift} 2\nv 2 {shift} 2\nv 0 {shift} -2\nf 1 2 3\n", encoding="utf-8")
        picture = self.work / "after.cuts.png"
        picture.write_bytes(b"somebody drew this")
        args = "before.obj", "after.obj", "--plane", "y", "--mark", "0", "0", "0", "--radius", "20", "--bare", "--places", "0"
        self.assertIn("stays", self.cut(*args, fails=True))
        self.assertEqual(picture.read_bytes(), b"somebody drew this")
        self.cut(*args, "-o", "ours.png")
        found = self.seen("ours.png")
        self.assertGreater(found["newline"][0], 500)
        self.assertGreater(found["goneline"][0], 500)

    def test_the_same_shape_in_other_triangles_and_one_face_left_out(self):
        rim = [(.1 * math.cos(i * math.tau / 48), .1 * math.sin(i * math.tau / 48)) for i in range(48)]
        corners = [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]
        points = "".join(f"v {x} {y} 0\n" for x, y in corners + rim)

        def plate(turn):  # a square with a hole in it. Each corner has a fan to a quarter of the rim, which starts somewhere else in the other version
            faces = []
            for k in range(4):
                first = 24 + 12 * k + turn
                near = [5 + (first + i) % 48 for i in range(13)]
                faces += [(k + 1, near[i + 1], near[i]) for i in range(12)]
                faces.append((k + 1, (k + 1) % 4 + 1, near[12]))
            return points + "".join("f {} {} {}\n".format(*one) for one in faces)

        for name, turn in ("one", 0), ("other", 5):
            (self.work / f"{name}.obj").write_text(plate(turn), encoding="utf-8")
        told = self.cut("one.obj", "other.obj", "--stats", "gap", "area", "places")
        self.assertNotIn("places:", told)
        self.assertEqual(told.count("about 0 mm²"), 2, told)
        # A box without one of its sides is still a box, and its cut is still solid.
        whole = self.box("crate", .5)
        (self.work / "shut.obj").write_text(whole, encoding="utf-8")
        (self.work / "ajar.obj").write_text(whole.rstrip("\n").rpartition("\n")[0] + "\n", encoding="utf-8")
        told = self.cut("shut.obj", "ajar.obj", "--places", "0", "--bare")
        self.assertIn("Ajar isn't closed on a cut", told)
        found = self.seen("ajar.cuts.png")
        self.assertGreater(found["kept"][0], 20 * max(found["gone"][0], 1))
        # One that's open in both versions is hollow, and stays that.
        (self.work / "wider.obj").write_text((self.work / "ajar.obj").read_text(encoding="utf-8").replace("v 0.5", "v 0.6"), encoding="utf-8")
        self.assertNotIn("isn't closed", self.cut("ajar.obj", "wider.obj", "--plane", "z=0", "--places", "0", "--bare"))
        self.assertEqual(self.seen("wider.cuts.png")["kept"][0], 0)

    def test_numbers_alone_and_only_those_asked_for(self):
        (self.work / "big.obj").write_text(self.box("body", .5), encoding="utf-8")
        (self.work / "small.obj").write_text(self.box("body", .25), encoding="utf-8")
        every = self.cut("big.obj", "small.obj", "--stats")
        gap = self.cut("big.obj", "small.obj", "--stats", "gap")
        self.assertIn("places: ", every)
        self.assertIn("through the cross", every)
        self.assertIn("433.013 mm", gap)
        self.assertNotIn("places: ", gap)
        self.assertNotIn("through the cross", gap)
        self.assertEqual(sorted(one.name for one in self.work.iterdir()), ["big.obj", "small.obj"])

    def test_one_model_by_itself_and_what_it_was_photographed_on(self):
        made = subprocess.run([sys.executable, KIT / "run.py", HERE / "compare" / "staged.py", self.work / "thing.blend"], text=True, capture_output=True, timeout=600)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        said = self.cut("thing.blend")
        self.assertIn("left out Floor", said)
        self.assertIn("Thing: spans 200, 200 mm", said)
        kept = self.cut("thing.blend", "--all", "--stats", "spans")
        self.assertIn("Thing: spans 18000, 200 mm", kept)
        self.assertNotIn("left out", kept)
        found = self.seen("thing.cuts.png")
        self.assertGreater(found["kept"][0], 1000)
        self.assertEqual(found["new"][0] + found["gone"][0], 0)

    def test_versions_that_are_only_scripts(self):
        for name, half in ("first", 0.1), ("second", 0.125):
            (self.work / f"{name}.py").write_text(f"import bpy\nbpy.ops.mesh.primitive_cube_add(size={half * 2})\n", encoding="utf-8")
        said = self.cut("first.py", "second.py", "--plane", "y=0", "--stats", "gap", "spans")
        self.assertAlmostEqual(float(re.search(r"gap ([^ ]+) mm", said)[1]), 25 * math.sqrt(3), delta=0.01)
        self.assertIn("First: spans 200, 200 mm", said)
        self.assertIn("Second: spans 250, 250 mm", said)

    def test_every_step_maps_the_parts_that_moved_and_counts_their_area_once_per_side(self):
        # Three flat squares facing front, 100, 50 and 25 mm across. Even the biggest move
        # leaves each closer to its own old place than to any of the other squares.
        def sheets(offsets):
            obj = ""
            for x, size, shift in zip((-.6, 0, .6), (.1, .05, .025), offsets):
                for dx, dy in ((0, 0), (size, 0), (size, size), (0, size)):
                    obj += f"v {x + dx} {dy} {shift}\n"
                obj += "f -4 -3 -2 -1\n"
            return obj

        for name, moves in (("A", (0, 0, 0)), ("B", (.0005, 0, 0)), ("C", (.0005, .01, .002))):
            (self.work / f"{name}.obj").write_text(sheets(moves), encoding="utf-8")
        said = self.cut("A.obj", "B.obj", "C.obj", "--above", ".1", "--plane", "z=10")
        areas = re.findall(r"above 0.1 mm: about (\S+) mm²", said)
        self.assertEqual(list(map(float, areas)), [10000, 10000, 3125, 3125], said)
        places = re.findall(r"peak (\S+) mm at .*about (\S+), (\S+) mm²", said)
        self.assertEqual(len(places), 3, said)
        for found, gap, area in zip(places, (.5, 10, 2), (10000, 2500, 625)):
            for actual, expected in zip(found, (gap, area, area)):
                self.assertAlmostEqual(float(actual), expected, delta=.01)
        # A chapter for the step that isn't the cut's makes the sheet taller.
        three = self.seen("C.cuts.png")["size"]
        self.cut("B.obj", "C.obj", "--above", ".1", "--plane", "z=10", "-o", "two.png")
        self.assertGreater(three[1], 1.3 * self.seen("two.png")["size"][1])
        high = self.cut("A.obj", "C.obj", "--above", "3", "--plane", "z=10", "-o", "large.png")
        self.assertEqual(high.count("above 3 mm: about 2500 mm²"), 2, high)
        self.assertIn("places: 1,", high)

    def test_unchanged_versions_and_more_places_than_fit_on_a_sheet(self):
        for name, shift in (("start", 0), ("end", .001)):
            squares = "".join(f"v {i} 0 {shift}\nv {i+.1} 0 {shift}\nv {i+.1} .1 {shift}\nv {i} .1 {shift}\nf -4 -3 -2 -1\n" for i in range(25))
            (self.work / f"{name}.obj").write_text(squares, encoding="utf-8")
        same = self.cut("start.obj", "start.obj")
        self.assertIn("largest sampled 3D gap 0 mm", same)
        self.assertEqual(same.count("about 0 mm²"), 2)
        moved = self.cut("start.obj", "end.obj", "--plane", "z=50", "--all-places")
        self.assertIn("places: 25,", moved)
        self.assertIn("25. peak ", moved)
        self.assertNotIn("more places", moved)

    def test_a_hole_between_the_corners_of_a_flat_sheet(self):
        square = "v -1 0 -1\nv 1 0 -1\nv 1 0 1\nv -1 0 1\n"
        (self.work / "whole.obj").write_text(square + "f 1 2 3 4\n", encoding="utf-8")
        rim = "v -.25 0 -.25\nv .25 0 -.25\nv .25 0 .25\nv -.25 0 .25\n"
        (self.work / "open.obj").write_text(square + rim + "f 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8\n", encoding="utf-8")
        said = self.cut("whole.obj", "open.obj")
        gap = float(re.search(r"gap ([^ ]+) mm", said)[1])
        self.assertTrue(230 < gap <= 250.001, said)
        self.assertNotIn("outside this cut", said)

    def test_level_cut_through_a_hollow(self):
        (self.work / "shell.obj").write_text(self.box("outside", .5) + self.box("inside", .499), encoding="utf-8")
        said = self.cut("shell.obj", "--plane", "z=45")
        self.assertAlmostEqual(float(re.search(r"cross \([^,]+, [^,]+, ([^)]+)", said)[1]), 45, places=4)
        intervals = re.findall(r"between them \(mm\): (.*)", said)
        self.assertEqual(len(intervals), 2, said)
        for line in intervals:
            wall, hollow, other = map(float, line.split(","))
            self.assertAlmostEqual(wall, 1, places=4)
            self.assertAlmostEqual(hollow, 998, places=4)
            self.assertAlmostEqual(other, 1, places=4)

    def test_a_row_of_cuts_along_a_part_and_along_a_way(self):
        # A beam of 1000 by 200 by 200 mm that the other version makes wider towards its end: 20 mm on every side there, and nothing at its start.
        for name, more in ("plain", 0), ("wider", .02):
            ends = [(x, y * (.1 + more * x), z * (.1 + more * x)) for x, y, z in itertools.product((0, 1), (-1, 1), (-1, 1))]
            (self.work / f"{name}.obj").write_text("o beam\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in ends) + "".join(self.box("x", 1).splitlines(True)[9:]) + self.box("knob", .05, -1), encoding="utf-8")
        told = self.cut("plain.obj", "wider.obj", "--along", "beam", "--count", "5", "--bare")
        rows = [tuple(map(float, one)) for one in re.findall(r"^  \d\. (\S+) mm along, at \((\S+), \S+, \S+\): (\S+) mm apart", told, re.M)]
        self.assertEqual(len(rows), 5, told)
        for (gone, x, apart), expected in zip(rows, (100, 300, 500, 700, 900)):
            self.assertAlmostEqual(gone, expected, delta=.5)
            self.assertAlmostEqual(x, expected, delta=.5)
            self.assertAlmostEqual(apart, math.sqrt(2) * .02 * expected, delta=.1)  # from corner to corner
        found = self.seen("wider.cuts.png")
        self.assertGreater(found["new"][0], 1000)
        self.assertLess(found["gone"][0], 50)
        # Round a corner, straight across each leg of it. Only numbers, so no picture.
        told = self.cut("wider.obj", "--along=0,0,0 400,0,0 400,0,400", "--count", "4", "--stats", "along")
        self.assertEqual([tuple(round(float(at)) + 0 for at in one) for one in re.findall(r"at \((\S+), (\S+), (\S+)\)", told)], [(100, 0, 0), (300, 0, 0), (400, 0, 100), (400, 0, 300)], told)
        self.assertEqual(len(list(self.work.glob("*.png"))), 1)
        before = (self.work / "wider.cuts.png").read_bytes()
        for args, why in (("--along", "lid"), "lid"), (("--along", "1,2,3"), "two or more"), (("--along", "beam", "--plane", "x"), "leave out"), (("--along", "0,0,9000 0,0,9900"), "no edge of the model"):
            self.assertIn(why, self.cut("plain.obj", "wider.obj", *args, fails=True))
        self.assertEqual((self.work / "wider.cuts.png").read_bytes(), before)

    def test_a_cut_measures_what_it_draws_and_says_what_it_cannot(self):
        # Two sheets, one 10 mm above the other and both rising by 45 degrees. In space they're 7.07 mm apart, and on a cut across X 10.
        for name, high in ("low", 0), ("high", .01):
            (self.work / f"{name}.obj").write_text("o sheet\n" + "".join(f"v {x} {x + high} {z}\n" for x, z in ((-.1, -.1), (.1, -.1), (.1, .1), (-.1, .1))) + "f 1 2 3 4\n", encoding="utf-8")
        told = self.cut("low.obj", "high.obj", "--along=-50,0,0 50,0,0", "--count", "3", "--radius", "50", "--stats", "along")
        self.assertEqual([round(float(far), 3) for far in re.findall(r": (\S+) mm apart", told)], [10, 10, 10], told)
        # A beam of 1000 by 200 by 200 mm that gets 50 mm wider on either side, and then another 20.
        for name, half in ("a", .1), ("b", .15), ("c", .17):
            places = [(x, .1 * y, half * z) for x, y, z in itertools.product((0, 1), (-1, 1), (-1, 1))]
            (self.work / f"{name}.obj").write_text("o beam\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in places) + "".join(self.box("x", 1).splitlines(True)[9:]), encoding="utf-8")
        told = self.cut("a.obj", "b.obj", "c.obj", "--along=-500,0,0 1500,0,0", "--count", "4", "--radius", "200", "--above", "30")
        self.assertEqual(re.findall(r"along, at \(\S+, \S+, \S+\): ([a-z]+ [a-z]+ [a-z]+|\S+ mm)", told), ["neither is here", "50 mm", "50 mm", "neither is here", "neither is here", "20 mm", "20 mm", "neither is here"], told)
        told = self.cut("a.obj", "b.obj", "c.obj", "--along", "beam", "--count", "2", "-o", "both.png")
        self.assertEqual(re.findall(r": (\S+) mm apart", told), ["50", "50", "20", "20"], told)
        self.assertIn("no edge in this frame", self.cut("a.obj", "b.obj", "--along", "beam", "--count", "2", "--radius", "90", fails=True))
        self.cut("a.obj", "--along", "beam", "--count", "2", "-o", "alone.png")  # a model by itself has a sheet too
        self.assertEqual({name: self.seen(name)["new"][0] > 1000 for name in ("both.png", "alone.png")}, {"both.png": True, "alone.png": False})

    def test_part_and_slant_and_a_miss_that_leaves_the_picture_alone(self):
        (self.work / "assembly.obj").write_text(self.box("body", 1) + self.box("pin", .125, 10), encoding="utf-8")
        said = self.cut("assembly.obj", "--part", "pin")
        self.assertIn("cross (10000, 0, 0)", said)
        self.assertIn("between them (mm): 250", said)
        said = self.cut("assembly.obj", "--plane", "1,0,1", "--mark", "10000", "0", "0", "--radius", "200", "-o", "detail.png")
        self.assertIn("between them (mm): 353.5534", said)
        picture = self.work / "detail.png"
        before = picture.read_bytes()
        missed = self.cut("assembly.obj", "same=assembly.obj", "--plane", "z=2000", "-o", "detail.png", fails=True)
        self.assertIn("misses", missed)
        self.assertIn("largest sampled 3D gap 0 mm", missed)
        self.assertEqual(picture.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
