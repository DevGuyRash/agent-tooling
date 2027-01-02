"""Runs game.py the way a maker would and checks the files a game would load against what was in the model."""

import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "game"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"


def told(path):
    """What a .glb says about itself."""
    data = path.read_bytes()
    return json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])


def seconds(file, clip):
    return max(file["accessors"][sampler["input"]]["max"][0] for sampler in clip["samplers"])


def places(path, accessor):
    """The places one list in a .glb holds."""
    data, file = path.read_bytes(), told(path)
    box = file["accessors"][accessor]
    view = file["bufferViews"][box["bufferView"]]
    return list(struct.iter_unpack("<3f", data[28 + struct.unpack_from("<I", data, 12)[0] + view.get("byteOffset", 0) :][: 12 * box["count"]]))


def points(path):
    """Every point of a .glb, as it stands in the file."""
    return [point for mesh in told(path)["meshes"] for part in mesh["primitives"] for point in places(path, part["attributes"]["POSITION"])]


def stands(path):
    """How everything in a .glb stands before anything plays: where each part and the three ways it points come to lie, and how far each shape goes that a surface can take on. {name: numbers}"""
    file, found = told(path), {}

    def put(node, point):  # where a point of a part lies in whatever that hangs on
        *axis, w = node.get("rotation", (0, 0, 0, 1))
        cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
        point = [a * b for a, b in zip(point, node.get("scale", (1, 1, 1)))]
        twice = [2 * v for v in cross(axis, point)]
        return [a + w * b + c + d for a, b, c, d in zip(point, twice, cross(axis, twice), node.get("translation", (0, 0, 0)))]

    def walk(index, above):
        node = file["nodes"][index]
        chain, place = [node, *above], []
        for point in (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1):
            for part in chain:
                point = put(part, point)
            place += point
        found[node.get("name", index)] = place
        mesh = file["meshes"][node["mesh"]] if "mesh" in node else {}
        shapes = mesh.get("extras", {}).get("targetNames", [])
        found.update({f"the shape {shape}": [far] for shape, far in zip(shapes, node.get("weights", mesh.get("weights", [0] * len(shapes))))})
        for child in node.get("children", []):
            walk(child, chain)

    for root in file["scenes"][file.get("scene", 0)]["nodes"]:
        walk(root, [])
    return found


