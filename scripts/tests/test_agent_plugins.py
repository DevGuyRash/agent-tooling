from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
import unittest
import unittest.mock
from pathlib import Path

from scripts import agent_plugins, install_all

REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE = REPO_ROOT / "scripts" / "agent_plugins.py"
GIT = "/usr/bin/git" if Path("/usr/bin/git").is_file() else "git"

# A fake native client. Its whole state is one JSON file; every call is logged.
FAKE_CLI = r'''#!{python}
import json, os, sys
from pathlib import Path
client = {client!r}
state_path = Path(os.environ["FAKE_STATE"]) / f"{{client}}.json"
state = json.loads(state_path.read_text())
args = sys.argv[1:]
with open(Path(os.environ["FAKE_STATE"]) / "calls.jsonl", "a") as log:
    log.write(json.dumps([client, *args]) + "\n")
if state.get("cancel") or state.get("cancel_after") in state["installed"]:
    import signal
    os.kill(os.getppid(), signal.SIGTERM)
def save():
    state_path.write_text(json.dumps(state))
def fail_if(key):
    if key in state.get("fail", {{}}):
        sys.stderr.write(state["fail"][key] + "\n")
        sys.exit(1)
def entry(plugin, data):
    name, market = plugin.split("@")
    if client == "codex":
        return {{"pluginId": plugin, "name": name, "marketplaceName": market, "version": data["version"], "enabled": data["enabled"], "installed": True,
                **({{"installPath": data["root"]}} if data.get("root") else {{}})}}
    return {{"id": plugin, "version": data["version"], "scope": data.get("scope", "user"), "enabled": data["enabled"],
            **({{"projectPath": data["projectPath"]}} if "projectPath" in data else {{}}),
            **({{"errors": data["errors"]}} if data.get("errors") else {{}})}}
def install(plugin, **fields):
    state["installed"][plugin] = {{"version": latest(plugin), "enabled": plugin not in state.get("author_disabled", []), **fields}}
    for needed in state.get("dependencies", {{}}).get(plugin, []):
        state["installed"].setdefault(needed, {{"version": latest(needed), **fields}})["enabled"] = True
    save()
def refusal(plugin):
    holders = [p for p, needed in state.get("dependencies", {{}}).items() if plugin in needed and state["installed"].get(p, {{}}).get("enabled")]
    return state.get("fail", {{}}).get("disable:" + plugin) or (f"{{plugin}} is still required by {{holders[0]}}" if holders else None)
def latest(plugin):
    name, market = plugin.split("@")
    return state["catalog"][market][name]
def mutate(key):
    if key in state.get("additional", {{}}):
        state["extra_entries"] = state["additional"][key]
        save()
    if key in state.get("mutations", {{}}):
        state["installed"].update(state["mutations"][key])
        save()
if args[:3] == ["plugin", "marketplace", "list"] and client == "codex" and state.get("missing_snapshots"):
    sys.stderr.write("Error: failed to load marketplace(s):\n" + "".join(
        f"- `{{name}}` at /home/.codex/.tmp/marketplaces/{{name}}: marketplace root does not contain a supported manifest\n"
        for name in state["missing_snapshots"]))
    sys.exit(1)
elif args[:3] == ["plugin", "marketplace", "list"]:
    if client == "codex":
        print(json.dumps({{"marketplaces": [{{"name": n, "marketplaceSource": {{"source": s}}}} for n, s in state["marketplaces"].items()]}}))
    else:
        print(json.dumps([{{"name": n, "repo": s, **({{"installLocation": state["locations"][n]}} if n in state.get("locations", {{}}) else {{}})}}
                          for n, s in state["marketplaces"].items()]))
elif args[:3] == ["plugin", "marketplace", "add"]:
    source = args[3].split("@")[0] if client == "claude" else args[3]
    state["marketplaces"][state["register_as"][source]] = source
    save()
    print("{{}}" if "--json" in args else "added")
elif args[:3] in (["plugin", "marketplace", "upgrade"], ["plugin", "marketplace", "update"]):
    mutate("refresh:" + args[3])
    fail_if("refresh:" + args[3])
    if args[3] in state.get("missing_snapshots", []):
        state["missing_snapshots"].remove(args[3])
        save()
    if args[3] in state.get("locations", {{}}):
        Path(state["locations"][args[3]]).mkdir(parents=True, exist_ok=True)
    print("{{}}" if "--json" in args else "updated")
elif args[:2] == ["plugin", "list"] and state.get("missing_snapshots"):
    sys.stderr.write("Error: failed to load configured marketplace snapshot(s):\n" + "".join(
        f"- `{{name}}` at /home/.codex/.tmp/marketplaces/{{name}}: marketplace root does not contain a supported manifest\n"
        for name in state["missing_snapshots"]))
    sys.exit(1)
elif args[:2] == ["plugin", "list"] and "--available" in args:
    markets = [args[args.index("--marketplace") + 1]] if "--marketplace" in args else list(state["catalog"])
    available = [{{"pluginId": f"{{n}}@{{m}}", "marketplaceName": m}} for m in markets if m in state["marketplaces"] for n in state["catalog"].get(m, {{}})]
    print(json.dumps({{"installed": [], "available": available}}))
elif args[:2] == ["plugin", "list"]:
    if state.get("unreadable_with") in state["installed"]:
        sys.stderr.write("inventory is unreadable\n")
        sys.exit(1)
    installed = [entry(p, d) for p, d in sorted(state["installed"].items())]
    installed.extend(state.get("extra_entries", []))
    print(json.dumps({{"installed": installed}} if client == "codex" else installed))
    if state.get("mutations"):
        state["reads"] = state.get("reads", 0) + 1
        save()
        mutate("after-list:" + str(state["reads"]))
elif client == "codex" and args[:2] == ["plugin", "add"]:
    plugin = args[2] + "@" + args[args.index("--marketplace") + 1]
    fail_if("install:" + plugin)
    install(plugin)
    print("{{}}")
elif client == "claude" and args[:2] == ["plugin", "install"]:
    fail_if("install:" + args[2])
    install(args[2], scope=args[args.index("--scope") + 1])
elif client == "claude" and args[:2] == ["plugin", "disable"]:
    reason = refusal(args[2]) or (None if state["installed"][args[2]]["enabled"] else "already disabled at user scope")
    if reason:
        sys.stderr.write(f'Failed to disable plugin "{{args[2]}}": {{reason}}\n')
        sys.exit(1)
    state["installed"][args[2]]["enabled"] = False
    save()
elif client == "codex" and args == ["app-server"]:
    # Like the real server, this drops a request whose reply is still pending when its input closes, and exits 0.
    import re, select, time
    requests, ready = open(0, "rb", buffering=0), False
    for line in iter(requests.readline, b""):
        message = json.loads(line)
        method, params = message["method"], message.get("params", {{}})
        if state.get("app_server") == "silent":
            time.sleep(60)
        if method == "initialize":
            print(json.dumps({{"id": message["id"], "result": {{}}}}), flush=True)
            print(json.dumps({{"method": "remoteControl/status/changed", "params": {{}}}}), flush=True)
        elif method == "initialized":
            ready = True
        elif method == "config/value/write":
            if state.get("app_server") == "exits" or select.select([requests], [], [], 0.2)[0]:
                sys.exit(0)
            plugin = re.fullmatch(r'plugins\."([^"]+)"\.enabled', params["keyPath"]).group(1)
            error = refusal(plugin) or (None if ready else "Not initialized")
            if error is None and state.get("app_server") != "ignores":
                state["installed"][plugin]["enabled"] = params["value"]
                save()
            print(json.dumps({{"id": message["id"], **({{"error": {{"code": -32600, "message": error}}}} if error else {{"result": {{"status": "ok"}}}})}}), flush=True)
elif client == "claude" and args[:2] == ["plugin", "update"]:
    mutate("update:" + args[2])
    fail_if("update:" + args[2])
    data = state["installed"][args[2]]
    data["version"] = latest(args[2])
    if state.get("update_enables"):
        data["enabled"] = True
    save()
else:
    sys.stderr.write("unexpected fake call: " + " ".join(args) + "\n")
    sys.exit(64)
'''


def manifest(**clients: dict) -> dict:
    return {
        "schema_version": 5,
        "resource": "agent-plugins",
        "policies": {"enabled_unmanaged_plugins": "preserve", "externally_managed_plugins": [],
                     "externally_managed_marketplaces": {"codex": ["bundled"]}, "project_plugin_agents": False},
        "marketplaces": [{"id": "tools", "provenance": {"kind": "owner", "evidence_url": "https://github.com/owner/tools"}, "clients": clients}],
    }


CODEX_SPEC = {"marketplace": "tools", "platforms": ["linux", "windows", "darwin"],
              "registration": {"mode": "source", "source": "https://github.com/owner/tools.git", "ref": "main"},
              "selection": {"mode": "include", "plugins": ["alpha", {"name": "mobile", "profiles": ["mobile_dev"]}]}}
CLAUDE_SPEC = {"marketplace": "tools", "platforms": ["linux", "windows", "darwin"], "scope": "user",
               "registration": {"mode": "source", "source": "owner/tools", "ref": "main"},
               "selection": {"mode": "include", "plugins": ["alpha"], "available_plugins": ["beta"]}}


