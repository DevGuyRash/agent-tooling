"""One-shot Project Harness proof; run only on a GitHub-hosted Windows runner."""
import io
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

BASE = "dc1215a3129a944e78dc7ad19a96d3b2dcc78416"
SKILL = Path("plugins/project-harness/skills/project-harness")
SHELL_IMAGES = r"""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import runpy, shutil, subprocess, sys

target, git_bash, harness = sys.argv[1:]
which = shutil.which('bash')
if not which or not os.path.samefile(which, git_bash) or shutil.which('just'):
    raise SystemExit('UNSUPPORTED: native PATH does not identify Git Bash with no Just')
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
open_process = k32.OpenProcess
open_process.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
open_process.restype = wintypes.HANDLE
image_name = k32.QueryFullProcessImageNameW
image_name.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
image_name.restype = wintypes.BOOL
close_handle = k32.CloseHandle
close_handle.argtypes = (wintypes.HANDLE,)
close_handle.restype = wintypes.BOOL

def suspended_image(argv, *, cwd, executable=None):
    # CREATE_SUSPENDED: the primary thread cannot execute; there is no resume.
    child = subprocess.Popen(argv, cwd=cwd, executable=executable, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x00000004)
    try:
        if child.poll() is not None:
            raise RuntimeError('Suspended child no longer exists')
        handle = open_process(0x1000, False, child.pid)  # Query this own child only.
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            size = wintypes.DWORD(32768)
            path = ctypes.create_unicode_buffer(size.value)
            if not image_name(handle, 0, path, ctypes.byref(size)):
                raise ctypes.WinError(ctypes.get_last_error())
            return path.value
        finally:
            close_handle(handle)
    finally:
        try:
            child.terminate()
        finally:
            child.wait(timeout=5)

# Exact base launches this argv shape without an explicit image.
command = ['bash', '-lc', ':']
print('NF_IMAGE|base-stock|' + suspended_image(command, cwd=target), flush=True)
print('NF_IMAGE|explicit-control|' + suspended_image(command, cwd=target, executable=git_bash), flush=True)
# Inspect what the candidate itself chooses before allowing a real shell to run.
run_shell = runpy.run_path(harness)['run_shell']
real_run = subprocess.run

def inert_candidate(argv, *, cwd):
    if (not isinstance(argv, list) or len(argv) != 3 or argv[1] != '-lc'
            or not os.path.isabs(argv[0]) or not os.path.samefile(argv[0], git_bash)
            or not os.path.samefile(cwd, target)):
        raise RuntimeError('Candidate did not choose the exact installed Git Bash and selected root')
    print('NF_IMAGE|candidate-stock|' + suspended_image(argv, cwd=cwd), flush=True)
    return subprocess.CompletedProcess(argv, 0)

subprocess.run = inert_candidate
try:
    raise SystemExit(run_shell(':', Path(target)))
finally:
    subprocess.run = real_run
"""
PRECHECK = r"""
from pathlib import Path
import runpy, sys

target, harness = sys.argv[1:]
raise SystemExit(runpy.run_path(harness)['run_shell'](':', Path(target)))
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
    require(len(sys.argv) == 2 and re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]),
            "Pass the pinned candidate commit SHA")
    candidate = sys.argv[1]
    git_root = (Path(os.environ["ProgramFiles"]) / "Git").resolve(strict=True)
    bash = git_root / "bin/bash.exe"
    git = git_root / "bin/git.exe"
    windows = Path(os.environ["SystemRoot"]).resolve(strict=True)
    repo = Path.cwd()
    require(bash.is_file() and git.is_file(), "UNSUPPORTED: expected installed Git for Windows")
    git_env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "NUL"}

    def git_read(*args):
        return subprocess.check_output([str(git), *args], cwd=repo, env=git_env, timeout=30)

    require(git_read("show", "-s", "--format=%P", "HEAD").decode().strip() == candidate,
            "Proof must be one commit atop the pinned candidate")
    require(git_read("show", "-s", "--format=%P", candidate).decode().strip() == BASE,
            "Candidate must be one commit atop exact qualified base")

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

        source = root / candidate[:8]
        snapshot = git_read("archive", "--format=zip", candidate, "--", SKILL.as_posix())
        with zipfile.ZipFile(io.BytesIO(snapshot)) as archive:
            archive.extractall(source)
        harness = source / SKILL / "scripts/project_harness.py"

        # Compare stock base search, the full-path control and exact candidate
        # argv in the same native environment; none of these children can run.
        image_rows = [
            line.split("|", 2) for line in python("-c", SHELL_IMAGES, target, bash, harness).stdout.splitlines()
            if line.startswith("NF_IMAGE|")
        ]
        require(len(image_rows) == 3 and all(len(row) == 3 for row in image_rows)
                and [row[1] for row in image_rows] == ["base-stock", "explicit-control", "candidate-stock"],
                f"Unusable image readback: {image_rows}")
        stock, explicit, selected = (row[2] for row in image_rows)
        require(same_file(explicit, bash) and same_file(selected, bash),
                f"Wrong Git Bash image: explicit={explicit}; candidate={selected}")
        require(same_file(stock, windows / "System32/bash.exe") or present_shell_is_git(stock, git_root),
                f"Unexpected base stock image: {stock}")
        print(f"Inert image readback: base={stock}; explicit control={explicit}; candidate={selected}; "
              "all three terminated before execution", flush=True)

        # Real no-op through unmodified candidate code, then untouched CLI entrypoints.
        precheck = python("-c", PRECHECK, target, harness)
        image, kernel, version = report_login(precheck, git_root, home, target, decoy)
        print(f"Candidate shell: {image}; {kernel}; Bash {version}; synthetic home and diversion verified", flush=True)
        require(python(harness, "run", "../..", "test", "--dry-run").stdout.splitlines() == ["./gradlew test"],
                "Dry run was not the untouched no-Just plan")
        for action, args in (("test", ("run", "../..", "test")), ("build", ("bootstrap", "../.."))):
            result = python(harness, *args)
            report_login(result, git_root, home, target, decoy)
            records = [line.split("|") for line in result.stdout.splitlines() if line.startswith("NF_RECIPE|")]
            require(len(records) == 1 and len(records[0]) == 5, (candidate, action, result.stdout))
            _, label, recipe_cwd, argument, exported = records[0]
            require((label, argument, exported) == ("target", action, "configured") and same_file(recipe_cwd, target),
                    (candidate, action, records))
            print(f"Untouched candidate {candidate}: {action} ran the target recorder, with startup export", flush=True)


if __name__ == "__main__":
    main()
