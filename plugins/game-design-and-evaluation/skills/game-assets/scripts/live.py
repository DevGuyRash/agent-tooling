"""Runs Python in an open Blender for an agent, and gives it back the pictures that came of it together with the words.

It's a server for the Model Context Protocol, so an agent's program starts it and offers its one tool, `blender`. In a list of servers it stands like this:

  {"mcpServers": {"gde": {"command": "python3", "args": ["THE FOLDER THIS FILE IS IN/live.py"], "env": {"BLENDER_MCP_PORT": "9876"}}}}

It speaks to the same add-on as Blender's own server, https://projects.blender.org/lab/blender_mcp, which has to be on in that Blender, and it can stand beside that server. BLENDER_MCP_HOST and
BLENDER_MCP_PORT say where the add-on listens. Any picture that's written during a call and named in its answer or its output comes back in it: what hands.py photographs, a render, a sheet.
"""

import ast
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import re
import socket
import sys
import time
import traceback

HERE = str(Path(__file__).resolve().parent)
KINDS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
MOST = 4  # pictures in one answer
LARGE = 2000  # pixels along the longer side, and what's larger is made smaller for the answer
LONG = 20000  # letters of one answer
TOOL = {
    "name": "blender",
    "title": "Run Python in the open Blender and see what came of it",
    "description": (
        "Runs Python in the open Blender and returns what the last line is worth, everything printed, and the pictures that were written meanwhile and are named in either. Names stay from call to call. "
        "Anything that Blender's Python can do is open to you. `hands` is there already, to photograph the 3D view beside your references and beside how it was before, and to work in that picture with the "
        "sculpt brushes: clay = hands.on('OBJECT'), then clay.look((0, 0)) or clay.strokes([...]). After a change clay.look() shows the changed place before and now. print(hands.__doc__) says the rest."
    ),
    "inputSchema": {"type": "object", "properties": {"code": {"type": "string", "description": "Python, as many lines as you like"}}, "required": ["code"]},
    "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False},
}
NAMES = {}  # what the calls have left behind, inside Blender


# Inside Blender


def run(code):
    """What the last line of some code is worth, what it printed, and the pictures it wrote."""
    began, said, value, wrong = time.time(), io.StringIO(), None, None
    if not NAMES:
        import bpy
        import hands

        NAMES.update(__name__="__main__", bpy=bpy, hands=hands)
    try:
        lines = ast.parse(code, "your code")
        last = ast.Expression(lines.body.pop().value) if lines.body and isinstance(lines.body[-1], ast.Expr) else None
        NAMES.pop("result", None)
        with contextlib.redirect_stdout(said):
            exec(compile(lines, "your code", "exec"), NAMES)
            value = eval(compile(last, "your code", "eval"), NAMES) if last else None
        value = NAMES.get("result") if value is None else value
    except Exception as error:  # whatever it was, whoever wrote the code should read it
        steps = traceback.extract_tb(error.__traceback__)
        where = "".join(f"line {step.lineno}, " for step in steps if step.filename == "your code")
        wrong = f"{where}{type(error).__name__}: {error}" if not isinstance(error, SyntaxError) else f"line {error.lineno}, {error.msg}"
    words = said.getvalue().strip()
    if isinstance(value, dict):  # what's printed already needn't come twice
        value = {name: one for name, one in value.items() if not (isinstance(one, str) and one in words)}
    if value is not None:
        words += "\n" * bool(words) + (value if isinstance(value, str) else json.dumps(value, default=repr, ensure_ascii=False))
    pictures = []
    for path in dict.fromkeys(re.findall(r"(?:/|[A-Za-z]:[\\/])[^\"'\n<>|]*?\.(?:png|jpe?g|webp)\b", words, re.IGNORECASE)):
        path = path.replace("\\\\", "\\")
        if os.path.isfile(path) and os.path.getmtime(path) >= began - 1:
            pictures.append(path)
    return {"words": words, "wrong": wrong, "pictures": [fitting(path) for path in pictures[-MOST:]], "left out": pictures[:-MOST]}