class Fixture:
    def __init__(self, root: Path):
        self.root = root
        self.home = root / "home"
        self.bin = root / "bin"
        self.state = root / "state"
        for path in (self.home, self.bin, self.state):
            path.mkdir()
        for client in ("codex", "claude"):
            script = self.bin / client
            script.write_text(FAKE_CLI.format(python=sys.executable, client=client))
            script.chmod(0o755)
            self.write_state(client, {"marketplaces": {}, "installed": {}, "register_as": {},
                                      "catalog": {"tools": {"alpha": "1.0.0", "beta": "1.0.0", "mobile": "1.0.0", "gamma": "1.0.0"}}})
        self.manifest = root / "manifest.json"

    def write_state(self, client: str, value: dict) -> None:
        (self.state / f"{client}.json").write_text(json.dumps(value))

    def read_state(self, client: str) -> dict:
        return json.loads((self.state / f"{client}.json").read_text())

    def update_state(self, client: str, **changes) -> None:
        self.write_state(client, {**self.read_state(client), **changes})

    def calls(self) -> list[list[str]]:
        path = self.state / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def run(self, *arguments: str, manifest_value: dict | None = None,
            public_git_command: str = GIT) -> subprocess.CompletedProcess[str]:
        self.manifest.write_text(json.dumps(manifest_value or manifest(codex=CODEX_SPEC, **{"claude-code": CLAUDE_SPEC})))
        (self.state / "calls.jsonl").unlink(missing_ok=True)
        environment = {"PATH": str(self.bin), "HOME": str(self.home), "XDG_STATE_HOME": str(self.root / "xdg-state"),
                       "XDG_CONFIG_HOME": str(self.root / "xdg-config"), "CODEX_HOME": str(self.home / ".codex"), "FAKE_STATE": str(self.state),
                       "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
        return subprocess.run([sys.executable, "-B", str(ENGINE), "--manifest", str(self.manifest), "--public-git-command", public_git_command,
                               "--home", str(self.home), *arguments], env=environment, capture_output=True, text=True, timeout=120, check=False)


class NativeClientTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.f = Fixture(Path(temporary.name))
        for client, source in (("codex", "https://github.com/owner/tools.git"), ("claude", "owner/tools")):
            self.f.update_state(client, register_as={source: "tools"})

    def report(self, result: subprocess.CompletedProcess[str]) -> dict:
        self.assertTrue(result.stdout, result.stderr)
        return json.loads(result.stdout)

    @unittest.skipUnless(os.name == "posix", "uses SIGTERM to cancel the updater")
    def test_cancellation_during_native_inventory_stops_before_next_client(self) -> None:
        self.f.update_state("codex", cancel=True)
        result = self.f.run("--client", "codex", "--client", "claude-code", "--dry-run", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        self.assertFalse(report["verified"])
        self.assertEqual(report["failures"], ["codex: plugin task cancelled"])
        self.assertEqual([call[0] for call in self.f.calls()], ["codex"])

    def test_setup_registers_installs_required_selections_and_verifies(self) -> None:
        result = self.f.run("--client", "codex", "--client", "claude-code", "--format", "json", "--profile", "mobile_dev")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["failures"], [])
        self.assertTrue(report["changed"])
        self.assertEqual(sorted(self.f.read_state("codex")["installed"]), ["alpha@tools", "mobile@tools"])
        # Available-only plugins are listed, never installed.
        self.assertEqual(sorted(self.f.read_state("claude")["installed"]), ["alpha@tools"])
        self.assertIn(["codex", "plugin", "marketplace", "add", "https://github.com/owner/tools.git", "--ref", "main", "--json"], self.f.calls())
        self.assertIn(["claude", "plugin", "marketplace", "add", "owner/tools@main", "--scope", "user"], self.f.calls())
        self.assertIn(["claude", "plugin", "install", "alpha@tools", "--scope", "user"], self.f.calls())
        verify = self.f.run("--client", "codex", "--client", "claude-code", "--verify-only", "--profile", "mobile_dev")
        self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)

    def app_manifest(self, selection: dict) -> dict:
        value = manifest(**{"claude-code": CLAUDE_SPEC})
        value["marketplaces"].append({
            "id": "app", "provenance": {"kind": "vendor-official", "evidence_url": "https://example.com/app/agents"},
            "clients": {"claude-code": {"marketplace": "app", "platforms": ["linux", "windows", "darwin"], "scope": "user",
                                        "registration": {"mode": "existing"}, "selection": {"mode": "include", **selection}}}})
        return value

    def test_absent_app_registered_marketplace_with_only_available_plugins_is_deferred(self) -> None:
        value = self.app_manifest({"available_plugins": ["hooks"]})
        result = self.f.run("--client", "claude-code", "--format", "json", manifest_value=value)
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["failures"], [])
        self.assertIn("app: optional existing marketplace is not registered on this host", report["deferred"])
        # The rest of the selection still converges.
        self.assertEqual(sorted(self.f.read_state("claude")["installed"]), ["alpha@tools"])
        self.assertNotIn("app", self.f.read_state("claude")["marketplaces"])

    def test_absent_app_registered_marketplace_with_a_required_plugin_still_fails(self) -> None:
        value = self.app_manifest({"plugins": ["hooks"]})
        result = self.f.run("--client", "claude-code", "--format", "json", manifest_value=value)
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        self.assertTrue(any("app: required existing marketplace is unavailable" in failure for failure in report["failures"]), report)

    def test_profile_gated_selection_is_not_required_without_its_profile(self) -> None:
        result = self.f.run("--client", "codex", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(sorted(self.f.read_state("codex")["installed"]), ["alpha@tools"])

    def off_by_default(self, name: str = "gamma", **fields) -> dict:
        """Both native clients select alpha, which starts on, and one plugin that starts off."""
        selection = {"mode": "include", "plugins": ["alpha", {"name": name, "default_enabled": False, **fields}]}
        return manifest(codex={**CODEX_SPEC, "selection": selection}, **{"claude-code": {**CLAUDE_SPEC, "selection": selection}})

    def enabled(self, client: str) -> dict[str, bool]:
        return {plugin: data["enabled"] for plugin, data in self.f.read_state(client)["installed"].items()}

    def test_a_selection_that_starts_disabled_is_turned_off_once_and_then_left_to_the_user(self) -> None:
        both = ("--client", "codex", "--client", "claude-code", "--format", "json")
        value = self.off_by_default()
        first = self.f.run(*both, manifest_value=value)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        for client in ("codex", "claude"):
            self.assertEqual(self.enabled(client), {"alpha@tools": True, "gamma@tools": False})
        self.assertIn(["claude", "plugin", "disable", "gamma@tools", "--scope", "user"], self.f.calls())
        verify = self.f.run(*both, "--verify-only", manifest_value=value)
        self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
        # The user turns it on, and turns the other one off. Neither setup nor update takes that back.
        for client in ("codex", "claude"):
            state = self.f.read_state(client)
            state["installed"]["gamma@tools"]["enabled"], state["installed"]["alpha@tools"]["enabled"] = True, False
            self.f.write_state(client, state)
        for mode in ([], ["--update"]):
            again = self.f.run(*both, *mode, manifest_value=value)
            self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
            for client in ("codex", "claude"):
                self.assertEqual(self.enabled(client), {"alpha@tools": False, "gamma@tools": True}, mode)

    def test_a_plugin_whose_author_already_starts_it_disabled_needs_no_second_step(self) -> None:
        for client in ("codex", "claude"):
            self.f.update_state(client, author_disabled=["gamma@tools"])
        result = self.f.run("--client", "codex", "--client", "claude-code", manifest_value=self.off_by_default())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for client in ("codex", "claude"):
            self.assertEqual(self.enabled(client), {"alpha@tools": True, "gamma@tools": False})

    def test_dry_run_names_the_step_that_turns_a_plugin_off(self) -> None:
        for client, source in (("codex", "https://github.com/owner/tools.git"), ("claude", "owner/tools")):
            self.f.update_state(client, marketplaces={"tools": source})
        result = self.f.run("--client", "codex", "--client", "claude-code", "--dry-run", manifest_value=self.off_by_default())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for client in ("codex", "claude-code"):
            self.assertIn(f"{client} would-install-plugin gamma@tools\n{client} would-disable-plugin gamma@tools\n", result.stdout)
        self.assertNotIn("would-disable-plugin alpha", result.stdout)
        self.assertEqual((self.enabled("codex"), self.enabled("claude")), ({}, {}))

    def test_a_profile_gated_selection_can_start_disabled(self) -> None:
        value = self.off_by_default("mobile", profiles=["mobile_dev"])
        result = self.f.run("--client", "codex", manifest_value=value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.enabled("codex"), {"alpha@tools": True})
        result = self.f.run("--client", "codex", "--profile", "mobile_dev", manifest_value=value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.enabled("codex"), {"alpha@tools": True, "mobile@tools": False})

    def test_a_dependency_that_starts_disabled_stays_off_in_either_order(self) -> None:
        for order in (("beta", "gamma"), ("gamma", "beta")):
            for beta_starts in (True, False):
                with self.subTest(order=order, beta_starts=beta_starts):
                    starts = {"beta": beta_starts, "gamma": False}
                    selection = {"mode": "include", "plugins": [{"name": name, "default_enabled": starts[name]} for name in order]}
                    value = manifest(**{"claude-code": {**CLAUDE_SPEC, "selection": selection}})
                    self.f.update_state("claude", installed={}, dependencies={"beta@tools": ["gamma@tools"]})
                    result = self.f.run("--client", "claude-code", "--format", "json", manifest_value=value)
                    report = self.report(result)
                    if beta_starts:  # the client keeps what an enabled plugin needs; the conflict is reported
                        self.assertEqual(result.returncode, 1, report)
                        self.assertRegex(report["failures"][0], "still required by beta@tools.*may still be enabled.*gamma@tools")
                    else:
                        self.assertEqual(result.returncode, 0, report)
                        self.assertEqual(self.enabled("claude"), {"beta@tools": False, "gamma@tools": False})
                        self.assertTrue(all(action["applied"] for action in report["actions"]), report)

    @unittest.skipUnless(os.name == "posix", "uses SIGTERM to cancel the updater")
    def test_cancelled_native_setup_reports_recovery_once(self) -> None:
        self.f.update_state("codex", cancel_after="gamma@tools")
        selection = {"mode": "include", "plugins": [{"name": "gamma", "default_enabled": False}, "alpha"]}
        value = manifest(codex={**CODEX_SPEC, "selection": selection})
        result = self.f.run("--client", "codex", "--format", "json", manifest_value=value)
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        failure, = report["failures"]
        self.assertRegex(failure, "plugin task cancelled.*may still be enabled.*gamma@tools")
        self.assertTrue(self.enabled("codex")["gamma@tools"])
        self.assertIn("gamma@tools", [a["resource"] for a in report["actions"] if a["applied"]])

    def test_a_later_failed_install_does_not_leave_an_earlier_plugin_on(self) -> None:
        selection = {"mode": "include", "plugins": [{"name": "gamma", "default_enabled": False}, "alpha"]}
        value = manifest(codex={**CODEX_SPEC, "selection": selection}, **{"claude-code": {**CLAUDE_SPEC, "selection": selection}})
        for client in ("codex", "claude"):
            self.f.update_state(client, fail={"install:alpha@tools": "registry is down"})
        result = self.f.run("--client", "codex", "--client", "claude-code", "--format", "json", manifest_value=value)
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        self.assertEqual([("registry is down" in failure, "may still be enabled" in failure) for failure in report["failures"]], [(True, False)] * 2)
        for client in ("codex", "claude"):
            self.assertEqual(self.enabled(client), {"gamma@tools": False})

    def test_an_inventory_that_fails_after_the_install_names_the_plugin(self) -> None:
        for client in ("codex", "claude"):
            self.f.update_state(client, unreadable_with="gamma@tools")
        result = self.f.run("--client", "codex", "--client", "claude-code", "--format", "json", manifest_value=self.off_by_default())
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        for client in ("codex", "claude-code"):
            self.assertTrue(any(failure.startswith(client) and "inventory is unreadable" in failure and "gamma@tools" in failure
                                for failure in report["failures"]), report)

    def test_a_plugin_left_on_because_it_could_not_be_turned_off_is_a_failure(self) -> None:
        for client in ("codex", "claude"):
            self.f.update_state(client, fail={"disable:gamma@tools": "configuration is read-only"})
        result = self.f.run("--client", "codex", "--client", "claude-code", "--format", "json", manifest_value=self.off_by_default())
        report = self.report(result)
        self.assertEqual(result.returncode, 1, report)
        self.assertEqual(len(report["failures"]), 2, report)
        for failure in report["failures"]:
            self.assertIn("configuration is read-only", failure)
            self.assertRegex(failure, "may still be enabled.*gamma@tools")
        self.assertTrue(report["changed"], "both plugins were installed")

    def test_codex_that_never_confirms_the_change_is_a_failure(self) -> None:
        for behavior, reason in (("exits", "ended without answering"), ("silent", "timed out after 2s"), ("ignores", "left it enabled")):
            with self.subTest(behavior):
                self.f.update_state("codex", app_server=behavior, installed={})
                started = time.monotonic()
                result = self.f.run("--client", "codex", "--format", "json", "--timeout-seconds", "2", manifest_value=self.off_by_default())
                report = self.report(result)
                self.assertEqual(result.returncode, 1, report)
                self.assertIn(reason, report["failures"][0])
                self.assertRegex(report["failures"][0], "may still be enabled.*gamma@tools")
                self.assertLess(time.monotonic() - started, 30)

    def test_dry_run_reports_without_mutating(self) -> None:
        result = self.f.run("--client", "claude-code", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("claude-code would-add-marketplace tools", result.stdout)
        self.assertEqual(self.f.read_state("claude")["marketplaces"], {})
        self.assertFalse(any(call[1:3] in (["plugin", "install"], ["marketplace", "add"]) for call in self.f.calls()))

    def test_codex_fetches_a_configured_marketplace_snapshot_that_was_never_fetched(self) -> None:
        # A config copied from another home names the marketplace, but its snapshot is absent.
        self.f.update_state("codex", marketplaces={"tools": "https://github.com/owner/tools.git"}, missing_snapshots=["tools"])
        dry = self.f.run("--client", "codex", "--format", "json", "--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertIn("plugin discovery requires the planned marketplace refresh", self.report(dry)["deferred"])
        self.assertEqual(self.f.read_state("codex")["missing_snapshots"], ["tools"])
        result = self.f.run("--client", "codex", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertIn(["codex", "plugin", "marketplace", "upgrade", "tools", "--json"], self.f.calls())
        self.assertEqual(sorted(self.f.read_state("codex")["installed"]), ["alpha@tools"])

    def test_claude_refreshes_a_registered_marketplace_whose_copy_is_missing(self) -> None:
        location = self.f.root / "claude-marketplaces" / "tools"
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"}, locations={"tools": str(location)})
        dry = self.f.run("--client", "claude-code", "--format", "json", "--dry-run")
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertIn("plugin discovery requires the planned marketplace refresh", self.report(dry)["deferred"])
        self.assertFalse(location.exists())
        result = self.f.run("--client", "claude-code", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertIn(["claude", "plugin", "marketplace", "update", "tools"], self.f.calls())
        self.assertEqual(sorted(self.f.read_state("claude")["installed"]), ["alpha@tools"])

    def test_missing_copy_of_an_unselected_marketplace_is_left_alone(self) -> None:
        self.f.update_state("codex", marketplaces={"tools": "https://github.com/owner/tools.git"}, missing_snapshots=["elsewhere"])
        result = self.f.run("--client", "codex", "--format", "json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("failed to load marketplace", self.report(result)["failures"][0])
        self.f.update_state("claude", marketplaces={"tools": "owner/tools", "elsewhere": "owner/elsewhere"},
                            locations={"tools": str(self.f.root), "elsewhere": str(self.f.root / "absent")})
        self.f.run("--client", "claude-code", "--format", "json")
        self.assertFalse(any(call[1:4] == ["plugin", "marketplace", "upgrade"] or call[1:5] == ["plugin", "marketplace", "update", "elsewhere"]
                             for call in self.f.calls()))

    def test_a_catalog_larger_than_a_pipe_buffer_is_read_whole(self) -> None:
        # Claude Code 2.1.160 cut piped JSON at 64 KiB; output now travels through a file.
        catalog = {"alpha": "1.0.0", "beta": "1.0.0", **{f"plugin-{index:04d}-{'x' * 80}": "1.0.0" for index in range(2000)}}
        self.f.update_state("claude", catalog={"tools": catalog})
        result = self.f.run("--client", "claude-code", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(sorted(self.f.read_state("claude")["installed"]), ["alpha@tools"])

    def test_source_mismatch_fails_before_any_mutation(self) -> None:
        self.f.update_state("claude", marketplaces={"tools": "someone-else/tools"})
        result = self.f.run("--client", "claude-code", "--format", "json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("differs from the selection", self.report(result)["failures"][0])
        self.assertFalse(any(call[1:3] == ["plugin", "install"] for call in self.f.calls()))

    def test_native_failure_detail_is_reported(self) -> None:
        self.f.update_state("claude", fail={"install:alpha@tools": "Could not download x@1 from the npm registry: code EALLOWREMOTE"})
        result = self.f.run("--client", "claude-code", "--format", "json")
        self.assertEqual(result.returncode, 1)
        failure = self.report(result)["failures"][0]
        self.assertIn("install-plugin alpha@tools failed", failure)
        self.assertIn("EALLOWREMOTE", failure)

    def test_update_refreshes_and_updates_installed_plugins_without_installing_new_ones(self) -> None:
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"},
                            installed={"alpha@tools": {"version": "0.9.0", "enabled": True}, "gamma@tools": {"version": "0.1.0", "enabled": False}},
                            catalog={"tools": {"alpha": "1.0.0", "gamma": "2.0.0", "beta": "1.0.0"}})
        result = self.f.run("--client", "claude-code", "--update", "--result-protocol")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        installed = self.f.read_state("claude")["installed"]
        self.assertEqual(sorted(installed), ["alpha@tools", "gamma@tools"])  # manual installations update too; nothing new
        self.assertEqual((installed["gamma@tools"]["version"], installed["gamma@tools"]["enabled"]), ("2.0.0", False))
        lines = result.stdout.splitlines()
        self.assertIn('UPDATE_ALL_ITEM {"subject":"claude-code / alpha@tools","action":"update-plugin","outcome":"passed","before":null,"after":null}', lines)
        self.assertEqual(lines[-1], 'UPDATE_ALL_RESULT {"outcome":"updated","detail":"3 native plugin update command(s) completed; 0 item(s) deferred; 0 failure(s)"}')

    def test_claude_install_and_repeated_updates_keep_membership_and_scope(self) -> None:
        setup = self.f.run("--client", "claude-code", "--format", "json")
        self.assertEqual(setup.returncode, 0, setup.stdout)
        self.assertIn(["claude", "plugin", "install", "alpha@tools", "--scope", "user"], self.f.calls())
        self.f.update_state("claude", catalog={"tools": {"alpha": "2.0.0"}})
        for changed in (True, False):
            update = self.f.run("--client", "claude-code", "--update", "--format", "json")
            self.assertEqual(update.returncode, 0, update.stdout)
            self.assertEqual(self.report(update)["changed"], changed)
            self.assertEqual(self.f.read_state("claude")["installed"],
                             {"alpha@tools": {"scope": "user", "enabled": True, "version": "2.0.0"}})
            calls = self.f.calls()
            for command in (["marketplace", "update", "tools"], ["update", "alpha@tools", "--scope", "user"]):
                index = calls.index(["claude", "plugin", *command])
                for adjacent in (index - 1, index + 1):
                    self.assertEqual(calls[adjacent], ["claude", "plugin", "list", "--json"])

    def test_claude_dependency_install_fails_the_responsible_update_and_stops(self) -> None:
        original = {"version": "0.5.0", "enabled": True, "scope": "user"}
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"},
                            installed={"alpha@tools": original, "gamma@tools": original},
                            mutations={"update:alpha@tools": {"beta@tools": original}})
        result = self.f.run("--client", "claude-code", "--update", "--result-protocol")
        self.assertEqual(result.returncode, 1, result.stdout)
        lines = result.stdout.splitlines()
        summary = json.loads(lines[-1].removeprefix("UPDATE_ALL_RESULT "))
        self.assertEqual(summary["outcome"], "failed")
        self.assertIn("claude-code: inventory after update-plugin alpha@tools --scope user", summary["detail"])
        self.assertIn("beta@tools (absent -> user)", summary["detail"])
        items = [json.loads(line.removeprefix("UPDATE_ALL_ITEM ")) for line in lines if line.startswith("UPDATE_ALL_ITEM ")]
        self.assertEqual([(i["subject"], i["outcome"]) for i in items],
                         [("claude-code / tools", "passed"), ("claude-code / alpha@tools", "failed")])
        installed = self.f.read_state("claude")["installed"]
        self.assertEqual(installed["alpha@tools"]["version"], "1.0.0")
        self.assertEqual(installed["beta@tools"], original)
        self.assertEqual(installed["gamma@tools"], original)

    def test_claude_inventory_change_between_commands_prevents_a_stale_user_update(self) -> None:
        original = {"version": "1.0.0", "enabled": True, "scope": "user"}
        # Another writer replaces the user entry after the refresh's post-command snapshot.
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"}, installed={"alpha@tools": original},
                            mutations={"after-list:3": {"alpha@tools": {**original, "scope": "project", "projectPath": "/private"}}})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stdout)
        report = self.report(result)
        self.assertTrue(report["changed"])
        self.assertFalse(report["verified"])
        self.assertIn("before update-plugin alpha@tools --scope user", report["failures"][0])
        self.assertIn("user -> absent", report["failures"][0])
        self.assertIn("absent -> project", report["failures"][0])
        self.assertNotIn("/private", result.stdout)
        self.assertFalse(any(c[1:3] == ["plugin", "update"] for c in self.f.calls()))

    def test_claude_guard_includes_missing_copy_repair_and_failed_attempts(self) -> None:
        entry = {"version": "1.0.0", "enabled": True, "scope": "local"}
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"}, locations={"tools": str(self.f.root / "absent")},
                            mutations={"refresh:tools": {"beta@tools": entry}}, fail={"refresh:tools": "early EOF"})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stdout)
        report = self.report(result)
        self.assertTrue(report["changed"])
        self.assertIn("after failed refresh-marketplace tools", report["failures"][0])
        self.assertIn("beta@tools (absent -> local)", report["failures"][0])
        self.assertIn("early EOF", report["failures"][0])
        self.assertEqual(self.f.calls().count(["claude", "plugin", "marketplace", "update", "tools"]), 1)

    def test_claude_same_scope_project_replacement_is_detected_without_printing_paths(self) -> None:
        entry = {"version": "1.0.0", "enabled": True, "scope": "project", "projectPath": "/private/one"}
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"},
                            installed={"alpha@tools": {"version": "1.0.0", "enabled": True}, "gamma@tools": entry},
                            mutations={"refresh:tools": {"gamma@tools": {**entry, "projectPath": "/private/two"}}})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("gamma@tools (project -> absent)", self.report(result)["failures"][0])
        self.assertIn("gamma@tools (absent -> project)", self.report(result)["failures"][0])
        self.assertNotIn("/private", result.stdout)

    def test_claude_observes_extra_scopes_and_external_membership_without_targeting_them(self) -> None:
        spec = manifest(**{"claude-code": CLAUDE_SPEC})
        spec["policies"]["externally_managed_plugins"] = ["other@elsewhere"]
        project = {"id": "alpha@tools", "scope": "project", "projectPath": "/private/one", "enabled": True}
        external = {"id": "other@elsewhere", "scope": "user", "enabled": True}
        self.f.update_state("claude", marketplaces={"tools": "owner/tools", "elsewhere": "owner/elsewhere"},
                            installed={"alpha@tools": {"enabled": True, "scope": "user", "version": "0.2.0"}},
                            extra_entries=[project], additional={"update:alpha@tools": [project, {**project, "scope": "local"}, external]})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json", manifest_value=spec)
        self.assertEqual(result.returncode, 1, result.stdout)
        report = self.report(result)
        self.assertTrue(report["changed"])
        self.assertIn("2 inventory change(s)", report["failures"][0])
        self.assertIn("alpha@tools (absent -> local)", report["failures"][0])
        self.assertIn("other@elsewhere (absent -> user)", report["failures"][0])
        self.assertNotIn("/private", result.stdout)
        repeat = self.f.run("--client", "claude-code", "--update", "--format", "json", manifest_value=spec)
        self.assertEqual(repeat.returncode, 0, repeat.stdout)
        self.assertEqual([c[2:] for c in self.f.calls() if c[2] != "list" and c[2:4] != ["marketplace", "list"]],
                         [["marketplace", "update", "tools"], ["update", "alpha@tools", "--scope", "user"]])

    def test_claude_ambiguous_rows_do_not_disclose_raw_ids_or_permit_updates(self) -> None:
        row = {"id": "/private/foo@tools", "scope": "user", "enabled": True}
        self.f.update_state("claude", extra_entries=[row, row])
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("duplicate installation", self.report(result)["failures"][0])
        self.assertNotIn("/private", result.stdout)
        self.assertEqual(self.report(result)["actions"], [])

    def test_update_defers_a_plugin_its_marketplace_no_longer_offers(self) -> None:
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"},
                            installed={"alpha@tools": {"version": "0.9.0", "enabled": True},
                                       "gone@tools": {"version": "1.0.0", "enabled": True,
                                                      "errors": ["Plugin gone not found in marketplace tools"]}},
                            catalog={"tools": {"alpha": "1.0.0"}})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["failures"], [])
        self.assertIn("gone@tools: no longer offered by its marketplace; remove it with: claude plugin uninstall gone@tools", report["deferred"])
        installed = self.f.read_state("claude")["installed"]
        self.assertEqual(installed["alpha@tools"]["version"], "1.0.0")
        self.assertIn("gone@tools", installed)  # updates never uninstall
        self.assertNotIn(["claude", "plugin", "update", "gone@tools"], [call[:4] for call in self.f.calls()])

    def test_update_leaves_app_provided_plugins_from_unlisted_marketplaces_alone(self) -> None:
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"},
                            installed={"alpha@tools": {"version": "0.9.0", "enabled": True},
                                       "helper@builtin": {"version": "unknown", "enabled": True}},
                            catalog={"tools": {"alpha": "1.0.0"}})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual([(a["operation"], a["resource"]) for a in report["actions"]],
                         [("refresh-marketplace", "tools"), ("update-plugin", "alpha@tools")])
        self.assertEqual(report["deferred"], [])
        self.assertFalse(any("builtin" in " ".join(call) for call in self.f.calls()), "app-provided plugins stay untouched")
        self.assertEqual(self.f.read_state("claude")["installed"]["helper@builtin"]["enabled"], True)

    def test_update_that_enables_a_disabled_plugin_is_a_failure(self) -> None:
        self.f.update_state("claude", marketplaces={"tools": "owner/tools"}, update_enables=True,
                            installed={"gamma@tools": {"version": "0.1.0", "enabled": False}})
        result = self.f.run("--client", "claude-code", "--update", "--format", "json")
        self.assertEqual(result.returncode, 1)
        report = self.report(result)
        self.assertIn("enabled a disabled plugin", report["failures"][0])
        self.assertTrue(report["changed"], "observed partial progress stays reported")

    def test_codex_update_refreshes_git_marketplaces_and_defers_disabled_local_plugins(self) -> None:
        self.f.update_state("codex", marketplaces={"tools": "https://github.com/owner/tools.git", "local": "/srv/local-market"},
                            installed={"alpha@tools": {"version": "1.0.0", "enabled": True}, "own@local": {"version": "1.0.0", "enabled": False},
                                       "app@bundled": {"version": "1.0.0", "enabled": True}})
        result = self.f.run("--client", "codex", "--update", "--format", "json")
        report = self.report(result)
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual([(a["operation"], a["resource"]) for a in report["actions"]], [("refresh-marketplace", "tools")])
        self.assertEqual(report["deferred"], ["own@local: disabled; the native local add command would enable it"])
        self.assertFalse(any("bundled" in " ".join(call) for call in self.f.calls()), "app-owned marketplaces stay untouched")

    def test_missing_client_is_deferred_only_when_requested(self) -> None:
        (self.f.bin / "claude").unlink()
        failed = self.f.run("--client", "claude-code", "--format", "json")
        self.assertEqual((failed.returncode, self.report(failed)["failures"]), (1, ["claude-code: missing client"]))
        other = self.f.run("--client", "claude-code", "--format", "json", "--defer-missing-client", "antigravity")
        self.assertEqual((other.returncode, self.report(other)["failures"]), (1, ["claude-code: missing client"]))
        for named in ([], ["claude-code"]):
            deferred = self.f.run("--client", "claude-code", "--format", "json", "--defer-missing-client", *named)
            self.assertEqual((deferred.returncode, self.report(deferred)["deferred"]), (0, ["claude-code: missing client"]))

    def test_codex_agents_of_selected_plugins_are_projected_and_retired(self) -> None:
        codex_home = self.f.home / ".codex"
        payload = codex_home / "plugins/cache/tools/alpha/1.0.0"
        (payload / ".codex-plugin").mkdir(parents=True)
        (payload / ".codex-plugin/plugin.json").write_text(json.dumps({"name": "alpha", "version": "1.0.0"}))
        (payload / ".codex/agents").mkdir(parents=True)
        (payload / ".codex/agents/reviewer.toml").write_text('name = "reviewer"\ndescription = "Review."\ndeveloper_instructions = "Review changes."\n')
        self.f.update_state("codex", marketplaces={"tools": "https://github.com/owner/tools.git"},
                            installed={"alpha@tools": {"version": "1.0.0", "enabled": True, "root": str(payload)}})
        value = manifest(codex=CODEX_SPEC)
        value["policies"]["project_plugin_agents"] = True
        result = self.f.run("--client", "codex", "--format", "json", manifest_value=value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        agents = sorted((codex_home / "agents").glob("*.toml"))
        self.assertEqual(len(agents), 1)
        self.assertIn("reviewer", agents[0].read_text())
        self.assertEqual(json.loads((codex_home / agent_plugins.AGENT_INTENT).read_text())["owners"], ["alpha@tools"])
        # Disabling the plugin retires its projected agents and the intent.
        self.f.update_state("codex", installed={"alpha@tools": {"version": "1.0.0", "enabled": False, "root": str(payload)}})
        result = self.f.run("--client", "codex", "--format", "json", manifest_value=value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(list((codex_home / "agents").glob("*.toml")), [])
        self.assertEqual(json.loads((codex_home / agent_plugins.AGENT_INTENT).read_text())["owners"], [])


def git(*arguments: str, cwd: Path) -> str:
    environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run([GIT, *arguments], cwd=cwd, env=environment, capture_output=True, text=True, check=True).stdout.strip()


# Behaves like agy 1.6.4 for the calls the updater makes. test_catalog_lifecycle holds both to the same expectations.
FAKE_AGY = r"""#!{python}
import json, os, shutil, sys
from pathlib import Path

plugins = Path.home() / ".gemini/config/plugins"
state = plugins.parent / "fake-state.json"
arguments = sys.argv[1:]
with open({log!r}, "a") as log:
    log.write(json.dumps([arguments, os.environ.get("AGY_CLI_DISABLE_AUTO_UPDATE")]) + "\n")
plugins.mkdir(parents=True, exist_ok=True)
known = json.loads(state.read_text()) if state.exists() else dict()


def skipped(folder):
    return [dict(severity="error", file=str(path.relative_to(folder)), message="cannot unmarshal tools. The loader skips this agent")
            for path in sorted(folder.glob("agents/*.md")) if "tools: Read, Bash" in path.read_text()]


if arguments[:2] == ["plugin", "install"]:
    name, _, marketplace = arguments[2].partition("@")
    if marketplace:
        (plugins / name).mkdir()
        (plugins / name / "plugin.json").write_text(json.dumps(dict(name=name, version="1.0.0")))
        known[name] = dict(source=marketplace)
    else:
        source = Path(arguments[2])
        if any(path.is_symlink() for path in source.rglob("*")) or not (source / ".claude-plugin/plugin.json").is_file():
            sys.exit("could not detect plugin structure")
        if (source / "CANCEL").exists():
            os.kill(os.getppid(), 15)
        manifest = json.loads((source / ".claude-plugin/plugin.json").read_text())
        shutil.copytree(source, plugins / manifest["name"])
        (plugins / manifest["name"] / "plugin.json").write_text(json.dumps(manifest))
elif arguments[:2] == ["plugin", "validate"] and arguments[3:] == ["--json"]:
    folder = Path(arguments[2])
    manifest, findings = json.loads((folder / "plugin.json").read_text()), skipped(folder)
    named = dict(name=manifest["name"]) if isinstance(manifest.get("version", ""), str) else dict()
    findings += [] if named else [dict(severity="error", file="plugin.json", message="invalid version. The loader skips this plugin")]
    print(json.dumps(dict(named, findings=findings)))
    sys.exit(bool(findings))
elif arguments == ["plugin", "list", "--json"]:
    if (plugins.parent / "cancel-second-list").exists() and len(Path({log!r}).read_text().splitlines()) == 2:
        os.kill(os.getppid(), 15)
    rows = []
    for folder in sorted(path for path in plugins.iterdir() if (path / "plugin.json").is_file()):
        manifest = json.loads((folder / "plugin.json").read_text())
        rows.append(dict(dict(name=folder.name, enabled=True, version=manifest.get("version"), path=str(folder),
                              skills=sorted(path.parent.name for path in folder.glob("skills/*/SKILL.md"))), **known.get(folder.name, dict())))
    print(json.dumps(rows))
elif arguments[:2] == ["plugin", "disable"] and (plugins.parent / "refuse-disable").exists():
    sys.exit("settings are read-only")
elif arguments[:2] in (["plugin", "disable"], ["plugin", "enable"]):
    named = [path.parent.name for path in plugins.glob("*/plugin.json") if json.loads(path.read_text())["name"] == arguments[2]]
    assert named, "agy knows a plugin by the bare name in its manifest"
    for name in named:
        known.setdefault(name, dict())["enabled"] = arguments[1] == "enable"
elif arguments[:2] == ["plugin", "uninstall"]:
    shutil.rmtree(plugins / arguments[2])
else:
    sys.exit(64)
if known:
    state.write_text(json.dumps(known))
"""


@unittest.skipUnless(os.name == "posix", "the Antigravity stand-in is a POSIX script")
class AntigravityTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.f = Fixture(Path(temp.name))
        self.target = self.f.home / ".gemini/config/plugins/alpha"
        self.installed = self.target / "skills/first/SKILL.md"
        self.log = self.f.root / "agy.jsonl"
        self.market = self.f.root / "market"
        folder = self.market / "plugins/alpha"
        for path in (self.market / ".claude-plugin", folder / ".claude-plugin", folder / "skills/first"):
            path.mkdir(parents=True)
        (self.market / ".claude-plugin/marketplace.json").write_text(json.dumps({"name": "agent-tooling", "plugins": [
            {"name": "alpha", "source": "./plugins/alpha"}]}))
        self.source_manifest = folder / ".claude-plugin/plugin.json"
        self.source_manifest.write_text(json.dumps({"name": "alpha", "version": "1.0.0", "description": "Example"}, indent=2))
        self.skill = folder / "skills/first/SKILL.md"
        self.skill.write_text("---\nname: first\ndescription: Example\n---\nOne\n")
        self.agent = folder / "agents/helper.md"
        git("init", "--quiet", "--initial-branch", "main", cwd=self.market)
        self.commit("one")
        self.spec = {"marketplace": "agent-tooling", "platforms": ["linux", "darwin"], "registration": {"mode": "source", "source": str(self.market)},
                     "selection": {"mode": "include", "plugins": ["alpha"]}}
        self.value = manifest(antigravity=self.spec)
        self.value["marketplaces"][0]["provenance"]["kind"] = "platform-official"

    def commit(self, message: str) -> None:
        git("add", "-A", cwd=self.market)
        git("commit", "-qm", message, cwd=self.market)

    def stand_in(self) -> None:
        script = self.f.bin / "agy"
        script.write_text(FAKE_AGY.replace("{python}", sys.executable).replace("{log!r}", repr(str(self.log))))
        script.chmod(0o755)

    def reconcile(self, *arguments: str, code: int = 0) -> dict:
        result = self.f.run("--format", "json", "--client", "antigravity", *arguments, manifest_value=self.value)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.warnings = result.stderr
        return json.loads(result.stdout)

    def agy(self, *arguments: str) -> str:
        environment = {"HOME": str(self.f.home), "PATH": os.defpath, "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
        return subprocess.run([str(self.f.bin / "agy"), *arguments], cwd=self.f.home, env=environment, capture_output=True, text=True, check=True).stdout

    def install_all(self, *arguments: str, source: Path | None = None, only: tuple[str, ...] = ("--agy-only",)) -> subprocess.CompletedProcess[str]:
        environment = {"HOME": str(self.f.home), "PATH": str(self.f.bin) + os.pathsep + os.defpath, "XDG_STATE_HOME": str(self.f.root / "xdg-state"),
                       "AGY_CLI_DISABLE_AUTO_UPDATE": "true"}
        return subprocess.run([sys.executable, "-B", str(ENGINE.with_name("install_all.py")), *only, "--source", str(source or self.market),
                               "--include", "alpha", *arguments], env=environment, capture_output=True, text=True, check=False)

    def test_optional_client_and_builtin_marketplace(self) -> None:
        self.spec.update(marketplace="antigravity-plugins-partners", registration={"mode": "existing"})
        self.assertEqual(self.reconcile("--defer-missing-client")["deferred"], ["antigravity: missing client"])
        self.stand_in()
        self.assertFalse(self.reconcile("--dry-run")["changed"])
        self.reconcile("--verify-only", code=1)
        self.assertFalse((self.f.home / ".gemini").exists(), "looking must not create Antigravity's folders")
        self.assertTrue(self.reconcile()["changed"])
        self.assertTrue(self.reconcile("--verify-only")["verified"])
        self.assertFalse(self.reconcile()["actions"])
        self.spec["marketplace"] = "antigravity-plugins-official"
        self.assertTrue(self.reconcile()["deferred"])

    def lifecycle(self) -> None:
        self.assertFalse(self.reconcile("--dry-run")["changed"])
        self.assertFalse(self.target.exists())
        stranger = self.target.with_name("My Plugin")
        stranger.mkdir(parents=True)
        (stranger / "plugin.json").write_text(json.dumps({"name": "My Plugin", "version": "1.0.0"}))
        self.assertTrue(self.reconcile()["verified"])
        self.assertTrue(self.reconcile("--verify-only")["verified"])
        self.assertFalse(self.reconcile()["actions"])
        self.assertEqual((self.target / ".claude-plugin/plugin.json").read_bytes(), self.source_manifest.read_bytes())
        self.agy("plugin", "disable", "alpha")

        self.skill.write_text(self.skill.read_text().replace("One", "Two"))
        self.agent.parent.mkdir()
        self.agent.write_text("---\nname: helper\ndescription: Helps\ntools: Read, Bash\n---\nHelp.\n")  # agy loads the plugin without this agent
        self.commit("two")
        self.assertTrue(self.reconcile("--update")["changed"])
        self.assertIn("agents/helper.md", self.warnings)
        self.assertIn("Two", self.installed.read_text())
        rows = {row["name"]: row for row in json.loads(self.agy("plugin", "list", "--json"))}
        self.assertEqual((rows["alpha"]["enabled"], rows["alpha"]["skills"]), (False, ["first"]))

        bootstrap = self.install_all()
        self.assertEqual(bootstrap.returncode, 0, bootstrap.stderr)
        self.assertIn("current", bootstrap.stderr)
        ledger = self.target.parent / ".agent-plugins-local.json"
        state = json.loads(ledger.read_text())
        state["pending"] = {"alpha": state["plugins"].pop("alpha")}
        ledger.write_text(json.dumps(state))
        self.assertEqual(self.install_all().returncode, 0)
        self.assertIn("alpha", json.loads(ledger.read_text())["plugins"])
        self.installed.write_text("local edits")
        self.assertTrue(self.reconcile("--update")["deferred"])
        self.assertNotEqual(self.install_all("--force").returncode, 0)
        self.assertEqual(self.installed.read_text(), "local edits")
        self.assertTrue(stranger.is_dir())

    def test_catalog_lifecycle(self) -> None:
        self.stand_in()
        self.lifecycle()
        calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual({setting for _, setting in calls}, {"true"})

    @unittest.skipUnless(shutil.which("agy"), "requires agy on PATH")
    def test_catalog_lifecycle_with_the_real_client(self) -> None:
        (self.f.bin / "agy").symlink_to(Path(shutil.which("agy")).resolve())
        self.lifecycle()

    def states(self) -> dict[str, bool]:
        return {row["name"]: row["enabled"] for row in json.loads(self.agy("plugin", "list", "--json"))}

    def starts_disabled(self) -> None:
        self.spec["selection"]["plugins"] = [{"name": "alpha", "default_enabled": False}]
        planned = self.reconcile("--dry-run")
        self.assertEqual([action["operation"] for action in planned["actions"]], ["install-plugin", "disable-plugin"])
        self.assertTrue(self.reconcile()["verified"])
        self.assertEqual(self.states(), {"alpha": False})
        self.assertTrue(self.reconcile("--verify-only")["verified"])
        self.agy("plugin", "enable", "alpha")  # from here on the choice is the user's
        self.assertFalse(self.reconcile()["actions"])
        self.skill.write_text(self.skill.read_text().replace("One", "Two"))
        self.commit("two")
        self.assertTrue(self.reconcile("--update")["changed"])
        self.assertEqual(self.states(), {"alpha": True})

    def test_a_selection_can_start_disabled(self) -> None:
        self.stand_in()
        self.starts_disabled()

    @unittest.skipUnless(shutil.which("agy"), "requires agy on PATH")
    def test_a_selection_can_start_disabled_with_the_real_client(self) -> None:
        (self.f.bin / "agy").symlink_to(Path(shutil.which("agy")).resolve())
        self.starts_disabled()

    def test_a_builtin_plugin_can_start_disabled(self) -> None:
        self.stand_in()
        self.spec.update(marketplace="antigravity-plugins-partners", registration={"mode": "existing"},
                         selection={"mode": "include", "plugins": [{"name": "alpha", "default_enabled": False}, "beta"]})
        self.reconcile()
        self.assertEqual(self.states(), {"alpha": False, "beta": True})

    def test_a_plugin_that_could_not_be_turned_off_is_a_failure(self) -> None:
        self.stand_in()
        self.spec["selection"]["plugins"] = [{"name": "alpha", "default_enabled": False}, "absent"]
        marker = self.f.home / ".gemini/config/refuse-disable"
        marker.parent.mkdir(parents=True)
        marker.touch()
        failures = self.reconcile(code=1)["failures"]
        self.assertTrue(any("absent from its marketplace" in failure for failure in failures), failures)
        self.assertRegex(failures[-1], "settings are read-only.*may still be enabled.*antigravity: alpha@agent-tooling")

    def test_cancelled_dry_run_does_not_ask_to_disable_a_planned_plugin(self) -> None:
        self.stand_in()
        self.target.parent.mkdir(parents=True)
        (self.target.parent.parent / "cancel-second-list").touch()
        self.spec.update(marketplace="antigravity-plugins-partners", registration={"mode": "existing"},
                         selection={"mode": "include", "plugins": [{"name": "alpha", "default_enabled": False}, "beta"]})
        report = self.reconcile("--dry-run", code=1)
        self.assertEqual(report["failures"], ["plugin task cancelled"])
        self.assertEqual([a["applied"] for a in report["actions"]], [False])
        self.assertFalse(self.target.exists())

    def test_a_cancelled_setup_names_the_plugin_it_left_on(self) -> None:
        self.stand_in()
        stopping = self.market / "plugins/beta"
        shutil.copytree(self.market / "plugins/alpha", stopping)
        (stopping / "CANCEL").touch()
        (stopping / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "beta", "version": "1.0.0"}))
        self.publish({"name": "beta", "source": "./plugins/beta"})
        self.spec["selection"]["plugins"] = [{"name": "alpha", "default_enabled": False}, "beta"]
        failures = self.reconcile(code=1)["failures"]
        failure, = failures
        self.assertRegex(failure, "plugin task cancelled.*may still be enabled.*antigravity: alpha@agent-tooling")
        self.assertEqual(self.states(), {"alpha": True})

    def test_cancelled_conversion_stops_the_update_and_keeps_the_installed_copy(self) -> None:
        self.stand_in()
        self.reconcile()
        original = self.installed.read_bytes()
        self.skill.write_text(self.skill.read_text().replace("One", "Two"))
        (self.market / "plugins/alpha/CANCEL").touch()
        self.commit("two")
        report = self.reconcile("--update", code=1)
        self.assertEqual(report["failures"], ["plugin task cancelled"])
        self.assertFalse(report["verified"])
        self.assertFalse(report["changed"])
        self.assertEqual(self.installed.read_bytes(), original)

    def test_turning_a_plugin_off_never_reaches_another_with_its_name(self) -> None:
        self.stand_in()
        other = self.target.with_name("personal")
        other.mkdir(parents=True)
        (other / "plugin.json").write_text(json.dumps({"name": "alpha", "version": "9.0.0"}))
        self.spec["selection"]["plugins"] = [{"name": "alpha", "default_enabled": False}]
        failure, = self.reconcile(code=1)["failures"]
        self.assertRegex(failure, "also turn off the plugin in .*personal.*may still be enabled.*alpha@agent-tooling")
        self.assertEqual(self.states(), {"alpha": True, "personal": True})

    def test_a_mistaken_listing_does_not_replace_an_installed_plugin(self) -> None:
        self.stand_in()
        self.reconcile()
        shutil.copytree(self.market / "plugins/alpha", self.market / "plugins/beta")
        (self.market / "plugins/beta/.claude-plugin/plugin.json").write_text(json.dumps({"name": "beta", "version": "2.0.0"}))
        catalog = self.market / ".claude-plugin/marketplace.json"
        catalog.write_text(catalog.read_text().replace("./plugins/alpha", "./plugins/beta"))
        self.commit("mistake")
        self.assertIn("its own manifest names it 'beta'", self.reconcile("--update", code=1)["failures"][0])
        self.assertEqual(json.loads((self.target / "plugin.json").read_text())["name"], "alpha")

    def test_a_link_to_a_folder_left_out_of_a_sparse_checkout_is_followed(self) -> None:
        self.stand_in()
        (self.market / "shared").mkdir()
        (self.market / "shared/guide.md").write_text("guide")
        (self.market / "plugins/alpha/guide.md").symlink_to("../../shared/guide.md")
        self.commit("share")
        self.spec["registration"]["sparse_paths"] = ["plugins"]
        self.reconcile()
        self.assertEqual((self.target / "guide.md").read_text(), "guide")
        self.assertNotIn("left out", self.warnings)

    def test_verification_fails_for_a_folder_that_holds_no_plugin(self) -> None:
        self.stand_in()
        self.target.mkdir(parents=True)
        (self.target / "notes.txt").write_text("mine")
        self.assertIn("alpha@agent-tooling: selected plugin is missing", self.reconcile("--verify-only", code=1)["failures"][0])
        (self.target / "plugin.json").write_text(json.dumps({"name": "alpha", "version": "1.0.0"}))
        report = self.reconcile("--verify-only")
        self.assertEqual((report["verified"], len(report["deferred"])), (False, 1))

    def publish(self, *entries: dict) -> None:
        path = self.market / ".claude-plugin/marketplace.json"
        catalog = json.loads(path.read_text())
        path.write_text(json.dumps({**catalog, "plugins": [catalog["plugins"][0], *entries]}))
        self.spec["selection"]["plugins"] = [entry["name"] for entry in entries]
        self.commit("publish")

    def repository(self, name: str, folder: str = "") -> Path:
        """A plugin repository as many are published: no manifest, and a link inside it and one out of it."""
        root = self.f.root / name
        skill = root / folder / "skills/first/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: first\ndescription: Example\n---\nOne\n")
        (root / "NOTES.md").write_text("notes")
        (root / folder / "LINKED.md").symlink_to(os.path.relpath(root / "NOTES.md", root / folder))
        (root / folder / "OUTSIDE.md").symlink_to(self.f.root / "manifest.json")
        (root / folder / "AROUND").symlink_to(".")
        git("init", "--quiet", "--initial-branch", "main", cwd=root)
        git("add", "-A", cwd=root)
        git("commit", "-qm", "one", cwd=root)
        return root

    def change(self, root: Path, skill: Path) -> None:
        skill.write_text(skill.read_text().replace("One", "Two"))
        git("commit", "-qam", "two", cwd=root)

    def plugins_from_other_repositories(self) -> None:
        moving, pinned = self.repository("moving"), self.repository("pinned", "tools/beta")
        commit = git("rev-parse", "HEAD", cwd=pinned)
        fixed = {"source": "git-subdir", "url": str(pinned), "path": "tools/beta", "ref": "main", "sha": commit}
        self.publish({"name": "follows", "description": "Example", "version": "3.0.0", "source": {"source": "url", "url": str(moving)}},
                     {"name": "stays", "description": "Example", "source": fixed})
        self.assertTrue(self.reconcile()["verified"])
        self.assertIn("follows: OUTSIDE.md: left out", self.warnings)
        rows = {row["name"]: row for row in json.loads(self.agy("plugin", "list", "--json"))}
        self.assertEqual({name: (row.get("version"), row["skills"]) for name, row in rows.items()}, {"follows": ("3.0.0", ["first"]), "stays": (None, ["first"])})
        for name in ("follows", "stays"):
            folder = self.target.with_name(name)
            self.assertEqual((folder / "LINKED.md").read_text(), "notes")
            self.assertFalse(any((folder / absent).exists() for absent in ("OUTSIDE.md", "AROUND", ".git")))
        self.assertFalse(self.reconcile()["actions"])
        self.assertFalse(self.reconcile("--update")["actions"])
        # A repository without a pinned commit is followed even while the marketplace stays the same.
        self.change(moving, moving / "skills/first/SKILL.md")
        self.change(pinned, pinned / "tools/beta/skills/first/SKILL.md")
        self.assertEqual([action["resource"] for action in self.reconcile("--update")["actions"]], ["follows@agent-tooling"])
        latest = {**fixed, "sha": git("rev-parse", "HEAD", cwd=pinned)}
        self.publish({"name": "stays", "description": "Example", "source": latest})
        self.reconcile("--update")
        for name in ("follows", "stays"):
            self.assertIn("Two", (self.target.with_name(name) / "skills/first/SKILL.md").read_text())
        # What the marketplace says about a pinned plugin reaches it too, and an unrelated change of the marketplace does not.
        self.publish({"name": "stays", "description": "Example", "version": "2.0.0", "source": latest})
        self.assertTrue(self.reconcile("--update")["changed"])
        self.assertEqual(json.loads((self.target.with_name("stays") / "plugin.json").read_text())["version"], "2.0.0")
        (self.market / "README.md").write_text("unrelated")
        self.commit("unrelated")
        self.assertFalse(self.reconcile("--update")["actions"])

    def test_plugins_from_other_repositories(self) -> None:
        self.stand_in()
        self.plugins_from_other_repositories()

    @unittest.skipUnless(shutil.which("agy"), "requires agy on PATH")
    def test_plugins_from_other_repositories_with_the_real_client(self) -> None:
        (self.f.bin / "agy").symlink_to(Path(shutil.which("agy")).resolve())
        self.plugins_from_other_repositories()

    def test_a_plugin_from_npm(self) -> None:
        self.stand_in()
        archive, calls = self.f.root / "package.tgz", self.f.root / "npm.jsonl"
        npm = self.f.bin / "npm"
        npm.write_text(f"#!{sys.executable}\nimport json, shutil, sys\nwith open({str(calls)!r}, 'a') as log:\n    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                       f"shutil.copy({str(archive)!r}, 'package.tgz')\n")
        npm.chmod(0o755)

        def pack(text: str, extra: str = "package/README.md") -> None:
            with tarfile.open(archive, "w:gz") as bundle:
                for name, content in (("package/skills/first/SKILL.md", f"---\nname: first\ndescription: Example\n---\n{text}\n"), (extra, "extra")):
                    member = tarfile.TarInfo(name)
                    member.size = len(content)
                    bundle.addfile(member, io.BytesIO(content.encode()))

        entry = {"name": "beta", "description": "Example", "source": {"source": "npm", "package": "@owner/beta", "version": "1.2.3"}}
        self.publish(entry)
        pack("One", extra="../escaped")
        self.assertIn("cannot unpack @owner/beta", self.reconcile(code=1)["failures"][0])
        pack("One")
        self.assertTrue(self.reconcile()["verified"])
        command = json.loads(calls.read_text().splitlines()[-1])
        self.assertEqual((command[0], command[-2:]), ("pack", ["--", "@owner/beta@1.2.3"]))
        self.assertIn("--ignore-scripts", command)
        installed = self.target.with_name("beta") / "skills/first/SKILL.md"
        self.assertIn("One", installed.read_text())
        pack("Two")
        self.assertFalse(self.reconcile("--update")["actions"])  # a published version never changes
        self.publish({**entry, "source": {**entry["source"], "version": "1.3.0"}})
        self.assertTrue(self.reconcile("--update")["changed"])
        self.assertIn("Two", installed.read_text())

    def test_an_unsupported_or_unsafe_plugin_address_is_refused(self) -> None:
        self.stand_in()
        self.publish({"name": "beta", "source": {"source": "command", "command": "touch ran"}},
                     {"name": "gamma", "source": {"source": "url", "url": "http://example.invalid/gamma.git"}})
        failures = self.reconcile(code=1)["failures"]
        self.assertIn("unsupported marketplace source form", failures[0])
        self.assertIn("not an HTTPS address", failures[1])

    def test_an_all_plugin_selection_can_be_verified(self) -> None:
        self.stand_in()
        self.spec["selection"] = {"mode": "all"}
        self.assertIn("alpha@agent-tooling: selected plugin is missing", self.reconcile("--verify-only", code=1)["failures"][0])
        self.assertFalse((self.f.home / ".gemini").exists())
        self.reconcile()
        self.assertTrue(self.reconcile("--verify-only")["verified"])
        self.spec["selection"] = {"mode": "include", "plugins": ["alpha"], "available_plugins": ["gone"]}
        self.assertIn("gone@agent-tooling: selected available-only plugin is absent", self.reconcile("--verify-only", code=1)["failures"][0])

    @unittest.skipUnless(sys.platform.startswith("linux"), "install-all includes Antigravity by default on Linux")
    def test_install_all_includes_antigravity_when_it_is_present(self) -> None:
        others = ("--no-codex", "--no-claude")
        with unittest.mock.patch.object(install_all.shutil, "which", return_value=None), contextlib.redirect_stderr(io.StringIO()) as absent:
            with self.assertRaises(SystemExit):  # the machine running this test may have agy
                install_all.parse_args(others)
        self.assertIn("every host is disabled or absent", absent.getvalue())
        self.stand_in()
        self.assertEqual(self.install_all(*others, "--no-agy", only=()).returncode, 2)
        self.assertFalse(self.target.exists())
        result = self.install_all(*others, only=())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.target.is_dir())

    def test_install_all_can_start_plugins_disabled(self) -> None:
        self.stand_in()
        for _ in range(2):
            result = self.install_all("--start-disabled")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.states(), {"alpha": False})
        self.agy("plugin", "enable", "alpha")
        self.assertEqual(self.install_all("--start-disabled", "--force").returncode, 0)
        self.assertEqual(self.states(), {"alpha": True})

    @unittest.skipUnless(sys.platform.startswith("linux"), "install-all includes Antigravity by default on Linux")
    def test_a_source_mismatch_stops_install_all_before_it_changes_another_host(self) -> None:
        self.stand_in()
        (self.f.bin / "claude").write_text(f"#!/bin/sh\necho \"$@\" >> {self.f.root}/claude.log\necho '[]'\n")
        other = self.f.root / "checkout"
        shutil.copytree(self.market, other)
        self.assertEqual(self.install_all(source=other).returncode, 0)
        refused = self.install_all("--no-codex", only=())
        self.assertEqual(refused.returncode, 1)
        self.assertIn("source mismatch", refused.stderr)
        self.assertFalse((self.f.root / "claude.log").exists())

    def test_a_plugin_agy_cannot_load_is_not_installed(self) -> None:
        self.stand_in()
        self.source_manifest.write_text(json.dumps({"name": "alpha", "version": 5}))
        self.commit("broken")
        failure, = self.reconcile(code=1)["failures"]
        self.assertIn("plugin.json: invalid version", failure)
        self.assertFalse(self.target.exists())

    def test_a_copy_from_another_source_is_kept_until_someone_switches(self) -> None:
        self.stand_in()
        other = self.f.root / "checkout"
        shutil.copytree(self.market, other)
        (other / "plugins/alpha/skills/first/SKILL.md").write_text("---\nname: first\ndescription: Example\n---\nMine\n")
        self.assertEqual(self.install_all(source=other).returncode, 0)
        for arguments in ((), ("--update",)):
            with self.subTest(arguments=arguments):
                failure, = self.reconcile(*arguments, code=1)["failures"]
                self.assertIn("agy plugin uninstall alpha", failure)
                self.assertIn("Mine", self.installed.read_text())
        refused = self.install_all()
        self.assertIn("source mismatch", refused.stderr)
        self.assertNotIn("Traceback", refused.stderr)
        self.agy("plugin", "uninstall", "alpha")
        self.assertTrue(self.reconcile()["changed"])
        self.assertIn("One", self.installed.read_text())
        self.assertEqual(self.install_all("--replace-marketplace", source=other).returncode, 0)
        self.assertIn("Mine", self.installed.read_text())

    def test_the_same_source_under_another_ref_is_no_mismatch(self) -> None:
        self.stand_in()
        self.spec["registration"]["ref"] = "main"
        self.reconcile()
        bootstrap = self.install_all()
        self.assertEqual(bootstrap.returncode, 0, bootstrap.stderr)

    def test_update_follows_receipts_without_a_manifest_entry_and_counts_each_client(self) -> None:
        self.value = manifest(codex=CODEX_SPEC)
        self.assertEqual(self.reconcile("--update")["failures"], [])  # nothing of Antigravity here, so agy is not needed
        self.stand_in()
        self.assertEqual(self.install_all().returncode, 0)
        self.skill.write_text(self.skill.read_text().replace("One", "Two"))
        self.commit("two")
        result = self.f.run("--client", "codex", "--client", "antigravity", "--update", "--result-protocol", manifest_value=self.value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("0 native plugin update command(s) and 1 Antigravity plugin copy update(s) completed", result.stdout)
        self.assertIn("Two", self.installed.read_text())


class CursorTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.f = Fixture(Path(temporary.name))
        (self.f.bin / "cursor-agent").write_text("#!/bin/sh\nexit 0\n")
        (self.f.bin / "cursor-agent").chmod(0o755)
        self.market = self.f.root / "market"
        (self.market / ".cursor-plugin").mkdir(parents=True)
        (self.market / ".cursor-plugin/marketplace.json").write_text(json.dumps({"name": "tools", "plugins": [
            {"name": "alpha", "source": "plugins/alpha"}, {"name": "never", "source": "plugins/never", "minClientVersions": {"cursor": "never"}}]}))
        for name in ("alpha", "never"):
            (self.market / f"plugins/{name}/.cursor-plugin").mkdir(parents=True)
            (self.market / f"plugins/{name}/.cursor-plugin/plugin.json").write_text(json.dumps({"name": name, "version": "1.0.0"}))
        (self.market / "plugins/alpha/run.sh").write_text("#!/bin/sh\n")
        (self.market / "plugins/alpha/run.sh").chmod(0o755)
        git("init", "--quiet", "--initial-branch", "main", cwd=self.market)
        self.commit("initial")
        self.value = manifest(cursor={"marketplace": "tools", "platforms": ["linux", "darwin", "windows"],
                                      "registration": {"mode": "source", "source": str(self.market), "ref": "main"},
                                      "selection": {"mode": "all"}})
        self.value["marketplaces"][0]["provenance"]["evidence_url"] = "https://example.invalid/tools"
        self.value["marketplaces"][0]["provenance"]["kind"] = "platform-official"  # a local source has no provenance repository
        self.local = self.f.home / ".cursor/plugins/local"

    def commit(self, message: str) -> str:
        git("add", "-A", cwd=self.market)
        git("commit", "--quiet", "-m", message, cwd=self.market)
        return git("rev-parse", "HEAD", cwd=self.market)

    def run_cursor(self, *arguments: str) -> tuple[subprocess.CompletedProcess[str], dict]:
        result = self.f.run("--client", "cursor", "--format", "json", *arguments, manifest_value=self.value)
        return result, json.loads(result.stdout)

    def ledger(self) -> dict:
        return json.loads((self.f.home / ".cursor/plugins" / agent_plugins.LOCAL_LEDGER).read_text())

    def test_setup_copies_compatible_plugins_with_receipts_and_update_follows_upstream(self) -> None:
        result, report = self.run_cursor()
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(sorted(path.name for path in self.local.iterdir()), ["alpha"])
        receipt = self.ledger()["plugins"]["alpha"]
        self.assertEqual(receipt["commit"], git("rev-parse", "HEAD", cwd=self.market))
        self.assertEqual(receipt["digest"], agent_plugins.tree_digest(self.local / "alpha"))
        self.assertTrue(os.access(self.local / "alpha/run.sh", os.X_OK))
        # Upstream changes replace a clean copy.
        (self.market / "plugins/alpha/README.md").write_text("new\n")
        head = self.commit("readme")
        result, report = self.run_cursor("--update")
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual([(a["operation"], a["applied"]) for a in report["actions"]], [("update-plugin", True)])
        self.assertEqual((self.local / "alpha/README.md").read_text(), "new\n")
        self.assertEqual(self.ledger()["plugins"]["alpha"]["commit"], head)
        # Local edits block the next upstream change and are preserved.
        (self.local / "alpha/run.sh").write_text("#!/bin/sh\necho mine\n")
        (self.market / "plugins/alpha/README.md").write_text("newer\n")
        self.commit("readme again")
        result, report = self.run_cursor("--update")
        self.assertEqual(result.returncode, 0, report)
        self.assertEqual(report["actions"], [])
        self.assertIn("alpha@tools: local edits since installation block the available update; they are preserved", report["deferred"])
        self.assertEqual((self.local / "alpha/run.sh").read_text(), "#!/bin/sh\necho mine\n")
        self.assertFalse(any(path.name.startswith(agent_plugins.LOCAL_STAGE) for path in (self.f.home / ".cursor/plugins").iterdir()))

    def test_a_linked_catalog_folder_is_read(self) -> None:
        (self.market / ".cursor-plugin").rename(self.market / "catalog")
        (self.market / ".cursor-plugin").symlink_to("catalog", target_is_directory=True)
        self.commit("link the catalog")
        result = self.f.run("--client", "cursor", manifest_value=self.value)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.local / "alpha/run.sh").is_file())

    def test_unmanaged_directory_is_preserved(self) -> None:
        (self.local / "alpha").mkdir(parents=True)
        (self.local / "alpha/mine.txt").write_text("keep\n")
        result, report = self.run_cursor()
        self.assertEqual(result.returncode, 0, report)
        self.assertIn("alpha@tools: an unmanaged directory occupies plugins/local/alpha; it is preserved", report["deferred"])
        self.assertEqual(sorted(path.name for path in (self.local / "alpha").iterdir()), ["mine.txt"])


class CursorVerifyOnlyTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.f = Fixture(Path(temporary.name))
        self.source = "https://github.com/owner/tools.git"
        self.plugins = self.f.home / ".cursor/plugins"
        # Presence can be discovered, but neither executable may actually run.
        for name in ("cursor-agent", "git"):
            trap = self.f.bin / name
            trap.write_text(textwrap.dedent(f"""\
                #!{sys.executable}
                import json, os
                from pathlib import Path
                with (Path(os.environ["FAKE_STATE"]) / "calls.jsonl").open("a") as log:
                    log.write(json.dumps([{name!r}]) + "\\n")
                raise SystemExit(97)
                """))
            trap.chmod(0o755)

    def verify(self, selection: dict, *arguments: str) -> tuple[int, dict]:
        def snapshot():
            return {
                path.relative_to(self.f.root): (
                    path.stat().st_mode, path.stat().st_mtime_ns,
                    path.read_bytes() if path.is_file() else None,
                )
                for root in (self.f.home, self.f.state)
                for path in (root, *root.rglob("*"))
            }

        value = manifest(cursor={
            "marketplace": "tools", "platforms": ["linux", "darwin", "windows"],
            "registration": {"mode": "source", "source": self.source, "ref": "main"},
            "selection": selection,
        })
        before = snapshot()
        result = self.f.run(
            "--client", "cursor", "--format", "json", "--verify-only", *arguments,
            manifest_value=value, public_git_command=str(self.f.bin / "git"),
        )
        self.assertEqual(result.stderr, "")
        report = json.loads(result.stdout)
        self.assertEqual(report["actions"], [])
        self.assertIs(report["changed"], False)
        self.assertEqual(self.f.calls(), [])
        self.assertEqual(snapshot(), before)
        return result.returncode, report

    def seed_managed_alpha(self) -> None:
        target = self.plugins / "local/alpha"
        (target / ".cursor-plugin").mkdir(parents=True)
        (target / ".cursor-plugin/plugin.json").write_text('{"name":"alpha","version":"1.0.0"}')
        (self.plugins / agent_plugins.LOCAL_LEDGER).write_text(json.dumps({
            "schema_version": 1, "plugins": {"alpha": {
                "plugin": "alpha@tools", "marketplace_id": "tools", "source": self.source,
                "ref": "main", "sparse_paths": [], "commit": "a" * 40, "path": "plugins/alpha",
                "version": "1.0.0", "digest": agent_plugins.tree_digest(target),
            }},
        }))

    def test_all_selection_fails_when_marketplace_discovery_cannot_establish_installation(self) -> None:
        code, report = self.verify({"mode": "all"})
        self.assertIs(report["verified"], False)
        self.assertEqual(code, 1, report)
        self.assertEqual(report["deferred"], [])
        self.assertTrue(any("tools" in failure and "marketplace discovery" in failure
                            for failure in report["failures"]), report)

    def test_named_selection_distinguishes_missing_and_installed(self) -> None:
        selection = {"mode": "include", "plugins": ["alpha"]}
        code, report = self.verify(selection)
        self.assertEqual(code, 1, report)
        self.assertIs(report["verified"], False)
        self.assertTrue(any("alpha@tools" in failure and "missing" in failure
                            for failure in report["failures"]), report)

        self.seed_managed_alpha()
        code, report = self.verify(selection)
        self.assertEqual(code, 0, report)
        self.assertIs(report["verified"], True)
        self.assertEqual((report["failures"], report["deferred"]), ([], []))

    def test_available_only_discovery_is_still_deferred(self) -> None:
        self.seed_managed_alpha()
        code, report = self.verify({"mode": "include", "plugins": ["alpha"], "available_plugins": ["beta"]})
        self.assertEqual(code, 0, report)
        self.assertIs(report["verified"], False)
        self.assertEqual(report["failures"], [])
        self.assertTrue(any("available-only" in item and "marketplace discovery" in item
                            for item in report["deferred"]), report)

    def test_explicit_missing_client_deferral_is_still_nonblocking(self) -> None:
        (self.f.bin / "cursor-agent").unlink()
        code, report = self.verify({"mode": "all"}, "--defer-missing-client")
        self.assertEqual(code, 0, report)
        self.assertIs(report["verified"], False)
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["deferred"], ["cursor: missing client"])


