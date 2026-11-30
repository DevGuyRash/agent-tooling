from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "lint_dynamic_form_yaml.py"
SPEC = importlib.util.spec_from_file_location("lint_dynamic_form_yaml", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"failed to load script module from {SCRIPT}")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class LintDynamicFormYamlTests(unittest.TestCase):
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
        self.assertIn("no ESPANSO_FORM_FIELD_<name> keys found", warnings)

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


if __name__ == "__main__":
    unittest.main()
