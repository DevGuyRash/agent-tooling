"""Checks that the package is whole and that both hosts can load it. They say nothing about how well an agent models."""
from __future__ import annotations

import json
import re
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
