"""The real clients install a selection that starts disabled, turn it off once, and keep the user's later choice."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "agent_plugins.py"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@unittest.skipUnless(os.environ.get("PLUGIN_PORT_LIVE") == "1", "set PLUGIN_PORT_LIVE=1 for native plugin lifecycle tests")
class StartsDisabledLiveTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="agent-plugins-live-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.market, self.home = self.root / "market", self.root / "home"
        self.environment = {
            "HOME": str(self.home), "PATH": os.environ["PATH"], "CODEX_HOME": str(self.home / ".codex"), "CLAUDE_CONFIG_DIR": str(self.home / ".claude"),
            "XDG_STATE_HOME": str(self.root / "state"), "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        }
        names = ("starts-on", "starts-off")
        for name in names:
            for host in ("codex", "claude"):
                write(self.market / f"plugins/{name}/.{host}-plugin/plugin.json", json.dumps({"name": name, "version": "1.0.0", "description": "Inert fixture."}))
            write(self.market / f"plugins/{name}/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: Inert fixture.\n---\nDo nothing.\n")
        write(self.market / ".claude-plugin/marketplace.json", json.dumps({"name": "fixture", "owner": {"name": "fixture"}, "plugins": [
            {"name": name, "source": f"./plugins/{name}", "description": "Inert fixture."} for name in names]}))
        write(self.market / ".agents/plugins/marketplace.json", json.dumps({"name": "fixture", "plugins": [
            {"name": name, "source": {"source": "local", "path": f"./plugins/{name}"}, "policy": {"installation": "AVAILABLE"}} for name in names]}))
        write(self.home / ".codex/config.toml", "# written by the user\n[tui]\nnotifications = true  # kept\n")

    def reconcile(self, client: str, command: str) -> None:
        if os.environ.get(f"PLUGIN_PORT_{command.upper()}") != "1" or shutil.which(command) is None:
            self.skipTest(f"set PLUGIN_PORT_{command.upper()}=1 with {command} on PATH")
        spec = {"marketplace": "fixture", "platforms": ["linux", "darwin", "windows"], "registration": {"mode": "source", "source": str(self.market)},
                "selection": {"mode": "include", "plugins": ["starts-on", {"name": "starts-off", "default_enabled": False}]}}
        write(self.root / "manifest.json", json.dumps({
            "schema_version": 5, "resource": "agent-plugins",
            "policies": {"enabled_unmanaged_plugins": "preserve", "externally_managed_plugins": [], "externally_managed_marketplaces": {}},
            "marketplaces": [{"id": "fixture", "provenance": {"kind": "platform-official", "evidence_url": "https://example.com/fixture"}, "clients": {client: spec}}]}))

        def run(argv: list[str]) -> str:
            result = subprocess.run(argv, env=self.environment, cwd=self.root, capture_output=True, text=True, timeout=180, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout

        def enabled() -> dict[str, bool]:
            listing = json.loads(run([command, "plugin", "list", "--json"]))
            entries = listing["installed"] if isinstance(listing, dict) else listing
            return {name: item["enabled"] for item in entries if (name := (item.get("pluginId") or item["id"])).endswith("@fixture")}

        setup = [sys.executable, "-B", str(ENGINE), "--manifest", str(self.root / "manifest.json"), "--home", str(self.home), "--client", client]
        run(setup)
        self.assertEqual(enabled(), {"starts-on@fixture": True, "starts-off@fixture": False})
        run([*setup, "--verify-only"])
        # Both clients turn a plugin on when it is installed again, which stands in for the user's choice here.
        run([command, "plugin", *(("install", "starts-off@fixture") if command == "claude" else ("add", "starts-off@fixture"))])
        run(setup)
        self.assertEqual(enabled(), {"starts-on@fixture": True, "starts-off@fixture": True})

    def test_claude(self) -> None:
        self.reconcile("claude-code", "claude")

    def test_codex_keeps_the_rest_of_its_configuration(self) -> None:
        self.reconcile("codex", "codex")
        text = (self.home / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("# written by the user\n[tui]\nnotifications = true  # kept\n", text)
        self.assertEqual(set(tomllib.loads(text)["plugins"]), {"starts-on@fixture", "starts-off@fixture"})


if __name__ == "__main__":
    unittest.main()
