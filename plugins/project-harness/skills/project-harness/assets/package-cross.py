# Embedded only for opted-in projects, after all native package helper definitions.
_CROSS_TARGET = re.compile(r"(linux|windows|macos)-(x86_64|aarch64)")
_CROSS_STAGE = "PROJECT_HARNESS_CROSS_STAGE"


def cross_root_file(repo, name):
    file = plain_path(repo, name)
    if file.lstat().st_nlink != 1:
        raise StageError("expected a standalone root file: {}".format(name))
    return file


def cross_package_plan(repo, requested):
    def unique_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise StageError("duplicate key in project-harness.package.json")
        return result

    manifest = cross_root_file(repo, "project-harness.package.json")
    with manifest.open("rb") as source:
        data = source.read(65537)
    if len(data) > 65536:
        raise StageError("project-harness.package.json exceeds 64 KiB")
    spec = json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs)
    if not isinstance(spec, dict) or set(spec) != {"cross"} or not isinstance(spec["cross"], dict):
        raise StageError("project-harness.package.json must contain only a cross target map")
    selected = None
    for target, entry in spec["cross"].items():
        if not _CROSS_TARGET.fullmatch(target):
            raise StageError("unsupported cross package target: {!r}".format(target))
        if not isinstance(entry, dict) or set(entry) != {"recipe", "binaries"}:
            raise StageError("cross target {!r} must declare only recipe and binaries".format(target))
        recipe, binaries = entry["recipe"], entry["binaries"]
        if (not isinstance(recipe, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", recipe)
                or recipe.lower() == "package"):
            raise StageError("invalid or recursive cross staging recipe: {!r}".format(recipe))
        if not isinstance(binaries, list) or not binaries or any(not isinstance(name, str) for name in binaries):
            raise StageError("cross binaries must be a nonempty list of executable basenames")
        os_id, cpu = target.split("-")
        names = artifact_names(binaries, ".exe" if os_id == "windows" else "")
        if target == requested:
            selected = os_id, cpu, recipe, names
    if selected is None:
        raise StageError("undeclared cross package target: {!r}".format(requested))
    # Do not let Just search parent repositories or choose between two root files.
    files = [item.name for item in repo.iterdir() if item.name.isascii() and item.name.lower() in {"justfile", ".justfile"}]
    if len(files) != 1:
        raise StageError("cross packaging requires exactly one root Justfile")
    return selected + (cross_root_file(repo, files[0]),)


def package_cross(repo, target, runtime_files):
    if not _CROSS_TARGET.fullmatch(target):
        raise StageError("unsupported cross package target: {!r}".format(target))
    os_id, cpu, recipe, expected, justfile = cross_package_plan(repo, target)
    verify_archive_members(["bin/" + name for name in sorted(expected)] + runtime_files)
    filename = "cross-{}.zip".format(target)
    destination_path(repo, filename)
    just = shutil.which("just")
    if not just:
        raise StageError("cross packaging requires just on PATH")
    scratch_parent = Path(tempfile.gettempdir()).resolve()
    if repo / "dist" in (scratch_parent, *scratch_parent.parents):
        raise StageError("choose a temporary directory outside dist/ before starting a package build")
    with tempfile.TemporaryDirectory(prefix="project-harness-package-", dir=str(scratch_parent)) as scratch:
        workspace = Path(scratch).resolve()
        copied_files = snapshot_runtime_files(repo, runtime_files, workspace)
        stage = plain_path(workspace, "cross-stage", directory=True, create=True)
        subprocess.run([just, "--justfile", str(justfile), recipe, str(stage)], cwd=str(repo),
                       env={**os.environ, _CROSS_STAGE: "1"}, check=True)
        stage = plain_path(workspace, "cross-stage", directory=True)
        if {item.name for item in stage.iterdir()} != expected:
            raise StageError("cross staging outputs did not match the declared binaries")
        # The shared snapshot rechecks single-link regular files while copying. Its
        # private outputs are data-only, so preserve the recorded owner-execute bit.
        modes = {name: plain_path(stage, name).lstat().st_mode for name in expected}
        private = plain_path(workspace, "cross-snapshot", directory=True, create=True)
        artifacts = snapshot_runtime_files(stage, sorted(expected), private)
        for name, file in artifacts.items():
            if modes[name] & stat.S_IXUSR:
                file.chmod(0o700)
            try:
                verify_executable(file, os_id, cpu)
            except StageError:
                raise StageError("staged output {!r} is not a {} executable".format(name, target)) from None
        write_archive(repo, filename, artifacts, copied_files)


def package_dispatch():
    requested, raw_plan = sys.argv[1:]
    plan = json.loads(raw_plan)
    if not isinstance(plan, list) or len(plan) != 5:
        raise StageError("invalid cross packaging plan")
    feature = plan[4]
    if not (isinstance(feature, list) and len(feature) == 2 and feature[0] is True and isinstance(feature[1], str)):
        raise StageError("invalid cross packaging plan")
    if os.environ.get(_CROSS_STAGE) == "1":
        raise StageError("recursive cross package recipe")
    if requested in {"native", "target=native"}:
        if feature[1]:
            raise StageError(feature[1])
        sys.argv[2] = json.dumps(plan[:4])
        return package_native()
    target = requested[7:] if requested.startswith("target=") else requested
    package_cross(Path.cwd().resolve(), target, planned_runtime_files(plan[3]))


if __name__ == "__main__":
    try:
        package_dispatch()
    except (StageError, OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print("error: {}".format(error), file=sys.stderr)
        sys.exit(1)
