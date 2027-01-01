"""The pictures of the stages of making a model: what can be asked for, how they're laid out, and that each shows what it says, on models whose every surface is known."""
import html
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

HERE = Path(__file__).resolve().parent / "stages"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
sys.path[:0] = str(KIT), str(HERE.with_name("show")), str(HERE.with_name("looks"))

import asking  # noqa: E402
import facts  # noqa: E402
from figures import every  # noqa: E402
from figures import growing, swept, way  # noqa: E402
import joined  # noqa: E402
from checks import laid  # noqa: E402
import laying  # noqa: E402
import looks  # noqa: E402
import made  # noqa: E402
from paper import Page, web  # noqa: E402
from photo import Scene, Shot, bounds, coats, drawing  # noqa: E402

NARROW = asking.WINDOWS[1][0]
BROWSER = os.environ.get("BROWSER") or next(filter(None, map(shutil.which, ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"))), None)
PARTS = {  # every part of these stages, and what it has to be a part of
    "blocks": "blocking", "apart": "modelling", "forms": "sculpting", "mesh": "retopology", "unwrap": "uv", "bake": "baking", "maps": "texturing", "materials": "material", "paint": "colour",
    "roughness": "roughness", "metal": "metal", "normal": "normal", "occlusion": "ambient_occlusion", "opacity": "opacity", "glow": "glow", "skeleton": "rigging", "weights": "skinning",
    "paths": "animation", "lamps": "lighting", "shadows": "shadows", "mirror": "reflections", "rays": "ray_tracing", "lenses": "camera", "noise": "rendering", "exposure": "grading", "levels": "lods",
    "bumper": "collision", "standing": "placing", "draws": "performance", "faults": "testing", "sheets": "hair", "height": "height", "expressions": "faces", "filling": "export", "hours": "making",
}


def model(name, size, **more):
    """One as it is after it was read: a box of that size with everything any part could ask for."""
    wide, deep, tall = size
    box = [(x * wide / 2, y * deep / 2, z * tall) for x in (-1, 1) for y in (-1, 1) for z in (0, 1)]
    clip = dict(name="Walk", seconds=1.4, outline=box, along=[k / 24 for k in range(25)], moves=0.4, closes=True, most=0.4)
    pictures = {coat: [f"{coat}.png", 1024, 1024] for coat in ("flat", "relief", "rough", "metal", "occlusion", "height", "glow", "solid")}
    joints = [dict(name=f"joint {i}", at=[0, 0, tall * i / 9], to=[[wide / 3, 0, tall * i / 9]], parent=i - 1, moves=0.1) for i in range(9)]
    told = dict(
        file=f"{name}.glb", size=size, foot=(0.0, 0.0, 0.0), reach=math.dist((0, 0, 0), size), outline=box, body=made.sides(size), triangles=12345, bones=9, missing=[], beside=[], clips=[clip], colours=[("#8a3a1e", 0.6), ("#4a3a30", 0.4)],
        pictured=[], facts=[], pieces=dict(many=12, much=0.7, outline=[tuple(1.6 * v for v in point) for point in box]),
        closeup=[dict(name="face", at=[0, -deep / 2, tall * 0.9], reach=tall * 0.1, toward=[0, -1, 0], front=0.0), dict(name="detail 1", at=[0, deep / 2, tall / 2], reach=tall * 0.1, toward=[0, 1, 0], front=0.0)],
        maps=dict(materials=[dict(name="Wood", share=0.7, pictures=pictures), dict(name="Iron", share=0.3, pictures={})], seams=40,
                  has=dict.fromkeys(("rough", "metal", "glow", "solid", "relief", "occlusion", "height", "sheets"), True) | dict(drawn=False)),
        nearby=dict(lighter=[dict(file=f"{name}_lod{i}.glb", triangles=12345 // 2**i, off=tall * 4**i, dots=935 / (tall * 4**i)) for i in (1, 2)], collision=dict(file=f"{name}_collision.glb", triangles=12)),
        screens=["AgX", "ACES 2.0", "Standard"], blocks=[1, 3, 4, 6, 8, 10, 12, 14, 16], lamps=[], faces=dict(names=["Blink", "Smile", "Frown"], at=[0, -deep / 2, tall * 0.9], reach=tall * 0.1),
        shares={"time_in_each_stage": dict(said="1 h 10 min", each=[["blocking", 600, "10 min"], ["sculpting", 3000, "50 min"], ["ambient_occlusion", 5, "5 s"], ["uv", 595, "10 min"]]),
                "what_fills_it": dict(said="10 MB", each=[["pictures", 9.0, "9 MB"], ["shape", 1.0, "1 MB"]])},
        skeleton=joints, paths={"Walk": [dict(name=f"joint {i}", points=[[wide / 3, 0.4 * deep * math.cos(k / 4), tall * i / 9] for k in range(25)]) for i in (3, 6)]},
    )
    one = asking.Model(told["file"], name)
    one.meet({**told, **more})
    return one


SIZES = {"Tower": (0.9, 0.6, 1.9), "Train": (40.0, 14.0, 14.0), "Crate": (1.0, 1.0, 1.0), "Coin": (0.024, 0.024, 0.002), "Spider": (10.0, 9.0, 7.6), "Sword": (0.09, 0.04, 1.0)}


class Laid(unittest.TestCase):
    def test_every_part_belongs_to_its_stage_and_can_be_asked_for_by_itself(self):
        known = every()
        for part, stage in PARTS.items():
            self.assertEqual(known[part].stages, (stage,), part)
            page = laying.lay(asking.Page([model("Tower", SIZES["Tower"])], parts=[part]))
            self.assertTrue([mark for mark in page.marks if mark.kind == "picture" or mark.kind == "shape" and part in ("hours", "filling")], part)

    def test_no_words_run_into_each_other_or_off_the_page(self):
        for wide in asking.WIDE, NARROW:
            for names in ["Tower"], ["Train"], ["Coin"], list(SIZES):
                models = [model(name, SIZES[name]) for name in names]
                for part in [*PARTS, "way", "layers"]:
                    if part == "way" and len(names) > 1:
                        continue
                    with self.subTest(part=part, wide=wide, models=names):
                        page = laying.lay(asking.Page(models, parts=[part], wide=wide))
                        self.assertEqual((laid.faults(page), laid.crossed(page)), (([], []), []))

    def test_no_look_writes_wider_than_a_part_has_room_for(self):
        """Or lets anything run through its words. Some write by hand and some with a typewriter, and programs give the joints of a model names that nobody would."""
        joints = [dict(joint, name=f"mixamorig:LeftHandMiddle{i}") for i, joint in enumerate(model("Train", SIZES["Train"]).told["skeleton"])]
        ways = [dict(way, name=f"mixamorig:LeftHandPinky{i}") for i, way in enumerate(model("Train", SIZES["Train"]).told["paths"]["Walk"] * 3)]
        some = [model(f"{name} of the night market 01 2k", size, skeleton=joints, paths={"Walk": ways}) for name, size in {**SIZES, "Needle": (0.004, 0.004, 0.6)}.items()]
        usual = every()
        for look in "comic", "kit", "radiograph":
            for part in [name for name, figure in every(look).items() if name in (*PARTS, "layers", "around", "size", "moves") and figure is usual[name]]:
                for wide, few in (asking.WIDE, some[1:2]), (asking.WIDE, some), (NARROW, some[1:2]), (NARROW, some[:2]), (NARROW, some):
                    with self.subTest(look=look, part=part, wide=wide, many=len(few)):
                        page = laying.lay(asking.Page(few, parts=[part], look=look, wide=wide))
                        self.assertEqual((laid.faults(page), laid.crossed(page)), (([], []), []))
                        self.assertGreater(min(mark.size for mark in page.marks if mark.kind == "words"), 9)

    def test_whatever_stands_in_a_place_can_be_seen_there(self):
        """Versions of one thing share a place. A coin beside a train would be lost in one. And each has its name under it, however long that is."""
        coin, train, other = (model(name, SIZES[size]) for name, size in (("Coin", "Coin"), ("Train", "Train"), ("Another train", "Train")))
        train.name = "The night train that stops nowhere 01 2k"
        for world in joined.backgrounds():
            for wide in asking.WIDE, NARROW:
                with self.subTest(world=world, wide=wide):
                    page = laying.lay(asking.Page([coin, train, other], parts=["scene"], worlds=[world], wide=wide))
                    self.assertEqual(laid.faults(page), ([], []))
                    boxes = {Path(mark.source.model).stem: mark.source.box for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Scene)}
                    self.assertEqual(boxes["Train"], boxes["Another train"])
                    self.assertLess(max(high - low for low, high in zip(*boxes["Coin"])), 2 * max(SIZES["Coin"]))

    def test_whatever_is_shown_by_a_light_can_be_seen_in_it(self):
        """Versions of one thing are looked at from the same spot. From where a train is seen, a coin isn't."""
        coin, train, other = (model(name, SIZES[size]) for name, size in (("Coin", "Coin"), ("Train", "Train"), ("Another train", "Train")))
        for parts in ["photo"], ["scene"]:
            page = laying.lay(asking.Page([coin, train, other], parts=parts, light="hero"))
            held = {Path(mark.source.model).stem: {Path(file).stem for file in mark.source.among} for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Scene)}
            self.assertEqual(held, {"Coin": set(), "Train": {"Train", "Another train"}, "Another train": {"Train", "Another train"}}, parts)

    def test_whatever_a_coat_goes_by_is_read_first(self):
        """Its pieces are only looked for where something shows them, and any part that shows coats can be told to pull them apart."""
        for skin, wanted in ("apart clay", True), ("clay", False):
            self.assertEqual("photo.stages:pieces" in laying.reads(asking.Page([model("Crate", SIZES["Crate"])], parts=["layers"], skins=["own", skin])), wanted)

    def test_many_numbers_beside_a_small_model_stay_clear_of_its_name(self):
        numbers = [dict(name=name, title="A number", means="", stage="export", wrong=False, value=i, amount=i, said=f"{i} m", note="", load=None, word="", state="known", each=None)
                   for i, name in enumerate(("size", "triangles", "memory", "draws", "bones", "clips"))]
        for name in "above", "behind":
            settings = {("cover", "share"): 0.5, ("cover", "name"): name, ("cover", "numbers"): 6}
            page = laying.lay(asking.Page([model("Tower", (0.9, 0.6, 1.0), facts=numbers)], parts=["cover"], settings=settings, names=[one["name"] for one in numbers]))
            title = next(mark for mark in page.marks if mark.kind == "words" and mark.tag == "h1")
            said = [mark for mark in page.marks if mark.kind == "words" and mark.text.endswith(" m")]
            self.assertEqual(len(said), 6)
            self.assertGreater(min(mark.y - mark.size for mark in said), title.y, name)

    def test_a_wall_can_be_read_on_a_phone(self):
        for many in 1, 3, 12, 40:
            page = laying.lay(asking.Page([model(f"Tower {i}", SIZES["Tower"]) for i in range(many)], parts=["wall"], wide=NARROW))
            self.assertGreater(min(mark.size for mark in page.marks if mark.kind == "words"), 14 if many < 25 else 9, many)

    def test_something_slim_among_others_keeps_its_name_in_one_piece(self):
        """And the scale under it, which had less than no room, letters that are larger than nothing."""
        some = [model("Needle", (0.004, 0.004, 0.6)), *(model(name, SIZES[name]) for name in ("Crate", "Coin", "Train", "Tower"))]
        for wide in asking.WIDE, NARROW:
            page = laying.lay(asking.Page(some, parts=["layers"], wide=wide))
            words = [mark for mark in page.marks if mark.kind == "words"]
            self.assertEqual(sum(mark.text == "Needle" for mark in words), 4, wide)
            self.assertGreater(min(mark.size for mark in words), 12, wide)
            self.assertEqual(laid.faults(page), ([], []))

    def test_a_movement_with_a_long_name_keeps_its_line_on_the_page(self):
        """Programs that make models call them such things."""
        clip = dict(model("Train", SIZES["Train"]).clips[0], name="Two_handed_ranged_weapon_reload_while_walking_backwards_in_place")
        for some in ["Train"], ["Train", "The night train that stops nowhere 01 2k"]:
            page = laying.lay(asking.Page([model(name, SIZES["Train"], clips=[clip]) for name in some], parts=["moves"], wide=NARROW))
            self.assertEqual(laid.faults(page), ([], []))
            self.assertIn("1.4 s, loops", [mark.text for mark in page.marks if mark.kind == "words"])

    def test_no_title_is_cut_short(self):
        for wide in asking.WIDE, NARROW:
            for name, size in SIZES.items():
                for part in PARTS:
                    page = laying.lay(asking.Page([model(name, size)], parts=[part], wide=wide))
                    self.assertEqual([mark.text for mark in page.marks if mark.kind == "words" and mark.text.endswith("…")], [], (part, name, wide))

    def test_no_picture_runs_off_the_page_or_over_another(self):
        for wide in asking.WIDE, NARROW:
            for name, size in {**SIZES, "Blade": (1.0, 0.1, 0.05), "Place": (25.7, 26.1, 7.2)}.items():
                for part in set(PARTS) - {"paths"}:  # where the poses of a movement lie over each other
                    page = laying.lay(asking.Page([model(name, size)], parts=[part], wide=wide))
                    seen = [mark for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot)]
                    self.assertFalse([mark.source.skin for mark in seen if mark.x < -2 or mark.x + mark.wide > wide + 2], (part, name, wide))
                    for i, a in enumerate(seen):
                        for b in seen[i + 1 :]:
                            across, down = min(a.x + a.wide, b.x + b.wide) - max(a.x, b.x), min(a.y + a.tall, b.y + b.tall) - max(a.y, b.y)
                            self.assertFalse(across > 0.15 * min(a.wide, b.wide) and down > 0.15 * min(a.tall, b.tall), (part, name, wide, a.source.skin, b.source.skin))
                    self.assertFalse([mark.wide for mark in seen if mark.source.skin.startswith("sheet ") and mark.wide < 100], (part, name, wide))

    def test_every_picture_holds_the_whole_model(self):
        for name, size in SIZES.items():
            one = model(name, size)
            for part in PARTS:
                for mark in laying.lay(asking.Page([one], parts=[part])).marks:
                    shot = mark.source if mark.kind == "picture" else None
                    if not isinstance(shot, Shot) or shot.skin.startswith("sheet") or mark.corner:  # a sheet has a frame of its own, and a close-up shows only a part
                        continue
                    held = one.told["pieces"]["outline"] if "apart" in shot.skin else one.outline_of(shot.clip)
                    left, foot, right, top = bounds(held, shot.around, shot.up, shot.far)
                    if shot.skin == "unwrapped islands":  # its layout, which is all on the sheet that hangs beside it
                        x, y, side = coats.sheet_beside((left, foot, right, top))
                        left, foot, right, top = x, y, x + side, y + side
                    self.assertTrue(shot.frame[0] <= left and shot.frame[1] <= foot and shot.frame[2] >= right and shot.frame[3] >= top, (part, name, shot.skin))

    def test_a_part_with_nothing_to_show_says_why(self):
        nothing = dict.fromkeys(("rough", "metal", "glow", "solid", "relief", "occlusion", "height", "sheets"), False) | dict(drawn=False)
        bare = model("Crate", SIZES["Crate"], pieces=dict(many=1, much=0.7, outline=[(0, 0, 0), (1, 1, 1)]), maps=dict(materials=[dict(name="", share=1.0, pictures={})], seams=0, has=nothing), skeleton=[], paths={},
                     clips=[], nearby=dict(lighter=[], collision=None), faces=dict(names=[], at=[0, 0, 0], reach=1.0), shares={})
        known, said = every(), {}
        for part in PARTS:
            if known[part].needs and (why := known[part].needs(None, [bare])):
                said[part] = why
        self.assertEqual(set(said), {"apart", "unwrap", "bake", "maps", "roughness", "metal", "normal", "height", "opacity", "glow", "sheets", "expressions", "skeleton", "weights", "paths", "levels", "bumper",
                                     "filling", "hours"})
        with self.assertRaisesRegex(laying.Cannot, "skeleton: it has no skeleton"):
            laying.lay(asking.Page([bare], parts=["skeleton"]))
        for part in set(PARTS) - set(said):  # and the others can still be laid out
            laying.lay(asking.Page([bare], parts=[part]))

    def test_how_small_a_copy_is_goes_by_where_it_can_take_over(self):
        page = laying.lay(asking.Page([model("Tower", SIZES["Tower"])], parts=["levels"]))
        words = [mark.text for mark in page.marks if mark.kind == "words"]
        self.assertIn("From 30.40 m", words)
        small = next(mark for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot) and mark.source.model == "Tower_lod2.glb" and mark.source.skin == "own")
        self.assertAlmostEqual(small.tall / (small.source.frame[3] - small.source.frame[1]), 935 / 30.4, places=2)  # as many units of the page to a metre as it gets dots of a screen from there

    def test_the_ground_line_is_where_the_file_has_its_ground(self):
        for deep in 0.0, -4.3:  # how far its lowest point is from that
            page = laying.lay(asking.Page([model("Place", (25.7, 26.1, 7.2), foot=(0.0, 0.0, deep))], parts=["standing"]))
            side = next(mark for mark in page.marks if mark.kind == "picture" and mark.source.up == 0)
            left, foot, right, top = side.source.frame
            ground = side.y + side.tall - (-deep - foot) / (top - foot) * side.tall
            thick = [mark.form[1] for mark in page.marks if mark.kind == "shape" and mark.form[0] == "line" and mark.form[2] == 2.6]
            self.assertEqual(len(thick), 1)
            self.assertAlmostEqual(thick[0][0][1], ground, delta=1.5, msg=str(deep))

    def test_what_differs_from_model_to_model_is_said_under_each(self):
        many = [model(name, SIZES[name]) for name in ("Tower", "Train")]
        many[1].told["pieces"]["many"] = 3456
        words = [mark.text for mark in laying.lay(asking.Page(many, parts=["apart"])).marks if mark.kind == "words"]
        for said in "12 separate pieces", "3,456 separate pieces", "each moved outward from the middle":
            self.assertEqual(words.count(said), 1, words)
        self.assertEqual(words[words.index("Train") + 1], "3,456 separate pieces")

    def test_a_page_says_whose_light_it_is(self):
        words = lambda part, lamps: " ".join(mark.text for mark in laying.lay(asking.Page([model("Tower", SIZES["Tower"], lamps=lamps)], parts=[part])).marks if mark.kind == "words")
        some = [dict(name="Lantern", says="all round, 2,700 K"), dict(name="Stove", says="a spotlight")]
        for part in "lamps", "shadows", "mirror", "rays", "exposure":
            self.assertIn("In this page’s light. It brings no lamps of its own.", words(part, []).replace("'", "’"), part)
            self.assertIn("with the lamps it brings turned off", words(part, some), part)
        self.assertNotIn("Its own lamps", words("lamps", []))
        for said in "Its own lamps", "Lantern", "Stove", "This page’s lamps":
            self.assertIn(said, words("lamps", some).replace("'", "’"))

    def test_what_takes_no_light_is_never_shown_as_if_it_did(self):
        def seen(**takes):
            """Which of these models a page shows in their own colours as some light changes them, and all that it says. takes: whether each takes any light."""
            many = [model(name, SIZES[name], lamps=[dict(name="Lantern", says="all round"), dict(name="Stove", says="a spotlight")]) for name in takes]
            for one in many:
                one.told["maps"]["has"]["drawn"] = not takes[one.name]
            page = laying.lay(asking.Page(many, parts=[part for part in PARTS if part not in shone]))
            shots = [mark.source for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot)]
            return {Path(shot.model).stem for shot in shots if shot.skin in ("own", "without-glow") and shot.made.startswith(("light ", "lamp ", "own ", "only "))}, " ".join(mark.text for mark in page.marks if mark.kind == "words")

        shone = "roughness", "metal", "normal", "glow"  # which only something lit has
        for takes, lit, says in (dict(Tower=True), {"Tower"}, ""), (dict(Tower=False), set(), "so it’s in clay here"), (dict(Tower=False, Train=True), {"Train"}, "is in clay here"):
            shown, words = seen(**takes)
            self.assertEqual(shown, lit)
            self.assertIn(says or "In this page’s light", words.replace("'", "’"))
            self.assertEqual("in clay here" in words, bool(says))
        many = [model(name, SIZES[name]) for name in ("Tower", "Train")]
        many[0].told["maps"]["has"]["drawn"] = True
        for part in shone:
            with self.assertRaisesRegex(laying.Cannot, "no light changes them"):
                laying.lay(asking.Page(many[:1], parts=[part]))
        self.assertIn("Its colours are drawn", " ".join(mark.text for mark in laying.lay(asking.Page(many[:1], parts=["occlusion"])).marks if mark.kind == "words"))
        for part in "maps", "roughness", "metal", "glow":
            worn = {(Path(mark.source.model).stem, mark.source.skin) for mark in laying.lay(asking.Page(many, parts=[part])).marks if mark.kind == "picture" and isinstance(mark.source, Shot)}
            self.assertFalse(worn & {("Tower", coat) for coat in ("rough", "metal", "relief", "occlusion", "glow")}, part)
            self.assertTrue(worn & {("Train", coat) for coat in ("rough", "metal", "relief", "glow")}, part)
        cartoon = model("Tower", SIZES["Tower"])
        cartoon.told["maps"]["has"]["drawn"] = True
        self.assertNotIn("Light", [act.words for act in growing.acts(cartoon, list(facts.STAGES), ["one", "sky"], None)])
        self.assertNotIn("Colour", [name for name, _ in way.steps(asking.Page([cartoon]), cartoon)])  # that's what it looks like when it's finished

    def test_a_long_page_is_never_cut_between_a_picture_and_its_words(self):
        """Also where the words about a stage run on beside it, so that there's hardly a gap anywhere."""
        facts = [dict(name=f"fact_{i}", title=f"Fact {i}", means="what that says about a model, in so many words that it takes three lines beside the pictures", stage="sculpting", wrong=False, value=i, amount=i, said=str(i),
                      note="", load=None, word="", state="known", each=None) for i in range(24)]
        for stages, facts, texts in (["lighting", "material", "uv"], [], ("1", "5", "Noon", "Moonlight", "Its patches", "In the open")), \
                                    (["sculpting", "baking"], facts, ("Large forms", "Middle forms", "All that\u2019s built", "The shape alone")):
            page = laying.lay(asking.Page([model("Tower", SIZES["Tower"], facts=facts)], stages=stages, names=[number["name"] for number in facts]))
            named = [mark for mark in page.marks if mark.kind == "words" and mark.text in texts]
            self.assertGreaterEqual(len(named), len(texts))
            pictures = [mark for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot)]
            for most in range(700, 2100, 20):
                for cut, _ in laying.sheets(page, most)[1:]:
                    for words in named:
                        over = max((mark for mark in pictures if mark.y + mark.tall < words.y and mark.x <= words.x + words.wide / 2 <= mark.x + mark.wide), key=lambda mark: mark.y, default=None)
                        self.assertFalse(over and over.y + over.tall <= cut <= words.y - words.size, (most, cut, words.text))

    def test_a_long_page_is_never_cut_through_words(self):
        """Not even where a sheet of numbers is taller than a piece of the page may be, and all of it lies on one ground."""
        facts = [dict(name=f"fact_{i}", title=f"Fact {i}", means="what that says about a model, in so many words that it takes three lines beside its value", stage="export", wrong=False, value=i, amount=i, said=str(i),
                      note="", load=None, word="", state="known", each=None) for i in range(24)]
        some = [model(name, SIZES[name], facts=[dict(fact, value=fact["value"] + k, amount=fact["amount"] + k, said=str(fact["value"] + k)) for fact in facts]) for k, name in enumerate(("Tower", "Train", "Crate"))]
        for many in 1, 3:
            page = laying.lay(asking.Page(some[:many], parts=["size", "numbers"], names=[number["name"] for number in facts]))
            words = [mark.box() for mark in page.marks if mark.kind == "words" and mark.z != -1]
            for most in range(700, 2100, 20):
                for cut, _ in laying.sheets(page, most)[1:]:
                    self.assertFalse([box for box in words if box[1] + 4 < cut < box[3] - 4], (many, most, cut))

    def test_somebody_can_have_it_otherwise(self):
        one, asked = model("Tower", SIZES["Tower"]), {("blocks", "few"): 3, ("unwrap", "gone"): 0.8, ("lenses", "near"): 0.5, ("page", "far"): 8.0}
        shots = {part: [mark.source for mark in laying.lay(asking.Page([one], parts=[part], settings=asked)).marks if mark.kind == "picture" and isinstance(mark.source, Shot)] for part in ("blocks", "unwrap", "lenses")}
        self.assertEqual([shot.much for shot in shots["blocks"] if shot.skin == "blocks"], [3, 14])
        self.assertEqual([shot.much for shot in shots["unwrap"] if shot.skin == "unwrapped"], [0.8])
        self.assertAlmostEqual(shots["lenses"][0].far, 0.5 * 4.0 * one.reach, places=4)  # 8 halves of its length, and half as near as that

    def test_an_earlier_version_takes_the_place_of_what_would_be_worked_back(self):
        one, rough = model("Tower", SIZES["Tower"]), model("Rough", SIZES["Tower"])
        for part in "blocks", "way", "forms":
            for wide in asking.WIDE, NARROW:
                words = " ".join(mark.text for mark in laying.lay(asking.Page([one], parts=[part], wide=wide)).marks if mark.kind == "words")
                self.assertRegex(words, "(?i)(worked back|melted down) from the finished", (part, wide))
        one.earlier = {"blocking": rough, "sculpting": model("Heavy", SIZES["Tower"], triangles=987654)}
        page = laying.lay(asking.Page([one], parts=["blocks"]))
        shots = [mark.source for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot)]
        self.assertIn("Rough.glb", {shot.model for shot in shots})
        self.assertFalse([shot for shot in shots if "blocks" in shot.skin])
        self.assertNotIn("Worked back", " ".join(mark.text for mark in page.marks if mark.kind == "words"))
        for part, skin in ("forms", "bare"), ("mesh", "wire"), ("bake", "bare"), ("way", "bare"):  # the heavy one is where the forms are, and what the light one is held against
            page = laying.lay(asking.Page([one], parts=[part]))
            self.assertIn(("Heavy.glb", skin), {(mark.source.model, mark.source.skin) for mark in page.marks if mark.kind == "picture" and isinstance(mark.source, Shot)}, part)


