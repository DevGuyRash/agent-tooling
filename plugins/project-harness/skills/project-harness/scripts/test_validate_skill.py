#!/usr/bin/env python3
"""Check the documented skill validator CLI against real skill directories."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().with_name("validate_skill.py")
SKILL_ROOT = SCRIPT.parent.parent


class ValidateSkill(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def fixture(self, directory, name):
        skill = self.root / directory
        skill.mkdir()
        (skill / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: Exercises the skill validator.\n---\n\nFixture skill.\n",
            encoding="utf-8",
        )
        return skill

    def assert_validity(self, skill, expected, name=None, *, error_fragment="name"):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), str(skill)],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=20,
        )
        detail = (proc.stdout, proc.stderr)
        self.assertEqual(proc.returncode, 0 if expected else 1, detail)
        report = json.loads(proc.stdout)
        self.assertIs(report["valid"], expected, detail)
        if name is not None:
            self.assertEqual(report["name"], name)
        if expected:
            self.assertEqual(report["errors"], [])
        else:
            self.assertTrue(any(error_fragment in error.lower() for error in report["errors"]), report)

    def test_shipped_skill_validates(self):
        copied = self.root / "project-harness"
        # The validator compiles scripts; never point it at the original package.
        shutil.copytree(SKILL_ROOT, copied, ignore=shutil.ignore_patterns("__pycache__"))
        self.assert_validity(copied, True, "project-harness")

    def test_quoted_script_path_must_resolve(self):
        skill = self.fixture("quoted", "quoted")
        command = 'python "<skills-file-root>/scripts/build.py"'
        with (skill / "SKILL.md").open("a", encoding="utf-8") as entry:
            entry.write(f"\n```bash\n{command}\n```\n")
        scripts = skill / "scripts"
        scripts.mkdir()
        self.assert_validity(skill, False, error_fragment="missing referenced path: <skills-file-root>/scripts/build.py")
        (scripts / "build.py").write_text("print('built')\n", encoding="utf-8")
        self.assert_validity(skill, True)

    def test_matching_lowercase_names_and_length_boundaries(self):
        for name in ("a", "hello-world-7", "a" * 62 + "-1"):
            with self.subTest(name=name):
                self.assert_validity(self.fixture(name, name), True, name)

    def test_title_case_display_name_and_mismatched_directory_are_invalid(self):
        for directory, name in (
            ("project-harness", "Project Harness"),
            ("some-other-skill", "project-harness"),
        ):
            with self.subTest(directory=directory, name=name):
                self.assert_validity(self.fixture(directory, name), False, name)

    def test_invalid_names_even_when_matching_the_directory(self):
        for name in ("-leading", "trailing-", "two--hyphens", "with_underscore", "a" * 65):
            with self.subTest(name=name):
                self.assert_validity(self.fixture(name, name), False, name)

    def test_empty_name_is_invalid(self):
        self.assert_validity(self.fixture("empty-name", ""), False)


if __name__ == "__main__":
    unittest.main()
