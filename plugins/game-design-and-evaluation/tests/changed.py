"""Runs the tests that a change can reach, what takes little first, and says which those are and what it leaves out.

    python3 tests/changed.py                every test that could come out otherwise than when it last passed on this computer
    python3 tests/changed.py --say          only says which those are, and why
    python3 tests/changed.py show looks     only those in test_tools_show.py and test_tools_looks.py
    python3 tests/changed.py --near         without those that only ask for a list or a table in which something is new or different
    python3 tests/changed.py --minutes 10   begins nothing more once that time is up
    python3 tests/changed.py --all          every one, as GitHub does it for a release

While a test runs, reach/sitecustomize.py notes the functions it goes through, in Blender too, and the files and folders it reads. All of that is kept with what it was like then, so nobody has to say what
belongs to what. A test is run again if

  - a function that it went through is different now, or gone
  - a value, a class or an import is different whose name is used in one of those functions
  - something new has a name that one of them uses, such as a method that takes the place of an inherited one
  - a file that it read is different, or a folder that it looked into holds other files
  - it never passed here, or not with this Python and this Blender

Comments and what functions say about themselves don't count. Names are only compared as words, so this rather runs too much than too little.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import functools
import gc
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple
import unittest

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
SCRIPTS = "skills/game-assets/scripts/"
CACHE = os.environ.get("LOCALAPPDATA") if os.name == "nt" else Path.home() / "Library" / "Caches" if sys.platform == "darwin" else os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
KEPT = Path(os.environ.get("REACH_KEPT") or Path(CACHE, "game-design-and-evaluation-tests"))
TIMES = 6  # how many times a test passed are kept, for those who go back and forth between versions
# Who reads a file only for one thing in it, and who only to tell whether it has changed or to take it along.
ONLY = {"told.py::about": "ABOUT", "work.py::written": "", "packing.py::imported": "", "packing.py::pack": "", "packing.py::needed": "", "packing.py::<listcomp>": ""}


class Unit(NamedTuple):
    """One piece of a file. does: a function. holds: a value, a class or an import, by its name. entry: one of many in a table or a list. rest: what's done when the file is taken in."""

    kind: str
    mark: str  # tells it from another version of itself
    bound: str  # the name that others use it by
    names: list  # every word in it that could be the name of something
    first: int
    last: int


def units(text):
    """What a file is made of, as {a name for each piece: the Unit}."""
    found = {}

    def add(name, kind, bound, whole, *nodes):
        """whole: what it takes up in the file. nodes: what counts of that."""
        said = "".join(ast.dump(node) for node in nodes)
        names = {getattr(one, "id", "") or getattr(one, "attr", "") or (one.value if isinstance(getattr(one, "value", None), str) and one.value.isidentifier() else "") for node in nodes for one in ast.walk(node)}
        lines = [getattr(whole, "lineno", 0), getattr(whole, "end_lineno", 0), *(by.lineno for by in getattr(whole, "decorator_list", ()))]
        if name in found:  # it's said twice, as a property and what sets it
            said, names, lines = found[name].mark + said, names | set(found[name].names), [*lines, found[name].first, found[name].last]
        found[name] = Unit(kind, hashlib.sha256(said.encode()).hexdigest()[:16], bound, sorted(names - {""}), min(lines), max(lines))

    def take(body, inside=""):
        for one in body:
            if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef)):
                says = ast.get_docstring(one, clean=False) is not None
                add(inside + one.name, "does", one.name, one, *one.decorator_list, one.args, *one.body[says:])
                for by in one.decorator_list:  # which may put it on a list, with what's said of it there
                    if isinstance(by, ast.Call):
                        add(f"@{inside}{one.name}", "entry", getattr(by.func, "id", getattr(by.func, "attr", "")), None, by)
            elif isinstance(one, ast.ClassDef):
                add(inside + one.name, "holds", one.name, None, *one.decorator_list, *one.bases, *one.keywords, ast.Name(one.name))
                take(one.body[ast.get_docstring(one, clean=False) is not None :], inside + one.name + ".")
            elif isinstance(one, (ast.Import, ast.ImportFrom)):
                for alias in one.names:
                    bound = alias.asname or alias.name.partition(".")[0]
                    words = [ast.Name(word) for word in (alias.name + "." + (getattr(one, "module", "") or "")).split(".")]
                    add(f"import {inside}{bound}", "holds", bound, None, *words, ast.Constant(getattr(one, "level", 0)))
            elif isinstance(one, (ast.Assign, ast.AnnAssign)) and all(isinstance(to, (ast.Name, ast.Tuple)) for to in getattr(one, "targets", [getattr(one, "target", None)])):
                for to in [name for target in getattr(one, "targets", [getattr(one, "target", None)]) for name in ast.walk(target) if isinstance(name, ast.Name)]:
                    if isinstance(one.value, ast.Dict) and len(one.value.keys) > 1 and all(isinstance(key, ast.Constant) for key in one.value.keys):
                        for key, value in zip(one.value.keys, one.value.values):
                            add(f"{inside}{to.id}[{key.value}]", "entry", to.id, value, value)
                    else:
                        add(inside + to.id, "holds", to.id, one, one)
            elif not isinstance(one, ast.Pass) and not (isinstance(one, ast.Expr) and isinstance(one.value, ast.Constant)):
                add(inside + "rest", "rest", "", None, one)

    tree = ast.parse(text)
    if (says := ast.get_docstring(tree, clean=False)) is not None:
        add("__doc__", "holds", "__doc__", None, ast.Constant(says))
    take(tree.body)
    return found


