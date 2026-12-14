"""The headless Chromium harness, measurements and browser cleanup checks for generated reports."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import shutil
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from visual_harness import EXAMPLES, NODE, REPORT, TESTS, Scratch, fetcher_leftovers, no_fetcher_leftovers, remove_singleton, run_python, singleton_folder, sweep_fetcher_leftovers

# The first Chromium-family browser on PATH; these tests need its headless
# --dump-dom and DevTools protocol.
BROWSER = next((path for path in map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "microsoft-edge-stable", "microsoft-edge", "brave-browser")) if path), None)
NO_BROWSER = "no Chromium-family browser (Chrome, Chromium, Edge or Brave) is on PATH"

DRIVER = TESTS / "browser-drive.cjs"
# Elements wider than the window that no scrolling ancestor contains: what
# makes a page scroll sideways.
OVERFLOW = """
const vw = innerWidth, out = [];
const contained = el => { for (let p = el.parentElement; p; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if ((o === "auto" || o === "scroll" || o === "hidden" || o === "clip") && p.getBoundingClientRect().right <= vw + 1) return true; } return false; };
for (const el of document.querySelectorAll("[data-av-report] *")) { const r = el.getBoundingClientRect(); if (r.width && r.right > vw + 1 && !contained(el)) out.push(el.tagName.toLowerCase() + "." + String(el.className).split(" ")[0] + " right=" + Math.round(r.right)); }
return { scrollWidth: document.documentElement.scrollWidth, innerWidth: vw, offenders: out.slice(0, 8) };
"""
HOSTILE = '"\'><x-hostile id="h-browser">'
# Text crushed into a narrow column: an element whose own text (over 40 characters) wraps to four or more lines
# in a box under 200 pixels wide, as the decision rule's evidence once did beside a wide verdict.
CRAMPED = """
const out = [];
for (const el of document.querySelectorAll("[data-av-report] *")) {
  if (el.closest("[hidden], details:not([open]), svg, .av-sr, dialog:not([open])")) continue;
  const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join("").replace(/\\s+/g, " ").trim();
  if (own.length <= 40) continue;
  const style = getComputedStyle(el), rect = el.getBoundingClientRect();
  if (style.display === "none" || !rect.width) continue;
  if (rect.width <= 1 && el.closest(".av-frame-titles") && getComputedStyle(el.closest(".av-frame-titles")).clip !== "auto") continue;
  const lines = Math.round(rect.height / (parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.3));
  if (lines >= 4 && rect.width < 200) out.push(el.tagName.toLowerCase() + "." + String(el.className).split(" ")[0] + " " + Math.round(rect.width) + "px, " + lines + " lines: " + own.slice(0, 40));
}
return out.slice(0, 8);
"""

def kinds_trial(*, invalid: bool, hostile: bool = False) -> dict:
    """Two arms, two cases, three repeats: a required check that fails with a
    recorded detail, a judge failure, passes and (optionally) one timeout."""
    mark = HOSTILE if hostile else ""
    budget_check = f"within_budget{mark}"
    runs = []
    for case in ("budget", "reply"):
        for arm in ("a", "b"):
            for repeat in (1, 2, 3):
                run = {
                    "job": f"{case}__{arm}__r{repeat}{mark}", "scenario": case, "arm": arm, "repeat": repeat, "status": "ok",
                    "passed": True, "valid": True, "invalid_reason": None, "commands": 3 + repeat,
                    "seconds": 20.0 + repeat * 7 + (5 if arm == "b" else 0), "setup_seconds": 0.4, "checks_seconds": 0.2,
                    "usage": {"output_tokens": 200 + 40 * repeat, "input_tokens": 900}, "final_message_excerpt": f"Output {mark}{case} {arm} {repeat}.",
                }
                if case == "budget":
                    run["checks"] = {"results_correct": True, budget_check: True, "problems": "-"}
                    if arm == "a" and repeat == 1:
                        run["passed"] = False
                        run["checks"] = {"results_correct": True, budget_check: False, "problems": f"pricing-down: median 0.650 s, limit 0.400 s{mark}"}
                else:
                    run["checks"] = {"reply_written": True}
                    run["judge"] = {"verdict": "pass", "reason": f"Faithful {mark}reply."}
                    run["judge_seconds"] = 2.0
                    if arm == "a" and repeat == 2:
                        run["passed"] = False
                        run["judge"] = {"verdict": "fail", "reason": f"Invents a detail {mark}the source lacks."}
                    if invalid and arm == "b" and repeat == 3:
                        run.update(passed=None, valid=False, status="timeout", invalid_reason="timeout", checks={}, judge=None)
                runs.append(run)
    return {
        "name": f"kinds{mark}", "run_directory": "trials/kinds",
        "plan": {
            "arms": {"a": {"executor": "command", "model": "fictional"}, "b": {"executor": "command", "model": "fictional"}},
            "scenarios": [
                {"name": "budget", "prompt": "Make the page fast.", "required": ["results_correct", budget_check]},
                {"name": "reply", "prompt": "Reply to the note.", "judge": {"question": "Is the reply faithful?"}, "required": ["reply_written"]},
            ],
            "judge": {"executor": "command", "model": "fictional-judge"},
        },
        "runs": runs,
    }


def crowded_trial() -> dict:
    """1,152 runs with a count of three digits or more under every outcome: four arms, twelve cases and 24 repeats,
    every eighth run timed out and every third of the others failed (672 passed, 336 failed, 144 invalid)."""
    runs = []
    for i in range(4 * 12 * 24):
        arm, case, repeat = "abcd"[i % 4], f"c{i // 4 % 12 + 1:02d}", i // 48 + 1
        run = {"job": f"{case}__{arm}__r{repeat}", "scenario": case, "arm": arm, "repeat": repeat, "status": "ok", "valid": True, "invalid_reason": None, "passed": i % 3 != 0, "checks": {"reply_written": i % 3 != 0}}
        if i % 8 == 0:
            run.update(status="timeout", valid=False, invalid_reason="timeout", passed=None, checks={})
        runs.append(run)
    return {"name": "crowded", "runs": runs}


@unittest.skipUnless(BROWSER, NO_BROWSER)
class BrowserCase(unittest.TestCase):
    """Headless rendering of an assembled report, read back with --dump-dom."""

    def setUp(self) -> None:
        self._scratch = Scratch()
        self.dir = self._scratch.__enter__()

    def tearDown(self) -> None:
        self._scratch.__exit__(None, None, None)

    def build(self, *report_args: object) -> Path:
        page = self.dir / "report.html"
        built = run_python(REPORT, *report_args, "--output", page, "--replace")
        self.assertEqual(built.returncode, 0, built.stderr)
        return page

    def browse(self, page: Path, *, fragment: str = "", width: int = 1360, budget: int = 8000, timeout: int = 60) -> str:
        profile = self.dir / "profile"
        command = [BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars",
                   f"--user-data-dir={profile}", f"--window-size={width},900", f"--virtual-time-budget={budget}", "--dump-dom", page.as_uri() + fragment]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")  # Chrome refuses to run its sandbox as root, as in some CI containers
        before = singleton_folder(profile)
        with no_fetcher_leftovers(), subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True) as process:
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except BaseException as error:  # a timeout or Ctrl-C; a --dump-dom browser cannot be asked to close itself
                try:
                    os.killpg(process.pid, signal.SIGKILL)  # its own process group: a wrapper's descendants too
                except (AttributeError, OSError):
                    process.kill()
                with contextlib.suppress(subprocess.TimeoutExpired):
                    process.communicate(timeout=10)
                remove_singleton(profile, before)
                if isinstance(error, subprocess.TimeoutExpired):
                    self.fail(f"the browser did not finish within {timeout} seconds")
                raise
        self.assertEqual(process.returncode, 0, stderr[-2000:])
        self.assertIn("</html>", stdout, "the browser printed no document")
        return stdout

    def dump(self, *report_args: object, budget: int = 8000) -> str:
        return self.browse(self.build(*report_args), budget=budget)

    def trial_file(self, data: dict) -> Path:
        path = self.dir / "trial.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def drive(self, page: Path, *, width: int, fragment: str = "", script: str = "return null;", tab_to: str | None = None, tab_via: str | None = None, height: int = 900, media: str | None = None, reduced_motion: bool = False, no_local_storage: bool = False, downloads: Path | None = None) -> dict:
        """Run browser-drive.cjs: an exact viewport and real key presses over the DevTools protocol."""
        if not NODE:
            self.skipTest("node is not on PATH")
        script_file = self.dir / "drive-script.js"
        script_file.write_text(script, encoding="utf-8")
        command = [NODE, DRIVER, "--browser", BROWSER, "--profile", self.dir / "drive-profile", "--url", page.as_uri() + fragment, "--width", str(width), "--height", str(height), "--script", script_file]
        if downloads:
            command += ["--downloads", downloads]
        if tab_to:
            command += ["--tab-to", tab_to]
        if tab_via:
            command += ["--tab-via", tab_via]
        if media:
            command += ["--media", media]
        if reduced_motion:
            command.append("--reduced-motion")
        if no_local_storage:
            command.append("--no-local-storage")
        with no_fetcher_leftovers(), subprocess.Popen(list(map(str, command)), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            try:
                stdout, stderr = process.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                process.terminate()  # the driver closes its browser before it exits
                try:
                    process.communicate(timeout=30)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                self.fail("the driver did not finish within 180 seconds")
        result = subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        lines = result.stdout.strip().splitlines()
        self.assertTrue(lines, f"the driver printed nothing: {result.stderr[-2000:]}")
        out = json.loads(lines[-1])
        if "skip" in out:
            self.skipTest(out["skip"])
        self.assertNotIn("error", out, out.get("error"))
        self.assertEqual(out["stopped"], "closed", "the browser did not close itself when asked")
        if out["singleton"]:
            self.assertFalse(Path(out["singleton"]).exists(), "the browser left its singleton folder behind")
        self.assertEqual(out["width"], width, "the viewport was not emulated")
        return out


class DriverTest(BrowserCase):
    def browser_processes(self, profile: Path) -> list[str]:
        if not shutil.which("ps"):
            return []
        return [line for line in subprocess.run(["ps", "-A", "-o", "args="], capture_output=True, text=True).stdout.splitlines() if str(profile) in line]

    def test_a_dumped_page_leaves_nothing_behind(self) -> None:
        before = fetcher_leftovers()
        self.dump("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json")
        sweep_fetcher_leftovers()
        self.assertEqual(sorted(map(str, fetcher_leftovers() - before)), [], "the browser left empty fetcher folders in the temp directory")
        self.assertEqual(self.browser_processes(self.dir / "profile"), [], "a browser process outlived the dump")

    def test_a_driven_browser_closes_itself_and_leaves_nothing_behind(self) -> None:
        before = fetcher_leftovers()
        out = self.drive(self.build("--trial", EXAMPLES / "fictional-trial.json", "--narrative", EXAMPLES / "fictional-narrative.json"), width=390)
        if sys.platform.startswith("linux"):  # where the profile is known to keep a SingletonSocket link
            self.assertIsNotNone(out["singleton"], "the driver could not find the browser's singleton folder to check")
        sweep_fetcher_leftovers()
        self.assertEqual(sorted(map(str, fetcher_leftovers() - before)), [], "the drive left empty fetcher folders in the temp directory")
        self.assertEqual(self.browser_processes(self.dir / "drive-profile"), [], "a browser process outlived the drive")

    @unittest.skipUnless(hasattr(signal, "SIGTERM") and os.name == "posix", "needs POSIX signals")
    def stop_drive_midway(self, *, freeze_browser: bool = False) -> tuple[Path | None, list[int]]:
        """Start a drive that never finishes on its own, optionally freeze its
        browser so it answers nothing, not even Browser.close, then SIGTERM
        the driver. Returns the browser's singleton folder and the browser
        processes the driver left running, which this then kills."""
        if not NODE:
            self.skipTest("node is not on PATH")
        page, profile = self.build("--trial", EXAMPLES / "fictional-trial.json"), self.dir / "drive-profile"
        script_file = self.dir / "drive-script.js"
        script_file.write_text("await new Promise(() => {});", encoding="utf-8")
        with no_fetcher_leftovers(), subprocess.Popen([NODE, str(DRIVER), "--browser", BROWSER, "--profile", str(profile), "--url", page.as_uri(), "--script", str(script_file)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
            singleton = None
            for _ in range(300):
                if process.poll() is not None:  # the driver ended on its own: a skip or an error
                    stdout, stderr = process.communicate()
                    out = json.loads(stdout.strip().splitlines()[-1]) if stdout.strip() else {}
                    if "skip" in out:
                        self.skipTest(out["skip"])
                    self.fail(f"the driver ended before it was stopped: {stdout[-500:]}{stderr[-500:]}")
                try:
                    singleton = Path(os.readlink(profile / "SingletonSocket")).parent
                    break
                except OSError:
                    time.sleep(0.1)
            time.sleep(1)  # the page is loading and the browser is busy
            survivors: list[int] = []
            try:
                if freeze_browser:
                    states: list[str] = []
                    for _ in range(50):  # a process in uninterruptible sleep (D) stops only once it wakes
                        pids = self.browser_pids(profile, but=process.pid)
                        for pid in pids:
                            with contextlib.suppress(OSError):
                                os.kill(pid, signal.SIGSTOP)
                        states = subprocess.run(["ps", "-o", "stat=", "-p", ",".join(map(str, pids))], capture_output=True, text=True).stdout.split() if pids else []
                        if states and all(state.startswith("T") for state in states):
                            break
                        time.sleep(0.1)
                    self.assertTrue(states and all(state.startswith("T") for state in states), f"the browser was not frozen: {states}")
                process.send_signal(signal.SIGTERM)
                process.communicate(timeout=60)
            finally:
                survivors = self.browser_pids(profile, but=process.pid)  # none, unless the driver failed to stop them
                for pid in survivors:
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
        self.assertNotEqual(process.returncode, 0)
        return singleton, survivors

    def browser_pids(self, profile: Path, *, but: int) -> list[int]:
        if not shutil.which("ps"):
            return []
        rows = subprocess.run(["ps", "-A", "-o", "pid=", "-o", "args="], capture_output=True, text=True).stdout.splitlines()
        return [pid for pid in (int(row.split(None, 1)[0]) for row in rows if str(profile) in row) if pid not in (but, os.getpid())]

    @unittest.skipUnless(hasattr(signal, "SIGTERM") and os.name == "posix", "needs POSIX signals")
    def test_a_driver_that_is_stopped_midway_closes_its_browser_first(self) -> None:
        before = fetcher_leftovers()
        singleton, survivors = self.stop_drive_midway()
        self.assertIsNotNone(singleton, "the browser never started")
        self.assertFalse(singleton.exists(), "the stopped driver's browser left its singleton folder behind")
        sweep_fetcher_leftovers()
        self.assertEqual(sorted(map(str, fetcher_leftovers() - before)), [], "the stopped driver left empty fetcher folders")
        self.assertEqual(survivors, [], "a browser process outlived the stopped driver")

    @unittest.skipUnless(hasattr(signal, "SIGSTOP") and os.name == "posix" and shutil.which("ps"), "needs POSIX signals and ps")
    def test_a_browser_that_will_not_close_is_killed_and_leaves_nothing_behind(self) -> None:
        before = fetcher_leftovers()
        singleton, survivors = self.stop_drive_midway(freeze_browser=True)
        self.assertIsNotNone(singleton, "the browser never started")
        self.assertFalse(singleton.exists(), "the killed browser left its singleton folder behind")
        sweep_fetcher_leftovers()
        self.assertEqual(sorted(map(str, fetcher_leftovers() - before)), [], "the killed browser left empty fetcher folders")
        self.assertEqual(survivors, [], "a browser process outlived the kill")

    def test_a_dump_that_never_finishes_is_killed_and_leaves_nothing_behind(self) -> None:
        page = self.dir / "never-loads.html"
        before = fetcher_leftovers()
        with socket.create_server(("127.0.0.1", 0)) as server:  # takes connections and never answers, so the page never loads
            page.write_text(f'<!doctype html><img src="http://127.0.0.1:{server.getsockname()[1]}/never">', encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "did not finish within 8 seconds"):
                self.browse(page, timeout=8)
        link = self.dir / "profile" / "SingletonSocket"
        if sys.platform.startswith("linux"):  # where the profile is known to keep a SingletonSocket link
            self.assertTrue(link.is_symlink(), "the killed browser left no singleton link to check")
        if link.is_symlink():
            self.assertFalse(Path(os.readlink(link)).parent.exists(), "the killed browser left its singleton folder behind")
        sweep_fetcher_leftovers()
        self.assertEqual(sorted(map(str, fetcher_leftovers() - before)), [], "the killed browser left empty fetcher folders")
        self.assertEqual(self.browser_processes(self.dir / "profile"), [], "a browser process outlived the kill")


@unittest.skipUnless(os.name == "posix" and NODE and shutil.which("sh") and shutil.which("ps"), "needs POSIX, node, sh and ps")
class DriverStopTest(unittest.TestCase):
    """browser-drive.cjs stops everything its launcher started, whatever the launcher does."""

    def test_a_launcher_that_exits_at_once_leaves_nothing_running(self) -> None:
        marker = f"av-drive-stop-{os.getpid()}"
        with Scratch() as scratch:
            # A stand-in for a wrapper that starts the browser in the background
            # and exits: it never opens a DevTools port, so the drive fails, and
            # what it started must not outlive the driver.
            launcher = scratch / "launcher"
            launcher.write_text(f"#!/bin/sh\nsh -c 'sleep 300; :' {marker} &\nexit 0\n", encoding="utf-8")
            launcher.chmod(0o755)
            result = subprocess.run([NODE, str(DRIVER), "--browser", str(launcher), "--profile", str(scratch / "profile"), "--url", "about:blank"], capture_output=True, text=True, timeout=90)
        out = json.loads(result.stdout.strip().splitlines()[-1])
        if "skip" in out:
            self.skipTest(out["skip"])
        self.assertIn("error", out)
        running = [line for line in subprocess.run(["ps", "-A", "-o", "args="], capture_output=True, text=True).stdout.splitlines() if marker in line]
        self.assertEqual(running, [], "a process the launcher started outlived the driver")

    def test_only_the_singleton_folder_this_launch_made_is_removed(self) -> None:
        """A browser that never answers is stopped without Browser.close, so the
        driver removes the singleton folder its profile's link names: only one
        this launch made and the link names by an absolute path."""
        with Scratch() as scratch:
            for case in ("own", "earlier", "relative"):
                profile, folder = scratch / f"profile-{case}", scratch / f"com.example.Test.{case}"
                profile.mkdir()
                target = os.path.relpath(folder / "SingletonSocket", profile) if case == "relative" else str(folder / "SingletonSocket")
                make = f"mkdir {shlex.quote(str(folder))} && touch {shlex.quote(str(folder))}/SingletonSocket {shlex.quote(str(folder))}/SingletonCookie && ln -s {shlex.quote(target)} \"$p/SingletonSocket\"\n"
                if case == "earlier":  # another browser's, there before this launch
                    subprocess.run(["sh", "-c", make.replace("$p", str(profile))], check=True)
                    make = ""
                # A stand-in for a browser that makes its singleton folder and a
                # DevTools port nothing answers on, then exits.
                launcher = scratch / f"launcher-{case}"
                launcher.write_text("#!/bin/sh\nfor a; do case \"$a\" in --user-data-dir=*) p=\"${a#--user-data-dir=}\";; esac; done\n" + make + "printf '1\\n/devtools/browser/none\\n' > \"$p/DevToolsActivePort\"\n", encoding="utf-8")
                launcher.chmod(0o755)
                started = time.monotonic()
                result = subprocess.run([NODE, str(DRIVER), "--browser", str(launcher), "--profile", str(profile), "--url", "about:blank"], capture_output=True, text=True, timeout=90, cwd=profile)
                elapsed = time.monotonic() - started
                out = json.loads(result.stdout.strip().splitlines()[-1])
                if "skip" in out:
                    self.skipTest(out["skip"])
                self.assertNotEqual(out["stopped"], "closed", case)
                self.assertLess(elapsed, 5, "the driver lingered after its browser had stopped")  # nothing answered, so no wait was needed
                self.assertEqual(folder.exists(), case != "own", f"the {case} singleton folder was {'kept' if case == 'own' else 'removed'}")


@unittest.skipUnless(hasattr(os, "getuid") and hasattr(os, "symlink"), "the cleanup recognises folders by owner and links, which needs POSIX")
class CleanupTest(unittest.TestCase):
    def test_a_fetcher_folder_outlives_the_span_a_running_browser_keeps_it(self) -> None:
        """A running Chrome removed its own fetcher folder 3.1 seconds after
        making it (measured), so the cleanup must not take one sooner, and must
        take one whose browser has ended."""
        gone: list[float] = []
        def watch(folder: Path) -> None:
            while folder.exists():
                time.sleep(0.02)
            gone.append(time.time())
        with no_fetcher_leftovers():
            folder = Path(tempfile.mkdtemp(prefix="com.example.Test.test_url_fetcher_.", dir=tempfile.gettempdir()))
            self.addCleanup(lambda: folder.exists() and folder.rmdir())
            made = folder.stat().st_mtime
            watcher = threading.Thread(target=watch, args=(folder,), daemon=True)
            watcher.start()
        sweep_fetcher_leftovers()
        watcher.join(5)
        self.assertTrue(gone, "the left-over fetcher folder was not removed")
        self.assertGreaterEqual(gone[0] - made, 3.1, "the folder was removed while a running browser could still remove it itself")

    def test_only_a_killed_browsers_own_singleton_folder_is_removed(self) -> None:
        """A killed browser's singleton folder holds SingletonSocket and
        SingletonCookie and is named by its profile's SingletonSocket link."""
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            def setup(name: str, *, extra: bool = False, relative: bool = False) -> tuple[Path, Path]:
                folder, profile = root / f"com.example.Test.{name}", root / f"profile-{name}"
                folder.mkdir(); profile.mkdir()
                (folder / "SingletonSocket").touch(); (folder / "SingletonCookie").touch()
                if extra:
                    (folder / "notes.txt").touch()
                os.symlink(os.path.relpath(folder / "SingletonSocket", profile) if relative else folder / "SingletonSocket", profile / "SingletonSocket")
                return folder, profile
            folder, profile = setup("own")
            remove_singleton(profile, None)
            self.assertFalse(folder.exists(), "the killed browser's own singleton folder was kept")
            folder, profile = setup("busy", extra=True)
            remove_singleton(profile, None)
            self.assertTrue(folder.exists(), "a singleton folder that holds more than the browser's entries was removed")
            folder, profile = setup("relative", relative=True)
            self.addCleanup(os.chdir, os.getcwd())
            os.chdir(profile)  # where the relative link would resolve to the folder
            remove_singleton(profile, None)
            self.assertTrue(folder.exists(), "a singleton folder named by a relative link was removed")
            folder, profile = setup("earlier")
            remove_singleton(profile, folder)
            self.assertTrue(folder.exists(), "a singleton folder the link named before the browser started was removed")

if __name__ == "__main__":
    unittest.main()