class Swept(unittest.TestCase):
    def test_the_strips_cover_the_picture_once_and_show_about_equally_much(self):
        area = lambda ring: abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1]))) / 2
        for name, size in SIZES.items():
            page = laying.lay(asking.Page([model(name, size)], parts=["way"]))
            cut = [mark for mark in page.marks if mark.kind == "picture" and mark.cut]
            self.assertEqual(len(cut), len(way.steps(asking.Page([model(name, size)]), model(name, size))), name)
            left, foot, right, top = cut[0].source.frame
            unit, edge = cut[0].wide / (right - left), 0.03 * max(right - left, top - foot) / 1.03  # every picture has an edge round its model, which nothing is cut from
            whole = (right - left - edge) * (top - foot - edge) * unit**2
            self.assertAlmostEqual(sum(area(mark.cut) for mark in cut) / whole, 1, delta=0.001, msg=name)
            places = swept.Swept(asking.Page([model(name, size)]), model(name, size), lambda few: [], 13).cuts(11)
            self.assertEqual(places, sorted(places), name)


class Taken(unittest.TestCase):
    """The pictures themselves, of a toy whose every value is known: see stages/shots.py."""

    ASKED = (
        "own", "flat", "rough", "metal", "height", "solid", "occlusion", "outline", "black", "facing", "sheets", "clay", "apart", "blocks||6", "melted||0.05", "weights", "bones clay", "bumper", "face||1", "materials", "pieces", "islands", "stretch", "texels", "edges", "bare", "hollows", "density", "wire", "depth", "thickness", "open", "bones", "mirror", "stripes", "normal", "relief",
        "checker", "glow", "glass", "without-normal", "without-rough", "without-height", "without-glow", "without-holes", "draws", "apart pieces||1", "sheet flat||1", "unwrapped||1", "strain|||Shrink", "own|||Shrink", "without-colour", "without-metal", "own|bounces 0", "own|only matte", "own|only mirrored", "own|samples 1", "own|exposure 1", "own|lamp 0", "own|lamp 1", "own|lamps 1", "own|lamps 2", "own|lamps 5", "own|light raking", "greys", "bright", "overdraw", "own|screen AgX", "own|kelvin 9000", "own|kelvin 4500", "own|sharp 3", "own|sharp 0.5", "clay|own all", "clay|own 0", "own|", "own||0",
    )

    @classmethod
    def setUpClass(cls):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "shots.py", str(KIT), json.dumps(cls.ASKED)], text=True, capture_output=True, timeout=2400)
        told = [line for line in done.stdout.splitlines() if line.startswith("SHOTS")]
        if done.returncode or not told:
            raise AssertionError(done.stdout + done.stderr)
        cls.seen = json.loads(told[0][5:])

    def near(self, one, other, far=0.03):
        self.assertTrue(all(abs(a - b) <= far for a, b in zip(one, other)), (one, other))

    def test_every_map_shows_the_value_it_holds(self):
        self.near(self.seen["flat"]["left"], (0.9, 0.1, 0.1))
        self.near(self.seen["flat"]["right"], (0.1, 0.2, 0.9))
        for coat, left, right in ("rough", 0.25, 0.75), ("metal", 0.0, 1.0), ("height", 0.7, 0.7), ("solid", 1.0, 1.0), ("occlusion", 1.0, 1.0), ("outline", 1.0, 1.0):
            self.near(self.seen[coat]["left"], (left,) * 3)
            self.near(self.seen[coat]["right"], (right,) * 3)

    def test_its_skin_lies_on_the_sheet_where_its_layout_says(self):
        for side, strong in ("left", 0), ("right", 2):  # the lower left quarter of the sheet is red, and the upper right one blue
            seen = self.seen["unwrapped||1"][side]
            self.assertEqual(seen.index(max(seen)), strong, seen)
            self.assertGreater(max(seen), 1.5 * sorted(seen)[1])

    def test_a_skin_that_was_never_cut_comes_off_too_and_what_has_no_layout_has_no_squares(self):
        told = self.seen["a layout without a cut"]
        self.assertGreater(told["covered"], 0.05)
        self.assertEqual(told["patches"], 2)  # that of the ball and that of the copy
        self.assertLess(max(told["squares"]) - min(told["squares"]), 0.03, told)

    def test_equal_pieces_keep_their_colours_on_every_computer(self):
        many, others = self.seen["a fence"]
        self.assertGreater(many, 8)
        self.assertEqual(others, 0)

    def test_a_coat_covers_what_is_only_put_there_as_a_copy(self):
        own, clay = (self.seen["a layout without a cut"][name] for name in ("own", "clay"))
        self.assertGreater(own[0], 4 * own[2], own)
        self.assertLess(max(clay) - min(clay), 0.1, clay)

    def test_a_shape_changes_what_it_says_and_nothing_else(self):
        own = self.seen["own"]
        self.assertAlmostEqual(own["wide"], 2.5 / 3.2, delta=0.02)  # two blocks of a metre with half a metre between them, in a frame of 3.2
        self.assertAlmostEqual(own["covered"], 2 / 5.12, delta=0.02)
        self.assertGreater(self.seen["apart"]["wide"], own["wide"] + 0.15)
        self.assertAlmostEqual(self.seen["blocks||6"]["covered"], own["covered"], delta=0.05)
        self.assertAlmostEqual(self.seen["melted||0.05"]["covered"], own["covered"], delta=0.05)
        self.assertAlmostEqual(self.seen["face||1"]["covered"], own["covered"] + 0.3 / 5.12, delta=0.01)  # the left block grows by 30 cm
        self.assertAlmostEqual(self.seen["bumper"]["covered"], own["covered"], delta=0.01)  # it's as large as the right block, and stands there
        self.assertAlmostEqual(self.seen["own|||Shrink"]["covered"], own["covered"] - 0.75 / 5.12, delta=0.01)  # and the right one shrinks to half

    def test_what_is_measured_comes_out_on_the_same_scale_for_every_model(self):
        for side in "left", "right":
            seen = {coat: self.seen[coat][side] for coat in ("open", "hollows", "density", "texels", "thickness", "normal")}
            self.near(seen["open"], (1, 1, 1), 0.04)  # nothing stands before either block, and the page's floor isn't a part of it
            self.assertLess(max(seen["hollows"]) - min(seen["hollows"]), 0.08, seen)  # the middle of a flat side is neither a hollow nor a ridge, though it has points only at its corners
            self.assertGreater(min(seen["density"]), 0.55, seen)  # its triangles are larger than a tenth of it, which is the light end
            self.assertGreater(min(seen["texels"]), 0.55, seen)  # and fewer than a hundred dots go across it
            self.assertLess(max(seen["thickness"]), 0.45, seen)  # it's a third as thick as it's long, which is the dark end
            self.assertGreater(seen["thickness"][2], 1.3 * seen["thickness"][0], seen)
            self.near(seen["normal"], (0.5, 0.5, 1.0), 0.06)  # its front looks straight at the camera

    def test_what_differs_has_different_colours(self):
        for coat in "weights", "pieces", "islands", "draws", "checker":
            left, right = self.seen[coat]["left"], self.seen[coat]["right"]
            self.assertGreater(max(abs(a - b) for a, b in zip(left, right)), 0.15, coat)
        self.near(self.seen["materials"]["left"], self.seen["materials"]["right"], 0.08)  # both wear one material
        still, small = self.seen["strain|||Shrink"]["left"], self.seen["strain|||Shrink"]["right"]
        self.assertLess(max(still) - min(still), 0.12, still)  # what keeps its size is grey, and what shrinks is blue
        self.assertGreater(small[2], small[0] + 0.1, small)
        self.assertGreater(self.seen["facing"]["left"][1], self.seen["facing"]["left"][0])  # green looks toward you
        self.assertGreater(self.seen["stretch"]["left"][1], self.seen["stretch"]["left"][0])  # and is as it should be, since its layout is a square for each square
        self.near(self.seen["texels"]["left"], self.seen["texels"]["right"], 0.08)  # as finely painted on either side, though the light on them differs
        self.assertLess(max(self.seen["edges"]["left"]) - min(self.seen["edges"]["left"]), 0.05)  # an edge is drawn where it is, and the middle of a side stays grey
        self.assertGreater(self.seen["edges"]["gold"], self.seen["bare"]["gold"] + 0.1)
        self.near(self.seen["sheets"]["left"], self.seen["sheets"]["right"], 0.08)
        self.assertLess(max(self.seen["sheets"]["left"]) - min(self.seen["sheets"]["left"]), 0.1)  # both are solid, so neither is orange

    def test_it_is_drawn_the_way_it_is_asked_for(self):
        own, light = self.seen["own"], lambda name: sum(self.seen[name]["left"])
        self.assertLess(light("own|bounces 0"), light("own") + 0.01)
        self.assertGreater(self.seen["own|samples 1"]["still"], 1.5 * own["still"])
        for only in "matte", "mirrored":
            self.assertLess(light(f"own|only {only}"), light("own"))
        self.assertLess(sum(self.seen["own|only matte"]["right"]), 0.35 * sum(own["right"]))  # the right block is metal, which has no matte light of its own
        self.assertGreater(light("own|exposure 1"), 1.2 * light("own"))
        self.assertLess(light("own|lamp 1"), light("own"))
        self.assertGreater(max(abs(a - b) for a, b in zip(self.seen["own|lamp 0"]["left"], self.seen["own|lamp 1"]["left"])), 0.03)
        self.assertGreater(max(abs(a - b) for a, b in zip(self.seen["own|light raking"]["left"], own["left"])), 0.03)
        self.assertLess(light("own|lamps 1") + 0.02, light("own|lamps 2"))  # one more comes on
        self.near(self.seen["own|lamps 5"]["left"], own["left"], 0.02)  # and in the end all of them are

    def test_it_comes_out_on_a_screen_the_way_it_is_asked_for(self):
        warm = lambda name: self.seen[name]["left"][0] - self.seen[name]["left"][2]
        for side in "left", "right":
            self.assertLess(max(self.seen["greys"][side]) - min(self.seen["greys"][side]), 0.02)
        self.assertGreater(max(abs(a - b) for a, b in zip(self.seen["own|screen AgX"]["left"], self.seen["own"]["left"])), 0.03)
        self.assertGreater(warm("own|kelvin 9000"), warm("own|kelvin 4500") + 0.03)
        for side in "left", "right":  # one of Blender's false colours, or between two that follow each other
            colours = [[int(one[i : i + 2], 16) / 255 for i in (1, 3, 5)] for one in coats.SCALES["false"]]
            self.assertLess(min(math.dist(self.seen["bright"][side], one) for one in colours), 0.35, self.seen["bright"][side])
        self.assertGreater(self.seen["own|sharp 3"]["soft"], 3 * self.seen["own|sharp 0.5"]["soft"])  # the front of both blocks is half a metre before their middle

    def test_the_sun_that_it_throws_back_is_no_light_of_its_own(self):
        for light in "", "light golden":
            self.assertGreater(self.seen["shade|" + light]["dark"], 0.3, light)
        self.assertLess(self.seen["shade|light golden"]["coloured"], 0.005)  # a red block in the evening sun reddens the floor, and on a page that would look like a lamp

    def test_its_own_lamps_light_it_when_they_are_asked_for(self):
        near, away = (sum(self.seen["clay|own all"][side]) for side in ("left", "right"))  # its one lamp stands before the left block
        self.assertGreater(near, 0.3)
        self.assertGreater(near, 2 * away)
        self.near(self.seen["clay|own 0"]["left"], self.seen["clay|own all"]["left"])

    def test_faces_behind_each_other_are_counted(self):
        for side in "left", "right":  # nothing lies behind the front of a block but its own back, which looks the other way
            self.near(self.seen["overdraw"][side], [int(coats.SCALES["layers"][0][i : i + 2], 16) / 255 for i in (1, 3, 5)], 0.02)
        self.assertAlmostEqual(self.seen["overdraw"]["covered"], self.seen["own"]["covered"], delta=0.005)

    def test_it_stands_there_once_whatever_it_wears(self):
        for asked in self.ASKED:
            shape, _ = coats.parted(asked.partition("|")[0])
            self.assertEqual(self.seen[asked]["stands"], {"unwrapped": 4, "blocks": 0, "melted": 0, "sheet": 0}.get(shape, 2), asked)  # its skin is on its way beside the bare body, and blocks stand in for it

    def test_everything_is_back_afterwards(self):
        for again in "own|", "own||0":
            for side in "left", "right":
                self.near(self.seen[again][side], self.seen["own"][side], 0.01)
            self.assertEqual(self.seen[again]["covered"], self.seen["own"]["covered"])


