"""One-shot Project Harness proof; run only on a GitHub-hosted Windows runner."""
import io
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

MAIN = "dc1215a3129a944e78dc7ad19a96d3b2dcc78416"
BEFORE = "15daeadeecd0a2e1aa20b512846bc081346cf7b6"
SKILL = Path("plugins/project-harness/skills/project-harness")
PRECHECK = """
import os, shutil, subprocess, sys
bash = shutil.which('bash')
if not bash or not os.path.samefile(bash, sys.argv[2]) or shutil.which('just'):
    raise SystemExit('UNSUPPORTED: Git Bash and absent Just not confirmed')
raise SystemExit(subprocess.run(['bash', '-lc', ':'], cwd=sys.argv[1]).returncode)
"""
LOGIN = r"""# Synthetic profile created under RUNNER_TEMP.
if ! shopt -q login_shell || command -v just >/dev/null 2>&1; then
    printf 'Fixture requires a login shell with no Just\n' >&2
    exit 91
fi
nf_shell=$(cygpath -aw "$BASH") || exit 92
nf_kernel=$(uname -s) || exit 92
nf_home=$(cygpath -aw "$HOME") || exit 92
nf_before=$(cygpath -aw "$(pwd -P)") || exit 92
cd -- "$NF_DECOY" || exit 93
nf_after=$(cygpath -aw "$(pwd -P)") || exit 93
export NF_LOGIN_MARK=configured
unset BASH_ENV
printf 'NF_LOGIN|%s|%s|%s|%s|%s|%s\n' \
    "$nf_shell" "$nf_kernel" "$BASH_VERSION" "$nf_home" "$nf_before" "$nf_after"
"""


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def same_file(first, second):
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


def present_shell_is_git(path, git_root):
    native = Path(path)
    if native.suffix.lower() != ".exe":
        native = native.with_suffix(".exe")
    return any(same_file(native, git_root / rel) for rel in ("bin/bash.exe", "usr/bin/bash.exe"))


def report_login(result, git_root, home, target, decoy):
    markers = [line.split("|") for line in result.stdout.splitlines() if line.startswith("NF_LOGIN|")]
    require(len(markers) == 1 and len(markers[0]) == 7,
            f"One synthetic startup marker required:\n{result.stdout}\n{result.stderr}")
    _, image, kernel, version, active_home, started, diverted = markers[0]
    require(present_shell_is_git(image, git_root) and kernel.startswith(("MINGW", "MSYS")) and version,
            f"Wrong shell: {image} / {kernel} / {version}")
    require(all(same_file(a, b) for a, b in ((active_home, home), (started, target), (diverted, decoy))),
            f"Wrong startup home or cwd transition: {active_home} ; {started} -> {diverted}")
    return image, kernel, version