class Files:
    """What our files are like now, and what those were like that a test once went through."""

    def __init__(self):
        self.marks, self.known, self.text = {}, {}, {}

    def mark(self, name):
        """What tells a file or what's in a folder from another version of it, or nothing where there's none. It's looked at once, so a change made while this runs counts the next time."""
        if name not in self.marks:
            path = HOME / name
            inside = path.is_dir() and "\n".join(sorted(one.name for one in path.iterdir() if one.name != "__pycache__" and not one.name.startswith(".")))
            self.text[name] = inside.encode() if path.is_dir() else path.read_bytes() if path.is_file() else b""
            self.marks[name] = hashlib.sha256(self.text[name]).hexdigest()[:24] if path.exists() else ""
        return self.marks[name]

    def units(self, name, mark=None):
        """What a file is made of now, or was made of when it had that mark. Nobody can say it of one that was never written down."""
        mark = self.mark(name) if mark is None else mark
        if mark not in self.known:
            kept = KEPT / "files" / f"{mark}.json"
            if kept.is_file():
                self.known[mark] = {name: Unit(*one) for name, one in json.loads(kept.read_text(encoding="utf-8")).items()}
            elif mark and mark == self.mark(name):
                self.known[mark] = units(self.text[name])
                keep(kept, self.known[mark])
            else:
                self.known[mark] = {}
        return self.known[mark]


def keep(file, what):
    """Writes something down in one go, since others may do the same just now."""
    file.parent.mkdir(parents=True, exist_ok=True)
    rough = file.with_suffix(f".{os.getpid()}-{time.monotonic_ns()}")
    rough.write_text(json.dumps(what), encoding="utf-8")
    rough.replace(file)


def why(test, record, files):
    """Why a test could come out otherwise than when that was written down, as (whether it's near, what's different), or nothing if it can't."""
    far = None
    for name, (mark, only) in record["read"].items():
        if files.mark(name) != mark:
            if only and (one := files.units(name).get(only)) and (old := files.units(name, mark).get(only)) and one.mark == old.mark:
                continue
            if not (HOME / name).is_dir():
                return True, f"reads {short(name)}"
            far = far or (False, f"asks what there is in {short(name)}")
    different = [name for name, mark in record["files"].items() if files.mark(name) != mark]
    if not different:
        return far
    ran, then = {name: set(some) for name, some in record["ran"].items()}, {name: files.units(name, mark) for name, mark in record["files"].items()}
    puts = {one.bound for some in then.values() for name, one in some.items() if name[0] == "@"}  # what puts functions on a list, by standing over them, which happens for everybody
    words = {word for name in ran for one in ran[name] - puts if one in then[name] for word in then[name][one].names}
    held = [one for some in then.values() for one in some.values() if one.kind in ("holds", "entry")]
    while more := {word for one in held if one.bound in words for word in one.names} - words:  # what goes into a value counts as well
        words |= more
    for name in different:
        old, new = then[name], files.units(name)
        for one in sorted(old.keys() | new.keys()):
            was, now = old.get(one), new.get(one)
            if was and now and was.mark == now.mark:
                continue
            what, went = now or was, one in ran.get(name, ())
            if what.kind == "rest" or went or what.kind == "does" and not was and what.bound in words:
                return True, f"{'loads' if what.kind == 'rest' else 'goes through' if went else 'could now go through'} {short(name)}" + f": {one}" * (what.kind != "rest")
            if what.kind == "holds" and what.bound in words and (one != "__doc__" or any("__doc__" in old[by].names for by in ran.get(name, ()) if by in old)):
                return True, f"uses {short(name)}: {one}"
            lists = {what.bound} if one[0] != "@" else {word for some in then.values() if what.bound in some for word in some[what.bound].names if word in some}
            if what.kind == "entry" and lists & words:
                its = one.strip("@]").replace("[", ".").rpartition(".")[2].lower().replace("-", "_")
                far = (True, f"is about {short(name)}: {one}") if its and its in test.lower() else far or (False, f"asks for a list with {short(name)}: {one}")
                if far[0]:
                    return far
    return far


