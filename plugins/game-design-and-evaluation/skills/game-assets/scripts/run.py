"""Run Python inside Blender for the other commands, without Blender's chatter. An error comes last, where it will be seen.

    python3 run.py build.py [your own arguments]      the same for a script of your own, which finds them in sys.argv after "--"
"""
import os
import re
import signal
import subprocess
import sys
import time

import look

HERE = os.path.dirname(os.path.abspath(__file__))
NOISE = re.compile(r"^\d\d:\d\d[.:]\d+ +\S+ +\||^(Fra:|Saved:|Info:|Read prefs|Blender \d|Blender quit|Warning: .*(deprecat|region type))|DeprecationWarning|^\s*$|"
                   r"^\d\d:\d\d:\d\d \| (INFO|WARNING)|MeshOptimizer|use_nodes|^Color management|^\S*/?\.config|HIPEW|^\s+\| |Draco is available|Failed to retain|^\s+\|\s*$|QuadriFlow: The mesh needs")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(play("from gde import door; door.open_any(%r)" % os.path.abspath(sys.argv[1]), sys.argv[2:]))


def play(code, args=()):
    """Returns the exit code."""
    t = time.time()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"      # leave no clutter beside the commands
    try:
        blender = look.find_blender()
    except OSError as error:
        sys.exit("error: %s" % error)
    cmd = [blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python-expr",
           "import sys; sys.dont_write_bytecode = True; sys.stdout.reconfigure(line_buffering=True); sys.path.insert(0, %r); import gde; gde.fresh(); %s" % (HERE, code), "--"] + list(args)
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    def stop(*_):           # stopping this stops Blender too
        p.kill()
        sys.exit(130)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    trace, inside = [], False
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith("Traceback"):
            trace, inside = [], True
        if inside:
            trace.append(line)
            if line and not line.startswith((" ", "Traceback", "During", "The above")):
                inside = False
            continue
        if not NOISE.search(line):
            print(line, flush=True)
    code = p.wait()
    if trace and code:
        keep = [x for x in trace if not re.match(r"^\s+[\^~]+\s*$", x)]
        print("\n".join(keep[-14:]))
    print("%s in %.0f s" % ("FAILED" if code else "done", time.time() - t))
    return code


if __name__ == "__main__":
    main()
