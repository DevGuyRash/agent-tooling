"""Answers in a Blender without a window the way the add-on of Blender's own MCP server does, for test_tools_live.py: one request to a connection, as JSON with a zero byte behind it, until it's told to stop."""

import contextlib
import io
import json
from pathlib import Path
import socket
import sys
import traceback

PORT = Path(sys.argv[sys.argv.index("--") + 1])

with socket.create_server(("127.0.0.1", 0)) as listening:
    PORT.with_suffix(".new").write_text(str(listening.getsockname()[1]), encoding="utf-8")
    PORT.with_suffix(".new").rename(PORT)
    while True:
        line, _ = listening.accept()
        with line:
            asked = bytearray()
            while not asked.endswith(b"\0") and (more := line.recv(65536)):
                asked += more
            if asked == b"stop\0":
                break
            names, said = {"result": {}}, io.StringIO()
            try:
                with contextlib.redirect_stdout(said):
                    exec(json.loads(asked[:-1])["code"], names)
                answer = {"status": "ok", "result": names["result"], "stdout": said.getvalue()}
            except Exception:
                answer = {"status": "error", "message": traceback.format_exc()}
            line.sendall(json.dumps(answer).encode() + b"\0")
