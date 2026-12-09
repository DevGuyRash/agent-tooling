# Embedded only for opted-in projects, after all native package helper definitions.
import struct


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
        if not isinstance(entry, dict) or "recipe" not in entry or set(entry) - {"recipe", "binaries", "artifacts"}:
            raise StageError("cross target {!r} requires recipe and accepts only binaries and artifacts".format(target))
        recipe, binaries = entry["recipe"], entry.get("binaries", [])
        if (not isinstance(recipe, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", recipe)
                or recipe.lower() == "package"):
            raise StageError("invalid or recursive cross staging recipe: {!r}".format(recipe))
        if not isinstance(binaries, list) or any(not isinstance(name, str) for name in binaries):
            raise StageError("cross binaries must be a list of executable basenames")
        os_id, cpu = target.split("-")
        names = sorted(artifact_names(binaries, ".exe" if os_id == "windows" else ""))
        files = planned_runtime_files(entry.get("artifacts", []))
        if not names and not files:
            raise StageError("cross target {!r} must declare at least one binary or artifact".format(target))
        # The stage has no namespace separating its binaries from other artifacts.
        verify_archive_members(names + files)
        if target == requested:
            selected = os_id, cpu, recipe, names, files
    if selected is None:
        raise StageError("undeclared cross package target: {!r}".format(requested))
    # Do not let Just search parent repositories or choose between two root files.
    files = [item.name for item in repo.iterdir() if item.name.isascii() and item.name.lower() in {"justfile", ".justfile"}]
    if len(files) != 1:
        raise StageError("cross packaging requires exactly one root Justfile")
    return selected + (cross_root_file(repo, files[0]),)


def elf_program_image(binary, header, size):
    kind = struct.unpack_from("<H", header, 16)[0]
    if kind == 2:  # ET_EXEC, including ordinary static binaries
        return True
    if kind != 3:  # ET_DYN can be PIE or a shared library.
        return False
    offset = struct.unpack_from("<Q", header, 32)[0]
    entry_size, count = struct.unpack_from("<HH", header, 54)
    # The ELF64 loader caps the program header table at 64 KiB.
    length = entry_size * count
    if entry_size != 56 or not (0 < length <= 65536) or offset < 64 or offset + length > size:
        return False
    binary.seek(offset)
    headers = binary.read(length)
    if len(headers) != length:
        return False
    segments = {}
    for tag, _, start, _, _, filesz, _, _ in struct.iter_unpack("<IIQQQQQQ", headers):
        if tag in {2, 3}:  # PT_DYNAMIC / PT_INTERP
            if tag in segments or start + filesz > size:
                return False
            segments[tag] = (start, filesz)
    if 3 in segments:
        start, filesz = segments[3]
        if not 2 <= filesz <= 4096:
            return False
        binary.seek(start)
        interpreter = binary.read(filesz)
        return len(interpreter) == filesz and interpreter[0] != 0 and interpreter[-1] == 0
    if 2 in segments:
        start, filesz = segments[2]
        if not filesz or filesz % 16:
            return False
        binary.seek(start)
        dynamic = binary.read(min(filesz, 65536))
        if len(dynamic) % 16:
            return False
        for tag, value in struct.iter_unpack("<QQ", dynamic):
            if tag == 0:  # DT_NULL
                break
            if tag == 0x6ffffffb and value & 0x08000000:  # DT_FLAGS_1 / DF_1_PIE (static PIE)
                return True
    return False


def cross_program_image(path, os_id):
    # Architecture, byte order, magic, and executable mode were checked already.
    with path.open("rb") as binary:
        size = os.fstat(binary.fileno()).st_size
        header = binary.read(64)
        if os_id == "linux":
            return len(header) == 64 and elf_program_image(binary, header, size)
        if os_id == "macos":
            return len(header) >= 32 and struct.unpack_from("<I", header, 12)[0] == 2  # MH_EXECUTE
        if len(header) != 64:
            return False
        offset = struct.unpack_from("<I", header, 60)[0]
        if offset < 64 or offset + 26 > size:
            return False
        binary.seek(offset)
        pe = binary.read(26)
        if len(pe) != 26:
            return False
        optional_size, flags, magic = struct.unpack_from("<HHH", pe, 20)
        # A PE32+ optional header must fit, with EXECUTABLE_IMAGE but not DLL.
        return (optional_size >= 112 and offset + 24 + optional_size <= size
                and flags & 0x2002 == 0x0002 and magic == 0x020b)


def verify_cross_stage(stage, binaries, files):
    directories = {".": set()}
    for path in binaries + files:
        parent = "."
        for part in path.split("/"):
            directories.setdefault(parent, set()).add(part)
            parent = part if parent == "." else parent + "/" + part
    # Inspect only the root and implied directories, without following links.
    error = "cross staging outputs did not match the declared binaries"
    if files:
        error += " or artifacts"
    for relative, expected in directories.items():
        path = plain_path(stage, relative, directory=True)
        with os.scandir(path) as entries:
            for entry in entries:
                if entry.name not in expected:
                    raise StageError(error)
                expected.remove(entry.name)
        if expected:
            raise StageError(error)


def package_cross(repo, target, runtime_files, *, native=False):
    if not _CROSS_TARGET.fullmatch(target):
        raise StageError("unsupported cross package target: {!r}".format(target))
    try:
        os_id, cpu, recipe, binaries, files, justfile = cross_package_plan(repo, target)
    except (StageError, OSError, ValueError) as error:
        if native:
            raise StageError("native package target {!r}: {}".format(target, error)) from None
        raise
    verify_archive_members(["bin/" + name for name in binaries] + ["artifacts/" + name for name in files] + runtime_files)
    if native:
        label = "arm64" if os_id == "macos" and cpu == "aarch64" else cpu
        filename = "native-{}-{}.zip".format(os_id, label)
    else:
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
        verify_cross_stage(stage, binaries, files)
        # The shared snapshot rechecks single-link regular files while copying. Its
        # private outputs are data-only, so preserve the recorded owner-execute bit.
        modes = {name: plain_path(stage, name).lstat().st_mode for name in binaries}
        private = plain_path(workspace, "cross-snapshot", directory=True, create=True)
        staged = snapshot_runtime_files(stage, binaries + files, private)
        executables = {name: staged[name] for name in binaries}
        for name, file in executables.items():
            if modes[name] & stat.S_IXUSR:
                file.chmod(0o700)
            try:
                verify_executable(file, os_id, cpu)
            except StageError:
                valid = False
            else:
                valid = cross_program_image(file, os_id)
            if not valid:
                raise StageError("staged output {!r} is not a {} executable".format(name, target))
        copied_files.update(("artifacts/" + name, staged[name]) for name in files)
        write_archive(repo, filename, executables, copied_files)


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
    native = requested in {"native", "target=native"}
    if native:
        if not feature[1]:
            sys.argv[2] = json.dumps(plan[:4])
            return package_native()
        if plan[:2] != [[], []]:
            raise StageError(feature[1])
        # A project without an automatic native plan may explicitly stage this host.
        target = "-".join(native_platform())
    else:
        target = requested[7:] if requested.startswith("target=") else requested
    package_cross(Path.cwd().resolve(), target, planned_runtime_files(plan[3]), native=native)


if __name__ == "__main__":
    try:
        package_dispatch()
    except (StageError, OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print("error: {}".format(error), file=sys.stderr)
        sys.exit(1)
