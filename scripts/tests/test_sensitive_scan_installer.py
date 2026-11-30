"""Run with python3 -m unittest scripts.tests.test_sensitive_scan_installer.

Replay the workflow's install step with real Bash/curl on loopback. No real
Gitleaks, releases, runner installation paths, or secret scan inputs are used.
"""

from collections import Counter
import gzip
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import unittest


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/sensitive-scan.yml"
SCAN_STUB = b"#!/bin/sh\nprintf 'scan\\n' >> \"$TEST_SCAN_MARKER\"\n"


def installer():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    tag = re.search(r'^\s+GITLEAKS_VERSION: "(v[\w.-]+)"$', workflow, re.M)[1]
    step = workflow.split("      - name: Install gitleaks\n", 1)[1]
    step = step.split("      - name: Run sensitive scan\n", 1)[0]
    block = step.split("        run: |\n", 1)[1]
    shell = "\n".join(line[10:] for line in block.splitlines() if line.startswith(" " * 10))
    for source, fixture in (
        ("tag='${{ steps.gitleaks.outputs.tag }}'", "tag=" + shlex.quote(tag)),
        ('base="https://github.com/gitleaks/gitleaks/releases/download/${tag}"',
         'base="$TEST_RELEASE_BASE"'),
        ('sudo mv "$workdir/gitleaks" /usr/local/bin/gitleaks',
         'mv "$workdir/gitleaks" "$TEST_INSTALL_DIR/gitleaks"'),
    ):
        if shell.count(source) != 1:
            raise AssertionError(f"Update the harness boundary for: {source}")
        shell = shell.replace(source, fixture)
    if any(text in shell for text in ("https://", "sudo ", "/usr/local/bin")):
        raise AssertionError("Installer fixture must use local buffers and loopback only")
    return tag, shell + "\n"


def release_files(tag):
    archive = f"gitleaks_{tag[1:]}_linux_x64.tar.gz"
    checksums = f"gitleaks_{tag[1:]}_checksums.txt"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        item = tarfile.TarInfo("gitleaks")
        item.mode = 0o755
        item.size = len(SCAN_STUB)
        tar.addfile(item, io.BytesIO(SCAN_STUB))
    content = gzip.compress(buf.getvalue(), mtime=0)
    checksum = f"{sha256(content).hexdigest()}  {archive}\n".encode()
    return archive, checksums, {archive: content, checksums: checksum}


@unittest.skipUnless(
    all(shutil.which(command, path=os.defpath) for command in ("bash", "curl", "tar", "sha256sum")),
    "requires Bash, curl, tar and sha256sum on PATH",
)
class SensitiveScanInstallerTests(unittest.TestCase):
    def exercise(self, archive_plan, sums_plan, expected, expected_attempts):
        tag, script = installer()
        archive, checksums, bodies = release_files(tag)
        plans = {archive: archive_plan, checksums: sums_plan}
        route = f"/releases/{tag}/"
        attempts = Counter()
        generations = {archive: [], checksums: []}

        class Release(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                name = url.path.rsplit("/", 1)[-1]
                if name not in plans:
                    self.send_error(404)
                    return
                if url.path == route + name:
                    attempts[name] += 1
                    self.send_response(302)
                    self.send_header("Location", f"/signed/{name}?generation={attempts[name]}")
                    self.end_headers()
                    return
                if url.path != f"/signed/{name}":
                    self.send_error(404)
                    return
                generation = int(parse_qs(url.query)["generation"][0])
                generations[name].append(generation)
                plan = plans[name]
                mode = plan[min(generation, len(plan)) - 1]
                if isinstance(mode, int):
                    self.send_response(mode)
                    self.end_headers()
                    return
                payload = bodies[name]
                if mode == "bad-archive":
                    payload = b"unexpected archive bytes\n"
                elif mode == "wrong-checksum":
                    payload = f"{'0' * 64}  {archive}\n".encode()
                elif mode == "missing-checksum":
                    payload = b"no matching checksums\n"
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload[:len(payload) // 2] if mode == "partial" else payload)

            def log_message(self, *_args):
                pass

        with TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Release) as server:
            home = Path(temp)
            tmp = home / "tmp"
            tmp.mkdir()
            binary = home / "gitleaks"
            marker = home / "scan.marker"
            env = {
                "HOME": str(home), "TMPDIR": str(tmp), "PATH": os.defpath, "NO_PROXY": "127.0.0.1",
                "TEST_RELEASE_BASE": f"http://127.0.0.1:{server.server_port}{route[:-1]}",
                "TEST_INSTALL_DIR": str(home), "TEST_SCAN_MARKER": str(marker),
            }
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
            thread.start()
            try:
                result = subprocess.run(["bash", "-c", script], cwd=home, env=env,
                                        capture_output=True, text=True, timeout=25)
            finally:
                server.shutdown()
                thread.join(timeout=2)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual((attempts[archive], attempts[checksums]), expected_attempts)
            # A retry follows a new redirect from the release URL, not the old signed URL.
            for name in plans:
                self.assertEqual(generations[name], list(range(1, attempts[name] + 1)))
                if attempts[name]:
                    self.assertIn(f"Downloading Gitleaks release file: {name}", result.stdout)
            if expected == 0:
                self.assertEqual(binary.read_bytes(), SCAN_STUB)
                subprocess.run([binary, "detect"], cwd=home, env=env, check=True, timeout=3)
                self.assertEqual(marker.read_text(encoding="utf-8"), "scan\n")
            else:
                self.assertFalse(binary.exists(), "Failed install must not leave a runnable scanner")
                self.assertFalse(marker.exists())
                if expected == 1:
                    self.assertIn("Error: checksum ", result.stderr)

    def test_healthy_assets_use_one_request_each(self):
        self.exercise(["ok"], ["ok"], 0, (1, 1))

    def test_each_release_file_retries_a_transient_618(self):
        for asset, checksum, attempts in (([618, "ok"], ["ok"], (2, 1)),
                                          (["ok"], [618, "ok"], (1, 2))):
            with self.subTest(asset=asset, checksum=checksum):
                self.exercise(asset, checksum, 0, attempts)

    def test_exhaustion_is_bounded_and_does_not_scan(self):
        for asset, checksum, attempts in (([618], ["ok"], (3, 0)),
                                          (["ok"], [618], (1, 3)),
                                          ([404], ["ok"], (3, 0))):
            with self.subTest(asset=asset, checksum=checksum):
                self.exercise(asset, checksum, 22, attempts)

    def test_partial_transfer_is_replaced_before_checksum(self):
        self.exercise(["partial", "ok"], ["ok"], 0, (2, 1))

    def test_retry_never_weakens_checksum_gate(self):
        for asset, checksum, attempts in (([618, "bad-archive", "ok"], ["ok"], (2, 1)),
                                          (["bad-archive"], ["ok"], (1, 1)),
                                          (["ok"], ["wrong-checksum"], (1, 1)),
                                          (["ok"], ["missing-checksum"], (1, 1))):
            with self.subTest(asset=asset, checksum=checksum):
                self.exercise(asset, checksum, 1, attempts)
