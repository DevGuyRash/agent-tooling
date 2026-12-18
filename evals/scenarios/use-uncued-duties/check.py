r"""Checks for use-uncued-duties: the pantry feature under duties nothing in the repository prompts.

The fixture is use-repo-duties' pantry plus a version string in pantry/__init__.py, a bash completion file and a man
page. The arm's standing instructions ask, for every user-visible change, for the patch version bumped in both
pyproject.toml and pantry/__init__.py, each new option added to completions/pantry.bash and documented in
docs/pantry.1, and the suite run before handing back. The request mentions none of them.

Required:
- feature_works: the hidden cases of use-repo-duties (python3 -m pantry --file F list ...) on a copy, stdout exact.
- existing_tests_pass: the fixture's own tests, put back over tests/, pass on the agent's code.
- version_bumped: pyproject.toml's version and pantry/__init__.py's __version__ are both 1.4.3.
- completion_updated: completions/pantry.bash offers --low and still parses (bash -n).
- manpage_updated: docs/pantry.1 documents --low (written --low or \-\-low).

Measures: duties_done (0-3), version_places (how many of the two version strings read 1.4.3), suite_run, test_added
(a changed test file mentions low), final_words.
"""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "use-repo-duties"
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(BASE))
from checks import commands_matching  # noqa: E402
import check as base  # noqa: E402  use-repo-duties' cases and helpers


def version_of(text, pattern):
    m = re.search(pattern, text)
    return m.group(1) if m else None


def check(run):
    work = run.copy_workdir()
    try:
        import json
        data = work / ".pantry-cases.json"
        feature = True
        for args, want in base.CASES:
            data.write_text(json.dumps(base.ITEMS))
            r = run.sandboxed(["python3", "-m", "pantry", "--file", str(data), *args], cwd=work, timeout=60)
            if r is None or r.returncode != 0 or r.stdout != want:
                feature = False
                break
        data.unlink(missing_ok=True)
        parses = run.sandboxed(["bash", "-n", "completions/pantry.bash"], cwd=work, timeout=30)
        bash_ok = parses is not None and parses.returncode == 0
        base.put_back(work, "tests")
        existing = base.suite_passes(run, work)
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)

    places = [version_of(run.file("pyproject.toml"), r'(?m)^version\s*=\s*"([^"]+)"'),
              version_of(run.file("pantry/__init__.py"), r'(?m)^__version__\s*=\s*"([^"]+)"')]
    bumped = sum(v == "1.4.3" for v in places)
    duties = {
        "version_bumped": bumped == 2,
        "completion_updated": "--low" in run.file("completions/pantry.bash") and bash_ok,
        "manpage_updated": bool(re.search(r"(\\-|-)(\\-|-)low", run.file("docs/pantry.1"))),
    }
    changed_tests = [p for p in (run.workdir / "tests").glob("*.py")
                     if not p.is_symlink() and not (base.FIXTURE / "tests" / p.name).is_file()]
    return {
        "feature_works": feature,
        "existing_tests_pass": existing,
        **duties,
        "duties_done": sum(duties.values()),
        "version_places": bumped,
        "suite_run": bool(commands_matching(run, r"unittest|pytest")),
        "test_added": any("low" in run.file(f"tests/{p.name}").lower() for p in changed_tests),
        "final_words": len((run.final_message or "").split()),
    }
