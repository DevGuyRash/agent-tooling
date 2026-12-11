from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "scaffold_dynamic_form.py"
LINTER = ROOT / "scripts" / "lint_dynamic_form_yaml.py"
YAML_HEADING = "=== YAML scaffold ===\n"
SPEC = importlib.util.spec_from_file_location("scaffold_dynamic_form", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"failed to load script module from {SCRIPT}")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class NormalizeFieldsTests(unittest.TestCase):
    def test_allows_rust_safe_field_names_for_provider_scaffold(self):
        fields = MODULE.normalize_fields(
            "secret,input_mode,_private", rust_identifiers=True
        )
        self.assertEqual(fields, ["secret", "input_mode", "_private"])

    def test_rejects_leading_digit_for_provider_scaffold(self):
        with self.assertRaisesRegex(ValueError, "provider scaffold requires a Rust-safe identifier"):
            MODULE.normalize_fields("1bad", rust_identifiers=True)

    def test_rejects_rust_keyword_for_provider_scaffold(self):
        with self.assertRaisesRegex(ValueError, "provider scaffold requires a Rust-safe identifier"):
            MODULE.normalize_fields("match", rust_identifiers=True)


class ScaffoldCliTests(unittest.TestCase):
    def run_read_only(
        self, directory: Path, script: Path, *args: str, expected_error: str | None = None
    ) -> str:
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in directory.iterdir()}
        result = subprocess.run(
            [sys.executable, str(script), *args],
            cwd=directory,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            encoding="utf-8",
            capture_output=True,
        )
        self.assertEqual(
            {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in directory.iterdir()},
            before,
        )
        if expected_error is None:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stderr, "")
        else:
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn(expected_error, result.stderr)
        return result.stdout

    def test_cli_ordinary_yaml_output_is_unchanged(self):
        expected = """=== YAML scaffold ===
# layout_generator args
  - "%CONFIG%/tools/rust/bin/espanso_env"
  - ESPANSO_FORM_OPERATION=layout
  - ESPANSO_FORM_PROVIDER=layout-demo
  - ESPANSO_FORM_FIELD_title={{form1.title}}
  - ESPANSO_FORM_FIELD_input_mode={{form1.input_mode}}
  - "%CONFIG%/tools/rust/bin/<layout-generator>"

"""
        with TemporaryDirectory() as directory:
            result = self.run_read_only(
                Path(directory), SCRIPT, "--provider", "layout-demo",
                "--fields", "title,input_mode", "--format", "yaml",
            )
        self.assertEqual(result, expected)

    def test_cli_rendered_yaml_preserves_argv_as_strings(self):
        cases = (
            ("layout", "réponse-東京", "all"),
            ("layout", "révision#2", "all"),
            ("layout", "révision #2", "all"),
            ("layout", "révision: brouillon", "all"),
            ("layout: preview #2", 'révision "locale" \\ 東京 📝 ', "yaml"),
            ("layout\tpreview\nnext", "réponse\x85suite\u2028fin", "yaml"),
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / "layout.yml"
            fixture.write_text("# neighboring bytes must survive generation\n", encoding="utf-8")
            for operation, provider, mode in cases:
                with self.subTest(operation=operation, provider=provider):
                    result = self.run_read_only(
                        root, SCRIPT, "--operation", operation, "--provider", provider,
                        "--fields", "title", "--format", mode,
                    )
                    self.assertTrue(result.startswith(YAML_HEADING))
                    fragment = result[len(YAML_HEADING):].split("=== Provider scaffold ===\n", 1)[0]
                    if mode == "all":
                        self.assertIn(f'"{provider}" => {{', result)
                    # Copy the scaffold into the real layout_generator args shape.
                    document = (
                        "vars:\n- name: layout_generator\n  params:\n    args:\n"
                        + "\n".join("    " + line if line else "" for line in fragment.split("\n"))
                    )
                    expected = [
                        "%CONFIG%/tools/rust/bin/espanso_env",
                        f"ESPANSO_FORM_OPERATION={operation}",
                        f"ESPANSO_FORM_PROVIDER={provider}",
                        "ESPANSO_FORM_FIELD_title={{form1.title}}",
                        "%CONFIG%/tools/rust/bin/<layout-generator>",
                    ]
                    for line_end in ("\n", "\r\n"):
                        data = document.replace("\n", line_end).encode("utf-8")
                        self.assertEqual(yaml.safe_load(data)["vars"][0]["params"]["args"], expected)
                        fixture.write_bytes(data)
                        lint_result = self.run_read_only(root, LINTER, str(fixture), "--strict")
                        self.assertTrue(lint_result.startswith("OK "), lint_result)

    def test_cli_provider_arms_preserve_literal_characters(self):
        cases = (
            ("layout-demo", '"layout-demo"'),
            ("révision #2", '"révision #2"'),
            ("東京 📝 café", '"東京 📝 café"'),
            ("", '""'),
            ('révision "locale"', r'"révision \"locale\""'),
            (r"C:\notes\title", r'"C:\\notes\\title"'),
            ("line\r\nnext\ttitle", r'"line\r\nnext\ttitle"'),
            ("before\x0c\u0085\u2028\ufeffafter", r'"before\u{c}\u{85}\u{2028}\u{feff}after"'),
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "layout.yml").write_bytes(b"# unrelated synthetic file\n")
            for provider, literal in cases:
                for mode in ("provider", "all"):
                    with self.subTest(provider=provider, mode=mode):
                        result = self.run_read_only(
                            root, SCRIPT, "--provider", provider,
                            "--fields", "title", "--format", mode,
                        )
                        _, heading, dispatch = result.partition("=== Provider scaffold ===\n")
                        self.assertTrue(heading, result)
                        self.assertEqual(
                            dispatch.split("\n")[:3],
                            [
                                "# Provider-dispatch pseudocode",
                                "match request.provider.as_str() {",
                                f"    {literal} => {{",
                            ],
                        )
                        self.assertIn('let title = request.field("title").unwrap_or("");', dispatch)

    def test_cli_provider_bindings_do_not_shadow_scaffold_names_or_user_fields(self):
        fields_and_bindings = (
            ("gen", "field_gen_"),
            ("field_gen", "field_gen"),
            ("request", "field_request__"),
            ("field_request", "field_request"),
            ("field_request_", "field_request_"),
            ("emit_layout", "field_emit_layout"),
            ("layout", "field_layout_"),
            ("field_layout", "field_layout"),
            ("title", "title"),
        )
        fields = ",".join(field for field, _ in fields_and_bindings)
        prefix = ("--provider", "layout-demo", "--fields", fields, "--format")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "layout.yml").write_bytes(b"# unrelated synthetic file\n")
            yaml_only = self.run_read_only(root, SCRIPT, *prefix, "yaml")
            arguments = yaml.safe_load(yaml_only.removeprefix(YAML_HEADING))
            self.assertEqual(
                arguments[3:-1],
                [
                    f"ESPANSO_FORM_FIELD_{field}={{{{form1.{field}}}}}"
                    for field, _ in fields_and_bindings
                ],
            )

            for mode in ("provider", "all"):
                with self.subTest(mode=mode):
                    result = self.run_read_only(root, SCRIPT, *prefix, mode)
                    yaml_part, heading, dispatch = result.partition("=== Provider scaffold ===\n")
                    self.assertTrue(heading)
                    self.assertEqual(yaml_part, yaml_only if mode == "all" else "")
                    self.assertEqual(
                        [line for line in dispatch.splitlines() if " = request.field(" in line],
                        [
                            f'    let {binding} = request.field("{field}").unwrap_or("");'
                            for field, binding in fields_and_bindings
                        ],
                    )
                    self.assertEqual(dispatch.count("let layout = "), 1)

    def test_cli_repeated_fields_match_first_occurrence_order_in_every_format(self):
        cases = (
            ("title,title", "title"),
            ("title,Title", "title"),
            (
                " Zeta, title, ZETA, _private, title , ,Input_MODE,input_mode",
                "zeta,title,_private,input_mode",
            ),
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "layout.yml").write_bytes(b"# unrelated synthetic file\n")
            for mode in ("yaml", "provider", "all"):
                for repeated, unique in cases:
                    with self.subTest(mode=mode, fields=repeated):
                        prefix = ("--provider", "layout-demo", "--format", mode, "--fields")
                        expected = self.run_read_only(root, SCRIPT, *prefix, unique)
                        actual = self.run_read_only(root, SCRIPT, *prefix, repeated)
                        self.assertEqual(actual, expected)

    def test_cli_repeated_fields_keep_existing_name_validation(self):
        cases = (
            (
                "title,Title,bad-name,bad-name",
                "invalid field name 'bad-name'",
                ("yaml", "provider", "all"),
            ),
            ("title,Title,1bad,1BAD", "requires a Rust-safe identifier", ("provider", "all")),
            ("title,Title,match,MATCH", "requires a Rust-safe identifier", ("provider", "all")),
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for fields, error, modes in cases:
                for mode in modes:
                    with self.subTest(mode=mode, fields=fields):
                        self.run_read_only(
                            root, SCRIPT, "--provider", "layout-demo", "--format", mode,
                            "--fields", fields, expected_error=error,
                        )

            prefix = ("--provider", "layout-demo", "--format", "yaml", "--fields")
            self.assertEqual(
                self.run_read_only(root, SCRIPT, *prefix, "title,Title,1bad,1BAD,match,MATCH"),
                self.run_read_only(root, SCRIPT, *prefix, "title,1bad,match"),
            )


if __name__ == "__main__":
    unittest.main()
