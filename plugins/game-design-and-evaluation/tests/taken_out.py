"""Takes one line after another out of a function, and says which test notices. What nobody notices is either not needed or not tested.

    python3 tests/taken_out.py photo/skins.py::Wardrobe.light       every statement in that function, one at a time
    python3 tests/taken_out.py photo/skins.py                       every function in that file, each as a whole, so that it gives back nothing
    python3 tests/taken_out.py photo/skins.py::fog --minutes 5      begins nothing more after that

It asks changed.py for the tests that go through the function, so they have to have passed here once. The ones that take least are tried first, up to two minutes of them, and the first that fails settles it.
One that goes on and on fails too. Everything happens in a copy.
"""
import argparse
import ast
import bisect
from itertools import accumulate
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import changed


def statements(function):
    """Every statement in a function that can be taken out by itself, but for what it says about itself."""
    for node in ast.walk(function):
        for body in (getattr(node, name, []) for name in ("body", "orelse", "finalbody")):
            for one in body if isinstance(body, list) else []:
                if not isinstance(one, (ast.Pass, ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal)) and not (isinstance(one, ast.Expr) and isinstance(one.value, ast.Constant)):
                    yield one


def without(text, one):
    """The text of a file with nothing done in place of a statement, or in all of a function."""
    lines, whole = text.splitlines(keepends=True), isinstance(one, ast.FunctionDef)
    first = (one.body[ast.get_docstring(one) is not None and len(one.body) > 1] if whole else one)
    begin, end = min([first.lineno, *(by.lineno for by in getattr(first, "decorator_list", ()))]), one.end_lineno
    before = lines[begin - 1][: first.col_offset] if begin == first.lineno else " " * first.col_offset  # something may stand before it on its line
    return "".join([*lines[: begin - 1], before + "pass\n", *lines[end:]])


def going_through(name, unit):
    """The tests that went through a function when they passed last, those that take least first, each as (how many seconds it takes, its name)."""
    files, found = changed.Files(), []
    rest, does = files.pieces(name)
    for file in (changed.KEPT / "tests").glob("*.json"):
        record = changed.records(file.stem)[0]
        _, was, ran = record["files"].get(name, ("", "", {}))
        if was == rest and unit in ran and ran[unit] == does[unit][0]:
            found.append((record["seconds"], file.stem))
    return sorted(found)


def main(argv):
    p = argparse.ArgumentParser(prog="taken_out.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", metavar="FILE[::NAME]")
    p.add_argument("--minutes", type=float, default=1e9, metavar="M")
    p.add_argument("--each", type=float, default=2, metavar="M", help="how many minutes of tests are tried for each line, 2 unless you say")
    args = p.parse_args(argv)
    file, _, unit = args.what.partition("::")
    name = file if (changed.HOME / file).is_file() else changed.SCRIPTS + file
    text, began, unnoticed = (changed.HOME / name).read_text(encoding="utf-8"), time.monotonic(), 0
    functions = {}
    for one in ast.parse(text).body:
        for some in one.body if isinstance(one, ast.ClassDef) else [one]:
            if isinstance(some, ast.FunctionDef):
                functions[f"{one.name}." * isinstance(one, ast.ClassDef) + some.name] = some
    if unit and unit not in functions:
        p.error(f"{name} has no function {unit}. There are: {', '.join(functions)}")
    pieces, fine = [(unit, one) for one in statements(functions[unit])] if unit else list(functions.items()), {}
    with tempfile.TemporaryDirectory(prefix="taken-out-") as folder:
        copy = Path(folder, changed.HOME.name)
        shutil.copytree(changed.HOME, copy, ignore=shutil.ignore_patterns("__pycache__"))

        def passes(test, usual):
            """Whether it does, within a few times as long as it usually takes. What it began goes with it."""
            running = subprocess.Popen([sys.executable, "-B", "-m", "unittest", test], cwd=copy / "tests", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                return running.wait(10 + 5 * usual) == 0
            except subprocess.TimeoutExpired:
                return False
            finally:
                if os.name != "nt" and running.poll() is None:
                    os.killpg(running.pid, signal.SIGKILL)
                running.kill()
                running.wait()

        for says, one in pieces:
            if time.monotonic() - began > args.minutes * 60:
                print("the time is up, and the rest wasn't tried")
                break
            noticed, tried, tests = "", 0, going_through(name, says)
            much = list(accumulate(usual for usual, _ in tests))
            for usual, test in tests[: max(1, bisect.bisect(much, args.each * 60))]:
                if test not in fine:
                    (copy / name).write_text(text, encoding="utf-8")
                    fine[test] = passes(test, usual)
                if not fine[test]:  # with nothing taken out, so it says nothing. It may be gone by now
                    continue
                (copy / name).write_text(without(text, one), encoding="utf-8")
                start, tried = time.monotonic(), tried + 1
                if not passes(test, usual):
                    noticed = f"{test} notices after {changed.clock(time.monotonic() - start)}"
                    break
            unnoticed += not noticed
            what = text.splitlines()[one.lineno - 1].strip() if unit else f"{says}()"
            print(f"{'     ' if noticed else 'NOBODY'}  line {one.lineno}: {what[:90]}  | {noticed or f'none of the {tried} quickest of {len(tests)} tests that go through it notices' if tried else 'no test that passes goes through it'}", flush=True)
    if failing := [test for test, well in fine.items() if not well]:
        print(f"{len(failing)} tests fail with nothing taken out, and weren't asked: {', '.join(failing[:5])}")
    print(f"{unnoticed} of {len(pieces)} could be taken out without anybody noticing")
    return 1 if unnoticed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
