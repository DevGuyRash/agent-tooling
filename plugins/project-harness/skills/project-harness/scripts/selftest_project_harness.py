#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from unittest.mock import patch
from pathlib import Path


def run_cmd(script: Path, *args: str, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=check,
        env=env,
    )
    return proc


def run_json(script: Path, *args: str, env: dict[str, str] | None = None) -> dict:
    proc = run_cmd(script, *args, env=env)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:  # pragma: no cover
        raise AssertionError(f"expected JSON output, got: {proc.stdout!r}") from exc


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assert_just_parses(justfile: Path) -> str:
    if not shutil.which("just"):
        return ""
    proc = subprocess.run(
        ["just", "--justfile", str(justfile), "--list"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Available recipes:" in proc.stdout, proc.stdout
    return proc.stdout


def assert_dist_hook_candidates(script: Path, tmpdir: Path) -> None:
    fixtures = {
        "node": {
            "package.json": '{"name":"fixture","scripts":{"build":"node build.js"}}',
            "package-lock.json": "{}",
        },
        "rust": {
            "Cargo.toml": "[package]\nname = 'fixture'\nversion = '0.1.0'\nedition = '2021'\n",
            "src/main.rs": "fn main() {}\n",
        },
        "go": {
            "go.mod": "module example.com/fixture\n\ngo 1.23.0\n",
            "main.go": "package main\nfunc main() {}\n",
        },
    }
    for language, files in fixtures.items():
        repo = tmpdir / f"dist-hooks-{language}"
        for path, content in files.items():
            write(repo / path, content)
        existing_hook = repo / "githooks" / "pre-push"
        write(existing_hook, "# existing repository hook\n")
        candidates = repo / ".local" / "harness" / "render"
        supported = language != "node"
        for architecture in ("committed-dist", "cross-os-dist"):
            for storage in ("git", "git-lfs"):
                result = run_json(
                    script, "render", str(repo), "--architecture", architecture,
                    "--dist-storage", storage, "--ci-mode", "none",
                )
                justfile = (candidates / "justfile").read_text(encoding="utf-8")
                hook = candidates / "githooks" / "pre-push"
                assert ("\ndist:\n" in justfile) == supported, result
                assert ("\nhooks-install:\n" in justfile) == supported, result
                assert ("githooks/pre-push" in result["candidates"]) == supported, result
                assert hook.is_file() == supported, result
                if supported:
                    assert "\njust dist\n" in hook.read_text(encoding="utf-8"), result
                    if architecture == "cross-os-dist":
                        release = (candidates / "release-cross-os.yml").read_text(encoding="utf-8")
                        assert ("actions/setup-python@v6" in release) == (language == "rust"), release
                else:
                    assert any("dist section was omitted" in warning for warning in result["warnings"]), result
                assert existing_hook.read_text(encoding="utf-8") == "# existing repository hook\n"


def assert_dist_output_collision(script: Path, tmpdir: Path) -> None:
    repo = tmpdir / "dist-output-collision"

    def module(owner: str, binary: str) -> None:
        write(repo / owner / "go.mod", f"module example.test/{owner}\n\ngo 1.22\n")
        write(repo / owner / "cmd" / binary / "main.go", "package main\nfunc main() {}\n")

    def command(verb: str, mode: str = "cross-os-dist", *extra: str, check: bool = True):
        return run_cmd(script, verb, str(repo), "--architecture", mode, "--ci-mode", "none", *extra, check=check)

    module("alpha", "status")
    module("bravo", "inspect")
    command("update")
    release = repo / ".github/workflows/release-cross-os.yml"
    assert "actions/upload-artifact@" in release.read_text()
    sentinel = repo / "dist/linux-x86_64/keep.txt"
    write(sentinel, "unrelated payload")
    (repo / "bravo/cmd/inspect").rename(repo / "bravo/cmd/status")
    for mode in ("local-dist", "committed-dist", "cross-os-dist", "general"):
        result = json.loads(command("render", mode, "--release-overlay").stdout)
        warnings = " ".join(result["warnings"])
        assert all(word in warnings for word in ("status", "alpha", "bravo", "distinct")), warnings
        rendered = repo / ".local/harness/render"
        justfile = (rendered / "justfile").read_text()
        if mode != "general":
            assert "\ndist:\n" in justfile and "exit 1" in justfile
            assert "cp 'bravo/.local/harness/build/status" not in justfile
        assert "\nalpha-build " in justfile and "\nbravo-build " in justfile
        blocked = (rendered / "release-cross-os.yml").read_text()
        assert "exit 1" in blocked and "actions/upload-artifact@" not in blocked, blocked
    command("update")
    assert "actions/upload-artifact@" not in release.read_text() and sentinel.read_text() == "unrelated payload"
    # A user may keep a marker while editing a generated workflow: a marker
    # alone does not let us replace it with a refusal workflow.
    for contents in ("name: owner release\n", release.read_text() + "# hand edit\n"):
        write(release, contents)
        # Previewing the new candidates must not bless the edited destination.
        command("render")
        result = command("update", check=False)
        assert result.returncode != 0 and "release-cross-os.yml" in result.stderr, result
        assert release.read_text() == contents and sentinel.read_text() == "unrelated payload"
    # Explicitly disabling the overlay is not permission to change the existing
    # workflow. It stays independently runnable even though the local plan refuses.
    existing_release = release.read_bytes()
    disabled = json.loads(command("update", "cross-os-dist", "--no-release-overlay").stdout)
    assert not disabled["selected"]["release_overlay"] and release.read_bytes() == existing_release
    assert any("still run independently" in warning for warning in disabled["warnings"])
    # Exact output aliases matter, not repeated names across unrelated components
    # that do not produce a staged binary.
    (repo / "bravo/cmd/status").rename(repo / "bravo/cmd/inspect")
    result = json.loads(command("render").stdout)
    assert not any("ambiguous dist" in warning for warning in result["warnings"])
    assert "actions/upload-artifact@" in (repo / ".local/harness/render/release-cross-os.yml").read_text()

    # No prior managed write or receipt: a marker-preserving owner workflow
    # remains unknown even when a candidate was rendered into the cache.
    repo = tmpdir / "render-only-collision"
    module("alpha", "status")
    module("bravo", "status")
    release = repo / ".github/workflows/release-cross-os.yml"
    owner = "# project-harness: managed-file\nname: user-maintained workflow\n"
    write(release, owner)
    command("render")
    assert not json.loads((repo / ".local/harness/state.json").read_text())["generated"]["dist_receipts"]
    refused = command("update", check=False)
    assert refused.returncode != 0 and "release-cross-os.yml" in refused.stderr
    assert release.read_text() == owner and not (repo / "justfile").exists()

    # Rust and Go use different build roots but share the final dist directory.
    repo = tmpdir / "mixed-dist-output-collision"
    module("go-tool", "status")
    write(repo / "rust-tool/Cargo.toml", "[package]\nname = 'status'\nversion = '0.1.0'\n")
    write(repo / "rust-tool/src/main.rs", "fn main() {}\n")
    warnings = " ".join(json.loads(command("render").stdout)["warnings"])
    assert "go-tool/.local/harness/build/status" in warnings, warnings
    assert "rust-tool/Cargo.toml" in warnings, warnings
    write(repo / "another-rust-tool/Cargo.toml", "[package]\nname = 'status'\nversion = '0.1.0'\n")
    write(repo / "another-rust-tool/src/main.rs", "fn main() {}\n")
    warnings = " ".join(json.loads(command("render").stdout)["warnings"])
    assert "another-rust-tool/Cargo.toml" in warnings, warnings


def assert_dist_usage_examples_match_recipes(script: Path, tmpdir: Path) -> None:
    unresolved = tmpdir / "dist-usage-unresolved"
    write(unresolved / "package.json", '{"name":"fixture","scripts":{"build":"node build.js"}}')
    write(unresolved / "dist" / "stale.zip", "inert previous output\n")
    general = tmpdir / "dist-usage-general"
    write(general / "package.json", '{"name":"fixture","scripts":{"build":"node build.js"}}')
    supported = tmpdir / "dist-usage-supported"
    write(supported / "Cargo.toml", "[package]\nname = 'fixture'\nversion = '0.1.0'\nedition = '2021'\n")
    write(supported / "src" / "main.rs", "fn main() {}\n")

    def render_usage(repo: Path, mode: str) -> tuple[dict, str, list[str]]:
        result = run_json(script, "render", str(repo), "--architecture", mode, "--ci-mode", "none")
        text = (repo / result["render_dir"] / "justfile").read_text(encoding="utf-8")
        examples = re.findall(r"(?m)^#   just (dist|clean-build|clean-dist)\b", text)
        return result, text, examples

    for mode in ("auto", "local-dist", "cross-os-dist"):
        result, text, examples = render_usage(unresolved, mode)
        assert result["selected"]["architecture"] == ("committed-dist" if mode == "auto" else mode), result
        assert any("dist section was omitted" in warning for warning in result["warnings"]), result
        assert "\ndist:\n" not in text, text
        assert not examples, text
        assert "No distribution recipes were generated" in text, text

    for mode in ("local-dist", "committed-dist", "cross-os-dist"):
        _, text, examples = render_usage(supported, mode)
        assert examples == ["dist", "clean-dist" if mode == "local-dist" else "clean-build"], text
        assert all(f"\n{recipe}:\n" in text for recipe in examples), text
        assert "No distribution recipes were generated" not in text, text

    result, text, examples = render_usage(general, "auto")
    assert result["selected"]["architecture"] == "general", result
    assert not examples and "No distribution recipes were generated" not in text, text


def assert_native_rust_dist(script: Path, tmpdir: Path) -> None:
    """Compile dependency-free binaries against the native toolchains, without network or shared build caches."""
    repo = tmpdir / "rust project with spaces"
    runtime = tmpdir / "just-runtime"
    runtime.mkdir(mode=0o700)
    env = dict(os.environ)
    for name in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET", "RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        env.pop(name, None)
    env.update(CARGO_HOME=str(tmpdir / "cargo-home"), CARGO_NET_OFFLINE="true",
               JUST_TEMPDIR=str(runtime), XDG_RUNTIME_DIR=str(runtime))
    binaries = ("atlas", "beacon")
    suffix = ".exe" if os.name == "nt" else ""

    def run(*command, cwd=repo, check=True, env_override=None):
        return subprocess.run(command, cwd=cwd, env={**env, **(env_override or {})},
                              check=check, text=True, capture_output=True, timeout=60)

    def members(name):
        return repo / "crates" / name

    def source(name, marker):
        write(members(name) / "src/main.rs", f'fn main() {{ println!("{name} {marker}"); }}\n')

    def assert_binaries(directory, marker):
        for name in binaries:
            result = run(directory / (name + suffix))
            assert result.stdout.strip() == f"{name} {marker}", result

    def update(architecture, *extra):
        run_json(script, "update", str(repo), "--architecture", architecture, "--ci-mode", "direct", *extra, env=env)

    write(repo / "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\nresolver = "2"\n')
    for name in binaries:
        write(members(name) / "Cargo.toml", f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n')
        source(name, "stale")
        run("cargo", "build", "--release", "--target-dir", members(name) / "target", cwd=members(name))
        source(name, "current")
    update("local-dist", "--no-release-overlay")
    run("just", "dist")
    assert_binaries(repo / "dist", "current")
    for name in binaries:
        stale = run(members(name) / "target" / "release" / (name + suffix))
        assert stale.stdout.strip() == f"{name} stale", stale

    host = re.search(r"(?m)^host: (.+)$", run("rustc", "-vV").stdout).group(1)
    write(repo / ".cargo/config.toml", f'[build]\ntarget-dir = "custom target"\ntarget = "{host}"\n')
    for name in binaries:
        source(name, "configured")
    run("just", "dist")
    assert_binaries(repo / "custom target" / host / "release", "configured")
    # Remove one staged copy: a fresh compiler-artifact message must restore it.
    (repo / "dist" / ("atlas" + suffix)).unlink()
    run("just", "dist")
    assert_binaries(repo / "dist", "configured")

    alternate = tmpdir / "external target"
    for name in binaries:
        source(name, "configured by environment")
    run("just", "dist", env_override={"CARGO_TARGET_DIR": str(alternate)})
    assert_binaries(alternate / host / "release", "configured by environment")
    assert_binaries(repo / "dist", "configured by environment")

    write(members("beacon") / "src/main.rs", "fn broken\n")
    failure = run("just", "dist", check=False)
    assert failure.returncode != 0 and "beacon" in failure.stderr and "error:" in failure.stderr, failure
    assert_binaries(repo / "dist", "configured by environment")

    source("beacon", "not enabled")
    manifest = members("beacon") / "Cargo.toml"
    original_manifest = manifest.read_text(encoding="utf-8")
    write(manifest, original_manifest + '\n[features]\noptional = []\n[[bin]]\nname = "beacon"\npath = "src/main.rs"\nrequired-features = ["optional"]\n')
    failure = run("just", "dist", check=False)
    assert failure.returncode != 0 and "Cargo reported no executable" in failure.stderr and "beacon" in failure.stderr, failure
    assert_binaries(repo / "dist", "configured by environment")
    write(manifest, original_manifest)

    for name in binaries:
        source(name, "from release workflow")
    update("cross-os-dist")
    release = (repo / ".github/workflows/release-cross-os.yml").read_text(encoding="utf-8")
    _, stage = release.split("      - name: Stage dist directory\n        shell: bash\n        run: |\n", 1)
    stage = textwrap.dedent(stage.split("      - name: Upload artifact\n", 1)[0])
    suffix_expression = "${{ matrix.os == 'windows-latest' && '.exe' || '' }}"
    stage = stage.replace("${{ matrix.platform_id }}", "fixture-native")
    run("bash", "-euo", "pipefail", "-c", stage.replace(suffix_expression, suffix))
    assert_binaries(repo / "dist/fixture-native", "from release workflow")

    wrong_suffix = "" if suffix else ".exe"
    wrong_stage = stage.replace("fixture-native", "fixture-wrong-suffix").replace(suffix_expression, wrong_suffix)
    failure = run("bash", "-euo", "pipefail", "-c", wrong_stage, check=False)
    assert failure.returncode != 0 and "expected native" in failure.stderr, failure
    assert not (repo / "dist/fixture-wrong-suffix").exists()


def assert_native_package_render(script: Path, tmpdir: Path) -> None:
    repo = tmpdir / "package-render"
    write(repo / "go.mod", "module example.test/tool\n\ngo 1.23\n")
    write(repo / "cmd/atlas/main.go", "package main\nfunc main() {}\n")
    args = (str(repo), "--architecture", "general", "--ci-mode", "none", "--no-release-overlay")
    result = run_json(script, "update", *args)
    justfile = repo / "justfile"
    assert not result["selected"]["native_package"] and "package $target" not in justfile.read_text()
    managed = justfile.read_text()
    result = run_json(script, "render", *args, "--native-package")
    candidate = repo / result["render_dir"] / "justfile"
    assert justfile.read_text() == managed and 'package $target="native"' in candidate.read_text()
    assert_just_parses(candidate)
    owner_recipe = 'package:\n    @echo "owner recipe"\n'
    write(justfile, owner_recipe)
    result = run_json(script, "update", *args)
    assert result["selected"]["native_package"] and "justfile" in result["candidate_only"], result
    assert justfile.read_text() == owner_recipe and 'package $target="native"' in candidate.read_text()
    result = run_json(script, "update", *args, "--no-native-package")
    assert not result["selected"]["native_package"] and 'package $target="native"' not in candidate.read_text()
    assert justfile.read_text() == owner_recipe
    if os.name != "nt":
        linked = tmpdir / "owner-justfile"
        write(linked, managed)
        justfile.unlink()
        justfile.symlink_to(linked)
        result = run_json(script, "update", *args, "--native-package")
        assert "justfile" in result["candidate_only"] and justfile.is_symlink() and linked.read_text() == managed
    unclear = tmpdir / "no-native-package-plan"
    write(unclear / "README.md", "# no inferred targets\n")
    result = run_json(script, "render", str(unclear), "--native-package")
    assert any("repo-owned package recipe" in warning for warning in result["warnings"]), result
    text = (unclear / result["render_dir"] / "justfile").read_text()
    assert 'package $target="native"' in text and "exit 1" in text, text


def assert_native_package_owner_edits(script: Path, tmpdir: Path) -> None:
    def fixture(name):
        repo = tmpdir / name
        write(repo / "go.mod", "module example.test/ownership\n\ngo 1.23\n")
        write(repo / "cmd/demo/main.go", "package main\nfunc main() {}\n")
        return repo

    def command(repo, verb, *option):
        return run_json(script, verb, str(repo), "--architecture", "general", "--ci-mode", "none",
                        "--no-release-overlay", *option)

    repo = fixture("package-ownership-clean")
    command(repo, "update")
    justfile = repo / "justfile"
    original = justfile.read_bytes()
    enabled = command(repo, "update", "--native-package")
    assert "justfile" in enabled["managed_writes"] and b'package $target="native"' in justfile.read_bytes()
    disabled = command(repo, "update", "--no-native-package")
    assert "justfile" in disabled["managed_writes"] and justfile.read_bytes() == original

    variants = (
        ("enable", (), ("--native-package",), True),
        ("disable", ("--native-package",), ("--no-native-package",), False),
        ("regenerate", ("--native-package",), (), True),
    )
    for case, initial, requested, wanted in variants:
        repo = fixture("package-ownership-" + case)
        initial_result = command(repo, "update", *initial)
        justfile = repo / "justfile"
        original = justfile.read_bytes()
        edited = original + b"\n# owner edit below the generated marker\r\nowner-task:\n    @echo owner\n"
        justfile.write_bytes(edited)
        state = repo / initial_result["state_path"]
        receipt = json.loads(state.read_text())["generated"]["dist_receipts"]["justfile"]
        candidate = repo / initial_result["render_dir"] / "justfile"
        steps = (("render", requested), ("update", requested), ("render", ()), ("update", ()), ("update", ()))
        for verb, flags in steps:
            result = command(repo, verb, *flags)
            assert justfile.read_bytes() == edited, (case, verb, flags)
            assert result["selected"]["native_package"] == wanted, (case, result)
            assert "justfile" in result["candidate_only"] and "justfile" not in result["managed_writes"], (case, result)
            assert any(".local/harness/render/justfile" in warning for warning in result["warnings"]), result
            assert (b'package $target="native"' in candidate.read_bytes()) == wanted
            assert b"owner-task" not in candidate.read_bytes()
            assert json.loads(state.read_text())["generated"]["dist_receipts"]["justfile"] == receipt
        justfile.write_bytes(original)
        result = command(repo, "update")
        assert "justfile" in result["managed_writes"] and justfile.read_bytes() == candidate.read_bytes(), result

    # A cached preview and marker are not authority, even if an older state
    # still lists a previous write and its receipt was lost.
    repo = fixture("native-package-ownership-unknown")
    command(repo, "render")
    candidate = repo / ".local/harness/render/justfile"
    edited = b"# project-harness: managed-file\nowner-task:\n    @echo owner\n"
    both = (candidate, repo / "justfile")
    for path in both:
        path.write_bytes(edited)
    state = repo / ".local/harness/state.json"
    old = json.loads(state.read_text())
    old["generated"]["managed_writes"] = ["justfile"]
    old["generated"]["dist_receipts"] = {}
    state.write_text(json.dumps(old))
    command(repo, "render")
    assert "justfile" not in json.loads(state.read_text())["generated"]["dist_receipts"]
    command(repo, "render", "--native-package")
    result = command(repo, "update")
    assert "justfile" in result["candidate_only"] and (repo / "justfile").read_bytes() == edited, result
    assert b'package $target="native"' in candidate.read_bytes()
    assert "justfile" not in json.loads(state.read_text())["generated"]["dist_receipts"]



def assert_native_package_owner_justfile_variants(script: Path, tmpdir: Path) -> None:
    def fixture(case: str, names: tuple[str, ...]) -> tuple[Path, dict[str, bytes], tuple[str, ...]]:
        repo = tmpdir / f"native-package-owner-{case}"
        write(repo / "go.mod", "module example.test/just-variants\n\ngo 1.23\n")
        write(repo / "cmd/demo/main.go", "package main\nfunc main() {}\n")
        payload = {
            name: f'# Owner: {name}\r\ncheck:\r\n    @echo "keep this recipe"\r\n'.encode()
            for name in names
        }
        for name, content in payload.items():
            (repo / name).write_bytes(content)
        args = (str(repo), "--architecture", "general", "--ci-mode", "none",
                "--no-release-overlay", "--native-package")
        return repo, payload, args

    def assert_owner_files(repo: Path, owner: dict[str, bytes]) -> None:
        # Read real directory spellings: exists("justfile") also matches "Justfile"
        # on case-insensitive filesystems, even when no new file was written.
        found = {path.name: path.read_bytes() for path in repo.iterdir()
                 if path.name.casefold() in {"justfile", ".justfile"}}
        assert found.keys() == owner.keys(), (repo, sorted(found), sorted(owner))
        assert found == owner, repo

    fake_bin = tmpdir / "variant-bin"
    if os.name != "nt":
        write(fake_bin / "just", "#!/bin/sh\nprintf 'harness-just-argv:%s\\n' \"$@\"\n")
        (fake_bin / "just").chmod(0o755)
    env = {**os.environ, "PATH": str(fake_bin)}

    for case, name in (("upper", "Justfile"), ("dot", ".justfile"), ("mixed", "jUsTfIlE")):
        repo, owner, args = fixture(case, (name,))
        result = run_json(script, "update", *args)
        assert_owner_files(repo, owner)
        assert "justfile" in result["candidate_only"] and "justfile" not in result["managed_writes"], result
        candidate = repo / ".local/harness/render/justfile"
        assert candidate.is_file() and b'package $target="native"' in candidate.read_bytes()
        assert "just" in run_json(script, "detect", str(repo))["task_runners"]
        doctor = run_cmd(script, "doctor", str(repo), env=env, check=False)
        # Other simulated required tools need not be present to report the root Just file.
        assert json.loads(doctor.stdout)["has_justfile"] is True, doctor
        if os.name != "nt":
            routed = run_cmd(script, "run", str(repo), "check", env=env)
            prefix = "harness-just-argv:"
            option, selected, recipe = [
                line.removeprefix(prefix) for line in routed.stdout.splitlines() if line.startswith(prefix)
            ]
            assert option == "--justfile" and Path(selected).name == name and recipe == "check", routed

    repo, owner, args = fixture("ambiguous", ("Justfile", ".justfile"))
    result = run_cmd(script, "update", *args, check=False)
    assert_owner_files(repo, owner)
    assert result.returncode != 0 and all(name in result.stderr for name in owner), result
    assert (repo / ".local/harness/render/justfile").is_file()


def assert_package_file_declarations(script: Path, tmpdir: Path) -> None:
    repo = tmpdir / "runtime-file-declarations"
    asset = "share/app/banner note.txt"
    write(repo / "go.mod", "module example.test/runtime-files\n\ngo 1.23\n")
    write(repo / "cmd/demo/main.go", "package main\nfunc main() {}\n")
    write(repo / asset, "unembedded runtime contents\n")
    write(repo / "README.txt", "distributable file\n")
    base = (str(repo), "--architecture", "general", "--ci-mode", "none", "--no-release-overlay")
    missing_opt_in = run_cmd(script, "update", *base, "--package-file", asset, check=False)
    assert missing_opt_in.returncode != 0 and "requires --native-package" in missing_opt_in.stderr
    assert not (repo / "justfile").exists()
    rejected = (
        (".env",), ("../outside.txt",), ("dist/packages/older.zip",), ("share/*.txt",), ("share/[ab].txt",),
        ("cache/stale.dat",), ("share/credentials.json",), ("share/AWS_ACCESS_KEY_ID.txt",),
        ("bin",), ("bin/DEMO.exe",), ("BIN/help.txt",), ("Share/a.txt", "share/b.txt"),
        ("share/prefix", "share/prefix/leaf"), ("share/Café", "share/Cafe\u0301"), (asset, asset),
    )
    for names in rejected:
        flags = [arg for name in names for arg in ("--package-file", name)]
        result = run_cmd(script, "update", *base, "--native-package", *flags, check=False)
        assert result.returncode != 0 and "package" in result.stderr and not (repo / "justfile").exists(), result
    selected = run_json(script, "render", *base, "--native-package", "--package-file", asset, "--package-file", "README.txt")
    assert selected["selected"]["package_files"] == ["README.txt", asset]
    assert not (repo / "justfile").exists()
    updated = run_json(script, "update", *base)
    assert updated["selected"]["package_files"] == ["README.txt", asset]
    recipe = repo / "justfile"
    installed = recipe.read_bytes()
    assert asset.encode() in installed and b"README.txt" in installed and b"unembedded runtime contents" not in installed

    changed = run_json(script, "update", *base, "--package-file", asset)
    assert changed["selected"]["package_files"] == [asset] and b"README.txt" not in recipe.read_bytes()
    before_edit = recipe.read_bytes()
    owner_edit = before_edit + b"\n# handwritten recipe notes\r\n"
    recipe.write_bytes(owner_edit)
    preview = run_json(script, "render", *base, "--clear-package-files")
    blocked = run_json(script, "update", *base)
    assert "justfile" in preview["candidate_only"] and "justfile" in blocked["candidate_only"]
    assert blocked["selected"]["package_files"] == [] and recipe.read_bytes() == owner_edit
    recipe.write_bytes(before_edit)
    cleared = run_json(script, "update", *base)
    assert cleared["selected"]["native_package"] and cleared["selected"]["package_files"] == []
    assert asset.encode() not in recipe.read_bytes()


def assert_native_package_guards(script: Path, tmpdir: Path) -> None:
    assets = script.parent.parent / "assets"
    source = "\n\n".join((assets / name).read_text(encoding="utf-8") for name in
                          ("cargo-build-artifacts.py", "package-paths.py", "package-native.py"))
    package = {"__name__": "test_native_package"}
    exec(compile(source, "package-native.py", "exec"), package)
    stage_error = package["StageError"]
    for names in (("../escape",), ("NUL.txt",), ("file:stream",), ("file.",), ("Café", "Cafe\u0301")):
        try:
            package["artifact_names"](names, "")
        except stage_error:
            pass
        else:
            raise AssertionError(f"unsafe names accepted: {names}")
    for alias in ("packages", "PACKAGES", "pacKages", "packageſ"):
        assert package["artifact_names"]((alias,), ".exe") == {alias + ".exe"}
        try:
            package["artifact_names"]((alias,), ".exe", flat_dist=True)
        except stage_error as error:
            assert "reserves dist/packages" in str(error), error
        else:
            raise AssertionError(f"flat dist reservation was not enforced: {alias}")
    repo = tmpdir / "package-write-error"
    for input_path in ("subdir/C:escape", "subdir/.. /escape", "subdir/../escape", "//server/share"):
        try:
            package["plain_path"](repo, input_path)
        except stage_error:
            pass
        else:
            raise AssertionError(f"unsafe package input was not rejected: {input_path}")
    artifact = repo / "expected-output"
    write(artifact, "first build included\n")
    archive = repo / "dist/packages/test.zip"
    package["write_archive"](repo, archive.name, {"expected": artifact})
    good_bytes = archive.read_bytes()
    write(artifact, "updated bytes not yet published\n")
    with patch.object(package["shutil"], "copyfileobj", side_effect=OSError("simulated archive write failure")):
        try:
            package["write_archive"](repo, archive.name, {"expected": artifact})
        except OSError as error:
            assert "simulated archive write failure" in str(error), error
        else:
            raise AssertionError("ZIP stream error was lost")
    assert archive.read_bytes() == good_bytes and not list(archive.parent.glob(".package-*"))


def assert_declared_cross_package(script: Path, tmpdir: Path) -> None:
    """Exercise the generated recipe without a compiler, installed Just, or network."""
    repo = tmpdir / "opaque cross project"
    owner = repo / "Justfile"
    owner_text = "stage-binary output:\n    @echo staging\n"
    write(owner, owner_text)
    target = "windows-x86_64"
    manifest = repo / "project-harness.package.json"

    def declare(recipe="stage-binary", *, platform=target, binaries=("demo",), artifacts=None):
        entry = {"recipe": recipe}
        if binaries is not None:
            entry["binaries"] = binaries
        if artifacts is not None:
            entry["artifacts"] = artifacts
        write(manifest, json.dumps({"cross": {platform: entry}}))

    declare()
    asset = "artifacts/release notes.txt"
    write(repo / asset, "release notes\n")
    def render_package(verb):
        result = run_json(script, verb, str(repo), "--architecture", "general", "--ci-mode", "none",
                          "--no-release-overlay", "--native-package", "--package-file", asset)
        assert "justfile" in result["candidate_only"] and owner.read_text() == owner_text, result
        candidate = repo / result["render_dir"] / "justfile"
        recipe = candidate.read_text().split('package $target="native":\n', 1)[1]
        lines = []
        for line in recipe.splitlines():
            if line and not line.startswith("    "):
                break
            lines.append(line[4:])
        return "\n".join(lines)

    body = render_package("update")
    bash = shutil.which("bash")
    if os.name == "nt" or not bash:
        return  # The fake executable below is POSIX; rendering/ownership is tested everywhere.

    # Use the generated shell entry point; only the inner, repo-owned Just runner is a stand-in.
    commands = tmpdir / "cross fixture commands"
    commands.mkdir()
    (commands / "python3").symlink_to(sys.executable)
    tool = commands / "just"
    log = tmpdir / "cross stage calls.jsonl"
    log.write_text("")
    # A synthetic PE32+ image with a complete COFF/optional header and one text section.
    # The fixture is inspected, not executed.
    pe = bytearray(0x400)
    struct.pack_into("<2s58xI4sHHIIIHH", pe, 0, b"MZ", 64, b"PE\0\0", 0x8664, 1, 0, 0, 0, 240, 0x22)
    struct.pack_into("<HBBIIIIIQII", pe, 88, 0x20B, 0, 0, 0x200, 0, 0, 0x1000, 0x1000, 0x140000000, 0x1000, 0x200)
    struct.pack_into("<HHHHHHIIIIHH", pe, 128, 6, 0, 0, 0, 6, 0, 0, 0x2000, 0x200, 0, 3, 0)
    struct.pack_into("<QQQQII", pe, 160, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    struct.pack_into("<8sIIIIIIHHI", pe, 328, b".text", 1, 0x1000, 0x200, 0x200, 0, 0, 0, 0, 0x60000020)
    pe[0x200] = 0xC3
    header = bytes(pe)
    (repo / "fixture.pe").write_bytes(header)
    staged_name = "wheels/py3/demo fixture.whl"
    staged_source = tmpdir / "owner artifact inputs" / Path(staged_name).name
    staged_source.parent.mkdir()
    staged_data = b"builder output\x00\xff"
    staged_source.write_bytes(staged_data)
    write(tool, "#!/usr/bin/env python3\n" + textwrap.dedent("""\
        import json, os, struct, subprocess, sys
        from pathlib import Path
        with open(os.environ["CALL_LOG"], "a") as log:
            print(json.dumps(sys.argv[1:]), file=log)
        stage = Path(sys.argv[4])
        assert sys.argv[1:4] == ["--justfile", str(Path.cwd() / "Justfile"), "stage-binary"]
        assert len(sys.argv) == 5 and stage.is_absolute() and stage.is_dir() and not list(stage.iterdir())
        mode = os.environ["STAGE_MODE"]
        staged_name = os.environ["STAGE_ARTIFACT"]
        if staged_name and mode != "artifact-missing":
            out = stage / staged_name
            wheel = Path(os.environ["STAGE_ARTIFACT_SOURCE"])
            if mode == "artifact-parent-link":
                out.parent.parent.mkdir(parents=True)
                out.parent.symlink_to(wheel.parent, target_is_directory=True)
            else:
                out.parent.mkdir(parents=True)
                if mode == "artifact-symlink":
                    out.symlink_to(wheel)
                elif mode == "artifact-hardlink":
                    os.link(wheel, out)
                else:
                    out.write_bytes(wheel.read_bytes())
                    out.chmod(0o755)
                if mode == "artifact-extra":
                    (out.parent / "not-declared.whl").write_bytes(b"extra")
        filename = os.environ["STAGE_BINARY"]
        if not filename:
            sys.exit(0)
        source = Path(os.environ["STAGE_SOURCE"])
        out = stage / filename
        if mode == "symlink":
            out.symlink_to(source)
        elif mode != "missing":
            data = bytearray(source.read_bytes())
            if mode == "wrong-machine":
                struct.pack_into("<H", data, 68, 0xaa64)
            if mode == "dll":
                struct.pack_into("<H", data, 86, 0x2022)
            if mode == "not-executable":
                struct.pack_into("<H", data, 86, 0x20)
            out.write_bytes(data)
            out.chmod(0o700)
        if mode == "extra":
            (stage / "undeclared.exe").write_bytes(source.read_bytes())
        if mode == "missing-stage-tool":
            # The build fails even though it has already staged a valid-looking executable.
            try:
                subprocess.run(["project-harness-fixture-cross-tool", str(stage / filename)], check=True)
            except FileNotFoundError as error:
                sys.exit(f"{error.filename}: command not found")
        """))
    tool.chmod(0o755)

    def run(requested=target, mode="ok", image="fixture.pe", *, artifact=False, binary=True,
            mac_host=False, literal=False, omit_zlib=False):
        filename = "demo.exe" if requested.startswith("windows-") else "demo"
        env = {**os.environ, "PATH": str(commands), "CALL_LOG": str(log), "STAGE_MODE": mode,
               "STAGE_SOURCE": str(repo / image), "STAGE_BINARY": filename if binary else "",
               "STAGE_ARTIFACT": staged_name if artifact else "", "STAGE_ARTIFACT_SOURCE": str(staged_source),
               "target": requested if literal else "target=" + requested}
        command = body
        if mac_host or omit_zlib:
            # Change only what the isolated Python child can observe, before it loads the real helpers.
            marker = "<<'PROJECT_HARNESS_PACKAGE_PY'\n"
            assert command.count(marker) == 1
            setup = "import sys\n"
            if mac_host:
                setup += "import platform\nsys.platform = 'darwin'\nplatform.machine = lambda: 'arm64'\n"
            if omit_zlib:
                setup += "sys.modules['zlib'] = None\n"
            command = command.replace(marker, marker + setup, 1)
        return subprocess.run([bash, "-c", command], cwd=repo, env=env, text=True, capture_output=True, timeout=20)

    archive = repo / "dist/packages" / ("cross-" + target + ".zip")
    first = run()
    assert first.returncode == 0, first
    good = archive.read_bytes()
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.namelist() == sorted(["bin/demo.exe", asset])
        assert zipped.read("bin/demo.exe") == header and zipped.read(asset) == b"release notes\n"
    second = run()
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert second.returncode == 0 and archive.read_bytes() == good, second
    assert len(calls) == 2 and calls[0][-1] != calls[1][-1], calls

    try:
        __import__("zlib")
    except ImportError:
        normal_compression = zipfile.ZIP_STORED
    else:
        normal_compression = zipfile.ZIP_DEFLATED
    for omit_zlib, compression in ((True, zipfile.ZIP_STORED), (False, normal_compression)):
        result = run(omit_zlib=omit_zlib)
        assert result.returncode == 0, (omit_zlib, result.returncode, result.stderr)
        with zipfile.ZipFile(archive) as zipped:
            assert zipped.namelist() == sorted(["bin/demo.exe", asset]) and zipped.testzip() is None
            assert zipped.comment == b"project-harness: native-package-v1"
            for member, data, mode in (("bin/demo.exe", header, 0o755), (asset, b"release notes\n", 0o644)):
                info = zipped.getinfo(member)
                assert info.compress_type == compression, info
                assert info.create_system == 3 and (info.external_attr >> 16) & 0o777 == mode, info
                assert zipped.read(info) == data, info
        call = json.loads(log.read_text().splitlines()[-1])
        assert not Path(call[-1]).parent.exists() and not list(archive.parent.glob(".package-*"))
    assert archive.read_bytes() == good

    def rejected(requested=target, mode="ok", *, callback=False, diagnostic=None, artifact=False, had_archive=True):
        before = log.read_text().splitlines()
        failed = run(requested, mode, artifact=artifact)
        assert failed.returncode != 0, (requested, mode, failed)
        if had_archive:
            assert archive.read_bytes() == good
        else:
            assert not archive.exists()
        after = log.read_text().splitlines()
        assert len(after) == len(before) + int(callback), (requested, mode, failed)
        if callback:
            assert not Path(json.loads(after[-1])[-1]).parent.exists()
        if diagnostic:
            assert diagnostic in failed.stderr, (requested, mode, failed)
        assert not list(archive.parent.glob(".package-*"))

    missing_tool = dict(mode="missing-stage-tool", callback=True,
                        diagnostic="project-harness-fixture-cross-tool: command not found")
    rejected(**missing_tool)
    saved = tmpdir / "previous cross package.zip"
    archive.rename(saved)
    rejected(**missing_tool, had_archive=False)
    saved.rename(archive)

    for mode in ("missing", "extra", "symlink"):
        rejected(mode=mode, callback=True)
    for mode in ("wrong-machine", "dll", "not-executable"):
        rejected(mode=mode, callback=True, diagnostic="not a windows-x86_64 executable")
    rejected("macos-aarch64")  # Valid target name, but not declared by this project.
    for bad_recipe in ("package", "--list", "stage;other"):
        declare(bad_recipe)
        rejected()
    manifest.unlink()
    rejected()
    outside = tmpdir / "untrusted manifest.json"
    declare()
    manifest.rename(outside)
    manifest.symlink_to(outside)
    rejected()
    manifest.unlink()
    outside.rename(manifest)
    # Same little-endian magic and architecture, different executable/library kinds.
    elf_ident = b"\x7fELF\x02\x01\x01" + bytes(9)

    def elf(kind, pie=False):
        count = 2 if pie else 1
        end_headers = 64 + 56 * count
        loader = b"/lib/ld-linux-aarch64.so.1\0" if pie else b""
        size = end_headers + len(loader)
        ehdr = struct.pack("<16sHHIQQQIHHHHHH", elf_ident, kind, 183, 1, 0x1000, 64, 0, 0,
                           64, 56, count, 0, 0, 0)
        load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, size, size, 0x1000)
        interp = struct.pack("<IIQQQQQQ", 3, 4, end_headers, 0, 0, len(loader), len(loader), 1) if pie else b""
        return ehdr + load + interp + loader

    def mach(kind):
        return struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, kind, 0, 0, 0, 0)

    image = "fixture-foreign.bin"
    for platform, executables, library in (
        ("linux-aarch64", (elf(2), elf(3, pie=True)), elf(3)),
        ("macos-aarch64", (mach(2),), mach(6)),
    ):
        declare(platform=platform)
        foreign = archive.parent / ("cross-" + platform + ".zip")
        for executable in executables:
            (repo / image).write_bytes(executable)
            passed = run(platform, image=image)
            assert passed.returncode == 0, passed
            with zipfile.ZipFile(foreign) as zipped:
                assert zipped.namelist() == sorted(["bin/demo", asset]) and zipped.read("bin/demo") == executable
        before = foreign.read_bytes()
        (repo / image).write_bytes(library)
        failed = run(platform, image=image)
        assert failed.returncode != 0 and f"not a {platform} executable" in failed.stderr, failed
        assert foreign.read_bytes() == before and not list(archive.parent.glob(".package-*"))
    member = "artifacts/" + staged_name
    for binaries in (None, ("demo",)):
        declare(binaries=binaries, artifacts=[staged_name])
        successful = run(artifact=True, binary=binaries is not None)
        assert successful.returncode == 0, successful
        wanted = {asset: b"release notes\n", member: staged_data}
        if binaries is not None:
            wanted["bin/demo.exe"] = header
        with zipfile.ZipFile(archive) as zipped:
            assert zipped.namelist() == sorted(wanted) and zipped.testzip() is None
            assert {name: zipped.read(name) for name in wanted} == wanted
            for info in zipped.infolist():
                mode = 0o755 if info.filename == "bin/demo.exe" else 0o644
                assert info.create_system == 3 and (info.external_attr >> 16) & 0o777 == mode, info
        good = archive.read_bytes()
        repeated = run(artifact=True, binary=binaries is not None)
        assert repeated.returncode == 0 and archive.read_bytes() == good, repeated

    for mode in ("artifact-missing", "artifact-extra", "artifact-symlink", "artifact-hardlink", "artifact-parent-link"):
        rejected(mode=mode, callback=True, artifact=True)
    assert staged_source.read_bytes() == staged_data and staged_source.stat().st_nlink == 1

    # Malformed declarations and portable collisions must fail before the owner recipe runs.
    for entry in ({"binaries": None}, {"binaries": [], "artifacts": []}):
        declare(**entry)
        rejected()
    for invalid in (
        "not a list", ["../escape.whl"], ["/escape.whl"], ["wheels//demo.whl"], ["wheels\\demo.whl"],
        ["wheels/*.whl"], [staged_name, staged_name], ["wheels/Café.whl", "wheels/Cafe\u0301.whl"],
        ["wheels/data", "WHEELS/other.whl"], ["wheels/data", "wheels/data/child"], ["DEMO.EXE"],
        ["demo.exe/child"], ["release notes.txt"], ["release notes.txt/child"],
    ):
        declare(artifacts=invalid)
        rejected()
    # An opaque project with an exact matching declaration can use either native spelling.
    host_target = "macos-aarch64"
    declare(platform=host_target, binaries=None, artifacts=[staged_name])
    native = archive.parent / "native-macos-arm64.zip"
    host_cross = archive.parent / ("cross-" + host_target + ".zip")
    old_cross = host_cross.read_bytes()
    assert not native.exists()
    before = len(log.read_text().splitlines())
    native_args = {"mac_host": True, "artifact": True, "binary": False}
    for literal in (True, False):
        result = run("native", literal=literal, **native_args)
        assert result.returncode == 0 and result.stdout.splitlines()[-1] == "dist/packages/native-macos-arm64.zip", result
        if literal:
            native_good = native.read_bytes()
        else:
            assert native.read_bytes() == native_good
        assert host_cross.read_bytes() == old_cross
        with zipfile.ZipFile(native) as zipped:
            assert zipped.namelist() == sorted([asset, member])
            assert zipped.read(asset) == b"release notes\n" and zipped.read(member) == staged_data
    steps = [json.loads(line) for line in log.read_text().splitlines()[before:]]
    assert len(steps) == 2 and steps[0][-1] != steps[1][-1]
    assert all(not Path(step[-1]).exists() for step in steps)
    explicit = run(host_target, artifact=True, binary=False)
    assert explicit.returncode == 0 and host_cross.read_bytes() != old_cross, explicit
    cross_good = host_cross.read_bytes()
    assert native.read_bytes() == native_good and archive.read_bytes() == good
    assert not (archive.parent / "native-macos-aarch64.zip").exists()

    def refuse_native(diagnostic, mode="ok"):
        before = log.read_bytes()
        result = run("native", mode=mode, **native_args)
        assert result.returncode != 0 and diagnostic in result.stderr, result
        assert log.read_bytes() == before
        assert native.read_bytes() == native_good and host_cross.read_bytes() == cross_good
        assert archive.read_bytes() == good and not list(archive.parent.glob(".package-*"))

    # Another platform's entry cannot satisfy native even though it is valid for explicit cross.
    declare(binaries=None, artifacts=[staged_name])
    refuse_native(host_target)
    declare(platform=host_target, binaries=None, artifacts=[staged_name])

    def go_component(name):
        write(repo / name / "go.mod", f"module example.test/{name}\n\ngo 1.23\n")
        write(repo / name / "cmd/demo/main.go", "package main\nfunc main() {}\n")

    go_component("alpha")
    body = render_package("render")
    refuse_native("requires go on PATH")
    go = commands / "go"
    write(go, "#!/usr/bin/env python3\n" + textwrap.dedent("""\
        import os, sys
        from pathlib import Path
        if sys.argv[1:] == ["env", "-json", "GOOS", "GOARCH"]:
            print('{"GOOS":"darwin","GOARCH":"arm64"}')
        else:
            assert sys.argv[1:3] == ["build", "-o"] and len(sys.argv) == 5, sys.argv
            if os.environ["STAGE_MODE"] == "compile-fail":
                sys.exit("fixture compilation failed")
            output = Path(sys.argv[3])
            output.write_bytes(Path(os.environ["STAGE_SOURCE"]).read_bytes())
            output.chmod(0o700)
        """))
    go.chmod(0o755)
    refuse_native("fixture compilation failed", mode="compile-fail")
    (repo / image).write_bytes(mach(2))
    before = log.read_bytes()
    automatic = run("native", image=image, **native_args)
    assert automatic.returncode == 0 and log.read_bytes() == before, automatic
    with zipfile.ZipFile(native) as zipped:
        assert zipped.namelist() == sorted([asset, "bin/demo"]) and zipped.read("bin/demo") == mach(2)
    assert host_cross.read_bytes() == cross_good and archive.read_bytes() == good
    native_good = native.read_bytes()
    go_component("bravo")
    body = render_package("render")
    refuse_native("ambiguous dist output")
    declare()
    tool.unlink()
    rejected()


def assert_native_packages(script: Path, tmpdir: Path) -> None:
    """Build, extract, and run opt-in archives using actual native toolchains."""
    tools = ("bash", "cargo", "go", "just", "unzip")
    missing = [tool for tool in tools if not shutil.which(tool)]
    assert not missing, "native package smoke requires " + ", ".join(missing)
    runtime = tmpdir / "package-smoke-runtime"
    runtime.mkdir(mode=0o700)
    env = dict(os.environ)
    for var in ("CARGO_BUILD_TARGET", "GOOS", "GOARCH", "GOWORK", "RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        env.pop(var, None)
    env.update(JUST_TEMPDIR=str(runtime), XDG_RUNTIME_DIR=str(runtime), CARGO_NET_OFFLINE="true",
               CARGO_HOME=str(tmpdir / "package-cargo-home"), GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off",
               GOENV="off", GOCACHE=str(tmpdir / "package-go-cache"), GOPATH=str(tmpdir / "package-go-path"),
               GOFLAGS="-p=2 -trimpath -buildvcs=false", CGO_ENABLED="0")
    suffix = ".exe" if os.name == "nt" else ""
    bins = ("atlas", "beacon")
    for language in ("go", "rust"):
        repo = tmpdir / f"package {language} with spaces"

        def run(*argv, check=True, **extra_env):
            return subprocess.run(argv, cwd=repo, env={**env, **extra_env}, text=True,
                                  capture_output=True, check=check, timeout=120)

        def construct(name, marker):
            path = repo / (f"cmd/{name}/main.go" if language == "go" else f"crates/{name}/src/main.rs")
            if language == "go":
                write(path, f'package main\nimport "fmt"\nfunc main() {{fmt.Println("{name} {marker}")}}\n')
            else:
                write(path, f'fn main() {{ println!("{name} {marker}"); }}\n')
            return path

        if language == "go":
            write(repo / "go.mod", "module example.test/archive\n\ngo 1.23\n")
        else:
            write(repo / "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\nresolver = "2"\n')
            for name in bins:
                write(repo / f"crates/{name}/Cargo.toml", f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n')
        for name in bins:
            construct(name, "first build")
        cargo_cache = repo / "dist/other-platform/custom target"
        preserved = [cargo_cache / "keep.txt", repo / "dist/packages/previous.zip", repo / ".local/test-state",
                     repo / "dist/atlas", repo / "assets/undeclared.dat", repo / ".git/private"]
        for path in preserved:
            write(path, "not part of packaging\n")
        command = (str(repo), "--architecture", "general", "--ci-mode", "none", "--no-release-overlay")
        result = run_json(script, "update", *command, "--native-package", env=env)
        assert result["selected"]["native_package"]
        assert not (repo / ".github/workflows").exists()

        def package(target="target=native", check=True):
            return run("just", "package", target, check=check, CARGO_TARGET_DIR=str(cargo_cache),
                       CARGO_BUILD_BUILD_DIR=str(cargo_cache / "build"))

        first = package()
        archive = repo / first.stdout.splitlines()[-1]
        assert archive.parent == repo / "dist/packages" and re.fullmatch(r"native-(linux|macos|windows)-(x86_64|aarch64|arm64)\.zip", archive.name)
        expected = ["bin/" + name + suffix for name in bins]

        def run_install(marker, install):
            with zipfile.ZipFile(archive) as zipped:
                assert zipped.namelist() == expected and zipped.testzip() is None
                assert all(info.create_system == 3 and (info.external_attr >> 16) & 0o777 == 0o755 for info in zipped.infolist())
            extracted = tmpdir / f"extracted {language} {install}"
            run("unzip", "-q", archive, "-d", extracted)
            for name in bins:
                result = run(extracted / "bin" / (name + suffix))
                assert result.stdout.strip() == f"{name} {marker}", result

        run_install("first build", "first")
        first_bytes = archive.read_bytes()
        regenerated = run_json(script, "update", *command, env=env)
        assert regenerated["selected"]["native_package"] and archive.read_bytes() == first_bytes
        for name in bins:
            construct(name, "updated build")
        assert package("native").stdout.splitlines()[-1] == first.stdout.splitlines()[-1]
        run_install("updated build", "updated")
        updated = archive.read_bytes()
        assert updated != first_bytes
        assert all(path.read_text() == "not part of packaging\n" for path in preserved)
        assert sorted(cargo_cache.iterdir()) == [cargo_cache / "keep.txt"]

        result = package("target=non-native-example", check=False)
        assert result.returncode and "unsupported package target" in result.stderr and archive.read_bytes() == updated
        if language == "go":
            foreign_os = "linux" if sys.platform == "win32" else "windows"
            result = run("just", "package", "target=native", check=False, GOOS=foreign_os)
            assert result.returncode and "configured for a non-native target" in result.stderr and archive.read_bytes() == updated
        if os.name != "nt":
            saved_dir = repo / "saved packages"
            archive.parent.rename(saved_dir)
            archive.parent.symlink_to(saved_dir, target_is_directory=True)
            result = package(check=False)
            assert result.returncode and "not a plain directory" in result.stderr and archive.read_bytes() == updated
            archive.parent.unlink()
            saved_dir.rename(archive.parent)
        write(construct("beacon", "unpublished"), "no compiler can parse this!\n")
        result = package(check=False)
        assert result.returncode and archive.read_bytes() == updated
        assert not list(archive.parent.glob(".package-*"))
        archive.write_bytes(b"unmanaged output at the same name")
        result = package(check=False)
        assert result.returncode and "unmanaged archive" in result.stderr and archive.read_bytes() == b"unmanaged output at the same name"
        archive.write_bytes(updated)
        disabled = run_json(script, "update", *command, "--no-native-package", env=env)
        assert not disabled["selected"]["native_package"] and "package $target" not in (repo / "justfile").read_text()
        assert archive.read_bytes() == updated


    for architecture in ("local-dist", "committed-dist", "general", "cross-os-dist"):
        repo = tmpdir / f"native-package-reservation-{architecture}"
        write(repo / "go.mod", "module example.test/packages\n\ngo 1.23\n")
        write(repo / "cmd/packages/main.go", 'package main\nimport "fmt"\nfunc main() {fmt.Println("packages CLI")}\n')
        run_json(script, "update", str(repo), "--native-package", "--architecture", architecture,
                 "--ci-mode", "none", "--no-release-overlay", env=env)
        if architecture in {"local-dist", "committed-dist"}:
            result = run("just", "package", "target=native", check=False)
            assert result.returncode and "reserves dist/packages" in result.stderr, result
            assert not (repo / "dist").exists() and not (repo / ".local/harness/build").exists()
            run("just", "dist")
            binary = repo / "dist" / ("packages" + suffix)
            assert run(binary).stdout.strip() == "packages CLI"
            original = binary.read_bytes()
            assert run("just", "package", "target=native", check=False).returncode
            assert binary.read_bytes() == original
        else:
            result = run("just", "package", "target=native")
            archive = repo / result.stdout.splitlines()[-1]
            with zipfile.ZipFile(archive) as zipped:
                assert zipped.namelist() == ["bin/packages" + suffix]
            if architecture == "cross-os-dist":
                run("just", "dist")
                platform_dist = repo / run("just", "--evaluate", "dist_dir").stdout.strip()
                assert run(platform_dist / ("packages" + suffix)).stdout.strip() == "packages CLI"
                run("just", "clean-dist")
                assert not platform_dist.exists() and archive.is_file()

    # Native Linux can represent both spellings, the archive must not.
    if sys.platform == "linux":
        repo = tmpdir / "native-package-aliases"
        for binary in ("Tool", "tool"):
            write(repo / "cmd" / binary / "main.go", "package main\nfunc main() {}\n")
        write(repo / "go.mod", "module example.test/alias\n\ngo 1.23\n")
        run_json(script, "update", str(repo), "--native-package", "--architecture", "general", "--ci-mode", "none", "--no-release-overlay", env=env)
        rejection = run("just", "package", "target=native", check=False)
        assert rejection.returncode and "archive executable names alias" in rejection.stderr, rejection
        assert not (repo / "dist").exists()


    # This fixture needs its runtime file, not a statically baked-in fallback.
    repo = tmpdir / "native package with runtime file"
    member = "share/app/banner note.txt"
    asset = repo / member
    write(repo / "go.mod", "module example.test/with-runtime\n\ngo 1.23\n")
    write(repo / "cmd/demo/main.go", '''package main
import ("fmt"; "os"; "path/filepath")
func main() {
  exe, err := os.Executable(); if err != nil { panic(err) }
  data, err := os.ReadFile(filepath.Join(filepath.Dir(exe), "..", "share", "app", "banner note.txt")); if err != nil { panic(err) }
  fmt.Print(string(data))
}
''')
    write(asset, "first payload\n")
    asset.chmod(0o755)
    write(repo / "share/app/undeclared.txt", "private fixture that must not be included\n")
    run_json(script, "update", str(repo), "--native-package", "--package-file", member,
             "--architecture", "general", "--ci-mode", "none", "--no-release-overlay", env=env)
    first = run("just", "package", "target=native")
    archive = repo / first.stdout.splitlines()[-1]
    before = archive.read_bytes()
    write(asset, "updated payload from the repo\n")
    assert run("just", "package", "target=native").stdout.splitlines()[-1] == first.stdout.splitlines()[-1]
    good = archive.read_bytes()
    assert good != before
    executable_member = "bin/demo" + suffix
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.namelist() == [executable_member, member] and zipped.testzip() is None
        assert (zipped.getinfo(executable_member).external_attr >> 16) & 0o777 == 0o755
        assert (zipped.getinfo(member).external_attr >> 16) & 0o777 == 0o644
    extracted = tmpdir / "asset archive clean extraction"
    run("unzip", "-q", archive, "-d", extracted)
    app = extracted / executable_member
    assert subprocess.run([app], cwd=extracted, capture_output=True, check=True, text=True).stdout == "updated payload from the repo\n"
    (extracted / member).unlink()
    bare = subprocess.run([app], cwd=extracted, capture_output=True, check=False, text=True)
    assert bare.returncode and "banner note.txt" in bare.stderr, bare

    def rejected_asset(message):
        failed = run("just", "package", "target=native", check=False)
        assert failed.returncode and message in failed.stderr, failed
        assert archive.read_bytes() == good and not list(archive.parent.glob(".package-*"))

    outside = tmpdir / "not in the project"
    asset.rename(outside)
    rejected_asset("No such file")
    asset.mkdir()
    rejected_asset("not a plain file")
    asset.rmdir()
    if os.name != "nt":
        asset.symlink_to(outside)
        rejected_asset("not a plain file")
        asset.unlink()
        os.link(outside, asset)
        rejected_asset("standalone file")
        asset.unlink()
    outside.rename(asset)
    if os.name != "nt":
        original_parent = asset.parent
        linked_tree = tmpdir / "outside asset parent"
        original_parent.rename(linked_tree)
        original_parent.symlink_to(linked_tree, target_is_directory=True)
        rejected_asset("not a plain directory")
        original_parent.unlink()
        linked_tree.rename(original_parent)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test the project_harness generator.")
    parser.add_argument("--skill-root", required=True)
    parser.add_argument("--native-rust-dist", action="store_true", help="Also run offline Rust builds through generated Just and release recipes (requires Cargo, rustc, Bash and Just).")
    parser.add_argument("--native-package-smoke", action="store_true", help="Build, extract and run native Go and Rust ZIPs (requires the native toolchains and unzip).")
    parser.add_argument("--cross-package-only", action="store_true", help="Exercise the explicit cross-package contract with local stand-ins; no Just or compiler required.")
    args = parser.parse_args(argv)
    if args.cross_package_only and (args.native_rust_dist or args.native_package_smoke):
        parser.error("--cross-package-only cannot be combined with native build tests")

    skill_root = Path(args.skill_root).resolve()
    script = skill_root / "scripts" / "project_harness.py"
    if not script.exists():
        raise SystemExit("missing project_harness.py")

    with tempfile.TemporaryDirectory(prefix="project-harness-smoke-") as tmp:
        tmpdir = Path(tmp)
        if args.cross_package_only:
            assert_declared_cross_package(script, tmpdir)
            print("project_harness cross-package contract passed")
            return 0

        # 1) no-example repo -> placeholder harness, CI none
        repo1 = tmpdir / "generic"
        repo1.mkdir()
        write(repo1 / "README.md", "# generic\n")
        detected1 = run_json(script, "detect", str(repo1))
        assert detected1["selection_defaults"]["ci_mode"] == "none", detected1
        render1 = run_json(script, "render", str(repo1))
        just1 = (repo1 / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        assert "# Show the recipe catalog and short descriptions" in just1, just1
        assert "# Install dependencies, tooling, and local prerequisites for normal development" in just1, just1
        assert "No native build surface was detected" in just1
        assert "ci.yml" not in render1["candidates"], render1
        assert ".gitattributes" in render1["candidates"], render1
        gitattributes1 = (repo1 / ".local" / "harness" / "render" / ".gitattributes").read_text(encoding="utf-8")
        assert "# BEGIN project-harness managed gitattributes" in gitattributes1, gitattributes1
        assert "* text=auto eol=lf" in gitattributes1, gitattributes1
        assert "*.rs text eol=lf" in gitattributes1, gitattributes1
        assert "*.png binary" in gitattributes1, gitattributes1
        if shutil.which("just"):
            list1 = assert_just_parses(repo1 / ".local" / "harness" / "render" / "justfile")
            assert re.search(r"default\s+# Show the recipe catalog and short descriptions", list1), list1
            assert re.search(r"bootstrap\s+# Install dependencies, tooling, and local prerequisites for normal development", list1), list1

        # 2) single-package Node repo -> just CI with bootstrap and direct execution surfaces
        repo2 = tmpdir / "node"
        repo2.mkdir()
        write(repo2 / "package.json", json.dumps({
            "name": "node-app",
            "packageManager": "pnpm@10",
            "scripts": {
                "build": "node build.js",
                "test": "node test.js",
                "lint": "node lint.js"
            }
        }, indent=2) + "\n")
        write(repo2 / "pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
        render2 = run_json(script, "render", str(repo2))
        assert "ci.yml" in render2["candidates"], render2
        ci2 = (repo2 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "extractions/setup-just@v3" in ci2, ci2
        assert "just bootstrap" in ci2, ci2
        assert "actions/setup-node@v6" in ci2, ci2
        assert "fetch-depth: 1" in ci2, ci2
        assert "cache: 'pnpm'" in ci2, ci2
        assert "cache-dependency-path: pnpm-lock.yaml" in ci2, ci2
        bootstrap2 = run_cmd(script, "bootstrap", str(repo2), "--dry-run")
        assert bootstrap2.stdout.strip() == "pnpm install --frozen-lockfile", bootstrap2.stdout
        run2 = run_cmd(script, "run", str(repo2), "test", "--dry-run")
        assert run2.stdout.strip() == "pnpm run test --if-present", run2.stdout
        doctor2 = run_json(script, "doctor", str(repo2), "--pretty")
        assert doctor2["tool_status"].get("pnpm") is not None, doctor2

        # 3) monorepo -> component-prefixed recipes
        repo3 = tmpdir / "mono"
        repo3.mkdir()
        write(repo3 / "backend" / "Cargo.toml", "[package]\nname = 'backend'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'backend'\npath = 'src/main.rs'\n")
        write(repo3 / "backend" / "src" / "main.rs", "fn main() {}\n")
        write(repo3 / "frontend" / "package.json", json.dumps({
            "name": "frontend",
            "scripts": {"build": "vite build", "test": "vitest run", "lint": "eslint ."},
            "devDependencies": {"vite": "1.0.0", "vitest": "1.0.0", "eslint": "1.0.0"}
        }, indent=2) + "\n")
        write(repo3 / "frontend" / "package-lock.json", "{}\n")
        render3 = run_json(script, "render", str(repo3))
        just3 = (repo3 / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        assert "backend-build" in just3, just3
        assert "frontend-test" in just3, just3
        assert "# Compile only backend in the default build profile" in just3, just3
        assert "# Run automated tests only for frontend" in just3, just3
        assert "ci.yml" in render3["candidates"], render3
        ci3 = (repo3 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "fetch-depth: 1" in ci3, ci3
        assert "cache-dependency-path: frontend/package-lock.json" in ci3, ci3
        assert "dtolnay/rust-toolchain@stable" in ci3, ci3
        assert "Swatinem/rust-cache@v2" in ci3, ci3
        assert render3["selected"]["ci_layout"] == "single", render3
        assert "  ci:\n" in ci3, ci3
        assert "  lint:\n" not in ci3, ci3
        render3_split = run_json(script, "render", str(repo3), "--ci-layout", "split")
        ci3_split = (repo3 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3_split["selected"]["ci_layout"] == "split", render3_split
        assert "  ci:\n" not in ci3_split, ci3_split
        assert "  lint:\n" in ci3_split, ci3_split
        assert "    name: lint" in ci3_split, ci3_split
        assert "  test:\n" in ci3_split, ci3_split
        assert "    name: test" in ci3_split, ci3_split
        assert "  build:\n" in ci3_split, ci3_split
        assert "    name: build" in ci3_split, ci3_split
        render3_split_detect = run_json(
            script,
            "render",
            str(repo3),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3_split_detect = (repo3 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3_split_detect["selected"]["change_detection"] == "git-diff", render3_split_detect
        assert "  detect-changes:\n" in ci3_split_detect, ci3_split_detect
        assert "    name: detect changes" in ci3_split_detect, ci3_split_detect
        assert "build_changed: ${{ steps.detect.outputs.build_changed }}" in ci3_split_detect, ci3_split_detect
        assert "    needs: detect-changes" in ci3_split_detect, ci3_split_detect
        assert "    if: needs.detect-changes.outputs.build_changed == 'true'" in ci3_split_detect, ci3_split_detect
        assert "github.event.pull_request.head.sha" not in ci3_split_detect, ci3_split_detect
        assert '".github/workflows/**"' in ci3_split_detect, ci3_split_detect
        assert '".cargo/config.toml"' in ci3_split_detect, ci3_split_detect
        assert '"backend/.cargo/config.toml"' in ci3_split_detect, ci3_split_detect
        assert '"backend/src/**"' in ci3_split_detect, ci3_split_detect
        assert '"frontend/src/**"' in ci3_split_detect, ci3_split_detect
        assert '"frontend/lib/**"' in ci3_split_detect, ci3_split_detect
        render3_single = run_json(script, "render", str(repo3), "--ci-layout", "single")
        ci3_single = (repo3 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3_single["selected"]["ci_layout"] == "single", render3_single
        assert "  ci:\n" in ci3_single, ci3_single
        assert "  lint:\n" not in ci3_single, ci3_single
        render3_paths = run_json(script, "render", str(repo3), "--ci-paths", "components")
        assert render3_paths["selected"]["ci_paths"] == "components", render3_paths
        ci3_paths = (repo3 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "    paths:\n" in ci3_paths, ci3_paths
        assert "      - 'backend/**'" in ci3_paths, ci3_paths
        assert "      - 'frontend/**'" in ci3_paths, ci3_paths

        repo3b = tmpdir / "components-only"
        repo3b.mkdir()
        write(repo3b / "backend" / "Cargo.toml", "[package]\nname = 'backend'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3b / "backend" / "src" / "lib.rs", "pub fn ok() {}\n")
        write(repo3b / "frontend" / "package.json", json.dumps({
            "name": "frontend",
            "scripts": {"build": "vite build", "test": "vitest run", "lint": "eslint ."},
            "devDependencies": {"vite": "1.0.0", "vitest": "1.0.0", "eslint": "1.0.0"}
        }, indent=2) + "\n")
        write(repo3b / "frontend" / "package-lock.json", "{}\n")
        render3b_paths = run_json(script, "render", str(repo3b), "--ci-mode", "direct", "--ci-paths", "components")
        ci3b_paths = (repo3b / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "    paths:\n" in ci3b_paths, ci3b_paths
        assert "      - 'backend/**'" in ci3b_paths, ci3b_paths
        assert "      - 'frontend/**'" in ci3b_paths, ci3b_paths
        assert "ci.yml" in render3b_paths["candidates"], render3b_paths
        assert "(cd 'backend' && cargo test)" in ci3b_paths, ci3b_paths
        assert "(cd 'frontend' && npm ci)" in ci3b_paths, ci3b_paths
        assert "\n          cd 'backend' && cargo test " not in ci3b_paths, ci3b_paths

        repo3d = tmpdir / "rust-bins"
        repo3d.mkdir()
        write(repo3d / "cli-a" / "Cargo.toml", "[package]\nname = 'cli-a'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'cli-a'\npath = 'src/main.rs'\n")
        write(repo3d / "cli-a" / "src" / "main.rs", "fn main() {}\n")
        write(repo3d / "cli-b" / "Cargo.toml", "[package]\nname = 'cli-b'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'cli-b'\npath = 'src/main.rs'\n")
        write(repo3d / "cli-b" / "src" / "main.rs", "fn main() {}\n")
        render3d = run_json(script, "render", str(repo3d), "--architecture", "cross-os-dist")
        release3d = (repo3d / ".local" / "harness" / "render" / "release-cross-os.yml").read_text(encoding="utf-8")
        assert "release-cross-os.yml" in render3d["candidates"], render3d
        assert '[["cli-a","cli-a",["cli-a"]],["cli-b","cli-b",["cli-b"]]]' in release3d, release3d
        assert release3d.count("actions/setup-python@v6") == 1, release3d
        assert release3d.index("actions/setup-python@v6") < release3d.index("Stage dist directory"), release3d
        assert "--message-format=json-render-diagnostics" in release3d and "target/release" not in release3d, release3d
        ci3d = (repo3d / ".local/harness/render/ci.yml").read_text(encoding="utf-8")
        assert "actions/setup-python@v6" not in ci3d, ci3d

        repo3h = tmpdir / "js-lib-layout"
        repo3h.mkdir()
        write(repo3h / "package.json", json.dumps({
            "name": "lib-layout",
            "scripts": {"build": "node build.js", "test": "node test.js", "lint": "node lint.js"}
        }, indent=2) + "\n")
        write(repo3h / "package-lock.json", "{}\n")
        write(repo3h / "lib" / "index.js", "module.exports = {};\n")
        write(repo3h / "index.html", "<!doctype html><html></html>\n")
        write(repo3h / "public" / "logo.svg", "<svg></svg>\n")
        render3h = run_json(
            script,
            "render",
            str(repo3h),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3h = (repo3h / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3h["selected"]["change_detection"] == "git-diff", render3h
        assert '"index.html"' in ci3h, ci3h
        assert '"public/**"' in ci3h, ci3h
        assert '"lib/**"' in ci3h, ci3h
        assert '"*.js"' in ci3h, ci3h
        assert "line.strip()[2:] if line.strip().startswith('./') else line.strip()" in ci3h, ci3h

        repo3h_workspace = tmpdir / "js-workspace-detect"
        repo3h_workspace.mkdir()
        write(repo3h_workspace / "package.json", json.dumps({
            "name": "workspace-root",
            "private": True,
            "workspaces": ["packages/shared"],
            "scripts": {"build": "node build.js", "test": "node test.js", "lint": "node lint.js"}
        }, indent=2) + "\n")
        write(repo3h_workspace / "package-lock.json", "{}\n")
        write(repo3h_workspace / "packages" / "shared" / "package.json", json.dumps({
            "name": "@demo/shared",
            "version": "1.0.0"
        }, indent=2) + "\n")
        render3h_workspace = run_json(
            script,
            "render",
            str(repo3h_workspace),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3h_workspace = (repo3h_workspace / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3h_workspace["selected"]["change_detection"] == "git-diff", render3h_workspace
        assert "  detect-changes:\n" in ci3h_workspace, ci3h_workspace
        assert '"packages/shared/**"' in ci3h_workspace, ci3h_workspace

        repo3i = tmpdir / "zig-root"
        repo3i.mkdir()
        write(repo3i / "build.zig", "pub fn build(_: *std.Build) void {}\n")
        write(repo3i / "src" / "main.zig", "pub fn main() void {}\n")
        render3i = run_json(
            script,
            "render",
            str(repo3i),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3i = (repo3i / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3i["selected"]["change_detection"] == "git-diff", render3i
        assert '"build.zig"' in ci3i, ci3i
        assert '"src/**"' in ci3i, ci3i

        repo3j = tmpdir / "ruby-root"
        repo3j.mkdir()
        write(repo3j / "Gemfile", "source 'https://rubygems.org'\n")
        write(repo3j / "Rakefile", "task default: :spec\n")
        write(repo3j / "lib" / "tool.rb", "module Tool\nend\n")
        render3j = run_json(
            script,
            "render",
            str(repo3j),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3j = (repo3j / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3j["selected"]["change_detection"] == "git-diff", render3j
        assert '"Gemfile"' in ci3j, ci3j
        assert '"lib/**"' in ci3j, ci3j
        assert '"spec/**"' in ci3j, ci3j

        repo3k = tmpdir / "elixir-root"
        repo3k.mkdir()
        write(repo3k / "mix.exs", "defmodule Demo.MixProject do\nend\n")
        write(repo3k / "lib" / "demo.ex", "defmodule Demo do\nend\n")
        write(repo3k / "config" / "config.exs", "import Config\n")
        render3k = run_json(
            script,
            "render",
            str(repo3k),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3k = (repo3k / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3k["selected"]["change_detection"] == "git-diff", render3k
        assert '"mix.exs"' in ci3k, ci3k
        assert '"lib/**"' in ci3k, ci3k
        assert '"config/**"' in ci3k, ci3k

        repo3l = tmpdir / "dotnet-root-layout"
        repo3l.mkdir()
        write(repo3l / "app.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><OutputType>Exe</OutputType></PropertyGroup></Project>\n")
        write(repo3l / "Program.cs", "Console.WriteLine(\"ok\");\n")
        render3l = run_json(
            script,
            "render",
            str(repo3l),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3l = (repo3l / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3l["selected"]["change_detection"] == "git-diff", render3l
        assert '"*.csproj"' in ci3l, ci3l
        assert '"global.json"' in ci3l, ci3l
        assert '"*.cs"' in ci3l, ci3l
        assert '"Properties/**"' in ci3l, ci3l

        repo3m = tmpdir / "cmake-root-layout"
        repo3m.mkdir()
        write(repo3m / "CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\nproject(demo)\nadd_executable(demo main.cpp)\n")
        write(repo3m / "main.cpp", "int main() { return 0; }\n")
        render3m = run_json(
            script,
            "render",
            str(repo3m),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3m = (repo3m / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3m["selected"]["change_detection"] == "git-diff", render3m
        assert '"CMakeLists.txt"' in ci3m, ci3m
        assert '"*.cpp"' in ci3m, ci3m
        assert '"**"' in ci3m, ci3m

        repo3n = tmpdir / "go-workspace-detect"
        repo3n.mkdir()
        write(repo3n / "go.work", "go 1.23.0\nuse ./svc\n")
        write(repo3n / "svc" / "go.mod", "module example.com/svc\n\ngo 1.23.0\n")
        write(repo3n / "svc" / "main.go", "package main\nfunc main() {}\n")
        render3n = run_json(
            script,
            "render",
            str(repo3n),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3n = (repo3n / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3n["selected"]["change_detection"] == "git-diff", render3n
        assert '"go.work"' in ci3n, ci3n
        assert '"go.work.sum"' in ci3n, ci3n

        repo3o = tmpdir / "gradle-wrapper-detect"
        repo3o.mkdir()
        write(repo3o / "build.gradle.kts", "plugins {}\n")
        write(repo3o / "settings.gradle.kts", "rootProject.name = \"demo\"\n")
        write(repo3o / "gradle" / "wrapper" / "gradle-wrapper.properties", "distributionUrl=https\\://services.gradle.org/distributions/gradle-latest-bin.zip\n")
        write(repo3o / "gradle" / "libs.versions.toml", "[versions]\n")
        render3o = run_json(
            script,
            "render",
            str(repo3o),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci3o = (repo3o / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render3o["selected"]["change_detection"] == "git-diff", render3o
        assert '"gradle/**"' in ci3o, ci3o
        assert '"gradlew"' in ci3o, ci3o
        assert '"gradlew.bat"' in ci3o, ci3o

        repo3c = tmpdir / "root-workspace"
        repo3c.mkdir()
        write(repo3c / "Cargo.toml", "[workspace]\nmembers = ['backend']\n")
        write(repo3c / "backend" / "Cargo.toml", "[package]\nname = 'backend'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3c / "backend" / "src" / "lib.rs", "pub fn ok() {}\n")
        render3c_paths = run_json(script, "render", str(repo3c), "--ci-mode", "direct", "--ci-paths", "components")
        ci3c_paths = (repo3c / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert any("root-level components or workspace manifests" in warning for warning in render3c_paths["warnings"]), render3c_paths
        assert "    paths:\n" not in ci3c_paths, ci3c_paths
        assert "dtolnay/rust-toolchain@stable" in ci3c_paths, ci3c_paths
        assert "Swatinem/rust-cache@v2" in ci3c_paths, ci3c_paths
        assert ci3c_paths.count("cargo fetch") == 1, ci3c_paths
        assert "cargo fmt --all --check" in ci3c_paths, ci3c_paths
        assert "cargo clippy --workspace --all-targets -- -D warnings" in ci3c_paths, ci3c_paths
        assert "cd 'backend' && cargo test" not in ci3c_paths, ci3c_paths

        repo3c_root_glob = tmpdir / "root-workspace-glob"
        repo3c_root_glob.mkdir()
        write(repo3c_root_glob / "Cargo.toml", "[workspace]\nmembers = ['crates/*']\n")
        write(repo3c_root_glob / "crates" / "core" / "Cargo.toml", "[package]\nname = 'core'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3c_root_glob / "crates" / "core" / "src" / "lib.rs", "pub fn ok() {}\n")
        render3c_root_glob = run_json(script, "render", str(repo3c_root_glob), "--ci-mode", "direct")
        ci3c_root_glob = (repo3c_root_glob / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "ci.yml" in render3c_root_glob["candidates"], render3c_root_glob
        assert ci3c_root_glob.count("cargo fetch") == 1, ci3c_root_glob
        assert "cargo fmt --all --check" in ci3c_root_glob, ci3c_root_glob
        assert "cargo clippy --workspace --all-targets -- -D warnings" in ci3c_root_glob, ci3c_root_glob
        assert "cd 'crates/core' && cargo test" not in ci3c_root_glob, ci3c_root_glob

        repo3c_nested = tmpdir / "nested-rust-workspace"
        repo3c_nested.mkdir()
        write(repo3c_nested / "tools" / "rust" / "Cargo.toml", "[workspace]\nmembers = ['crates/*']\n[workspace.package]\nrust-version = '1.88.0'\n")
        write(repo3c_nested / "tools" / "rust" / "crates" / "core" / "Cargo.toml", "[package]\nname = 'core'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3c_nested / "tools" / "rust" / "crates" / "core" / "src" / "lib.rs", "pub fn ok() {}\n")
        render3c_nested = run_json(script, "render", str(repo3c_nested), "--ci-mode", "direct")
        ci3c_nested = (repo3c_nested / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "ci.yml" in render3c_nested["candidates"], render3c_nested
        assert "dtolnay/rust-toolchain@1.88.0" in ci3c_nested, ci3c_nested
        assert "Swatinem/rust-cache@v2\n        with:\n          workspaces: tools/rust" in ci3c_nested, ci3c_nested
        assert ci3c_nested.count("cargo fetch") == 1, ci3c_nested
        assert "(cd 'tools/rust' && cargo fmt --all --check)" in ci3c_nested, ci3c_nested
        assert "(cd 'tools/rust' && cargo clippy --workspace --all-targets -- -D warnings)" in ci3c_nested, ci3c_nested
        assert "cd 'tools/rust/crates/core' && cargo test" not in ci3c_nested, ci3c_nested

        repo3c_mixed = tmpdir / "workspace-plus-independent"
        repo3c_mixed.mkdir()
        write(repo3c_mixed / "tools" / "rust" / "Cargo.toml", "[workspace]\nmembers = ['crates/*']\n")
        write(repo3c_mixed / "tools" / "rust" / "crates" / "core" / "Cargo.toml", "[package]\nname = 'core'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3c_mixed / "tools" / "rust" / "crates" / "core" / "src" / "lib.rs", "pub fn ok() {}\n")
        write(repo3c_mixed / "app" / "package.json", json.dumps({
            "name": "app",
            "scripts": {"test": "node test.js", "lint": "node lint.js"}
        }, indent=2) + "\n")
        write(repo3c_mixed / "app" / "package-lock.json", "{}\n")
        render3c_mixed = run_json(script, "render", str(repo3c_mixed), "--ci-mode", "direct")
        ci3c_mixed = (repo3c_mixed / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        just3c_mixed = (repo3c_mixed / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        assert "ci.yml" in render3c_mixed["candidates"], render3c_mixed
        assert ci3c_mixed.count("cargo fetch") == 1, ci3c_mixed
        assert "cd 'tools/rust/crates/core' && cargo test" not in ci3c_mixed, ci3c_mixed
        assert "(cd 'app' && npm run test --if-present)" in ci3c_mixed, ci3c_mixed
        assert "tools-rust-crates-core-test" in just3c_mixed, just3c_mixed

        repo3c_extra = tmpdir / "direct-extra-ci"
        repo3c_extra.mkdir()
        write(repo3c_extra / "Cargo.toml", "[workspace]\nmembers = ['crates/core']\n")
        write(repo3c_extra / "crates" / "core" / "Cargo.toml", "[package]\nname = 'core'\nversion = '0.1.0'\nedition = '2021'\n")
        write(repo3c_extra / "crates" / "core" / "src" / "lib.rs", "pub fn ok() {}\n")
        render3c_extra = run_json(
            script,
            "render",
            str(repo3c_extra),
            "--ci-mode",
            "direct",
            "--ci-extra-command",
            "cargo run -p acceptance --bin acceptance",
        )
        ci3c_extra = (repo3c_extra / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        state3c_extra = json.loads((repo3c_extra / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        assert "ci.yml" in render3c_extra["candidates"], render3c_extra
        assert "      - name: Extra verification" in ci3c_extra, ci3c_extra
        assert ci3c_extra.index("cargo test --workspace") < ci3c_extra.index("cargo run -p acceptance --bin acceptance"), ci3c_extra
        assert state3c_extra["selected"]["ci_extra_commands"] == ["cargo run -p acceptance --bin acceptance"], state3c_extra

        repo3e = tmpdir / "guided-components"
        repo3e.mkdir()
        write(repo3e / "app" / "package.json", json.dumps({
            "name": "app",
            "scripts": {"test": "node test.js", "lint": "node lint.js"}
        }, indent=2) + "\n")
        write(repo3e / "app" / "package-lock.json", "{\n}\n")
        write(repo3e / "tools" / "internal" / "helper" / "package.json", json.dumps({
            "name": "helper"
        }, indent=2) + "\n")
        render3e = run_json(script, "render", str(repo3e))
        just3e = (repo3e / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        state3e = json.loads((repo3e / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        helper3e = next(component for component in state3e["detected"]["components"] if component["path"] == "tools/internal/helper")
        app3e = next(component for component in state3e["detected"]["components"] if component["path"] == "app")
        assert app3e["promotion"] == "promoted", state3e
        assert app3e["runnable_surface"] is True, state3e
        assert helper3e["promotion"] == "candidate", state3e
        assert helper3e["runnable_surface"] is False, state3e
        assert "(cd 'app' && npm run test --if-present -- {{args}})" in just3e, just3e
        assert "tools-internal-helper-test" not in just3e, just3e
        assert "hooks-install" not in just3e, just3e
        assert "ci.yml" in render3e["candidates"], render3e
        ci3e = (repo3e / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "cache-dependency-path: app/package-lock.json" in ci3e, ci3e
        assert "tools/internal/helper" not in ci3e, ci3e
        assert any("tools/internal/helper" in note for note in state3e["notes"]), state3e

        repo3f = tmpdir / "weak-manifest-only"
        repo3f.mkdir()
        write(repo3f / "tools" / "helper" / "package.json", json.dumps({
            "name": "helper"
        }, indent=2) + "\n")
        render3f = run_json(script, "render", str(repo3f))
        just3f = (repo3f / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        state3f = json.loads((repo3f / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        helper3f = next(component for component in state3f["detected"]["components"] if component["path"] == "tools/helper")
        assert helper3f["promotion"] == "candidate", state3f
        assert helper3f["runnable_surface"] is False, state3f
        assert "No native build surface was detected" in just3f, just3f
        assert "tools-helper-test" not in just3f, just3f
        assert "ci.yml" not in render3f["candidates"], render3f

        repo3g = tmpdir / "cross-language-candidate"
        repo3g.mkdir()
        write(repo3g / "app" / "package.json", json.dumps({
            "name": "app",
            "scripts": {"test": "node test.js", "lint": "node lint.js"}
        }, indent=2) + "\n")
        write(repo3g / "app" / "package-lock.json", "{\n}\n")
        write(repo3g / "tools" / "helper" / "pyproject.toml", "[build-system]\nrequires = ['setuptools']\nbuild-backend = 'setuptools.build_meta'\n")
        render3g = run_json(script, "render", str(repo3g))
        state3g = json.loads((repo3g / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        helper3g = next(component for component in state3g["detected"]["components"] if component["path"] == "tools/helper")
        assert render3g["selected"]["ci_mode"] == "just", render3g
        assert helper3g["promotion"] == "candidate", state3g
        ci3g = (repo3g / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "actions/setup-node@v6" in ci3g, ci3g
        assert "actions/setup-python@v6" not in ci3g, ci3g

        # 4) dist renders keep justfiles parseable and clear stale candidates between runs
        repo4 = tmpdir / "dist-renders"
        repo4.mkdir()
        write(repo4 / "Cargo.toml", "[package]\nname = 'tool'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'tool'\npath = 'src/main.rs'\n")
        write(repo4 / "src" / "main.rs", "fn main() {}\n")
        for architecture in ("local-dist", "committed-dist", "cross-os-dist"):
            render4 = run_json(script, "render", str(repo4), "--architecture", architecture, "--dist-storage", "git-lfs")
            just4 = repo4 / ".local" / "harness" / "render" / "justfile"
            just4_text = just4.read_text(encoding="utf-8")
            assert "# Compile release outputs and stage them into dist/ for local packaging" in just4_text, just4_text
            assert "# Internal helper that builds and stages current release outputs\n[private]\n_stage:" in just4_text, just4_text
            if architecture in {"committed-dist", "cross-os-dist"}:
                assert "# Install repo-owned Git hooks for this clone" in just4_text, just4_text
                hook4 = (repo4 / ".local" / "harness" / "render" / "githooks" / "pre-push").read_text(encoding="utf-8")
                assert "just ci" in hook4, hook4
                assert "just dist" in hook4, hook4
                assert "git status --short -- dist" in hook4, hook4
            else:
                assert "hooks-install" not in just4_text, just4_text
            list4 = assert_just_parses(just4)
            if list4:
                assert "dist" in list4 and "# Compile release outputs and stage them into dist/ for local packaging" in list4, list4
            if architecture in {"committed-dist", "cross-os-dist"}:
                assert ".gitattributes" in render4["candidates"], render4
                gitattributes4 = (repo4 / ".local" / "harness" / "render" / ".gitattributes").read_text(encoding="utf-8")
                assert "dist/** filter=lfs diff=lfs merge=lfs -text" in gitattributes4, gitattributes4
            if architecture == "cross-os-dist":
                release4 = (repo4 / ".local" / "harness" / "render" / "release-cross-os.yml").read_text(encoding="utf-8")
                assert "fetch-depth: 1" in release4, release4
                assert "retention-days: 7" in release4, release4
                assert "Swatinem/rust-cache@v2" in release4, release4
        general4 = run_json(script, "render", str(repo4), "--architecture", "general", "--dist-storage", "none")
        assert ".gitattributes" in general4["candidates"], general4
        gitattributes4_general = (repo4 / ".local" / "harness" / "render" / ".gitattributes").read_text(encoding="utf-8")
        assert "dist/** filter=lfs diff=lfs merge=lfs -text" not in gitattributes4_general, gitattributes4_general

        assert_dist_output_collision(script, tmpdir)
        assert_dist_hook_candidates(script, tmpdir)
        assert_dist_usage_examples_match_recipes(script, tmpdir)
        assert_native_package_render(script, tmpdir)
        assert_native_package_owner_edits(script, tmpdir)
        assert_native_package_owner_justfile_variants(script, tmpdir)
        assert_native_package_guards(script, tmpdir)
        assert_package_file_declarations(script, tmpdir)
        assert_declared_cross_package(script, tmpdir)
        if args.native_package_smoke:
            assert_native_packages(script, tmpdir)
        if args.native_rust_dist:
            assert_native_rust_dist(script, tmpdir)

        # 5) Go recipes keep forwarded args before package targets
        repo5 = tmpdir / "go"
        repo5.mkdir()
        write(repo5 / "go.mod", "module example.com/tool\n\ngo 1.23.0\n")
        write(repo5 / "main.go", "package main\nfunc main() {}\n")
        render5 = run_json(script, "render", str(repo5))
        just5 = (repo5 / ".local" / "harness" / "render" / "justfile").read_text(encoding="utf-8")
        assert "go build {{args}} ./..." in just5, just5
        assert "go test {{args}} ./..." in just5, just5
        assert "ci.yml" in render5["candidates"], render5
        ci5 = (repo5 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "fetch-depth: 1" in ci5, ci5
        render5_paths = run_json(script, "render", str(repo5), "--ci-mode", "direct", "--ci-paths", "components")
        assert any("root-level components or workspace manifests" in warning for warning in render5_paths["warnings"]), render5_paths
        ci5_paths = (repo5 / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "    paths:\n" not in ci5_paths, ci5_paths

        # 5b) Go workspace CI uses dependency-path-aware caching
        repo5b = tmpdir / "go-workspace"
        repo5b.mkdir()
        write(repo5b / "svc-a" / "go.mod", "module example.com/svc-a\n\ngo 1.23.0\n")
        write(repo5b / "svc-a" / "go.sum", "example.com/mod v1.0.0 h1:abc\n")
        write(repo5b / "svc-a" / "main.go", "package main\nfunc main() {}\n")
        write(repo5b / "svc-b" / "go.mod", "module example.com/svc-b\n\ngo 1.23.0\n")
        write(repo5b / "svc-b" / "go.sum", "example.com/mod v1.0.0 h1:def\n")
        write(repo5b / "svc-b" / "main.go", "package main\nfunc main() {}\n")
        render5b = run_json(script, "render", str(repo5b))
        ci5b = (repo5b / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "cache-dependency-path: |" in ci5b, ci5b
        assert "svc-a/go.sum" in ci5b, ci5b
        assert "svc-b/go.sum" in ci5b, ci5b
        assert "ci.yml" in render5b["candidates"], render5b

        # 5c) Python and uv CI use dependency-aware caches
        repo5c = tmpdir / "python-caches"
        repo5c.mkdir()
        write(repo5c / "api" / "pyproject.toml", "[project]\nname = 'api'\nversion = '0.1.0'\n")
        write(repo5c / "api" / "poetry.lock", "[[package]]\nname = 'demo'\nversion = '0.1.0'\n")
        write(repo5c / "worker" / "pyproject.toml", "[project]\nname = 'worker'\nversion = '0.1.0'\n[tool.uv]\n")
        write(repo5c / "worker" / "uv.lock", "version = 1\n")
        render5c = run_json(script, "render", str(repo5c))
        ci5c = (repo5c / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "cache: 'poetry'" in ci5c, ci5c
        assert "cache-dependency-path: |" in ci5c, ci5c
        assert "api/poetry.lock" in ci5c, ci5c
        assert "api/pyproject.toml" in ci5c, ci5c
        assert "enable-cache: true" in ci5c, ci5c
        assert "cache-dependency-glob: |" in ci5c, ci5c
        assert "worker/uv.lock" in ci5c, ci5c
        assert "ci.yml" in render5c["candidates"], render5c

        # 5d) dotnet setup stays valid without assuming an automatic cache layout
        repo5d = tmpdir / "dotnet-cache"
        repo5d.mkdir()
        write(repo5d / "app" / "app.csproj", "<Project Sdk=\"Microsoft.NET.Sdk\"><PropertyGroup><OutputType>Exe</OutputType></PropertyGroup></Project>\n")
        write(repo5d / "app" / "packages.lock.json", "{\n  \"version\": 1\n}\n")
        render5d = run_json(script, "render", str(repo5d))
        ci5d = (repo5d / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "uses: actions/setup-dotnet@v4" in ci5d, ci5d
        assert "cache: true" not in ci5d, ci5d
        assert "cache-dependency-path" not in ci5d, ci5d
        assert "ci.yml" in render5d["candidates"], render5d

        # 6) unmanaged targets stay untouched during update
        repo6 = tmpdir / "unmanaged-update"
        repo6.mkdir()
        write(repo6 / "package.json", json.dumps({
            "name": "keep-user-files",
            "scripts": {"test": "node test.js"}
        }, indent=2) + "\n")
        write(repo6 / "justfile", "user-managed: \n\t@echo keep\n")
        write(repo6 / ".github" / "workflows" / "ci.yml", "name: user-ci\n")
        update6 = run_json(script, "update", str(repo6))
        assert update6["candidate_only"] == [".github/workflows/ci.yml", "justfile"] or update6["candidate_only"] == ["justfile", ".github/workflows/ci.yml"], update6
        assert ".gitattributes" in update6["managed_writes"], update6
        assert (repo6 / "justfile").read_text(encoding="utf-8") == "user-managed: \n\t@echo keep\n"
        assert (repo6 / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8") == "name: user-ci\n"
        assert (repo6 / ".local" / "harness" / "render" / "justfile").exists()
        gitattributes6 = (repo6 / ".gitattributes").read_text(encoding="utf-8")
        assert "# project-harness: managed-section" in gitattributes6, gitattributes6

        # 6b) existing human .gitattributes keeps human rules after the managed baseline
        repo6b = tmpdir / "existing-gitattributes"
        repo6b.mkdir()
        write(repo6b / "package.json", json.dumps({"name": "keep-human-attributes"}, indent=2) + "\n")
        write(repo6b / ".gitattributes", "# Human header\n\n*.ps1 text eol=crlf\n*.bin binary\n")
        update6b = run_json(script, "update", str(repo6b))
        assert ".gitattributes" in update6b["managed_writes"], update6b
        gitattributes6b = (repo6b / ".gitattributes").read_text(encoding="utf-8")
        assert gitattributes6b.startswith("# Human header\n\n# BEGIN project-harness managed gitattributes"), gitattributes6b
        assert gitattributes6b.count("# BEGIN project-harness managed gitattributes") == 1, gitattributes6b
        assert gitattributes6b.rstrip().endswith("*.bin binary"), gitattributes6b
        update6b_repeat = run_json(script, "update", str(repo6b))
        assert ".gitattributes" not in update6b_repeat["managed_writes"], update6b_repeat
        gitattributes6b_repeat = (repo6b / ".gitattributes").read_text(encoding="utf-8")
        assert gitattributes6b_repeat.count("# BEGIN project-harness managed gitattributes") == 1, gitattributes6b_repeat

        # 6c) bootstrap is also a setup path and creates repo-root .gitattributes
        repo6c = tmpdir / "bootstrap-gitattributes"
        repo6c.mkdir()
        write(repo6c / "package.json", json.dumps({
            "name": "bootstrap-attributes",
            "scripts": {"bootstrap": "node -e \"process.exit(0)\""}
        }, indent=2) + "\n")
        bootstrap6c = run_cmd(script, "bootstrap", str(repo6c))
        assert bootstrap6c.returncode == 0, bootstrap6c.stderr
        gitattributes6c = (repo6c / ".gitattributes").read_text(encoding="utf-8")
        assert "# BEGIN project-harness managed gitattributes" in gitattributes6c, gitattributes6c

        repo6d = tmpdir / "bootstrap-gitattributes-dry-run"
        repo6d.mkdir()
        write(repo6d / "package.json", json.dumps({
            "name": "bootstrap-attributes-dry-run",
            "scripts": {"bootstrap": "node -e \"process.exit(0)\""}
        }, indent=2) + "\n")
        bootstrap6d = run_cmd(script, "bootstrap", str(repo6d), "--dry-run")
        assert bootstrap6d.returncode == 0, bootstrap6d.stderr
        assert not (repo6d / ".gitattributes").exists()

        # 7) managed Git LFS rule is reversible when the selection changes away from committed dist
        repo7 = tmpdir / "lfs-migrate"
        repo7.mkdir()
        write(repo7 / "Cargo.toml", "[package]\nname = 'tool'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'tool'\npath = 'src/main.rs'\n")
        write(repo7 / "src" / "main.rs", "fn main() {}\n")
        run_json(script, "update", str(repo7), "--architecture", "cross-os-dist", "--dist-storage", "git-lfs")
        gitattributes7 = (repo7 / ".gitattributes").read_text(encoding="utf-8")
        assert "dist/** filter=lfs diff=lfs merge=lfs -text" in gitattributes7, gitattributes7
        run_json(script, "update", str(repo7), "--architecture", "general", "--dist-storage", "none")
        gitattributes7_general = (repo7 / ".gitattributes").read_text(encoding="utf-8")
        assert "* text=auto eol=lf" in gitattributes7_general, gitattributes7_general
        assert "dist/** filter=lfs diff=lfs merge=lfs -text" not in gitattributes7_general, gitattributes7_general

        # 8) corrupt state is preserved and surfaced instead of disappearing silently
        repo8 = tmpdir / "corrupt-state"
        repo8.mkdir()
        write(repo8 / "package.json", json.dumps({"name": "corrupt-state"}, indent=2) + "\n")
        write(repo8 / ".local" / "harness" / "state.json", "{not json\n")
        render8 = run_json(script, "render", str(repo8))
        assert any("state.json.corrupt" in warning for warning in render8["warnings"]), render8
        assert (repo8 / ".local" / "harness" / "state.json.corrupt").exists()
        state8 = json.loads((repo8 / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        assert any("state.json.corrupt" in warning for warning in state8["warnings"]), state8

        # 9) dist warning and persisted state cover negative recovery branches
        repo9 = tmpdir / "negative-dist"
        repo9.mkdir()
        write(repo9 / ".gitignore", "dist/\n")
        render9 = run_json(script, "render", str(repo9), "--architecture", "cross-os-dist", "--dist-storage", "git")
        assert any("dist section was omitted" in warning for warning in render9["warnings"]), render9
        update9 = run_json(script, "update", str(repo9), "--architecture", "cross-os-dist", "--dist-storage", "git")
        assert any("dist/ is ignored" in warning for warning in update9["warnings"]), update9
        state9 = json.loads((repo9 / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        assert any("dist/ is ignored" in warning for warning in state9["warnings"]), state9

        # 10) auto selections reuse prior explicit state when rerendering
        repo10 = tmpdir / "stateful-selections"
        repo10.mkdir()
        write(repo10 / "Cargo.toml", "[package]\nname = 'tool'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'tool'\npath = 'src/main.rs'\n")
        write(repo10 / "src" / "main.rs", "fn main() {}\n")
        update10 = run_json(script, "update", str(repo10), "--architecture", "cross-os-dist", "--dist-storage", "git", "--ci-mode", "direct")
        assert update10["selected"]["architecture"] == "cross-os-dist", update10
        rerender10 = run_json(script, "render", str(repo10))
        assert rerender10["selected"]["architecture"] == "cross-os-dist", rerender10
        assert rerender10["selected"]["dist_storage"] == "git", rerender10
        assert rerender10["selected"]["ci_mode"] == "direct", rerender10
        assert rerender10["selected"]["change_detection"] == "none", rerender10
        assert "githooks/pre-push" in rerender10["candidates"], rerender10
        rerender10_general = run_json(script, "render", str(repo10), "--architecture", "general")
        assert rerender10_general["selected"]["architecture"] == "general", rerender10_general
        assert rerender10_general["selected"]["release_overlay"] is False, rerender10_general
        assert "release-cross-os.yml" not in rerender10_general["candidates"], rerender10_general
        assert not (repo10 / ".local" / "harness" / "render" / "release-cross-os.yml").exists()
        rerender10_explicit = run_json(script, "render", str(repo10), "--architecture", "cross-os-dist", "--no-release-overlay")
        assert rerender10_explicit["selected"]["release_overlay"] is False, rerender10_explicit
        assert "release-cross-os.yml" not in rerender10_explicit["candidates"], rerender10_explicit

        repo10b = tmpdir / "stateful-change-detection"
        repo10b.mkdir()
        write(repo10b / "Cargo.toml", "[package]\nname = 'tool'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'tool'\npath = 'src/main.rs'\n")
        write(repo10b / "src" / "main.rs", "fn main() {}\n")
        update10b = run_json(
            script,
            "update",
            str(repo10b),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        assert update10b["selected"]["change_detection"] == "git-diff", update10b
        state10b = json.loads((repo10b / ".local" / "harness" / "state.json").read_text(encoding="utf-8"))
        assert state10b["selected"]["change_detection"] == "git-diff", state10b
        rerender10b = run_json(script, "render", str(repo10b))
        assert rerender10b["selected"]["change_detection"] == "git-diff", rerender10b
        ci10b = (repo10b / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert "  detect-changes:\n" in ci10b, ci10b

        repo10c = tmpdir / "change-detection-fallbacks"
        repo10c.mkdir()
        write(repo10c / "Cargo.toml", "[package]\nname = 'tool'\nversion = '0.1.0'\nedition = '2021'\n\n[[bin]]\nname = 'tool'\npath = 'src/main.rs'\n")
        write(repo10c / "src" / "main.rs", "fn main() {}\n")
        render10c_just = run_json(script, "render", str(repo10c), "--ci-mode", "just", "--change-detection", "git-diff")
        assert render10c_just["selected"]["change_detection"] == "none", render10c_just
        assert any("git-diff change detection is currently generated only for direct CI" in warning for warning in render10c_just["warnings"]), render10c_just
        render10c_single = run_json(
            script,
            "render",
            str(repo10c),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "single",
            "--change-detection",
            "git-diff",
        )
        assert render10c_single["selected"]["change_detection"] == "none", render10c_single
        assert any("git-diff change detection currently requires split direct CI with a distinct build job" in warning for warning in render10c_single["warnings"]), render10c_single

        module_spec = importlib.util.spec_from_file_location("project_harness_module", script)
        assert module_spec and module_spec.loader is not None
        project_harness = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(project_harness)
        fallback_detected = {
            "components": [
                {
                    "path": ".",
                    "language": "mysterylang",
                    "promotion": "promoted",
                    "runnable_surface": True,
                }
            ]
        }
        fallback_patterns, fallback_warnings = project_harness.build_change_detection_paths(repo10c, fallback_detected)
        assert "**" in fallback_patterns, fallback_patterns
        assert any("fell back to broad component watching for ." in warning for warning in fallback_warnings), fallback_warnings

        repo10d = tmpdir / "makefile-change-detection-fallback"
        repo10d.mkdir()
        write(
            repo10d / "Makefile",
            "build:\n\t@echo build\n\ntest:\n\t@echo test\n",
        )
        write(repo10d / "src" / "main.c", "int main(void) { return 0; }\n")
        render10d = run_json(
            script,
            "render",
            str(repo10d),
            "--ci-mode",
            "direct",
            "--ci-layout",
            "split",
            "--change-detection",
            "git-diff",
        )
        ci10d = (repo10d / ".local" / "harness" / "render" / "ci.yml").read_text(encoding="utf-8")
        assert render10d["selected"]["change_detection"] == "git-diff", render10d
        assert "  build:\n" in ci10d, ci10d
        assert "  detect-changes:\n" not in ci10d, ci10d
        assert "needs.detect-changes.outputs.build_changed" not in ci10d, ci10d
        assert any(
            "did not derive any component-scoped build inputs; falling back to an unconditional build job" in warning
            for warning in render10d["warnings"]
        ), render10d

        # 11) existing justfiles execute recipes without shell interpolation
        repo10 = tmpdir / "safe-run"
        repo10.mkdir()
        write(repo10 / "justfile", "# project-harness: managed-file\ntest:\n    @echo ok\n")
        fake_bin = tmpdir / "bin"
        fake_bin.mkdir()
        write(fake_bin / "just", "#!/usr/bin/env sh\nprintf '%s\\n' \"$@\"\n")
        os.chmod(fake_bin / "just", 0o755)
        marker10 = repo10 / "injected.txt"
        env10 = os.environ.copy()
        env10["PATH"] = str(fake_bin) + os.pathsep + env10.get("PATH", "")
        proc10 = run_cmd(
            script,
            "run",
            str(repo10),
            f"test; printf injected > {marker10}",
            env=env10,
        )
        assert proc10.returncode == 0, proc10.stderr
        assert not marker10.exists(), proc10.stdout

    print("project_harness smoke tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