class Game(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.work = Path(cls.tmp.name)
        subprocess.run([sys.executable, KIT / "run.py", HERE / "models.py", cls.work], check=True, capture_output=True, timeout=600)

    def game(self, model, *args, ok=True):
        done = subprocess.run([sys.executable, KIT / "game.py", model, "-o", Path(model).stem, *args], text=True, capture_output=True, cwd=self.work, timeout=1800)
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode == 0, ok, said)
        for line in said.splitlines():
            if line.startswith("shipped: "):  # whatever the model, it never gets heavier
                copy = json.loads(line[9:])
                self.assertLessEqual(copy["game_triangles"], copy["master"]["triangles"], model)
                self.assertLessEqual(copy["draws"], copy["master"]["draws"], model)
                full, *lighter = (self.work / Path(model).stem / made["file"] for made in copy["files"])
                for other in lighter:  # and nothing jumps when a lighter copy takes over
                    self.stand_alike(full, other)
                for made in copy["files"][1:]:  # nor is a small thing thinned away
                    self.assertGreaterEqual(made["triangles"], min(24, copy["game_triangles"]) - 2, made["file"])
        return said

    def page(self, name):
        """What's called what on the page that holds a game file against its original, and how much of each picture isn't its backdrop."""
        done = subprocess.run([sys.executable, KIT / "run.py", HERE.parent / "look" / "row.py", self.work / name / "before-after.png", "99"], encoding="utf-8", capture_output=True, timeout=600)
        return [(says, numbers.split()[0]) for says, numbers in (line[5:].rsplit(": ", 1) for line in done.stdout.splitlines() if line.startswith("DOTS "))]

    def stand_alike(self, full, other):
        """Every part that both files know by name, and so everything that moves, is in the same place and turned the same way."""
        here, there, file = stands(full), stands(other), told(full)
        moving = {file["nodes"][channel["target"]["node"]]["name"] for clip in file.get("animations", []) for channel in clip["channels"] if channel["target"]["path"] != "weights"}
        self.assertLessEqual(moving, here.keys() & there.keys(), other.name)
        for name in here.keys() & there.keys():
            for a, b in zip(here[name], there[name]):
                self.assertAlmostEqual(a, b, places=4, msg=(other.name, name))

    def blender(self, script, *args):
        """What one of the scripts beside this one finds in a file."""
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / script, *args], text=True, capture_output=True, cwd=self.work, timeout=600)
        found = re.search(r"FOUND (.*)", done.stdout)
        self.assertTrue(found, done.stdout + done.stderr)
        return json.loads(found.group(1))

    def test_the_body_stays_under_its_cover(self):
        for name in "Snow", "Cap":
            self.assertIn("keeps 30% of the triangles", self.game(f"{name}.blend"))
            self.assertEqual(self.blender("snow.py", self.work / name), {f"{name}.glb": 0, f"{name}_lod1.glb": 0, f"{name}_lod2.glb": 0})

    def test_a_lid_on_a_still_hinge_keeps_swinging(self):
        self.game("Chest.blend")
        for name in ("Chest.glb", "Chest_lod1.glb", "Chest_lod2.glb"):
            file = told(self.work / "Chest" / name)
            self.assertEqual([clip["name"] for clip in file["animations"]], ["Open"], name)
            moved = {file["nodes"][channel["target"]["node"]]["name"] for channel in file["animations"][0]["channels"]}
            self.assertEqual(moved, {"Lid turns"}, name)
            # The hinge is rotated, but the lid itself starts closed before Open plays.
            lid = next(node for node in file["nodes"] if node["name"] == "Lid turns")
            rotation = lid.get("rotation", [0, 0, 0, 1])
            self.assertAlmostEqual(abs(rotation[3]), 1, places=6, msg=name)

    def test_every_copy_stands_as_somebody_left_it(self):
        for model in "Glad.blend", "Mill.blend":
            with self.subTest(model):
                self.game(model, "--tex", "128")  # which holds the lighter copies against the full one
        self.assertAlmostEqual(stands(self.work / "Glad" / "Glad.glb")["the shape Smile"][0], 0.3, places=4)
        self.assertEqual(self.blender("left.py", "Glad/Glad.blend"), {"glad": 0.3, "Neck": 0.2, "Smile": [0.3]})  # and so it does in the .blend beside them
        cap, spin = 0.4, 0.3
        for name in ("Mill.glb", "Mill_lod1.glb", "Mill_lod2.glb"):
            nodes = {node["name"]: node for node in told(self.work / "Mill" / name)["nodes"]}
            for part, turned in ("Cap turns", (0, math.sin(cap / 2), 0, math.cos(cap / 2))), ("Sails turns", (0, 0, -math.sin(spin / 2), math.cos(spin / 2))):  # Y is up in a game file
                for a, b in zip(nodes[part].get("rotation", (0, 0, 0, 1)), turned):
                    self.assertAlmostEqual(a, b, places=4, msg=(name, part))
        # What one bumps into reaches as far to the side as the corners of the sails do in that pose.
        corners = [(x, y, z) for x in (-1.5, 1.5) for y in (-0.05, 0.05) for z in (-0.15, 0.15)]
        reach = max(math.cos(cap) * (x * math.cos(spin) + z * math.sin(spin)) - math.sin(cap) * (y - 0.8) for x, y, z in corners)
        self.assertAlmostEqual(max(x for x, y, z in points(self.work / "Mill" / "Mill_collision.glb")), reach, delta=0.02)

    def test_clips_waiting_on_muted_tracks_come_along(self):
        self.game("Waiting.blend")
        self.assertCountEqual([clip["name"] for clip in told(self.work / "Waiting" / "Waiting.glb")["animations"]], ["Open", "Close"])

    def test_parts_that_share_a_movement_make_one_clip_at_the_pace_it_had(self):
        said = self.game("Wings.blend")
        file = told(self.work / "Wings" / "Wings.glb")
        self.assertCountEqual([clip["name"] for clip in file["animations"]], ["Play", "Fold"])
        for clip in file["animations"]:
            self.assertAlmostEqual(seconds(file, clip), 2, places=2)
        self.assertIn("2 movements, and everything stays where it belongs", said)

    def test_a_strip_goes_out_as_it_plays(self):
        said = self.game("Slider.blend")
        made = self.work / "Slider" / "Slider.glb"
        file, ways = told(made), {}
        for clip in file["animations"]:
            moved = places(made, clip["samplers"][next(c["sampler"] for c in clip["channels"] if c["target"]["path"] == "translation")]["output"])
            ways[clip["name"]] = [round(x, 2) for x in (seconds(file, clip), moved[0][0], moved[-1][0])]
        self.assertEqual(ways, {"Half": [2, 0, 2.4], "Middle": [1, 0.6, 1.8], "Back": [1, 2.4, 0], "Twice": [2, 0, 2.4], "Ranged": [2, 0, 2.4]})
        self.assertIn("5 movements, and everything stays where it belongs", said)
        seen = subprocess.run([sys.executable, KIT / "look.py", "Slider.blend", "--clip", "Twice", "--facts"], text=True, capture_output=True, cwd=self.work, timeout=600)
        self.assertNotIn("Choices", seen.stdout + seen.stderr)

    def test_the_clips_of_a_game_file_stay_the_clips_they_were(self):
        for model, wait in ("Quick", 1), ("Mixed", 1.042):
            self.game(f"{model}.glb")
            for name in (f"{model}.glb", f"{model}/{model}.glb", f"{model}/{model}_lod1.glb"):
                file = told(self.work / name)
                self.assertEqual({clip["name"]: round(seconds(file, clip), 3) for clip in file["animations"]}, {"Run": 0.7, "Wait": wait}, name)
                self.assertEqual(len(file["animations"]), 2, name)

    def test_a_movement_that_ends_between_two_frames_is_named(self):
        said = self.game("Late.blend")  # 16.5 frames, at 24 to the second
        self.assertRegex(said, r"Run lasts 0\.(667|708) s and was 0\.688 s")
        self.assertTrue(json.loads((self.work / "Late" / "Late.json").read_text(encoding="utf-8"))["faults"])

    def test_what_was_one_thing_to_draw_stays_one(self):
        self.game("Beads.blend")

    def test_what_holds_still_at_the_end_is_no_mistake(self):
        self.assertIn("1 movement, and everything stays where it belongs", self.game("Held.blend"))

    def test_movements_without_a_name_join_the_one_that_has_theirs(self):
        self.game("Trio.blend")
        self.assertEqual([clip["name"] for clip in told(self.work / "Trio" / "Trio.glb")["animations"]], ["Play"])

    def test_shapes_that_undo_each_other_both_survive(self):
        self.assertIn("1 movement, and everything stays where it belongs", self.game("Drum.blend"))
        for name in ("Drum.glb", "Drum_lod1.glb", "Drum_lod2.glb"):
            file = told(self.work / "Drum" / name)
            for target in file["meshes"][0]["primitives"][0]["targets"]:
                box = file["accessors"][target["POSITION"]]
                self.assertGreater(max(map(abs, box["min"] + box["max"])), 0.3, name)

    def test_shapes_that_follow_by_time_stay_as_they_stand(self):
        self.assertIn("Timed: shapes that follow one another by time", self.game("Timed.blend"))
        self.assertAlmostEqual(max(x for x, y, z in points(self.work / "Timed" / "Timed.glb")), 1, places=2)

    def test_a_tube_keeps_the_rings_it_bends_at(self):
        for name, long in ("Worm", 1), ("Jointed worm", 4):  # the second at half the pace, and twice
            said = self.game(f"{name}.blend")
            file = told(self.work / name / f"{name}.glb")
            self.assertEqual([clip["name"] for clip in file["animations"]], ["Bend"], name)
            self.assertAlmostEqual(seconds(file, file["animations"][0]), long, places=2)
            rings = {round(y, 2) for x, y, z in points(self.work / name / f"{name}.glb") if 0.7 < y < 1.3}
            self.assertGreaterEqual(len(rings), 2, name)  # straight, it looks the same without any
            self.assertIn("1 movement, and everything stays where it belongs", said)

    def test_it_says_which_movement_it_cannot_carry_or_compare(self):
        said = self.game("Growing.blend", "--tex", "128")
        self.assertIn("Steps gains or loses faces as it moves", said)
        self.assertIn("not compared", said)
        self.assertNotIn("everything stays where it belongs", said)

    def test_a_mouth_that_opens_comes_along_with_the_teeth_behind_it(self):
        said = self.game("Talker.blend")
        self.assertIn("1 movement, and everything stays where it belongs", said)
        for name in ("Talker.glb", "Talker_lod1.glb", "Talker_lod2.glb"):
            file = told(self.work / "Talker" / name)
            self.assertEqual([clip["name"] for clip in file["animations"]], ["Talk"], name)
            shapes = [mesh.get("extras", {}).get("targetNames", []) for mesh in file["meshes"]]
            self.assertCountEqual(shapes, [["Open"], []], name)  # the head, and what stands behind its closed lips

    def test_a_body_can_bend_and_change_its_shape(self):
        said = self.game("Puffing.blend")
        self.assertLess(float(re.search(r"by ([\d.]+)% at its worst", said).group(1)), 10, said)
        file = told(self.work / "Puffing" / "Puffing.glb")
        worn = [(part["attributes"].keys() >= {"JOINTS_0", "WEIGHTS_0"}, len(part.get("targets", []))) for mesh in file["meshes"] for part in mesh["primitives"]]
        self.assertCountEqual(worn, [(True, 1), (True, 0)])

    def test_a_part_left_behind_in_motion_is_named(self):
        for original in "Worm.blend", "Worm on a floor.blend":  # what isn't part of it makes no difference
            saw = self.blender("behind.py", original, "Stuck.glb", "Worm", "Eye")
            self.assertEqual((saw["gone"], saw["compared"]), ([], 1))
            self.assertEqual([part for _, _, part, _ in saw["behind"]], ["Eye"], original)
        saw = self.blender("behind.py", "Sprout.blend", "Budless.glb", "Pot", "Bud")  # it has no size until it grows
        self.assertEqual([part for _, _, part, _ in saw["behind"]], ["Bud"])

    def test_who_made_it_goes_along_where_somebody_said_so(self):
        about = lambda name: [told(self.work / name / f"{name}{end}.glb")["asset"] for end in ("", "_lod1", "_lod2", "_collision")]
        self.game("Budless.glb", "--tex", "128")
        for asset in about("Budless"):
            self.assertFalse(asset.keys() & {"copyright", "extras"}, asset)
        self.game("Budless.glb", "--tex", "128", "--by", "Ada", "--licence", "CC BY 4.0")
        for asset in about("Budless"):
            self.assertEqual((asset["copyright"], asset["extras"]), ("Ada, CC BY 4.0", {"author": "Ada", "license": "CC BY 4.0"}))
        # What a file says of itself goes along, and whoever works on it comes after whoever made it.
        data = (self.work / "Budless.glb").read_bytes()
        size, file = struct.unpack_from("<I", data, 12)[0], told(self.work / "Budless.glb")
        says = {"author": "Ada", "license": "CC BY 4.0", "source": "https://example.org/pot", "title": "Pot"}
        file["asset"].update(copyright="© 2031 Ada", extras={**says, "exported": {"by": "a robot"}, "licence": 7})
        text = json.dumps(file).encode()
        text += b" " * (-len(text) % 4)
        (self.work / "Found.glb").write_bytes(struct.pack("<4sIIII", b"glTF", 2, len(data) - size + len(text), len(text), 0x4E4F534A) + text + data[20 + size :])
        self.game("Found.glb", "--tex", "128", "--by", "Bo", "--licence", "CC BY 4.0")
        for asset in about("Found"):
            self.assertEqual((asset["copyright"], asset["extras"]), ("© 2031 Ada", {**says, "author": "Ada, Bo"}))
        self.assertIn("error: Found.glb says it's under CC BY 4.0", self.game("Found.glb", "--licence", "CC0", ok=False))
        self.assertEqual(list(self.work.rglob("*.making.jsonl")), [])  # nobody noted how these were made, and a record that begins with their export would be wrong

    def test_drawn_colours_and_both_kinds_of_outline_look_the_same(self):
        said = self.game("Drawn.blend")
        self.assertNotIn("LOOKS", said)
        self.assertLess(float(re.search(r"by ([\d.]+)% at its worst", said).group(1)), 10, said)
        for material in told(self.work / "Drawn" / "Drawn.glb")["materials"]:
            self.assertIn("KHR_materials_unlit", material["extensions"])

    def test_an_outline_on_its_own_is_a_model_too(self):
        self.game("Outline.blend")

    def test_drawn_colours_can_be_painted(self):
        said = self.game("Drawn.blend", "--paint", self.work / "Strokes.png", "--paint", "#59cb3f=0,0,1024,1024", "--name", "Painted ball")
        self.assertIn("painted #59cb3f", said)
        self.assertTrue((self.work / "Drawn" / "paint.png").is_file())  # where each colour came from
        said = self.game("Door.blend", "--paint", self.work / "Strokes.png", "--paint", "#bc9559=none", "--paint", "#e7cb7c=none", "--name", "Bare door")
        self.assertIn("one flat colour each", said)  # a picture of which nothing was used

    def test_direct_export_chooses_a_device_even_without_proofs(self):
        self.assertTrue(self.blender("ship.py"))

    def test_the_processor_draws_the_proofs_and_bakes_when_asked(self):
        said = self.game(HERE / "processor.py", "--engine", "cpu", "--tex", "128")
        heard = {line for line in said.splitlines() if line.startswith("DEVICE ")}
        self.assertEqual(heard, {"DEVICE render CPU NONE False", "DEVICE bake CPU NONE False"}, said)
        self.assertTrue((self.work / "processor" / "before-after.png").is_file())

    def test_patterns_twins_and_lit_pictures_survive(self):
        said = self.game("Stall.blend")
        self.assertLess(float(re.search(r"by ([\d.]+)% at its worst", said).group(1)), 15, said)
        self.assertIn("Ball -2", said)  # sealed in the crate
        # The page holds both against each other from all sides, and shows the lighter copies and the paint as well.
        page = self.page("Stall")
        names = [says for says, _ in page]
        sides = [f"{side}, the {which}" for side in ("Front-left", "Left", "Back", "Front") for which in ("original", "game file")]
        self.assertEqual(names[:8], sides)
        self.assertRegex(" ".join(names[8:10]), r"^[\w-]+, where the two are least alike, the original [\w-]+, where the two are least alike, the game file$")
        self.assertEqual(names[10:14], [f"{side}, the mesh of the game file" for side in ("Front-left", "Left", "Back", "Front")])
        self.assertEqual(names[14:], [f"Stall{end}.glb, half painted and half as a mesh" for end in ("_lod1", "_lod2")] + ["The picture with its colours"])
        # Looking at the files it made leaves nothing behind in the one that's kept.
        kept = self.blender("kept.py", self.work / "Stall" / "Stall.blend")
        self.assertEqual([name for name in kept["materials"] + kept["images"] if re.search(r"\.\d{3}$", name)], [])
        self.assertEqual(kept["size"], [1920, 1080])
        self.assertTrue(all(float(share) > 0.02 for _, share in page), page)  # something is to be seen on each
        self.assertTrue([x for x, y, z in points(self.work / "Stall" / "Stall.glb") if y < 0.7 and x > 1.6], "its twin is gone as well")
        self.assertTrue(any("emissiveTexture" in material for material in told(self.work / "Stall" / "Stall.glb")["materials"]))

    def test_what_gets_lost_is_told_whatever_its_colour(self):
        said = self.game("Slate.blend", "--tris", "32", "--tex", "128")
        worst, view = re.search(r"by (\d+)% at its worst, framed in the view ([\w-]+)", said).groups()
        self.assertGreater(int(worst), 20, said)
        page = re.search(r"^picture: (.+)", said, re.MULTILINE).group(1)
        self.assertTrue(Path(self.work, page).samefile(self.work / "Slate" / "before-after.png"))
        names = [says for says, _ in self.page("Slate")]
        self.assertIn(f"{view.capitalize()}, where the two are least alike, the game file", names)

    def test_a_picture_the_model_uses_is_not_written_over(self):
        for model in "Linked.blend", "Twin.blend", "Fetched/Fetched.gltf":
            name = Path(model).stem
            own = self.work / name / "textures" / f"{name}_color.png"
            before = own.read_bytes()
            self.assertIn("stays as it is", self.game(model, ok=False))
            self.assertEqual(own.read_bytes(), before, model)

    def test_a_lamp_in_a_lit_scene_keeps_its_glow(self):
        self.game("Lamp.blend")
        materials = told(self.work / "Lamp" / "Lamp.glb")["materials"]
        self.assertTrue(any(any(m.get("emissiveFactor", [0])) or "emissiveTexture" in m for m in materials), materials)

    def test_a_small_thing_is_still_there_from_afar(self):
        self.game("Knob.blend")

    def test_imported_lamps_keep_their_intensity_and_reach(self):
        # Author the glTF values here so the test does not depend on Blender's light conversions.
        path = self.work / "Beacon.gltf"
        file = json.loads(path.read_text())
        extension = "KHR_lights_punctual"
        file.setdefault("extensionsUsed", []).append(extension)
        lights = [{"type": "point", "intensity": 12, "range": 3}, {"type": "spot", "spot": {}}]
        file.setdefault("extensions", {})[extension] = {"lights": lights}
        for i in range(len(lights)):
            file["scenes"][file.get("scene", 0)]["nodes"].append(len(file["nodes"]))
            file["nodes"].append({"translation": [0, 0.25, 0], "extensions": {extension: {"light": i}}})
        path.write_text(json.dumps(file))
        self.game(path.name, "--tex", "128")
        for name in ("Beacon.glb", "Beacon_lod1.glb", "Beacon_lod2.glb"):
            result = told(self.work / "Beacon" / name)
            lamps = result["extensions"][extension]["lights"]
            attached = [lamps[node["extensions"][extension]["light"]] for node in result["nodes"] if extension in node.get("extensions", {})]
            self.assertCountEqual([lamp["type"] for lamp in attached], ["point", "spot"])
            for lamp in attached:
                point = lamp["type"] == "point"
                self.assertAlmostEqual(lamp.get("intensity", 1), 12 if point else 1, places=4, msg=name)
                self.assertEqual(lamp.get("range"), 3 if point else None, name)

    def test_the_proof_compares_both_at_rest(self):
        for model in "Chest.blend", "Ajar.blend", "Playing.blend":  # saved with its lid shut, saved with it open, and with two clips that both hold it
            said = self.game(model)
            worst = float(re.search(r"by ([\d.]+)% at its worst", said).group(1))
            self.assertLess(worst, 10, said)  # an open lid beside a shut one differs by far more

    def test_a_finished_painting_keeps_its_fineness(self):
        self.game("Painted.blend")
        told_of = json.loads((self.work / "Painted" / "Painted.json").read_text())
        self.assertGreaterEqual(told_of["texture"], 1024)
        self.game("Painted.blend", "--tex", "128")

    def test_glass_stays_clear_and_what_is_inside_stays_in(self):
        said = self.game("Case.blend")
        self.assertIn("see-through, so it keeps its own material", said)
        file = told(self.work / "Case" / "Case.glb")
        ways = {material["name"]: material.get("alphaMode", "OPAQUE") for material in file["materials"]}
        self.assertEqual(ways, {"Case": "OPAQUE", "Glass": "BLEND", "Smoke": "BLEND"})
        glass = next(material for material in file["materials"] if material["name"] == "Glass")
        self.assertAlmostEqual(glass["pbrMetallicRoughness"]["baseColorFactor"][3], 0.2, places=3)
        worn = {material: sum(file["accessors"][p["indices"]]["count"] // 3 for mesh in file["meshes"] for p in mesh["primitives"] if file["materials"][p["material"]]["name"] == material) for material in ways}
        self.assertEqual((worn["Glass"], worn["Smoke"]), (10, 2))
        self.assertGreater(worn["Case"], 60)  # the iron foot is two, and the rest is the gem inside

    def test_see_through_dots_stay_as_see_through_from_afar(self):
        self.game("Fence.blend")
        for name in ("Fence.glb", "Fence_lod1.glb", "Fence_lod2.glb"):
            for wide, high, red, green, blue, alpha in self.blender("pictures.py", self.work / "Fence" / name).values():
                self.assertAlmostEqual(alpha, 0.5, places=1, msg=name)
                if "lod" in name:
                    self.assertGreater(red, 0.95, name)
                    self.assertLess(green, 0.1, name)

    def test_a_door_is_no_backdrop_because_its_knob_is_small(self):
        self.assertNotIn("set aside", self.game("Door.blend"))
        file = told(self.work / "Door" / "Door.glb")
        self.assertAlmostEqual(max(box["max"][1] - box["min"][1] for box in file["accessors"] if box["type"] == "VEC3" and "max" in box), 2, places=2)

    def test_a_studio_floor_stays_out_unless_it_is_named(self):
        self.assertIn("set aside as the backdrop it was photographed on: Studio floor", self.game("Photographed.blend"))
        self.assertNotIn("set aside", self.game("Photographed.blend", "--only", "Door", "--only", "Studio floor"))


if __name__ == "__main__":
    unittest.main()
