#!/usr/bin/env python3
"""Offline host acceptance: render a Just recipe, package a release CLI, and run the ZIP."""
import json
import os
import platform
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HARNESS = Path(__file__).resolve().with_name("project_harness.py")
MEMBER = "share/app/banner note.txt"
BANNER = b"hello from the packaged runtime file\n"


def run(repo, env, *args, failure=False):
    result = subprocess.run(args, cwd=repo, env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=120)
    if failure != (result.returncode != 0):
        raise RuntimeError(f"{args} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result


def smoke(tmp):
    os_id = {"linux": "linux", "darwin": "macos", "win32": "windows"}[sys.platform]
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}[platform.machine().lower()]
    label = "arm64" if (os_id, arch) == ("macos", "aarch64") else arch
    archive_path = Path("dist", "packages", f"native-{os_id}-{label}.zip")
    exe = "bin/hello" + (".exe" if os_id == "windows" else "")
    runtime = tmp / "runtime"
    runtime.mkdir(mode=0o700)
    env = os.environ.copy()
    for name in ("CARGO_BUILD_TARGET", "CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR", "CARGO_BUILD_BUILD_DIR",
                 "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                 "PROJECT_HARNESS_CROSS_STAGE"):
        env.pop(name, None)
    env.update(CARGO_HOME=str(tmp / "cargo-home"), CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="2",
               CARGO_INCREMENTAL="0", JUST_TEMPDIR=str(runtime), XDG_RUNTIME_DIR=str(runtime))

    def generate(repo, *extra):
        run(repo, env, sys.executable, str(HARNESS), "update", str(repo), "--architecture", "local-dist",
            "--ci-mode", "none", "--no-release-overlay", "--native-package", *extra)

    repo = tmp / "rust repo with spaces"
    (repo / MEMBER).parent.mkdir(parents=True)
    (repo / MEMBER).write_bytes(BANNER)
    (repo / "private.txt").write_bytes(b"must not be packaged")
    (repo / "src").mkdir()
    (repo / "Cargo.toml").write_text('[package]\nname="hello"\nversion="0.1.0"\nedition="2021"\n', encoding="utf-8")
    source = repo / "src/main.rs"
    source.write_text('''fn main() {
    assert!(!cfg!(debug_assertions), "expected a release build");
    let exe = std::env::current_exe().unwrap();
    let root = exe.parent().unwrap().parent().unwrap();
    print!("{}", std::fs::read_to_string(root.join("share/app/banner note.txt")).unwrap());
}
''', encoding="utf-8")
    generate(repo, "--package-file", MEMBER)
    run(repo, env, "just", "package", "target=native")
    path = repo / archive_path
    good = path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        expected = {exe: 0o755, MEMBER: 0o644}
        assert archive.namelist() == sorted(expected) and archive.testzip() is None, archive.namelist()
        for name, mode in expected.items():
            info = archive.getinfo(name)
            assert info.create_system == 3 and info.external_attr >> 16 == stat.S_IFREG | mode, (name, info.external_attr)
        assert archive.read(MEMBER) == BANNER
        extracted = tmp / "extracted archive"
        archive.extractall(extracted)
    app = extracted / exe
    if os_id != "windows":
        app.chmod(0o755)  # zipfile does not restore Unix mode bits.
    assert run(tmp, env, str(app)).stdout == BANNER.decode()
    source.write_text('compile_error!("native host smoke expected failure");\n', encoding="utf-8")
    error = run(repo, env, "just", "package", "target=native", failure=True)
    assert "native host smoke expected failure" in error.stderr, error.stderr
    assert path.read_bytes() == good and not list(path.parent.glob(".package-*"))
    print(f"{os_id}-{arch}: extracted and ran {exe} with its data; compile failure preserved {path.name}")

    fallback = tmp / "owner staged repo"
    fallback.mkdir()
    entry = {"recipe": "stage", "artifacts": ["note.txt"]}
    (fallback / "project-harness.package.json").write_text(json.dumps({"cross": {f"{os_id}-{arch}": entry}}), encoding="utf-8")
    generate(fallback)
    with (fallback / "justfile").open("a", encoding="utf-8") as owner:
        owner.write('\nstage $out:\n    #!/usr/bin/env bash\n    printf %s staged > "$out/note.txt"\n')
    run(fallback, env, "just", "package")
    with zipfile.ZipFile(fallback / archive_path) as archive:
        assert archive.namelist() == ["artifacts/note.txt"] and archive.read("artifacts/note.txt") == b"staged"
    print(f"{os_id}-{arch}: default package used the declared repo staging recipe")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="project-harness-native-smoke-") as directory:
        smoke(Path(directory).resolve())