class UnitTests(unittest.TestCase):
    def test_builtin_remains_observable_without_becoming_an_update_target(self):
        config = agent_plugins.parse_manifest(json.dumps(manifest(**{"claude-code": CLAUDE_SPEC})).encode())
        rows = [{"id": "helper@builtin", "scope": "user", "enabled": False, "defaultEnabled": True},
                {"id": "extra@builtin", "scope": "user", "enabled": True, "installPath": "/plugins/extra"}]
        state = agent_plugins.decode_installed(config, "claude-code", rows)
        self.assertFalse(state["helper@builtin"].enabled)
        tasks, _ = agent_plugins.update_tasks(config, "claude-code", state.items(),
                                               {"builtin": agent_plugins.Marketplace("owner/builtin")})
        self.assertEqual([t.resource for t in tasks if t.operation == "update-plugin"], ["extra@builtin"])

    def test_tree_digest_follows_the_receipt_format(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "b").mkdir()
            (root / "b/x").write_text("hi")
            (root / "a.sh").write_text("run")
            (root / "a.sh").chmod(0o755)
            expected = hashlib.sha256(b"f\0a.sh\0x\0" + b"3\0run" + b"d\0b\0" + b"f\0b/x\0-\0" + b"2\0hi").hexdigest()
            self.assertEqual(agent_plugins.tree_digest(root), "sha256:" + expected)
            (root / "link").symlink_to("a.sh")
            with self.assertRaises(agent_plugins.PluginError):
                agent_plugins.tree_digest(root)

    def test_manifest_rejects_sources_outside_their_provenance_and_external_overlaps(self) -> None:
        value = manifest(codex=CODEX_SPEC)
        value["marketplaces"][0]["clients"]["codex"] = {**CODEX_SPEC, "registration": {"mode": "source", "source": "https://github.com/other/tools.git"}}
        with self.assertRaisesRegex(agent_plugins.PluginError, "provenance"):
            agent_plugins.parse_manifest(json.dumps(value).encode())
        value = manifest(codex=CODEX_SPEC)
        value["policies"]["externally_managed_plugins"] = ["alpha@tools"]
        with self.assertRaisesRegex(agent_plugins.PluginError, "external plugin"):
            agent_plugins.parse_manifest(json.dumps(value).encode())

    def test_manifest_rejects_a_disabled_start_that_cannot_take_effect(self) -> None:
        def parse(client: str, spec: dict, **selection) -> agent_plugins.Manifest:
            return agent_plugins.parse_manifest(json.dumps(manifest(**{client: {**spec, "selection": {"mode": "include", **selection}}})).encode())

        off = {"name": "gamma", "default_enabled": False}
        cursor = {key: value for key, value in CLAUDE_SPEC.items() if key != "scope"}
        builtin = {**cursor, "marketplace": "antigravity-plugins-official", "registration": {"mode": "existing"}}
        parse("codex", CODEX_SPEC, plugins=[off, {"name": "beta", "default_enabled": True}])
        parse("antigravity", cursor, plugins=[off])
        parse("antigravity", builtin, plugins=[off])
        for client, spec, selection in (
            ("codex", CODEX_SPEC, {"plugins": [{"name": "gamma", "default_enabled": "no"}]}),
            ("codex", CODEX_SPEC, {"plugins": ["alpha"], "available_plugins": [off]}),  # never installed
            ("cursor", cursor, {"plugins": [off]}),  # local copies have no disabled state
        ):
            with self.subTest(client=client, selection=selection), self.assertRaisesRegex(agent_plugins.PluginError, "default_enabled"):
                parse(client, spec, **selection)

    def test_a_plugin_source_is_read_as_claude_code_defines_it(self) -> None:
        sha = "a" * 40
        for value, expected in (
            ({"source": "github", "repo": "owner/tools", "ref": "v1"}, ("git:https://github.com/owner/tools.git@v1", False)),
            ({"source": "url", "url": "https://example.invalid/a.git", "ref": "main", "sha": sha}, (f"git:https://example.invalid/a.git@{sha}", True)),
            ({"source": "git-subdir", "url": "owner/tools", "path": "./plugins/a/"}, ("git:https://github.com/owner/tools.git@latest#plugins/a", False)),
            ({"source": "npm", "package": "@owner/a", "version": "^1.0.0"}, ("npm:@owner/a@^1.0.0", False)),
            ({"source": "npm", "package": "a", "version": "1.0.0", "registry": "https://npm.example"}, ("npm:a@1.0.0 from https://npm.example", True)),
        ):
            with self.subTest(value=value):
                hosted = agent_plugins.hosted_source(value)
                self.assertEqual((str(hosted), hosted.fixed), expected)
        for value in (None, "text", {"source": "command", "command": "true"}, {"source": "url"}, {"source": "url", "url": "--upload-pack=true"},
                      {"source": "url", "url": "https://example.invalid/a.git", "sha": "main"}, {"source": "url", "url": "https://example.invalid/a.git", "ref": "-x"},
                      {"source": "git-subdir", "url": "owner/tools", "path": "../a"}, {"source": "npm", "package": "a", "version": "file:/etc"},
                      {"source": "npm", "package": "git+https://example.invalid/a.git"}, {"source": "npm", "package": "a", "registry": "http://npm.example"}):
            with self.subTest(value=value):
                self.assertIsNone(agent_plugins.hosted_source(value))
        self.assertEqual([agent_plugins.git_url(text) for text in ("owner/tools", "https://example.invalid/a.git", "/srv/tools", "./owner/tools")],
                         ["https://github.com/owner/tools.git", "https://example.invalid/a.git", "/srv/tools", "./owner/tools"])

    def test_npm_shim_rewrites_only_the_registry_tarball_of_the_resolved_package(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            real = Path(raw) / "node tools"
            real.mkdir()
            if os.name == "nt":
                if not shutil.which("node.exe"):
                    self.skipTest("Node.js required for Windows npm launcher")
                (real / "npm.cmd").write_text("@exit /b 97\n", encoding="ascii")
                cli = real / "node_modules" / "npm" / "bin" / "npm-cli.js"
                cli.parent.mkdir(parents=True)
                cli.write_text(
                    'const args = process.argv.slice(2);\n'
                    'if (args[0] !== "config") console.log(JSON.stringify(args));\n'
                    'else if (args[2] === "@scope:registry") console.log("https://scoped.example/");\n'
                    'else if (args[2] !== "registry") console.log("undefined");\n'
                    'else console.log(args.includes("--registry=https://other.example") ? "https://other.example/" : "https://registry.npmjs.org/");\n',
                    encoding="utf-8",
                )
            else:
                (real / "npm").write_text(textwrap.dedent(f"""\
                    #!{sys.executable}
                    import json, sys
                    if sys.argv[1:4] == ["config", "get", "registry"]:
                        print("https://other.example/" if "--registry=https://other.example" in sys.argv else "https://registry.npmjs.org/")
                    elif sys.argv[1:3] == ["config", "get"]:
                        print("https://scoped.example/" if sys.argv[3] == "@scope:registry" else "undefined")
                    else:
                        print(json.dumps(sys.argv[1:]))
                    """))
                (real / "npm").chmod(0o755)
            base = {**os.environ, "PATH": str(real) + os.pathsep + os.environ.get("PATH", os.defpath)}
            with agent_plugins.claude_npm_environment(base) as environment:
                # The shim directory leads PATH twice to prove it never resolves itself.
                shim_dir = environment["PATH"].split(os.pathsep)[0]
                environment = {**environment, "PATH": os.pathsep.join([shim_dir, environment["PATH"]])}

                def npm(*arguments: str) -> list[str]:
                    launcher = Path(shim_dir) / ("npm.cmd" if os.name == "nt" else "npm")
                    result = subprocess.run([str(launcher), *arguments], env=environment, capture_output=True,
                                            text=True, timeout=30, check=True)
                    return json.loads(result.stdout)

                url = "https://registry.npmjs.org/example/-/example-1.2.3.tgz"
                flags = ("--cache", "cache with spaces", "pack", "--ignore-scripts", "--loglevel=error", "--")
                self.assertEqual(npm(*flags, url), [*flags, "example@1.2.3"])
                scoped = "https://registry.npmjs.org/@scope/tool/-/tool-1.2.3-beta.1.tgz"
                self.assertEqual(npm("pack", "--", scoped), ["pack", "--", scoped])
                scoped_url = scoped.replace("registry.npmjs.org", "scoped.example")
                self.assertEqual(npm("pack", "--", scoped_url), ["pack", "--", "@scope/tool@1.2.3-beta.1"])
                self.assertEqual(npm("pack", "--", scoped.replace("@scope", "@other")),
                                 ["pack", "--", "@other/tool@1.2.3-beta.1"])
                override = ["--registry=https://other.example", "pack", "--"]
                self.assertEqual(npm(*override, url), [*override, url])
                for untouched in ("https://example.com/example/-/example-1.2.3.tgz", "https://registry.npmjs.org/a/-/b-1.0.0.tgz"):
                    self.assertEqual(npm("pack", "--", untouched), ["pack", "--", untouched])
                self.assertEqual(npm("view", "--json", "--", "example@1.2.3"), ["view", "--json", "--", "example@1.2.3"])
                if os.name == "nt":
                    prefix = Path(raw) / "global prefix"
                    cli.with_name("npm-prefix.js").write_text(f"console.log({json.dumps(str(prefix))});", encoding="utf-8")
                    upgraded = prefix / cli.relative_to(real)
                    upgraded.parent.mkdir(parents=True)
                    upgraded.write_text('console.log(JSON.stringify(["upgraded"]));', encoding="utf-8")
                    self.assertEqual(npm("--version"), ["upgraded"])
            self.assertFalse(Path(shim_dir).exists())


class FailureContainmentTests(unittest.TestCase):
    def test_interrupted_fallback_replacement_restores_the_previous_copy(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw) / ".cursor"
            stage = home / "plugins" / (agent_plugins.LOCAL_STAGE + "x")
            (stage / ("alpha" + agent_plugins.DISPLACED)).mkdir(parents=True)
            (stage / ("alpha" + agent_plugins.DISPLACED) / "kept.txt").write_text("old\n")
            (home / "plugins/local").mkdir()
            agent_plugins.LocalClient(home, None, {}, lambda: None).clear_residue()
            self.assertEqual((home / "plugins/local/alpha/kept.txt").read_text(), "old\n")
            self.assertFalse(stage.exists())

    def test_failed_second_move_puts_the_previous_copy_back(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "target").mkdir()
            (root / "target/old").write_text("old")
            missing = root / "absent-staged"
            with unittest.mock.patch.object(agent_plugins, "_renameat2", return_value=False):
                with self.assertRaises(OSError):
                    agent_plugins.exchange(missing, root / "target", root / "displaced")
            self.assertEqual((root / "target/old").read_text(), "old")

    def test_exchange_swaps_both_trees(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            for name in ("staged", "target"):
                (root / name).mkdir()
                (root / name / "who").write_text(name)
            displaced = agent_plugins.exchange(root / "staged", root / "target", root / "displaced")
            self.assertEqual((root / "target/who").read_text(), "staged")
            self.assertEqual((displaced / "who").read_text(), "target")

    class FlakyNative:
        def __init__(self, failures: list[str]):
            self.failures, self.calls = list(failures), 0

        def execute(self, task, timeout) -> None:
            self.calls += 1
            if self.failures:
                raise agent_plugins.PluginError(self.failures.pop(0))

        def stop(self) -> None:
            pass

    def apply(self, native, operation: str = "refresh-marketplace"):
        options = agent_plugins.Options("codex", "linux", frozenset(), True, False, False, 60)
        report = agent_plugins.Report()
        task = agent_plugins.Task(operation, "tools", ("plugin", "marketplace", "upgrade", "tools", "--json"))
        with unittest.mock.patch.object(agent_plugins, "RETRY_DELAYS", (0, 0)):
            agent_plugins.apply_task(native, options, task, report, lambda: None)
        return report

    def test_a_timed_out_marketplace_refresh_is_retried_until_it_succeeds(self) -> None:
        native = self.FlakyNative(["exit 1: Failed to upgrade marketplace `tools`: git clone marketplace source timed out after 30s",
                                   "exit 128: fatal: unable to access 'https://github.com/owner/tools.git/': Could not resolve host: github.com"])
        report = self.apply(native)
        self.assertEqual(native.calls, 3)
        self.assertTrue(report.actions[0].applied)

    def test_a_marketplace_fetch_of_a_copying_client_is_retried(self) -> None:
        with tempfile.TemporaryDirectory() as raw, unittest.mock.patch.object(agent_plugins, "RETRY_DELAYS", (0, 0)):
            store = agent_plugins.LocalClient(Path(raw), Path(GIT), {}, lambda: None)
            for failures, attempts in ((["Git fetch failed: Could not resolve host: github.com"], 2), (["Git fetch failed: repository not found"], 1)):
                calls: list[str] = []

                def run(step: str, arguments: list, timeout: int) -> str:
                    calls.append(step)
                    if step == "fetch" and len(calls) - 1 <= len(failures):
                        raise agent_plugins.PluginError(failures[len(calls) - 2])
                    return "a" * 40
                with unittest.mock.patch.object(store, "git", run), contextlib.suppress(agent_plugins.PluginError):
                    store.clone("owner/tools", None, [], 1, Path(raw))
                self.assertEqual(calls.count("fetch"), attempts)

    def test_a_plugin_update_gives_up_after_the_last_retry(self) -> None:
        native = self.FlakyNative(["exit 1: early EOF"] * 3)
        with self.assertRaisesRegex(agent_plugins.PluginError, "update-plugin tools failed: exit 1: early EOF"):
            self.apply(native, "update-plugin")
        self.assertEqual(native.calls, 3)

    def test_deterministic_failures_and_non_idempotent_operations_are_not_retried(self) -> None:
        for operation, failure in (("refresh-marketplace", "exit 1: marketplace `tools` is not configured"),
                                   ("install-plugin", "exit 1: git clone timed out after 30s"),
                                   ("add-marketplace", "exit 1: Could not resolve host: github.com")):
            native = self.FlakyNative([failure])
            with self.assertRaises(agent_plugins.PluginError):
                self.apply(native, operation)
            self.assertEqual(native.calls, 1, operation)

    def test_cancellation_during_a_retry_pause_stops_immediately(self) -> None:
        def cancelled() -> None:
            raise agent_plugins.Cancelled("cancelled")
        with self.assertRaises(agent_plugins.Cancelled):
            agent_plugins.pause(60, cancelled)

    def test_timeout_ends_the_whole_process_group(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            pid_file = Path(raw) / "child"
            script = f"sleep 30 & echo $! > {pid_file}; wait"
            with self.assertRaisesRegex(agent_plugins.PluginError, "timed out"):
                agent_plugins.bounded_run(["/bin/sh", "-c", script], environment=dict(os.environ), cwd=None, timeout=1, stop=lambda: None)
            child = int(pid_file.read_text())
            for _ in range(50):
                try:
                    os.kill(child, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.1)
            else:
                self.fail("the grandchild survived the timeout")

    def test_cancellation_between_clients_keeps_what_already_ran(self) -> None:
        self.check_cancellation(owners=[], clients=["codex", "claude-code"])

    @unittest.skipUnless(os.name == "posix", "Codex agent projection requires a POSIX host")
    def test_cancellation_during_agent_projection_is_reported_once(self) -> None:
        for clients in (["codex"], ["codex", "claude-code"]):
            with self.subTest(clients=clients):
                self.check_cancellation(owners=["alpha@tools"], clients=clients)

    def check_cancellation(self, owners: list[str], clients: list[str]) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            fixture = Fixture(root)
            codex_home = fixture.home / ".codex"
            if owners:
                codex_home.mkdir()
                (codex_home / agent_plugins.AGENT_INTENT).write_text(json.dumps({"schema_version": 1, "owners": owners}))
            fixture.manifest.write_text(json.dumps(manifest(codex=CODEX_SPEC, **{"claude-code": CLAUDE_SPEC})))
            args = agent_plugins.parse_args(["--manifest", str(fixture.manifest), "--home", str(fixture.home), "--dry-run",
                                             *(arg for client in clients for arg in ("--client", client))])
            done = agent_plugins.Report(actions=[agent_plugins.Action("codex", "install-plugin", "alpha@tools", True)], changed=True)
            with unittest.mock.patch.object(agent_plugins, "run_native", return_value=done) as run, \
                    unittest.mock.patch.object(agent_plugins.shutil, "which", return_value=str(fixture.bin / "codex")), \
                    unittest.mock.patch.dict(os.environ, {"CODEX_HOME": str(codex_home),
                                                         "XDG_STATE_HOME": str(root / "state-home")}):
                report = agent_plugins.execute(args, lambda: run.called)
            run.assert_called_once()
            self.assertEqual([a.resource for a in report.actions], ["alpha@tools"])
            self.assertTrue(report.changed)
            self.assertFalse(report.verified)
            self.assertEqual(report.failures, ["plugin task cancelled"])

    def test_updater_and_install_all_take_one_agent_tooling_lock(self) -> None:
        with tempfile.TemporaryDirectory() as raw, \
                unittest.mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(Path(raw) / "state")}):
            expected = Path(raw) / "state/agent-tooling/agent-plugins.lock"
            self.assertEqual(install_all.lifecycle_lock_path(Path(raw) / "home"), expected)
            with install_all.lifecycle_lock():
                with self.assertRaisesRegex(agent_plugins.PluginError, "another agent-plugin operation"):
                    with agent_plugins.coordination_lock(Path(raw) / "home"):
                        pass
            with agent_plugins.coordination_lock(Path(raw) / "home"):
                with self.assertRaisesRegex(install_all.InstallError, "another agent-plugin lifecycle operation"):
                    with install_all.lifecycle_lock():
                        pass

    def test_failure_text_keeps_the_cause_without_credentials(self) -> None:
        completed = subprocess.CompletedProcess([], 1, "", "fatal: https://user:ghp_abcdefghijklmnopqrstuvwxyz@github.com/x.git: code EALLOWREMOTE\n")
        detail = agent_plugins.failure_detail(completed)
        self.assertIn("EALLOWREMOTE", detail)
        self.assertNotIn("ghp_", detail)
        self.assertNotIn("user:", detail)

    def test_native_clients_keep_the_caller_environment_unless_a_public_git_is_selected(self) -> None:
        with unittest.mock.patch.dict(os.environ, {"GIT_DIR": "/x", "GH_TOKEN": "t", "SSH_AUTH_SOCK": "/agent"}):
            plain = agent_plugins.native_environment(None, Path("/home/u"))
            self.assertEqual((plain["GIT_DIR"], plain["GH_TOKEN"], plain["HOME"]), ("/x", "t", "/home/u"))
            routed = agent_plugins.native_environment(Path("/opt/git/bin/git"), Path("/home/u"))
            self.assertNotIn("GIT_DIR", routed)
            self.assertNotIn("GH_TOKEN", routed)
            self.assertEqual(routed["SSH_AUTH_SOCK"], "/agent")
            self.assertTrue(routed["PATH"].startswith("/opt/git/bin" + os.pathsep))
            self.assertEqual((routed["GIT_CONFIG_KEY_0"], routed["GIT_CONFIG_VALUE_0"]), ("credential.helper", ""))

if __name__ == "__main__":
    unittest.main()