def fitting(path):
    """A picture and its size, or a smaller copy of one that's very large."""
    import bpy

    image = bpy.data.images.load(path)
    try:
        wide, high = image.size
        share = LARGE / max(wide, high, 1)
        if share >= 1:
            return {"path": path, "shown": path, "size": [wide, high]}
        image.scale(max(1, round(wide * share)), max(1, round(high * share)))
        small = os.path.join(bpy.app.tempdir, f"small-{Path(path).stem}.png")
        image.filepath_raw, image.file_format = small, "PNG"
        image.save()
        return {"path": path, "shown": small, "size": [wide, high], "smaller": list(image.size)}
    finally:
        bpy.data.images.remove(image)


# The server


def ask(code):
    """Has Blender run some code, and returns what run() did."""
    host, port = os.environ.get("BLENDER_MCP_HOST", "localhost"), int(os.environ.get("BLENDER_MCP_PORT", "9876"))
    inside = f"import sys\nsys.path[:0] = [folder for folder in [{HERE!r}] if folder not in sys.path]\nsys.dont_write_bytecode = True\nimport live\nresult = live.run({code!r})"
    try:
        with socket.create_connection((host, port), timeout=10) as line:
            line.settimeout(None)  # some work takes long, and the agent's own program says when that's too long
            line.sendall(json.dumps({"type": "execute", "code": inside, "strict_json": False}).encode() + b"\0")
            answer = bytearray()
            while b"\0" not in answer and (more := line.recv(65536)):
                answer += more
    except OSError as error:
        return {"wrong": f"no Blender answered at {host}:{port} ({error}). It has to be open, with the add-on of Blender's own MCP server on, and BLENDER_MCP_PORT has to be the port it listens on"}
    if not answer:
        return {"wrong": "Blender went away in the middle of it. If it closed, open the last file that was saved"}
    answer = json.loads(bytes(answer).split(b"\0")[0])
    return answer.get("result") or {"wrong": answer.get("message") or "Blender gave no answer"}


def answered(did):
    """What run() did, as the parts of an answer: words, and each picture right after its name."""
    words = "\n".join(part for part in (did.get("words"), did.get("wrong") and f"It stopped: {did['wrong']}") if part) or "Done. It printed nothing and returned nothing"
    if len(words) > LONG:
        words = f"{words[:LONG]}\n… and {len(words) - LONG} letters more"
    if did.get("left out"):
        words += f"\n{MOST} pictures fit in one answer. Also written: {', '.join(did['left out'])}"
    parts = [{"type": "text", "text": words}]
    for one in did.get("pictures", ()):
        smaller = f", shown here at {one['smaller'][0]} x {one['smaller'][1]}" if "smaller" in one else ""
        parts.append({"type": "text", "text": f"{one['path']}, {one['size'][0]} x {one['size'][1]} pixels{smaller}"})
        data = base64.b64encode(Path(one["shown"]).read_bytes()).decode()
        parts.append({"type": "image", "data": data, "mimeType": KINDS[Path(one["shown"]).suffix.lower()], "_meta": {"codex/imageDetail": "original"}})
    return {"content": parts, "isError": bool(did.get("wrong"))}


def reply(method, params):
    """What a request gets back, or None where it isn't known."""
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "gde", "version": "1"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        return answered(ask((params.get("arguments") or {}).get("code", "")))
    return None


def serve():
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        asked = json.loads(line)
        if "id" not in asked or "method" not in asked:
            continue  # it only tells us something
        answer = {"jsonrpc": "2.0", "id": asked["id"]}
        try:
            result = reply(asked["method"], asked.get("params") or {})
            answer.update({"result": result} if result is not None else {"error": {"code": -32601, "message": f"there's no {asked['method']} here"}})
        except Exception as error:  # one request that goes wrong mustn't end the others
            answer["error"] = {"code": -32603, "message": f"{type(error).__name__}: {error}"}
        sys.stdout.buffer.write(json.dumps(answer).encode() + b"\n")
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve()
