"""Drive look.py the way an agent does, on small models with planted faults. Requires Blender on PATH or BLENDER."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "skills/game-model/scripts/look.py"


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory(prefix="look fixtures ")
        cls.addClassCleanup(directory.cleanup)
        cls.files = Path(directory.name)
        blender = os.environ.get("BLENDER") or shutil.which("blender")
        if not blender:
            raise RuntimeError("Set BLENDER or put Blender on PATH to run the CLI tests.")
        result = subprocess.run(
            [
                blender,
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "4",
                "--python-exit-code",
                "1",
                "-P",
                HERE / "fixtures.py",
                "--",
                cls.files,
            ],
            capture_output=True,
            text=True,
            errors="replace",
            cwd=cls.files,
        )
        if result.returncode:
            raise RuntimeError(result.stdout[-2000:] + result.stderr[-2000:])

    def cli(self, *args, fails=False, script=SCRIPT):
        p = subprocess.run(
            [sys.executable, script, *args], cwd=self.files, capture_output=True, encoding="utf-8", errors="replace"
        )
        self.assertEqual(p.returncode != 0, fails, p.stdout + p.stderr)
        if fails:
            self.assertNotIn("Traceback", p.stderr)
            self.assertFalse(p.stdout)
            return p.stderr
        self.assertFalse(p.stderr)
        return p.stdout

    def test_inverted_and_open(self):
        report = self.cli("inverted.blend", "--facts")
        self.assertIn("inside out", report)
        self.assertIn("Inside", report)
        self.assertNotIn("worth a look", self.cli("hollow.blend", "--facts"))

    def test_duplicates(self):
        report = self.cli("duplicate.blend", "--facts")
        self.assertIn("24 triangles overlap on the same plane", report)
        self.assertIn("Inside 12", report)

    def test_separate_parts_are_quiet(self):
        self.assertNotIn("worth a look", self.cli("pair.blend", "--facts"))

    def test_morph(self):
        report = self.cli("morph.glb", "--facts")
        self.assertIn("Étire + 長", report)
        self.assertIn("stretches", report)
        self.assertIn("0.50 s", report)
        self.assertIn("--near", report)
        self.assertIn("8.00 m tall", self.cli("morph.glb", "--clip", "Étire + 長", "--time", ".5", "--facts"))

    def test_stationary_end(self):
        report = self.cli("cap.glb", "--facts")
        self.assertIn("otherwise still", report)
        self.assertIn("15.0 cm", report)

    def test_foot(self):
        report = self.cli("step.glb", "--clip", "Stride", "--foot", "Boot", "--travel", "0,-0.4", "--facts")
        self.assertIn("Boot is down 0.00–0.50 s, slides 10.0 cm, would hold at XY 0,-0.6 m/s", report)
        for name, speed in [("tiny_step.glb", "XY 0,-0.003 m/s"), ("giant_step.glb", "XY 0,-30 m/s")]:
            with self.subTest(name):
                self.assertIn(speed, self.cli(name, "--clip", "Stride", "--foot", "Boot", "--facts"))

    def test_every_foot(self):
        report = self.cli("walker.glb", "--clip", "Walk", "--foot", "--facts")
        feet = report[report.index("feet: ") :].splitlines()
        self.assertEqual(feet[0], "feet: Walk travelling at XY 0,-0.6 m/s")
        self.assertEqual(feet[1], "- Hind.L is down 0.50–1.00 s, slides 20.0 cm, would hold at XY 0,-0.2 m/s")
        self.assertEqual(len(feet), 5)
        for line in feet[2:]:
            self.assertRegex(line, r"^- (Front\.[LR]|Hind\.R) is down .* mm, would hold at XY 0,-0\.6 m/s$")

    def test_instances_and_scale(self):
        report = self.cli("kit.blend", "--facts")
        self.assertIn("8.00 m wide", report)
        self.assertIn("24 triangles", report)
        self.assertIn("2 parts, up to 2 draw calls, ", report)
        self.assertNotIn("worth a look", report)
        report = self.cli("centimetres.blend", "--facts")
        self.assertIn("2.0 cm tall", report)
        self.assertIn("Timeline", report)

    def test_errors(self):
        for args, message in [
            (["empty.blend"], "nothing to see"),
            (["block.glb", "--near", "Missing"], "Missing"),
            (["step.glb", "--clip", "Fly"], "Stride"),
            (["step.glb", "--clip", "Stride", "--time", "1.5"], "1.5"),
            (["block.glb", "--from", "0,0,1,2"], "--from"),
            (["block.glb", "--near", "0,0,0,-1"], "radius"),
            (["block.glb", "step.glb", "--clip", "Stride"], "--clip"),
            (["block.glb", "--beside", "missing.png"], "missing.png"),
            (["block.glb", "--beside", "two views.png", "-o", "two views.png"], "overwrite"),
            (["block.glb", "--beside", "two views.png", "--crop", "41,0,40,40"], "80 x 40"),
            (["block.glb", "--beside", "block.glb"], "picture"),
        ]:
            with self.subTest(args=args):
                self.assertIn(message, self.cli(*args, fails=True))

    def test_formats_and_static_rig(self):
        names = ["block." + ext for ext in ("glb", "blend", "obj", "fbx", "ply", "stl", "usd")]
        report = self.cli("--facts", *names, "skeleton.glb")
        for name in names:
            self.assertIn(name, report)
        self.assertEqual(report.count("2.00 m wide, 2.00 m deep, 2.00 m tall"), len(names) + 1)
        self.assertEqual(report.count("12 triangles"), len(names) + 1)
        self.assertIn("1 bone", report)
        self.assertNotIn("worth a look", report)

    def test_missing_map(self):
        report = self.cli("missing.blend", "--facts")
        self.assertIn("missing texture: Absent", report)

    def test_weights(self):
        self.assertIn("1 vertex has no positive weight", self.cli("unbound.blend", "--facts"))
        self.assertNotIn("worth a look", self.cli("bound.blend", "--facts"))

    def test_look_around(self):
        out = self.files / "around.png"
        report = self.cli("block.blend", "--from", "0,0", "--width", "800", "-o", out)
        # The cube spans 0..2 m. Stand above its roof, never inside.
        self.assertIn("viewpoint: 0,0,3.6 m", report)
        self.assertTrue(out.is_file())

    def test_interior_view_on_default_sheet(self):
        out = self.files / "room.png"
        report = self.cli("room.blend", "--width", "800", "-o", out)
        self.assertIn("viewpoint: 0,0,1.6 m", report)
        pixels = self.pixels(out, 800, 720)
        # The only red block is inside an opaque room, directly ahead.
        r, g, b = pixels(100, 420)
        self.assertGreater(r, max(g, b) + 0.5)

    def test_beside_crop_clay_and_named_region(self):
        out = self.files / "pair.png"
        self.cli(
            "opposite.blend",
            "--beside",
            "two views.png",
            "--crop",
            "40,0,40,40",
            "--near",
            "Target",
            "--as",
            "clay",
            "--width",
            "800",
            "-o",
            out,
        )
        pixels = self.pixels(out, 1600, 800)
        # Both tightly framed squares should reach the edges with the same small margin.
        for x in (30, 400, 760):
            self.assertGreater(pixels(x, 200)[0], 0.9)
            self.assertGreater(pixels(x, 600)[2], 0.9)
            r, g, b = pixels(800 + x, 400)
            self.assertLess(abs(g - r), 0.15)
            self.assertGreater(r, 0.54)
        self.assertLess(pixels(810, 400)[0], 0.54)

    def test_beside_preserves_aspect_and_side(self):
        out = self.files / "side by side.png"
        self.cli(
            "opposite.blend",
            "--beside",
            "two views.png",
            "--view",
            "right",
            "--near",
            "Target",
            "--width",
            "800",
            "-o",
            out,
        )
        pixels = self.pixels(out, 1600, 800)
        self.assertGreater(pixels(200, 240)[1], 0.9)
        self.assertAlmostEqual(pixels(200, 240)[0], 128 / 255, delta=0.01)
        self.assertLess(pixels(200, 160)[1], 0.6)
        # From -X the green block hides the red one, from +X it's the reverse.
        r, g, b = pixels(1200, 400)
        self.assertGreater(g, r + 0.2)

    def test_guide_and_reprojection(self):
        guide, pair = self.files / "a view.png", self.files / "matched.png"
        self.cli("markers.blend", "--view", "front", "--as", "flat", "--width", "800", "-o", guide)
        original = self.pixels(guide, 800, 800)
        info = json.loads(self.cli(guide))
        self.assertEqual(info["width_px"], 800)
        self.assertEqual(info["style"], "flat")
        project = info["world_to_pixel"]

        def locate(x, y, z):
            return [a * x + b * y + c * z + d for a, b, c, d in project]

        red = locate(-0.62, -0.3, 1.35)
        blue = locate(-0.62, 0.3, 1.35)
        green = locate(0.7, 0.1, 0.85)
        self.assertAlmostEqual(blue[2] - red[2], 0.6, places=5)
        self.assertLess(red[0], green[0])
        self.assertLess(red[1], green[1])
        self.assertAlmostEqual(red[0], blue[0], places=3)
        self.assertAlmostEqual(red[1], blue[1], places=3)
        # The guide must not have a label or a line around it.
        for x in range(800):
            for y in (1, 12, 23, 35, 799):
                self.assertAlmostEqual(original(x, y)[0], original(400, 1)[0], delta=0.02)
        self.cli("larger.blend", "--view", guide, "--beside", guide, "-o", pair)
        pixels = self.pixels(pair, 1600, 800)
        y = round(red[1])
        for offset in (0, 800):
            hits = [x for x in range(800) if pixels(offset + x, y)[0] > 0.95]
            self.assertAlmostEqual((min(hits) + max(hits)) / 2, red[0], delta=1)
            self.assertAlmostEqual(len(hits), 0.36 * 800 / info["ortho_width_m"], delta=2)
            for dy in (-40, 0, 40):
                # sRGB display value of the linked 0.25 linear green, without shading.
                r, g, b = pixels(offset + round(green[0]), round(green[1]) + dy)
                self.assertAlmostEqual(g, 0.537, delta=0.015)
                self.assertLess(r + b, 0.02)
        # Green grows on the right while the projected red edges stay put.
        x, y, _ = locate(0.7, 0.1, 1.14)
        self.assertGreater(pixels(round(x), round(y))[0], 0.2)
        self.assertLess(pixels(800 + round(x), round(y))[0], 0.02)
        for x in range(0, 800, 23):
            for y in range(0, 800, 17):
                self.assertEqual(original(x, y), pixels(x, y))

    def test_saved_pose_and_another_moment(self):
        guide, out = self.files / "stretch.png", self.files / "different.png"
        self.cli(
            "morph.glb",
            "--clip",
            "Étire + 長",
            "--time",
            ".5",
            "--view",
            "left",
            "--as",
            "clay",
            "--width",
            "800",
            "-o",
            guide,
        )
        info = json.loads(self.cli(guide))
        self.assertEqual(info["seconds"], 0.5)
        self.assertEqual(info["clip"], "Étire + 長")
        self.assertIn("at 0.5 s", self.cli("morph.glb", "--view", guide, "-o", out))
        self.assertEqual(json.loads(self.cli(out)), info)
        self.cli("morph.glb", "--view", guide, "--time", "0", "--beside", guide, "-o", out)
        pixels = self.pixels(out, 1600, 800)
        # Eight-metre tower, then its two-metre rest height in the same frame.
        self.assertGreater(pixels(400, 200)[0], pixels(1200, 200)[0] + 0.08)
        self.assertAlmostEqual(pixels(400, 680)[0], pixels(1200, 680)[0], delta=0.025)

    def test_missing_or_misused_guide(self):
        guide = self.files / "lock.png"
        self.cli("block.glb", "--view", "top", "--width", "800", "-o", guide)
        self.assertIn("original PNG", self.cli("two views.png", fails=True))
        self.assertIn("overwrite", self.cli("block.glb", "--view", guide, "-o", guide, fails=True))
        self.assertIn("--near", self.cli("block.glb", "--view", guide, "--near", "X", fails=True))
        self.assertIn("square", self.cli("block.glb", "--view", guide, "--beside", "two views.png", fails=True))
        self.assertIn("--time", self.cli("step.glb", "--view", "front", "--clip", "Stride", fails=True))

    def test_every_clip(self):
        out = self.files / "all.png"
        report = self.cli("many.gltf", "--width", "800", "-o", out)
        for i in range(13):
            self.assertIn(f"Take {i:02d} 1.00 s", report)
        # Two overview rows plus thirteen strips, all with a model on screen.
        pixels = self.pixels(out, 800, 1620)
        for i in range(13):
            self.assertGreater(pixels(50, 370 + i * 100)[0], 0.55)

    def test_graphics_fallback(self):
        # Simulate an accessible GPU whose render is cancelled. A new process
        # has to run the real worker, read the file and finish on CPU.
        folder = self.files / "graphics"
        folder.mkdir()
        shutil.copy(SCRIPT, folder)
        (folder / "scene.py").write_text(
            f"""import bpy, gpu, json, runpy, sys
