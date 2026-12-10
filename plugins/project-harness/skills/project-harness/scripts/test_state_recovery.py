#!/usr/bin/env python3
"""State recovery and persisted selections through the real CLI."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name('project_harness.py')
spec = importlib.util.spec_from_file_location('harness', SCRIPT)
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


class StateRecovery(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / 'package.json').write_text('{"name":"fixture"}')
        self.state = self.repo / '.local/harness/state.json'
        self.state.parent.mkdir(parents=True)

    def cli(self, command='update'):
        result = subprocess.run([sys.executable, str(SCRIPT), command, str(self.repo), '--ci-mode', 'none'],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_invalid_shape_recovers_and_preserves_every_original(self):
        invalid = [[], None, 3, 'text', {'selected': None}, {'selected': []}, {'selected': 'text'}]
        old_backup = self.state.with_name('state.json.corrupt')
        old_backup.write_bytes(b'prior recovery evidence')
        (self.repo / 'justfile').write_text('# custom user task\n')
        for index, value in enumerate(invalid, 1):
            raw = json.dumps(value).encode()
            self.state.write_bytes(raw)
            result = self.cli()
            backup = self.state.with_name(f'state.json.corrupt.{index}')
            self.assertEqual(backup.read_bytes(), raw)
            self.assertTrue(any(backup.name in warning for warning in result['warnings']))
            self.assertIsInstance(json.loads(self.state.read_text())['selected'], dict)
            self.assertEqual((self.repo / 'justfile').read_text(), '# custom user task\n')
            self.assertEqual(old_backup.read_bytes(), b'prior recovery evidence')
        self.assertEqual(len(list(self.state.parent.glob('state.json.corrupt*'))), len(invalid) + 1)

    def test_invalid_json_and_utf8_recover_during_preview_without_target_writes(self):
        for raw in (b'{broken', b'\xff'):
            self.state.write_bytes(raw)
            result = self.cli('render')
            backup = self.state.parent / next(w.split()[-1] for w in result['warnings'] if 'was moved to' in w)
            self.assertEqual(backup.read_bytes(), raw)
            self.assertFalse((self.repo / 'justfile').exists())
            self.assertFalse((self.repo / '.gitignore').exists())
            self.assertFalse((self.repo / '.gitattributes').exists())

    def test_valid_legacy_state_preserves_selection_and_creation(self):
        for state in ({}, {'created_at': 'old', 'selected': {'architecture': 'general', 'ci_mode': 'none'}, 'future': {'opaque': True}}):
            self.state.write_text(json.dumps(state))
            self.cli()
            current = json.loads(self.state.read_text())
            if 'created_at' in state:
                self.assertEqual(current['created_at'], 'old')
                self.assertEqual(current['selected']['architecture'], 'general')
            self.assertEqual(list(self.state.parent.glob('state.json.corrupt*')), [])

    def test_read_error_does_not_quarantine_or_write_targets(self):
        self.state.write_bytes(b'{}')
        original = Path.read_text
        def denied(path, *args, **kwargs):
            if path == self.state:
                raise PermissionError('read denied')
            return original(path, *args, **kwargs)
        args = harness.build_parser().parse_args(['update', str(self.repo)])
        with patch.object(Path, 'read_text', denied), self.assertRaises(PermissionError):
            args.func(args)
        self.assertEqual(self.state.read_bytes(), b'{}')
        self.assertEqual(list(self.state.parent.iterdir()), [self.state])
        self.assertFalse((self.repo / 'justfile').exists())

    def test_failed_backup_move_keeps_state_and_existing_backups(self):
        self.state.write_bytes(b'[]')
        backup = self.state.with_name('state.json.corrupt')
        backup.write_bytes(b'previous')
        args = harness.build_parser().parse_args(['update', str(self.repo)])
        with patch.object(Path, 'replace', side_effect=PermissionError('move denied')), self.assertRaises(PermissionError):
            args.func(args)
        self.assertEqual(self.state.read_bytes(), b'[]')
        self.assertEqual(backup.read_bytes(), b'previous')
        self.assertFalse(self.state.with_name('state.json.corrupt.1').exists())
        self.assertFalse((self.repo / 'justfile').exists())


class CiPathSelection(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.repo = root / 'repo'
        self.workflow = self.repo / '.github/workflows/ci.yml'
        empty = root / 'empty'
        empty.mkdir()
        self.env = {key: str(empty) for key in ('HOME', 'PATH', 'TMPDIR', 'TMP', 'TEMP')}
        files = {
            'README.md': '# Fixture\n',
            'backend/Cargo.toml': "[package]\nname = 'backend'\nversion = '0.1.0'\nedition = '2021'\n",
            'backend/src/lib.rs': 'pub fn ok() {}\n',
            'frontend/package.json': json.dumps({
                'name': 'frontend',
                'scripts': {'test': 'vitest run', 'build': 'vite build'},
                'devDependencies': {'vite': '1.0.0', 'vitest': '1.0.0'},
            }),
            'frontend/package-lock.json': '{}\n',
        }
        for rel, contents in files.items():
            path = self.repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents, encoding='utf-8')

    def inputs(self):
        return {
            rel: (path.read_bytes(), path.stat().st_mtime_ns)
            for path in self.repo.rglob('*')
            if path.is_file() and (rel := path.relative_to(self.repo)).parts[0] != '.local'
        }

    def cli(self, command, *options):
        before = self.inputs() if command == 'render' else None
        proc = subprocess.run(
            [sys.executable, '-B', str(SCRIPT.resolve()), command, str(self.repo), '--ci-mode', 'direct', *options],
            cwd=self.repo, env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, '')
        report = json.loads(proc.stdout)
        if command == 'render':
            self.assertEqual(report['managed_writes'], [])
            self.assertEqual(self.inputs(), before)
        return report

    def assert_ci_paths(self, report, expected):
        state = json.loads((self.repo / report['state_path']).read_text(encoding='utf-8'))
        self.assertEqual(state['selected']['ci_paths'], expected)
        self.assertEqual(report['selected']['ci_paths'], expected)
        workflow = (self.repo / report['render_dir'] / 'ci.yml').read_bytes()
        lines = workflow.decode('utf-8').splitlines()
        self.assertIn('  push:', lines)
        self.assertIn('  pull_request:', lines)
        count = 2 if expected == 'components' else 0
        self.assertEqual(lines.count('    paths:'), count, workflow)
        for component in ('backend', 'frontend'):
            self.assertEqual(lines.count(f"      - '{component}/**'"), count, workflow)
        return workflow

    def test_render_none_resets_remembered_paths_and_stays_reset(self):
        self.assert_ci_paths(self.cli('render', '--ci-paths', 'components'), 'components')
        self.assert_ci_paths(self.cli('render'), 'components')
        self.assert_ci_paths(self.cli('render', '--ci-paths', 'none'), 'none')
        self.assert_ci_paths(self.cli('render'), 'none')
        self.assertFalse(self.workflow.exists())

    def test_fresh_render_none_has_no_path_filters(self):
        self.assertFalse((self.repo / '.local').exists())
        self.assert_ci_paths(self.cli('render', '--ci-paths', 'none'), 'none')
        self.assertFalse(self.workflow.exists())

    def test_update_none_removes_filters_from_a_managed_workflow(self):
        opt_in = self.cli('update', '--ci-paths', 'components')
        self.assertEqual(self.workflow.read_bytes(), self.assert_ci_paths(opt_in, 'components'))
        reset = self.cli('update', '--ci-paths', 'none')
        self.assertIn('.github/workflows/ci.yml', reset['managed_writes'])
        self.assertEqual(self.workflow.read_bytes(), self.assert_ci_paths(reset, 'none'))
        omitted = self.cli('update')
        self.assertEqual(self.workflow.read_bytes(), self.assert_ci_paths(omitted, 'none'))

    def test_update_none_does_not_overwrite_an_unmanaged_workflow(self):
        self.workflow.parent.mkdir(parents=True)
        original = b'name: owner workflow\n'
        self.workflow.write_bytes(original)
        modified = self.workflow.stat().st_mtime_ns
        self.assert_ci_paths(self.cli('render', '--ci-paths', 'components'), 'components')
        reset = self.cli('update', '--ci-paths', 'none')
        self.assertIn('.github/workflows/ci.yml', reset['candidate_only'])
        self.assertNotIn('.github/workflows/ci.yml', reset['managed_writes'])
        self.assertEqual(self.workflow.read_bytes(), original)
        self.assertEqual(self.workflow.stat().st_mtime_ns, modified)
        self.assert_ci_paths(reset, 'none')


if __name__ == '__main__':
    unittest.main()
