"""Runs Python in an open Blender for an agent, and gives it back the pictures that came of it together with the words.

It's a server for the Model Context Protocol, so an agent's program starts it and offers its one tool, `blender`. In a list of servers it stands like this:

  {"mcpServers": {"gde": {"command": "python3", "args": ["THE FOLDER THIS FILE IS IN/live.py"], "env": {"BLENDER_MCP_PORT": "9876"}}}}

It speaks to the same add-on as Blender's own server, https://projects.blender.org/lab/blender_mcp, which has to be on in that Blender, and it can stand beside that server. BLENDER_MCP_HOST and
BLENDER_MCP_PORT say where the add-on listens. Pictures that are written during a call and named in its answer or its output come back in it, up to four: what hands.py photographs, a render, a sheet. A server that's new begins without the names
another one left in that Blender.
"""

import ast
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import queue
import socket
import sys
import tempfile
import threading
import time
import traceback
import uuid

HERE = str(Path(__file__).resolve().parent)
KINDS = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
MOST = 4  # pictures in one answer
LARGE = 2000  # pixels along the longer side, and what's larger is made smaller for the answer
LONG = 20000  # letters of one answer
TOOL = {
    "name": "blender",
    "title": "Run Python in the open Blender and see what came of it",
    "description": (
        "Runs Python in the open Blender and returns what the last line is worth, everything printed, and up to four pictures that were written meanwhile and are named in either. Names stay from call to call. "
        "Anything that Blender's Python can do is open to you. `hands` is there already, to photograph the 3D view beside your references and beside how it was before, and to work in that picture with the "
        "sculpt brushes: clay = hands.on('OBJECT'), then clay.look((0, 0)) or clay.strokes([...]). After a change clay.look() shows the changed place before and now. print(hands.__doc__) says the rest."
    ),
    "inputSchema": {"type": "object", "properties": {"code": {"type": "string", "description": "Python, as many lines as you like"}}, "required": ["code"]},
    "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False},
}
NAMES = {}  # what the calls have left behind, inside Blender
WHOSE = {}  # and whose calls those were, under "names"


# Inside Blender


def run(code, who=None):
    """What the last line of some code is worth, what it printed, and the pictures it wrote. who: the server that asks, because one that's new begins without what another left behind."""
    import bpy
    import hands
    import typed

    began, said, value, wrong, before = time.time(), io.StringIO(), None, None, ""
    if who != WHOSE.get("names"):
        if WHOSE:
            with contextlib.redirect_stdout(said):  # it says what it couldn't put back
                hands.forget()
            before = "Somebody else worked in this Blender before you. Their names are gone, and what they had taken up is put down. The scene is as they left it\n"
        NAMES.clear()
    WHOSE["names"] = who
    if not NAMES:
        NAMES.update(__name__="__main__", bpy=bpy, hands=hands)
    try:
        lines = ast.parse(code, "your code")
        last = ast.Expression(lines.body.pop().value) if lines.body and isinstance(lines.body[-1], ast.Expr) else None
        NAMES.pop("result", None)
        with contextlib.redirect_stdout(said):
            exec(compile(lines, "your code", "exec"), NAMES)
            value = eval(compile(last, "your code", "eval"), NAMES) if last else None
        value = NAMES.get("result") if value is None else value
        if isinstance(value, dict):  # what's printed already needn't come twice
            heard = {part for line in said.getvalue().splitlines() for part in (line, line.partition(": ")[2])}
            value = {name: one for name, one in value.items() if not (isinstance(one, str) and one in heard)}
        value = None if value is None else worded(value)
    except (Exception, SystemExit) as error:  # whatever it was, whoever wrote the code should read it, and it must never close Blender
        steps, value = traceback.extract_tb(error.__traceback__), None
        where = "".join(f"line {step.lineno}, " for step in steps if step.filename == "your code")
        wrong = f"{where}{type(error).__name__}: {error}" if not isinstance(error, SyntaxError) else f"line {error.lineno}, {error.msg}"
    words = "\n".join(part for part in (said.getvalue().strip(), value) if part)
    pictures = [path for path in typed.files(words.replace("\\\\", "\\"), KINDS, ("",)) if since(path, began - 1)]  # there are disks that only keep whole seconds
    return {"words": before + words, "wrong": wrong, "pictures": [fitting(path) for path in pictures[-MOST:]], "left out": pictures[:-MOST]}