def short(name):
    return name.removeprefix(SCRIPTS)


# --- running them ------------------------------------------------------------------------------------------------------------------------


class Told(unittest.TextTestResult):
    """Says for each test how it went, and has the notes on what it goes through kept apart from the others'."""

    def __init__(self, *args, **more):
        super().__init__(*args, **more)
        self.went, self.notes = [], getattr(sys.modules.get("sitecustomize"), "NOTES", None)

    def startTest(self, test):
        super().startTest(test)
        for one in gc.get_objects():
            if isinstance(one, functools._lru_cache_wrapper):  # or it wouldn't go through what another test has asked for already
                one.cache_clear()
        self.to(str(len(self.went)))
        self.began, self.before = time.monotonic(), self.wrong()

    def stopTest(self, test):
        left = any(isinstance(one, subprocess.Popen) and one.poll() is None for one in gc.get_objects())  # nobody could tell whose notes those are that it still makes
        how = "failed" if self.wrong() > self.before else "skipped" if self.skipped and self.skipped[-1][0] is test else "left something at work" if left else "passed"
        self.went.append((test.id(), how, time.monotonic() - self.began))
        self.to("class")
        super().stopTest(test)

    def wrong(self):
        return len(self.failures) + len(self.errors) + len(self.unexpectedSuccesses)

    def to(self, name):
        Path(os.environ["REACH"], "now").write_text(name, encoding="utf-8")
        self.notes.begin()