from pathlib import Path
sys.dont_write_bytecode = True
work = Path(sys.argv[-1])
engine = json.loads((work / "request.json").read_text())["engine"]
if engine == "auto":
    glob = Path.glob
    Path.glob = lambda p, pattern: [work] if p == Path("/dev") else glob(p, pattern)
    gpu.init = lambda: None
    gpu.platform.device_type_get = lambda: "NVIDIA"
    class Cancel:
        def render(self, **kwargs):
            if bpy.context.scene.render.engine == "BLENDER_EEVEE":
                (work / "attempted").touch()
            return {{"CANCELLED"}}
    bpy.ops.render = Cancel()
else:
    assert engine == "cpu" and (work / "attempted").is_file()
runpy.run_path({str(SCRIPT.parent / "scene.py")!r}, run_name="__main__")
""",
            encoding="utf-8",
        )
        out = folder / "result.png"
        report = self.cli("block.glb", "--width", "800", "-o", out, script=folder / SCRIPT.name)
        self.assertIn("retried on the CPU", report)
        self.assertIn("CYCLES", report)
        self.assertTrue(out.is_file())

    def test_public_entry_and_output_safety(self):
        self.assertIn("--near", self.cli("--help"))
        folder = self.files / "installed tool"
        folder.mkdir()
        for source in SCRIPT.parent.glob("*.py"):
            shutil.copy(source, folder)
        asset = self.files / "l'été • [42].glb"
        shutil.copy(self.files / "block.glb", asset)
        before = hashlib.sha256(asset.read_bytes()).digest()
        dest = self.files / "last good.png"
        dest.write_bytes(b"keep")
        broken = self.files / "broken.glb"
        broken.write_bytes(b"invalid")
        self.cli(broken, "-o", dest, fails=True)
        self.assertEqual(dest.read_bytes(), b"keep")
        self.cli(asset, "-o", asset, fails=True)
        report = self.cli(asset, "--width", "800", "--near", "Café + 青", "-o", dest, script=folder / SCRIPT.name)
        self.assertIn("picture: " + str(dest), report)
        self.assertTrue(dest.read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(hashlib.sha256(asset.read_bytes()).digest(), before)
        self.assertFalse((folder / "__pycache__").exists())

    def test_reference_colours_and_sheet_content(self):
        # Same coloured cube, neutral floor and blue person. Test the rendered pixels,
        # not the material assignment or the presence of a file alone.
        for style in ("checker", "clay", "wire"):
            with self.subTest(style=style):
                path = self.files / (style + ".png")
                self.cli("block.glb", "--as", style, "--width", "800", "-o", path)
                pixels = self.pixels(path, 800, 320)
                person = [pixels(x, y) for y in range(218, 262) for x in range(510, 526)]
                floor = [pixels(x, y) for y in range(300, 315) for x in range(483, 633)]
                self.assertGreater(sum(b - r > 0.13 for r, g, b in person), 100)
                self.assertGreater(sum(0.04 < b - r < 0.14 and b < 0.4 for r, g, b in floor), 0.85 * len(floor))
                centre = [pixels(x, y) for y in range(50, 110) for x in range(50, 110)]
                if style == "checker":
                    self.assertGreater(sum(g - r > 0.18 for r, g, b in centre), 500)
                else:
                    self.assertGreater(sum(abs(g - r) < 0.14 for r, g, b in centre), 0.8 * len(centre))
                    if style == "wire":
                        self.assertGreater(sum(r < 0.55 for r, g, b in centre), 10)

    def test_clay_light_reveals_curvature(self):
        out = self.files / "ball.png"
        self.cli("ball.blend", "--as", "clay", "--width", "800", "-o", out)
        pixels = self.pixels(out, 800, 320)

        # The light is above and to the left in the front tile. Both patches are
        # well within the same sphere, on opposite sides of the terminator.
        def patch(x, y):
            return sum(pixels(x + i, y + j)[1] for i in range(-3, 4) for j in range(-3, 4)) / 49

        self.assertGreater(patch(60, 60) - patch(100, 100), 0.25)

    def test_motion_sheet(self):
        out = self.files / "motion.png"
        text = self.cli("morph.glb", "--width", "800", "-o", out)
        self.assertIn("stretches", text)
        # Two overview rows, a strip of eight, then the reference and failure pairs.
        pixels = self.pixels(out, 800, 620)

        def bright(x):
            return sum(pixels(x + i, y)[0] > 0.65 for i in range(40, 60) for y in range(340, 416))

        self.assertGreater(bright(300), bright(0) * 2)

    def pixels(self, path, width, height):
        from array import array

        # Decode the CLI's saved PNG in another Blender process. Origin is bottom-left.
        expr = """import bpy,sys,array
