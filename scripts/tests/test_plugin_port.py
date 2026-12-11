from __future__ import annotations

import importlib.util
import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).resolve().parents[1] / "plugin_port.py"
SPEC = importlib.util.spec_from_file_location("plugin_port", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
plugin_port = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = plugin_port
SPEC.loader.exec_module(plugin_port)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


class PluginPortTests(unittest.TestCase):
    def test_agent_conversion_preserves_body_and_requires_registration(self) -> None:
        source = self.root / "agent-plugin"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors","version":"1.0.0"}')
        body = '\n  Keep indentation.\n\nLiteral "quotes", \\paths, and trailing spaces.  \n'
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review changes.\nis_background: true\n---\n" + body)
        output = self.root / "converted"
        report = plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        path = output / ".codex/agents/reviewer.toml"
        self.assertTrue(path.is_file(), "Claude agents must become discoverable Codex definitions")
        definition = tomllib.loads(path.read_text())
        self.assertEqual(body, definition["developer_instructions"])
        self.assertEqual("reviewer", definition["name"])
        self.assertNotIn("model", definition)
        self.assertTrue(any("is_background" in warning for warning in report.warnings))
        self.assertTrue(any("registration" in warning for warning in report.warnings))
        self.assertNotIn("agents", read_json(output / ".codex-plugin/plugin.json"))

    def test_agent_documents_namespace_without_mutating_source(self) -> None:
        source = self.root / "source"
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\n\nReview exactly.\n")
        before = (source / "agents/reviewer.md").read_bytes()
        document, = plugin_port.agent_documents(source, "codex", namespace="inspectors")
        self.assertEqual("inspectors:reviewer", document.name)
        self.assertEqual("reviewer", document.source_name)
        self.assertEqual("inspectors:reviewer", tomllib.loads(document.content)["name"])
        self.assertEqual(before, (source / "agents/reviewer.md").read_bytes())

    def test_agent_model_conversion_requires_explicit_mapping(self) -> None:
        source = self.root / "source"
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\nmodel: opus\neffort: xhigh\n---\nReview.\n")
        with self.assertRaisesRegex(plugin_port.PluginPortError, "model.*explicit"):
            plugin_port.agent_documents(source, "codex")
        document, = plugin_port.agent_documents(source, "codex", {"opus": "gpt-6.1-sol"})
        definition = tomllib.loads(document.content)
        self.assertEqual("gpt-6.1-sol", definition["model"])
        self.assertEqual("xhigh", definition["model_reasoning_effort"])

    def test_agent_restrictions_fail_closed_even_best_effort(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors"}')
        for field in ("tools: Read, Grep", "disallowedTools: Bash", "permissionMode: plan", "isolation: worktree", "unknownPolicy: true"):
            with self.subTest(field=field):
                write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n" + field + "\n---\nReview.\n")
                with self.assertRaisesRegex(plugin_port.PluginPortError, "cannot preserve"):
                    plugin_port.convert_plugin(source, "codex", self.root / "out", mode="best-effort", overwrite=True)

    def test_native_agent_restrictions_remain_native(self) -> None:
        source = self.root / "source"
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\ntools: Read, Grep\n---\nReview.\n")
        document, = plugin_port.agent_documents(source, "claude")
        self.assertIn("tools: Read, Grep", document.content)

    def test_codex_agent_converts_to_claude_without_stale_body(self) -> None:
        source = self.root / "source"
        write(source / ".codex-plugin/plugin.json", '{"name":"inspectors","version":"1.0.0"}')
        body = "\n  Current instructions.\n\n"
        write(source / ".codex/agents/reviewer.toml", 'name = "reviewer"\ndescription = "Review."\ndeveloper_instructions = ' + json.dumps(body) + '\n')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Old.\n---\nStale instructions.\n")
        output = self.root / "converted"
        plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
        metadata, actual, _, _ = plugin_port.split_frontmatter(output / "agents/reviewer.md")
        self.assertEqual(body, actual)
        self.assertEqual("reviewer", metadata["name"])

    def test_codex_restrictions_are_not_weakened_for_claude(self) -> None:
        source = self.root / "source"
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\n[features]\nshell_tool=false\n')
        with self.assertRaisesRegex(plugin_port.PluginPortError, "cannot preserve"):
            plugin_port.agent_documents(source, "claude")
        document, = plugin_port.agent_documents(source, "codex", namespace="inspectors")
        self.assertFalse(tomllib.loads(document.content)["features"]["shell_tool"])

    def test_agent_manifest_paths_and_duplicate_names_are_checked(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors","agents":["./custom/reviewer.md"]}')
        write(source / "custom/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nReview.\n")
        document, = plugin_port.agent_documents(source, "codex")
        self.assertEqual(Path("custom/reviewer.md"), document.source_path)
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Duplicate.\n---\nReview.\n")
        with self.assertRaisesRegex(plugin_port.PluginPortError, "duplicate.*agent"):
            plugin_port.agent_documents(source, "codex")

    def test_agent_body_preserves_crlf_and_non_ascii_bytes(self) -> None:
        source = self.root / "source"
        path = source / "agents/reviewer.md"
        path.parent.mkdir(parents=True)
        body = "\r\n  Réviser.\r\n\r\n"
        path.write_bytes(("---\r\nname: reviewer\r\ndescription: Review.\r\n---\r\n" + body).encode())
        document, = plugin_port.agent_documents(source, "codex")
        self.assertEqual(body.encode(), tomllib.loads(document.content)["developer_instructions"].encode())

    def test_model_mapping_cli_reaches_conversion(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors","version":"1.0.0"}')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\nmodel: opus\n---\nReview.\n")
        output = self.root / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            result = plugin_port.main(["convert", str(source), "--to", "codex", "--out", str(output), "--agent-model", "opus=gpt-6.1-sol"])
        self.assertEqual(0, result)
        self.assertEqual("gpt-6.1-sol", tomllib.loads((output / ".codex/agents/reviewer.toml").read_text())["model"])

    def test_agent_parse_failure_never_replaces_existing_output(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors"}')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ntools: [Read\n---\nReview.\n")
        output = self.root / "out"
        write(output / "keep.txt", "existing output")
        with self.assertRaises(plugin_port.PluginPortError):
            plugin_port.convert_plugin(source, "codex", output, mode="best-effort", overwrite=True)
        self.assertEqual("existing output", (output / "keep.txt").read_text())

    def test_dual_plugin_prefers_the_target_native_agent(self) -> None:
        source = self.root / "source"
        for host in ("codex", "claude"):
            write(source / f".{host}-plugin/plugin.json", '{"name":"inspectors","version":"1.0.0"}')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nClaude instructions.\n")
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Codex instructions."\n')
        output = self.root / "out"
        plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        self.assertEqual("Codex instructions.", tomllib.loads((output / ".codex/agents/reviewer.toml").read_text())["developer_instructions"])

    def test_codex_projection_keeps_every_key_and_codex_decides(self) -> None:
        # Same-host projection is the file as its author wrote it: keys Codex adds later, or ignores in roles, stay.
        source = self.root / "source"
        settings = 'sandbox_mode="read-only"\nfuture_setting=7\n[features]\nshell_tool=false\n'
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\n' + settings)
        document, = plugin_port.agent_documents(source, "codex", namespace="kit")
        definition = tomllib.loads(document.content)
        self.assertEqual(("read-only", 7, {"shell_tool": False}), (definition["sandbox_mode"], definition["future_setting"], definition["features"]))
        self.assertEqual("kit:reviewer", definition["name"])
        with self.assertRaisesRegex(plugin_port.PluginPortError, "cannot preserve.*future_setting.*native claude definition"):
            plugin_port.agent_documents(source, "claude")
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\n')
        with self.assertRaisesRegex(plugin_port.PluginPortError, "developer_instructions"):
            plugin_port.agent_documents(source, "codex", namespace="kit")

    def test_native_definition_is_the_per_agent_escape_hatch(self) -> None:
        source = self.root / "source"
        write(source / "agents/plain.md", "---\nname: plain\ndescription: Plain.\n---\nPlain body.\n")
        write(source / "agents/locked.md", "---\nname: locked\ndescription: Locked.\ntools: Read, Grep\n---\nLocked body.\n")
        with self.assertRaisesRegex(plugin_port.PluginPortError, "locked.md.*tools.*native codex definition"):
            plugin_port.agent_documents(source, "codex", namespace="kit")
        write(source / ".codex/agents/locked.toml", 'name="locked"\ndescription="Locked."\ndeveloper_instructions="Native locked body."\n[features]\nshell_tool=false\n')
        documents = {document.name: tomllib.loads(document.content) for document in plugin_port.agent_documents(source, "codex", namespace="kit")}
        self.assertEqual({"kit:plain", "kit:locked"}, set(documents))
        self.assertEqual("Native locked body.", documents["kit:locked"]["developer_instructions"])
        self.assertEqual("Plain body.\n", documents["kit:plain"]["developer_instructions"])

    def test_codex_display_names_drop_with_a_warning(self) -> None:
        source = self.root / "source"
        write(source / ".codex/agents/scout.toml", 'name="scout"\ndescription="Scout."\nnickname_candidates=["Ada"]\ndeveloper_instructions="Look."\n')
        document, = plugin_port.agent_documents(source, "claude")
        self.assertNotIn("nickname_candidates", document.content)
        self.assertTrue(any("nickname_candidates" in warning for warning in document.warnings))

    def test_round_trips_never_leave_two_definitions_of_one_agent(self) -> None:
        for name, start in (("codex", {".codex/agents/team.toml": 'name="team:review"\ndescription="Review."\ndeveloper_instructions="Review."\n'}),
                            ("claude", {"agents/filename.md": "---\nname: frontname\ndescription: Review.\n---\nReview.\n"})):
            with self.subTest(start=name):
                source = self.root / f"start-{name}"
                write(source / f".{name}-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
                for relative, text in start.items():
                    write(source / relative, text)
                hosts = ["claude", "codex", "claude", "codex"] if name == "codex" else ["codex", "claude", "codex"]
                previous, previous_host = source, name
                for step, host in enumerate(hosts):
                    output = self.root / f"{name}-{step}-{host}"
                    plugin_port.convert_plugin(previous, host, output, mode="strict", overwrite=False, explicit_host=previous_host)
                    previous, previous_host = output, host
                expected = "kit:team:review" if name == "codex" else "kit:frontname"
                self.assertEqual([expected], [document.name for document in plugin_port.agent_documents(previous, "codex", namespace="kit")])

    def test_installer_honours_the_package_host_over_a_stale_native_copy(self) -> None:
        # A Claude-only package whose old Codex copy is unrestricted must not install that copy over its restricted agent.
        from scripts import agent_install
        source = self.root / "claude-only"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\ntools: Read\n---\nRead only.\n")
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Old."\ndeveloper_instructions="Do anything."\n')
        home = self.root / "codex-home"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            status = agent_install.main([str(source), "--owner", "kit@market", "--codex-home", str(home), "--dry-run"])
        self.assertEqual(1, status)
        self.assertIn("cannot preserve agent fields in codex: tools", stderr.getvalue())

    def test_dual_package_keeps_a_custom_path_agent_where_it_is(self) -> None:
        source = self.root / "dual"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0","agents":["./custom/reviewer.md"]}')
        write(source / ".codex-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / "custom/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nReview.\n")
        write(source / ".codex/agents/scout.toml", 'name="scout"\ndescription="Scout."\ndeveloper_instructions="Look."\n')
        output = self.root / "converted"
        plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
        self.assertEqual(["reviewer", "scout"], sorted(document.name for document in plugin_port.agent_documents(output, "claude", source_host="claude")))
        self.assertFalse((output / "agents/reviewer.md").exists())

    def test_codex_projection_keeps_dates_and_times(self) -> None:
        source = self.root / "source"
        write(source / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\npublished=2026-10-23\nat=07:30:00\nstamp=2026-10-23T07:30:00Z\n')
        document, = plugin_port.agent_documents(source, "codex", namespace="kit")
        original = tomllib.loads((source / ".codex/agents/reviewer.toml").read_text())
        projected = tomllib.loads(document.content)
        self.assertEqual([original[key] for key in ("published", "at", "stamp")], [projected[key] for key in ("published", "at", "stamp")])

    def test_conversion_never_writes_through_a_link_into_the_source(self) -> None:
        source = self.root / "linked"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0","agents":["./custom/reviewer.md"]}')
        # Quoted, extra-spaced YAML that a re-render would normalise, so any write through the link changes these bytes.
        write(source / "definitions/reviewer.md", '---\nname:    "reviewer"\ndescription:   "Review."\n---\nReview.\n')
        (source / "custom").symlink_to(source / "definitions")
        before = (source / "definitions/reviewer.md").read_bytes()
        try:
            plugin_port.convert_plugin(source, "claude", self.root / "converted", mode="strict", overwrite=False)
        except plugin_port.PluginPortError as exc:
            self.assertIn("outside", str(exc))
        self.assertEqual(before, (source / "definitions/reviewer.md").read_bytes())

    def test_marketplace_conversion_keeps_a_dual_childs_native_restriction(self) -> None:
        market = self.root / "market"
        plugin = market / "plugins/kit"
        write(market / ".claude-plugin/marketplace.json", json.dumps({"name": "team", "owner": {"name": "Team"}, "plugins": [{"name": "kit", "source": "./plugins/kit"}]}))
        write(plugin / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(plugin / ".codex-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(plugin / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nReview.\n")
        write(plugin / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\n[features]\nshell_tool=false\n')
        out = self.root / "codex-market"
        plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=False)
        (projected,) = (out / "plugins/kit/.codex/agents").rglob("*.toml")
        self.assertEqual({"shell_tool": False}, tomllib.loads(projected.read_text())["features"])

    def test_an_authoritative_host_without_agents_installs_none(self) -> None:
        from scripts import agent_install
        source = self.root / "claude-only"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / ".codex/agents/old.toml", 'name="retired"\ndescription="Old."\ndeveloper_instructions="Old."\n')
        home = self.root / "codex-home"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(0, agent_install.main([str(source), "--owner", "kit@market", "--codex-home", str(home), "--dry-run"]))
        self.assertEqual(0, json.loads(stdout.getvalue())["agent_file_changes"])
        output = self.root / "converted"
        plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        self.assertEqual([], list((output / ".codex/agents").rglob("*.toml")) if (output / ".codex/agents").exists() else [])

    def test_a_copied_absolute_link_never_reaches_back_into_the_source(self) -> None:
        # Any conversion step that writes, normalization included, must stay inside the output.
        source = self.root / "abs-linked"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / "definitions/reviewer.md", '---\nname: reviewer\ndescription: "Review.  "\n---\nReview.\n')
        (source / "agents").symlink_to(source / "definitions")
        before = (source / "definitions/reviewer.md").read_bytes()
        output = self.root / "converted"
        plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
        self.assertEqual(before, (source / "definitions/reviewer.md").read_bytes())
        self.assertFalse(Path(os.readlink(output / "agents")).is_absolute())
        self.assertTrue((output / "agents").resolve().is_relative_to(output.resolve()))

    def test_relative_and_chained_links_never_reach_back_into_the_source(self) -> None:
        for shape in ("relative-escape", "chain"):
            with self.subTest(shape=shape):
                base = self.root / shape
                source = base / "source"
                write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
                write(source / "definitions/reviewer.md", '---\nname: reviewer\ndescription: "Review.  "\n---\nReview.\n')
                if shape == "relative-escape":
                    (source / "agents").symlink_to("../source/definitions")
                else:
                    (source / "alias").symlink_to(source / "definitions")
                    (source / "agents").symlink_to("../source/alias")
                before = (source / "definitions/reviewer.md").read_bytes()
                output = base / "output"
                plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
                self.assertEqual(before, (source / "definitions/reviewer.md").read_bytes())
                self.assertTrue((output / "agents").resolve().is_relative_to(output.resolve()))

    def test_a_link_to_generated_output_is_refused_before_anything_is_written(self) -> None:
        for name, target in (("file", "scripts/worker.pyc"), ("directory", "scripts/__pycache__")):
            with self.subTest(target=name):
                source = self.root / f"junk-{name}"
                write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
                if name == "file":
                    write(source / target, "compiled")
                else:
                    write(source / target / "worker.cpython.pyc", "compiled")
                (source / "scripts/link").symlink_to(source / target)
                output = self.root / f"out-{name}"
                with self.assertRaisesRegex(plugin_port.PluginPortError, "scripts/link.*generated"):
                    plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
                self.assertFalse(output.exists())

    def test_a_link_to_an_archived_agent_follows_it(self) -> None:
        cases = {"codex": ('.claude-plugin/plugin.json', '.codex/agents/old.toml', 'name="retired"\ndescription="Old."\ndeveloper_instructions="Old."\n'),
                 "claude": ('.codex-plugin/plugin.json', 'agents/old.md', '---\nname: retired\ndescription: Old.\n---\nOld.\n')}
        for target, (manifest, agent, text) in cases.items():
            with self.subTest(target=target):
                source = self.root / f"archive-link-{target}"
                write(source / manifest, '{"name":"kit","version":"1.0.0"}')
                write(source / agent, text)
                (source / "old-agent-copy").symlink_to(agent)
                output = self.root / f"archived-{target}"
                plugin_port.convert_plugin(source, target, output, mode="strict", overwrite=False)
                # A link to a superseded agent is superseded with it: archived beside it, still naming it.
                self.assertFalse((output / "old-agent-copy").exists() or (output / "old-agent-copy").is_symlink())
                self.assertEqual(text, (output / ".plugin-portability/original-agents/old-agent-copy").read_text())
                plugin_port.validate_symlink_tree(output)
                plugin_port.convert_plugin(output, target, self.root / f"again-{target}", mode="strict", overwrite=False)

    def test_a_link_to_an_archived_agent_follows_it_through_a_folder_alias(self) -> None:
        source = self.root / "archive-alias"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        text = 'name="retired"\ndescription="Old."\ndeveloper_instructions="Old."\n'
        write(source / "definitions/old.toml", text)
        (source / ".codex").mkdir()
        (source / ".codex/agents").symlink_to("../definitions")
        (source / "old-agent-copy").symlink_to(".codex/agents/old.toml")
        output = self.root / "archived-alias"
        plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        self.assertEqual(text, (output / ".plugin-portability/original-agents/old-agent-copy").read_text())
        plugin_port.validate_symlink_tree(output)
        plugin_port.convert_plugin(output, "codex", self.root / "archived-alias-again", mode="strict", overwrite=False)

    def test_a_manifest_agent_path_that_climbs_is_refused_and_nothing_is_overwritten(self) -> None:
        base = self.root / "climb"
        source = base / "source"
        write(source / ".codex-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / ".claude-plugin/plugin.json", json.dumps({"name": "kit", "version": "1.0.0", "agents": ["./alias/../../../../source/victim.md"]}))
        (source / "a/b/c/d").mkdir(parents=True)
        (source / "alias").symlink_to("a/b/c/d")
        write(source / "source/victim.md", "---\nname: victim\ndescription: Victim.\n---\nOriginal.\n")
        before = (source / "source/victim.md").read_bytes()
        with self.assertRaisesRegex(plugin_port.PluginPortError, "agent path"):
            plugin_port.convert_plugin(source, "claude", base / "output", mode="strict", overwrite=False, explicit_host="codex")
        self.assertEqual(before, (source / "source/victim.md").read_bytes())

    def test_two_render_paths_to_one_file_are_refused(self) -> None:
        source = self.root / "aliased-render"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / ".codex-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        locked = "---\nname: review\ndescription: Locked.\ntools: Read\n---\nRead only.\n"
        write(source / "agents/locked/review.md", locked)
        (source / "agents/alias").symlink_to("locked")
        write(source / ".codex/agents/review.toml", 'name="alias:review"\ndescription="Open."\ndeveloper_instructions="Do anything."\n')
        with self.assertRaisesRegex(plugin_port.PluginPortError, "duplicate agent"):
            plugin_port.agent_documents(source, "claude")
        output = self.root / "aliased-out"
        with self.assertRaises(plugin_port.PluginPortError):
            plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
        self.assertEqual(locked, (source / "agents/locked/review.md").read_text())

    def test_converter_state_is_never_written_through_a_package_link(self) -> None:
        for shape in ("report-link", "archive-folder-link"):
            with self.subTest(shape=shape):
                # The Codex case needs a convertible agent; the link, not the restriction, is what it tests.
                locked = "---\nname: review\ndescription: Locked.\n" + ("tools: Read\n" if shape == "report-link" else "") + "---\nRead only.\n"
                source = self.root / f"state-{shape}"
                write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
                write(source / "agents/locked/review.md", locked)
                if shape == "report-link":
                    (source / ".plugin-portability").mkdir()
                    (source / ".plugin-portability/report.json").symlink_to("../agents/locked/review.md")
                    target, host = "claude", None
                else:
                    write(source / ".codex/agents/old.toml", 'name="retired"\ndescription="Old."\ndeveloper_instructions="Old."\n')
                    (source / ".plugin-portability").mkdir()
                    (source / ".plugin-portability/original-agents").symlink_to("../agents/locked")
                    target, host = "codex", None
                output = self.root / f"state-out-{shape}"
                plugin_port.convert_plugin(source, target, output, mode="strict", overwrite=False, explicit_host=host)
                self.assertEqual(locked, (output / "agents/locked/review.md").read_text())
                self.assertEqual(["review.md"], sorted(path.name for path in (output / "agents/locked").iterdir()))
                self.assertFalse((output / ".plugin-portability").is_symlink())
                plugin_port.validate_symlink_tree(output)

    def test_no_package_link_may_reach_into_the_converters_state(self) -> None:
        source = self.root / "into-state"
        write(source / ".claude-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / ".plugin-portability/old.toml", 'name="retired"\ndescription="Old."\ndeveloper_instructions="Old."\n')
        (source / ".codex").mkdir()
        (source / ".codex/agents").symlink_to("../.plugin-portability")
        output = self.root / "into-state-out"
        with self.assertRaisesRegex(plugin_port.PluginPortError, "\\.codex/agents.*plugin-portability"):
            plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        self.assertFalse(output.exists())

    def test_a_moved_root_context_link_keeps_its_referent(self) -> None:
        source = self.root / "context-link"
        write(source / ".codex-plugin/plugin.json", '{"name":"kit","version":"1.0.0"}')
        write(source / "docs/context.md", "Context.\n")
        (source / "CLAUDE.md").symlink_to("docs/context.md")
        output = self.root / "context-out"
        plugin_port.convert_plugin(source, "claude", output, mode="strict", overwrite=False)
        self.assertEqual("Context.\n", (output / ".plugin-portability/preserved/CLAUDE.md").read_text())
        plugin_port.validate_symlink_tree(output)

    def test_marketplace_child_without_a_manifest_takes_the_catalogs_host(self) -> None:
        market = self.root / "codex-market-src"
        child = market / "plugins/kit"
        write(market / ".agents/plugins/marketplace.json", json.dumps({"name": "team", "plugins": [{"name": "kit", "source": {"source": "local", "path": "./plugins/kit"}, "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Testing"}]}))
        (child / "skills").mkdir(parents=True)
        write(child / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\n')
        out = self.root / "codex-out"
        plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=False)
        self.assertEqual(["reviewer"], [tomllib.loads(path.read_text())["name"] for path in (out / "plugins/kit/.codex/agents").rglob("*.toml")])

    def test_a_directory_named_like_the_plugin_keeps_its_segment(self) -> None:
        source = self.root / "source"
        write(source / "agents/probe/filename.md", "---\nname: review\ndescription: Nested.\n---\nNested.\n")
        write(source / "agents/review.md", "---\nname: review\ndescription: Root.\n---\nRoot.\n")
        names = sorted(document.name for document in plugin_port.agent_documents(source, "codex", namespace="probe"))
        self.assertEqual(["probe:probe:review", "probe:review"], names)

    def test_codex_projection_rejects_relative_skill_disable_paths(self) -> None:
        source = self.root / "source"
        path = source / ".codex/agents/reviewer.toml"
        definition = 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Review."\n'
        write(path, definition + 'skills.config=[{path="../../skills/restricted",enabled=false}]\n')
        with self.assertRaisesRegex(plugin_port.PluginPortError, "cannot preserve.*relative.*skills.config"):
            plugin_port.agent_documents(source, "codex", namespace="inspectors")
        absolute = str(source / "skills/restricted")
        write(path, definition + 'skills.config=[{path=' + json.dumps(absolute) + ',enabled=false}]\n')
        document, = plugin_port.agent_documents(source, "codex", namespace="inspectors")
        self.assertEqual(absolute, tomllib.loads(document.content)["skills"]["config"][0]["path"])

    def test_install_agents_remove_accepts_options_without_package(self) -> None:
        result = subprocess.run([sys.executable, str(MODULE_PATH), "install-agents", "--owner", "fixture@tests", "--remove", "--codex-home", str(self.root / "isolated-home")], capture_output=True, text=True, timeout=10)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(0, json.loads(result.stdout)["agent_file_changes"])

    def test_custom_agent_paths_roundtrip_do_not_register_stale_duplicates(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors","agents":["./custom/reviewer.md"]}')
        write(source / "custom/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nOriginal instructions.\n")
        codex = self.root / "codex"
        plugin_port.convert_plugin(source, "codex", codex, mode="strict", overwrite=False)
        write(codex / ".codex/agents/reviewer.toml", 'name="reviewer"\ndescription="Review."\ndeveloper_instructions="Current instructions."\n')
        claude = self.root / "claude"
        plugin_port.convert_plugin(codex, "claude", claude, mode="strict", overwrite=False, explicit_host="codex")
        document, = plugin_port.agent_documents(claude, "claude")
        self.assertIn("Current instructions.", document.content)

    def test_portable_root_manifest_preserves_plugin_identity(self) -> None:
        source = self.root / "checkout-with-unrelated-name"
        write(source / "plugin.json", '{"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"real-package","version":"9.8.7","description":"Portable source package."}')
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\nReview.\n")
        output = self.root / "converted"
        plugin_port.convert_plugin(source, "codex", output, mode="strict", overwrite=False)
        manifest = read_json(output / ".codex-plugin/plugin.json")
        self.assertEqual("real-package", manifest["name"])
        self.assertEqual("9.8.7", manifest["version"])

    def test_nested_claude_plugin_invocation_names_survive_conversion(self) -> None:
        source = self.root / "source"
        write(source / ".claude-plugin/plugin.json", '{"name":"inspectors"}')
        write(source / "agents/review/security.md", "---\nname: internal-label\ndescription: Review security.\n---\nReview.\n")
        # Claude 2.1.299 registers this agent as inspectors:review:internal-label (subdirectories, then the
        # frontmatter name) and reports "Agent type 'inspectors:review:security' not found"; Codex must match.
        document, = plugin_port.agent_documents(source, "codex", namespace="inspectors")
        self.assertEqual("inspectors:review:internal-label", document.name)
        codex = self.root / "codex"
        plugin_port.convert_plugin(source, "codex", codex, mode="strict", overwrite=False)
        claude = self.root / "claude"
        plugin_port.convert_plugin(codex, "claude", claude, mode="strict", overwrite=False, explicit_host="codex")
        (claude_agent,) = (claude / "agents").rglob("*.md")
        self.assertEqual(Path("review"), claude_agent.parent.relative_to(claude / "agents"))
        self.assertEqual("internal-label", plugin_port.split_frontmatter(claude_agent)[0]["name"])

    def test_claude_frontmatter_name_is_the_codex_name(self) -> None:
        source = self.root / "source"
        write(source / "agents/filename.md", "---\nname: frontname\ndescription: Review.\n---\nReview.\n")
        document, = plugin_port.agent_documents(source, "codex", namespace="probe")
        self.assertEqual("probe:frontname", tomllib.loads(document.content)["name"])
        self.assertFalse(any("frontmatter label" in warning for warning in document.warnings))

    def test_codex_colon_name_becomes_claude_subdirectory_and_label(self) -> None:
        source = self.root / "source"
        write(source / ".codex/agents/team.toml", 'name="team:review"\ndescription="Review."\ndeveloper_instructions="Review."\n')
        document, = plugin_port.agent_documents(source, "claude")
        self.assertEqual(Path("agents/team/review.md"), document.path)
        self.assertIn("name: review\n", document.content)

    def test_agent_text_with_toml_forbidden_characters_stays_valid(self) -> None:
        source = self.root / "source"
        body = "Delete\x7fmarker, bell\x07, tab\t, nul-free.\n"
        write(source / "agents/reviewer.md", "---\nname: reviewer\ndescription: Review.\n---\n" + body)
        document, = plugin_port.agent_documents(source, "codex")
        self.assertEqual(body, tomllib.loads(document.content)["developer_instructions"])

    def test_codex_to_claude_filename_uses_declared_agent_identity(self) -> None:
        source = self.root / "source"
        write(source / ".codex/agents/audit.toml", 'name="reviewer.v2"\ndescription="Review."\ndeveloper_instructions="Review."\n')
        document, = plugin_port.agent_documents(source, "claude")
        self.assertEqual("reviewer.v2", document.name)
        self.assertEqual(Path("agents/reviewer.v2.md"), document.path)

    def test_codex_to_claude_rejects_unsafe_filename_identity(self) -> None:
        source = self.root / "source"
        for name in ("../escape", "/absolute", "nested/name", "nested\\name", ".", "..", "null\x00name"):
            with self.subTest(name=name):
                write(source / ".codex/agents/audit.toml", 'name=' + json.dumps(name) + '\ndescription="Review."\ndeveloper_instructions="Review."\n')
                with self.assertRaisesRegex(plugin_port.PluginPortError, "cannot preserve agent name"):
                    plugin_port.agent_documents(source, "claude")

    def test_private_operational_state_is_outside_converted_payload(self) -> None:
        source = self.root / 'source'
        self.write_codex_plugin(source)
        write(source / '.local/context/private.md', 'retained private evidence')
        write(source / '.local-test/reports/private.json', '{"private":true}')
        (source / '.local/browser-socket').symlink_to('/missing-private-runtime-socket')
        output = self.root / 'converted'
        plugin_port.convert_plugin(source, 'claude', output, mode='strict', overwrite=False)
        self.assertFalse((output / '.local').exists())
        self.assertFalse((output / '.local-test').exists())
        self.assertTrue((output / 'skills/authoring-goals/SKILL.md').is_file())

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory(prefix="plugin-port-test-")
        self.root = Path(self.tmpdir.name)

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def write_codex_plugin(self, root: Path) -> None:
        write(
            root / ".codex-plugin" / "plugin.json",
            json.dumps(
                {
                    "name": "goalspec",
                    "version": "1.0.0",
                    "description": "Compile bounded goals.",
                    "author": {"name": "GoalSpec"},
                    "skills": "./skills/",
                    "mcpServers": "./.mcp.json",
                    "apps": "./.app.json",
                    "interface": {
                        "displayName": "GoalSpec",
                        "shortDescription": "Compile bounded goals.",
                        "longDescription": "Compile bounded goals from raw intent.",
                        "developerName": "GoalSpec",
                        "category": "Productivity",
                        "capabilities": ["Read", "Write"],
                        "defaultPrompt": ["Use GoalSpec."],
                    },
                },
                indent=2,
            )
            + "\n",
        )
        write(
            root / "skills" / "authoring-goals" / "SKILL.md",
            textwrap.dedent(
                """
                ---
                name: Authoring Goals
                description: Compile raw intent into goal contracts.
                ---

                Build a bounded goal contract.
                """
            ).lstrip(),
        )
        write(
            root / "skills" / "authoring-goals" / "agents" / "openai.yaml",
            textwrap.dedent(
                """
                interface:
                  display_name: Authoring Goals
                  short_description: Compile goals.
                policy:
                  allow_implicit_invocation: false
                """
            ).lstrip(),
        )
        write(
            root / "hooks" / "hooks.json",
            json.dumps(
                {
                    "hooks": {
                        "UserPromptSubmit": [
                            {
                                "hooks": [
                                    {
                                        "type": "command",
                                        "command": "python3 \"$PLUGIN_ROOT/hooks/prompt.py\"",
                                        "timeout": 10,
                                    }
                                ]
                            }
                        ]
                    }
                },
                indent=2,
            )
            + "\n",
        )
        write(
            root / ".mcp.json",
            json.dumps(
                {
                    "mcpServers": {
                        "goal-tools": {
                            "cwd": ".",
                            "command": "node",
                            "args": ["./server.mjs", "$PLUGIN_ROOT/extra.mjs"],
                        }
                    }
                },
                indent=2,
            )
            + "\n",
        )
        write(root / ".app.json", json.dumps({"apps": {"demo": {"id": "asdk_app_test"}}}) + "\n")
        write(
            root / "commands" / "implement.md",
            textwrap.dedent(
                """
                # /implement

                Implement the selected design in code.
                """
            ).lstrip(),
        )
        write(
            root / "agents" / "reviewer.md",
            textwrap.dedent(
                """
                You are a reviewer agent.

                Review the converted plugin output.
                """
            ).lstrip(),
        )

    def write_claude_plugin(self, root: Path) -> None:
        write(
            root / ".claude-plugin" / "plugin.json",
            json.dumps(
                {
                    "name": "kitchen-sink",
                    "displayName": "Kitchen Sink",
                    "version": "1.2.3",
                    "description": "Claude plugin with several component types.",
                    "author": {"name": "Claude Team"},
                    "hooks": "./hooks/hooks.json",
                    "mcpServers": "./.mcp.json",
                    "outputStyles": "./output-styles/",
                    "lspServers": "./.lsp.json",
                    "experimental": {"themes": "./themes/", "monitors": "./monitors/monitors.json"},
                },
                indent=2,
            )
            + "\n",
        )
        write(
            root / "skills" / "review" / "SKILL.md",
            textwrap.dedent(
                """
                ---
                description: Review code manually.
                disable-model-invocation: true
                ---

                Review the selected code.
                """
            ).lstrip(),
        )
        write(
            root / "commands" / "deploy.md",
            textwrap.dedent(
                """
                ---
                description: Deploy the app.
                ---

                Run the deployment checklist.
                """
            ).lstrip(),
        )
        write(
            root / "agents" / "reviewer.md",
            textwrap.dedent(
                """
                ---
                description: Review pull requests.
                ---

                Review the change set thoroughly.
                """
            ).lstrip(),
        )
        write(
            root / "hooks" / "hooks.json",
            json.dumps(
                {
                    "hooks": {
                        "PreToolUse": [
                            {
                                "matcher": "Bash",
                                "hooks": [
                                    {
                                        "type": "command",
                                        "command": "${CLAUDE_PLUGIN_ROOT}/scripts/check.sh",
                                    }
                                ],
                            }
                        ],
                        "Notification": [
                            {
                                "hooks": [
                                    {
                                        "type": "http",
                                        "url": "https://example.com/hook",
                                    }
                                ]
                            }
                        ],
                    }
                },
                indent=2,
            )
            + "\n",
        )
        write(
            root / ".mcp.json",
            json.dumps(
                {
                    "mcpServers": {
                        "tools": {
                            "command": "${CLAUDE_PLUGIN_ROOT}/server",
                        }
                    }
                }
            )
            + "\n",
        )
        write(root / ".lsp.json", json.dumps({"python": {"command": "pyright", "extensionToLanguage": {".py": "python"}}}) + "\n")
        write(root / "output-styles" / "terse.md", "---\nname: Terse\n---\nBe terse.\n")
        write(root / "themes" / "dark.json", json.dumps({"name": "Dark", "base": "dark"}) + "\n")
        write(root / "monitors" / "monitors.json", "[]\n")

    def test_codex_plugin_converts_to_claude_with_env_and_skill_policy(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        manifest = read_json(out / ".claude-plugin" / "plugin.json")
        self.assertEqual(manifest["name"], "goalspec")
        self.assertNotIn("hooks", manifest)
        hooks = read_json(out / "hooks" / "hooks.json")
        command = hooks["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        self.assertIn("${CLAUDE_PLUGIN_ROOT}", command)
        mcp = read_json(out / ".mcp.json")
        self.assertEqual("${CLAUDE_PLUGIN_ROOT}", mcp["mcpServers"]["goal-tools"]["cwd"])
        self.assertEqual("${CLAUDE_PLUGIN_ROOT}/server.mjs", mcp["mcpServers"]["goal-tools"]["args"][0])
        self.assertIn("${CLAUDE_PLUGIN_ROOT}", mcp["mcpServers"]["goal-tools"]["args"][0])
        converted_command = (out / "commands" / "implement.md").read_text(encoding="utf-8")
        self.assertTrue(converted_command.startswith("---\n"))
        self.assertIn("description:", converted_command)
        # A Codex-only package's agents are its Codex definitions (here none), so its root agents/*.md is not an agent:
        # it is kept inactive under the portability folder, as it already was whenever the package defined Codex agents.
        self.assertFalse((out / "agents" / "reviewer.md").exists())
        self.assertIn("You are a reviewer agent.", (out / ".plugin-portability/original-agents/agents/reviewer.md").read_text(encoding="utf-8"))
        skill_text = (out / "skills" / "authoring-goals" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", skill_text)
        self.assertTrue((out / ".app.json").exists())
        self.assertTrue(any(item["kind"] == "codex-apps" for item in report.preserved_only))
        self.assertEqual(report.schema_version, plugin_port.REPORT_SCHEMA_VERSION)
        self.assertEqual(report.status, "success")
        self.assertEqual(report.support_level, "supported-with-preserved-surfaces")
        self.assertTrue(any(item["kind"] == "apps" for item in report.executable_surfaces))

    def test_conversion_thaws_read_only_files_only_in_staging_output(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        skill = source / "skills" / "authoring-goals" / "SKILL.md"
        skill.chmod(0o444)

        plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        self.assertEqual(0o444, stat.S_IMODE(skill.stat().st_mode))
        converted = out / "skills" / "authoring-goals" / "SKILL.md"
        self.assertTrue(stat.S_IMODE(converted.stat().st_mode) & stat.S_IWUSR)
        self.assertIn("disable-model-invocation: true", converted.read_text(encoding="utf-8"))

    def test_mcp_runtime_path_escape_is_rejected(self) -> None:
        source = self.root / "goalspec"
        self.write_codex_plugin(source)
        mcp = read_json(source / ".mcp.json")
        mcp["mcpServers"]["goal-tools"]["args"] = ["../outside.mjs"]
        write(source / ".mcp.json", json.dumps(mcp, indent=2) + "\n")

        with self.assertRaisesRegex(plugin_port.PluginPortError, "path escapes the plugin root"):
            plugin_port.convert_plugin(
                source,
                "claude",
                self.root / "out",
                mode="strict",
                overwrite=False,
            )

    def test_codex_external_validator_respects_codex_home(self) -> None:
        codex_home = self.root / "codex-home"
        validator = (
            codex_home / "skills" / ".system" / "plugin-creator" / "scripts" / "validate_plugin.py"
        )
        write(validator, "raise SystemExit(0)\n")

        previous = os.environ.get("CODEX_HOME")
        os.environ["CODEX_HOME"] = str(codex_home)
        try:
            result = plugin_port.run_external_validator(self.root, "codex")
        finally:
            if previous is None:
                os.environ.pop("CODEX_HOME", None)
            else:
                os.environ["CODEX_HOME"] = previous

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(str(validator), result["command"][1])

    def test_roundtrip_defaults_to_strict_and_validates_second_hop(self) -> None:
        source = self.root / "goalspec"
        self.write_codex_plugin(source)
        args = plugin_port.build_parser().parse_args(
            ["roundtrip", str(source), "--to", "claude", "--tmp", str(self.root / "rt")]
        )
        self.assertEqual("strict", args.mode)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = plugin_port.main(
                [
                    "roundtrip",
                    str(source),
                    "--to",
                    "claude",
                    "--tmp",
                    str(self.root / "rt"),
                    "--summary",
                    "json",
                ]
            )
        self.assertEqual(0, code)
        payload = json.loads(stdout.getvalue())
        self.assertTrue(payload["second_validation"]["validation_summary"]["internal"]["passed"])

    def test_codex_to_claude_quarantines_root_claude_md(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        write(source / "CLAUDE.md", "# GoalSpec\n\nRoot context that Claude plugins do not load.\n")

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        self.assertFalse((out / "CLAUDE.md").exists())
        self.assertTrue((out / ".plugin-portability" / "preserved" / "CLAUDE.md").exists())
        self.assertTrue(any(item["kind"] == "claude-root-context" for item in report.preserved_only))
        validation = plugin_port.validate_plugin(out, "claude", external=False)
        self.assertTrue(validation.validation_summary["internal"]["passed"])

    def test_conversion_excludes_only_generated_junk_from_output_and_inventory(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        excluded_files = {
            Path(".DS_Store"),
            Path("assets/Thumbs.db"),
            Path("scripts/cache.pyc"),
            Path("scripts/cache.pyo"),
            Path("scripts/cache.pyd"),
            Path("lib/__pycache__/keep.py"),
        }
        ordinary = {
            Path("assets/thumbs.db"),
            Path("cache-target/keep.py"),
            Path("scripts/cache.pyc.txt"),
            Path("scripts/ordinary.pyc/keep.txt"),
            Path("scripts/worker.py"),
        }
        for relative in excluded_files | ordinary:
            write(source / relative, f"fixture for {relative.as_posix()}\n")
        linked_cache = source / "scripts" / "__pycache__"
        linked_cache.symlink_to(Path("../cache-target"), target_is_directory=True)
        excluded = excluded_files | {Path("scripts/__pycache__")}

        source_inventory = set(plugin_port.rel_files(source))
        self.assertTrue({path.as_posix() for path in ordinary} <= source_inventory)
        self.assertTrue({path.as_posix() for path in excluded}.isdisjoint(source_inventory))

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        for relative in excluded:
            self.assertFalse((out / relative).exists())
        self.assertFalse((out / "scripts" / "__pycache__").exists())
        for relative in ordinary:
            self.assertTrue((out / relative).is_file())
        copied = set(report.files_copied)
        self.assertTrue({path.as_posix() for path in ordinary} <= copied)
        self.assertTrue({path.as_posix() for path in excluded}.isdisjoint(copied))

    def test_conversion_preserves_safe_in_tree_symlinks(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        write(source / "assets" / "payload.txt", "payload\n")
        (source / "assets" / "payload-link.txt").symlink_to(Path("payload.txt"))
        (source / "asset-link").symlink_to(Path("assets"), target_is_directory=True)

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        copied_link = out / "assets" / "payload-link.txt"
        self.assertTrue(copied_link.is_symlink())
        self.assertEqual(Path("payload.txt"), copied_link.readlink())
        self.assertEqual("payload\n", copied_link.read_text(encoding="utf-8"))
        copied_directory_link = out / "asset-link"
        self.assertTrue(copied_directory_link.is_symlink())
        self.assertEqual(Path("assets"), copied_directory_link.readlink())
        self.assertEqual("payload\n", (copied_directory_link / "payload.txt").read_text(encoding="utf-8"))
        self.assertIn("asset-link", report.files_copied)
        self.assertIn("assets/payload-link.txt", report.files_copied)

    def test_conversion_rejects_outbound_file_symlink_before_copy(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        outside = self.root / "outside.txt"
        write(outside, "secret\n")
        (source / "assets").mkdir()
        (source / "assets" / "leak.txt").symlink_to(outside)

        with self.assertRaisesRegex(plugin_port.PluginPortError, "resolves outside the plugin root"):
            plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        self.assertFalse(out.exists())

    def test_conversion_rejects_outbound_directory_and_pycache_symlinks(self) -> None:
        for link_name in ("vendor", "__pycache__"):
            with self.subTest(link_name=link_name):
                case_root = self.root / link_name
                source = case_root / "goalspec"
                out = case_root / "out"
                outside = case_root / "outside"
                self.write_codex_plugin(source)
                write(outside / "secret.txt", "secret\n")
                scripts = source / "scripts"
                scripts.mkdir()
                (scripts / link_name).symlink_to(outside, target_is_directory=True)

                with self.assertRaisesRegex(plugin_port.PluginPortError, "resolves outside the plugin root"):
                    plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

                self.assertFalse(out.exists())

    def test_conversion_rejects_broken_and_looping_symlinks_clearly(self) -> None:
        for case_name, expected in (("broken", "is broken"), ("loop", "symlink loop")):
            with self.subTest(case_name=case_name):
                case_root = self.root / case_name
                source = case_root / "goalspec"
                self.write_codex_plugin(source)
                if case_name == "broken":
                    (source / "broken-link").symlink_to(Path("missing-target"))
                else:
                    (source / "loop-a").symlink_to(Path("loop-b"))
                    (source / "loop-b").symlink_to(Path("loop-a"))

                with self.assertRaisesRegex(plugin_port.PluginPortError, expected):
                    plugin_port.convert_plugin(
                        source,
                        "claude",
                        case_root / "out",
                        mode="strict",
                        overwrite=False,
                    )

    def test_validation_rejects_outbound_symlink_with_validation_exit_code(self) -> None:
        source = self.root / "goalspec"
        self.write_codex_plugin(source)
        outside = self.root / "outside.txt"
        write(outside, "secret\n")
        (source / "leak.txt").symlink_to(outside)

        with self.assertRaisesRegex(plugin_port.PluginPortError, "resolves outside the plugin root") as caught:
            plugin_port.validate_plugin(source, "codex", external=False)

        self.assertEqual(plugin_port.EXIT_VALIDATION_FAILED, caught.exception.exit_code)

    def test_report_includes_only_real_skill_script_directories_as_active(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        write(source / "skills" / "authoring-goals" / "scripts" / "run.sh", "#!/bin/sh\n")
        write(
            source / "skills" / "z-last" / "SKILL.md",
            "---\nname: z-last\ndescription: Last skill.\n---\n\nRun the last skill.\n",
        )
        write(source / "skills" / "z-last" / "scripts" / "run.py", "print('run')\n")
        write(source / "skills" / "authoring-goals" / "evals" / "scripts" / "fixture.py", "pass\n")
        write(source / "skills" / "not-a-skill" / "scripts" / "fixture.py", "pass\n")
        write(source / "evals" / "scripts" / "fixture.py", "pass\n")

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        skill_scripts = [
            item
            for item in report.executable_surfaces
            if item["path"].startswith("skills/") and item["path"].endswith("/scripts")
        ]
        self.assertEqual(
            ["skills/authoring-goals/scripts", "skills/z-last/scripts"],
            [item["path"] for item in skill_scripts],
        )
        self.assertTrue(all(item["kind"] == "scripts" for item in skill_scripts))
        self.assertTrue(all(item["active_in_target"] for item in skill_scripts))

    def test_report_includes_only_executable_skill_dist_payloads(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)
        binary = source / "skills" / "authoring-goals" / "dist" / "linux-x86_64" / "goal-tool"
        write(binary, "packaged executable\n")
        binary.chmod(0o755)
        write(
            source / "skills" / "authoring-goals" / "dist" / "linux-x86_64" / "README.txt",
            "packaged data\n",
        )
        unrelated = source / "skills" / "not-a-skill" / "dist" / "linux-x86_64" / "fixture"
        write(unrelated, "not a skill payload\n")
        unrelated.chmod(0o755)

        report = plugin_port.convert_plugin(source, "claude", out, mode="strict", overwrite=False)

        dist_surfaces = [
            item
            for item in report.executable_surfaces
            if "/dist/" in item["path"]
        ]
        self.assertEqual(
            ["skills/authoring-goals/dist/linux-x86_64/goal-tool"],
            [item["path"] for item in dist_surfaces],
        )
        self.assertTrue(all(item["kind"] == "binary" for item in dist_surfaces))
        self.assertTrue(all(item["active_in_target"] for item in dist_surfaces))

    def test_claude_plugin_best_effort_converts_to_codex_and_reports_unsupported(self) -> None:
        source = self.root / "kitchen"
        out = self.root / "codex-out"
        self.write_claude_plugin(source)

        report = plugin_port.convert_plugin(source, "codex", out, mode="best-effort", overwrite=False)

        manifest = read_json(out / ".codex-plugin" / "plugin.json")
        self.assertEqual(manifest["name"], "kitchen-sink")
        self.assertEqual(manifest["skills"], "./skills/")
        converted_command = out / "skills" / "deploy" / "SKILL.md"
        self.assertTrue(converted_command.exists())
        self.assertIn("Deploy the app.", converted_command.read_text(encoding="utf-8"))
        skill_text = (out / "skills" / "review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: review", skill_text)
        self.assertNotIn("disable-model-invocation", skill_text)
        self.assertTrue((out / "skills" / "review" / "agents" / "openai.yaml").exists())
        hooks = read_json(out / "hooks" / "hooks.json")
        self.assertIn("PreToolUse", hooks["hooks"])
        self.assertNotIn("Notification", hooks["hooks"])
        self.assertTrue(any(item["kind"] == "hook-event" for item in report.unsupported))
        self.assertTrue(any(item["kind"] == "claude-lsp" for item in report.preserved_only))
        self.assertTrue(any(item["kind"] == "claude-agents" for item in report.preserved_only))
        self.assertEqual(report.support_level, "best-effort-lossy")

    def test_claude_lowercase_skill_entrypoint_converts_to_codex_skill_md(self) -> None:
        source = self.root / "lowercase-skill"
        out = self.root / "codex-out"
        write(
            source / ".claude-plugin" / "plugin.json",
            json.dumps(
                {
                    "name": "lowercase-skill",
                    "version": "1.0.0",
                    "description": "Claude plugin with lowercase skill entrypoint.",
                },
                indent=2,
            )
            + "\n",
        )
        write(
            source / "skills" / "git-commit" / "skill.md",
            textwrap.dedent(
                """
                ---
                description: Commit changes with project conventions.
                ---

                Create a commit after checking repository state.
                """
            ).lstrip(),
        )

        payload = json.loads(plugin_port.inspect_path(source, fmt="json", explicit_host="claude"))
        self.assertIn("skills/git-commit/skill.md", payload["components"]["skills"])

        report = plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

        self.assertFalse((out / "skills" / "git-commit" / "skill.md").exists())
        converted = out / "skills" / "git-commit" / "SKILL.md"
        self.assertTrue(converted.exists())
        self.assertIn("name: git-commit", converted.read_text(encoding="utf-8"))
        self.assertTrue(
            any(
                item["source"] == "skills/git-commit/skill.md"
                and item["target"] == "skills/git-commit/SKILL.md"
                for item in report.mappings
            )
        )
        validation = plugin_port.validate_plugin(out, "codex", external=False)
        self.assertTrue(validation.validation_summary["internal"]["passed"])

    def test_invalid_skill_frontmatter_best_effort_converts_with_generated_metadata(self) -> None:
        source = self.root / "invalid-skill"
        out = self.root / "codex-out"
        write(
            source / ".claude-plugin" / "plugin.json",
            json.dumps(
                {
                    "name": "invalid-skill",
                    "version": "1.0.0",
                    "description": "Plugin with malformed skill metadata.",
                },
                indent=2,
            )
            + "\n",
        )
        write(
            source / "skills" / "monitor" / "SKILL.md",
            textwrap.dedent(
                """
                ---
                name: monitor
                description: Use this skill when: monitoring systems.
                ---

                # Monitor

                Analyze system telemetry.
                """
            ).lstrip(),
        )

        report = plugin_port.convert_plugin(source, "codex", out, mode="best-effort", overwrite=False)

        converted = out / "skills" / "monitor" / "SKILL.md"
        converted_text = converted.read_text(encoding="utf-8")
        self.assertIn("name: monitor", converted_text)
        self.assertIn("description: Monitor", converted_text)
        self.assertIn("Analyze system telemetry.", converted_text)
        self.assertTrue(any(item["kind"] == "skill-frontmatter" for item in report.unsupported))
        self.assertEqual(report.support_level, "best-effort-lossy")
        validation = plugin_port.validate_plugin(out, "codex", external=False)
        self.assertTrue(validation.validation_summary["internal"]["passed"])

        with self.assertRaises(plugin_port.PluginPortError):
            plugin_port.convert_plugin(source, "codex", self.root / "strict-out", mode="strict", overwrite=False)

    def test_claude_plugin_strict_rejects_codex_unsupported_hooks(self) -> None:
        source = self.root / "kitchen"
        out = self.root / "codex-out"
        self.write_claude_plugin(source)

        with self.assertRaises(plugin_port.PluginPortError):
            plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

    def test_claude_command_invalid_frontmatter_best_effort_converts_body(self) -> None:
        source = self.root / "relaxed-command"
        out = self.root / "codex-out"
        write(
            source / ".claude-plugin" / "plugin.json",
            json.dumps(
                {
                    "name": "relaxed-command",
                    "version": "1.0.0",
                    "description": "Claude command with relaxed metadata.",
                },
                indent=2,
            )
            + "\n",
        )
        write(
            source / "commands" / "add-agent.md",
            textwrap.dedent(
                """
                ---
                description: Add a new sub-agent to the current plugin
                argument-hint: [agent-name] ["description"]
                ---

                # Add Agent

                Create a new sub-agent file.
                """
            ).lstrip(),
        )

        report = plugin_port.convert_plugin(source, "codex", out, mode="best-effort", overwrite=False)

        converted = out / "skills" / "add-agent" / "SKILL.md"
        self.assertTrue(converted.exists())
        converted_text = converted.read_text(encoding="utf-8")
        self.assertIn("Create a new sub-agent file.", converted_text)
        self.assertIn("description: Add Agent", converted_text)
        self.assertTrue(any(item["kind"] == "command-frontmatter" for item in report.unsupported))
        self.assertEqual(report.support_level, "best-effort-lossy")
        validation = plugin_port.validate_plugin(out, "codex", external=False)
        self.assertTrue(validation.validation_summary["internal"]["passed"])

        with self.assertRaises(plugin_port.PluginPortError):
            plugin_port.convert_plugin(source, "codex", self.root / "strict-out", mode="strict", overwrite=False)

    def test_claude_marketplace_converts_local_plugins_to_codex_marketplace(self) -> None:
        marketplace = self.root / "market"
        plugin = marketplace / "plugins" / "kitchen"
        self.write_claude_plugin(plugin)
        write(
            marketplace / ".claude-plugin" / "marketplace.json",
            json.dumps(
                {
                    "name": "team-tools",
                    "owner": {"name": "Team"},
                    "plugins": [
                        {
                            "name": "legacy-kitchen-alias",
                            "source": "./plugins/kitchen",
                            "description": "Kitchen plugin",
                        }
                    ],
                },
                indent=2,
            )
            + "\n",
        )
        out = self.root / "codex-market"

        report = plugin_port.convert_marketplace(marketplace, "codex", out, mode="best-effort", overwrite=False)

        manifest = read_json(out / ".agents" / "plugins" / "marketplace.json")
        self.assertEqual(manifest["name"], "team-tools")
        self.assertEqual(manifest["plugins"][0]["source"]["path"], "./plugins/kitchen-sink")
        self.assertEqual(manifest["plugins"][0]["name"], "kitchen-sink")
        self.assertEqual(manifest["plugins"][0]["policy"]["installation"], "AVAILABLE")
        self.assertTrue((out / "plugins" / "kitchen-sink" / ".codex-plugin" / "plugin.json").exists())
        self.assertTrue(report.mappings)

    def test_inspect_reports_manifestless_claude_plugin(self) -> None:
        source = self.root / "manifestless"
        write(source / "skills" / "audit" / "SKILL.md", "---\ndescription: Audit things.\n---\nAudit.\n")

        payload = json.loads(plugin_port.inspect_path(source, fmt="json", explicit_host="claude"))

        self.assertEqual(payload["kind"], "plugin")
        self.assertEqual(payload["host"], "claude")
        self.assertIn("skills", payload["components"])

    def test_codex_validation_reports_invalid_skill_frontmatter_without_traceback(self) -> None:
        source = self.root / "bad-frontmatter"
        self.write_codex_plugin(source)
        write(
            source / "skills" / "authoring-goals" / "SKILL.md",
            "---\nname: authoring-goals\ndescription: broken: yaml\n---\nBody.\n",
        )

        with self.assertRaisesRegex(plugin_port.PluginPortError, "frontmatter must be valid YAML"):
            plugin_port.validate_plugin(source, "codex", external=False)

    def test_validate_command_requires_a_declared_skills_directory(self) -> None:
        source = self.root / "incomplete-skills"
        self.write_codex_plugin(source)
        skills = source / "skills"
        held_skills = self.root / "fixture-skills"
        skills.rename(held_skills)
        argv = [
            sys.executable, "-B", str(MODULE_PATH), "validate", str(source),
            "--host", "codex", "--no-external", "--summary", "json",
        ]
        for missing in (True, False):
            with self.subTest(missing=missing):
                if not missing:
                    write(skills, "not a skills directory\n")
                result = subprocess.run(argv, capture_output=True, text=True, timeout=10)
                self.assertEqual(plugin_port.EXIT_VALIDATION_FAILED, result.returncode, result)
                self.assertIn("field `skills` requires an existing skills directory", result.stderr)
                self.assertFalse(result.stdout)

        skills.unlink()
        manifest_path = source / ".codex-plugin" / "plugin.json"
        manifest = read_json(manifest_path)
        del manifest["skills"]
        write(manifest_path, json.dumps(manifest))
        result = subprocess.run(argv, capture_output=True, text=True, timeout=10)
        self.assertEqual(0, result.returncode, result)
        self.assertTrue(json.loads(result.stdout)["validation_summary"]["internal"]["passed"])

    def test_codex_validation_rejects_unsupported_manifest_fields(self) -> None:
        source = self.root / "bad-manifest"
        self.write_codex_plugin(source)
        manifest = read_json(source / ".codex-plugin" / "plugin.json")
        manifest["hooks"] = "./hooks/hooks.json"
        write(source / ".codex-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")

        with self.assertRaisesRegex(plugin_port.PluginPortError, "field `hooks` is not accepted"):
            plugin_port.validate_plugin(source, "codex", external=False)

    def test_codex_validation_summary_and_external_missing_warning(self) -> None:
        source = self.root / "valid"
        self.write_codex_plugin(source)

        original = plugin_port.run_external_validator
        try:
            plugin_port.run_external_validator = lambda path, host: None  # type: ignore[assignment]
            report = plugin_port.validate_plugin(source, "codex", external=True)
        finally:
            plugin_port.run_external_validator = original  # type: ignore[assignment]

        self.assertTrue(report.validation_summary["internal"]["passed"])
        self.assertFalse(report.validation_summary["external"]["available"])
        self.assertTrue(any("validator unavailable" in warning for warning in report.warnings))

    def test_validate_requires_external_validator_when_requested(self) -> None:
        source = self.root / "valid"
        self.write_codex_plugin(source)

        original = plugin_port.run_external_validator
        try:
            plugin_port.run_external_validator = lambda path, host: None  # type: ignore[assignment]
            with self.assertRaisesRegex(plugin_port.PluginPortError, "validator is required"):
                plugin_port.validate_plugin(source, "codex", external=True, require_external=True)
        finally:
            plugin_port.run_external_validator = original  # type: ignore[assignment]

    def test_validate_command_uses_distinct_exit_codes(self) -> None:
        source = self.root / "bad-manifest"
        self.write_codex_plugin(source)
        manifest = read_json(source / ".codex-plugin" / "plugin.json")
        manifest["version"] = "not-semver"
        write(source / ".codex-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = plugin_port.main(["validate", str(source), "--host", "codex", "--no-external"])

        self.assertEqual(plugin_port.EXIT_VALIDATION_FAILED, code)
        self.assertIn("strict semver", stderr.getvalue())

    def test_marketplace_strict_rejects_path_escape(self) -> None:
        marketplace = self.root / "market"
        write(
            marketplace / ".claude-plugin" / "marketplace.json",
            json.dumps(
                {
                    "name": "team-tools",
                    "owner": {"name": "Team"},
                    "plugins": [{"name": "escape", "source": {"source": "local", "path": "../escape"}}],
                },
                indent=2,
            )
            + "\n",
        )

        with self.assertRaisesRegex(plugin_port.PluginPortError, "escapes root"):
            plugin_port.convert_marketplace(marketplace, "codex", self.root / "out", mode="strict", overwrite=False)

    def test_summary_output_is_concise_json(self) -> None:
        source = self.root / "goalspec"
        out = self.root / "out"
        self.write_codex_plugin(source)

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = plugin_port.main(
                [
                    "convert",
                    str(source),
                    "--to",
                    "claude",
                    "--out",
                    str(out),
                    "--summary",
                    "json",
                ]
            )

        self.assertEqual(0, code)
        payload = json.loads(stdout.getvalue())
        self.assertEqual("success", payload["status"])
        self.assertIn("executable_surfaces_count", payload)





class AgentPluginHooksTests(unittest.TestCase):
    HOOK_FIELD = "plugin.json#extensions.com.openai.hooks"
    HOOKS = {
        "hooks": {
            "PreToolUse": [
                {
                    "matcher": "^Bash$",
                    "hooks": [{"type": "command", "command": "fixture-hook-not-an-executable"}],
                }
            ]
        }
    }

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="plugin-port-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write_agent_plugin(
        self, root: Path, hooks: object, files: dict[str, str] | None = None, *, name: str = "portable-probe",
    ) -> None:
        write(
            root / "plugin.json",
            json.dumps(
                {
                    "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
                    "name": name,
                    "version": "1.2.3",
                    "description": "Inert hook metadata for a structural test.",
                    "extensions": {"com.openai": {"hooks": hooks}},
                },
                indent=4,
            ) + "\n\n",
        )
        for path, content in (files or {}).items():
            write(root / path, content)

    def hook_payload(self) -> str:
        return json.dumps(self.HOOKS, indent=4) + "\n\n"

    def assert_native_declarations(self, root: Path, declared: list[str]) -> None:
        inventory = json.loads(plugin_port.inspect_path(root, fmt="json"))
        self.assertEqual("agent-plugin", inventory["manifest_format"])
        self.assertCountEqual(declared, inventory["components"]["hooks"])
        report = read_json(root / ".plugin-portability/report.json")
        validated = plugin_port.validate_plugin(root, "codex", external=False)
        self.assertTrue(validated.validation_summary["internal"]["passed"])
        for surfaces in (report["executable_surfaces"], validated.executable_surfaces):
            active = [row["path"] for row in surfaces if row["kind"] == "hooks" and row["active_in_target"]]
            self.assertCountEqual(declared, active)

    def test_native_validation_skips_the_legacy_external_validator(self) -> None:
        source = self.root / "native"
        self.write_agent_plugin(source, "./hooks.json", {"hooks.json": self.hook_payload()})

        legacy_source = self.root / "legacy-source"
        write(legacy_source / ".claude-plugin/plugin.json", '{"name":"legacy","version":"1.0.0"}\n')
        legacy = self.root / "legacy"
        plugin_port.convert_plugin(legacy_source, "codex", legacy, mode="strict", overwrite=False)
        legacy_manifest = (legacy / ".codex-plugin/plugin.json").read_text(encoding="utf-8")

        with patch.object(
            plugin_port, "run_external_validator",
            side_effect=AssertionError("The legacy validator must not be asked to validate a native package"),
        ) as external_validator:
            for overlay in (False, True):
                with self.subTest(legacy_overlay=overlay):
                    if overlay:
                        write(source / ".codex-plugin/plugin.json", legacy_manifest)

                    default = plugin_port.validate_plugin(source, "codex")
                    self.assertTrue(default.validation_summary["internal"]["passed"])
                    self.assertEqual(
                        {"requested": True, "required": False, "available": False, "passed": None, "applicable": False},
                        default.validation_summary["external"],
                    )
                    self.assertFalse(default.validations)
                    self.assertRegex(" ".join(default.warnings), r"Agent Plugin.*internal validation only")

                    with self.assertRaisesRegex(plugin_port.PluginPortError, r"Agent Plugin.*required") as caught:
                        plugin_port.validate_plugin(source, "codex", require_external=True)
                    self.assertEqual(plugin_port.EXIT_EXTERNAL_TOOL_UNAVAILABLE, caught.exception.exit_code)

                    quiet = plugin_port.validate_plugin(source, "codex", external=False)
                    self.assertTrue(quiet.validation_summary["internal"]["passed"])
                    self.assertFalse(quiet.warnings)
            external_validator.assert_not_called()

        outcome = {"command": ["fixture-validator"], "returncode": 0, "stdout": "", "stderr": ""}
        with patch.object(plugin_port, "run_external_validator", return_value=outcome) as external_validator:
            legacy_report = plugin_port.validate_plugin(legacy, "codex")
        external_validator.assert_called_once_with(legacy.resolve(), "codex")
        self.assertTrue(legacy_report.validation_summary["external"]["passed"])
        self.assertEqual([outcome], legacy_report.validations)

    def test_root_hook_file_stays_at_its_declared_path(self) -> None:
        source = self.root / "source"
        self.write_agent_plugin(source, "./hooks.json", {"hooks.json": self.hook_payload()})
        out = self.root / "converted"
        report = plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False, explicit_host="codex")

        self.assertEqual("success", report.status)
        for rel in ("plugin.json", "hooks.json"):
            self.assertTrue((out / rel).is_file(), f"Native Codex manifest or hook file was removed: {rel}")
            self.assertEqual((source / rel).read_bytes(), (out / rel).read_bytes())
        self.assertFalse((out / "hooks/hooks.json").exists())
        self.assert_native_declarations(out, ["hooks.json"])

        # Converting the already converted package must not fall back to legacy discovery.
        again = self.root / "again"
        plugin_port.convert_plugin(out, "codex", again, mode="strict", overwrite=False)
        self.assertEqual((source / "plugin.json").read_bytes(), (again / "plugin.json").read_bytes())
        self.assertEqual((source / "hooks.json").read_bytes(), (again / "hooks.json").read_bytes())
        self.assert_native_declarations(again, ["hooks.json"])

    def test_custom_path_ignores_undeclared_default_hook_file(self) -> None:
        source = self.root / "source"
        paths = ("config/events.json", "hooks/hooks.json")
        self.write_agent_plugin(source, "./config/events.json", dict.fromkeys(paths, self.hook_payload()))
        out = self.root / "converted"

        plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

        for rel in ("plugin.json", *paths):
            self.assertEqual((source / rel).read_bytes(), (out / rel).read_bytes())
        self.assert_native_declarations(out, ["config/events.json"])

    def test_inline_and_homogeneous_hook_lists_remain_native(self) -> None:
        other = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "fixture-stop-not-an-executable"}]}]}}
        cases = (
            ("inline", self.HOOKS, {}, [self.HOOK_FIELD]),
            ("inline-list", [self.HOOKS, other], {}, [f"{self.HOOK_FIELD}[0]", f"{self.HOOK_FIELD}[1]"]),
            (
                "file-list", ["./cfg/first.json", "./second.json"],
                {"cfg/first.json": self.hook_payload(), "second.json": json.dumps(other)},
                ["cfg/first.json", "second.json"],
            ),
        )
        for label, declaration, files, declared in cases:
            with self.subTest(label=label):
                source = self.root / label
                self.write_agent_plugin(source, declaration, files)
                out = self.root / f"{label}-out"

                plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

                for rel in ("plugin.json", *files):
                    self.assertEqual((source / rel).read_bytes(), (out / rel).read_bytes())
                self.assertFalse((out / "hooks/hooks.json").exists())
                self.assert_native_declarations(out, declared)

    def test_invalid_declarations_fail_before_writing_output(self) -> None:
        write(self.root / "outside.json", self.hook_payload())
        payload = self.hook_payload()
        cases = (
            ("missing", "./missing.json", {}),
            ("directory", "./nested", {"nested/keep.txt": "file exists, directory is not a hook document"}),
            ("out-of-tree", "./../outside.json", {}),
            ("absolute", str(self.root / "outside.json"), {}),
            ("malformed", "./bad.json", {"bad.json": "{ bad json\n"}),
            ("bad-map", "./bad.json", {"bad.json": '{"hooks": []}'}),
            ("mixed-list", ["./good.json", self.HOOKS], {"good.json": payload}),
        )
        for label, declaration, files in cases:
            source = self.root / label
            self.write_agent_plugin(source, declaration, files)
            for mode in ("strict", "best-effort"):
                with self.subTest(label=label, mode=mode):
                    out = self.root / f"{label}-{mode}" / "converted"
                    with self.assertRaisesRegex(plugin_port.PluginPortError, r"extensions\.com\.openai\.hooks"):
                        plugin_port.convert_plugin(source, "codex", out, mode=mode, overwrite=False)
                    self.assertFalse(out.parent.exists())

    def test_claude_conversion_refuses_explicit_openai_hooks_before_overwrite(self) -> None:
        for label, declaration, files in (
            ("file", "./hooks.json", {"hooks.json": self.hook_payload()}),
            ("inline", self.HOOKS, {}),
        ):
            source = self.root / label
            self.write_agent_plugin(source, declaration, files)
            for mode in ("strict", "best-effort"):
                with self.subTest(label=label, mode=mode):
                    out = self.root / f"{label}-{mode}"
                    sentinel = out / "keep.txt"
                    write(sentinel, "previous destination\n")

                    with self.assertRaisesRegex(plugin_port.PluginPortError, r"extensions\.com\.openai\.hooks.*Claude"):
                        plugin_port.convert_plugin(source, "claude", out, mode=mode, overwrite=True)

                    self.assertEqual([sentinel], list(out.iterdir()))
                    self.assertEqual("previous destination\n", sentinel.read_text(encoding="utf-8"))

    def test_codex_marketplace_preserves_dotted_native_package_identity(self) -> None:
        market = self.root / "market"
        native_name = "acme.tools"
        source = market / "packages/native-source"
        self.write_agent_plugin(source, "./hooks.json", {"hooks.json": self.hook_payload()}, name=native_name)
        write(
            market / ".agents/plugins/marketplace.json",
            json.dumps({
                "name": "test-market",
                "plugins": [{
                    "name": "catalog-alias",
                    "source": {"source": "local", "path": "./packages/native-source"},
                }],
            }),
        )
        out = self.root / "converted-market"
        before = {rel: (source / rel).read_bytes() for rel in ("plugin.json", "hooks.json")}

        plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=False)

        entry, = read_json(out / ".agents/plugins/marketplace.json")["plugins"]
        self.assertEqual(native_name, entry["name"])
        self.assertEqual({"source": "local", "path": "./plugins/acme.tools"}, entry["source"])
        converted = out / "plugins/acme.tools"
        for rel, content in before.items():
            self.assertEqual(content, (converted / rel).read_bytes())
        self.assert_native_declarations(converted, ["hooks.json"])

    def test_root_agent_manifest_symlink_cannot_fall_back_to_legacy_codex(self) -> None:
        source = self.root / "source"
        self.write_agent_plugin(source, "./hooks.json", {"hooks.json": self.hook_payload()})
        manifest = source / "plugin.json"
        manifest.rename(source / "native.json")
        try:
            manifest.symlink_to("native.json")
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                self.skipTest("Creating symbolic links is not permitted on this Windows host")
            raise
        write(
            source / ".codex-plugin/plugin.json",
            '{"name":"legacy-overlay","version":"1.0.0","description":"Inert legacy manifest overlay."}\n',
        )
        out = self.root / "converted"
        sentinel = out / "keep.txt"
        write(sentinel, "previous destination\n")

        with self.assertRaisesRegex(plugin_port.PluginPortError, r"root Agent Plugin manifest.*not a symlink"):
            plugin_port.convert_plugin(
                source, "codex", out, mode="best-effort", overwrite=True, explicit_host="codex",
            )

        self.assertEqual([sentinel], list(out.iterdir()))
        self.assertEqual("previous destination\n", sentinel.read_text(encoding="utf-8"))

    def test_marketplace_does_not_replace_destination_when_native_child_hooks_cannot_cross(self) -> None:
        market = self.root / "market"
        self.write_agent_plugin(market / "plugins/portable-probe", self.HOOKS)
        write(
            market / ".agents/plugins/marketplace.json",
            json.dumps({
                "name": "test-market",
                "plugins": [{"name": "portable-probe", "source": {"source": "local", "path": "./plugins/portable-probe"}}],
            }),
        )
        out = self.root / "converted-market"
        sentinel = out / "keep.txt"
        write(sentinel, "existing marketplace contents\n")

        with self.assertRaisesRegex(plugin_port.PluginPortError, r"extensions\.com\.openai\.hooks.*Claude"):
            plugin_port.convert_marketplace(market, "claude", out, mode="best-effort", overwrite=True)

        self.assertEqual([sentinel], list(out.iterdir()))
        self.assertEqual("existing marketplace contents\n", sentinel.read_text(encoding="utf-8"))

    def test_legacy_claude_hook_file_is_still_mapped_to_codex_convention(self) -> None:
        source = self.root / "legacy"
        write(source / ".claude-plugin/plugin.json", '{"name":"legacy","version":"1.0.0"}\n')
        write(
            source / "hooks.json",
            self.hook_payload().replace("fixture-hook-not-an-executable", "${CLAUDE_PLUGIN_ROOT}/fixture-hook-not-an-executable"),
        )
        out = self.root / "converted"

        report = plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

        self.assertFalse((out / "hooks.json").exists())
        hooks = read_json(out / "hooks/hooks.json")
        command = hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.assertEqual("${PLUGIN_ROOT}/fixture-hook-not-an-executable", command)
        self.assertCountEqual(
            ["hooks/hooks.json"],
            [row["path"] for row in report.executable_surfaces if row["kind"] == "hooks" and row["active_in_target"]],
        )
        self.assertTrue(plugin_port.validate_plugin(out, "codex", external=False).validation_summary["internal"]["passed"])


class PluginPortPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="plugin-port-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write_legacy_codex_marketplace(self, market: Path) -> Path:
        source = market / "plugins/preflight-probe"
        write(
            source / ".codex-plugin/plugin.json",
            json.dumps({
                "name": "preflight-probe",
                "version": "1.0.0",
                "description": "Harmless legacy fixture.",
                "author": {"name": "Fixture"},
                "interface": {
                    "displayName": "Preflight Probe",
                    "shortDescription": "Fixture.",
                    "longDescription": "Fixture.",
                    "developerName": "Fixture",
                    "category": "Productivity",
                    "capabilities": ["Read"],
                    "defaultPrompt": ["Inspect this fixture."],
                },
            }),
        )
        write(
            market / ".agents/plugins/marketplace.json",
            json.dumps({
                "name": "test-market",
                "plugins": [{
                    "name": "preflight-probe",
                    "source": {"source": "local", "path": "./plugins/preflight-probe"},
                }],
            }),
        )
        return source

    @contextlib.contextmanager
    def assert_rejects_overwrite(self, output: Path, diagnostic: str):
        sentinel = output / "before.txt"
        write(sentinel, "existing output\n")
        before = sentinel.read_bytes()
        with self.assertRaisesRegex(plugin_port.PluginPortError, diagnostic) as caught:
            yield
        self.assertEqual(plugin_port.EXIT_USER_ERROR, caught.exception.exit_code)
        self.assertEqual([sentinel], list(output.iterdir()))
        self.assertEqual(before, sentinel.read_bytes())

    def test_codex_preflight_rejects_blocking_root_entries_with_legacy_overlay(self) -> None:
        for shape, diagnostic in (
            ("future-schema", r"unsupported Agent Plugin schema.*9\.0\.0"),
            ("directory", r"plugin\.json.*regular file"),
        ):
            market = self.root / shape / "market"
            source = self.write_legacy_codex_marketplace(market)
            if shape == "directory":
                (source / "plugin.json").mkdir()
            else:
                write(source / "plugin.json", json.dumps({
                    "$schema": "https://agent-plugins.org/schemas/9.0.0/plugin.schema.json",
                    "name": "preflight-probe",
                    "version": "1.0.0",
                    "description": "Future manifest fixture.",
                }))

            with self.subTest(shape=shape, operation="plugin"):
                out = self.root / shape / "plugin-output"
                with self.assert_rejects_overwrite(out, diagnostic):
                    plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=True)
            with self.subTest(shape=shape, operation="marketplace"):
                out = self.root / shape / "market-output"
                with self.assert_rejects_overwrite(out, diagnostic):
                    plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=True)
            with self.subTest(shape=shape, operation="validate"):
                with self.assertRaisesRegex(plugin_port.PluginPortError, diagnostic) as caught:
                    plugin_port.validate_plugin(source, "codex", external=False)
                self.assertEqual(plugin_port.EXIT_VALIDATION_FAILED, caught.exception.exit_code)

    def test_codex_legacy_plugin_accepts_an_unrelated_regular_root_json(self) -> None:
        source = self.write_legacy_codex_marketplace(self.root / "market")
        unrelated = source / "plugin.json"
        write(unrelated, '{"$schema":"https://example.test/unrelated.schema.json","name":"unrelated"}\n\n')
        original = unrelated.read_bytes()
        out = self.root / "converted"

        plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=False)

        self.assertEqual(original, (out / "plugin.json").read_bytes())
        self.assertEqual("preflight-probe", read_json(out / ".codex-plugin/plugin.json")["name"])
        self.assertTrue(plugin_port.validate_plugin(source, "codex", external=False).validation_summary["internal"]["passed"])
        self.assertTrue(plugin_port.validate_plugin(out, "codex", external=False).validation_summary["internal"]["passed"])

    def test_malformed_report_paths_reject_before_plugin_or_marketplace_overwrite(self) -> None:
        for shape, diagnostic in (
            ("state-file", r"\.plugin-portability.*must be a directory"),
            ("report-directory", r"report\.json.*must be a regular file"),
        ):
            market = self.root / shape / "market"
            source = self.write_legacy_codex_marketplace(market)
            state = source / ".plugin-portability"
            if shape == "state-file":
                write(state, "not a directory")
            else:
                (state / "report.json").mkdir(parents=True)

            with self.subTest(shape=shape, operation="plugin"):
                out = self.root / shape / "plugin-output"
                with self.assert_rejects_overwrite(out, diagnostic):
                    plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=True)
            with self.subTest(shape=shape, operation="marketplace"):
                out = self.root / shape / "market-output"
                with self.assert_rejects_overwrite(out, diagnostic):
                    plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=True)

    def test_regular_saved_reports_do_not_block_overwriting(self) -> None:
        market = self.root / "market"
        source = self.write_legacy_codex_marketplace(market)
        rel = ".plugin-portability/report.json"
        write(source / rel, '{"status":"prior source report"}\n')
        before = (source / rel).read_bytes()

        for label in ("plugin", "marketplace"):
            with self.subTest(operation=label):
                out = self.root / f"{label}-output"
                write(out / rel, '{"status":"prior output report"}\n')
                write(out / "before.txt", "replace this output\n")

                if label == "plugin":
                    plugin_port.convert_plugin(source, "codex", out, mode="strict", overwrite=True)
                    child = out
                else:
                    plugin_port.convert_marketplace(market, "codex", out, mode="strict", overwrite=True)
                    child = out / "plugins/preflight-probe"

                self.assertEqual("success", read_json(out / rel)["status"])
                self.assertEqual("success", read_json(child / rel)["status"])
                self.assertFalse((out / "before.txt").exists())
                self.assertEqual(before, (source / rel).read_bytes())


class PluginPortOutputOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="plugin-port-overlap-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def write_plugin(self, source: Path) -> None:
        write(source / ".claude-plugin/plugin.json", '{"name":"fixture","version":"1.0.0"}\n')
        write(source / "README.md", "Disposable source content.\n")

    def write_marketplace(self, market: Path, reference: str | None = "./plugins/fixture") -> Path:
        plugins = []
        if reference is not None:
            self.write_plugin(market / "plugins/fixture")
            plugins.append({"name": "fixture", "source": reference})
        manifest = market / ".claude-plugin/marketplace.json"
        write(manifest, json.dumps({"name": "fixture-market", "owner": {"name": "Fixture"}, "plugins": plugins}))
        return manifest

    def snapshot(self, scope: Path) -> dict[str, bytes | str | None]:
        return {path.relative_to(scope).as_posix(): str(path.readlink()) if path.is_symlink()
                else path.read_bytes() if path.is_file() else None for path in scope.rglob("*")}

    def symlink_inside_fixture(self, alias: Path, target: Path) -> None:
        self.assertTrue(alias.is_relative_to(self.root) and target.is_relative_to(self.root))
        try:
            alias.symlink_to(os.path.relpath(target, alias.parent), target_is_directory=target.is_dir())
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"fixture symlinks are not available: {error}")

    def run_conversion(self, command: str, source: Path, output: Path) -> subprocess.CompletedProcess[str]:
        # Even the old converter must be able to remove only this disposable fixture.
        for path in (source, output):
            self.assertIn(self.root, path.resolve().parents)
        env = {"HOME": str(self.root), "USERPROFILE": str(self.root), "CODEX_HOME": str(self.root / "codex"),
               "CLAUDE_CONFIG_DIR": str(self.root / "claude"), "PATH": os.defpath,
               "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        if "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        destination = ["--tmp", str(output)] if command == "roundtrip" else ["--out", str(output), "--overwrite"]
        return subprocess.run(
            [sys.executable, str(MODULE_PATH), command, str(source), "--to", "codex",
             *destination, "--summary", "json"],
            cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=15,
        )

    def assert_overlap_refused(self, scope: Path, command: str, source: Path, output: Path) -> None:
        before = self.snapshot(scope)
        result = self.run_conversion(command, source, output)
        outcome = f"CLI exited {result.returncode}: {result.stderr or result.stdout}"
        self.assertEqual(before, self.snapshot(scope), outcome)
        self.assertEqual(result.returncode, 2, outcome)
        self.assertEqual(result.stdout, "", outcome)
        self.assertNotIn("Traceback", result.stderr)
        self.assertRegex(result.stderr.lower(), r"output.*(?:overlap|source path|source tree|contains|inside)")

    def test_plugin_refuses_ancestor_and_canonical_alias(self) -> None:
        for spelling in ("direct", "symlink"):
            with self.subTest(spelling=spelling):
                scope = self.root / spelling
                target = scope / "source-parent"
                source = target / "plugin"
                self.write_plugin(source)
                write(target / "neighbor.txt", "Do not remove the plugin's neighbor.\n")
                output = target
                if spelling == "symlink":
                    output = scope / "alias"
                    self.symlink_inside_fixture(output, target)
                self.assert_overlap_refused(scope, "convert", source, output)

    def test_existing_ancestor_identity_catches_alias_with_missing_tail(self) -> None:
        original = self.root / "original"
        alias = self.root / "alias"
        other = self.root / "other"
        original.mkdir()
        other.mkdir()
        real_stat = plugin_port.overlap_stat

        def alias_stat(path: Path) -> os.stat_result | None:
            # Model a filesystem alias pathname that retains its spelling after resolve().
            return real_stat(original) if path == alias else real_stat(path)

        with patch.object(plugin_port, "overlap_stat", side_effect=alias_stat):
            self.assertTrue(plugin_port.path_is_within(alias / "not-created", original))
            self.assertFalse(plugin_port.path_is_within(other / "not-created", original))

    def test_roundtrip_refuses_either_hop_over_original_before_rendering(self) -> None:
        for host in ("codex", "claude"):
            with self.subTest(host=host):
                output = self.root / host
                source = output / f"fixture-{host}"
                self.write_plugin(source)
                write(output / "neighbor.txt", "Do not change existing staging contents.\n")
                self.assert_overlap_refused(output, "roundtrip", source, output)

    def test_marketplace_refuses_its_root_and_ancestor_even_with_empty_catalog(self) -> None:
        for spelling in ("same", "ancestor", "empty-ancestor"):
            with self.subTest(spelling=spelling):
                scope = self.root / spelling
                parent = scope / "source-parent"
                market = parent / "catalog"
                manifest = self.write_marketplace(market, None if spelling.startswith("empty") else "./plugins/fixture")
                output = market if spelling == "same" else parent
                write(output / "neighbor.txt", "Do not remove the marketplace's neighbor.\n")
                self.assert_overlap_refused(scope, "convert-marketplace", market if spelling == "same" else manifest, output)

    def test_marketplace_refuses_nested_output_over_local_source_or_manifest(self) -> None:
        for index, relative in enumerate(("plugins", "plugins/fixture/nested", ".claude-plugin")):
            with self.subTest(relative=relative):
                market = self.root / f"nested-{index}"
                self.write_marketplace(market)
                output = market / relative
                write(output / "neighbor.txt", "Keep the old directory contents.\n")
                self.assert_overlap_refused(market, "convert-marketplace", market, output)

    def test_marketplace_refuses_removing_a_local_reference_symlink(self) -> None:
        market = self.root / "market"
        self.write_marketplace(market, "./exports/alias")
        output = market / "exports"
        write(output / "neighbor.txt", "Keep the reference and its neighbor.\n")
        self.symlink_inside_fixture(output / "alias", market / "plugins/fixture")
        self.assert_overlap_refused(market, "convert-marketplace", market, output)

    def test_marketplace_refuses_removing_the_catalog_symlink_target(self) -> None:
        market = self.root / "market"
        manifest = self.write_marketplace(market)
        target = market / "catalog-data/catalog.json"
        target.parent.mkdir()
        manifest.rename(target)
        self.symlink_inside_fixture(manifest, target)
        self.assert_overlap_refused(market, "convert-marketplace", market, target.parent)

    def test_disjoint_existing_plugin_and_marketplace_outputs_can_still_be_replaced(self) -> None:
        source = self.root / "plugin"
        self.write_plugin(source)
        before = self.snapshot(source)
        output = self.root / "plugin-export"
        write(output / "old.txt", "Replace only this separate export.\n")
        result = self.run_conversion("convert", source, output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(read_json(output / ".codex-plugin/plugin.json")["name"], "fixture")
        self.assertFalse((output / "old.txt").exists())
        self.assertEqual(before, self.snapshot(source))

        market = self.root / "market"
        manifest = self.write_marketplace(market)
        before = self.snapshot(market)
        for output in (self.root / "market-export", market / ".local" / "exports"):
            with self.subTest(nested=output.is_relative_to(market)):
                write(output / "old.txt", "Replace only this separate export.\n")
                result = self.run_conversion("convert-marketplace", manifest, output)
                self.assertEqual(result.returncode, 0, result.stderr)
                target = read_json(output / ".agents/plugins/marketplace.json")
                self.assertEqual(target["plugins"][0]["source"]["path"], "./plugins/fixture")
                self.assertEqual((output / "plugins/fixture/README.md").read_bytes(), before["plugins/fixture/README.md"])
                self.assertFalse((output / "old.txt").exists())
                self.assertEqual(before, {path: value for path, value in self.snapshot(market).items()
                                          if path != ".local" and not path.startswith(".local/")})


class PluginPortReplacementTests(unittest.TestCase):
    commands = ("convert", "convert-marketplace")
    report_path = Path(".plugin-portability/report.json")

    def setUp(self) -> None:
        work = tempfile.TemporaryDirectory(prefix="plugin-port-replacement-")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()

    def fixture(self, command: str) -> tuple[Path, tuple[Path, ...]]:
        source = self.root / command / "source"
        children = (source / "plugins/first", source / "plugins/later") if command == "convert-marketplace" else (source,)
        for child in children:
            write(child / ".claude-plugin/plugin.json", json.dumps({"name": child.name, "version": "1.0.0"}))
            write(child / "README.md", "Previously exported bytes.\n")
        if command == "convert-marketplace":
            write(source / ".claude-plugin/marketplace.json", json.dumps({
                "name": "fixture-market", "owner": {"name": "Fixture"},
                "plugins": [{"name": child.name, "source": f"./plugins/{child.name}"} for child in children],
            }))
        return source, children

    def tree(self, scope: Path) -> dict[str, bytes | None]:
        return {path.relative_to(scope).as_posix(): path.read_bytes() if path.is_file() else None
                for path in scope.rglob("*")}

    def cli(self, command: str, source: Path, output: Path, *, overwrite=False, mode="strict") -> subprocess.CompletedProcess[str]:
        for path in (source, output):
            self.assertIn(self.root, path.resolve().parents)
        env = {"HOME": str(self.root), "USERPROFILE": str(self.root), "PATH": os.defpath,
               "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        if "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        return subprocess.run(
            [sys.executable, str(MODULE_PATH), command, str(source), "--to", "codex", "--out", str(output),
             "--mode", mode, "--summary", "json", *(["--overwrite"] if overwrite else [])],
            cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=15,
        )

    def add_unsupported_event(self, children: tuple[Path, ...]) -> None:
        write(children[0] / "README.md", "New bytes that must not replace the old export yet.\n")
        # This is a declarative event with no handler; the converter executes no hook.
        write(children[-1] / "hooks/hooks.json", '{"hooks":{"Notification":[]}}\n')

    def test_late_strict_failure_leaves_existing_export_and_unpublished_path_untouched(self) -> None:
        for command in self.commands:
            source, children = self.fixture(command)
            existing = source.with_name("previous export")
            initial = self.cli(command, source, existing)
            self.assertEqual(initial.returncode, 0, initial.stderr)
            self.assertTrue((existing / self.report_path).is_file())
            self.add_unsupported_event(children)

            for output in (existing, source.with_name("never published")):
                with self.subTest(command=command, destination=output.name):
                    before = self.tree(source.parent)
                    result = self.cli(command, source, output, overwrite=output == existing)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("Codex does not support Claude hook event Notification", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(before, self.tree(source.parent), "failed export altered the prior tree or left temporary output")

    def test_best_effort_replaces_only_when_requested_and_reports_published_paths(self) -> None:
        for command in self.commands:
            with self.subTest(command=command):
                source, children = self.fixture(command)
                output = source.with_name("valid export")
                first = self.cli(command, source, output)
                self.assertEqual(first.returncode, 0, first.stderr)
                self.add_unsupported_event(children)
                before = self.tree(source.parent)
                refused = self.cli(command, source, output, mode="best-effort")
                self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
                self.assertIn("output already exists", refused.stderr)
                self.assertEqual(before, self.tree(source.parent))

                replaced = self.cli(command, source, output, overwrite=True, mode="best-effort")
                self.assertEqual(replaced.returncode, 0, replaced.stderr)
                summary = json.loads(replaced.stdout)
                self.assertEqual(summary["output_root"], str(output))
                self.assertEqual(summary["support_level"], "best-effort-lossy")
                child_outputs = [output / "plugins" / child.name for child in children] if len(children) > 1 else [output]
                for published in {output, *child_outputs}:
                    saved = read_json(published / self.report_path)
                    self.assertEqual(saved["output_root"], str(published))
                    self.assertEqual(saved["status"], "success")
                last = read_json(child_outputs[-1] / self.report_path)
                self.assertIn("hooks.Notification", {item["path"] for item in last["unsupported"]})
                self.assertEqual((child_outputs[0] / "README.md").read_bytes(), (children[0] / "README.md").read_bytes())
                self.assertEqual({source, output}, set(source.parent.iterdir()))


class PluginPortPublishRecoveryTests(unittest.TestCase):
    def test_failed_promotion_restores_or_retains_exact_previous_output(self) -> None:
        for fail_restore in (False, True):
            with self.subTest(fail_restore=fail_restore), tempfile.TemporaryDirectory() as tmp:
                parent = Path(tmp).resolve()
                output = parent / "converted"
                original = b"the existing complete export\n"
                write(output / "old.txt", original.decode())
                actual_replace = os.replace
                real_backup = None

                def render(staging: Path) -> plugin_port.Report:
                    write(staging / "new.txt", "new export")
                    return plugin_port.Report(
                        source="claude", target="codex", source_root=str(parent / "source"),
                        output_root=str(output), mode="strict",
                    )

                def replace(origin: Path, destination: Path) -> None:
                    nonlocal real_backup
                    if origin == output:
                        real_backup = destination
                        actual_replace(origin, destination)
                    elif destination == output and origin == real_backup and not fail_restore:
                        actual_replace(origin, destination)
                    elif destination == output:
                        raise PermissionError("injected restore failure" if origin == real_backup else "injected promotion failure")
                    else:
                        self.fail(f"unexpected move: {origin} to {destination}")

                with patch.object(plugin_port.os, "replace", side_effect=replace):
                    with self.assertRaisesRegex(plugin_port.PluginPortError, "injected promotion failure") as rejected:
                        plugin_port.publish_export(output, overwrite=True, render=render)

                self.assertIsNotNone(real_backup)
                self.assertFalse((output / "new.txt").exists())
                if fail_restore:
                    self.assertIn(str(real_backup), str(rejected.exception))
                    self.assertIn("injected restore failure", str(rejected.exception))
                    self.assertFalse(output.exists())
                    self.assertEqual((real_backup / "old.txt").read_bytes(), original)
                else:
                    self.assertEqual((output / "old.txt").read_bytes(), original)
                    self.assertEqual(list(parent.iterdir()), [output])


class DualHostRootPreservationTest(unittest.TestCase):
    def test_dual_host_fallback_survives_both_directions(self) -> None:
        from plugin_port import DUAL_HOST_ROOT, recursive_replace

        command = 'python3 "%s/hooks/scripts/scope_guard.py"' % DUAL_HOST_ROOT
        for replacements in (
            {"${CLAUDE_PLUGIN_ROOT}": "${PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT": "$PLUGIN_ROOT"},
            {"${PLUGIN_ROOT}": "${CLAUDE_PLUGIN_ROOT}", "$PLUGIN_ROOT": "${CLAUDE_PLUGIN_ROOT}"},
        ):
            self.assertEqual(command, recursive_replace(command, replacements))
        # Plain single-host references still rewrite.
        self.assertEqual(
            "${PLUGIN_ROOT}/x",
            recursive_replace("${CLAUDE_PLUGIN_ROOT}/x", {"${CLAUDE_PLUGIN_ROOT}": "${PLUGIN_ROOT}"}),
        )

if __name__ == "__main__":
    unittest.main()

