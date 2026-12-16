"""Runs move.py the way a person would, then plays the result back in a fresh Blender."""

import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "motion"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"
PIECES = HERE / "pieces.py"
JOINTS = {f"Pad{i}": dict(at=[x, y, 0.54], parts=f"Leg{i}") for i, (x, y) in enumerate([(-0.38, -0.16), (0.38, -0.16), (0, 0.28)])}
ARMS = {
    "Wheel": dict(at=[0.9, 0, 0.7], parts="DialMark"),
    "Upper": dict(at=[0, 0, 0.7], parts="Elbow"),
    "Lever": dict(at=[0.5, 0, 1.3], parent="Upper", parts="Tip"),
}
TURN = {"turn": {"Wheel": [[0, 0, 0, 0], [1, 0, 360, 0]]}, "pins": {"Lever": dict(at=[1, 0, 0.7], on="Wheel", links=2)}}
STEP = {"speed": 0.2, "feet": {"Pad0": 0, "Pad1": 0.25, "Pad2": 0.5}, "duty": 0.5, "lift": 0.1}


def header(file):
    with file.open("rb") as f:
        size = struct.unpack("<4sIIII", f.read(20))[3]
        return json.loads(f.read(size))


class Motion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.plan = self.work / "moves.json"
        self.source = self.work / "three.blend"

    def cli(self, cmd, *args, ok=True):
        result = subprocess.run([sys.executable, KIT / cmd, *args], text=True, capture_output=True, cwd=self.work)
        text = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, ok, text)
        return text

    def build(self, joints, clips):
        self.plan.write_text(json.dumps(dict(joints=joints, clips=clips)))
        return self.cli("move.py", PIECES, self.plan, "-o", self.source)

    def positions(self, path, name):
        out = self.work / "points.json"
        self.cli("run.py", HERE / "readback.py", path, name, out)
        return json.loads(out.read_text())

    def test_three_supports_and_reopen(self):
        self.build(JOINTS, {"Step": STEP, "Wait": {"seconds": 2, "wave": {"Body": [0, 0, 7]}}})
        before = self.source.read_bytes()
        msg = self.cli("look.py", self.source, "--clip", "Step", "--facts", "--foot", "--travel", ".2", "--meant", "plain=only movement is tested")
        for key in JOINTS:
            self.assertIn(key + " is down", msg)
        glb = self.work / "extra.glb"
        self.cli("move.py", self.source, "--walk", ".2", "--seconds", "1", "-o", glb)
        self.assertEqual(before, self.source.read_bytes())
        self.assertCountEqual([a["name"] for a in header(glb)["animations"]], ["Step", "Wait", "Walk"])
        frames = self.positions(glb, "Step")
        for j, begin in enumerate([0, 6, 12]):
            name = f"Pad{j}"
            x, y, z = frames[begin][name]
            for i in range(13):
                p = frames[begin + i][name]
                # A half-second plant counters ten centimetres of travel. A rigid pad stays upright.
                self.assertAlmostEqual(p[0], x, delta=0.00005)
                self.assertAlmostEqual(p[1], y + 0.2 * i / 24, delta=0.00005)
                self.assertAlmostEqual(p[2], 0.275, delta=0.00005)
            self.assertAlmostEqual(frames[(begin + 18) % 24][name][2], 0.375, delta=0.00005)
            self.assertLess(math.dist(frames[0][name], frames[-1][name]), 0.00005)

    def test_separate_soles_keep_their_old_driver(self):
        joints = {}
        for i, spec in enumerate(JOINTS.values()):
            x, y, _ = spec["at"]
            joints[f"Top{i}"] = {"at": [x, y, 1.1]}
            joints[f"Shin{i}"] = dict(at=[x, y + 0.2, 0.75], end=[x, y, 0.45], parent=f"Top{i}", parts=spec["parts"])
        self.build(joints, {"Rest": {"move": {"Shin0": [[0, 0, 0, 0], [1, 0.1, 0, 0]]}}})
        glb = self.work / "soles.glb"
        self.cli("move.py", self.source, "--walk", ".2", "--soles", "-o", glb)
        rest = self.positions(glb, "Rest")
        self.assertAlmostEqual(rest[24]["Sole Shin0"][0], -0.28, delta=0.0001)
        step = self.positions(glb, "Walk")
        for i in range(3):
            pts = [pose[f"Sole Shin{i}"] for pose in step]
            self.assertAlmostEqual(min(p[2] for p in pts), 0.275, delta=0.0001)
            self.assertGreater(max(p[2] for p in pts), 0.30)
            self.assertLess(math.dist(pts[0], pts[-1]), 0.0001)

    def test_moving_target_and_unreachable(self):
        self.plan.write_text(json.dumps(dict(joints=ARMS, clips={"Cycle": TURN})))
        glb = self.work / "motion.glb"
        self.cli("move.py", PIECES, self.plan, "-o", glb)
        poses = self.positions(glb, "Cycle")
        self.assertAlmostEqual(poses[12]["Wheel"][0], 0.8, delta=0.0001)
        for frame in poses:
            x, y, z = frame["Wheel"]
            # Rod tip sits in front of the wheel. X and Z agree, Y stays 10 cm apart.
            self.assertLess(math.dist(frame["Lever"], (x, y - 0.1, z)), 0.0001)
            self.assertAlmostEqual(math.dist(frame["Upper"], [0, 0, 0.7]), math.hypot(0.5, 0.6), delta=0.0001)
        broken = dict(TURN, move={"Wheel": [[0, 0, 0, 0], [1, 3, 0, 0]]})
        self.plan.write_text(json.dumps(dict(joints=ARMS, clips={"Long": broken})))
        error = self.cli("move.py", PIECES, self.plan, "-o", self.source, ok=False)
        self.assertIn("cannot reach", error)
        self.assertNotIn("Traceback", error)
        self.assertFalse(self.source.exists())

    def test_guard_original_and_action(self):
        self.build(JOINTS, {"Walk": STEP})
        before = self.source.read_bytes()
        self.assertIn("stays as it is", self.cli("move.py", self.source, "--walk", ".2", "-o", self.source, ok=False))
        self.assertIn("already exists", self.cli("move.py", self.source, "--walk", ".2", ok=False))
        self.assertEqual(before, self.source.read_bytes())
        self.plan.write_text(json.dumps({"clips": {"Walk": {"base": "Walk", "wave": {"Body": [0, 0, 9]}}}}))
        out = self.work / "added.glb"
        self.cli("move.py", self.source, self.plan, "-o", out)
        g = header(out)
        self.assertEqual([a["name"] for a in g["animations"]], ["Walk"])
        self.assertAlmostEqual(max(g["accessors"][s["input"]]["max"][0] for s in g["animations"][0]["samplers"]), 1)
        poses = self.positions(out, "Walk")
        self.assertAlmostEqual(poses[6]["Pad0"][1], -0.16, delta=0.0001)

    def test_connected_skin_and_scale(self):
        self.plan.write_text(
            json.dumps(
                {
                    "joints": {"Body": {"at": [0, 0, 0], "end": [0, 0, 0.5]}, "Tip": {"at": [0, 0, 0.5], "end": [0, 0, 1]}},
                    "skin": ["Fin"],
                    "clips": {"Flutter": {"wave": {"Tip": [0, 35, 0]}}},
                }
            )
        )
        glb = self.work / "fin.glb"
        self.cli("move.py", HERE / "skin.py", self.plan, "-o", glb)
        waves = self.positions(glb, "Flutter")
        self.assertGreater(waves[6]["Tip"][0], 0.05)
        self.assertLess(waves[18]["Tip"][0], -0.05)
        self.assertLess(abs(waves[6]["Body"][0]), 0.04)

        # The mark is .1 m right of its pivot. Only its horizontal size changes.
        self.plan.write_text(
            json.dumps({"joints": ARMS, "clips": {"Blink": {"scale": {"Wheel": [[0, 1, 1, 1], [0.5, 0.12, 1, 1], [1, 1, 1, 1]]}}}})
        )
        self.cli("move.py", PIECES, self.plan, "-o", glb)
        poses = self.positions(glb, "Blink")
        self.assertAlmostEqual(poses[12]["Wheel"][0], 0.912, delta=0.0001)
        self.assertAlmostEqual(poses[24]["Wheel"][0], 1, delta=0.0001)

    def test_a_scene_in_centimetres_moves_like_one_in_metres(self):
        self.plan.write_text(json.dumps(dict(joints=JOINTS, clips={"Step": STEP})))
        poses = []
        for scene in PIECES, HERE / "centimetres.py":
            glb = self.work / (scene.stem + ".glb")
            self.cli("move.py", scene, self.plan, "-o", glb)
            poses.append(self.positions(glb, "Step"))
        for metres, centimetres in zip(*poses):
            for name in JOINTS:
                self.assertLess(math.dist(metres[name], centimetres[name]), 0.0001)

    def test_a_walk_names_the_limb_it_leaves_out(self):
        raised = self.work / "raised.blend"
        self.plan.write_text(json.dumps(dict(joints=JOINTS, clips={"Wait": {"wave": {"Body": [0, 0, 7]}}})))
        self.cli("move.py", HERE / "raised.py", self.plan, "-o", raised)
        said = self.cli("move.py", raised, "--walk", ".2", "-o", self.work / "two.glb")
        self.assertRegex(said, r"takes no steps, because it isn't on the ground: Pad2 \([\d.]+ m up\)")
        self.assertNotIn("takes no steps", self.cli("move.py", raised, "--walk", ".2", "--feet", "Pad0", "Pad1", "Pad2", "-o", self.work / "three.glb"))

    def test_morph_only_timeline(self):
        model = self.work / "pulse.blend"
        self.cli("run.py", HERE / "morph.py", model)
        msg = self.cli("look.py", model, "--facts", "--meant", "plain=only movement is tested")
        self.assertIn("Timeline 1.00 s", msg)

    def test_preserve_object_motion(self):
        self.build(JOINTS, {"Step": STEP})
        travel = self.work / "travel.blend"
        self.cli("run.py", HERE / "attachment.py", self.source, travel, "travel")
        self.plan.write_text(json.dumps({"clips": {"Step": {"base": "Step", "wave": {"Body": [0, 0, 9]}}}}))
        error = self.cli("move.py", travel, self.plan, "-o", self.source, ok=False)
        self.assertIn("armature object", error)

    def test_game_pipeline_and_crossing_meshes(self):
        self.build(JOINTS, {"Step": STEP})
        attached = self.work / "attached.blend"
        self.cli("run.py", HERE / "attachment.py", self.source, attached, "rigid")
        self.cli("game.py", attached, "--tex", "512")
        for suffix in ["", "_lod1", "_lod2"]:
            path = self.work / "game" / ("attached" + suffix + ".glb")
            g = header(path)
            self.assertEqual([a["name"] for a in g["animations"]], ["Step"])
            self.assertTrue(g["skins"])
            if not suffix:
                # Nine six-sided cubes. Both diagonals have the same bounding box.
                count = sum(g["accessors"][p["indices"]]["count"] for m in g["meshes"] for p in m["primitives"])
                self.assertEqual(count, 9 * 6 * 6)
                poses = self.positions(path, "Step")
                self.assertAlmostEqual(poses[0]["Pad0"][1], -0.21, delta=0.0001)
                self.assertAlmostEqual(poses[12]["Pad0"][1] - poses[0]["Pad0"][1], 0.1, delta=0.0001)
