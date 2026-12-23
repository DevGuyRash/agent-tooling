"""Checks that the package is whole and that both hosts can load it. They say nothing about how well an agent models."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
CONVERTER = REPO / "scripts" / "plugin_port.py"
SKILLS = sorted(path.parent for path in PLUGIN.glob("skills/*/SKILL.md"))


def manifest(host):
    return json.loads((PLUGIN / f".{host}-plugin" / "plugin.json").read_text(encoding="utf-8"))


class PackageTests(unittest.TestCase):
    def test_manifests_agree(self):
        codex, claude = manifest("codex"), manifest("claude")
        for key in ("name", "version", "description", "author", "license"):
            self.assertEqual(codex[key], claude[key], key)
        self.assertEqual(codex["name"], PLUGIN.name)
        self.assertEqual(codex["interface"]["displayName"], claude["displayName"])
        self.assertTrue((PLUGIN / codex["skills"]).is_dir())

    def test_every_skill_can_be_found_and_chosen(self):
        self.assertEqual([skill.name for skill in SKILLS], ["game-asset-animation", "game-asset-effects", "game-asset-lighting", "game-asset-mesh", "game-asset-review", "game-asset-shape",
                                                             "game-asset-texture", "game-assets"])
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                _, metadata, body = (skill / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
                metadata = yaml.safe_load(metadata)
                self.assertEqual(metadata["name"], skill.name)
                self.assertTrue(0 < len(metadata["description"]) <= 1024)
                heading = re.search(r"(?m)^# ([^\n]+)$", body).group(1)
                display = yaml.safe_load((skill / "agents" / "openai.yaml").read_text(encoding="utf-8"))
                self.assertEqual(display["interface"]["display_name"], heading)
                self.assertIn(f"${skill.name} ", display["interface"]["default_prompt"])

    def test_links_resolve_inside_the_plugin(self):
        for path in PLUGIN.rglob("*.md"):
            for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
                if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                    continue
                resolved = (path.parent / target.split("#", 1)[0]).resolve()
                self.assertTrue(resolved.is_relative_to(PLUGIN), (path, target))
                self.assertTrue(resolved.exists(), (path, target))

    def test_every_paragraph_and_step_has_its_own_line(self):
        """A lost line break turns two steps into one, and an agent then follows only the first."""
        def prose(line):
            return line.strip() and not re.match(r" {4}|\s*([-*+|#>]|\d+\.|!\[)", line)

        for path in PLUGIN.rglob("*.md"):
            text = path.read_text(encoding="utf-8").split("\n---\n", 1)[-1]
            lines = re.sub(r"(?ms)^```.*?^```$", "", text).split("\n")
            for line, following in zip(lines, lines[1:]):
                with self.subTest(file=path.name, line=line[-60:]):
                    self.assertNotRegex(line, r"[.!?:)]\d+\. [A-Z]")
                    self.assertFalse(prose(line) and prose(following), "paragraphs need a blank line between them")

    def test_the_check_of_a_pull_request_runs_every_kind_of_test(self):
        """One that isn't named in there never runs. A whole file can be, or every part of it, or one of its classes where no Blender is needed."""
        jobs = {name: job for file in (REPO / ".github" / "workflows").glob(f"{PLUGIN.name}*.yml") for name, job in yaml.safe_load(file.read_text(encoding="utf-8"))["jobs"].items()}
        parts, bare = {}, " ".join(step.get("run", "") for job in ("package", "systems") for step in jobs[job]["steps"])
        for entry in jobs["tests"]["strategy"]["matrix"]["tests"]:
            *names, part = entry.split() if "/" in entry else (*entry.split(), "1/1")
            for name in names:
                parts.setdefault(name, []).append(part)
        for path in sorted({*PLUGIN.glob("tests/test_*.py")} - {Path(__file__).resolve()}):  # this one is found by its name
            some = parts.get(path.stem.removeprefix("test_tools_"), [])
            if some and some == [f"{k}/{len(some)}" for k in range(1, len(some) + 1)]:
                continue
            for name in re.findall(r"(?m)^class (\w+)\(unittest\.TestCase\):", path.read_text(encoding="utf-8")):
                with self.subTest(file=path.stem, tests=name):
                    self.assertRegex(bare, rf"\b{path.stem}(?![\w.])|\b{path.stem}\.{name}\b")

    def test_both_marketplaces_list_this_version(self):
        for host, catalogue in (("codex", ".agents/plugins/marketplace.json"), ("claude", ".claude-plugin/marketplace.json")):
            entries = [entry for entry in json.loads((REPO / catalogue).read_text(encoding="utf-8"))["plugins"] if entry["name"] == PLUGIN.name]
            self.assertEqual(len(entries), 1, host)
            source = entries[0]["source"]
            self.assertEqual(source["path"] if isinstance(source, dict) else source, f"./plugins/{PLUGIN.name}")
            self.assertEqual(entries[0].get("version", manifest(host)["version"]), manifest(host)["version"])

    @unittest.skipUnless(shutil.which("bash") and shutil.which("sha256sum"), "takes what GitHub's Linux has")
    def test_a_mark_goes_by_everything_that_a_job_runs_with(self):
        """What passed isn't run again on GitHub with just the same, so anything that can make it come out otherwise has to make another mark. These are the very lines that work that out there."""
        job = yaml.safe_load((REPO / ".github" / "workflows" / f"{PLUGIN.name}-tools.yml").read_text(encoding="utf-8"))["jobs"]["tests"]
        goes, passed = (next(step for step in job["steps"] if step.get("id") == name) for name in ("goes", "passed"))
        self.assertIn("steps.goes.outputs.by", passed["with"]["key"])
        flow, home = f".github/workflows/{PLUGIN.name}-tools.yml", f"plugins/{PLUGIN.name}"
        with tempfile.TemporaryDirectory() as folder:
            repo, tools = Path(folder, "repo"), Path(folder, "tools")

            def write(name, text):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(text, encoding="utf-8")

            for name in flow, f"{home}/skills/game-assets/scripts/show.py", f"{home}/tests/part.py", f"{home}/tests/rigs/models.py", f"{home}/tests/test_tools_film.py", f"{home}/tests/test_tools_look.py", f"{home}/tests/test_tools_own.py":
                write(name, "as it was")
            tools.mkdir()
            for name, says in ("snap", "SNAP"), ("python3", "PYTHON"):
                (tools / name).write_text(f'#!/bin/sh\nprintf "%b" "${says}"\n', encoding="utf-8")
                (tools / name).chmod(0o755)
            subprocess.run(["git", "init", "-q", repo], check=True)

            def mark(**now):
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                out = Path(folder, "out.txt")
                env = {**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "TESTS": "film look", "CHANNEL": "4.5lts/stable", "GITHUB_OUTPUT": str(out), "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1",
                       "ImageOS": "ubuntu24", "ImageVersion": "1", "PYTHON": "Python 3.12.3", "SNAP": "channels:\\n  latest/stable: 5.3.1 2026-12-15 (7203) 460MB\\n  4.5lts/stable: 4.5.18 2026-12-10 (7190) 420MB\\n", **now}
                done = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", goes["run"]], cwd=repo, env=env, text=True, capture_output=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                (repo / "goes-by.txt").unlink()
                said = out.read_text(encoding="utf-8")
                out.unlink()
                return re.fullmatch(r"by=([0-9a-f]{40})\n", said)[1]

            usual = mark()
            self.assertEqual(mark(), usual)
            blender = "channels:\\n  latest/stable: 5.3.1 2026-12-15 (7203) 460MB\\n  4.5lts/stable: {} 2026-12-10 ({}) 420MB\\n"
            for what, now in ("another Blender", dict(SNAP=blender.format("4.5.19", 7190))), ("the same Blender built anew", dict(SNAP=blender.format("4.5.18", 7191))), ("another Python", dict(PYTHON="Python 3.12.4")), ("another image", dict(ImageVersion="2")):
                with self.subTest(what):
                    self.assertNotEqual(mark(**now), usual)
            self.assertNotEqual(mark(SNAP=""), mark(SNAP="", GITHUB_RUN_ID="2"), "nobody knows with which Blender that was")
            for name in flow, f"{home}/skills/game-assets/scripts/show.py", f"{home}/tests/part.py", f"{home}/tests/rigs/models.py", f"{home}/tests/test_tools_film.py", f"{home}/tests/test_tools_look.py":
                with self.subTest(name):
                    write(name, "otherwise")
                    self.assertNotEqual(mark(), usual)
                    write(name, "as it was")
            write(f"{home}/tests/test_tools_own.py", "otherwise")
            self.assertEqual(mark(), usual)

    def test_both_hosts_survive_a_round_trip(self):
        for host in ("codex", "claude"):
            with self.subTest(host=host), tempfile.TemporaryDirectory(prefix="gde-port-") as scratch:
                done = subprocess.run([sys.executable, str(CONVERTER), "roundtrip", str(PLUGIN), "--to", host, "--tmp", scratch],
                                      capture_output=True, text=True, timeout=180, check=False)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                for original in (PLUGIN / "skills").rglob("*.py"):
                    copy = Path(scratch, f"{PLUGIN.name}-{host}", original.relative_to(PLUGIN))
                    self.assertEqual(copy.read_bytes(), original.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