class Formed(unittest.TestCase):
    """Rough blocks and melted forms of plain solids, where anybody can say what has to come out."""

    @classmethod
    def setUpClass(cls):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "forms.py", str(KIT)], text=True, capture_output=True, timeout=900)
        told = [line for line in done.stdout.splitlines() if line.startswith("FORMS")]
        if done.returncode or not told:
            raise AssertionError(done.stdout + done.stderr)
        cls.seen = json.loads(told[0][5:])

    def test_plain_things_are_laid_down_in_the_blocks_they_are(self):
        for name, kinds in ("cube", ["box"]), ("barrel", ["drum"]), ("ball", ["egg"]), ("table", ["box", "drum", "drum", "drum", "drum"]):
            self.assertEqual(self.seen[name]["kinds"], kinds, name)
        for name, half in ("cube", (0.5, 0.5, 0.5)), ("barrel", (0.3, 0.3, 0.45)), ("ball", (0.5, 0.5, 0.5)), ("table", (0.04, 0.45, 0.8)):
            for found, real in zip(self.seen[name]["half"][0], half):
                self.assertAlmostEqual(found, real, delta=0.012, msg=name)
        for name, told in self.seen.items():
            self.assertGreater(told["alike"], 0.95, name)
        self.assertEqual(self.seen["table"]["steps"], [1, 4])  # nobody lays down three legs and stops there

    def test_what_is_thin_but_goes_on_stays_when_all_is_melted(self):
        for name, told in self.seen.items():
            self.assertAlmostEqual(told["long"], 1, delta=0.05, msg=name)  # a blade is a tenth as thick as the forms that melt into each other there
        self.assertAlmostEqual(self.seen["spectacles"]["front"], 0.5, delta=0.012)  # but wire that only lies before a face goes with the other small things
        self.assertEqual({name: told["pieces"] for name, told in self.seen.items()}, dict.fromkeys(self.seen, 1))  # and nothing is left in the air


