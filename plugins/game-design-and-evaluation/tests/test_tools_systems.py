"""Uses show.py on this computer the way its owner would, whatever system it runs: packed into one file, from a folder whose name has a space and an umlaut in it, with Blender wherever its installer
has put it. GitHub runs this on Linux, on a Mac and on Windows. Nothing in here may need any one of them, and what the page shows is for the other tests."""

import os
from pathlib import Path
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "game-assets" / "scripts"
WINDOWS = os.name == "nt"
SMALL = "--quality", "draft", "--wide", "480"
CUBE = """mtllib Grüner Würfel.mtl
v -0.5 0 0.5\nv 0.5 0 0.5\nv 0.5 0 -0.5\nv -0.5 0 -0.5\nv -0.5 1 0.5\nv 0.5 1 0.5\nv 0.5 1 -0.5\nv -0.5 1 -0.5
usemtl grün
f 1 4 3 2\nf 5 6 7 8\nf 1 2 6 5\nf 2 3 7 6\nf 3 4 8 7\nf 4 1 5 8
"""
# Somebody at a keyboard of their own: waits until there's a Blender, and then presses Ctrl-C. On Windows that reaches everything in a window, so it has to happen in a window of its own. And whoever runs
# this may have been started without a Ctrl-C, as a shell does with what runs in the background, and would pass that on. So it's switched on first.
IMPATIENT = """
import ctypes, os, signal, subprocess, sys, time
sign, *command = sys.argv[1:]
ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
signal.signal(signal.SIGINT, lambda *_: None)
running = subprocess.Popen(command, stdout=open(sign + ".said", "wb"), stderr=subprocess.STDOUT)
while running.poll() is None and not os.path.exists(sign):
    time.sleep(0.1)
os.kill(0, signal.CTRL_C_EVENT)
sys.exit(running.wait(60))
"""


def programs():
    """Everything that runs on this computer, as {its number: how it was started}."""
    command = ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"] if WINDOWS else ["ps", "-Ao", "pid=,args="]
    lines = subprocess.run(command, capture_output=True, text=True, errors="replace").stdout.splitlines()
    return {number: rest for number, _, rest in (line.strip().partition(" ") for line in lines) if number.isdigit()}


def shown(picture):
    """How many dots wide and tall a PNG is, and how many different bytes its dots are made of."""
    data, at, body = picture.read_bytes(), 8, b""
    while at < len(data):
        long, kind = struct.unpack(">I4s", data[at : at + 8])
        body += data[at + 8 : at + 8 + long] if kind == b"IDAT" else b""
        at += 12 + long
    return *struct.unpack(">II", data[16:24]), len(set(zlib.decompress(body)))


