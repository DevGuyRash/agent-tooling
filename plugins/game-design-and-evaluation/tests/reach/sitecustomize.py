"""Notes which of our functions a program goes through and which other files of ours it reads, for changed.py in the folder above. Python runs a file of this name before anything else wherever PYTHONPATH
leads to it, and Blender what lies in blender/startup.

REACH names the folder for the notes, and a file in it called "now" the test that's running. Without REACH nothing happens here. Each function is noted once and then left alone, so it costs next to nothing.
"""
import os
import re
import sys

SCRIPTS = "skills/game-assets/scripts/"


class Notes:
    """What this program does, line by line in a file of its own: ran, a file, a line in it. read, a file, by whom. listed, a folder, by whom. starts, where it starts a Blender, which says that it's inside one."""

    def __init__(self, folder, home):
        self.folder, self.home, self.out = folder, home + os.sep, None
        self.begin()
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
        self.note("inside" if "bpy" in sys.modules else "python")
        if hasattr(sys, "monitoring"):
            sys.monitoring.restart_events()

    def note(self, *what):
        if what not in self.known:
            self.known.add(what)
            self.out.write("\t".join(map(str, what)) + "\n")

    def ours(self, path):
        """A path from our folder on, also where a packed copy was unpacked elsewhere, or nothing."""
        if path.startswith(self.home):
            return path[len(self.home) :].replace(os.sep, "/")
        packed = re.search(r"[\\/]show-[^\\/]+[\\/](.+)", path)
        name = packed and SCRIPTS + packed[1].replace(os.sep, "/")
        return name if name and os.path.isfile(self.home + name) else ""

    def entered(self, code, _):
        if (code.co_flags & 1 or code.co_name == "<module>") and (name := self.ours(code.co_filename)):  # the body of a class isn't a function
            self.note("ran", name, 0 if code.co_name == "<module>" else code.co_firstlineno)
        return sys.monitoring.DISABLE

    def asked(self, event, args):
        """What a program asks the system for comes by here."""
        if event == "open" and isinstance(args[0], (str, os.PathLike)):
            if (name := self.ours(os.path.abspath(args[0]))) and (by := asker(name.endswith((".py", ".pyc")))):
                self.note("read", name, by)
        elif event in ("os.listdir", "os.scandir") and isinstance(args[0], (str, os.PathLike)):
            if ((name := self.ours(os.path.join(os.path.abspath(args[0]), ""))) or args[0] == self.home) and (by := asker(True)):
                self.note("listed", name.rstrip("/"), by)
        elif event == "subprocess.Popen" and isinstance(args[1], (list, tuple)):
            command = [os.fsdecode(one) for one in args[1] if isinstance(one, (str, bytes, os.PathLike))]
            if "blender" in os.path.basename(command[0]).lower() and {"-P", "--python"} & set(command):
                self.note("starts", len(self.known))
            for one in command:
                if (name := self.ours(one)) and not name.endswith(".py"):  # such as what a browser runs. Our own notes what it does itself
                    self.note("read", name, "a program")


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