def since(path, when):
    """Whether a file was written after that, and is there."""
    try:
        return os.path.getmtime(path) >= when
    except OSError:
        return False


def worded(value):
    """What something is worth, in words that a program can read as well, wherever it can be said that way."""
    try:
        return value if isinstance(value, str) else json.dumps(value, default=repr, ensure_ascii=False)
    except (TypeError, ValueError, RecursionError):
        return repr(value)


def fitting(path):
    """A picture and its size, made smaller if it's very large, or only its name if that's no picture after all."""
    import bpy

    try:
        image = bpy.data.images.load(path)
    except RuntimeError:  # it can have gone again, or be locked
        return {"path": path}
    try:
        wide, high = image.size
        share, shown = LARGE / max(wide, high, 1), path
        if not wide or not high:
            return {"path": path}
        with tempfile.TemporaryDirectory() as folder:
            if share < 1:
                image.scale(max(1, round(wide * share)), max(1, round(high * share)))
                shown = os.path.join(folder, "small.png")
                image.filepath_raw, image.file_format = shown, "PNG"
                image.save()
            return {"path": path, "size": [wide, high], "shown": list(image.size), "kind": KINDS[Path(shown).suffix.lower()[1:]], "data": base64.b64encode(Path(shown).read_bytes()).decode()}
    except (OSError, RuntimeError):
        return {"path": path}
    finally:
        bpy.data.images.remove(image)


# The server

WHO = uuid.uuid4().hex  # which one this is
LINE = {}  # the call that Blender is working on: its number, and the connection it waits on
WAITING, GIVEN_UP = set(), set()  # the numbers of all calls that haven't been answered, and of those among them that nobody waits for any more


def ask(code, number=None):
    """Has Blender run some code, and returns what run() did."""
    host, port = os.environ.get("BLENDER_MCP_HOST", "localhost"), int(os.environ.get("BLENDER_MCP_PORT", "9876"))
    inside = f"import sys\nsys.path[:0] = [folder for folder in [{HERE!r}] if folder not in sys.path]\nsys.dont_write_bytecode = True\nimport live\nresult = live.run({code!r}, {WHO!r})"
    try:
        with socket.create_connection((host, port), timeout=10) as line:
            line.settimeout(None)  # some work takes long, and the agent's own program says when that's too long
            LINE.update(number=number, line=line)
            if number in GIVEN_UP:  # while the connection was being made
                return {}
            line.sendall(json.dumps({"type": "execute", "code": inside, "strict_json": False}).encode() + b"\0")
            answer = bytearray()
            while b"\0" not in answer and (more := line.recv(65536)):
                answer += more
    except OSError as error:
        return {"wrong": f"no Blender answered at {host}:{port} ({error}). It has to be open, with the add-on of Blender's own MCP server on, and BLENDER_MCP_PORT has to be the port it listens on"}
    finally:
        LINE.clear()
    if not answer:
        return {"wrong": "Blender went away in the middle of it. If it closed, open the last file that was saved"}
    answer = json.loads(bytes(answer).split(b"\0")[0])
    return answer.get("result") or {"wrong": answer.get("message") or "Blender gave no answer"}


