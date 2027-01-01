"""Run Python inside Blender for the other commands, without Blender's chatter. An error comes last, where it will be seen.

    python3 run.py build.py [your own arguments]      the same for a script of your own, which finds them in sys.argv after "--"

Only run scripts whose authors you trust. A new scene starts in Cycles on a supported graphics card if available, otherwise on the processor. This also applies after
bpy.ops.wm.read_factory_settings(). Opening a .blend keeps its engine and selects the Cycles device again. To use the processor, set
bpy.context.scene.cycles.device = "CPU" after starting or opening the scene.

How long that took goes into Fox.making.jsonl beside the Fox.blend that it saves, which begins with the first one.
"""
from contextlib import suppress
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time

import look
import record

HERE = os.path.dirname(os.path.abspath(__file__))
SAVED = "::saved:: "       # what comes after it in a line is for this command and not for whoever reads along
NOISE = re.compile(r"^\d\d:\d\d[.:]\d+ +\S+ +\||^(Fra:|Saved:|Info:|Read prefs|Blender \d|Blender quit|Warning: .*(deprecat|region type))|DeprecationWarning|^\s*$|"
                   r"^\d\d:\d\d:\d\d \| (INFO|WARNING)|MeshOptimizer|use_nodes|^Color management|^\S*/?\.config|HIPEW|^\s+\| |Draco is available|Failed to retain|^\s+\|\s*$|QuadriFlow: The mesh needs")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    script = os.path.abspath(sys.argv[1])
    saves = []
    with record.timed(script, "modelling", "run.py " + os.path.basename(script), begin=False) as noted:
        code = play("from gde import door; door.tell_saves(%r); door.open_any(%r, command=True)" % (SAVED, script), sys.argv[2:], saves)
        noted["failed"] = bool(code)
        saved = [(file, new) for file, new in saves if os.path.isfile(file)]
        if len({record.stem(file) for file, _ in saved}) == 1:     # of several models nobody can tell how long each took
            noted.update(model=saved[-1][0], file=saved[-1][0], begin=saved[0][1])      # and of one that was there before, nobody what came before
    sys.exit(code)


def heard(said):
    """The next line. Under Windows nobody can interrupt a wait, so it's many short ones, and a Ctrl-C is heard between two of them."""
    while True:
        with suppress(queue.Empty):
            return said.get(timeout=0.5)


def play(code, args=(), saves=None, *, cpu=False):
    """Returns the exit code. saves: a list for every .blend the script saves, each as its path and whether it's new."""
    t = time.time()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"      # leave no clutter beside the commands
    os.environ["PWD"] = os.getcwd()      # where Blender 4.5 takes a path to begin that isn't whole. A program that starts this in another folder leaves the old one in there
    try:
        blender = look.find_blender()
    except OSError as error:
        sys.exit("error: %s" % error)
    cmd = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python-expr",
           "import sys; sys.dont_write_bytecode = True; sys.stdout.reconfigure(line_buffering=True, encoding='utf-8', errors='replace'); sys.path.insert(0, %r); import gde; from gde import look; look.CPU_ONLY = %r; gde.fresh(); %s" % (HERE, cpu, code), "--"] + list(args)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", **look.ALONE)
    def stop(*_):           # stopping this stops Blender too
        look.stop(p)
        sys.exit(130)
    for name in ("SIGTERM", "SIGINT", "SIGHUP"):      # the last is a terminal that was closed, which Windows doesn't have
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), stop)
    said, trace, inside = queue.Queue(), [], False
    def listen():
        for line in p.stdout:
            said.put(line)
        said.put(None)
    threading.Thread(target=listen, daemon=True).start()
    while (line := heard(said)) is not None:
        line = line.rstrip()
        if saves is not None and line.startswith(SAVED):
            with suppress(ValueError):      # something else came between
                saves.append(json.loads(line[len(SAVED):]))
            continue
        if line.startswith("Traceback"):
            trace, inside = [], True
        if inside:
            trace.append(line)
            if line and not line.startswith((" ", "Traceback", "During", "The above")):
                inside = False
            continue
        if not NOISE.search(line):
            print(line, flush=True)
    code = look.waited(p)
    if trace and code:
        keep = [x for x in trace if not re.match(r"^\s+[\^~]+\s*$", x)]
        print("\n".join(keep[-14:]))
    print("%s in %.0f s" % ("FAILED" if code else "done", time.time() - t))
    return code


if __name__ == "__main__":
    main()
