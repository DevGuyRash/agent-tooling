"""Talks to live.py the way an agent's program does, over its standard input and output, with a real Blender behind it."""

import base64
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "skills" / "game-assets" / "scripts"
sys.path.insert(0, str(KIT))

from look import find_blender  # noqa: E402

DRAW = """
def draw(path, wide, high):
    image = bpy.data.images.new("drawn", wide, high)
    image.filepath_raw, image.file_format = path, "PNG"
    image.save()
    bpy.data.images.remove(image)
"""


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        port = cls.work / "port"
        cls.blender = subprocess.Popen([find_blender(), "-b", "--factory-startup", "--python", HERE / "live" / "addon.py", "--", port], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.addClassCleanup(cls.blender.wait)
        cls.addClassCleanup(cls.blender.kill)
        until = time.monotonic() + 120
        while not port.is_file():
            if time.monotonic() > until or cls.blender.poll() is not None:
                raise AssertionError("Blender didn't start")
            time.sleep(0.1)
        cls.port = port.read_text(encoding="utf-8")
        cls.server = cls.started(cls.port)

    @classmethod
    def started(cls, port):
        server = subprocess.Popen([sys.executable, KIT / "live.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=dict(os.environ, BLENDER_MCP_HOST="127.0.0.1", BLENDER_MCP_PORT=port))
        cls.addClassCleanup(server.wait)
        cls.addClassCleanup(server.stdout.close)
        cls.addClassCleanup(server.stdin.close)
        return server

    def ask(self, method, server=None, **params):
        server = server or self.server
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}).encode() + b"\n")  # which nobody answers
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 7, "method": method, "params": params}).encode() + b"\n")
        server.stdin.flush()
        answer = json.loads(server.stdout.readline())
        self.assertEqual(answer["id"], 7)
        return answer

    def run_(self, code, server=None):
        return self.ask("tools/call", server, name="blender", arguments={"code": code})["result"]

    def test_it_offers_one_tool(self):
        self.assertEqual(self.ask("initialize", protocolVersion="2025-06-18")["result"]["protocolVersion"], "2025-06-18")
        (tool,) = self.ask("tools/list")["result"]["tools"]
        self.assertEqual((tool["name"], tool["inputSchema"]["required"]), ("blender", ["code"]))
        self.assertIn("error", self.ask("resources/list"))

    def test_words_and_worth_come_back_and_names_stay(self):
        self.assertEqual(self.run_("print('hello')\nkept = sorted(ob.name for ob in bpy.data.objects)\nkept")["content"][0]["text"], 'hello\n["Camera", "Cube", "Light"]')
        self.assertEqual(self.run_("len(kept)")["content"][0]["text"], "3")
        self.assertEqual(self.run_("result = {'many': len(kept)}")["content"][0]["text"], '{"many": 3}')
        self.assertIn("Done.", self.run_("other = 1")["content"][0]["text"])
        self.assertEqual(self.run_("hands.__name__")["content"][0]["text"], "hands")

    def test_every_picture_that_was_written_comes_back_with_its_name(self):
        one, large = self.work / "one.png", self.work / "large.png"
        answer = self.run_(f"{DRAW}\ndraw({str(one)!r}, 30, 20)\ndraw({str(large)!r}, 4000, 1000)\nprint('picture: ' + {str(one)!r})\n{{'and': {str(large)!r}}}")
        self.assertEqual([part["type"] for part in answer["content"]], ["text", "text", "image", "text", "image"])
        self.assertIn(f"{one}, 30 x 20 pixels", answer["content"][1]["text"])
        self.assertEqual(base64.b64decode(answer["content"][2]["data"]), one.read_bytes())
        self.assertEqual(answer["content"][2]["mimeType"], "image/png")
        self.assertIn("shown here at 2000 x 500", answer["content"][3]["text"])
        small = base64.b64decode(answer["content"][4]["data"])
        self.assertEqual([int.from_bytes(small[at : at + 4], "big") for at in (16, 20)], [2000, 500])
        self.assertNotIn("structuredContent", answer, "a host can drop the pictures for it")

    def test_an_old_picture_that_is_only_named_stays_away(self):
        old = self.work / "old.png"
        self.run_(f"{DRAW}\ndraw({str(old)!r}, 8, 8)")
        os.utime(old, (time.time() - 60,) * 2)
        self.assertEqual(len(self.run_(f"print({str(old)!r})")["content"]), 1)

    def test_what_went_wrong_is_said_with_its_line_and_what_was_printed_before(self):
        answer = self.run_("print('so far')\nbpy.data.objects['Nobody']")
        self.assertTrue(answer["isError"])
        self.assertRegex(answer["content"][0]["text"], r"^so far\nIt stopped: line 2, KeyError: .*Nobody")
        self.assertIn("line 1, ", self.run_("this is no python")["content"][0]["text"])

    def test_without_a_blender_it_says_what_is_missing(self):
        with socket.create_server(("127.0.0.1", 0)) as nobody:
            port = str(nobody.getsockname()[1])
        answer = self.run_("1", self.started(port))
        self.assertTrue(answer["isError"])
        self.assertIn(f"no Blender answered at 127.0.0.1:{port}", answer["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