def answered(did):
    """What run() did, as the parts of an answer: words, and each picture right after its name."""
    words = did.get("words") or ""
    if len(words) > LONG:
        words = f"{words[:LONG]}\n… and {len(words) - LONG} letters more"
    words = "\n".join(part for part in (words, did.get("wrong") and f"It stopped: {did['wrong']}") if part) or "Done. It printed nothing and returned nothing"
    if did.get("left out"):
        words += f"\n{MOST} pictures fit in one answer. Also written: {', '.join(did['left out'])}"
    if broken := [one["path"] for one in did.get("pictures", ()) if "data" not in one]:
        words += f"\nnot a picture that can be opened: {', '.join(broken)}"
    parts = [{"type": "text", "text": words}]
    for one in did.get("pictures", ()):
        if "data" in one:
            smaller = f", shown here at {one['shown'][0]} x {one['shown'][1]}" if one["shown"] != one["size"] else ""
            parts.append({"type": "text", "text": f"{one['path']}, {one['size'][0]} x {one['size'][1]} pixels{smaller}"})
            parts.append({"type": "image", "data": one["data"], "mimeType": one["kind"], "_meta": {"codex/imageDetail": "original"}})
    return {"content": parts, "isError": bool(did.get("wrong"))}


def reply(asked):
    """What one request gets back."""
    method, params = asked["method"], asked.get("params") or {}
    if method == "initialize":
        return {"result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "gde", "version": "1"}}}
    if method == "ping":
        return {"result": {}}
    if method == "tools/list":
        return {"result": {"tools": [TOOL]}}
    if method != "tools/call":
        return {"error": {"code": -32601, "message": f"there's no {method} here"}}
    if params.get("name") != TOOL["name"]:
        return {"error": {"code": -32602, "message": f"the one tool here is {TOOL['name']}"}}
    code = (params.get("arguments") or {}).get("code")
    return {"result": answered(ask(code, asked["id"]) if isinstance(code, str) and code.strip() else {"wrong": "code was empty. It's the Python to run"})}


def serve():
    """Answers every line. What Blender has to do waits its turn in a thread of its own, so that the server still hears when it's to stop or when nobody waits for an answer any more."""
    calls, alone = queue.Queue(), threading.Lock()

    def say(number, answer):
        with alone:
            sys.stdout.buffer.write(json.dumps({"jsonrpc": "2.0", "id": number, **answer}).encode() + b"\n")
            sys.stdout.buffer.flush()

    def work():
        while True:
            asked = calls.get()
            number = asked["id"]
            if number not in GIVEN_UP:
                try:
                    answer = reply(asked)
                except Exception as error:  # one request that goes wrong mustn't end the others
                    answer = {"error": {"code": -32603, "message": f"{type(error).__name__}: {error}"}}
                if number not in GIVEN_UP:
                    say(number, answer)
            with alone:
                WAITING.discard(number)
                GIVEN_UP.discard(number)

    threading.Thread(target=work, daemon=True).start()
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            asked = json.loads(line)
        except ValueError as error:
            say(None, {"error": {"code": -32700, "message": f"that isn't JSON: {error}"}})
            continue
        if not isinstance(asked, dict) or not isinstance(asked.get("params") or {}, dict) or not isinstance(asked.get("id"), (str, int, type(None))):
            say(None, {"error": {"code": -32600, "message": "a request is an object with a method, params and an id"}})
        elif asked.get("method") == "notifications/cancelled" and "id" not in asked:  # Blender can't be stopped in the middle, but nobody waits for it
            number = (asked.get("params") or {}).get("requestId")
            with alone:
                if isinstance(number, (str, int)) and number in WAITING:
                    GIVEN_UP.add(number)
            if number is not None and (line := LINE.get("line")) and LINE.get("number") == number:
                with contextlib.suppress(OSError):
                    line.shutdown(socket.SHUT_RDWR)
        elif not isinstance(asked.get("method"), str):
            say(asked.get("id"), {"error": {"code": -32600, "message": "a request names a method"}})
        elif "id" in asked and asked["method"] == "tools/call":
            WAITING.add(asked["id"])
            calls.put(asked)
        elif "id" in asked:
            say(asked["id"], reply(asked))


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        serve()
    os._exit(0)  # whoever started it is gone, so it doesn't wait for what Blender is still doing
