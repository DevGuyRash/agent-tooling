# Embedded in the opt-in Just recipe, after the shared Cargo artifact resolver.
import os
import platform
import re
import stat
import unicodedata
import zipfile


PACKAGE_MARKER = b"project-harness: native-package-v1"


def native_platform():
    os_id = {"linux": "linux", "win32": "windows", "darwin": "macos"}.get(sys.platform)
    cpu = {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(platform.machine().lower())
    if not os_id or not cpu:
        raise StageError("native packaging supports only x86-64 and arm64 Linux, macOS, and Windows")
    return os_id, cpu


def portable_segment(name):
    first = name.partition(".")[0].rstrip().casefold()
    return (bool(name) and name not in {".", ".."} and name[-1] not in ". "
            and len(name.encode("utf-8")) <= 255
            and all(c not in '<>:"/\\|?*' and c.isprintable() for c in name)
            and not re.fullmatch(r"con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[1-9¹²³]", first))


def portable_key(name):
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", name).casefold())


def artifact_names(binaries, suffix, *, flat_dist=False):
    names = {}
    for binary in binaries:
        filename = binary + suffix
        if not portable_segment(binary) or not portable_segment(filename):
            raise StageError("unsafe executable filename: {!r}".format(filename))
        if flat_dist and portable_key(binary) == "packages":
            raise StageError("flat dist executable {!r} reserves dist/packages; use general or cross-os-dist packaging".format(binary))
        folded = portable_key(filename)
        if folded in names:
            raise StageError("archive executable names alias: {!r} and {!r}".format(names[folded], filename))
        names[folded] = filename
    return set(names.values())


def plain_path(root, name, *, directory=False, create=False):
    parts = name.split("/") if name != "." else []
    if any(not portable_segment(part) for part in parts):
        raise StageError("unsafe relative package input: {!r}".format(name))
    path = root
    for idx, part in enumerate(parts):
        path = path / part
        want_dir = directory or idx < len(parts) - 1
        if want_dir and create:
            path.mkdir(exist_ok=True)
        info = path.lstat()
        if (getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                or not (stat.S_ISDIR(info.st_mode) if want_dir else stat.S_ISREG(info.st_mode))):
            raise StageError("package input is not a plain {}: {}".format("directory" if want_dir else "file", path))
    return path


def verify_executable(path, os_id, cpu):
    with path.open("rb") as binary:
        first = binary.read(64)
        if os_id == "linux":
            expected = {"x86_64": 62, "aarch64": 183}[cpu]
            matches = (first.startswith(b"\x7fELF\x02\x01") and first[7:8] in (b"\0", b"\x03")
                       and int.from_bytes(first[18:20], "little") == expected)
        elif os_id == "windows":
            expected = {"x86_64": 0x8664, "aarch64": 0xaa64}[cpu]
            matches = False
            if first.startswith(b"MZ") and len(first) == 64:
                binary.seek(int.from_bytes(first[60:64], "little"))
                pe = binary.read(6)
                matches = pe == b"PE\0\0" + expected.to_bytes(2, "little")
        else:
            expected = {"x86_64": 0x01000007, "aarch64": 0x0100000c}[cpu]
            matches = first.startswith(b"\xcf\xfa\xed\xfe" + expected.to_bytes(4, "little"))
    if not matches or (os_id != "windows" and not (path.stat().st_mode & stat.S_IXUSR)):
        raise StageError("output is not a native executable: {}; check the build target".format(path.name))


def destination_path(repo, filename, *, create=False):
    # Refuse junctions/symlinks in the output ancestry and ZIPs we do not own.
    try:
        parent = plain_path(repo, "dist/packages", directory=True, create=create)
    except FileNotFoundError:
        if create:
            raise
        return repo / "dist/packages" / filename
    path = parent / filename
    try:
        plain_path(parent, filename)
    except FileNotFoundError:
        return path
    try:
        with zipfile.ZipFile(path) as existing:
            if existing.comment == PACKAGE_MARKER:
                return path
    except zipfile.BadZipFile:
        pass
    raise StageError("refusing to replace an unmanaged archive: {}".format(path))


def build_outputs(root, scratch, rust, go, suffix, os_id, cpu):
    artifacts = {}
    for index, (component, source, name) in enumerate(go):
        cwd = plain_path(root, component, directory=True)
        plain_path(cwd, "go.mod")
        if source != ".":
            if source != "./cmd/" + name:
                raise StageError("unexpected Go package path: {!r}".format(source))
            plain_path(cwd, source[2:], directory=True)
        target = json.loads(subprocess.check_output(["go", "env", "-json", "GOOS", "GOARCH"], cwd=str(cwd)))
        if (target["GOOS"], target["GOARCH"]) != ({"macos": "darwin"}.get(os_id, os_id), {"x86_64": "amd64", "aarch64": "arm64"}[cpu]):
            raise StageError("Go is configured for a non-native target; check GOOS and GOARCH")
        filename = name + suffix
        output = scratch / "go" / str(index) / filename
        output.parent.mkdir(parents=True)
        subprocess.run(["go", "build", "-o", str(output), source], cwd=str(cwd), check=True)
        artifacts[filename] = plain_path(scratch, output.relative_to(scratch).as_posix())
    if rust:
        # The Cargo package build does not reuse or overwrite the configured output tree.
        cargo_dir = scratch / "cargo"
        os.environ.update(CARGO_TARGET_DIR=str(cargo_dir), CARGO_BUILD_TARGET_DIR=str(cargo_dir),
                          CARGO_BUILD_BUILD_DIR=str(scratch / "cargo-build"))
        for component, package, names in rust:
            manifest_dir = plain_path(root, component, directory=True)
            plain_path(manifest_dir, "Cargo.toml")
            for name, output in cargo_artifacts(str(manifest_dir), package, names):
                filename = name + suffix
                if output.name != filename:
                    raise StageError("unexpected Cargo executable name: {!r}".format(output.name))
                try:
                    relative = output.relative_to(cargo_dir).as_posix()
                except ValueError:
                    raise StageError("Cargo reported output outside this package build: {}".format(output)) from None
                plain_path(scratch, "cargo", directory=True)
                artifacts[filename] = plain_path(cargo_dir, relative)
    return artifacts


def write_archive(repo, filename, artifacts):
    destination = destination_path(repo, filename, create=True)
    expected = ["bin/" + name for name in sorted(artifacts)]
    with tempfile.TemporaryDirectory(prefix=".package-", dir=destination.parent) as temporary:
        pending = Path(temporary) / "package.zip"
        with zipfile.ZipFile(pending, "w") as archive:
            archive.comment = PACKAGE_MARKER
            for member in expected:
                info = zipfile.ZipInfo(member)
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o755) << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                executable = artifacts[member[4:]]
                info.file_size = executable.stat().st_size
                with executable.open("rb") as source, archive.open(info, "w") as target:
                    shutil.copyfileobj(source, target)
        with zipfile.ZipFile(pending) as archive:
            if archive.namelist() != expected or archive.testzip() is not None:
                raise StageError("staged archive did not verify; previous archive retained")
        pending.replace(destination_path(repo, filename))
    print(destination.relative_to(repo).as_posix())