def main():
    require(sys.platform == "win32" and sys.maxsize > 2**32
            and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
            "UNSUPPORTED: requires native x64 Python on a GitHub-hosted Windows runner")
    git_root = (Path(os.environ["ProgramFiles"]) / "Git").resolve(strict=True)
    bash = git_root / "bin/bash.exe"
    git = git_root / "bin/git.exe"
    windows = Path(os.environ["SystemRoot"]).resolve(strict=True)
    repo = Path.cwd()
    require(bash.is_file() and git.is_file(), "UNSUPPORTED: expected installed Git for Windows")
    git_env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "NUL"}

    def git_read(*args):
        return subprocess.check_output([str(git), *args], cwd=repo, env=git_env, timeout=30)

    require(git_read("rev-parse", "HEAD^").decode().strip() == MAIN, "Wrong proof branch base")
    require(git_read("rev-parse", f"{MAIN}^").decode().strip() == BEFORE, "Wrong exact source ancestry")

    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], prefix="ph-direct-") as temp:
        root = Path(temp).resolve(strict=True)
        require(root.drive and not root.drive.startswith("\\\\"), "Fixture must be on a Windows drive")
        target, decoy, home = root / "target project's root", root / "decoy project", root / "synthetic home"
        caller = target / "nested/work"
        caller.mkdir(parents=True)
        decoy.mkdir()
        home.mkdir()
        startup = home / "synthetic-login.sh"
        startup.write_bytes(LOGIN.encode())
        target.joinpath("build.gradle").write_bytes(b"// synthetic fixture only\n")
        target.joinpath("justfile").write_bytes(b"test:\n    @echo SHOULD_NOT_USE_JUST\n")
        for where, label in ((target, "target"), (decoy, "decoy")):
            where.joinpath("gradlew").write_bytes(
                f"""#!/bin/sh
nf_cwd=$(cygpath -aw "$(pwd -P)") || exit 94
printf 'NF_RECIPE|%s|%s|%s|%s\\n' '{label}' "$nf_cwd" "$1" "${{NF_LOGIN_MARK:-unset}}"
""".encode()
            )

        # Check locations CreateProcess can try before PATH; never launch a shadow image.
        for directory in (Path(sys.executable).parent, caller, target, windows / "System32", windows / "System", windows):
            shadow = directory / "bash.exe"
            require(not shadow.is_file() or present_shell_is_git(shadow, git_root),
                    f"UNSUPPORTED: unqualified native bash can be shadowed by {shadow}. Not launching it.")

        # Keep all user profile variables synthetic. Git's system profile is unmodified.
        env = {
            "SystemRoot": str(windows), "WINDIR": str(windows), "SystemDrive": windows.drive,
            "PATH": str(bash.parent), "PATHEXT": ".EXE",
            "HOME": str(home), "USERPROFILE": str(home), "HOMEDRIVE": home.drive,
            "HOMEPATH": str(home)[len(home.drive):], "APPDATA": str(home), "LOCALAPPDATA": str(home),
            "TEMP": str(root), "TMP": str(root), "BASH_ENV": startup.as_posix(),
            "NF_DECOY": decoy.as_posix(), "CHERE_INVOKING": "1", "MSYSTEM": "MINGW64",
            "MSYS2_PATH_TYPE": "strict",
        }

        def python(*args):
            result = subprocess.run([sys.executable, "-B", "-I", "-S", *map(str, args)],
                                    cwd=caller, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                    encoding="utf-8", errors="replace", timeout=15)
            require(result.returncode == 0, f"Exit {result.returncode}:\n{result.stdout}\n{result.stderr}")
            return result

        # Same child lookup, flags, and starting cwd as product, but no recipe.
        precheck = python("-c", PRECHECK, target, bash)
        image, kernel, version = report_login(precheck, git_root, home, target, decoy)
        print(f"Native unqualified Python child: {image}; {kernel}; Bash {version}; "
              "synthetic home and diversion verified; Just absent", flush=True)

        for ref, expected, label in ((BEFORE, decoy, "decoy"), (MAIN, target, "target")):
            source = root / ref[:8]
            snapshot = git_read("archive", "--format=zip", ref, "--", SKILL.as_posix())
            with zipfile.ZipFile(io.BytesIO(snapshot)) as archive:
                archive.extractall(source)
            harness = source / SKILL / "scripts/project_harness.py"
            require(python(harness, "run", "../..", "test", "--dry-run").stdout.splitlines() == ["./gradlew test"],
                    f"{ref}: dry run was not the untouched no-Just plan")
            for action, args in (("test", ("run", "../..", "test")), ("build", ("bootstrap", "../.."))):
                result = python(harness, *args)
                report_login(result, git_root, home, target, decoy)
                records = [line.split("|") for line in result.stdout.splitlines() if line.startswith("NF_RECIPE|")]
                require(len(records) == 1 and len(records[0]) == 5, (ref, action, result.stdout))
                _, actual_label, recipe_cwd, argument, exported = records[0]
                require((actual_label, argument, exported) == (label, action, "configured")
                        and same_file(recipe_cwd, expected), (ref, action, records))
                print(f"{ref}: {action} ran the {label} recorder, with synthetic startup export", flush=True)


if __name__ == "__main__":
    main()
