"""Runs the tests that a change can reach, what takes little first, and says which those are and what it leaves out.

    python3 tests/changed.py                every test that could come out otherwise than when it last passed on this computer
    python3 tests/changed.py --say          only says which those are, and why
    python3 tests/changed.py show looks     only those in test_tools_show.py and test_tools_looks.py
    python3 tests/changed.py --minutes 10   begins nothing more once that time is up
    python3 tests/changed.py --all          every one, whatever it goes through

While a test runs, reach/sitecustomize.py notes which files of ours are taken in, in Blender too, which of their functions the test goes through, and what else it reads. A test is run again if

  - what a function does is different now, and the test went through it
  - anything else is different in a file that was taken in: a value, an import, a class, something new, or how a function is called and what stands over it
  - a file that it read is different, or a folder that it looked into holds other files
  - something of ours has the name now of something that was asked for and came from elsewhere, or from nowhere
  - one of the programs that it started didn't say what it went through
  - it never passed here, or not with this Python, this Blender and this browser

So only a change to what a function does is told from the rest of its file. Everything else counts for all that take the file in, which is often too much and shouldn't be too little.
"""
import argparse
import ast
from collections import Counter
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
import unittest

HERE = Path(__file__).resolve().parent
HOME = HERE.parent
SCRIPTS = "skills/game-assets/scripts/"
CACHE = os.environ.get("LOCALAPPDATA") if os.name == "nt" else Path.home() / "Library" / "Caches" if sys.platform == "darwin" else os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
KEPT = Path(os.environ.get("REACH_KEPT") or Path(CACHE, "game-design-and-evaluation-tests"))
TIMES = 6  # how many times a test passed are kept, for those who go back and forth between versions
ALONG = {"work.py::written", "packing.py::imported", "packing.py::pack", "packing.py::needed", "packing.py::<listcomp>"}  # who reads a file only to tell whether it has changed, or to take it along
SAYS = {"told.py::about"}  # who reads one of ours only for a value in it, and that counts like taking it in
RUNS = {"tests/changed.py", "tests/reach/sitecustomize.py", "tests/reach/blender/startup/reach.py"}  # what does the running and the noting
ASKS = "THROWN", "BROWSER"  # settings that make another test of one


def pieces(text):
    """What a file of ours is made of, as (a mark for everything in it but what its functions do, {each function: (a mark for what it does, its first line, its last)})."""
    compile(text, "", "exec", dont_inherit=True)  # since some of what can be read can't be run, such as a break where there's no loop
    tree, found = ast.parse(text), {}
    mark = lambda *nodes: hashlib.sha256("".join(map(ast.dump, nodes)).encode()).hexdigest()[:16]

    def yields(node):
        """Whether whoever calls it gets one thing after the other, so that it does nothing yet."""
        return isinstance(node, (ast.Yield, ast.YieldFrom)) or not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and any(map(yields, ast.iter_child_nodes(node)))

    def take(body, inside=""):
        for one in body:
            if isinstance(one, ast.ClassDef):
                take(one.body, f"{inside}{one.name}.")
            elif isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = inside + one.name
                while name in found:  # as a property and what sets it
                    name += "'"
                found[name] = mark(*one.body), min([one.lineno, *(by.lineno for by in one.decorator_list)]), one.end_lineno
                one.body = [ast.Constant(any(map(yields, one.body)))]  # what's left is how it's called and what stands over it

    take(tree.body)
    return mark(tree), found


