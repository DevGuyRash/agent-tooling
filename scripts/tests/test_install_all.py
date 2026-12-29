from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.install_all import (
    HostState,
    Identity,
    InstallError,
    InstalledArtifact,
    discover,
    hash_tree,
    parse_args,
    plan_host,
    preserve_claude_registry,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALL_ALL = REPO_ROOT / "scripts" / "install-all"
CODEX_MARKETPLACE = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"
CLAUDE_MARKETPLACE = REPO_ROOT / ".claude-plugin" / "marketplace.json"


def write_fake_cli(path: Path, command_name: str) -> None:
    path.write_text(
        textwrap.dedent(
            f"""\
            #!{sys.executable}
            import json
            import os
            import subprocess
            import sys
            from pathlib import Path

            state_path = Path(__file__).with_name(".{command_name}.state.json")
            if state_path.exists():
                state = json.loads(state_path.read_text(encoding="utf-8"))
            else:
                configured = json.loads(os.environ.get("AGENT_TOOLING_FAKE_MARKETPLACES", "{{}}"))
                installed = json.loads(os.environ.get("AGENT_TOOLING_FAKE_INSTALLED", "{{}}"))
                state = {{"marketplaces": [item if isinstance(item, dict) else {{"name": item}} for item in configured.get({command_name!r}, [])], "installed": installed.get({command_name!r}, [])}}

            def save():
                state_path.write_text(json.dumps(state), encoding="utf-8")

            def choose(selector, scope, value):
                if scope == "user":
                    path = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "settings.json"
                    settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {{}}
                    settings.setdefault("enabledPlugins", {{}})[selector] = value
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(settings), encoding="utf-8")

            with open(os.environ["AGENT_TOOLING_FAKE_CLI_LOG"], "a", encoding="utf-8") as handle:
                handle.write(json.dumps({{"command": {command_name!r}, "args": sys.argv[1:]}}) + "\\n")
            if sys.argv[1:] == ["plugin", "marketplace", "list", "--json"]:
                payload = state["marketplaces"]
                if {command_name!r} == "codex":
                    payload = {{"marketplaces": payload}}
                print(json.dumps(payload))
            elif sys.argv[1:] == ["plugin", "list", "--json"]:
                payload = state["installed"]
                installed_root = Path(os.environ["AGENT_TOOLING_FAKE_REMOTE_INSTALL"])
                if not installed_root.exists():
                    installed_root = Path(os.environ["AGENT_TOOLING_FAKE_GIT_SOURCE"])
                for item in payload:
                    item.setdefault("installPath", str(installed_root / "plugins" / item["pluginId"].split("@", 1)[0]))
                    if item["pluginId"] == os.environ.get("AGENT_TOOLING_FAKE_PROJECT_OFF"):
                        item["enabled"] = False  # Claude reports the current project's choice for every scope
                print(json.dumps({{"installed": payload}} if {command_name!r} == "codex" else payload))
            elif sys.argv[1:4] == ["plugin", "marketplace", "add"]:
                args = sys.argv[1:]
                source = args[-1] if {command_name!r} == "codex" else args[args.index("--scope") + 2]
                state["marketplaces"] = [{{"name": "agent-tooling", "source": source, "path": source}}]
                save()
            elif sys.argv[1:4] == ["plugin", "marketplace", "remove"]:
                state["marketplaces"] = []
                save()
            elif sys.argv[1:4] in (["plugin", "marketplace", "upgrade"], ["plugin", "marketplace", "update"]):
                if os.environ.get("AGENT_TOOLING_FAKE_CLIENT_RUNS_GIT") == "1":
                    subprocess.run(["git", "--version"], check=True, stdin=subprocess.DEVNULL)
            elif sys.argv[1:3] == ["plugin", "uninstall"]:
                args = sys.argv[1:]
                selector = args[-1]
                scope = args[args.index("--scope") + 1]
                project_path = os.getcwd() if scope != "user" else None
                state["installed"] = [item for item in state["installed"] if
                    (item["pluginId"], item.get("scope", "user"), item.get("projectPath")) !=
                    (selector, scope, project_path)]
                save()
            elif sys.argv[1:3] in (["plugin", "add"], ["plugin", "install"], ["plugin", "update"]):
                args = sys.argv[1:]
                selector = next(value for value in args[2:] if "@" in value)
                if selector == os.environ.get("AGENT_TOOLING_FAKE_FAIL_PLUGIN"):
                    raise SystemExit("injected plugin mutation failure")
                versions = json.loads(os.environ["AGENT_TOOLING_FAKE_VERSIONS"])
                scope = args[args.index("--scope") + 1] if "--scope" in args else "user"
                project_path = os.getcwd() if scope != "user" else None
                current = next((item for item in state["installed"] if item["pluginId"] == selector and item.get("scope", "user") == scope and item.get("projectPath") == project_path), None)
                enabled = os.environ.get("AGENT_TOOLING_FAKE_INSTALL_ENABLED", "1") == "1"
                if current is None:
                    record = {{"pluginId": selector, "version": versions[selector], "enabled": enabled, "scope": scope}}
                    if project_path: record["projectPath"] = project_path
                    state["installed"].append(record)
                else:
                    current["version"] = versions[selector]
                    if {command_name!r} == "codex":
                        current["enabled"] = enabled  # Codex enables a plugin it installs or updates
                if {command_name!r} == "claude" and current is None:
                    choose(selector, scope, True)
                save()
            elif {command_name!r} == "claude" and sys.argv[1:3] == ["plugin", "disable"]:
                args = sys.argv[1:]
                for item in state["installed"]:
                    if (item["pluginId"], item["scope"]) == (args[2], args[args.index("--scope") + 1]) and args[2] != os.environ.get("AGENT_TOOLING_FAKE_KEEP_ON"):
                        item["enabled"] = False
                        choose(args[2], item["scope"], False)
                save()
            elif {command_name!r} == "codex" and sys.argv[1:] == ["app-server"]:
                for line in sys.stdin:
                    request = json.loads(line)
                    if request["method"] == "config/value/write":
                        for item in state["installed"]:
                            if request["params"]["keyPath"] == f'plugins."{{item["pluginId"]}}".enabled':
                                item["enabled"] = request["params"]["value"]
                        save()
                    if "id" in request:
                        print(json.dumps({{"id": request["id"], "result": {{}}}}), flush=True)
            else:
                raise SystemExit("unexpected arguments: " + " ".join(sys.argv[1:]))
            """
        ),
        encoding="utf-8",
    )
    path.chmod(0o755)


def write_fake_git(path: Path, checkout_files: list[str]) -> None:
    path.write_text(
        textwrap.dedent(
            f"""\
            #!{sys.executable}
            import os
            import shutil
            import sys
            import json
            from pathlib import Path

            with open(os.environ["AGENT_TOOLING_FAKE_GIT_LOG"], "a", encoding="utf-8") as handle:
                handle.write(json.dumps(sys.argv[1:]) + "\\n")
            if sys.argv[1:] == ["--version"]:
                print("git version fake")
            elif sys.argv[1] == "clone":
                source = Path(os.environ["AGENT_TOOLING_FAKE_GIT_SOURCE"])
                # Keep the host's installed payload separate for the installer's digest check.
                for root in (Path(sys.argv[-1]), Path(os.environ["AGENT_TOOLING_FAKE_REMOTE_INSTALL"])):
                    for relative in {checkout_files!r}:
                        target = root / relative
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source / relative, target)
            else:
                raise SystemExit("unsupported git arguments")
            """
        ),
        encoding="utf-8",
    )
    path.chmod(0o755)


def write_rejecting_git(path: Path) -> None:
    path.write_text(
        f"#!{sys.executable}\nraise SystemExit('caller Git must not be used')\n",
        encoding="utf-8",
    )
    path.chmod(0o755)


def write_stateful_fake_cli(path: Path, command_name: str, state_path: Path) -> None:
    path.write_text(
        textwrap.dedent(
            f"""\
            #!{sys.executable}
            import json
            import os
            import sys
            from pathlib import Path

            state_path = Path({str(state_path)!r})
            state = json.loads(state_path.read_text(encoding="utf-8"))
            args = sys.argv[1:]
            with open(os.environ["AGENT_TOOLING_FAKE_CLI_LOG"], "a", encoding="utf-8") as handle:
                handle.write(json.dumps({{"command": {command_name!r}, "args": args}}) + "\\n")

            def save():
                state_path.write_text(json.dumps(state), encoding="utf-8")
                if {command_name!r} == "claude":
                    registry = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "plugins" / "installed_plugins.json"
                    registry.parent.mkdir(parents=True, exist_ok=True)
                    entries = {{}}
                    for item in state["installed"]:
                        entries.setdefault(item["pluginId"], []).append({{k:v for k,v in item.items() if k not in ("pluginId", "enabled")}})
                    registry.write_text(json.dumps({{"version": 2, "plugins": entries}}), encoding="utf-8")

            if args == ["plugin", "marketplace", "list", "--json"]:
                items = state["marketplaces"]
                print(json.dumps({{"marketplaces": items}} if {command_name!r} == "codex" else items))
            elif args == ["plugin", "list", "--json"]:
                installed = state["installed"]
                for item in installed:
                    item.setdefault("installPath", str(Path({str(REPO_ROOT)!r}) / "plugins" / item["pluginId"].split("@", 1)[0]))
                print(json.dumps({{"installed": installed}} if {command_name!r} == "codex" else installed))
            elif args[:3] == ["plugin", "marketplace", "add"]:
                source = next(value for value in args[3:] if not value.startswith("-") and value not in ("user", "project", "local", ".agents/plugins", ".claude-plugin", "plugins", "main"))
                state["marketplaces"] = [{{"name": "agent-tooling", "source": source, "path": source}}]
                save()
            elif args[:3] in (["plugin", "marketplace", "upgrade"], ["plugin", "marketplace", "update"]):
                pass
            elif args[:2] == ["plugin", "uninstall"]:
                state["installed"] = [item for item in state["installed"] if item["pluginId"] != args[-1]]
                save()
            elif args[:2] in (["plugin", "add"], ["plugin", "install"], ["plugin", "update"]):
                selector = next(value for value in args[2:] if "@" in value)
                version = os.environ["AGENT_TOOLING_FAKE_VERSION"]
                found = next((item for item in state["installed"] if item["pluginId"] == selector), None)
                if found is None:
                    state["installed"].append({{"pluginId": selector, "version": version, "enabled": True, "scope": "user"}})
                else:
                    found["version"] = version
                save()
            elif args[:3] == ["plugin", "marketplace", "remove"]:
                state["marketplaces"] = []
                save()
            else:
                raise SystemExit("unexpected arguments: " + " ".join(args))
            """
        ),
        encoding="utf-8",
    )
    path.chmod(0o755)


def load_calls(log_path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]


def mutation_calls(calls: list[dict[str, object]]) -> list[dict[str, object]]:
    mutations = {
        ("plugin", "marketplace", "add"),
        ("plugin", "marketplace", "remove"),
        ("plugin", "marketplace", "upgrade"),
        ("plugin", "marketplace", "update"),
        ("plugin", "add"),
        ("plugin", "install"),
        ("plugin", "update"),
        ("plugin", "uninstall"),
    }
    return [
        call
        for call in calls
        if any(tuple(call["args"][:length]) in mutations for length in (2, 3))
    ]


def marketplace_plugin_selectors(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [f'{entry["name"]}@{data["name"]}' for entry in data["plugins"]]


class InstallAllTests(unittest.TestCase):
    def test_artifact_digest_ignores_client_and_vcs_metadata(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-digest-") as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "payload").write_text("stable", encoding="utf-8")
            (root / ".git" / "index").write_text("first", encoding="utf-8")
            (root / ".in_use").write_text("first", encoding="utf-8")
            first = hash_tree(root)
            (root / ".git" / "index").write_text("second", encoding="utf-8")
            (root / ".in_use").write_text("second", encoding="utf-8")
            self.assertEqual(first, hash_tree(root))

    def test_artifact_digest_ignores_in_use_marker_directories(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-digest-") as tmp:
            root = Path(tmp)
            (root / "payload").write_text("stable", encoding="utf-8")
            first = hash_tree(root)
            (root / ".in_use").mkdir()
            (root / ".in_use" / "15433").write_text("", encoding="utf-8")
            self.assertEqual(first, hash_tree(root))

    def test_exact_candidate_adopts_a_stale_receipt_without_mutation(self) -> None:
        plugin_id = "visualization@agent-tooling"
        plugin_root = REPO_ROOT / "plugins" / "visualization"
        manifest = json.loads(
            (plugin_root / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        candidate = Identity(manifest["version"], hash_tree(plugin_root))
        args = parse_args(["--codex-only", "--source", str(REPO_ROOT)])
        args.resolved_source = str(REPO_ROOT.resolve())
        args.source_local = True
        plan = plan_host(
            "codex",
            HostState(
                "codex",
                str(REPO_ROOT),
                True,
                {plugin_id: InstalledArtifact(candidate.version, plugin_root)},
            ),
            {plugin_id: candidate},
            {
                "schema_version": 1,
                "marketplace": "agent-tooling",
                "hosts": {
                    "codex": {
                        "plugins": {
                            plugin_id: {
                                "version": candidate.version,
                                "digest": "0" * 64,
                            }
                        }
                    }
                },
            },
            args,
        )

        self.assertFalse(plan.mutates)

    def test_same_version_changed_content_updates_exactly_once(self) -> None:
        plugin_id = "example@agent-tooling"
        args = parse_args(["--codex-only", "--source", str(REPO_ROOT)])
        args.resolved_source = str(REPO_ROOT.resolve())
        args.source_local = True
        plan = plan_host(
            "codex",
            HostState(
                "codex",
                str(REPO_ROOT),
                True,
                {plugin_id: InstalledArtifact("1.0.0")},
            ),
            {plugin_id: Identity("1.0.0", "b" * 64)},
            {
                "schema_version": 1,
                "marketplace": "agent-tooling",
                "hosts": {
                    "codex": {
                        "plugins": {
                            plugin_id: {"version": "1.0.0", "digest": "a" * 64}
                        }
                    }
                },
            },
            args,
        )

        self.assertEqual((), plan.install)
        self.assertEqual((plugin_id,), plan.update)

    def test_drifted_install_fails_before_mutation_unless_forced(self) -> None:
        plugin_id = "example@agent-tooling"
        with tempfile.TemporaryDirectory(prefix="install-all-drift-") as tmp:
            root = Path(tmp)
            (root / "payload").write_text("refreshed by the host after the receipt", encoding="utf-8")
            state = HostState("codex", str(REPO_ROOT), True, {plugin_id: InstalledArtifact("2.1.0", root)})
            receipt = {
                "schema_version": 1,
                "marketplace": "agent-tooling",
                "hosts": {"codex": {"plugins": {plugin_id: {"version": "2.1.0", "digest": "a" * 64}}}},
            }
            args = parse_args(["--codex-only", "--source", str(REPO_ROOT)])
            args.resolved_source = str(REPO_ROOT.resolve())
            args.source_local = True
            with self.assertRaisesRegex(InstallError, "drifted after its receipt.*--force"):
                plan_host("codex", state, {plugin_id: Identity("2.2.0", "b" * 64)}, receipt, args)
            args.force = True
            forced = plan_host("codex", state, {plugin_id: Identity("2.2.0", "b" * 64)}, receipt, args)
            self.assertEqual((plugin_id,), forced.update)

    def test_split_testing_report_leaves_the_installed_payload_and_receipt_unchanged(self) -> None:
        name = "agentic-design-and-evaluation"
        plugin_id = f"{name}@agent-tooling"
        assets = Path("skills/split-testing/assets/visuals")
        shipped = REPO_ROOT / "plugins" / name
        with tempfile.TemporaryDirectory(prefix="install-all-report-") as tmp:
            root = Path(tmp).resolve()
            home = root / "home"
            home.mkdir()
            source = root / "source"
            clean = source / "plugins" / name
            for relative in (Path(".codex-plugin/plugin.json"), assets / "report.py", assets / "assemble.py"):
                target = clean / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(shipped / relative, target)
            version = json.loads((clean / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
            marketplace = source / ".agents/plugins/marketplace.json"
            marketplace.parent.mkdir(parents=True)
            marketplace.write_text(json.dumps({
                "name": "agent-tooling",
                "plugins": [{"name": name, "source": {"source": "local", "path": f"./plugins/{name}"}}],
            }), encoding="utf-8")
            installed = root / "installed-payload"
            shutil.copytree(clean, installed)
            installed_paths = {path.relative_to(installed) for path in installed.rglob("*")}
            digest = hash_tree(clean)
            receipt = root / "state/agent-tooling/install-all.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps({
                "schema_version": 1,
                "marketplace": "agent-tooling",
                "hosts": {"codex": {
                    "source": str(source),
                    "scope": "user",
                    "projectPath": None,
                    "plugins": {plugin_id: {"version": version, "digest": digest}},
                }},
            }), encoding="utf-8")
            receipt_before = receipt.read_bytes()

            def dry_run() -> tuple[subprocess.CompletedProcess[str], list[dict[str, object]]]:
                with patch.dict(os.environ, {"HOME": str(home), "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1"}):
                    return self._run_install_all_process(
                        REPO_ROOT, root, "--codex-only", "--include", name, "--source", str(source), "--dry-run",
                        fake_marketplaces={"codex": [{"name": "agent-tooling", "path": str(source)}]},
                        fake_installed={"codex": [{
                            "pluginId": plugin_id, "version": version, "enabled": True, "installPath": str(installed),
                        }]},
                        fake_versions={plugin_id: version},
                    )

            before, _ = dry_run()
            self.assertEqual(0, before.returncode, before.stdout + before.stderr)
            comparison = root / "comparison.csv"
            comparison.write_text("alternative,metric,value\na,time,7\nb,time,9\n", encoding="utf-8")
            narrative = root / "narrative.json"
            # CI may set PYTHONDONTWRITEBYTECODE. Exercise a normal launcher that does not.
            report = subprocess.run(
                [sys.executable, str(installed / assets / "report.py"),
                 "--skeleton", str(narrative), "--csv", str(comparison)],
                cwd=root, env={"HOME": str(home), "TMPDIR": tmp, "PATH": os.defpath},
                stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=15,
            )
            self.assertEqual(0, report.returncode, report.stdout + report.stderr)
            data = json.loads(narrative.read_text(encoding="utf-8"))
            self.assertEqual(["a", "b"], [item["id"] for item in data["alternatives"]])

            after, _ = dry_run()
            remaining = {path.relative_to(installed) for path in installed.rglob("*")}
            self.assertEqual(0, after.returncode, f"{after.stderr}New installed paths: {sorted(remaining - installed_paths)}")
            self.assertEqual(installed_paths, remaining)
            self.assertEqual(digest, hash_tree(installed))

            with (installed / assets / "assemble.py").open("ab") as handle:
                handle.write(b"\n# intentional edit to the installed payload\n")
            edited, calls = dry_run()
            self.assertEqual(1, edited.returncode, edited.stdout + edited.stderr)
            self.assertIn("drifted after its receipt", edited.stderr)
            self.assertEqual([], mutation_calls(calls))
            self.assertEqual(receipt_before, receipt.read_bytes())
            self.assertEqual(digest, hash_tree(clean))

    def test_an_update_made_outside_install_all_is_not_mistaken_for_drift(self) -> None:
        # On 2026-10-23 the installer refused a routine update with "drifted after its receipt": its receipt still held
        # 4.0.0 from an old run, while the host, updated outside it, held a published 4.6.3. A different installed version
        # means an install or update replaced the copy; only a changed copy at the receipt's own version is a local edit
        # (test_drifted_install_fails_before_mutation_unless_forced keeps refusing that).
        plugin_id = "visualization@agent-tooling"
        version = json.loads((REPO_ROOT / "plugins/visualization/.codex-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory(prefix="install-all-outside-update-") as tmp:
            root = Path(tmp)
            receipt = root / "state" / "agent-tooling" / "install-all.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(json.dumps({"schema_version": 1, "marketplace": "agent-tooling", "hosts": {"codex": {
                "source": str(REPO_ROOT.resolve()), "scope": "user", "projectPath": None,
                "plugins": {plugin_id: {"version": "0.0.1", "digest": "0" * 64}}}}}), encoding="utf-8")
            installed = {"codex": [{"pluginId": plugin_id, "version": "0.0.2", "enabled": True}]}
            proc, calls = self._run_install_all_process(REPO_ROOT, root, "--source", str(REPO_ROOT), "--codex-only",
                                                        "--include", "visualization", fake_installed=installed)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue([c for c in mutation_calls(calls) if c["args"][:2] in (["plugin", "add"], ["plugin", "install"], ["plugin", "update"]) and plugin_id in c["args"]],
                            "the newer installed copy was not updated to the selected version")
            recorded = json.loads(receipt.read_text(encoding="utf-8"))["hosts"]["codex"]["plugins"][plugin_id]
            self.assertEqual(version, recorded["version"])

    def test_a_receipt_entry_without_a_version_is_refused_as_invalid(self) -> None:
        # Drift is judged against the receipt's version, so an entry with an empty version must not pass as a version that
        # differs from every installed one: it is an invalid receipt, refused before anything changes.
        plugin_id = "example@agent-tooling"
        with tempfile.TemporaryDirectory(prefix="install-all-receipt-") as tmp:
            root = Path(tmp)
            (root / "payload").write_text("edited in place", encoding="utf-8")
            state = HostState("codex", str(REPO_ROOT), True, {plugin_id: InstalledArtifact("1.0.0", root)})
            receipt = {"schema_version": 1, "marketplace": "agent-tooling",
                       "hosts": {"codex": {"plugins": {plugin_id: {"version": "", "digest": "a" * 64}}}}}
            args = parse_args(["--codex-only", "--source", str(REPO_ROOT)])
            args.resolved_source = str(REPO_ROOT.resolve())
            args.source_local = True
            with self.assertRaisesRegex(InstallError, "invalid installer receipt identity"):
                plan_host("codex", state, {plugin_id: Identity("2.0.0", "b" * 64)}, receipt, args)

    def test_downgrade_and_incomparable_versions_fail_before_mutation_unless_forced(self) -> None:
        plugin_id = "example@agent-tooling"
        state = HostState(
            "codex",
            str(REPO_ROOT),
            True,
            {plugin_id: InstalledArtifact("2.0.0")},
        )
        receipt = {
            "schema_version": 1,
            "marketplace": "agent-tooling",
            "hosts": {"codex": {"plugins": {plugin_id: {"version": "2.0.0", "digest": "a" * 64}}}},
        }
        args = parse_args(["--codex-only", "--source", str(REPO_ROOT)])
        args.resolved_source = str(REPO_ROOT.resolve())
        args.source_local = True

        with self.assertRaisesRegex(InstallError, "downgrade requires --force"):
            plan_host("codex", state, {plugin_id: Identity("1.0.0", "b" * 64)}, receipt, args)
        with self.assertRaisesRegex(InstallError, "incomparable plugin version"):
            plan_host("codex", state, {plugin_id: Identity("next", "b" * 64)}, receipt, args)

        args.force = True
        forced = plan_host(
            "codex",
            state,
            {plugin_id: Identity("1.0.0", "b" * 64)},
            receipt,
            args,
        )
        self.assertEqual((plugin_id,), forced.update)

    def test_artifact_digest_rejects_escaping_symlinks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-symlink-") as tmp:
            root = Path(tmp) / "plugin"
            root.mkdir()
            (root / "escape").symlink_to(Path(tmp).parent)
            with self.assertRaisesRegex(InstallError, "symlink escapes"):
                hash_tree(root)

    def _run_install_all_process(
        self,
        repo_root: Path,
        temp_root: Path,
        *args: str,
        fake_marketplaces: dict[str, list[str | dict[str, str]]] | None = None,
        fake_installed: dict[str, list[dict[str, object]]] | None = None,
        fake_versions: dict[str, str] | None = None,
        client_runs_git: bool = False,
        fail_plugin: str | None = None,
        install_enabled: bool = True,
        keep_on: str | None = None,
        project_off: str | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], list[dict[str, object]]]:
        install_all = repo_root / "scripts" / "install-all"
        bin_dir = temp_root / "bin"
        bin_dir.mkdir(exist_ok=True)  # a second run in the same root keeps the fake hosts' state
        log_path = temp_root / "cli.jsonl"
        log_path.touch()
        git_log_path = temp_root / "git.jsonl"
        git_log_path.touch()
        write_fake_cli(bin_dir / "codex", "codex")
        write_fake_cli(bin_dir / "claude", "claude")
        write_rejecting_git(bin_dir / "git")
        public_bin_dir = Path(tempfile.mkdtemp(prefix="public-bin-", dir=temp_root))
        public_git = public_bin_dir / "git"
        # Simulate a remote checkout with only the files used to discover plugin versions.
        checkout_files = []
        versions = {}
        for catalog_path, manifest_name in (
            (".agents/plugins/marketplace.json", ".codex-plugin/plugin.json"),
            (".claude-plugin/marketplace.json", ".claude-plugin/plugin.json"),
        ):
            checkout_files.append(catalog_path)
            catalog = json.loads((repo_root / catalog_path).read_text(encoding="utf-8"))
            for item in catalog["plugins"]:
                relative = f'plugins/{item["name"]}/{manifest_name}'
                checkout_files.append(relative)
                plugin_manifest = json.loads((repo_root / relative).read_text(encoding="utf-8"))
                versions[f'{item["name"]}@{catalog["name"]}'] = plugin_manifest["version"]
        write_fake_git(public_git, checkout_files)
        path_value = os.environ.get("PATH", os.defpath)
        env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{path_value}{os.pathsep}{os.defpath}",
            "AGENT_TOOLING_FAKE_CLI_LOG": str(log_path),
            "AGENT_TOOLING_FAKE_MARKETPLACES": json.dumps(fake_marketplaces or {}),
            "AGENT_TOOLING_FAKE_INSTALLED": json.dumps(fake_installed or {}),
            "AGENT_TOOLING_FAKE_CLIENT_RUNS_GIT": "1" if client_runs_git else "0",
            "AGENT_TOOLING_FAKE_FAIL_PLUGIN": fail_plugin or "",
            "AGENT_TOOLING_FAKE_INSTALL_ENABLED": "1" if install_enabled else "0",
            "AGENT_TOOLING_FAKE_KEEP_ON": keep_on or "",
            "AGENT_TOOLING_FAKE_PROJECT_OFF": project_off or "",
            "AGENT_TOOLING_FAKE_VERSIONS": json.dumps(versions if fake_versions is None else fake_versions),
            "AGENT_TOOLING_FAKE_GIT_SOURCE": str(repo_root),
            "AGENT_TOOLING_FAKE_REMOTE_INSTALL": str(public_bin_dir / "installed"),
            "AGENT_TOOLING_FAKE_GIT_LOG": str(git_log_path),
            "AGENT_TOOLING_GIT_COMMAND": str(public_git),
            "TMPDIR": str(temp_root),
            "XDG_STATE_HOME": str(temp_root / "state"),
            "CLAUDE_CONFIG_DIR": str(temp_root / "claude-profile"),
            "CODEX_HOME": str(temp_root / "codex-profile"),
        }
        proc = subprocess.run(
            [str(install_all), "--no-agy", *args],
            cwd=repo_root,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=120,
        )
        return proc, load_calls(log_path)

    def test_start_disabled_turns_off_only_what_it_installs_first(self) -> None:
        names = ["visualization", "chatgpt-browser"]
        chosen = [f"--include={name}" for name in names]
        with tempfile.TemporaryDirectory(prefix="install-all-test-") as tmp:
            root = Path(tmp)

            def enabled(host: str) -> dict[str, bool]:
                state = json.loads((root / f"bin/.{host}.state.json").read_text(encoding="utf-8"))
                return {item["pluginId"].split("@")[0]: item["enabled"] for item in state["installed"]}

            preview, calls = self._run_install_all_process(REPO_ROOT, root, "--source", str(REPO_ROOT), chosen[0], "--start-disabled", "--dry-run")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn("claude: visualization@agent-tooling starts disabled", preview.stderr)
            self.assertFalse([call for call in calls if "disable" in call["args"] or "app-server" in call["args"]])
            for arguments in (["--codex-only", chosen[0]], ["--codex-only", *chosen, "--start-disabled"], ["--claude-only", *chosen, "--start-disabled"],
                              ["--codex-only", *chosen, "--start-disabled"]):
                result, _ = self._run_install_all_process(REPO_ROOT, root, "--source", str(REPO_ROOT), *arguments)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(enabled("codex"), {"visualization": True, "chatgpt-browser": False})
            self.assertEqual(enabled("claude"), {"visualization": False, "chatgpt-browser": False})

    def test_start_disabled_survives_a_failed_run_and_its_retry(self) -> None:
        for host in ("codex", "claude"):
            with self.subTest(host=host), tempfile.TemporaryDirectory(prefix="install-all-test-") as tmp:
                arguments = ["--source", str(REPO_ROOT), f"--{host}-only", "--include=chatgpt-browser", "--include=visualization", "--start-disabled"]
                registry = Path(tmp) / "claude-profile/plugins/installed_plugins.json"  # Claude's own record, which the retry protects
                registry.parent.mkdir(parents=True)
                registry.write_text('{"version": 2, "plugins": {}}', encoding="utf-8")
                for fail_plugin, code in (("visualization@agent-tooling", 1), (None, 0)):
                    result, _ = self._run_install_all_process(REPO_ROOT, Path(tmp), *arguments, fail_plugin=fail_plugin)
                    self.assertEqual(result.returncode, code, result.stderr)
                state = json.loads((Path(tmp) / f"bin/.{host}.state.json").read_text(encoding="utf-8"))
                self.assertEqual({item["pluginId"].split("@")[0]: item["enabled"] for item in state["installed"]},
                                 {"chatgpt-browser": False, "visualization": False})

    def test_start_disabled_is_not_misled_by_a_project_that_turns_the_plugin_off(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-test-") as tmp:
            result, _ = self._run_install_all_process(
                REPO_ROOT, Path(tmp), "--source", str(REPO_ROOT), "--claude-only", "--include=visualization", "--start-disabled",
                project_off="visualization@agent-tooling")
            self.assertEqual(result.returncode, 0, result.stderr)
            settings = json.loads((Path(tmp) / "claude-profile/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["enabledPlugins"], {"visualization@agent-tooling": False})

    def test_start_disabled_names_a_plugin_the_host_left_on(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-test-") as tmp:
            result, _ = self._run_install_all_process(
                REPO_ROOT, Path(tmp), "--source", str(REPO_ROOT), "--claude-only", "--include=visualization", "--start-disabled",
                keep_on="visualization@agent-tooling")
        self.assertEqual(result.returncode, 1)
        self.assertIn("claude: the host left them on; turn off yourself: visualization@agent-tooling", result.stderr)

    def run_install_all_process(
        self,
        *args: str,
        fake_marketplaces: dict[str, list[str | dict[str, str]]] | None = None,
        fake_installed: dict[str, list[dict[str, object]]] | None = None,
        client_runs_git: bool = False,
        fail_plugin: str | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], list[dict[str, object]]]:
        with tempfile.TemporaryDirectory(prefix="install-all-test-") as tmp:
            tmp_path = Path(tmp)
            return self._run_install_all_process(
                REPO_ROOT,
                tmp_path,
                *args,
                fake_marketplaces=fake_marketplaces,
                fake_installed=fake_installed,
                client_runs_git=client_runs_git,
                fail_plugin=fail_plugin,
            )

    def make_marketplace(self, tmp_path: Path, codex_plugins: list[str], claude_plugins: list[str]) -> Path:
        repo_root = tmp_path / "repo"
        (repo_root / "scripts").mkdir(parents=True)
        (repo_root / ".agents" / "plugins").mkdir(parents=True)
        (repo_root / ".claude-plugin").mkdir(parents=True)
        shutil.copy2(INSTALL_ALL, repo_root / "scripts" / "install-all")
        for module in ("install_all.py", "agent_install.py", "plugin_port.py"):
            shutil.copy2(REPO_ROOT / "scripts" / module, repo_root / "scripts" / module)
        for name in sorted(set(codex_plugins) | set(claude_plugins)):
            for manifest_dir in (".codex-plugin", ".claude-plugin"):
                manifest = repo_root / "plugins" / name / manifest_dir / "plugin.json"
                manifest.parent.mkdir(parents=True, exist_ok=True)
                manifest.write_text(json.dumps({"name": name, "version": "1.0.0"}), encoding="utf-8")
        (repo_root / ".agents" / "plugins" / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "agent-tooling",
                    "plugins": [{"name": name, "source": {"source": "local", "path": f"./plugins/{name}"}} for name in codex_plugins],
                }
            ),
            encoding="utf-8",
        )
        (repo_root / ".claude-plugin" / "marketplace.json").write_text(
            json.dumps(
                {
                    "name": "agent-tooling",
                    "plugins": [{"name": name, "source": f"./plugins/{name}"} for name in claude_plugins],
                }
            ),
            encoding="utf-8",
        )
        return repo_root

    def run_install_all_with_catalogs(
        self,
        codex_plugins: list[str],
        claude_plugins: list[str],
        *args: str,
    ) -> tuple[subprocess.CompletedProcess[str], list[dict[str, object]]]:
        with tempfile.TemporaryDirectory(prefix="install-all-catalog-test-") as tmp:
            tmp_path = Path(tmp)
            repo_root = self.make_marketplace(tmp_path, codex_plugins, claude_plugins)
            return self._run_install_all_process(repo_root, tmp_path, *args)

    def run_install_all(self, *args: str) -> list[dict[str, object]]:
        proc, calls = self.run_install_all_process(*args)
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        return calls

    def test_codex_agents_are_projected_after_verified_plugin_install(self):
        with tempfile.TemporaryDirectory(prefix="install-all-agents-") as tmp:
            root = Path(tmp)
            repo = self.make_marketplace(root, ["visualization"], [])
            agents = repo / 'plugins/visualization/agents'
            agents.mkdir()
            (agents / 'reviewer.md').write_text('---\nname: reviewer\ndescription: Review one file.\n---\n\nNever edit files.\n')
            proc, calls = self._run_install_all_process(repo, root, '--source', str(repo), '--codex-only', '--include', 'visualization')
            self.assertEqual(proc.returncode, 0, proc.stderr)
            projected = list((root / 'codex-profile/agents').glob('*.toml'))
            self.assertEqual(len(projected), 1)
            import tomllib
            payload = tomllib.loads(projected[0].read_text())
            self.assertEqual(payload['name'], 'visualization:reviewer')
            self.assertEqual(payload['developer_instructions'], '\nNever edit files.\n')

    def test_a_disabled_codex_plugin_holds_no_projected_agents_and_user_agents_stay(self):
        # Codex reports each installed plugin with "enabled"; one the user disabled must hold no active agents, whether
        # it was disabled before its first projection or after its agents were installed, and an agent the user wrote
        # in the same directory is never touched. The plugin itself stays disabled.
        import tomllib
        user_agent = 'name = "mine"\ndescription = "Mine."\ndeveloper_instructions = "Do my thing."\n'
        plugin_id = 'visualization@agent-tooling'
        labels = ('disabled before its first projection', 'disabled after its agents were installed', 'disabled and out of date',
                  'left disabled by the host as it installs')
        for label in labels:
            with self.subTest(label), tempfile.TemporaryDirectory(prefix="install-all-disabled-") as tmp:
                root = Path(tmp)
                repo = self.make_marketplace(root, ["visualization"], [])
                agents = repo / 'plugins/visualization/agents'
                agents.mkdir()
                (agents / 'reviewer.md').write_text('---\nname: reviewer\ndescription: Review one file.\n---\n\nNever edit files.\n')
                profile = root / 'codex-profile/agents'
                profile.mkdir(parents=True)
                (profile / 'mine.toml').write_text(user_agent)
                version = json.loads((repo / 'plugins/visualization/.codex-plugin/plugin.json').read_text())['version']
                run = ('--source', str(repo), '--codex-only', '--include', 'visualization')
                state = root / 'bin' / '.codex.state.json'
                if label.startswith('disabled before'):
                    installed = {'codex': [{'pluginId': plugin_id, 'version': version, 'enabled': False}]}
                    proc, _ = self._run_install_all_process(repo, root, *run, fake_installed=installed)
                elif label.startswith('disabled and out of date'):
                    # Updating would enable it (Codex enables what it installs), so it is left as installed.
                    installed = {'codex': [{'pluginId': plugin_id, 'version': '0.0.1', 'enabled': False}]}
                    proc, calls = self._run_install_all_process(repo, root, *run, fake_installed=installed)
                    self.assertEqual([], [c['args'] for c in mutation_calls(calls) if any(plugin_id in str(a) for a in c['args'])])
                    self.assertEqual(['0.0.1'], [i['version'] for i in json.loads(state.read_text())['installed'] if i['pluginId'] == plugin_id])
                    self.assertIn('disabled', proc.stderr)
                elif label.startswith('left disabled'):
                    proc, _ = self._run_install_all_process(repo, root, *run, install_enabled=False)
                else:
                    proc, _ = self._run_install_all_process(repo, root, *run)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(1, len(list(profile.glob('plugin-port-*.toml'))))  # projected while enabled
                    receipt = root / 'state/agent-tooling/install-all.json'
                    recorded = json.loads(receipt.read_text())['hosts']['codex']['plugins'][plugin_id]
                    held = json.loads(state.read_text())
                    for item in held['installed']:
                        if item['pluginId'] == plugin_id:
                            item['enabled'] = False  # the user disables it in Codex
                    state.write_text(json.dumps(held))
                    proc, _ = self._run_install_all_process(repo, root, *run)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual([], sorted(p.name for p in profile.glob('plugin-port-*.toml')))
                self.assertEqual(user_agent, (profile / 'mine.toml').read_text())
                self.assertEqual('mine', tomllib.loads((profile / 'mine.toml').read_text())['name'])
                self.assertEqual([False], [i['enabled'] for i in json.loads(state.read_text())['installed'] if i['pluginId'] == plugin_id])
                if not label.startswith('disabled after'):
                    continue
                # Its receipt entry, the baseline that tells a later run its installed files were changed, is kept.
                self.assertEqual(recorded, json.loads(receipt.read_text())['hosts']['codex']['plugins'][plugin_id])
                held = json.loads(state.read_text())
                for item in held['installed']:
                    if item['pluginId'] == plugin_id:
                        item['enabled'] = True  # enabled again: its agent returns
                state.write_text(json.dumps(held))
                proc, _ = self._run_install_all_process(repo, root, *run)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                projected = list(profile.glob('plugin-port-*.toml'))
                self.assertEqual(['visualization:reviewer'], [tomllib.loads(p.read_text())['name'] for p in projected])
                self.assertEqual(user_agent, (profile / 'mine.toml').read_text())

    def test_agent_restriction_blocks_native_plugin_mutation(self):
        with tempfile.TemporaryDirectory(prefix="install-all-agent-restriction-") as tmp:
            root = Path(tmp)
            repo = self.make_marketplace(root, ["visualization"], [])
            agents = repo / 'plugins/visualization/agents'
            agents.mkdir()
            (agents / 'reviewer.md').write_text('---\nname: reviewer\ndescription: Review one file.\ntools: Read\n---\nNever edit files.\n')
            proc, calls = self._run_install_all_process(repo, root, '--source', str(repo), '--codex-only', '--include', 'visualization')
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn('tools', proc.stderr)
            self.assertEqual(mutation_calls(calls), [])

    def test_retired_packages_are_preserved_but_not_installable(self):
        retired = {"diagram", "docker-architect", "goalspec"}
        for catalog in (CODEX_MARKETPLACE, CLAUDE_MARKETPLACE):
            names = {entry["name"] for entry in json.loads(catalog.read_text())["plugins"]}
            self.assertTrue(retired.isdisjoint(names))
            self.assertIn("visualization", names)
        for source in ("skills/diagram", "plugins/docker-architect", "plugins/goalspec"):
            self.assertFalse((REPO_ROOT / source).exists())
            self.assertTrue((REPO_ROOT / "archived" / source).is_dir())
        self.assertTrue((REPO_ROOT / "plugins/visualization/skills/mermaid/SKILL.md").is_file())
        for name in sorted(retired):
            proc, calls = self.run_install_all_process("--source", str(REPO_ROOT), "--include", name)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("matched no", proc.stderr)
            self.assertEqual(mutation_calls(calls), [])

    def test_installs_all_plugins_to_codex_and_claude_with_sparse_marketplaces(self) -> None:
        calls = self.run_install_all("--source", "DevGuyRash/agent-tooling", "--ref", "main", "--claude-scope", "local")

        mutations = mutation_calls(calls)
        codex_calls = [call["args"] for call in mutations if call["command"] == "codex"]
        claude_calls = [call["args"] for call in mutations if call["command"] == "claude"]

        self.assertEqual(
            ["plugin", "marketplace", "add", "--ref", "main", "--sparse", ".agents/plugins", "--sparse", "plugins", "DevGuyRash/agent-tooling"],
            codex_calls[0],
        )
        self.assertEqual(
            ["plugin", "marketplace", "add", "--scope", "local", "DevGuyRash/agent-tooling", "--sparse", ".claude-plugin", "plugins"],
            claude_calls[0],
        )

        codex_installs = codex_calls[1:]
        claude_installs = [args for args in claude_calls[1:] if args[:2] == ["plugin", "install"]]
        codex_plugins = [args[-1] for args in codex_installs]
        claude_plugins = [args[-1] for args in claude_installs]
        self.assertEqual(marketplace_plugin_selectors(CODEX_MARKETPLACE), codex_plugins)
        self.assertEqual(marketplace_plugin_selectors(CLAUDE_MARKETPLACE), claude_plugins)
        self.assertFalse(any(args[:2] == ["plugin", "update"] for args in claude_calls))

    def test_remote_clone_skips_unrelated_files_and_cleans_up(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-clone-") as tmp:
            root = Path(tmp)
            repo = self.make_marketplace(root, ["example"], [])
            # A recursive copy follows these dangling links and fails without needing a large fixture.
            for relative in (".local/output", ".git/index", "plugins/example/untracked"):
                link = repo / relative
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to("missing")
            proc, calls = self._run_install_all_process(repo, root, "--codex-only")
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            self.assertIn({"command": "codex", "args": ["plugin", "add", "example@agent-tooling"]}, calls)
            commands = [json.loads(line) for line in (root / "git.jsonl").read_text().splitlines()]
            [checkout] = [Path(args[-1]) for args in commands if args[0] == "clone"]
            self.assertTrue(checkout.is_relative_to(root))
            self.assertFalse(checkout.parent.exists())

    def test_new_remote_plugin_refreshes_existing_marketplaces_before_install(self) -> None:
        proc, calls = self.run_install_all_process(
            "--include", "agentic-design-and-evaluation",
            fake_marketplaces={
                host: [{"name": "agent-tooling", "source": "DevGuyRash/agent-tooling"}]
                for host in ("codex", "claude")
            },
            fake_installed={"codex": [], "claude": []},
            client_runs_git=True,
        )
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual(
            [
                {"command": "codex", "args": ["plugin", "marketplace", "upgrade", "agent-tooling"]},
                {"command": "codex", "args": ["plugin", "add", "agentic-design-and-evaluation@agent-tooling"]},
                {"command": "claude", "args": ["plugin", "marketplace", "update", "agent-tooling"]},
                {"command": "claude", "args": ["plugin", "install", "--scope", "user", "agentic-design-and-evaluation@agent-tooling"]},
            ],
            mutation_calls(calls),
        )

    def test_client_marketplace_refresh_uses_the_exact_public_git(self) -> None:
        visualization = json.loads(
            (REPO_ROOT / "plugins" / "visualization" / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        proc, calls = self.run_install_all_process(
            "--codex-only",
            "--include",
            "visualization",
            "--force",
            fake_marketplaces={
                "codex": [
                    {
                        "name": "agent-tooling",
                        "source": "DevGuyRash/agent-tooling",
                    }
                ]
            },
            fake_installed={
                "codex": [
                    {
                        "pluginId": "visualization@agent-tooling",
                        "version": visualization["version"],
                        "enabled": True,
                    }
                ]
            },
            client_runs_git=True,
        )

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn(
            {"command": "codex", "args": ["plugin", "marketplace", "upgrade", "agent-tooling"]},
            mutation_calls(calls),
        )

    def test_second_local_install_invokes_no_mutating_client_commands(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-idempotency-") as tmp:
            tmp_path = Path(tmp)
            bin_dir = tmp_path / "bin"
            bin_dir.mkdir()
            log_path = tmp_path / "cli.jsonl"
            log_path.touch()
            state_paths = {
                host: tmp_path / f"{host}.json" for host in ("codex", "claude")
            }
            for host, state_path in state_paths.items():
                state_path.write_text(json.dumps({"marketplaces": [], "installed": []}), encoding="utf-8")
                write_stateful_fake_cli(bin_dir / host, host, state_path)
            visualization = json.loads(
                (REPO_ROOT / "plugins" / "visualization" / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
            )
            env = {
                **os.environ,
                "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', os.defpath)}{os.pathsep}{os.defpath}",
                "XDG_STATE_HOME": str(tmp_path / "state"),
                "CLAUDE_CONFIG_DIR": str(tmp_path / "claude-profile"),
                "CODEX_HOME": str(tmp_path / "codex-profile"),
                "AGENT_TOOLING_FAKE_CLI_LOG": str(log_path),
                "AGENT_TOOLING_FAKE_VERSION": visualization["version"],
            }
            command = [str(INSTALL_ALL), "--no-agy", "--source", str(REPO_ROOT), "--include", "visualization"]

            first = subprocess.run(command, cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False)
            self.assertEqual(0, first.returncode, first.stdout + first.stderr)
            log_path.write_text("", encoding="utf-8")
            second = subprocess.run(command, cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False)
            self.assertEqual(0, second.returncode, second.stdout + second.stderr)

            mutating = {
                ("plugin", "marketplace", "add"),
                ("plugin", "marketplace", "upgrade"),
                ("plugin", "marketplace", "update"),
                ("plugin", "marketplace", "remove"),
                ("plugin", "add"),
                ("plugin", "install"),
                ("plugin", "update"),
            }
            second_calls = load_calls(log_path)
            self.assertFalse(
                any(tuple(call["args"][:length]) in mutating for call in second_calls for length in (2, 3))
            )

            log_path.write_text("", encoding="utf-8")
            forced = subprocess.run([*command, "--force"], cwd=REPO_ROOT, env=env, capture_output=True, text=True, check=False)
            self.assertEqual(0, forced.returncode, forced.stdout + forced.stderr)
            forced_mutations = mutation_calls(load_calls(log_path))
            self.assertEqual(
                [
                    {"command": "codex", "args": ["plugin", "add", "visualization@agent-tooling"]},
                    {"command": "claude", "args": ["plugin", "uninstall", "--scope", "user", "--keep-data", "visualization@agent-tooling"]},
                    {"command": "claude", "args": ["plugin", "install", "--scope", "user", "visualization@agent-tooling"]},
                ],
                forced_mutations,
            )

    def test_source_mismatch_fails_before_any_client_mutation(self) -> None:
        proc, calls = self.run_install_all_process(
            "--source",
            str(REPO_ROOT),
            "--include",
            "visualization",
            fake_marketplaces={"codex": ["agent-tooling"], "claude": ["agent-tooling"]},
        )

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("source mismatch", proc.stderr)
        self.assertEqual([], mutation_calls(calls))

    def test_failed_update_preserves_previous_receipt(self) -> None:
        with tempfile.TemporaryDirectory(prefix="install-all-failed-receipt-") as tmp:
            temp_root = Path(tmp)
            previous_cache = temp_root / "previous-cache"
            previous_cache.mkdir()
            (previous_cache / "payload.txt").write_text("previous version", encoding="utf-8")
            receipt = temp_root / "state" / "agent-tooling" / "install-all.json"
            receipt.parent.mkdir(parents=True)
            prior = {
                "schema_version": 1,
                "marketplace": "agent-tooling",
                "hosts": {
                    "codex": {
                        "source": str(REPO_ROOT),
                        "scope": "user",
                        "plugins": {
                            "visualization@agent-tooling": {
                                "version": "0.0.1",
                                "digest": hash_tree(previous_cache),
                            }
                        },
                    }
                },
            }
            receipt.write_text(json.dumps(prior, sort_keys=True) + "\n", encoding="utf-8")
            before = receipt.read_bytes()

            proc, calls = self._run_install_all_process(
                REPO_ROOT,
                temp_root,
                "--codex-only",
                "--source",
                str(REPO_ROOT),
                "--include",
                "visualization",
                fake_marketplaces={
                    "codex": [
                        {
                            "name": "agent-tooling",
                            "source": str(REPO_ROOT),
                        }
                    ]
                },
                fake_installed={
                    "codex": [
                        {
                            "pluginId": "visualization@agent-tooling",
                            "version": "0.0.1",
                            "enabled": True,
                            "installPath": str(previous_cache),
                        }
                    ]
                },
                fail_plugin="visualization@agent-tooling",
            )

            self.assertNotEqual(0, proc.returncode)
            self.assertEqual(before, receipt.read_bytes())
            self.assertEqual(
                [
                    {
                        "command": "codex",
                        "args": ["plugin", "add", "visualization@agent-tooling"],
                    }
                ],
                mutation_calls(calls),
            )

    def test_claude_github_marketplace_uses_repo_as_the_source_identity(self) -> None:
        proc, calls = self.run_install_all_process(
            "--claude-only",
            "--include",
            "visualization",
            fake_marketplaces={
                "claude": [
                    {
                        "name": "agent-tooling",
                        "source": "github",
                        "repo": "DevGuyRash/agent-tooling",
                    }
                ]
            },
        )

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertFalse(
            any(
                call["args"][:3] == ["plugin", "marketplace", "add"]
                for call in mutation_calls(calls)
            )
        )
        self.assertEqual(
            [
                {
                    "command": "claude",
                    "args": ["plugin", "marketplace", "update", "agent-tooling"],
                },
                {
                    "command": "claude",
                    "args": [
                        "plugin",
                        "install",
                        "--scope",
                        "user",
                        "visualization@agent-tooling",
                    ],
                }
            ],
            mutation_calls(calls),
        )

    def test_local_source_omits_sparse_and_ref_flags(self) -> None:
        calls = self.run_install_all("--source", str(REPO_ROOT), "--codex-only")

        mutations = mutation_calls(calls)
        self.assertEqual(
            {"command": "codex", "args": ["plugin", "marketplace", "add", str(REPO_ROOT)]},
            mutations[0],
        )
        self.assertFalse(any(call["command"] == "claude" for call in calls))
        self.assertEqual(1 + len(marketplace_plugin_selectors(CODEX_MARKETPLACE)), len(mutations))

    def test_codex_dry_run_keeps_requested_remote_ref_without_sparse_checkout(self) -> None:
        source = "https://example.invalid/fixture-marketplace.git"
        sparse = ["--sparse", ".agents/plugins", "--sparse", "plugins"]
        cases = [
            (None, (), ["--ref", "main", *sparse]),
            (None, ("--no-sparse",), []),
            (None, ("--ref", "fixture-branch"), ["--ref", "fixture-branch", *sparse]),
            (None, ("--no-sparse", "--ref", "fixture-branch"), ["--ref", "fixture-branch"]),
            (None, ("--no-sparse", "--ref", "main"), ["--ref", "main"]),
            ("fixture-env", ("--no-sparse",), ["--ref", "fixture-env"]),
            ("fixture-env", ("--no-sparse", "--ref", "fixture-cli"), ["--ref", "fixture-cli"]),
        ]
        for env_ref, flags, expected_options in cases:
            with self.subTest(env_ref=env_ref, flags=flags), patch.dict(os.environ):
                if env_ref is None:
                    os.environ.pop("AGENT_TOOLING_MARKETPLACE_REF", None)
                else:
                    os.environ["AGENT_TOOLING_MARKETPLACE_REF"] = env_ref
                proc, calls = self.run_install_all_with_catalogs(
                    ["fixture-skill"], [], "--source", source, "--codex-only", "--dry-run", *flags,
                )
                self.assertEqual(0, proc.returncode, proc.stderr)
                plan = [shlex.split(line.removeprefix("+ "))[1:] for line in proc.stdout.splitlines()]
                self.assertEqual(
                    [
                        ["plugin", "marketplace", "add", *expected_options, source],
                        ["plugin", "add", "fixture-skill@agent-tooling"],
                    ],
                    plan,
                )
                self.assertEqual(
                    [
                        {"command": "codex", "args": ["plugin", "marketplace", "list", "--json"]},
                        {"command": "codex", "args": ["plugin", "list", "--json"]},
                    ],
                    calls,
                )

    def test_replace_marketplace_removes_existing_source_before_local_add(self) -> None:
        proc, calls = self.run_install_all_process(
            "--source",
            str(REPO_ROOT),
            "--include",
            "visualization",
            "--replace-marketplace",
            fake_marketplaces={"codex": ["agent-tooling"], "claude": ["agent-tooling"]},
        )
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)

        self.assertEqual(
            [
                {"command": "codex", "args": ["plugin", "marketplace", "remove", "agent-tooling"]},
                {"command": "codex", "args": ["plugin", "marketplace", "add", str(REPO_ROOT)]},
                {"command": "codex", "args": ["plugin", "add", "visualization@agent-tooling"]},
                {"command": "claude", "args": ["plugin", "marketplace", "remove", "--scope", "user", "agent-tooling"]},
                {"command": "claude", "args": ["plugin", "marketplace", "add", "--scope", "user", str(REPO_ROOT)]},
                {"command": "claude", "args": ["plugin", "install", "--scope", "user", "visualization@agent-tooling"]},
            ],
            mutation_calls(calls),
        )

    def test_replace_marketplace_skips_removal_when_already_absent(self) -> None:
        proc, calls = self.run_install_all_process(
            "--source",
            str(REPO_ROOT),
            "--include",
            "visualization",
            "--replace-marketplace",
        )

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertFalse(
            any(call["args"][:3] == ["plugin", "marketplace", "remove"] for call in calls)
        )
        self.assertEqual([], [call for call in mutation_calls(calls) if call["args"][:3] == ["plugin", "marketplace", "remove"]])

    def test_rejects_invalid_claude_scope_before_cli_mutation(self) -> None:
        proc, calls = self.run_install_all_process("--claude-scope", "workspace")

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("--claude-scope must be user, project, or local", proc.stderr)
        self.assertEqual([], calls)

    def test_claude_only_skips_codex(self) -> None:
        calls = self.run_install_all("--claude-only", "--include", "visualization")

        self.assertFalse(any(call["command"] == "codex" for call in calls))
        self.assertEqual(
            [
                {
                    "command": "claude",
                    "args": ["plugin", "marketplace", "add", "--scope", "user", "DevGuyRash/agent-tooling", "--sparse", ".claude-plugin", "plugins"],
                },
                {
                    "command": "claude",
                    "args": ["plugin", "install", "--scope", "user", "visualization@agent-tooling"],
                },
            ],
            mutation_calls(calls),
        )

    def test_dry_run_only_reads_enabled_host_catalogs(self) -> None:
        catalogs = {
            "codex": ".agents/plugins/marketplace.json",
            "claude": ".claude-plugin/marketplace.json",
        }
        for host, disabled in (("codex", "claude"), ("claude", "codex")):
            for malformed in (False, True):
                with tempfile.TemporaryDirectory(prefix="install-all-host-selection-") as tmp:
                    root = Path(tmp)
                    market = root / "local marketplace"
                    package = "./plugins/fixture-skill"
                    source = {"source": "local", "path": package} if host == "codex" else package
                    manifest = market / package / f".{host}-plugin/plugin.json"
                    manifest.parent.mkdir(parents=True)
                    manifest.write_text(json.dumps({"name": "fixture-skill", "version": "1.0.0"}), encoding="utf-8")
                    enabled_catalog = market / catalogs[host]
                    enabled_catalog.parent.mkdir(parents=True)
                    enabled_catalog.write_text(
                        json.dumps({"name": "agent-tooling", "plugins": [{"name": "fixture-skill", "source": source}]}),
                        encoding="utf-8",
                    )
                    disabled_catalog = market / catalogs[disabled]
                    if malformed:
                        disabled_catalog.parent.mkdir(parents=True)
                        disabled_catalog.write_text("{ invalid fixture\n", encoding="utf-8")

                    flags = ("--source", str(market), "--dry-run", "--include", "fixture-skill")
                    for selector in (f"--{host}-only", f"--no-{disabled}"):
                        with self.subTest(selector=selector, malformed=malformed):
                            preview_root = root / selector
                            preview_root.mkdir()
                            proc, calls = self._run_install_all_process(
                                REPO_ROOT, preview_root, *flags, selector, fake_versions={},
                            )
                            self.assertEqual(0, proc.returncode, proc.stderr)
                            self.assertIn("fixture-skill@agent-tooling", proc.stdout)
                            self.assertEqual(
                                [
                                    {"command": host, "args": ["plugin", "marketplace", "list", "--json"]},
                                    {"command": host, "args": ["plugin", "list", "--json"]},
                                ],
                                calls,
                            )
                            self.assertFalse((preview_root / "state").exists())

                    with self.subTest(hosts="both", malformed=malformed, failing_host=disabled):
                        preview_root = root / "both"
                        preview_root.mkdir()
                        proc, calls = self._run_install_all_process(
                            REPO_ROOT, preview_root, *flags, fake_versions={},
                        )
                        self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)
                        self.assertIn(f"cannot read marketplace catalog {disabled_catalog}", proc.stderr)
                        self.assertEqual("", proc.stdout)
                        self.assertEqual([], calls)

    def test_exclude_accepts_csv_globs_and_removes_matching_plugins(self) -> None:
        calls = self.run_install_all("--exclude", "software-development")

        codex_installs = [call["args"][-1] for call in calls if call["command"] == "codex" and call["args"][:2] == ["plugin", "add"]]
        claude_installs = [call["args"][-1] for call in calls if call["command"] == "claude" and call["args"][:2] == ["plugin", "install"]]

        expected_codex = [
            selector
            for selector in marketplace_plugin_selectors(CODEX_MARKETPLACE)
            if selector != "software-development@agent-tooling"
        ]
        expected_claude = [
            selector
            for selector in marketplace_plugin_selectors(CLAUDE_MARKETPLACE)
            if selector != "software-development@agent-tooling"
        ]
        self.assertEqual(expected_codex, codex_installs)
        self.assertEqual(expected_claude, claude_installs)
        self.assertNotIn("software-development@agent-tooling", codex_installs)
        self.assertNotIn("software-development@agent-tooling", claude_installs)

    def test_include_and_exclude_are_repeatable_and_globbed(self) -> None:
        calls = self.run_install_all(
            "--include",
            "software-development",
            "--include",
            "visualization",
            "--exclude",
            "software-development",
        )

        codex_installs = [call["args"][-1] for call in calls if call["command"] == "codex" and call["args"][:2] == ["plugin", "add"]]
        self.assertEqual(["visualization@agent-tooling"], codex_installs)

    def test_unmatched_filter_fails_fast(self) -> None:
        proc, calls = self.run_install_all_process("--include", "missing-plugin")

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("--include pattern(s) matched no Codex or Claude Code plugins: missing-plugin", proc.stderr)
        self.assertEqual([], calls)

    def test_synthetic_claude_only_plugin_skips_codex(self) -> None:
        proc, calls = self.run_install_all_with_catalogs(
            ["shared"],
            ["shared", "claude-only"],
            "--include",
            "claude-only",
        )

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertFalse(any(call["command"] == "codex" for call in calls))
        self.assertEqual(
            [
                [
                    "plugin",
                    "marketplace",
                    "add",
                    "--scope",
                    "user",
                    "DevGuyRash/agent-tooling",
                    "--sparse",
                    ".claude-plugin",
                    "plugins",
                ],
                ["plugin", "install", "--scope", "user", "claude-only@agent-tooling"],
            ],
            [call["args"] for call in mutation_calls(calls)],
        )


class ClaudeRegistryPreservationTests(unittest.TestCase):
    def fixture(self, root):
        args = parse_args(["--claude-only"])
        args.resolved_source = "DevGuyRash/agent-tooling"
        args.source_local = False
        plan = plan_host("claude", HostState("claude", args.resolved_source, True, {}),
                         {"new@agent-tooling": Identity("1.0.0", "a" * 64)}, {}, args)
        old = {"scope": "user", "installPath": "/fixture/old", "version": "2.0.0",
               "gitCommitSha": "b" * 40, "installedAt": "original", "lastUpdated": "original"}
        other_scope = {**old, "scope": "project", "projectPath": "/fixture/project"}
        before = {"version": 2, "plugins": {"other@market": [old], "new@agent-tooling": [other_scope]}}
        path = root / "plugins/installed_plugins.json"
        path.parent.mkdir()
        path.write_text(json.dumps(before))
        path.chmod(0o640)
        return args, plan, path, before, {"CLAUDE_CONFIG_DIR": str(root)}

    def test_cli_overwrite_preserves_raw_unrelated_and_other_scope_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            new = {"scope": "user", "installPath": "/fixture/new", "version": "1.0.0"}
            with preserve_claude_registry(plan, args, env):
                path.write_text(json.dumps({"version": 2, "plugins": {"new@agent-tooling": [new]}}))
            after = json.loads(path.read_text())
            self.assertEqual(after['plugins']['other@market'], before['plugins']['other@market'])
            self.assertIn(before['plugins']['new@agent-tooling'][0], after['plugins']['new@agent-tooling'])
            self.assertIn(new, after['plugins']['new@agent-tooling'])
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)
            self.assertEqual([p.name for p in path.parent.iterdir()], ['installed_plugins.json'])

    def test_failed_cli_still_preserves_missing_unrelated_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            with self.assertRaisesRegex(InstallError, 'native failure'):
                with preserve_claude_registry(plan, args, env):
                    path.write_text(json.dumps({"version": 2, "plugins": {}}))
                    raise InstallError('native failure')
            self.assertEqual(json.loads(path.read_text()), before)

    def test_conflicting_change_is_detected_without_overwriting_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            changed = json.loads(json.dumps(before))
            changed['plugins']['other@market'][0]['version'] = '3.0.0'
            with self.assertRaisesRegex(InstallError, 'conflicts'):
                with preserve_claude_registry(plan, args, env):
                    path.write_text(json.dumps(changed))
            self.assertEqual(json.loads(path.read_text()), changed)

    def test_unreadable_after_state_restores_known_registry_and_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            with self.assertRaisesRegex(InstallError, 'restored the pre-operation registry'):
                with preserve_claude_registry(plan, args, env):
                    path.write_text('broken JSON')
            self.assertEqual(json.loads(path.read_text()), before)

    def test_unsupported_before_format_prevents_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            original = json.dumps({"version": 3, "plugins": {}})
            path.write_text(original)
            entered = False
            with self.assertRaisesRegex(InstallError, 'version-2 format'):
                with preserve_claude_registry(plan, args, env):
                    entered = True
            self.assertFalse(entered)
            self.assertEqual(path.read_text(), original)

    def test_fresh_profile_with_builtins_still_protects_other_registrations(self):
        builtin = {"id": "helper@builtin", "scope": "user", "enabled": True, "defaultEnabled": True}
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, _, env = self.fixture(Path(tmp))
            path.unlink()

            def transaction(marketplaces, entries):
                with patch("scripts.install_all.run_json", side_effect=[marketplaces, entries]):
                    state = discover("claude", "claude", env)
                return preserve_claude_registry(plan_host("claude", state, plan.selected, {}, args), args, env)

            with transaction([], [builtin]):
                self.assertFalse(path.exists())
            for markets, entries in [
                ([], [builtin, {"id": "other@local"}]),
                ([], [{**builtin, "installPath": "/fixture/extra"}]),
                ([], [builtin, {}]),
                ([{"name": "builtin"}], [builtin]),
            ]:
                with self.subTest(entries=entries), self.assertRaisesRegex(InstallError, "registry could not be located"):
                    with transaction(markets, entries):
                        self.fail("entered a transaction with missing registration evidence")

    def test_missing_registry_with_observed_installations_blocks_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            path.unlink()
            plan = plan_host("claude", HostState("claude", args.resolved_source, True,
                             {"other@market": InstalledArtifact("2.0.0", scope="user")}),
                             plan.selected, {}, args)
            entered = False
            with self.assertRaisesRegex(InstallError, 'registry could not be located'):
                with preserve_claude_registry(plan, args, env):
                    entered = True
            self.assertFalse(entered)

    def test_dry_run_does_not_rewrite_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, plan, path, before, env = self.fixture(Path(tmp))
            args.dry_run = True
            original = path.read_bytes()
            with preserve_claude_registry(plan, args, env):
                pass
            self.assertEqual(path.read_bytes(), original)



class AgentPartialOutcomeTests(unittest.TestCase):
    def test_retry_finishes_agents_without_reinstalling_verified_native_plugin(self):
        import contextlib
        from unittest.mock import patch
        from scripts import install_all, agent_install
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plugin = root / 'plugin'
            plugin.mkdir()
            identity = Identity('1.0.0', hash_tree(plugin))
            owner = 'example@agent-tooling'
            home = root / 'codex'
            installed = {}
            native_changes = []
            def discover(*args, **kwargs):
                return HostState('codex', str(root), True, dict(installed))
            def native_apply(plan, *args):
                if plan.mutates:
                    native_changes.append(plan)
                    installed[owner] = InstalledArtifact('1.0.0', plugin)
            def source(args, *rest):
                args.resolved_source = str(root)
                args.source_local = True
                return contextlib.nullcontext(root)
            def agents(*args):
                return agent_install.plan(home, owner, {'review.toml': 'name = "example:reviewer"\n'})
            real_apply = agent_install.apply
            attempts = []
            def interrupted_apply(plan):
                attempts.append(plan)
                if len(attempts) == 1:
                    raise agent_install.AgentInstallError('injected stale plan')
                real_apply(plan)
            with contextlib.ExitStack() as stack:
                for name, replacement in {
                    'resolve_public_git': lambda *a: Path('/usr/bin/git'),
                    'public_git_environment': lambda *a: contextlib.nullcontext({}),
                    'resolved_source': source,
                    'read_catalog': lambda root, host: {owner: identity} if host == 'codex' else {},
                    'receipt_path': lambda: root / 'receipt.json',
                    'lifecycle_lock': lambda: contextlib.nullcontext(),
                    'discover': discover,
                    'apply': native_apply,
                    'selected_agent_plan': agents,
                }.items():
                    stack.enter_context(patch.object(install_all, name, replacement))
                stack.enter_context(patch.object(install_all.shutil, 'which', return_value='/fake/codex'))
                stack.enter_context(patch.object(agent_install, 'apply', interrupted_apply))
                import io
                output = io.StringIO()
                with contextlib.redirect_stderr(output):
                    self.assertEqual(install_all.main(['--codex-only', '--source', str(root)]), 1)
                self.assertIn('native plugin changes were not rolled back', output.getvalue())
                self.assertFalse((root / 'receipt.json').exists())
                self.assertEqual(install_all.main(['--codex-only', '--source', str(root)]), 0)
                self.assertEqual(len(native_changes), 1)
                self.assertEqual(len(list((home / 'agents').glob('*.toml'))), 1)
                self.assertTrue((root / 'receipt.json').is_file())


if __name__ == "__main__":
    unittest.main()
