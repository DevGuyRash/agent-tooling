from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from codecs import BOM_UTF8
from contextlib import redirect_stdout
from errno import EACCES
from io import StringIO
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "lint_dynamic_form_yaml.py"
SPEC = importlib.util.spec_from_file_location("lint_dynamic_form_yaml", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"failed to load script module from {SCRIPT}")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LintDynamicFormYamlTests(unittest.TestCase):
    def lint_cli(
        self, value: str | bytes, *, strict: bool = True
    ) -> subprocess.CompletedProcess[str]:
        with TemporaryDirectory() as directory:
            match_file = Path(directory) / "match.yml"
            payload = value.encode("utf-8") if isinstance(value, str) else value
            match_file.write_bytes(payload)
            command = [sys.executable, str(SCRIPT), str(match_file)]
            if strict:
                command.append("--strict")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(match_file.read_bytes(), payload)
            self.assertEqual(list(Path(directory).iterdir()), [match_file])
            return result

    def test_strict_cli_validates_each_match_with_or_without_utf8_bom(self):
        match = """  - trigger: ":café"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_PROVIDER=demo
"""
        valid = "matches:\n" + match + match.replace(":café", ":sibling")
        invalid = valid.replace("            - ESPANSO_FORM_PROVIDER=demo\n", "", 1)
        for line_end in ("\n", "\r\n"):
            for prefix in (b"", BOM_UTF8):
                for text, status in ((valid, 0), (invalid, 1)):
                    with self.subTest(line_end=line_end, bom=bool(prefix), status=status):
                        result = self.lint_cli(prefix + text.replace("\n", line_end).encode("utf-8"))
                        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                        self.assertEqual(result.stderr, "")
                        self.assertTrue(result.stdout.startswith("FAIL " if status else "OK "))
                        expected = (
                            ["  - layout_generator args block 1 missing required keys: "
                             "ESPANSO_FORM_PROVIDER="]
                            if status else []
                        )
                        self.assertEqual(result.stdout.splitlines()[1:], expected)

    def test_cli_still_rejects_invalid_utf8(self):
        for prefix in (b"", BOM_UTF8):
            with self.subTest(bom=bool(prefix)):
                result = self.lint_cli(prefix + b'matches:\n  - trigger: "\xff"\n')
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stderr, "")
                fail, reason = result.stdout.splitlines()
                self.assertTrue(fail.startswith("FAIL ") and fail.endswith("match.yml"))
                self.assertTrue(reason.startswith("  - unable to read UTF-8 YAML: "))
                self.assertIn("invalid start byte", reason)

    def test_cli_continues_after_bad_encoding_in_paths_and_directory(self):
        valid = (ROOT / "references" / "example-dynamic-form.yml").read_bytes()
        provider = b"            - ESPANSO_FORM_PROVIDER={{form1.provider}}\n"
        self.assertIn(provider, valid)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            unreadable, good, invalid = (
                root / name for name in ("01-encoding.yml", "02-valid.yml", "03-invalid.yaml")
            )
            files = {
                unreadable: BOM_UTF8 + b"matches:\r\n#\xff\r\n",
                good: valid,
                invalid: valid.replace(provider, b""),
            }
            for path, payload in files.items():
                path.write_bytes(payload)

            for flags in ([], ["--strict"]):
                for paths in ([str(path) for path in files], [directory]):
                    with self.subTest(flags=flags, paths=paths):
                        result = subprocess.run(
                            [sys.executable, str(SCRIPT), *flags, *paths],
                            capture_output=True,
                            text=True,
                            timeout=8,
                        )
                        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                        self.assertEqual(result.stderr, "")
                        fail, reason, *rest = result.stdout.splitlines()
                        self.assertEqual(fail, f"FAIL {unreadable}")
                        self.assertIn("invalid start byte", reason)
                        self.assertEqual(
                            rest,
                            [
                                f"OK   {good}",
                                f"FAIL {invalid}",
                                "  - layout_generator args block 1 missing required keys: "
                                "ESPANSO_FORM_PROVIDER=",
                            ],
                        )
                        self.assertEqual({path: path.read_bytes() for path in root.iterdir()}, files)

    def test_cli_reports_missing_explicit_yaml_and_keeps_linting_siblings(self):
        valid = (ROOT / "references" / "example-dynamic-form.yml").read_bytes()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pack = root / "enabled matches"
            pack.mkdir()
            good = pack / "clock.yml"
            good.write_bytes(valid)
            for strict_flags in ([], ["--strict"]):
                for suffix in (".yml", ".yaml"):
                    missing = root / f"missing deploy{suffix}"
                    for paths, expected_headers in (
                        ([good, missing], [f"OK   {good}", f"FAIL {missing}"]),
                        ([missing, good], [f"FAIL {missing}", f"OK   {good}"]),
                        ([missing, pack], [f"FAIL {missing}", f"OK   {good}"]),
                    ):
                        with self.subTest(flags=strict_flags, paths=paths):
                            result = subprocess.run(
                                [sys.executable, str(SCRIPT), *strict_flags, *map(str, paths)],
                                capture_output=True,
                                text=True,
                                timeout=8,
                            )
                            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                            self.assertEqual(result.stderr, "")
                            lines = result.stdout.splitlines()
                            headings = [line for line in lines if not line.startswith("  - ")]
                            self.assertEqual(headings, expected_headers)
                            self.assertEqual(len(lines), 3)
                            fail_index = lines.index(f"FAIL {missing}")
                            self.assertTrue(lines[fail_index + 1].startswith(
                                "  - unable to read UTF-8 YAML: "
                            ))
                            self.assertEqual(list(root.iterdir()), [pack])
                            self.assertEqual(list(pack.iterdir()), [good])
                            self.assertEqual(good.read_bytes(), valid)

    def test_cli_names_missing_yaml_only_and_keeps_non_yaml_discovery_policy(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            missing = root / "missing.yaml"
            non_yaml = root / "notes.txt"
            non_yaml.write_text("not a match file\n", encoding="utf-8")
            for strict_flags in ([], ["--strict"]):
                for path, expected in (
                    (missing, f"FAIL {missing}"),
                    (non_yaml, "FAIL no YAML files found"),
                ):
                    with self.subTest(flags=strict_flags, path=path):
                        result = subprocess.run(
                            [sys.executable, str(SCRIPT), *strict_flags, str(path)],
                            capture_output=True,
                            text=True,
                            timeout=8,
                        )
                        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                        self.assertEqual(result.stderr, "")
                        self.assertEqual(result.stdout.splitlines()[0], expected)
                        self.assertFalse(missing.exists())
                        self.assertEqual(non_yaml.read_text(encoding="utf-8"), "not a match file\n")

    def test_main_continues_after_file_read_oserror(self):
        # Simulate a read failure after discovery, even where mode bits do not deny reads.
        read_text = Path.read_text
        valid = (ROOT / "references" / "example-dynamic-form.yml").read_bytes()
        with TemporaryDirectory() as directory:
            denied, good = (Path(directory) / name for name in ("denied.yml", "valid.yml"))
            for path in (denied, good):
                path.write_bytes(valid)

            def fail_selected_read(path, **kwargs):
                if path == denied:
                    raise PermissionError(EACCES, "simulated file read refusal", str(path))
                return read_text(path, **kwargs)

            output = StringIO()
            with (
                patch.object(sys, "argv", [str(SCRIPT), str(denied), str(good)]),
                patch.object(Path, "read_text", fail_selected_read),
                redirect_stdout(output),
            ):
                self.assertEqual(MODULE.main(), 1)

            fail, reason, ok = output.getvalue().splitlines()
            self.assertEqual(fail, f"FAIL {denied}")
            self.assertIn("simulated file read refusal", reason)
            self.assertEqual(ok, f"OK   {good}")
            self.assertEqual({path: path.read_bytes() for path in (denied, good)}, {
                denied: valid,
                good: valid,
            })

    def test_strict_cli_accepts_documented_minimal_form(self):
        examples = (ROOT / "references" / "examples.md").read_text(encoding="utf-8")
        minimal = examples.split("## Example A: Minimal dynamic provider", 1)[1]
        text = minimal.split("```yaml\n", 1)[1].split("```", 1)[0]
        result = self.lint_cli(text)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.startswith("OK "), result.stdout)

    def test_strict_cli_accepts_scaffolds_with_or_without_optional_fields(self):
        scaffold = ROOT / "scripts" / "scaffold_dynamic_form.py"
        for field_flags in ([], ["--fields", "display_mode"]):
            with self.subTest(field_flags=field_flags):
                generated = subprocess.run(
                    [
                        sys.executable, str(scaffold), "--provider", "fixture-clock",
                        "--format", "yaml", *field_flags,
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                _, header, args = generated.stdout.partition("# layout_generator args\n")
                self.assertTrue(header, generated.stdout)
                self.assertEqual("ESPANSO_FORM_FIELD_" in args, bool(field_flags))
                text = (
                    "vars:\n"
                    "- name: layout_generator\n"
                    "  type: script\n"
                    "  params:\n"
                    "    args:\n"
                    + indent(args, "    ")
                )
                result = self.lint_cli(text)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(result.stdout.startswith("OK "), result.stdout)

                invalid = "".join(
                    line for line in text.splitlines(keepends=True)
                    if "ESPANSO_FORM_PROVIDER=" not in line
                )
                result = self.lint_cli(invalid)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("missing required keys: ESPANSO_FORM_PROVIDER=", result.stdout)

    def test_strict_cli_still_fails_on_status_text(self):
        text = """
matches:
  - trigger: ":fixture-clock"
    replace: Copied to clipboard
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_PROVIDER=fixture-clock
"""
        for prefix in (b"", BOM_UTF8):
            for strict in (False, True):
                with self.subTest(bom=bool(prefix), strict=strict):
                    result = self.lint_cli(prefix + text.encode("utf-8"), strict=strict)
                    self.assertEqual(result.returncode, int(strict), result.stdout + result.stderr)
                    self.assertTrue(result.stdout.startswith("WARN "))
                    self.assertIn(
                        "status-text pattern detected: Copied to clipboard", result.stdout
                    )

    def test_lint_text_accepts_real_contract_args(self):
        text = """
matches:
  - trigger: ":x"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_PROVIDER=demo
            - ESPANSO_FORM_FIELD_input_mode=text
"""
        errors, warnings = MODULE.lint_text(text)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_lint_text_accepts_indentless_args(self):
        text = """
vars:
- name: layout_generator
  type: script
  params:
    args:
    - ESPANSO_FORM_OPERATION=layout
    # This comment does not end the list.
    - ESPANSO_FORM_PROVIDER=demo
    - ESPANSO_FORM_FIELD_input_mode=text
"""
        self.assertEqual(MODULE.lint_text(text), ([], []))
        anchored = text.replace("params:", "params: &params # generator settings").replace(
            "args:", "args: &args"
        )
        self.assertEqual(MODULE.lint_text(anchored), ([], []))

    def test_lint_text_does_not_treat_a_nested_sample_as_another_generator(self):
        text = """
vars:
- name: layout_generator
  type: script
  params:
    args:
      - ESPANSO_FORM_OPERATION=layout
      - ESPANSO_FORM_PROVIDER=demo
      - ESPANSO_FORM_FIELD_input_mode=text
      - |
        - name: layout_generator
"""
        self.assertEqual(MODULE.lint_text(text), ([], []))

    def test_lint_text_does_not_borrow_keys_from_a_sibling_list(self):
        text = """
vars:
- name: layout_generator
  type: script
  params:
    args:
      - ESPANSO_FORM_OPERATION=layout
      - ESPANSO_FORM_FIELD_input_mode=text
  depends_on:
      - ESPANSO_FORM_PROVIDER=not_an_argument
"""
        errors, warnings = MODULE.lint_text(text)
        self.assertEqual(
            errors,
            ["layout_generator args block 1 missing required keys: ESPANSO_FORM_PROVIDER="],
        )
        self.assertEqual(warnings, [])

    def test_lint_text_does_not_borrow_keys_from_nested_args_or_dash_led_keys(self):
        for before_args, after_args in (
            ("", "    -ESPANSO_FORM_PROVIDER=demo: unrelated\n"),
            ("", "    other_settings:\n      args:\n      - ESPANSO_FORM_PROVIDER=demo\n"),
            ("    other_settings:\n      args:\n      - ESPANSO_FORM_PROVIDER=demo\n", ""),
        ):
            with self.subTest(before_args=before_args, after_args=after_args):
                text = (
                    "vars:\n"
                    "- name: layout_generator\n"
                    "  type: script\n"
                    "  params:\n"
                    + before_args
                    + "    args:\n"
                    "      - ESPANSO_FORM_OPERATION=layout\n"
                    "      - ESPANSO_FORM_FIELD_input_mode=text\n"
                    + after_args
                )
                errors, warnings = MODULE.lint_text(text)
                self.assertEqual(
                    errors,
                    ["layout_generator args block 1 missing required keys: ESPANSO_FORM_PROVIDER="],
                )
                self.assertEqual(warnings, [])

    def test_lint_text_rejects_comment_only_required_keys(self):
        text = """
# - ESPANSO_FORM_OPERATION=layout
# - ESPANSO_FORM_PROVIDER=demo
matches:
  - trigger: ":x"
"""
        errors, warnings = MODULE.lint_text(text)
        self.assertTrue(errors)
        self.assertIn("ESPANSO_FORM_OPERATION=", errors[0])
        self.assertIn("ESPANSO_FORM_PROVIDER=", errors[0])
        self.assertEqual(warnings, [])

    def test_lint_text_accepts_quoted_contract_args(self):
        text = """
matches:
  - trigger: ":x"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - "ESPANSO_FORM_OPERATION=layout"
            - 'ESPANSO_FORM_PROVIDER=demo'
            - "ESPANSO_FORM_FIELD_input_mode=text"
"""
        errors, warnings = MODULE.lint_text(text)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_lint_text_rejects_missing_required_key_in_one_of_multiple_blocks(self):
        text = """
matches:
  - trigger: ":ok"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_PROVIDER=demo
            - ESPANSO_FORM_FIELD_input_mode=text

  - trigger: ":bad"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_FIELD_input_mode=text
"""
        errors, warnings = MODULE.lint_text(text)
        self.assertTrue(errors)
        self.assertIn("layout_generator args block 2", errors[0])
        self.assertIn("ESPANSO_FORM_PROVIDER=", errors[0])
        self.assertEqual(warnings, [])


    def test_lint_text_validates_each_generator_in_any_mapping_key_order(self):
        prefix = """
matches:
  - trigger: ":ok"
    replace: "{{layout_generator}}"
    vars:
      - name: layout_generator
        type: script
        params:
          args:
            - espanso_env
            - ESPANSO_FORM_OPERATION=layout
            - ESPANSO_FORM_PROVIDER=first
            - ESPANSO_FORM_FIELD_input_mode=text
            - layout_generator
  - trigger: ":second"
    replace: "{{layout_generator}}"
    vars:
"""
        entries = {
            "name": '"name": "layout_generator" # Generator output',
            "type": "type: script",
            "params": (
                "params: &second_params\n"
                "  args: &second_args\n"
                "  - espanso_env\n"
                "  - ESPANSO_FORM_OPERATION=layout\n"
                "  - ESPANSO_FORM_PROVIDER=second\n"
                "  - ESPANSO_FORM_FIELD_input_mode=text\n"
                "  - layout_generator"
            ),
        }
        for order in permutations(entries):
            lines = "\n".join(entries[key] for key in order).splitlines()
            valid = prefix + f"      - {lines[0]}\n" + "".join(
                f"        {line}\n" for line in lines[1:]
            )
            invalid = valid.replace("          - ESPANSO_FORM_PROVIDER=second\n", "")
            with self.subTest(order=order, missing_provider=False):
                self.assertEqual(MODULE.lint_text(valid), ([], []))
            with self.subTest(order=order, missing_provider=True):
                self.assertEqual(
                    MODULE.lint_text(invalid),
                    (
                        ["layout_generator args block 2 missing required keys: ESPANSO_FORM_PROVIDER="],
                        [],
                    ),
                )

    def test_lint_text_reordered_generator_does_not_borrow_from_another_variable(self):
        text = """
vars:
- inject_vars: true
  type: script
  params:
    args:
    - ESPANSO_FORM_OPERATION=layout
    - ESPANSO_FORM_FIELD_input_mode=text
    - |
      - name: layout_generator
  name: layout_generator
- name: independent_script
  type: script
  params:
    args:
    - ESPANSO_FORM_PROVIDER=not_an_argument
"""
        self.assertEqual(
            MODULE.lint_text(text),
            (
                ["layout_generator args block 1 missing required keys: ESPANSO_FORM_PROVIDER="],
                [],
            ),
        )

    def test_lint_text_ignores_generator_like_data_outside_vars_entries(self):
        actual_generator = """
matches:
- trigger: ':real'
  vars:
  - name: layout_generator
    type: script
    params:
      args:
      - ESPANSO_FORM_OPERATION=layout
      - ESPANSO_FORM_PROVIDER=demo
      - ESPANSO_FORM_FIELD_input=text
"""
        displayed_example = """- type: script
  name: layout_generator
  params:
    args:
    - ESPANSO_FORM_OPERATION=layout
    - ESPANSO_FORM_FIELD_example=text
"""
        unrelated_match = "- trigger: ':sample'\n"
        unrelated_var = (
            unrelated_match
            + "  vars:\n"
            "  - name: independent_script\n"
            "    type: script\n"
            "    params:\n"
        )
        cases = {
            "replacement text": (
                unrelated_match + "  replace: |\n    A text-only sample:\n"
                + indent(displayed_example, "    ")
            ),
            "folded replacement text": (
                unrelated_match + "  replace: >-\n" + indent(displayed_example, "    ")
            ),
            "multiline argument": (
                unrelated_var + "      args:\n      - |\n"
                + indent(displayed_example, "        ")
            ),
            "preview sequence": (
                unrelated_var + "      args:\n      - echo\n      preview:\n"
                + indent(displayed_example, "      ")
            ),
            "nested vars": (
                unrelated_var + "      args:\n      - echo\n      preview:\n        vars:\n"
                + indent(displayed_example, "        ")
            ),
        }
        for case, snippet in cases.items():
            with self.subTest(case=case):
                self.assertEqual(MODULE.lint_text(actual_generator + snippet), ([], []))

    def test_lint_text_handles_inline_vars_first_key_and_global_vars(self):
        generator = """- type: script
  params:
    args:
    - ESPANSO_FORM_OPERATION=layout
    - ESPANSO_FORM_FIELD_input=text
  name: layout_generator
"""
        cases = {
            "vars first in match": (
                "matches:\n- vars:\n" + indent(generator, "  ") + "  trigger: ':x'\n"
            ),
            "anchored match and variable": (
                "matches: &matches\n"
                "- &match\n"
                "  vars: &variables\n"
                "  - &generator # Script configuration\n"
                + indent("  " + generator[2:], "  ")
                + "  trigger: ':x'\n"
            ),
            "global vars": "global_vars:\n" + indent(generator, "  "),
            "bare var sequence snippet": generator,
            "bare var sequence after document marker": "--- # Snippet\n" + generator,
        }
        for case, text in cases.items():
            with self.subTest(case=case):
                self.assertEqual(
                    MODULE.lint_text(text),
                    (
                        ["layout_generator args block 1 missing required keys: ESPANSO_FORM_PROVIDER="],
                        [],
                    ),
                )

    def test_lint_text_keeps_fallback_for_loose_args_snippets(self):
        text = """
args:
- ESPANSO_FORM_OPERATION=layout
- ESPANSO_FORM_PROVIDER=demo
- ESPANSO_FORM_FIELD_input_mode=text
"""
        self.assertEqual(MODULE.lint_text(text), ([], []))
        self.assertEqual(
            MODULE.lint_text(text.replace("- ESPANSO_FORM_PROVIDER=demo", "")),
            (["missing required keys: ESPANSO_FORM_PROVIDER="], []),
        )


if __name__ == "__main__":
    unittest.main()
