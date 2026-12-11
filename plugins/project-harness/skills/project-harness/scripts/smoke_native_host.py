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


def component_fixture(repo, *paths):
    for path in paths:
        component = repo / path
        component.mkdir(parents=True)
        manifest = {"scripts": {verb: "echo fixture" for verb in ("build", "test", "clean")}}
        (component / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    return repo


def render_recipes(repo, env, architecture="general"):
    preview = run(repo, env, sys.executable, str(HARNESS), "render", str(repo),
                  "--architecture", architecture, "--ci-mode", "none", "--no-release-overlay")
    info = json.loads(preview.stdout)
    assert not info["managed_writes"] and not (repo / "justfile").exists(), info
    candidate = repo / info["render_dir"] / "justfile"

    def just(*args):
        return run(repo, env, "just", "--justfile", str(candidate), "--working-directory", str(repo), *args)

    recipes = json.loads(just("--dump", "--dump-format", "json").stdout)["recipes"]

    def dry_run(recipe):
        result = just("--dry-run", "--", recipe)
        return (result.stdout + result.stderr).splitlines()

    return recipes, dry_run


def component_command(path, verb):
    args = ' -- "$@"' if verb in ("build", "test") else ""
    return f"(cd '{path}' && npm run {verb} --if-present{args})"


def assert_component_route(recipes, dry_run, path, verb):
    expected = component_command(path, verb)
    # Ask Just for the actual callable ID instead of guessing the disambiguation suffix.
    matching = [name for name, recipe in recipes.items() if recipe["body"] == [[expected]]]
    assert len(matching) == 1, (path, verb, matching, list(recipes))
    name, = matching
    assert dry_run(name) == [expected], (name, path, expected)
    return name


def smoke_literal_component_names(tmp, env):
    paths = ("api_service", "frontend site", "frontend # notes", "3frontend")
    repo = component_fixture(tmp / "literal component paths", *paths)
    recipes, dry_run = render_recipes(repo, env)
    for path in paths:
        name = assert_component_route(recipes, dry_run, path, "build")
        if path == "api_service":
            assert name == "api-service-build", name
    assert sorted(dry_run("build")) == sorted(component_command(path, "build") for path in paths)


def smoke_colliding_component_names(tmp, env):
    paths = ("web-app", "web_app")
    repo = component_fixture(tmp / "colliding component paths", *paths)
    recipes, dry_run = render_recipes(repo, env)
    for verb in ("build", "test"):
        names = [assert_component_route(recipes, dry_run, path, verb) for path in paths]
        assert len(set(names)) == 2, names
        assert sorted(dry_run(verb)) == sorted(component_command(path, verb) for path in paths)


def smoke_reserved_component_names(tmp, env):
    repo = component_fixture(tmp / "conditional recipe reservations", "clean", "docker")
    recipes, dry_run = render_recipes(repo, env)
    for path in ("clean", "docker"):
        assert assert_component_route(recipes, dry_run, path, "build") == f"{path}-build"
    assert sorted(dry_run("clean")) == sorted(component_command(path, "clean") for path in ("clean", "docker"))

    (repo / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    (repo / "Cargo.toml").write_text('[package]\nname = "fixture-cli"\nversion = "0.1.0"\n', encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "main.rs").write_text("fn main() {}\n", encoding="utf-8")
    recipes, dry_run = render_recipes(repo, env, architecture="local-dist")
    assert dry_run("docker-build") == ["docker compose build"]
    assert dry_run("clean-build") == ["cargo clean"]
    for path in ("clean", "docker"):
        assert assert_component_route(recipes, dry_run, path, "build") != f"{path}-build"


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
        tmp = Path(directory).resolve()
        for fixture in (smoke_literal_component_names, smoke_colliding_component_names, smoke_reserved_component_names):
            fixture(tmp, os.environ.copy())
        print("Just parsed and dry-ran separate component recipes with literal working directories")
        smoke(tmp)
