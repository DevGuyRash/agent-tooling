#!/usr/bin/env python3
"""Check Project Harness's generated default package with no project toolchain."""
import argparse
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("generator", type=Path, help="checkout's scripts/project_harness.py")
p.add_argument("--host", choices=["linux-control", "wsl", "wsl2"], required=True)
a = p.parse_args()

def skip(reason):
    print(f"UNSUPPORTED: {reason}", flush=True)
    sys.exit(77)

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

if sys.platform != "linux" or platform.machine().lower() not in ("x86_64", "amd64"):
    skip("this fixture requires x86-64 Linux Python")
kernel = Path("/proc/sys/kernel/osrelease").read_text().strip()
distro = os.environ.get("WSL_DISTRO_NAME", "")
ms = bool(re.search(r"(^|[-.])microsoft(?:$|[-.])", kernel, re.I))
v2 = bool(re.search(r"(?:^|[-.])wsl2(?:$|[-.])", kernel, re.I))
print(f"HOST: request={a.host} kernel={kernel} distro={distro or '<unset>'}", flush=True)
if a.host == "linux-control" and (ms or v2 or distro):
    skip("plain Linux control is not established")
if a.host != "linux-control" and not (distro and (ms or v2)):
    skip("no corroborating WSL distro and stock guest-kernel evidence")
if a.host == "wsl2" and not v2:
    skip("kernel does not explicitly identify WSL2; do not infer version")
mounts = subprocess.check_output(["findmnt", "-rn", "-o", "FSTYPE", "-T", "/tmp"], text=True)
# Stacked mounts can repeat the same type. Reject an unknown or ambiguous type.
filesystems = {line.strip() for line in mounts.splitlines() if line.strip()}
if len(filesystems) != 1 or filesystems - {"tmpfs", "ext2", "ext3", "ext4", "btrfs", "xfs", "overlay", "rootfs", "wslfs", "lxfs"}:
    skip(f"not a single recognized Linux-native scratch filesystem: /tmp={','.join(sorted(filesystems)) or '<unknown>'}")
fs, = filesystems
just = shutil.which("just")
check(just, "Linux just must be on PATH")
with open(just, "rb") as f:
    check(f.read(4) == b"\x7fELF", "just is not a Linux ELF binary")
print("TOOLS:", sys.executable, just, subprocess.check_output([just, "--version"], text=True).strip(), f"/tmp={fs}", flush=True)
generator = a.generator.resolve(strict=True)
with tempfile.TemporaryDirectory(dir="/tmp", prefix="harness-linux-host-") as d:
    temp = Path(d)
    work = temp / "fixture with spaces"
    work.mkdir()
    env = dict(os.environ, TMPDIR=d, XDG_RUNTIME_DIR=d, JUST_TEMPDIR=d)
    env.pop("PROJECT_HARNESS_CROSS_STAGE", None)
    plan = {"cross": {"linux-x86_64": {"recipe": "stage", "binaries": ["echo"]}}}
    (work / "project-harness.package.json").write_text(json.dumps(plan))
    subprocess.run([sys.executable, str(generator), "update", str(work), "--architecture", "local-dist",
                    "--ci-mode", "none", "--no-release-overlay", "--native-package"],
                   cwd=work, env=env, check=True, timeout=90)
    with (work / "justfile").open("a") as f:
        f.write('\nstage $out:\n    cp -L /bin/echo "$out/echo" && chmod 755 "$out/echo"\n')
    subprocess.run([just, "package"], cwd=work, env=env, check=True, timeout=90)
    packages = work / "dist/packages"
    name = "native-linux-x86_64.zip"
    check(sorted(x.name for x in packages.glob("*.zip")) == [name], "unexpected/absent default package")
    dest = temp / "fresh extraction"
    with zipfile.ZipFile(packages / name) as archive:
        check(archive.namelist() == ["bin/echo"] and archive.testzip() is None, "unexpected/damaged archive")
        info = archive.getinfo("bin/echo")
        check(info.create_system == 3 and info.external_attr >> 16 == (stat.S_IFREG | 0o755),
              "lost Unix executable mode in ZIP")
        app = Path(archive.extract(info, dest))
        check(app.read_bytes() == Path("/bin/echo").read_bytes(), "extracted program differs from staged ELF")
        app.chmod(stat.S_IMODE(info.external_attr >> 16))  # zipfile does not restore modes.
    check(subprocess.check_output([str(app), "guest archive ran"], cwd=dest, env=env, timeout=10)
          == b"guest archive ran\n", "unexpected output from extracted executable")
print(f"PASS {a.host}: generated default {name}, extracted and ran bin/echo", flush=True)