class Made(unittest.TestCase):
    """Pages and a film of the toy, made with the command the way a person would."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        subprocess.run([sys.executable, KIT / "run.py", KIT / "checks" / "toy.py", cls.work], check=True, capture_output=True, timeout=600)

    def show(self, *asked):
        done = subprocess.run([sys.executable, KIT / "show.py", "Toy.blend", *asked, "--quality", "draft"], text=True, capture_output=True, cwd=self.work, timeout=2400)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def read(self, page):
        """The words on a page as laid out for a wide window, and what its pictures say they show."""
        wide = (self.work / page).read_text(encoding="utf-8").split('<svg class="page p1"')[0]
        return [[html.unescape(one) for one in re.findall(found, wide)] for found in (r"<text[^>]*>([^<]*)</text>", r'<use [^>]*aria-label="([^"]*)"')]

    def test_every_stage_it_went_through_is_on_one_page(self):
        told = self.show("-o", "all.html", "--parts", "way", "--stage", "all")
        words, pictures = self.read("all.html")
        words = [word.replace("’", "'") for word in words]
        none = {"normal", "bake", "glow", "opacity", "sheets", "levels", "filling"}  # it has no relief, nothing shines or is thin, and there are no lighter copies and no game file
        self.assertEqual({part for part in PARTS if every()[part].title not in words}, none)
        self.assertIn("From blocks to light", words)
        for shown in "in rough blocks", "with its skin peeled off", "with its skeleton showing", "the triangles it's built from", "what's metal, in white", "inside the shape that players and bullets bump into":
            self.assertTrue([one for one in pictures if one.startswith("Toy") and shown in one], shown)
        self.assertRegex(told, "(?m)^  uv: layouts 1, ")

    def test_a_part_can_be_had_by_itself_and_otherwise(self):
        self.show("-o", "skin.html", "skin.png", "--parts", "unwrap", "--set", "unwrap.gone=1", "--look", "white", "--wide", "800")
        words, pictures = self.read("skin.html")
        self.assertIn("Its skin, laid flat", words)
        self.assertNotIn("In rough blocks", words)
        done = subprocess.run([sys.executable, KIT / "run.py", HERE.parent / "show" / "seen.py", self.work / "skin.png"], text=True, capture_output=True, timeout=600)
        seen = {hue: tuple(map(float, rest)) for hue, *rest in (line.split()[1:] for line in done.stdout.splitlines() if line.startswith("SEEN"))}
        for hue in "red", "blue":  # all of it has gone over to its sheet, which hangs on the right
            self.assertGreater(seen[hue][1], 0.5, seen)

    def test_a_film_shows_how_it_comes_about(self):
        told = self.show("-o", "made.mp4", "--stage", "blocking", "uv", "rigging", "--seconds", "3", "--fps", "6", "--wide", "320", "--keep")
        self.assertRegex(told, "filming 18 pictures for 3 s")
        self.assertEqual((self.work / "made.mp4").read_bytes()[4:8], b"ftyp")
        self.assertEqual(len(list((self.work / "made.show").glob("films/*/*.png"))), 18)
        self.assertEqual({one.name for one in self.work.iterdir() if one.name.startswith((".", "made"))}, {"made.mp4", "made.show"})


class Alive(unittest.TestCase):
    POINT = """<script>
      const page = document.querySelector("svg.page.p0"), told = [];
      const strips = [...page.querySelectorAll('g[data-part="way"]')].filter((one) => one.querySelector("use")), areas = [...page.querySelectorAll(':scope > polygon[fill="transparent"]')];
      const seen = () => strips.map((one) => one.style.visibility === "hidden" ? "-" : one.hasAttribute("clip-path") ? "cut" : "whole").join(" ");
      const point = (one, what) => one.dispatchEvent(new PointerEvent(what, { pointerType: "mouse" }));
      told.push(seen()); point(areas[2], "pointerenter"); told.push(seen()); point(areas[2], "pointerleave"); told.push(seen());
      const small = page.querySelectorAll('use[data-part="way"][role="img"]')[4]; // a window that nobody looks at gives nothing the focus, so what somebody at a keyboard sets off is sent by itself
      told.push(small.getAttribute("tabindex")); small.dispatchEvent(new FocusEvent("focus")); told.push(seen()); small.dispatchEvent(new FocusEvent("blur")); told.push(seen());
      document.body.innerHTML = `<pre>${told.join("|")}</pre>`;
    </script>"""

    @unittest.skipUnless(BROWSER, "takes a browser, named in BROWSER or on PATH")
    def test_pointing_at_a_strip_shows_that_stage_whole(self):
        one, figure = model("Tower", SIZES["Tower"]), every()["way"]
        ask = asking.Page([one], parts=["way"])
        pages = [laying.lay(ask), laying.lay(asking.Page([one], parts=["way"], wide=NARROW))]
        names = {id(mark): "blank" for page in pages for mark in page.marks if mark.kind == "picture"}
        blank = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\x01\0\0\0\x01\x08\x06\0\0\0\x1f\x15\xc4\x89\0\0\0\rIDATx\xdac\xfc\xcf\xc0P\x0f\0\x04\x85\x01\x80\x84\xa9\x8c!\0\0\0\0IEND\xaeB`\x82"
        live = figure.live(ask, [one])
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder, "page.html")
            web.write(place, "Tower", pages, (names, {"blank": (blank, "image/png")}), scripts=[Path(file).read_text(encoding="utf-8") for file in live.files], parts={"way": dict(told=live.told)})
            with place.open("a", encoding="utf-8") as page:
                page.write(self.POINT)
            done = subprocess.run([BROWSER, "--headless", "--no-sandbox", f"--user-data-dir={folder}/mine", "--window-size=1600,900", "--dump-dom", place.as_uri()], text=True, capture_output=True, timeout=300)
        many = len(way.steps(ask, one))
        cut = " ".join(["cut"] * many)
        only = lambda chosen: " ".join("whole" if i == chosen else "-" for i in range(many))
        self.assertEqual(done.stdout.partition("<pre>")[2].partition("</pre>")[0].split("|"), [cut, only(2), cut, "0", only(4), cut], done.stderr[-1500:])


class Film(unittest.TestCase):
    def test_it_goes_the_whole_way_and_ends_with_nothing_so_that_it_can_begin_again(self):
        for name in "Tower", "Train", "Coin":
            one = model(name, SIZES[name])
            told = growing.planned(asking.Page([one], stages=list(facts.STAGES)), one, lambda: Page(1600, looks.named("night")), ["one", "two", "sky"], 12, 24, 960)
            self.assertEqual((told["frames"], told["dots"]), (288, [960, 540]))
            shots = [[Shot(*layer["shot"]) for layer in moment["layers"]] for moment in told["moments"]]
            self.assertEqual((shots[0][-1].skin, shots[0][-1].much), ("blocks", 1.0))
            seen = list(dict.fromkeys(shot[-1].skin for shot in shots))
            self.assertEqual(seen, ["blocks", "melted", "bare", "wire", "unwrapped islands", "unwrapped own", "normal", "open", "rough", "metal", "flat", "bones", "weights", "own"])
            self.assertEqual(list(dict.fromkeys(shot[-1].made.partition(",")[0] for shot in shots if shot[-1].skin == "own" and "lamp" in shot[-1].made)), ["lamps 1", "lamps 2", "lamps 3"])  # one comes on after the other
            last = told["moments"][-1]
            foot = last["layers"][-1]["place"][1] + last["layers"][-1]["place"][3]
            self.assertEqual(last["layers"][-1]["part"], "under")
            self.assertGreater(last["line"], foot - 0.1 * 540)  # hardly anything of it is left
            for moment in told["moments"]:
                for layer in moment["layers"]:
                    left, top, wide, tall = layer["place"]
                    if not layer["shade"]:
                        self.assertTrue(-1 <= top and top + tall <= 541, (name, layer["place"]))
                self.assertLessEqual(sum(not layer["shade"] for layer in moment["layers"]), 2)

    def test_the_names_of_all_acts_fit_on_one_line(self):
        one = model("Tower", SIZES["Tower"])
        for marks in growing.planned(asking.Page([one], stages=list(facts.STAGES)), one, lambda: Page(1600, looks.named("night")), ["one"], None, 24, 960)["grounds"]:
            line = [mark for mark in marks if mark["kind"] == "words" and mark["text"] in ("Blocks", "Metal", "Finished") and mark["size"] < 30]
            self.assertEqual(len(line), 3)
            self.assertGreater(min(mark["x"] for mark in line), 60)
            self.assertLess(max(mark["x"] + mark["wide"] for mark in line), 1540)

    def test_a_dark_model_is_shown_with_the_lens_opened(self):
        stops = lambda colours: float(growing.opened(model("Tower", SIZES["Tower"], colours=colours)).split()[1])
        self.assertEqual(stops([("#c8c0b0", 1.0)]), 0.0)  # what's light already stays as it is
        self.assertGreater(stops([("#3a1d12", 0.7), ("#241510", 0.3)]), 0.7)
        self.assertLessEqual(stops([("#000000", 1.0)]), 1.1)

    def test_whoever_watches_is_told_what_was_never_in_the_file(self):
        one = model("Tower", SIZES["Tower"])
        told = growing.planned(asking.Page([one], stages=list(facts.STAGES)), one, lambda: Page(1600, looks.named("night")), ["one"], None, 24, 960)
        said = [any("worked back" in mark.get("text", "") for mark in marks) for marks in told["grounds"]]
        self.assertEqual(said, [True, True] + [False] * (len(said) - 2))  # its blocks and its forms

    def test_the_skin_goes_to_its_sheet_and_comes_back(self):
        one = model("Tower", SIZES["Tower"])
        told = growing.planned(asking.Page([one], stages=list(facts.STAGES)), one, lambda: Page(1600, looks.named("night")), ["one"], None, 24, 960)
        away = [Shot(*moment["layers"][-1]["shot"]).much for moment in told["moments"] if Shot(*moment["layers"][-1]["shot"]).skin.startswith("unwrapped")]
        self.assertLess(away[0], 0.05)
        self.assertEqual(max(away), 1.0)
        self.assertLess(away[-1], 0.05)

    def test_it_can_be_only_some_of_the_stages(self):
        one = model("Crate", SIZES["Crate"])
        for name in "maps", "skeleton":  # which nobody reads for these stages
            del one.told[name]
        told = growing.planned(asking.Page([one], stages=["blocking", "retopology"]), one, lambda: Page(1600, looks.named("night")), ["one"], None, 24, 960)
        self.assertEqual(list(dict.fromkeys(Shot(*moment["layers"][-1]["shot"]).skin for moment in told["moments"])), ["blocks", "wire", "own"])


class Asked(unittest.TestCase):
    def test_any_shape_goes_with_any_coat(self):
        for shape in coats.SHAPES:
            for coat in coats.COATS:
                self.assertEqual(coats.parted(f"{shape} {coat}"), (shape, coat))
                self.assertEqual(coats.parted(f"{coat} {shape}"), (shape, coat))
                self.assertTrue(coats.says(f"{shape} {coat}"))
        for wrong in "nonsense", "apart blocks", "clay wire":
            with self.assertRaises(ValueError):
                coats.parted(wrong)

    def test_how_a_picture_is_drawn(self):
        self.assertEqual(drawing.parted("light raking, exposure -1.5"), {"light": "raking", "exposure": -1.5})
        self.assertEqual(drawing.parted("bounces 0"), {"bounces": 0})
        self.assertEqual(drawing.parted(""), {})
        for wrong in "bounces", "torches 2", "bounces many", "only bright":
            with self.assertRaises(ValueError):
                drawing.parted(wrong)

    def test_many_colours_stay_easy_to_tell_apart(self):
        from looks.colour import apart

        for many in 2, 6, 12:
            some = coats.apart(many)
            self.assertGreater(min(apart(a, b) for i, a in enumerate(some) for b in some[i + 1 :]), 0.09 if many < 7 else 0.05)
        self.assertEqual(coats.apart(4), coats.apart(12)[:4])  # one more doesn't change the others


if __name__ == "__main__":
    unittest.main()