im = bpy.data.images.load(sys.argv[-1])
im.colorspace_settings.name = 'Non-Color'
data = array.array('f', [0.0]) * len(im.pixels)
im.pixels.foreach_get(data)
with open(sys.argv[-1] + '.raw', 'wb') as out:
    data.tofile(out)
"""
        self.assertEqual(int.from_bytes(path.read_bytes()[16:20], "big"), width)
        self.assertEqual(int.from_bytes(path.read_bytes()[20:24], "big"), height)
        p = subprocess.run(
            [
                os.environ.get("BLENDER") or "blender",
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "-t",
                "4",
                "--python-exit-code",
                "1",
                "--python-expr",
                expr,
                "--",
                path,
            ],
            cwd=self.files,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 0, p.stdout[-1000:] + p.stderr[-1000:])
        data = array("f", Path(str(path) + ".raw").read_bytes())
        self.assertEqual(len(data), width * height * 4)

        def pixel(x, y):
            at = ((height - 1 - y) * width + x) * 4
            return data[at : at + 3]

        return pixel

    def test_blend_render_settings_and_floor(self):
        report = self.cli("helpers.blend", "--facts")
        self.assertIn("2.00 m wide", report)
        self.assertIn("12 triangles", report)
        self.assertIn("0 image textures", report)
        self.assertNotIn("worth a look", report)
        self.assertIn("Isolated", self.cli("through_hole.blend", "--facts"))
        report = self.cli("lifted.blend", "--facts", "--clip", "Timeline", "--foot", "Sole")
        self.assertIn("down 0.00–0.50 s", report)
        self.assertIn("XY 0,-0.6 m/s", report)
        self.assertNotIn("worth a look", report)

    def test_animation_reference(self):
        report = self.cli("two.gltf", "--clip", "Other", "--time", "0", "--facts")
        self.assertIn("7.00 m wide", report)
        self.assertIn("centred at X -2.5 m", report)
        self.assertIn("lowest point at ground level", report)
        self.assertIn("points finish up to 10.0 cm from where they started", self.cli("opposite.blend", "--facts"))
        report = self.cli("mid_stretch.blend", "--facts")
        self.assertIn("2.00 m tall", report)
        self.assertIn("stretches", report)

    def test_named_part_seen_from_its_side(self):
        out = self.files / "side.png"
        self.cli("opposite.blend", "--clip", "Timeline", "--near", "Target", "--width", "800", "-o", out)
        pixels = self.pixels(out, 800, 800)
        r, g, _ = pixels(100, 500)
        self.assertGreater(g, r + 0.2)