class Files:
    """What everything in our folder is like now. Each is looked at once, so a change made while this runs counts the next time."""

    def __init__(self):
        self.marks, self.text, self.made = {}, {}, {}
        try:
            found = subprocess.run(["git", "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z"], cwd=HOME, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        except OSError:  # there's no git here
            found = ""
        self.litter = {name.rstrip("/") for name in found.split("\0")}  # what a system or an editor leaves lying about, and git leaves out

    def mark(self, name):
        """What tells a file or what's in a folder from another version of it, or nothing where there's none."""
        if name not in self.marks:
            path = HOME / name
            if path.is_dir():
                data = "\n".join(sorted(one.name for one in path.iterdir() if one.name != "__pycache__" and one.relative_to(HOME).as_posix() not in self.litter)).encode()
            else:
                data = path.read_bytes() if path.is_file() else None
            self.marks[name] = "" if data is None else hashlib.sha256(data).hexdigest()[:24]
            if name.endswith(".py"):
                self.text[name] = data
        return self.marks[name]

    def pieces(self, name):
        """What it's made of, as it was when its mark was taken. If it can't be run, any change to it counts for all that take it in."""
        if name not in self.made:
            try:
                self.made[name] = pieces(self.text[name]) if self.mark(name) else ("", {})
            except (SyntaxError, ValueError):
                self.made[name] = self.marks[name], {}
        return self.made[name]


def keep(file, what):
    """Writes something down in one go, since others may do the same just now."""
    file.parent.mkdir(parents=True, exist_ok=True)
    rough = file.with_suffix(f".{os.getpid()}-{time.monotonic_ns()}")
    rough.write_text(json.dumps(what), encoding="utf-8")
    rough.replace(file)


def why(record, files):
    """Why a test could come out otherwise than when that was written down, or nothing if it can't."""
    for name, mark in record["read"].items():
        if files.mark(name) != mark:
            return f"looks into {short(name)}"
    for name, (mark, rest, ran) in record["files"].items():
        if files.mark(name) == mark:
            continue
        now, does = files.pieces(name)
        if now != rest:
            return f"takes in {short(name)}"
        for function, mark in ran.items():
            if does[function][0] != mark:
                return f"goes through {short(name)}: {function}"
    for file in called(record["wants"], record["homes"]):
        if file not in record["files"] and files.mark(file) != record.get("beside", {}).get(file, ""):
            return f"could now take in {short(file)}"
    return ""


def called(wants, homes):
    """The files of ours that are called what was asked for, if they're there."""
    return [home + name.replace(".", "/") + end for home in homes for name in wants for end in (".py", "/__init__.py")]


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
    Path(os.environ["REACH"], "went.json").write_text(json.dumps([result.went, time.monotonic() - began]), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


def run(names, files):
    """The same from outside. Gives back [(test, how it went, seconds)] and what was said, and keeps what each went through that passed. If anything at all went wrong, nothing is kept of any of them."""
    with tempfile.TemporaryDirectory(prefix="reach-") as folder:
        Path(folder, "now").write_text("class", encoding="utf-8")
        env = dict(os.environ, REACH=folder, REACH_HOME=str(HOME), BLENDER_SYSTEM_SCRIPTS=str(HERE / "reach" / "blender"), PYTHONDONTWRITEBYTECODE="1")
        env["PYTHONPATH"] = os.pathsep.join([str(HERE / "reach"), *filter(None, [os.environ.get("PYTHONPATH")])])
        done = subprocess.run([sys.executable, "-X", "faulthandler", __file__, "--one", *names], cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        told = Path(folder, "went.json")
        went, whole = json.loads(told.read_text(encoding="utf-8")) if told.exists() else ([], 0)
        went = [tuple(one) for one in went]
        if done.returncode or not told.exists():
            if not any(how == "failed" for _, how, _ in went):  # something round the tests, such as what a class clears up at its end
                went.append((names[0].rpartition(".")[0], "failed", 0.0))
            return went, done.stdout + f"it ended with {done.returncode} before it was done\n" * (not told.exists())
        shared, now = whole - sum(seconds for *_, seconds in went), Files()
        for k, (test, how, seconds) in enumerate(went):
            if how != "passed":
                continue
            record, unseen = gathered([*Path(folder).glob("class.*"), *Path(folder).glob(f"{k}.*")], files)
            if unseen:
                went[k] = test, "passed unseen", seconds
            elif any(now.mark(name) != files.mark(name) for name in (*record["files"], *record["read"])):
                went[k] = test, "passed meanwhile", seconds
            else:
                keep_record(test, dict(record, seconds=seconds, shared=shared, **{"with": about(record["blender"])}))
    return went, done.stdout


def gathered(notes, files):
    """What all those notes say, in the way it's kept, and whether one of the programs didn't say what it went through."""
    said = [line.split("\t") for note in notes for line in note.read_text(encoding="utf-8").splitlines()]
    all_ = lambda *whats: [more for what, *more in said if what in whats]
    ran = {}
    for name, line in all_("ran"):
        ran.setdefault(name, set()).add(int(line))
    loaded = {name for name, *_ in all_("loaded")} | {name for name, by in all_("read") if by in SAYS} | ran.keys()
    read = {name: files.mark(name) for name, by in all_("read") if by not in SAYS | ALONG}
    there = {number for _, number, _ in all_("began")}
    here = Counter(kind for kind, _, by in all_("began") if by in there)
    unseen = not there or bool(all_("blind")) or any(here[kind] < many for kind, many in Counter(kind for kind, in all_("starts")).items())  # each kind by itself, or a Python would do for a Blender
    made = {}
    for name in sorted(loaded - RUNS):
        rest, does = files.pieces(name)
        made[name] = files.mark(name), rest, {function: mark for function, (mark, first, last) in does.items() if any(first <= line <= last for line in ran.get(name, ()))}
    wants, homes = (sorted({name for name, in all_(what)}) for what in ("want", "home"))
    beside = {file: files.mark(file) for file in called(wants, homes) if file not in made and files.mark(file)}  # which were there and weren't taken, since another of that name comes first
    return dict(files=made, read=read, wants=wants, homes=homes, beside=beside, blender=any(kind == "blender" for kind, *_ in all_("began", "starts"))), unseen


@functools.lru_cache(maxsize=None)
def about(blender):
    """What it ran with, which it has to pass with again when that's another."""
    known = dict(python=sys.version, system=sys.platform, **{name: os.environ.get(name, "") for name in ASKS})
    if blender:
        sys.path.insert(0, str(HOME / SCRIPTS))
        import look

        file = look.find_blender()
        known["blender"] = f"{file} {os.stat(file).st_size} {os.stat(file).st_mtime_ns}"
    return known


def keep_record(test, record):
    file = KEPT / "tests" / f"{test}.json"
    old, new = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else [], json.loads(json.dumps(record))
    keep(file, [new, *(one for one in old if any(one[what] != new[what] for what in ("files", "read", "with")))][:TIMES])


def every(names=()):
    """Every test there is, or those of these files, by its name."""
    def each(suite):
        for one in suite:
            yield from each(one) if isinstance(one, unittest.TestSuite) else [one]

    sys.path.insert(0, str(HERE))
    load = unittest.defaultTestLoader
    suite = load.loadTestsFromNames([f"test_tools_{name}" if (HERE / f"test_tools_{name.partition('.')[0]}.py").is_file() else name for name in names]) if names else load.discover(str(HERE))
    return list(dict.fromkeys(test.id() for test in each(suite)))  # a class that goes by two names in its file is found twice


def main(argv):
    p = argparse.ArgumentParser(prog="changed.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", metavar="NAME", help="only the tests in these files, as show for test_tools_show.py, or in test_tools_show.Show")
    p.add_argument("--say", action="store_true", help="only say what would be run, and why")
    p.add_argument("--all", action="store_true", help="run every one, whatever it goes through")
    p.add_argument("--minutes", type=float, default=1e9, metavar="M", help="begin nothing more after so many minutes")
    p.add_argument("--blenders", type=int, default=2, metavar="N", help="how many tests that need Blender run at a time (default 2, each of which takes a few GB of memory)")
    args = p.parse_args(argv)
    began, files, tests = time.monotonic(), Files(), every(args.files)
    for path in HOME.rglob("*"):  # all of it now, since somebody may go on working while the tests run
        if "__pycache__" not in path.parts:
            files.mark(path.relative_to(HOME).as_posix())
    kept, todo = {test: records(test) for test in tests}, {}
    for test, known in kept.items():
        now = [why(one, files) for one in known if one["with"] == about(one["blender"])]
        if args.all or not now or all(now):
            todo[test] = "all of them are asked for" if args.all else now[0] if now else "never passed with this Python, this Blender and this browser" if known else "is new here"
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
    went, late = [], []

    def do(some):
        if time.monotonic() - began > args.minutes * 60:
            late.extend(some)
            return
        out, said = run(sorted(some, key=takes), files)
        went.extend(out)
        bad = any(how == "failed" for _, how, _ in out)
        print(f"{'FAILED' if bad else 'passed'}  {some[0].rpartition('.')[0].removeprefix('test_tools_')}: {len(some)} in {clock(sum(seconds for *_, seconds in out))}" + (f"\n{said}" if bad else ""), flush=True)

    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as plain, ThreadPoolExecutor(args.blenders) as heavy:
        for job in [(heavy if blender else plain).submit(do, some) for (_, blender), some in order]:
            job.result()
    bad = sorted(test for test, how, _ in went if how == "failed")
    many = lambda what: sum(how == what for _, how, _ in went)
    print(f"\n{sum(how != 'failed' for _, how, _ in went)} passed and {len(bad)} failed in {clock(time.monotonic() - began)}")
    for text, some in (("left out, since all they go through is as it was when they passed", len(tests) - len(todo)), ("left out, since the time was up", len(late)),
                       ("that skipped themselves run again the next time", many("skipped")), ("that passed left something at work and run again the next time", many("left something at work")),
                       ("that passed run again the next time, since a program that they started can't say what it goes through, as Blender 4.5", many("passed unseen")),
                       ("that passed run again the next time, since a file that they go through was changed meanwhile", many("passed meanwhile"))):
        if some:
            print(f"{some} {text}")
    if not (args.files or late):
        untested(files, tests)
    print("\n".join(f"FAILED {test}" for test in bad))
    return 1 if bad else 0


def records(test):
    """What was kept of the last few times that it passed."""
    file = KEPT / "tests" / f"{test}.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []


def untested(files, tests):
    """Names the functions that are new or do something else since the last time that all was run, and that no test goes through. Then all of them are known."""
    now = {f"{name}: {function}": mark for name in list(files.text) if name.startswith(SCRIPTS) for function, (mark, *_) in files.pieces(name)[1].items()}
    place = KEPT / "known.json"
    known = json.loads(place.read_text(encoding="utf-8")) if place.is_file() else now
    seen = {f"{name}: {function}" for test in tests for one in records(test)[:1] for name, (*_, ran) in one["files"].items() for function in ran}
    if new := sorted(short(one) for one, mark in now.items() if known.get(one) != mark and one not in seen):
        print(f"no test goes through these {len(new)}, which are new or different: " + ", ".join(new[:20]) + ", ..." * (len(new) > 20))
    keep(place, now)


def clock(seconds):
    return f"{seconds:.1f} s" if seconds < 60 else f"{seconds / 60:.0f} min"


if __name__ == "__main__":
    if sys.argv[1:2] == ["--one"]:
        sys.path.insert(0, str(HERE))
        sys.exit(one(sys.argv[2:]))
    sys.exit(main(sys.argv[1:]))
