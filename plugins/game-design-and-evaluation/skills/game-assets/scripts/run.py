#!/usr/bin/env python3
"""Start a build:   python3 run.py --new "Frost Bison" [their-picture.png]      writes "Frost Bison/build.py" with its beginning and end in place
Run it in Blender, quietly:   python3 run.py build.py [your own arguments]
For long jobs on a host that cuts commands short:  python3 run.py --later build.py [...]   then   python3 run.py --wait build.py
(--later leaves it running and writes build.log; --wait shows what it has said, for up to 100 seconds, and may be repeated)

Finds Blender, puts the gde toolkit on the path, starts from an empty scene, drops Blender's chatter, and shows an error last, where you will see it.
Inside the script, your arguments are in sys.argv after "--". Plain Python 3.9 or later; nothing to install.
"""
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NOISE = re.compile(r"^\d\d:\d\d[.:]\d+ +\S+ +\||^(Fra:|Saved:|Info:|Read prefs|Blender \d|Blender quit|Warning: .*(deprecat|region type))|DeprecationWarning|^\s*$|"
                   r"^\d\d:\d\d:\d\d \| (INFO|WARNING)|MeshOptimizer|use_nodes|^Color management|^\S*/?\.config|HIPEW|^\s+\| |Draco is available|Failed to retain|^\s+\|\s*$|QuadriFlow: The mesh needs")


def blender():
    found = os.environ.get("BLENDER") or shutil.which("blender")
    if not found:
        spots = ["/Applications/Blender*.app/Contents/MacOS/Blender", "C:/Program Files/Blender Foundation/Blender*/blender.exe",
                 "/opt/blender*/blender", "/snap/bin/blender", os.path.expanduser("~/blender*/blender")]
        found = next((p for s in spots for p in sorted(glob.glob(s), reverse=True)), None)
    if not found:
        sys.exit("Blender was not found. Put it on PATH, or set BLENDER to its full path.")
    return found


START = '''# %(name)s
# What makes this one this one?
# Its outline as a black cut-out, its few colours, its size in metres:
import os, sys
sys.path.insert(0, %(here)r)
from gde import *                       # everything in TOOLS.md. Plain bpy works beside it
HERE = os.path.dirname(os.path.abspath(__file__)) + os.sep
%(picture)s

# ---- Build it here. Metres, Z up, its front faces -Y, its own left is +X.


# ---- Keep this last. Every run photographs all sides and says what stands out. With --final it also makes the portrait and the game files.
finish(%(end)s)
'''
PICTURE = '''
# %(file)s is %(w)d x %(h)d pixels, counted from its top left. Give a few spots you can see on both sides of it, or know the place of, and solve() finds
# the camera and how deep everything lies. Guessed by eye, things that stand behind each other come out side by side.
ref = Shot(HERE + %(file)r, view=(35, 10), size=2.0)      # your guess: degrees round to its own left, degrees up, and how big it is in metres
# ref.ruler(HERE + "zoom.png", box=(left, top, right, bottom))      a part of it, enlarged, with pixel numbers to read
# ref.pair("eye", (x, y), (x, y));   ref.point("nose", (x, y), on="mid");   ref.point("near hoof", (x, y), on="ground");   ref.before("near horn", "hump")
# ref.solve()                                                       then ref["eye.L"] is a place in metres to build at
'''


def new(args):
    """A folder with a build.py that already begins and ends well."""
    name = args[0]
    os.makedirs(name, exist_ok=True)
    path = os.path.join(name, "build.py")
    if os.path.exists(path):
        sys.exit(path + " is already there, so it was left alone.")
    picture, end = "", 'view=(35, 12), light="studio"'
    if len(args) > 1:
        file = os.path.basename(args[1])
        if os.path.abspath(args[1]) != os.path.abspath(os.path.join(name, file)):
            shutil.copyfile(args[1], os.path.join(name, file))
        seen = subprocess.run([blender(), "-b", "--factory-startup", "--python-expr", "import bpy; i = bpy.data.images.load(%r); print('SIZE', *i.size)" % os.path.abspath(args[1])],
                              capture_output=True, text=True, errors="replace").stdout
        w, h = re.search(r"SIZE (\d+) (\d+)", seen).groups()
        picture, end = PICTURE % dict(file=file, w=int(w), h=int(h)), 'like=ref, view="like", light="day"'
    with open(path, "w", encoding="utf-8") as f:
        f.write(START % dict(name=os.path.basename(os.path.abspath(name)), here=HERE, picture=picture, end=end))
    print("wrote %s. Fill in the middle, then:  python3 %s %s" % (path, os.path.abspath(__file__), path))


def later(args):
    log = os.path.splitext(args[0])[0] + ".log"
    with open(log, "w") as f:
        kw = {"creationflags": 0x8 | 0x200} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__)] + args, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
    print("running on its own; see it with:  python3 %s --wait %s" % (os.path.abspath(__file__), args[0]))


def wait(args, seconds=100):
    log, t = os.path.splitext(args[0])[0] + ".log", time.time()
    while True:
        text = open(log, errors="replace").read() if os.path.exists(log) else ""
        last = text.strip().split("\n")[-1]
        over = re.match(r"(done|FAILED) in \d+ s", last)
        if over or time.time() - t > seconds:
            print(text[-6000:])
            print("" if over else "... still running")
            sys.exit(1 if over and last.startswith("FAILED") else 0)
        time.sleep(1)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] in ("--new", "--later", "--wait") and len(sys.argv) > 2:
        return {"--new": new, "--later": later, "--wait": wait}[sys.argv[1]](sys.argv[2:])
    path = os.path.abspath(sys.argv[1])
    sys.exit(play("from gde import door; door.open_any(%r)" % path, sys.argv[2:]))


def play(code, args=()):
    """Run some Python in Blender with the toolkit at hand, without Blender's chatter. Returns the exit code."""
    t = time.time()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"      # leave no clutter beside the toolkit
    cmd = [blender(), "-b", "--factory-startup", "--python-exit-code", "1", "--python-expr",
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
