"""No command may write over a file it reads. Each one refuses before Blender starts, so this needs no Blender."""

from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

KIT = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"


def png(path):
    """A picture of 8 by 8 black dots."""

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(8 * 25))) + chunk(b"IEND", b""))


class Originals(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        for name in ("Fox.blend", "Fox.glb"):
            (self.work / name).write_bytes(b"what somebody made")
        for name in ("ref.png", "Fox.png", "paint.png", "out-master-vs-game.png"):
            png(self.work / name)
        marks = "".join(f"front p{i} {i} {i}\n" for i in range(6))
        (self.work / "points.txt").write_text("view front = ref.png\n" + "".join(f"point p{i} {i} 0 0\n" for i in range(6)) + marks, encoding="utf-8")

    def test_every_command_refuses_to_write_over_what_it_reads(self):
        before = {path.name: path.read_bytes() for path in self.work.iterdir()}
        for command in (
            ["sight.py", "points.txt", "-o", "ref.json"],  # its picture of the marks takes the same name
            ["look.py", "Fox.glb", "--beside", "ref.png", "-o", "ref.png"],
            ["show.py", "ref.png", "-o", "ref.png"],
            ["show.py", "Fox.glb", "--picture", "ref.png", "-o", "ref.png"],
            ["show.py", "Fox.glb", "--picture", "out-master-vs-game.png", "-o", "out.png", "--all"],
            ["game.py", "Fox.glb", "-o", "."],
            ["game.py", "Fox.blend", "-o", "."],
            ["game.py", "Fox.blend", "-o", ".", "--name", "Other", "--paint", "paint.png"],
            ["move.py", "Fox.glb", "--walk", "1", "-o", "Fox.glb"],
        ):
            with self.subTest(" ".join(command)):
                done = subprocess.run([sys.executable, KIT / command[0], *command[1:]], text=True, capture_output=True, cwd=self.work, timeout=60)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn("stays as it is", done.stderr)
                self.assertEqual(before, {path.name: path.read_bytes() for path in self.work.iterdir()})


if __name__ == "__main__":
    unittest.main()