class Anywhere(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        room = tempfile.TemporaryDirectory(prefix="show-test-")
        cls.addClassCleanup(room.cleanup)
        cls.home, cls.scratch = Path(room.name, "Größen & Würfel"), Path(room.name, "scratch")
        cls.home.mkdir(), cls.scratch.mkdir()
        cls.env = dict(os.environ, TMPDIR=str(cls.scratch), TEMP=str(cls.scratch), TMP=str(cls.scratch))
        (cls.home / "Grüner Würfel.obj").write_text(CUBE, encoding="utf-8")
        (cls.home / "Grüner Würfel.mtl").write_text("newmtl grün\nKd 0.1 0.8 0.2\n", encoding="utf-8")
        for name in "json", "base64", "tempfile", "zipfile", "numpy", "show", "own", "facts":  # as they may lie in anybody's downloads. None of them may run, whichever way the script is started
            (cls.home / f"{name}.py").write_text("raise SystemExit('something was run that lies beside the script')\n", encoding="utf-8")
        done = subprocess.run([sys.executable, SCRIPTS / "show.py", "--pack", cls.home / "show anywhere.py"], capture_output=True, text=True, encoding="utf-8", timeout=300)
        if done.returncode:
            raise AssertionError(done.stdout + done.stderr)

    def show(self, *args, by=(sys.executable,), ok=True):
        command = [*by, *(["show anywhere.py"] if by == (sys.executable,) else []), *args]
        env = self.env if by == (sys.executable,) else {"ALSOFT_DRIVERS": "null", **self.env}  # or a Blender that's started from here waits for the sound server for ever where there's no network
        try:
            done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", cwd=self.home, env=env, timeout=900)
        except subprocess.TimeoutExpired as late:
            self.fail(f"it's still at it after a quarter of an hour: {(late.stdout or b'')[-3000:]!r}")
        told = done.stdout
        self.assertEqual(done.returncode == 0, ok, told)
        self.assertNotIn("Traceback", told)
        self.assertEqual(self.left(), [], f"something stays behind in the folder for what's only needed for a while. {told}")
        return told

    def left(self):
        """What lies in the folder for what's only needed for a while, and beside the pages. A virus scanner may hold on to something for a moment."""
        for _ in range(20):
            left = [str(path) for path in (*self.scratch.iterdir(), *self.home.glob(".show-*"))]
            if not left:
                break
            time.sleep(0.5)
        return left

    def test_it_finds_blender_and_says_what_there_is(self):
        self.assertIn("sand-sea", self.show("--list", "worlds"))
        told = self.show("--check", "Grüner Würfel.obj")
        self.assertRegex(told, r"(?m)^Blender: \d+\.\d+\.\d+ at ")
        self.assertRegex(told, r"(?m)^ready$")

    def test_a_page_as_a_picture_and_for_a_browser(self):
        self.show("Grüner Würfel.obj", "-o", "Meine Seite.png", "Meine Seite.html", "--parts", "cover", "around", "numbers", *SMALL)
        wide, tall, many = shown(self.home / "Meine Seite.png")
        self.assertEqual(wide, 480)
        self.assertGreater(tall, 480)
        self.assertGreater(many, 100, "the page is empty")
        page = (self.home / "Meine Seite.html").read_text(encoding="utf-8")
        self.assertIn("<title>grüner würfel</title>", page.lower())

    def test_something_of_ones_own_is_begun_checked_and_shown(self):
        """Named in the command, or from the folder for what's to be there every time."""
        (self.home / "Eigene Dinge" / "neu").mkdir(parents=True)
        for kind in "place", "look", "part", "number":
            self.show("--new", kind, f"mein_{kind}.py")
            self.show("--new", kind, os.path.join("Eigene Dinge", "neu", f"unser_{kind}.py"))
            self.assertIn(f'python3 "show anywhere.py" --check "Eigene Dinge/neu/unser_{kind}.py"', (self.home / "Eigene Dinge" / "neu" / f"unser_{kind}.py").read_text(encoding="utf-8"))
        self.assertRegex(self.show("--check", "mein_look.py", "mein_part.py", os.path.join("Eigene Dinge", "neu", "unser_number.py")), r"(?m)^ready$")
        self.show("Grüner Würfel.obj", "-o", "Eigenes.png", "--with", "mein_place.py", "mein_look.py", "mein_number.py", "--world", "mein-place", "--look", "mein-look", "--parts", "scene", "numbers", *SMALL)
        self.assertEqual(shown(self.home / "Eigenes.png")[0], 480)
        own = self.home / "immer da"
        own.mkdir()
        shutil.copy(self.home / "mein_look.py", own)
        self.env["SHOW_OWN"] = str(own)
        self.addCleanup(self.env.pop, "SHOW_OWN")
        self.assertRegex(self.show("--list", "looks"), r"(?m)^mein-look ")

    def test_a_film(self):
        self.show("Grüner Würfel.obj", "-o", "Mein Film.mp4", "--seconds", "0.5", "--fps", "6", "--quality", "draft", "--wide", "240")
        film = (self.home / "Mein Film.mp4").read_bytes()
        self.assertEqual(film[4:8], b"ftyp")
        self.assertGreater(len(film), 2000)

    def test_blender_runs_it_where_there_is_no_python(self):
        sys.path.insert(0, str(SCRIPTS))
        import look

        self.show("-b", "-P", str(self.home / "show anywhere.py"), "--", "Grüner Würfel.obj", "-o", "Ohne Python.png", "--parts", "cover", *SMALL, by=(look.find_blender(),))
        self.assertEqual(shown(self.home / "Ohne Python.png")[0], 480)
        self.assertIn("sand-sea", self.show("-b", "-P", str(SCRIPTS / "show.py"), "--", "--list", "worlds", by=(look.find_blender(),)))

    def test_a_page_is_made_again_while_somebody_has_the_old_one_open(self):
        """Windows doesn't let anything take the place of a file that's open. Then the old page stays, and it's said why."""
        asked = "Grüner Würfel.obj", "-o", "Offen.png", "--parts", "cover", *SMALL
        self.show(*asked)
        before = (self.home / "Offen.png").stat().st_mtime_ns
        with open(self.home / "Offen.png", "rb"):
            told = self.show(*asked, "--look", "ember", ok=not WINDOWS)
        if WINDOWS:
            self.assertRegex(told, r"Offen\.png.*open")
        self.assertEqual((self.home / "Offen.png").stat().st_mtime_ns == before, WINDOWS)

    def test_names_that_differ_only_in_their_capitals(self):
        """On most Macs and on Windows they're one and the same file, and elsewhere they aren't. A page whose name nobody asked for may not take the place of the other's."""
        for folder, name in ("eins", "Zwilling.obj"), ("zwei", "zwilling.obj"):
            (self.home / folder).mkdir()
            (self.home / folder / name).write_text(CUBE.replace("mtllib Grüner Würfel.mtl\n", ""), encoding="utf-8")
        self.show("eins/Zwilling.obj", "--parts", "cover", *SMALL)
        first = (self.home / "Zwilling.png").read_bytes()
        self.show("zwei/zwilling.obj", "--parts", "cover", *SMALL)
        self.assertEqual((self.home / "Zwilling.png").read_bytes(), first)
        self.assertEqual(sum(path.name.lower().startswith("zwilling") for path in self.home.glob("*.png")), 2)

    def test_stopping_leaves_nothing_running_whatever_moment_it_is(self):
        self.show("--new", "place", "hof.py")
        for moment, says, *asked in (("while the model is read", "reading 1 model", "Grüner Würfel.obj", "-o", "Halb.png", "--quality", "best", "--wide", "3000"),
                                     ("while a picture is drawn", "taking ", "Grüner Würfel.obj", "-o", "Halb.png", "--quality", "best", "--wide", "3000"),
                                     ("while a background is checked", "it works on every system", "--check", "hof.py")):
            with self.subTest(moment):
                self.stopped(says, *asked)

    def stopped(self, says, *asked):
        """Begins that, stops it a few seconds after it has said so, and sees that everything has ended then."""
        sign, command = self.home / f"jetzt{len(list(self.home.glob('*.said')))}", [sys.executable, "show anywhere.py", *asked]
        mine = lambda: [how for how in programs().values() if str(self.scratch) in how and "worker.py" in how]
        told = lambda: Path(f"{sign}.said").read_text(encoding="utf-8", errors="replace") if Path(f"{sign}.said").exists() else ""
        if WINDOWS:
            running = subprocess.Popen([sys.executable, "-c", IMPATIENT, str(sign), *command], cwd=self.home, env=self.env, creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))  # what runs in the background may have been told to ignore it, and would pass that on
            with open(f"{sign}.said", "wb") as said:
                running = subprocess.Popen(command, cwd=self.home, env=self.env, stdout=said, stderr=subprocess.STDOUT)
        for _ in range(900):
            if says in told() and mine() or running.poll() is not None:
                break
            time.sleep(0.2)
        self.assertTrue(mine(), f"there never was a Blender. {told()}")
        time.sleep(3)
        sign.touch() if WINDOWS else running.send_signal(signal.SIGINT)
        began = time.monotonic()
        try:
            running.wait(90)
        except subprocess.TimeoutExpired:
            self.fail(f"it goes on working, a minute and a half after somebody stopped it. {told()}")
        self.assertLess(time.monotonic() - began, 30, "it takes its time to stop")
        self.assertIn("stopped", told())
        self.assertNotIn("Traceback", told())
        self.assertEqual(mine(), [])
        self.assertEqual(self.left(), [])
        self.assertFalse((self.home / "Halb.png").exists())


if __name__ == "__main__":
    unittest.main()
