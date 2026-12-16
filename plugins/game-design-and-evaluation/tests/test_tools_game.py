"""Runs game.py the way a maker would and checks the files a game would load against what was in the model."""

import json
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


def points(path):
    """Every point of a .glb, as it stands in the file."""
    data, file = path.read_bytes(), told(path)
    start = 28 + struct.unpack_from("<I", data, 12)[0]
    for mesh in file["meshes"]:
        for part in mesh["primitives"]:
            box = file["accessors"][part["attributes"]["POSITION"]]
            view = file["bufferViews"][box["bufferView"]]
            yield from struct.iter_unpack("<3f", data[start + view.get("byteOffset", 0):][: 12 * box["count"]])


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
        return said

    def test_a_lid_on_a_still_hinge_keeps_swinging(self):
        self.game("Chest.blend")
        for name in ("Chest.glb", "Chest_lod1.glb", "Chest_lod2.glb"):
            file = told(self.work / "Chest" / name)
            self.assertEqual([clip["name"] for clip in file["animations"]], ["Open"], name)
            moved = {file["nodes"][channel["target"]["node"]]["name"] for channel in file["animations"][0]["channels"]}
            self.assertEqual(moved, {"Lid turns"}, name)

    def test_clips_waiting_on_muted_tracks_come_along(self):
        self.game("Waiting.blend")
        self.assertCountEqual([clip["name"] for clip in told(self.work / "Waiting" / "Waiting.glb")["animations"]], ["Open", "Close"])

    def test_parts_that_share_a_movement_make_one_clip(self):
        said = self.game("Wings.blend")
        self.assertCountEqual([clip["name"] for clip in told(self.work / "Wings" / "Wings.glb")["animations"]], ["Flap", "Fold"])
        self.assertIn("2 movements, and everything stays where it belongs", said)

    def test_a_tube_keeps_the_rings_it_bends_at(self):
        said = self.game("Worm.blend")
        rings = {round(y, 2) for x, y, z in points(self.work / "Worm" / "Worm.glb") if 0.7 < y < 1.3}
        self.assertGreaterEqual(len(rings), 2)  # straight, it looks the same without any
        self.assertIn("1 movement, and everything stays where it belongs", said)

    def test_a_face_shape_does_not_spoil_the_body_it_is_on(self):
        said = self.game("Puffing.blend")
        self.assertIn("has face shapes, which this can't carry yet", said)
        self.assertLess(float(re.search(r"by ([\d.]+)% at its worst", said).group(1)), 10, said)

    def test_a_part_left_behind_in_motion_is_named(self):
        done = subprocess.run([sys.executable, KIT / "run.py", HERE / "behind.py", "Worm.blend", "Stuck.glb"], text=True, capture_output=True, cwd=self.work, timeout=600)
        gone, behind, compared = json.loads(re.search(r"FOUND (.*)", done.stdout).group(1))
        self.assertEqual((gone, compared), ([], 1))
        self.assertEqual([part for _, _, part, _ in behind], ["Eye"])

    def test_drawn_colours_and_both_kinds_of_outline_look_the_same(self):
        said = self.game("Drawn.blend")
        self.assertNotIn("LOOKS", said)
        self.assertLess(float(re.search(r"by ([\d.]+)% at its worst", said).group(1)), 10, said)
        for material in told(self.work / "Drawn" / "Drawn.glb")["materials"]:
            self.assertIn("KHR_materials_unlit", material["extensions"])

    def test_a_lamp_in_a_lit_scene_keeps_its_glow(self):
        self.game("Lamp.blend")
        materials = told(self.work / "Lamp" / "Lamp.glb")["materials"]
        self.assertTrue(any(any(m.get("emissiveFactor", [0])) or "emissiveTexture" in m for m in materials), materials)

    def test_the_proof_compares_both_at_rest(self):
        for model in "Chest.blend", "Ajar.blend", "Playing.blend":  # saved with its lid shut, saved with it open, and with two clips that both hold it
            said = self.game(model)
            worst = float(re.search(r"by ([\d.]+)% at its worst", said).group(1))
            self.assertLess(worst, 10, said)  # an open lid beside a shut one differs by far more

    def test_a_finished_painting_keeps_its_fineness(self):
        self.game("Painted.blend")
        told_of = json.loads((self.work / "Painted" / "Painted.json").read_text())
        self.assertGreaterEqual(told_of["texture"], 1024)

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

    def test_a_door_is_no_backdrop_because_its_knob_is_small(self):
        self.assertNotIn("set aside", self.game("Door.blend"))
        file = told(self.work / "Door" / "Door.glb")
        self.assertAlmostEqual(max(box["max"][1] - box["min"][1] for box in file["accessors"] if box["type"] == "VEC3" and "max" in box), 2, places=2)

    def test_a_studio_floor_stays_out_unless_it_is_named(self):
        self.assertIn("set aside as the backdrop it was photographed on: Studio floor", self.game("Photographed.blend"))
        self.assertNotIn("set aside", self.game("Photographed.blend", "--only", "Door", "--only", "Studio floor"))


if __name__ == "__main__":
    unittest.main()