def package_native():
    requested, plan = sys.argv[1:]
    if requested not in {"native", "target=native"}:
        raise StageError("unsupported package target {!r}; this recipe supports only native".format(requested))
    rust, go, flat_dist = json.loads(plan)
    os_id, cpu = native_platform()
    suffix = ".exe" if os_id == "windows" else ""
    names = [name for _, _, names in rust for name in names] + [name for _, _, name in go]
    expected = artifact_names(names, suffix, flat_dist=flat_dist)
    if not expected:
        raise StageError("no native executable targets were planned")
    repo = Path.cwd().resolve()
    label = "arm64" if os_id == "macos" and cpu == "aarch64" else cpu
    filename = "native-{}-{}.zip".format(os_id, label)
    destination_path(repo, filename)
    for tool, enabled in (("cargo", rust), ("go", go)):
        if enabled and not shutil.which(tool):
            raise StageError("native packaging requires {} on PATH".format(tool))
    scratch_parent = Path(tempfile.gettempdir()).resolve()
    if repo / "dist" in (scratch_parent, *scratch_parent.parents):
        raise StageError("choose a temporary directory outside dist/ before starting a package build")
    with tempfile.TemporaryDirectory(prefix="project-harness-package-", dir=str(scratch_parent)) as scratch:
        artifacts = build_outputs(repo, Path(scratch).resolve(), rust, go, suffix, os_id, cpu)
        if artifacts.keys() != expected:
            raise StageError("built outputs did not match the package plan")
        for source in artifacts.values():
            verify_executable(source, os_id, cpu)
        write_archive(repo, filename, artifacts)


if __name__ == "__main__":
    try:
        package_native()
    except (StageError, OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print("error: {}".format(error), file=sys.stderr)
        sys.exit(1)