def one(names):
    """Runs some tests of one class. That's done in a program of its own, so that what's only done once belongs to nobody but them."""
    began, tests = time.monotonic(), unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TextTestRunner(verbosity=0, resultclass=Told).run(tests)
    Path(os.environ["REACH"], "went.json").write_text(json.dumps([result.went, time.monotonic() - began, result.wrong()]), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


def run(names, files, seen):
    """The same from outside. Gives back [(test, how it went, seconds)] and what was said, and keeps what each went through that passed. seen: gets every function that one of them went through."""
    with tempfile.TemporaryDirectory(prefix="reach-") as folder:
        Path(folder, "now").write_text("class", encoding="utf-8")
        env = dict(os.environ, REACH=folder, REACH_HOME=str(HOME), BLENDER_SYSTEM_SCRIPTS=str(HERE / "reach" / "blender"), PYTHONDONTWRITEBYTECODE="1")
        env["PYTHONPATH"] = os.pathsep.join([str(HERE / "reach"), *filter(None, [os.environ.get("PYTHONPATH")])])
        done = subprocess.run([sys.executable, "-X", "faulthandler", __file__, "--one", *names], cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        told = Path(folder, "went.json")
        went, whole, wrong = json.loads(told.read_text(encoding="utf-8")) if told.exists() else ([], 0, 1)
        shared, now = whole - sum(seconds for *_, seconds in went), Files()
        for k, (test, how, seconds) in enumerate(went):
            record = gathered([*Path(folder).glob("class.*"), *Path(folder).glob(f"{k}.*")], files)
            seen.update((name, unit) for name, some in record["ran"].items() for unit in some)
            if how == "passed" and record.pop("blind"):
                went[k] = test, "passed unseen", seconds
            elif how == "passed" and any(now.mark(name) != files.mark(name) for name in (*record["files"], *record["read"])):
                went[k] = test, "passed meanwhile", seconds
            elif how == "passed":
                keep_record(test, dict(record, seconds=seconds, shared=shared, **{"with": about(record["blender"])}))
    missing = [(name, "failed", 0.0) for name in names if name not in {test for test, *_ in went}] if wrong else []
    return [tuple(one) for one in went] + missing, done.stdout + f"it ended with {done.returncode} before it was done\n" * (not told.exists())


def gathered(notes, files):
    """What all those notes say, in the way it's kept."""
    ran, read, starts, inside, blind = {}, {}, 0, 0, False
    for note in notes:
        for line in note.read_text(encoding="utf-8").splitlines():
            what, *more = line.split("\t")
            if what == "ran":
                lines = ran.setdefault(more[0], set())
                lines |= {int(more[1])} - {0}
            elif what in ("read", "listed") and ONLY.get(more[1], more[1]) != "":
                only = ONLY.get(more[1], "")
                read[more[0]] = "" if only != read.get(more[0], only) else only
            starts, inside, blind = starts + (what == "starts"), inside + (what == "inside"), blind or what == "blind"
    units = {name: {unit for line in lines for unit, one in files.units(name).items() if one.kind != "rest" and one.first <= line <= one.last} for name, lines in ran.items() if files.mark(name)}
    return dict(files={name: files.mark(name) for name in units}, ran={name: sorted(some) for name, some in units.items()}, read={name: (files.mark(name), only) for name, only in read.items()},
                blender=starts > 0, blind=blind or starts > inside)


@functools.lru_cache(maxsize=None)
def about(blender):
    """What it ran with, which it has to pass with again when that's another."""
    known = dict(python=sys.version.split()[0], system=sys.platform)
    if blender:
        sys.path.insert(0, str(HOME / SCRIPTS))
        import look

        file = look.find_blender()
        known["blender"] = f"{file} {os.stat(file).st_size} {os.stat(file).st_mtime_ns}"
    return known


def keep_record(test, record):
    file = KEPT / "tests" / f"{test}.json"
    old = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []
    keep(file, [record, *(one for one in old if (one["files"], one["read"]) != (record["files"], json.loads(json.dumps(record["read"]))))][:TIMES])


def every(names=()):
    """Every test there is, or those of these files, by its name."""
    def each(suite):
        for one in suite:
            yield from each(one) if isinstance(one, unittest.TestSuite) else [one]

    sys.path.insert(0, str(HERE))
    load = unittest.defaultTestLoader
    suite = load.loadTestsFromNames([f"test_tools_{name}" if (HERE / f"test_tools_{name.partition('.')[0]}.py").is_file() else name for name in names]) if names else load.discover(str(HERE))
    return [test.id() for test in each(suite)]


def main(argv):
    p = argparse.ArgumentParser(prog="changed.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", metavar="NAME", help="only the tests in these files, as show for test_tools_show.py, or in test_tools_show.Show")
    p.add_argument("--say", action="store_true", help="only say what would be run, and why")
    p.add_argument("--all", action="store_true", help="run every one, whatever it goes through")
    p.add_argument("--near", action="store_true", help="leave out those that only ask for a list or a table in which something is new or different")
    p.add_argument("--minutes", type=float, default=1e9, metavar="M", help="begin nothing more after so many minutes")
    p.add_argument("--blenders", type=int, default=2, metavar="N", help="how many tests that need Blender run at a time (default 2, each of which takes a few GB of memory)")
    args = p.parse_args(argv)
    began, files, tests = time.monotonic(), Files(), every(args.files)
    for path in HOME.rglob("*"):  # all of it now, since somebody may go on working while the tests run
        if "__pycache__" not in path.parts:
            files.mark(path.relative_to(HOME).as_posix())
    kept = {test: json.loads(file.read_text(encoding="utf-8")) if (file := KEPT / "tests" / f"{test}.json").is_file() else [] for test in tests}
    fresh = {(name, unit) for name in ours() for unit, one in files.units(name).items() if one.kind == "does" and not name.startswith("tests/")} - known(kept, files)
    todo, far = {}, []
    for test, records in kept.items():
        now = [why(test, one, files) for one in records if one["with"] == about(one["blender"])]
        reason = (True, "is new here" if not records else "never passed with this Python and this Blender") if not now else None if None in now else min(now, key=lambda one: one[0])
        if args.all or reason and (reason[0] or not args.near):
            todo[test] = reason[1] if reason else "all of them are asked for"
        elif reason:
            far.append(test)
    takes = lambda test: kept[test][0]["seconds"] if kept[test] else 5.0
    print(f"{len(todo)} of {len(tests)} tests can come out otherwise than when they passed" + (f". In turn they take about {clock(sum(map(takes, todo)))}" if todo else ""), flush=True)
    reasons = {}
    for test, reason in todo.items():
        reasons.setdefault(reason, []).append(test)
    for reason, some in sorted(reasons.items(), key=lambda pair: -len(pair[1]))[:20]:
        print(f"  {len(some):4} {reason}" + f"  ({some[0].removeprefix('test_tools_')}{', ...' if len(some) > 1 else ''})")
    if args.say:
        return 0

    chunks = {}
    for test in todo:
        chunks.setdefault((test.rpartition(".")[0], not kept[test] or kept[test][0]["blender"]), []).append(test)
    shared = lambda some: max((kept[test][0]["shared"] for test in some if kept[test]), default=0)
    order = sorted(chunks.items(), key=lambda pair: shared(pair[1]) + sum(map(takes, pair[1])))
    went, late, seen = [], [], set()

    def do(some):
        if time.monotonic() - began > args.minutes * 60:
            late.extend(some)
            return
        out, said = run(sorted(some, key=takes), files, seen)
        went.extend(out)
        bad = [test for test, how, _ in out if how == "failed"]
        print(f"{'FAILED' if bad else 'passed'}  {some[0].rpartition('.')[0].removeprefix('test_tools_')}: {len(out)} in {clock(sum(seconds for *_, seconds in out))}" + (f"\n{said}" if bad else ""), flush=True)

    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as plain, ThreadPoolExecutor(args.blenders) as heavy:
        for job in [(heavy if blender else plain).submit(do, some) for (_, blender), some in order]:
            job.result()
    bad = sorted(test for test, how, _ in went if how == "failed")
    print(f"\n{sum(how != 'failed' for _, how, _ in went)} passed and {len(bad)} failed in {clock(time.monotonic() - began)}")
    for text, some in (("left out, since all they go through is as it was when they passed", len(tests) - len(todo) - len(far)), ("left out, since they only ask for a list with something else in it", len(far)),
                       ("left out, since the time was up", len(late)), ("that skipped themselves run again the next time", sum(how == "skipped" for _, how, _ in went)),
                       ("that passed run again the next time, since their Blender is older than Python 3.12 and can't say what it goes through", sum(how == "passed unseen" for _, how, _ in went)),
                       ("that passed run again the next time, since a file that they go through was changed meanwhile", sum(how == "passed meanwhile" for _, how, _ in went))):
        if some:
            print(f"{some} {text}")
    if unseen := sorted(fresh - seen) if not (args.files or late or args.near) else []:
        print(f"no test goes through these {len(unseen)}, which are new or different: " + ", ".join(f"{short(name)}: {unit}" for name, unit in unseen[:20]) + ", ..." * (len(unseen) > 20))
    print("\n".join(f"FAILED {test}" for test in bad))
    return 1 if bad else 0


def ours():
    """Every file of ours with functions in it."""
    return sorted(path.relative_to(HOME).as_posix() for path in HOME.rglob("*.py") if "__pycache__" not in path.parts)


def known(kept, files):
    """Every function that a test went through as it is now."""
    return {(name, unit) for records in kept.values() for one in records for name, some in one["ran"].items() if (now := files.units(name)) and (old := files.units(name, one["files"][name]))
            for unit in some if unit in now and unit in old and now[unit].mark == old[unit].mark}


def clock(seconds):
    return f"{seconds:.1f} s" if seconds < 60 else f"{seconds / 60:.0f} min"


if __name__ == "__main__":
    sys.exit(one(sys.argv[2:]) if sys.argv[1:2] == ["--one"] else main(sys.argv[1:]))
