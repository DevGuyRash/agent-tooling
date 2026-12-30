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
        self.assertEqual(self.run_("print('it looked broken')\n{'mode': 'broken', 'seen': 'it looked broken'}")["content"][0]["text"], 'it looked broken\n{"mode": "broken"}')
        self.assertEqual(self.run_("print('kept')\n{(1, 2): 'a'}")["content"][0]["text"], "kept\n{(1, 2): 'a'}", "what no JSON can say")
        self.assertIn("[[...]]", self.run_("round_ = []\nround_.append(round_)\nround_")["content"][0]["text"])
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

    def test_a_sentence_in_quotes_can_name_several(self):
        one, two, end = (self.work / name for name in ("first of two.png", "the second.png", "two.png"))
        answer = self.run_(f"{DRAW}\nfor path in {[str(one), str(two), str(end)]!r}:\n    draw(path, 8, 8)\n{{'note': {f'saved {one} and {two}'!r}}}")
        self.assertEqual([part["type"] for part in answer["content"]], ["text", "text", "image", "text", "image"], "and not the one that's called like the end of another")
        self.assertIn(f"{one}, 8 x 8 pixels", answer["content"][1]["text"])
        self.assertIn(f"{two}, 8 x 8 pixels", answer["content"][3]["text"])

    def test_the_end_of_a_missing_name_is_no_other_picture(self):
        path = self.work / "shot.png"
        gone = f"{path.drive}/gone{path.as_posix()[len(path.drive):]}"
        answer = self.run_(f"{DRAW}\ndraw({str(path)!r}, 8, 8)\nprint({gone!r})\n{{'note': {f'saved {gone}'!r}, 'path': {gone!r}}}")
        self.assertEqual(len(answer["content"]), 1)
        self.assertEqual(len(self.run_(f"{DRAW}\ndraw({str(path)!r}, 8, 8)\nprint({f'图片在{path}'!r})")["content"]), 3, "many languages have no space before a name")

    def test_two_pictures_of_one_name_stay_two(self):
        tall, wide = (self.work / name / "view of it.png" for name in ("a", "b"))
        for path in (tall, wide):
            path.parent.mkdir()
        answer = self.run_(f"{DRAW}\ndraw({str(tall)!r}, 900, 3000)\ndraw({str(wide)!r}, 3000, 900)\nprint('from the front/left:', {str(tall)!r}, 'and', {str(wide)!r})")
        sizes = [[int.from_bytes(base64.b64decode(part["data"])[at : at + 4], "big") for at in (16, 20)] for part in answer["content"] if part["type"] == "image"]
        self.assertEqual(sizes, [[600, 2000], [2000, 600]])

    def test_what_is_no_picture_is_said(self):
        path = self.work / "broken.png"
        answer = self.run_(f"open({str(path)!r}, 'w').write('words')\nprint({str(path)!r})")
        self.assertEqual(len(answer["content"]), 1)
        self.assertIn(f"not a picture that can be opened: {path}", answer["content"][0]["text"])

    @unittest.skipIf(not hasattr(os, "getuid") or os.getuid() == 0, "nothing can be locked away from this user")
    def test_a_picture_that_cannot_be_read_costs_none_of_the_words(self):
        path = self.work / "locked.png"
        answer = self.run_(f"{DRAW}\nimport os\ndraw({str(path)!r}, 8, 8)\nos.chmod({str(path)!r}, 0)\nprint('it is', {str(path)!r})\n5")
        self.assertFalse(answer["isError"])
        self.assertEqual(answer["content"][0]["text"], f"it is {path}\n5\nnot a picture that can be opened: {path}")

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
        self.assertIn("It stopped: line 1, SystemExit", self.run_("raise SystemExit")["content"][0]["text"])
        long = self.run_("print('x' * 50000)\nnobody")["content"][0]["text"]
        self.assertIn("It stopped: line 2, NameError", long[-200:], "however much was printed")
        self.assertIn("code was empty", self.ask("tools/call", name="blender", arguments={})["result"]["content"][0]["text"])

    def test_a_request_that_makes_no_sense_does_not_end_it(self):
        for line, code in ((b"not JSON", -32700), (b"7", -32600), (b'{"id": [1], "method": "ping"}', -32600)):
            self.server.stdin.write(line + b"\n")
            self.server.stdin.flush()
            self.assertEqual(json.loads(self.server.stdout.readline())["error"]["code"], code)
        self.assertEqual(self.ask(None)["error"]["code"], -32600, "whoever waits for this one still hears of it")
        self.assertEqual(self.ask("ping")["result"], {})
        self.assertEqual(self.ask("notifications/cancelled", requestId=1)["error"]["code"], -32601, "with a number it's a request, and waits for an answer")

    def test_a_number_that_nobody_waited_for_can_be_used_again(self):
        for number in 7, [7], None:
            self.server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": number}}).encode() + b"\n")
        self.assertEqual(self.run_("2")["content"][0]["text"], "2")

    def test_one_that_comes_later_begins_without_the_names_of_the_first(self):
        self.run_("mine = 1")
        later = self.started(self.port)
        answer = self.run_("mine", later)
        self.assertIn("Somebody else worked in this Blender before you", answer["content"][0]["text"])
        self.assertIn("NameError", answer["content"][0]["text"])
        self.assertNotIn("Somebody", self.run_("1", later)["content"][0]["text"], "said once")

    def test_while_blender_is_busy_it_still_hears(self):
        with socket.create_server(("127.0.0.1", 0)) as busy:  # one that takes the call and never answers
            server = self.started(str(busy.getsockname()[1]))
            for number in (1, 2):
                server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": "tools/call", "params": {"name": "blender", "arguments": {"code": "1"}}}).encode() + b"\n")
            server.stdin.flush()
            line = busy.accept()[0]
            self.assertEqual(self.ask("ping", server)["result"], {})
            server.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}}).encode() + b"\n")
            self.assertEqual(self.ask("ping", server)["result"], {})  # by then it has heard that too, on however slow a computer
            line.close()
            line = busy.accept()[0]  # the second has its turn, and nobody hears of the first again
            self.assertEqual(self.ask("ping", server)["result"], {})
            server.stdin.close()
            self.assertEqual(server.wait(timeout=20), 0)
            line.close()

    def test_without_a_blender_it_says_what_is_missing(self):
        with socket.create_server(("127.0.0.1", 0)) as nobody:
            port = str(nobody.getsockname()[1])
        answer = self.run_("1", self.started(port))
        self.assertTrue(answer["isError"])
        self.assertIn(f"no Blender answered at 127.0.0.1:{port}", answer["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
