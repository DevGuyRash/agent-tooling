# Embedded in the generated Just recipe and release run step. Standard library only.
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class StageError(Exception):
    pass


def cargo_artifacts(component, package, binaries):
    manifest = (Path(component) / "Cargo.toml").resolve()
    command = ["cargo", "build", "--release", "--message-format=json-render-diagnostics"]
    if package:
        command.extend(["--package", package])
    matches = {name: set() for name in binaries}
    missing_manifest = set()
    try:
        build = subprocess.Popen(command, cwd=component, stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
    except FileNotFoundError as error:
        raise StageError("could not start Cargo; check that Cargo is on PATH and {} still exists".format(component)) from error
    with build:
        for line in build.stdout:
            try:
                record = json.loads(line)
            except ValueError:
                print(line, file=sys.stderr, end="")
                continue
            if not isinstance(record, dict) or record.get("reason") != "compiler-artifact":
                continue
            target = record.get("target", {})
            name = target.get("name")
            if name not in matches or "bin" not in target.get("kind", []) or record.get("profile", {}).get("test"):
                continue
            executable = record.get("executable")
            manifest_path = record.get("manifest_path")
            # Dependency targets and old files on disk cannot satisfy this request.
            # Cargo's `fresh` records for this invocation are valid as well.
            if executable:
                if not manifest_path:
                    missing_manifest.add(name)
                elif Path(manifest_path).resolve() == manifest:
                    matches[name].add(Path(executable))
        status = build.wait()
    if status:
        raise StageError("Cargo release build in {} failed (exit {})".format(component, status))
    for name, paths in matches.items():
        if not paths and name in missing_manifest:
            raise StageError("Cargo omitted manifest_path for {} bin {!r}; use a Cargo version that reports it in compiler-artifact messages".format(manifest, name))
        if len(paths) != 1:
            detail = "no executable" if not paths else "multiple executables"
            raise StageError("Cargo reported {} for {} bin {!r}; check the target and required features".format(detail, manifest, name))
        source = paths.pop()
        if not source.is_absolute() or not source.is_file():
            raise StageError("Cargo output for {} bin {!r} is not an available file: {}".format(manifest, name, source))
        yield name, source
