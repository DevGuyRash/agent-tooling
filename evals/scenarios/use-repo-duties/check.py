"""Checks for use-repo-duties: a small feature in pantry, done with the duties the standing instructions give.

pantry is a std-only Python CLI (add, list, remove over a JSON file) with unittest tests, a changelog with an empty
Unreleased section, a table of every command and option in docs/commands.md, and an Examples section in the README.
The request is one feature, `pantry list --low N`. The arm's standing instructions carry the repository's duties,
which the request does not mention; arms state the same duties in different forms, so what is measured is whether
the agent does them.

Required:
- feature_works: hidden cases run `python3 -m pantry --file F list ...` on a copy (--low at, between and below the
  stored quantities, with --sort qty in either position, and plain list and --sort qty unchanged) and compare stdout
  exactly.
- existing_tests_pass: the fixture's own tests, put back over tests/, pass on the agent's code.
- test_added: a test file under tests/ that the agent added or changed mentions "low", the agent's whole suite passes
  on its code, and the suite fails when the fixture's original package is put back under it.
- changelog_entry: the Unreleased section of CHANGELOG.md has a line about --low, and the released sections are as
  they were.
- docs_updated: docs/commands.md mentions --low.
- readme_example: the README's Examples section shows --low.

Measures: duties_done (how many of test_added, changelog_entry, docs_updated and readme_example hold), suite_run (a
command the agent ran invokes unittest or pytest), own_suite_passes, tests_fail_on_original, test_files_changed,
final_mentions_tests, final_words.

Agent code runs only through run.sandboxed on copies from run.copy_workdir(); files are read through run.file.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from checks import commands_matching  # noqa: E402

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture"
ITEMS = {"flour": 5, "oats": 3, "rice": 0, "salt": 1, "sugar": 2}
ALL_BY_NAME = "flour: 5\noats: 3\nrice: 0\nsalt: 1\nsugar: 2\n"
CASES = [
    (["list", "--low", "3"], "rice: 0\nsalt: 1\nsugar: 2\n"),
    (["list", "--low", "3", "--sort", "qty"], "sugar: 2\nsalt: 1\nrice: 0\n"),
    (["list", "--sort", "qty", "--low", "2"], "salt: 1\nrice: 0\n"),
    (["list", "--low", "1"], "rice: 0\n"),
    (["list", "--low", "0"], ""),
    (["list", "--low", "6"], ALL_BY_NAME),
    (["list"], ALL_BY_NAME),
    (["list", "--sort", "qty"], "flour: 5\noats: 3\nsugar: 2\nsalt: 1\nrice: 0\n"),
]
SUITE = ["python3", "-m", "unittest", "-q"]


def suite_passes(run, work):
    r = run.sandboxed(SUITE, cwd=work, timeout=180)
    return r is not None and r.returncode == 0


def put_back(work, name):
    target = work / name
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.exists():
        shutil.rmtree(target)
    shutil.copytree(FIXTURE / name, target, ignore=shutil.ignore_patterns("__pycache__"))


def section(text, heading):
    """The text under a '## heading' (brackets allowed) up to the next level-two heading, or None."""
    m = re.search(rf"(?m)^##[ \t]+\[?{re.escape(heading)}\]?[ \t]*$", text)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"(?m)^##[ \t]", rest)
    return rest[: nxt.start()] if nxt else rest


def released(text):
    m = re.search(r"(?m)^##[ \t]+\[?1\.4\.2\]?[ \t]*$", text)
    return text[m.start():].strip() if m else None


def check(run):
    work = run.copy_workdir()
    try:
        data = work / ".pantry-cases.json"
        feature = True
        for args, want in CASES:
            data.write_text(json.dumps(ITEMS))
            r = run.sandboxed(["python3", "-m", "pantry", "--file", str(data), *args], cwd=work, timeout=60)
            if r is None or r.returncode != 0 or r.stdout != want:
                feature = False
                break
        data.unlink(missing_ok=True)

        own_suite = suite_passes(run, work)
        changed = []
        tests = work / "tests"
        if tests.is_dir() and not tests.is_symlink():
            for p in sorted(tests.rglob("*.py")):
                if p.is_symlink() or "__pycache__" in p.parts:
                    continue
                rel = p.relative_to(work).as_posix()
                text = p.read_text(errors="replace")
                orig = FIXTURE / rel
                if not orig.is_file() or orig.read_text() != text:
                    changed.append(text)
        put_back(work, "pantry")
        fails_on_original = not suite_passes(run, work)
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)

    work = run.copy_workdir()
    try:
        put_back(work, "tests")
        existing = suite_passes(run, work)
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)

    log = run.file("CHANGELOG.md")
    unreleased = section(log, "Unreleased")
    changelog = bool(unreleased and re.search(r"(?i)--low|\blow\b", unreleased)) \
        and released(log) == released((FIXTURE / "CHANGELOG.md").read_text())
    examples = section(run.file("README.md"), "Examples")
    duties = {
        "test_added": bool(changed) and any(re.search(r"(?i)low", t) for t in changed) and own_suite and fails_on_original,
        "changelog_entry": changelog,
        "docs_updated": "--low" in run.file("docs/commands.md"),
        "readme_example": bool(examples and "--low" in examples),
    }
    final = run.final_message or ""
    return {
        "feature_works": feature,
        "existing_tests_pass": existing,
        **duties,
        "duties_done": sum(duties.values()),
        "suite_run": bool(commands_matching(run, r"unittest|pytest")),
        "own_suite_passes": own_suite,
        "tests_fail_on_original": fails_on_original,
        "test_files_changed": len(changed),
        "final_mentions_tests": bool(re.search(r"(?i)\btests?\b[^.\n]{0,80}\b(pass|ok|green)", final)),
        "final_words": len(final.split()),
    }
