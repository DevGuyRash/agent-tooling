"""What of a file only works on one of Linux, a Mac and Windows, as far as that can be read off it without running it there. Plain Python."""
import ast
from pathlib import Path
import re

MODULES = {"fcntl", "grp", "posix", "pty", "pwd", "readline", "resource", "syslog", "termios", "tty", "msvcrt", "winreg", "winsound"}
NAMES = {  # what else isn't everywhere, by the module it's in
    "os": {"chown", "fchmod", "fork", "forkpty", "getgid", "getloadavg", "getpgid", "getuid", "geteuid", "killpg", "mkfifo", "sched_getaffinity", "setpgid", "setsid", "startfile", "sysconf", "uname", "wait3"},
    "signal": {"SIGALRM", "SIGHUP", "SIGKILL", "SIGPIPE", "SIGQUIT", "SIGUSR1", "SIGUSR2", "alarm", "pause", "setitimer", "CTRL_C_EVENT", "CTRL_BREAK_EVENT"},
    "ctypes": {"windll", "WinDLL"}, "subprocess": {"CREATE_NEW_CONSOLE", "CREATE_NEW_PROCESS_GROUP", "CREATE_NO_WINDOW"},
}
PLACES = re.compile(r"(/(Applications|Library|Users|bin|dev|etc|home|mnt|opt|proc|sys|tmp|usr|var)(/|$)|~[/\\]|[A-Za-z]:[/\\])")
ASKS = r"sys\.platform|os\.name|platform\.system|hasattr\(|WINDOWS"  # how somebody asks which system it is
TEXTS = {"open": 1, "read_text": 0, "write_text": 1}  # what reads or writes a text, and where its encoding stands if it isn't named


def alone(file):
    """A sentence for each thing. What asks first which system it's on, or is ready for it not to be there, is fine."""
    tree = ast.parse(Path(file).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            child.above = node
    for node in ast.walk(tree):
        says = ""
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = {alias.name.partition(".")[0] for alias in node.names} if isinstance(node, ast.Import) else {(node.module or "").partition(".")[0]} if not node.level else set()
            says = ", ".join(sorted(names & MODULES)) and f"only some systems have {', '.join(sorted(names & MODULES))}"
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.attr in NAMES.get(node.value.id, ()):
            says = f"only some systems have {node.value.id}.{node.attr}"
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and PLACES.match(node.value) and not isinstance(node.above, ast.Expr):
            says = f"{node.value!r} is a place on one kind of computer"
        elif isinstance(node, ast.Call) and (name := getattr(node.func, "attr", getattr(node.func, "id", ""))) in TEXTS and not any(word.arg == "encoding" for word in node.keywords):
            whole = " ".join(one.value for one in (*node.args, *(word.value for word in node.keywords)) if isinstance(one, ast.Constant) and isinstance(one.value, str))
            if not (name == "open" and (re.search(r"\b[rwax]?\+?b\+?\b|\b[rwax]b", whole) or not isinstance(node.func, ast.Name) and getattr(node.func.value, "id", "") not in ("io", "path", "Path"))):
                says = f"{name}() without an encoding reads and writes another one under Windows. Say encoding=\"utf-8\""
        if says and not asked(node):
            yield f"line {node.lineno}: {says}"


def asked(node, within=()):
    """Whether that stands where somebody has asked for the system, or is ready for what isn't there. In a function it's enough if everybody has who calls that. within: the functions this is looked up for."""
    while node := getattr(node, "above", None):
        if isinstance(node, ast.Try) and node.handlers or isinstance(node, (ast.If, ast.IfExp, ast.BoolOp, ast.FunctionDef)) and re.search(ASKS, ast.unparse(node)):
            return True
        if isinstance(node, ast.FunctionDef) and node.name not in within:
            calls = [one for one in ast.walk(top(node)) if isinstance(one, ast.Call) and getattr(one.func, "id", "") == node.name]
            if calls and all(asked(one, (*within, node.name)) for one in calls):
                return True
    return False


def top(node):
    """The whole file that something stands in."""
    while above := getattr(node, "above", None):
        node = above
    return node
