"""Films a small model the way a person would, and reads the GIF back with a decoder of its own."""

import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent / "film"
KIT = HERE.parents[1] / "skills" / "game-assets" / "scripts"


def unpack(data):
    """A GIF's LZW codes as the dots they stand for, 8 bits each."""
    bits = int.from_bytes(data, "little")
    table, size, last, dots = [], 9, b"", bytearray()
    while True:
        code = bits & ((1 << size) - 1)
        bits >>= size
        if code == 257:
            return bytes(dots)
        if code == 256:
            table, size, last = [bytes([i]) for i in range(256)] + [b"", b""], 9, b""
            continue
        entry = table[code] if code < len(table) else last + last[:1]
        dots += entry
        if last and len(table) < 4096:
            table.append(last + entry[:1])
        if len(table) == 1 << size and size < 12:
            size += 1
        last = entry


def frames(path):
    """Width, height and every whole picture of a GIF, each dot as (red, green, blue)."""
    data = path.read_bytes()
    assert data[:6] == b"GIF89a" and data[-1:] == b"\x3b", "not a whole GIF"
    wide, high = struct.unpack("<HH", data[6:10])
    palette = [tuple(data[13 + 3 * i : 16 + 3 * i]) for i in range(256)]
    at, clear, shown, pictures = 13 + 768, None, [(0, 0, 0)] * (wide * high), []

    def blocks(at):
        joined = b""
        while data[at]:
            joined += data[at + 1 : at + 1 + data[at]]
            at += 1 + data[at]
        return joined, at + 1

    while data[at] != 0x3B:
        if data[at] == 0x21:
            body, after = blocks(at + 2)
            if data[at + 1] == 0xF9:
                clear = body[3] if body[0] & 1 else None
            at = after
            continue
        x, y, w, _ = struct.unpack("<HHHH", data[at + 1 : at + 9])
        body, at = blocks(at + 11)
        for i, dot in enumerate(unpack(body)):
            if dot != clear:
                shown[(y + i // w) * wide + x + i % w] = palette[dot]
        pictures.append(list(shown))
    return wide, high, pictures


def red_box(wide, picture):
    """The left, top, right and bottom of everything red."""
    spots = [(i % wide, i // wide) for i, (r, g, b) in enumerate(picture) if r > 60 and r > 2 * max(g, b)]
    return min(x for x, _ in spots), min(y for _, y in spots), max(x for x, _ in spots), max(y for _, y in spots)


class Film(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        cls.run_kit("run.py", HERE / "models.py", cls.work)

    @classmethod
    def run_kit(cls, command, *args, **env):
        done = subprocess.run([sys.executable, KIT / command, *args], text=True, capture_output=True, cwd=cls.work, env=dict(os.environ, **env), timeout=600)
        if done.returncode:
            raise AssertionError(done.stdout + done.stderr)
        return done.stdout

    def leap(self, name, **env):
        self.run_kit("film.py", "Ball.glb", "--clip", "Leap", "--view", "front", "--pixels", "48x64", "--size", "48x64", "--fps", "12", "-o", name, **env)
        return frames(self.work / name)

    def test_the_whole_leap_stays_in_the_picture(self):
        wide, high, pictures = self.leap("leap.gif")
        self.assertEqual((wide, high, len(pictures)), (48, 64, 12))
        boxes = [red_box(wide, picture) for picture in pictures]
        heights = [bottom - top for _, top, _, bottom in boxes]
        self.assertLessEqual(max(heights) - min(heights), 2)  # whole in every picture, never cut off at the edge
        self.assertEqual(min(range(12), key=lambda i: boxes[i][1]), 6)
        self.assertGreater(boxes[0][1] - boxes[6][1], 4 * heights[0])  # it rises five times its own height
        self.assertGreater(min(top for _, top, _, _ in boxes), 0)
        self.assertLess(max(bottom for _, _, _, bottom in boxes), high - 1)

    def test_a_video_is_one_any_player_opens(self):
        self.run_kit("film.py", "Ball.glb", "--clip", "Leap", "--view", "front", "--size", "64x48", "--fps", "12", "-o", "leap.mp4")
        video = (self.work / "leap.mp4").read_bytes()
        self.assertEqual(video[4:8], b"ftyp")
        self.assertIn(b"avc1", video)

    def test_a_builder_without_a_cycles_card_gets_eevee_and_a_missing_object_is_retried(self):
        told = self.run_kit("film.py", HERE / "graphics.py", "--size", "48x48", "-o", "whole.png")
        self.assertIn("part of the model was missing", told)
        self.assertGreaterEqual(told.count("DREW BLENDER_EEVEE"), 3)

    def test_eevee_failure_tries_cycles_on_the_card_despite_device_keyframes(self):
        told = self.run_kit("film.py", HERE / "graphics.py", "--size", "48x48", "-o", "retry.png", FAIL_EEVEE="yes")
        self.assertIn("DREW BLENDER_EEVEE", told)
        self.assertIn("DREW CYCLES GPU", told)
        self.assertNotIn("DREW CYCLES CPU", told)

    def test_saved_video_and_crop_do_not_change_a_still(self):
        for command, args in (("film.py", ("--time", "0")), ("worlds", ("sand-sea", "--detail", "0.2", "--samples", "1"))):
            with self.subTest(command=command):
                out = self.work / (command + ".png")
                self.run_kit(command, *args, "Video.blend", "--engine", "cpu", "--size", "64x48", "-o", out)
                self.assertEqual(struct.unpack(">II", out.read_bytes()[16:24]), (64, 48))

    def test_a_black_layer_retry_reaches_the_film_worker_reply(self):
        told = self.run_kit("run.py", HERE / "notes.py", "Ball.glb")
        self.assertIn("DRAW GPU", told)
        self.assertIn("DRAW CPU", told)
        self.assertIn("black all over), so the processor drew it", told)

    def test_black_proofs_in_another_scene(self):
        told = self.run_kit("run.py", HERE / "library.py")
        self.assertIn("BLACK PROOFS", told)
        self.assertNotIn("gave up", told)

    def test_blenders_still_names(self):
        told = self.run_kit("run.py", HERE / "stills.py")
        self.assertIn("STILLS", told)

    def test_a_piece_without_area_needs_no_texels_and_the_processor_only_bakes(self):
        told = self.run_kit("run.py", HERE / "printing.py")
        before, after = told.split("BEGIN PRINT")
        self.assertNotIn("processor", before)
        self.assertEqual(after.count("processor bakes"), 1)
        self.assertIn("PRINTED", after)

    def test_a_black_frame_keeps_the_card_for_the_next_one(self):
        told = self.run_kit("film.py", HERE / "graphics.py", "--size", "48x48", "--fps", "1", "--turn", "-o", "fade.gif", FAIL_EEVEE="fade")
        self.assertNotIn("gave up", told)
        self.assertEqual([line.split()[-1] for line in told.splitlines() if line.startswith("DREW")], ["GPU", "CPU", "GPU", "GPU", "GPU"])
        self.assertEqual(len(frames(self.work / "fade.gif")[2]), 4)

    def test_no_card_is_reported_only_once_and_only_when_drawing(self):
        told = self.run_kit("run.py", HERE / "notice.py")
        before, after = told.split("ABOUT TO DRAW")
        self.assertNotIn("processor", before)
        self.assertEqual(after.count("processor draws"), 1)

    def test_a_short_video_is_not_published(self):
        out = self.work / "short.mp4"
        with self.assertRaisesRegex(AssertionError, "1 of 4 video frames"):
            self.run_kit("film.py", HERE / "short.py", "--engine", "cpu", "--turn", "--fps", "1", "--size", "48x48", "-o", out)
        self.assertFalse(out.exists())

    def test_cycles_at_script_start_and_after_a_factory_reset(self):
        told = self.run_kit("run.py", HERE / "device.py")
        self.assertIn("DEVICE CHECKED", told)
        if "script ('CYCLES', 'CPU'" in told:
            self.assertEqual(told.count("processor draws"), 1)

    def test_imports_scripts_and_saved_scenes_choose_a_card_and_respect_overrides(self):
        done = subprocess.run([os.environ.get("BLENDER", "blender"), "-b", "--factory-startup", "--python-exit-code", "1", "-P", HERE / "opened.py", "--", KIT, self.work / "Ball.glb"],
                              text=True, capture_output=True, cwd=self.work, timeout=600)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_film_can_be_asked_to_draw_on_the_processor(self):
        out = self.work / "processor.png"
        told = self.run_kit("film.py", "Ball.glb", "--size", "48x48", "--engine", "cpu", "-o", out)
        self.assertIn("processor draws", told)
        self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_a_cancelled_frame_cannot_reuse_its_predecessor(self):
        out = self.work / "cancelled.gif"
        out.write_bytes(b"previous film")
        with self.assertRaisesRegex(AssertionError, "second frame cancelled") as caught:
            self.run_kit("film.py", HERE / "cancel.py", "--engine", "cpu", "--turn", "--fps", "1", "--size", "48x48", "-o", out)
        self.assertIn("CANCELLED", str(caught.exception))
        self.assertEqual(out.read_bytes(), b"previous film")

    def test_proofs_and_bakes_check_their_own_output_and_keep_the_lights(self):
        self.assertIn("RECOVERED", self.run_kit("run.py", HERE / "recovery.py"))

    def test_this_blender_knows_the_renderer_it_is_asked_for(self):
        told = self.run_kit("run.py", HERE / "engine.py")
        self.assertRegex(told, "chosen: .*EEVEE")
        if sys.platform.startswith("linux"):
            self.assertIn("without the library: cpu", told)

    def test_it_films_where_no_other_process_may_start(self):
        (self.work / "sandbox").mkdir()
        (self.work / "sandbox" / "sitecustomize.py").write_text(
            "import concurrent.futures.process as pools\n\n\nclass Refused:\n    def __init__(self, *_, **__):\n        raise PermissionError('no more processes here')\n\n\npools.ProcessPoolExecutor = Refused\n",
            encoding="utf-8",
        )
        self.assertEqual(len(self.leap("alone.gif", PYTHONPATH=str(self.work / "sandbox"))[2]), 12)

    def test_it_asks_rather_than_film_something_else(self):
        with self.assertRaisesRegex(AssertionError, "no view called sideways. There are: camera, .*front-left"):
            self.run_kit("film.py", "Ball.glb", "--clip", "Leap", "--view", "sideways", "-o", "odd.gif")
        with self.assertRaisesRegex(AssertionError, "several movements: Leap, Roll. Say which with --clip"):
            self.run_kit("film.py", "Two.glb", "-o", "odd.gif")
        self.assertFalse((self.work / "odd.gif").exists())

    def test_a_film_that_fails_leaves_the_old_one_alone(self):
        old = self.work / "old.gif"
        old.write_bytes(b"the film from before")
        with self.assertRaisesRegex(AssertionError, "no movement called Dance"):
            self.run_kit("film.py", "Ball.glb", "--clip", "Dance", "-o", old)
        self.assertEqual(old.read_bytes(), b"the film from before")

    def test_a_second_try_goes_over_what_the_first_one_left(self):
        self.assertIn("FILMED TWICE", self.run_kit("run.py", HERE / "twice.py", "Ball.glb"))


if __name__ == "__main__":
    unittest.main()
