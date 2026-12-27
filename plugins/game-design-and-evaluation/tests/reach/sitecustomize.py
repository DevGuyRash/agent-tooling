"""Notes which files and functions of ours a program goes through and what else of ours it reads, for changed.py in the folder above. Python runs a file of this name before anything else wherever PYTHONPATH
leads to it, and Blender what lies in blender/startup.

REACH names the folder for the notes, and a file in it called "now" the test that's running. Without REACH nothing happens here. Each function is noted once and then left alone, so it costs next to nothing.
"""
import os
import sys

SCRIPTS = "skills/game-assets/scripts/"
UNSEEN = "os.system", "os.fork", "os.forkpty", "os.exec", "os.spawn"  # ways to start something that nobody waits here to hear from


class Notes:
    """What this program does, line by line in a file of its own:
    began    it's here and takes notes: a python or a blender, its number and that of who started it
    starts   it has started another one that has to say so too
    loaded   a file of ours was taken in
    ran      a function of ours, as its file and a line in it
    want     something was asked for by name that wasn't there yet, wherever it came from then
    home     a folder of ours that such things are looked for in
    read     a file or a folder of ours was looked into, and by whom
    blind    it can't say what it goes through, and why"""

    def __init__(self, folder, home):
        self.folder, self.home, self.roots = folder, home + os.sep, {}
        self.stays = {}  # what was done while files were taken in, which is done for every test that comes after, too
        self.begin()
        self.note("began", "blender" if "bpy" in sys.modules else "python", os.getpid(), os.getppid())
        sys.addaudithook(self.asked)
        if not hasattr(sys, "monitoring"):  # before Python 3.12, which Blender 4.5 brings
            self.note("blind", f"Python {sys.version_info[0]}.{sys.version_info[1]} can't say what it goes through")
            return
        watching = sys.monitoring
        watching.use_tool_id(watching.COVERAGE_ID, "reach")
        watching.register_callback(watching.COVERAGE_ID, watching.events.PY_START, self.entered)
        watching.set_events(watching.COVERAGE_ID, watching.events.PY_START)

    def begin(self):
        """What comes from here on belongs to the test that's named now."""
        with open(os.path.join(self.folder, "now"), encoding="utf-8") as file:
            name = file.read()
        self.known, self.out = set(), open(os.path.join(self.folder, f"{name}.{os.getpid()}"), "a", buffering=1, encoding="utf-8")
        for what in self.stays:
            self.note(*what)
        if hasattr(sys, "monitoring"):
            sys.monitoring.restart_events()

    def note(self, *what, stays=False):
        if stays:
            self.stays[what] = True
        if what not in self.known:
            self.known.add(what)
            self.out.write("\t".join(map(str, what)) + "\n")

    def ours(self, path):
        """A path from our folder on, also in a packed copy that was unpacked elsewhere, or nothing."""
        if path.startswith(self.home):
            return path[len(self.home) :].replace(os.sep, "/")
        root = self.root(os.path.dirname(path))
        name = root and SCRIPTS + path[len(root) + 1 :].replace(os.sep, "/")
        return name if name and os.path.isfile(self.home + name) else ""

    def root(self, folder):
        """The folder at or above this one that a packed copy lies in, which is known by what it's started with. Only where there is one that's remembered, since it may be unpacked later."""
        if folder in self.roots:
            return self.roots[folder]
        above = os.path.dirname(folder)
        found = folder if all(os.path.isfile(os.path.join(folder, *name)) for name in (("show.py",), ("photo", "worker.py"))) else self.root(above) if above != folder else ""
        if found:
            self.roots[folder] = found
        return found

    def entered(self, code, _):
        if name := self.ours(code.co_filename):
            if code.co_name == "<module>":
                self.note("loaded", name, stays=True)
            elif code.co_flags & 1:  # the body of a class isn't a function, and belongs to its file
                self.note("ran", name, code.co_firstlineno, stays=taking_in())
        return sys.monitoring.DISABLE

    def asked(self, event, args):
        """What a program asks the system for comes by here."""
        if event == "import":
            self.note("want", args[0], stays=True)
            for place in args[2] or ():
                if isinstance(place, str) and (place.startswith(self.home) or self.root(place) == place != ""):
                    self.note("home", place[len(self.home) :].replace(os.sep, "/") + "/" if place.startswith(self.home) else SCRIPTS, stays=True)
        elif event == "open" and isinstance(args[0], (str, os.PathLike)):
            if (name := self.ours(os.path.abspath(args[0]))) and (by := asker(name.endswith((".py", ".pyc")))):
                self.note("read", name, by)
        elif event in ("os.listdir", "os.scandir") and isinstance(args[0], (str, os.PathLike)):
            place = os.path.join(os.path.abspath(args[0]), "")
            if place.startswith(self.home) and (by := asker(True)):
                self.note("read", place[len(self.home) :].replace(os.sep, "/").rstrip("/") or ".", by)
        elif event == "subprocess.Popen":
            command = [os.fsdecode(one) for one in (args[1] if isinstance(args[1], (list, tuple)) else [args[1]]) if isinstance(one, (str, bytes, os.PathLike))]
            if (kind := kind_of(args[1])) and "--version" not in args[1]:
                self.out.write(f"starts\t{kind}\n")
            for one in command:
                if (name := self.ours(one)) and not name.endswith(".py"):  # such as what a browser runs. Our own notes what it does itself
                    self.note("read", name, "a program")
        elif event in UNSEEN:
            self.note("blind", f"it uses {event}")


def kind_of(command):
    """Whether it starts a Blender or a Python, which have to say what they go through, or nothing for anything else. A command is a list, and under Windows one line."""
    first = os.fsdecode(command[0]) if isinstance(command, (list, tuple)) else command[1:].partition('"')[0] if command.startswith('"') else command.partition(" ")[0]
    name, blender = (os.path.splitext(os.path.basename(one))[0].lower() for one in (first, os.environ.get("BLENDER", "")))
    return "blender" if "blender" in name or name == blender != "" else "python" if "python" in name else ""


def taking_in():
    """Whether that happens while a file is taken in, and not because somebody asked for it."""
    frame = sys._getframe(2)
    while frame:
        if frame.f_code.co_name == "<module>" and frame.f_globals.get("__name__") != "__main__":
            return True
        frame = frame.f_back
    return False


def asker(code):
    """Which of our functions wants something. code: whether it could be Python itself that takes in what's imported. Then it's nobody."""
    frame = sys._getframe()
    while frame:
        file = frame.f_code.co_filename
        if code and file.startswith("<frozen importlib"):
            return ""
        if NOTES.ours(file) and file != __file__:
            return f"{os.path.basename(file)}::{frame.f_code.co_name}"
        frame = frame.f_back
    return ""


NOTES = None
if os.environ.get("REACH") and os.path.exists(os.path.join(os.environ["REACH"], "now")):
    NOTES = Notes(os.environ["REACH"], os.environ["REACH_HOME"])
