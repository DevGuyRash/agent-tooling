#!/usr/bin/env python3
"""State recovery, persisted selections, and tool availability through the real CLI."""
from contextlib import chdir, redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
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


    def test_legacy_justfile_positional_upgrade_requires_verified_ownership(self):
        legacy = (
            '# project-harness: managed-file\n'
            'set shell := ["bash", "-euo", "pipefail", "-c"]\n\n'
            'test *args:\n'
            '    pnpm run --if-present test {{args}}\n'
        )

        def update(repo):
            output = io.StringIO()
            with redirect_stdout(output):
                status = harness.main(['update', str(repo), '--architecture', 'general', '--ci-mode', 'none'])
            self.assertEqual(status, 0, output.getvalue())
            return json.loads(output.getvalue())

        for case in ('verified', 'stale-receipt', 'preview-only', 'setting-in-help', 'manually-enabled'):
            with self.subTest(case=case):
                repo = self.repo / case
                repo.mkdir()
                package = {'name': 'fixture', 'packageManager': 'pnpm@10.22.0', 'scripts': {'test': 'must-not-run'}}
                (repo / 'package.json').write_text(json.dumps(package), encoding='utf-8')
                (repo / 'pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\n", encoding='utf-8')
                with patch.object(harness, 'render_justfile', return_value=(legacy, [], '')):
                    initial = update(repo)
                self.assertIn('justfile', initial['managed_writes'])
                target = repo / 'justfile'
                candidate = repo / initial['render_dir'] / 'justfile'
                state_path = repo / initial['state_path']
                state = json.loads(state_path.read_text(encoding='utf-8'))
                initial_bytes = target.read_bytes()
                receipt = hashlib.sha256(initial_bytes).hexdigest()
                self.assertEqual(state['generated']['dist_receipts']['justfile'], receipt)

                if case == 'setting-in-help':
                    initial_bytes += b"\nowner_help := '''\nset positional-arguments\n'''\n"
                elif case == 'manually-enabled':
                    initial_bytes = initial_bytes.replace(
                        b'\n\ntest *args:', b'\nset positional-arguments\n\ntest *args:', 1,
                    ).replace(b'test {{args}}', b'test "$@"', 1)
                if case != 'verified':
                    initial_bytes += b'\n# Keep this owner edit unchanged.\r\n'
                    target.write_bytes(initial_bytes)
                if case == 'preview-only':
                    # A mutable preview matching the edited file is not a write receipt.
                    candidate.write_bytes(initial_bytes)
                    del state['generated']['dist_receipts']['justfile']
                    state_path.write_text(json.dumps(state), encoding='utf-8')

                result = update(repo)
                receipts = json.loads(state_path.read_text(encoding='utf-8'))['generated']['dist_receipts']
                if case == 'verified':
                    self.assertIn('justfile', result['managed_writes'])
                    self.assertEqual(target.read_bytes(), candidate.read_bytes())
                    self.assertEqual(receipts['justfile'], hashlib.sha256(target.read_bytes()).hexdigest())
                else:
                    self.assertEqual(target.read_bytes(), initial_bytes)
                    self.assertIn('justfile', result['candidate_only'])
                    self.assertNotIn('justfile', result['managed_writes'])
                    self.assertEqual(receipts.get('justfile'), None if case == 'preview-only' else receipt)
                self.assertIn(b'pnpm run --if-present test "$@"', candidate.read_bytes())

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


class DoctorToolAvailability(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo, self.bin, home, tmp = (self.root / name for name in ('repo', 'bin', 'home', 'tmp'))
        for folder in (self.repo, self.bin, home, tmp):
            folder.mkdir()
        self.env = {'PATH': str(self.bin), 'HOME': str(home), 'USERPROFILE': str(home),
                    'TMPDIR': str(tmp), 'TMP': str(tmp), 'TEMP': str(tmp)}
        if os.name == 'nt':
            self.env.update(SystemRoot=os.environ['SystemRoot'], PATHEXT='.CMD')

    def justfile(self):
        (self.repo / 'justfile').write_text('test:\n    @echo FIXTURE_ONLY\n', encoding='utf-8')

    def available(self, name):
        stub = self.bin / (name + ('.cmd' if os.name == 'nt' else ''))
        stub.write_text('not an actual command\n', encoding='utf-8')
        stub.chmod(0o700)

    def snapshot(self):
        return {
            path.relative_to(self.root): (
                path.stat().st_mode, path.stat().st_mtime_ns, path.read_bytes() if path.is_file() else None,
            )
            for path in self.root.rglob('*')
        }

    def cli(self, command, *args, status=0, repo=None):
        before = self.snapshot()
        result = subprocess.run(
            [sys.executable, '-B', str(SCRIPT.resolve()), command, str(self.repo if repo is None else repo), *args],
            cwd=self.repo, env=self.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def forbid_descendant_processes(self):
        # Observe any attempted descendant launch inside the real CLI without running it.
        (self.bin / 'sitecustomize.py').write_text(
            'import sys\n'
            'def require_no_children(event, args):\n'
            '    if event in {"subprocess.Popen", "os.exec", "os.system", "os.spawn", "os.posix_spawn"}:\n'
            '        raise SystemExit(97)\n'
            'sys.addaudithook(require_no_children)\n',
            encoding='utf-8',
        )
        self.env['PYTHONPATH'] = str(self.bin)

    def test_cli_requires_a_repository_directory_before_work(self):
        ordinary_file = self.root / 'existing project file'
        ordinary_file.write_bytes(b'ordinary fixture file\n')
        missing = self.root / 'missing project directory'
        (self.repo / 'Makefile').write_text('test:\n', encoding='utf-8')
        self.forbid_descendant_processes()
        for command in ('detect', 'render', 'update', 'bootstrap', 'run', 'doctor'):
            args = ('test',) if command == 'run' else ()
            for root, message in (
                (ordinary_file, 'repo root is not a directory'),
                (missing, 'repo root does not exist'),
            ):
                with self.subTest(command=command, root=root.name):
                    result = self.cli(command, *args, status=1, repo=root)
                    self.assertEqual(result.stdout, '')
                    self.assertEqual(result.stderr, f'error: {message}: {root.resolve()}\n')

        detected = self.cli('detect')
        self.assertEqual(json.loads(detected.stdout)['repo_root'], str(self.repo.resolve()))
        self.assertEqual(detected.stderr, '')
        preview = self.cli('run', 'test', '--dry-run')
        self.assertEqual(preview.stdout, 'make test\n')
        self.assertEqual(preview.stderr, '')

    def test_bootstrap_without_a_plan_keeps_repository_unchanged(self):
        self.forbid_descendant_processes()
        for existing_attributes in (False, True):
            for dry_run in (False, True):
                with self.subTest(existing_attributes=existing_attributes, dry_run=dry_run):
                    repo = self.root / f'no bootstrap plan {existing_attributes} {dry_run}'
                    repo.mkdir()
                    if existing_attributes:
                        (repo / '.gitattributes').write_bytes(b'# owner attributes\n*.note -text\n')
                        (repo / 'Makefile').write_text('test:\n', encoding='utf-8')
                        state = repo / '.local' / 'harness' / 'state.json'
                        state.parent.mkdir(parents=True)
                        state.write_bytes(b'{"selected":\n')
                    args = ('--dry-run',) if dry_run else ()
                    result = self.cli('bootstrap', *args, status=1, repo=repo)
                    self.assertEqual(result.stdout, '')
                    self.assertIn('error: no bootstrap command detected\n', result.stderr)

    def test_bootstrap_with_a_plan_sets_attributes_before_running_not_during_preview(self):
        for tool, filename, plan in (
            ('just', 'justfile', 'just --justfile justfile bootstrap'),
            ('bash', 'Makefile', 'make bootstrap'),
        ):
            with self.subTest(tool=tool):
                repo = (self.root / f'bootstrap via {tool}').resolve()
                repo.mkdir()
                (repo / filename).write_text('bootstrap:\n', encoding='utf-8')
                attrs = repo / '.gitattributes'
                owner_rule = '*.note -text'
                state = repo / '.local' / 'harness' / 'state.json'
                corrupt = b'{"selected":\n'
                if tool == 'bash':
                    attrs.write_text(f'{owner_rule}\n', encoding='utf-8')
                    state.parent.mkdir(parents=True)
                    state.write_bytes(corrupt)
                argv = ['bootstrap', str(repo)]

                def launch(command, *, cwd):
                    self.assertEqual(cwd, repo)
                    merged = attrs.read_text(encoding='utf-8')
                    self.assertIn(harness.GITATTRIBUTES_BEGIN, merged)
                    if tool == 'bash':
                        self.assertIn(owner_rule, merged)
                        self.assertEqual(command[-1].splitlines()[-1], plan)
                        self.assertFalse(state.exists())
                        self.assertEqual(state.with_name('state.json.corrupt').read_bytes(), corrupt)
                    else:
                        self.assertEqual(command, plan.split())
                    return subprocess.CompletedProcess(command, 0)

                def which(name):
                    return str(self.bin / name) if name == tool else None

                before = self.snapshot()
                with patch.object(harness.shutil, 'which', side_effect=which), patch.object(
                    harness.subprocess, 'run', side_effect=launch,
                ) as run:
                    preview = io.StringIO()
                    with redirect_stdout(preview):
                        self.assertEqual(harness.main([*argv, '--dry-run']), 0)
                    self.assertEqual(preview.getvalue(), f'{plan}\n')
                    self.assertEqual(self.snapshot(), before)
                    run.assert_not_called()

                    actual = io.StringIO()
                    with redirect_stdout(actual):
                        self.assertEqual(harness.main(argv), 0)
                    self.assertEqual(actual.getvalue(), f'{plan}\n')
                    run.assert_called_once()

    def test_doctor_reports_just_is_missing_for_a_justfile_only_project(self):
        self.justfile()
        self.assertIn('no command detected', self.cli('run', 'test', '--dry-run', status=1).stderr)
        result = self.cli('doctor', '--pretty', status=1)
        report = json.loads(result.stdout)
        self.assertIs(report['has_justfile'], True)
        self.assertIs(report['just_available'], False)
        self.assertEqual(report['tool_status'], {'just': False})
        self.assertIn('missing required tools: just', result.stderr)

    def test_doctor_recognizes_just_when_present(self):
        self.justfile()
        self.available('just')
        report = json.loads(self.cli('doctor').stdout)
        self.assertIs(report['just_available'], True)
        self.assertEqual(report['tool_status'], {'just': True})
        self.assertEqual(self.cli('run', 'test', '--dry-run').stdout.strip(), 'just --justfile justfile test')

    def test_doctor_checks_make_instead_of_just_when_a_make_fallback_is_detected(self):
        self.justfile()
        (self.repo / 'Makefile').write_text('test:\n\t@echo FIXTURE_ONLY\n', encoding='utf-8')
        missing = self.cli('doctor', status=1)
        self.assertEqual(json.loads(missing.stdout)['tool_status'], {'make': False})
        self.assertIn('missing required tools: make', missing.stderr)
        self.available('make')
        result = self.cli('doctor')
        report = json.loads(result.stdout)
        self.assertIs(report['has_justfile'], True)
        self.assertIs(report['just_available'], False)
        self.assertEqual(report['tool_status'], {'make': True})
        self.assertEqual(result.stderr, '')
        self.assertEqual(self.cli('run', 'test', '--dry-run').stdout.strip(), 'make test')

    def test_dry_run_maps_literal_make_targets_from_a_shared_rule(self):
        (self.repo / 'Makefile').write_text(
            '.PHONY: test lint build nonexistent\n'
            'test\tlint: prerequisite\n'
            '\t@echo SHARED_RECIPE\n'
            'build::\n'
            '\t@echo SINGLE_RECIPE\n'
            'clean := a variable, not a target\n'
            '-include dev:missing.mk\n'
            'define example\n'
            'check fmt-check:\n'
            'endef\n'
            'continued = ignored \\\n'
            'setup extra:\n',
            encoding='utf-8',
        )
        self.forbid_descendant_processes()

        self.assertEqual(json.loads(self.cli('detect').stdout)['make_targets'], ['build', 'lint', 'test'])
        for recipe in ('test', 'lint', 'build'):
            with self.subTest(recipe=recipe):
                self.assertEqual(self.cli('run', recipe, '--dry-run').stdout, f'make {recipe}\n')
        for recipe in ('nonexistent', 'clean', 'dev', 'ci', 'fmt-check', 'bootstrap'):
            with self.subTest(recipe=recipe):
                self.assertIn(
                    f"no command detected for recipe '{recipe}'",
                    self.cli('run', recipe, '--dry-run', status=1).stderr,
                )

    def test_make_target_lists_can_wrap_without_exposing_continuation_bodies(self):
        (self.repo / 'GNUmakefile').write_text(
            'test \\\n'
            '  lint \\\n'
            '\tbuild: prerequisite\n'
            '\t@echo FIXTURE \\\n'
            'clean dev:\n'
            'also_ignored = text \\\n'
            'fmt fmt-check:\n'
            '# comment \\\n'
            'release ci:\n'
            'define template\n'
            'bootstrap \\\n'
            '  check:\n'
            'endef\n',
            encoding='utf-8',
        )
        (self.repo / 'Makefile').write_text('release:\n\t@echo SHADOWED\n', encoding='utf-8')
        self.forbid_descendant_processes()
        self.assertEqual(json.loads(self.cli('detect').stdout)['make_targets'], ['build', 'lint', 'test'])
        for recipe in ('test', 'lint', 'build'):
            with self.subTest(recipe=recipe):
                self.assertEqual(self.cli('run', recipe, '--dry-run').stdout, f'make {recipe}\n')
        self.assertIn("no command detected", self.cli('run', 'release', '--dry-run', status=1).stderr)

    def test_define_variable_assignment_does_not_hide_following_make_rules(self):
        (self.repo / 'Makefile').write_text(
            'define := ordinary value\n'
            'test lint:\n'
            '\t@echo REAL\n'
            'define template :=\n'
            'release dev:\n'
            'endef\n',
            encoding='utf-8',
        )
        self.forbid_descendant_processes()
        self.assertEqual(json.loads(self.cli('detect').stdout)['make_targets'], ['lint', 'test'])
        self.assertEqual(self.cli('run', 'test', '--dry-run').stdout, 'make test\n')

    @unittest.skipUnless(os.name == 'posix', 'requires distinct case spellings and symlinks')
    def test_detect_uses_the_selected_makefile_even_through_repo_links(self):
        rules = self.root / 'local rule sources'
        rules.mkdir()
        project = self.root / 'project alias'
        project.symlink_to(self.repo, target_is_directory=True)
        self.forbid_descendant_processes()

        # All three names coexist while the project migrates to a new entry point.
        choices = (('GNUmakefile', 'build'), ('makefile', 'test'), ('Makefile', 'lint'))
        for filename, recipe in choices:
            target = rules / f'{recipe}.mk'
            target.write_text(f'{recipe}:\n\t@echo {recipe.upper()}_FIXTURE\n', encoding='utf-8')
            try:
                (self.repo / filename).symlink_to(target)
            except OSError as exc:
                self.skipTest(f'distinct Makefile names or symlinks unavailable: {exc}')

        for filename, recipe in choices:
            with self.subTest(filename=filename):
                info = json.loads(self.cli('detect', repo=project).stdout)
                self.assertEqual(info['make_targets'], [recipe])
                self.assertEqual(
                    self.cli('run', recipe, '--dry-run', repo=project).stdout, f'make {recipe}\n',
                )
            (self.repo / filename).unlink()

        (self.repo / 'Makefile').symlink_to(rules / 'lint.mk')
        (self.repo / 'GNUmakefile').symlink_to(rules / 'not written.mk')
        self.assertEqual(harness.detect_components(project.resolve())['make_targets'], [])

    def test_doctor_allows_a_repo_local_wrapper_fallback(self):
        self.justfile()
        (self.repo / 'build.gradle').write_text('// synthetic project\n', encoding='utf-8')
        wrapper = self.repo / 'gradlew'
        wrapper.write_text('#!/bin/sh\nexit 97\n', encoding='utf-8')
        wrapper.chmod(0o700)
        report = json.loads(self.cli('doctor').stdout)
        self.assertIs(report['has_justfile'], True)
        self.assertEqual(report['tool_status'], {})
        self.assertEqual(self.cli('run', 'test', '--dry-run').stdout.strip(), './gradlew test')

    @unittest.skipUnless(os.name == 'posix' and Path('/bin/sh').is_file(), 'requires a POSIX shell')
    def test_direct_fallback_keeps_target_after_login_changes_directory(self):
        repo = (self.root / 'target project').resolve()
        other = self.root / 'other project'
        caller = repo / 'nested' / 'work'
        caller.mkdir(parents=True)
        other.mkdir()
        (repo / 'build.gradle').write_text('// synthetic project\n', encoding='utf-8')
        (repo / 'justfile').write_text('test:\n    @echo FIXTURE_ONLY\n', encoding='utf-8')
        for directory, name in ((repo, 'target'), (other, 'other')):
            wrapper = directory / 'gradlew'
            wrapper.write_text(
                f'#!/bin/sh\nprintf "RECORDER=%s|%s|%s|%s\\n" {name} "$(pwd -P)" "$1" '
                '"${HARNESS_LOGIN_VALUE:-unset}"\n',
                encoding='utf-8',
            )
            wrapper.chmod(0o700)
        profile = self.root / 'login profile'
        profile.write_text(
            'export HARNESS_LOGIN_VALUE=configured\ncd "$HARNESS_LOGIN_OTHER"\n', encoding='utf-8',
        )
        shell = self.bin / 'bash'
        # Model the login effects without reading any host shell startup files.
        shell.write_text(
            '#!/bin/sh\n'
            'if [ "$1" = "-lc" ]; then\n'
            '    . "$HARNESS_LOGIN_PROFILE" || exit 97\n'
            '    shift\n    exec /bin/sh -c "$@"\n'
            'fi\nexec /bin/sh "$@"\n',
            encoding='utf-8',
        )
        shell.chmod(0o700)
        env = {**self.env, 'HARNESS_LOGIN_PROFILE': str(profile), 'HARNESS_LOGIN_OTHER': str(other)}

        def launch(command, *args):
            result = subprocess.run(
                [sys.executable, '-B', str(SCRIPT.resolve()), command, '../..', *args],
                cwd=caller, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout.splitlines()

        self.assertEqual(launch('run', 'test', '--dry-run'), ['./gradlew test'])
        for command, args, action in (('run', ('test',), 'test'), ('bootstrap', (), 'build')):
            with self.subTest(command=command):
                output = launch(command, *args)
                records = [line for line in output if line.startswith('RECORDER=')]
                self.assertEqual(records, [f'RECORDER=target|{repo}|{action}|configured'])
        self.available('just')
        self.assertEqual(launch('run', 'test', '--dry-run'), ['just --justfile justfile test'])

    def test_direct_fallback_launches_the_selected_windows_shell_path(self):
        root = self.root.resolve()
        repo = root / 'target project'
        repo.mkdir()
        (repo / 'Makefile').write_text('test:\n', encoding='utf-8')
        plan = ['run', str(repo), 'test']
        command = 'make test'
        rooted = f'command cd {shlex.quote(repo.as_posix())} || exit\n{command}'
        tools = Path('selected tools')
        bash = str(root / tools / 'bash.exe')
        sh = str(tools / 'sh.EXE')
        before = self.snapshot()
        for platform_id, available, selected in (
            ('win32', {'bash': bash, 'sh': sh}, bash),
            ('win32', {'sh': sh}, str(root / sh)),
            ('linux', {'bash': bash, 'sh': sh}, 'bash'),
            ('linux', {'sh': sh}, 'sh'),
        ):
            with self.subTest(platform=platform_id, available=available):
                output = io.StringIO()
                # Model only the Harness branch; pathlib and the fixture still use the native host.
                with chdir(root), redirect_stdout(output), patch.object(
                    harness, 'sys', SimpleNamespace(platform=platform_id),
                ), patch.object(harness.shutil, 'which', side_effect=available.get), patch.object(
                    harness.subprocess, 'run', return_value=subprocess.CompletedProcess([], 37),
                ) as run:
                    status = harness.main(plan)
                self.assertEqual(status, 37)
                self.assertEqual(output.getvalue(), f'{command}\n')
                run.assert_called_once_with([selected, '-lc', rooted], cwd=repo)

        output = io.StringIO()
        with redirect_stdout(output), patch.object(
            harness, 'sys', SimpleNamespace(platform='win32'),
        ), patch.object(harness.shutil, 'which', side_effect=AssertionError('dry-run looked up the shell')), patch.object(
            harness.subprocess, 'run', side_effect=AssertionError('dry-run launched a command'),
        ):
            self.assertEqual(harness.main([*plan, '--dry-run']), 0)
        self.assertEqual(output.getvalue(), f'{command}\n')
        self.assertEqual(self.snapshot(), before)

    def test_generated_dotnet_manifests_do_not_add_lint_commands(self):
        (self.repo / 'Makefile').write_text('lint:\n\t@echo FIXTURE_LINT\n', encoding='utf-8')
        compiled = '<Project><PropertyGroup><OutputType>Exe</OutputType></PropertyGroup></Project>\n'
        for relative, contents in (
            ('dist/Generated.csproj', compiled),
            ('.local/Scratch.sln', 'Microsoft Visual Studio Solution File, Format Version 12.00\n'),
            ('examples/target/Ignored.csproj', compiled),
        ):
            manifest = self.repo / relative
            manifest.parent.mkdir(parents=True)
            manifest.write_text(contents, encoding='utf-8')
        self.forbid_descendant_processes()

        self.assertEqual(self.cli('run', 'lint', '--dry-run').stdout, 'make lint\n')
        self.assertNotIn('dotnet', json.loads(self.cli('detect').stdout)['languages'])
        self.available('make')
        self.assertEqual(json.loads(self.cli('doctor').stdout)['tool_status'], {'make': True})

        project = self.repo / 'app' / 'Tool.csproj'
        project.parent.mkdir()
        project.write_text(compiled, encoding='utf-8')
        solution = self.repo / 'solution' / 'Existing.sln'
        solution.parent.mkdir()
        solution.write_text('Microsoft Visual Studio Solution File, Format Version 12.00\n', encoding='utf-8')
        components = json.loads(self.cli('detect').stdout)['components']
        self.assertEqual(
            [(c['path'], c['language'], c['workspace'], c['binary_targets']) for c in components],
            [('app', 'dotnet', False, ['Tool']), ('solution', 'dotnet', True, [])],
        )

    def test_doctor_has_no_missing_just_if_no_justfile_or_commands_are_detected(self):
        report = json.loads(self.cli('doctor').stdout)
        self.assertIs(report['has_justfile'], False)
        self.assertIs(report['just_available'], False)
        self.assertEqual(report['tool_status'], {})


class NodePackageManagerSelection(unittest.TestCase):
    def test_detection_and_dry_run_follow_documented_lockfile_precedence(self):
        cases = (
            ('npm-over-modern-bun', ('package-lock.json', 'bun.lock'), None, 'npm'),
            ('npm-over-legacy-bun', ('package-lock.json', 'bun.lockb'), None, 'npm'),
            ('declaration-over-locks', ('package-lock.json', 'bun.lock', 'pnpm-lock.yaml'), 'bun@1.3.0', 'bun'),
            ('no-lock', (), None, 'npm'),
            ('modern-bun-only', ('bun.lock',), None, 'bun'),
            ('legacy-bun-only', ('bun.lockb',), None, 'bun'),
            ('pnpm-over-other-locks', ('pnpm-lock.yaml', 'yarn.lock', 'package-lock.json', 'bun.lock'), None, 'pnpm'),
            ('yarn-over-npm-and-bun', ('yarn.lock', 'package-lock.json', 'bun.lock'), None, 'yarn'),
            ('pnpm-declaration-over-yarn', ('pnpm-lock.yaml', 'yarn.lock'), 'pnpm@10.22.0', 'pnpm'),
            ('yarn-declaration-over-pnpm', ('pnpm-lock.yaml', 'yarn.lock'), 'yarn@4.9.2', 'yarn'),
        )
        test_plans = {'npm': 'npm run test --if-present', 'pnpm': 'pnpm run --if-present test',
                      'yarn': 'yarn run test', 'bun': 'bun run test'}
        bootstrap_plans = {'npm': 'npm ci', 'pnpm': 'pnpm install --frozen-lockfile',
                           'yarn': 'yarn install', 'bun': 'bun install'}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            empty = root / 'empty'
            empty.mkdir()
            env = {key: str(empty) for key in ('HOME', 'PATH', 'TMPDIR', 'TMP', 'TEMP')}
            if os.name == 'nt':
                env['SystemRoot'] = os.environ['SystemRoot']

            def cli(repo, command, *args):
                result = subprocess.run(
                    [sys.executable, '-B', str(SCRIPT.resolve()), command, str(repo), *args],
                    cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, '')
                return result.stdout.strip()

            for name, locks, declaration, expected in cases:
                with self.subTest(case=name):
                    repo = root / name
                    repo.mkdir()
                    package = {'name': 'fixture', 'scripts': {'test': 'fixture-must-not-run'}}
                    if declaration is not None:
                        package['packageManager'] = declaration
                    (repo / 'package.json').write_text(json.dumps(package), encoding='utf-8')
                    for lock in locks:
                        (repo / lock).write_bytes(b'fixture lock marker\n')
                    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in repo.iterdir()}
                    report = json.loads(cli(repo, 'detect'))
                    test_plan = cli(repo, 'run', 'test', '--dry-run')
                    bootstrap_plan = cli(repo, 'bootstrap', '--dry-run') if locks else None
                    self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in repo.iterdir()}, before)
                    self.assertEqual(
                        (report['package_managers'], test_plan, bootstrap_plan),
                        ([expected], test_plans[expected], bootstrap_plans[expected] if locks else None),
                    )
            self.assertEqual(list(empty.iterdir()), [])

    def test_pnpm_preview_keeps_options_out_of_script_args(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            package = {'name': 'fixture', 'packageManager': 'pnpm@10.22.0',
                       'scripts': {'test': 'fixture-must-not-run', 'lint': 'fixture-must-not-run'}}
            (repo / 'package.json').write_text(json.dumps(package), encoding='utf-8')
            (repo / 'pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\n", encoding='utf-8')

            output = io.StringIO()
            with redirect_stdout(output), patch.object(
                harness.subprocess, 'run', side_effect=AssertionError('recipes must not run during render'),
            ):
                status = harness.main([
                    'render', str(repo), '--architecture', 'general', '--ci-mode', 'direct', '--ci-layout', 'single',
                ])
            self.assertEqual(status, 0, output.getvalue())
            preview = repo / json.loads(output.getvalue())['render_dir']
            just = (preview / 'justfile').read_text(encoding='utf-8')
            ci = (preview / 'ci.yml').read_text(encoding='utf-8')
            self.assertIn('pnpm run --if-present test "$@"', [line.strip() for line in just.splitlines()])
            self.assertIn('pnpm run --if-present lint', [line.strip() for line in just.splitlines()])
            self.assertIn('pnpm run --if-present test', [line.strip() for line in ci.splitlines()])
            self.assertIn('pnpm run --if-present lint', [line.strip() for line in ci.splitlines()])


class JustArgumentForwarding(unittest.TestCase):
    @unittest.skipUnless(os.name != 'nt' and shutil.which('just') and shutil.which('bash'),
                         'native Just and Bash required')
    def test_generated_recipes_preserve_argument_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            env = {**os.environ, 'PATH': str(bin_dir) + os.pathsep + os.environ['PATH']}
            # Record argv without running a real package manager or compiler.
            recorder = 'import json, os, sys; print(json.dumps([os.path.basename(os.getcwd()), sys.argv[1:]]))'
            for tool in ('pnpm', 'npm', 'go'):
                fake = bin_dir / tool
                fake.write_text(
                    f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(recorder)} "$@"\n',
                    encoding='utf-8',
                )
                fake.chmod(0o755)

            single = root / 'single'
            single.mkdir()
            package = {'name': 'fixture', 'scripts': {'test': 'must-not-run'}}
            (single / 'package.json').write_text(
                json.dumps({**package, 'packageManager': 'pnpm@10.22.0'}), encoding='utf-8',
            )
            (single / 'pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\n", encoding='utf-8')

            mono = root / 'mono'
            app, core = mono / 'app', mono / 'core'
            app.mkdir(parents=True)
            core.mkdir()
            (app / 'package.json').write_text(json.dumps(package), encoding='utf-8')
            (app / 'package-lock.json').write_text('{}\n', encoding='utf-8')
            (core / 'go.mod').write_text('module example.test/core\n\ngo 1.23\n', encoding='utf-8')
            (core / 'main.go').write_text('package main\nfunc main() {}\n', encoding='utf-8')

            def run(cwd, *argv):
                result = subprocess.run(
                    argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout.strip()

            for repo, expected in (
                (single, 'pnpm run --if-present test'),
                (mono, "(cd 'app' && npm run test --if-present)\n(cd 'core' && go test ./...)"),
            ):
                run(repo, sys.executable, '-B', str(SCRIPT.resolve()), 'render', str(repo), '--ci-mode', 'none')
                direct = run(repo, sys.executable, '-B', str(SCRIPT.resolve()), 'run', str(repo), 'test', '--dry-run')
                self.assertEqual(direct, expected)

            for repo, recipe, cwd, prefix, suffix in (
                (single, 'test', 'single', ['run', '--if-present', 'test'], []),
                (mono, 'app-test', 'app', ['run', 'test', '--if-present', '--'], []),
                (mono, 'core-test', 'core', ['test'], ['./...']),
            ):
                justfile = repo / '.local' / 'harness' / 'render' / 'justfile'
                for args in ([], ['--label', 'ordinary folder', '']):
                    with self.subTest(recipe=recipe, args=args):
                        out = run(
                            repo, 'just', '--justfile', str(justfile), '--working-directory', str(repo), recipe, *args,
                        )
                        self.assertEqual(json.loads(out), [cwd, prefix + args + suffix])

class PnpmWorkflowSetup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name) / 'repo'
        self.repo.mkdir()

    def package(self, component, pin=None, *, runnable=True, lock=False):
        manifest = self.repo / component / 'package.json'
        manifest.parent.mkdir(parents=True, exist_ok=True)
        data = {'name': 'inert-fixture'}
        if pin is not None:
            data['packageManager'] = pin
        if runnable:
            data['scripts'] = dict.fromkeys(('lint', 'test', 'build'), 'fixture-must-not-run')
        manifest.write_text(json.dumps(data), encoding='utf-8')
        if lock:
            manifest.with_name('pnpm-lock.yaml').write_text("lockfileVersion: '9.0'\n", encoding='utf-8')
        return manifest

    def render(self, *, mode='direct', layout='single', release=False):
        output = io.StringIO()
        architecture = 'cross-os-dist' if release else 'general'
        with redirect_stdout(output), patch.object(
            harness.subprocess, 'Popen', side_effect=AssertionError('workflow preview must not launch processes'),
        ):
            status = harness.main([
                'render', str(self.repo), '--architecture', architecture, '--ci-mode', mode, '--ci-layout', layout,
            ])
        self.assertEqual(status, 0, output.getvalue())
        report = json.loads(output.getvalue())
        filename = 'release-cross-os.yml' if release else 'ci.yml'
        workflow = (self.repo / report['render_dir'] / filename).read_text(encoding='utf-8')
        warnings = [warning for warning in report['warnings'] if 'pnpm/action-setup' in warning]
        self.assertFalse((self.repo / '.github' / 'workflows' / filename).exists())
        return workflow, warnings

    def assert_setup(self, workflow, manifest=None, count=1):
        action = '      - uses: pnpm/action-setup@v5\n'
        self.assertEqual(workflow.count(action), count)
        if manifest is not None:
            action += f'        with:\n          package_json_file: {manifest}\n'
        action += '      - uses: actions/setup-node@v6\n'
        self.assertEqual(workflow.count(action), count, workflow)

    def test_nested_pin_reads_the_right_manifest_in_direct_split_and_just(self):
        self.package('.', 'yarn@4.9.2')
        self.package("client team's code", 'pnpm@10.22.0', lock=True)
        for mode, layout, count in (('direct', 'single', 1), ('direct', 'split', 3), ('just', 'single', 1)):
            with self.subTest(mode=mode, layout=layout):
                workflow, warnings = self.render(mode=mode, layout=layout)
                self.assert_setup(workflow, "'client team''s code/package.json'", count=count)
                self.assertIn("cache-dependency-path: client team's code/pnpm-lock.yaml", workflow)
                self.assertEqual(warnings, [])

    def test_explicit_root_pin_keeps_the_default_action_input(self):
        self.package('.', 'pnpm@10.22.0', lock=True)
        self.package('client', 'pnpm@9.15.6', lock=True)
        workflow, warnings = self.render()
        self.assert_setup(workflow)
        self.assertEqual(warnings, [])

    def test_identical_pins_select_deterministically_and_ignore_non_runnable_components(self):
        self.package('worker', 'pnpm@10.22.0', lock=True)
        self.package('client', 'pnpm@10.22.0', lock=True)
        self.package('tooling', 'pnpm@9.15.6', runnable=False)
        workflow, warnings = self.render()
        self.assert_setup(workflow, "'client/package.json'")
        self.assertEqual(warnings, [])

    def test_conflicting_child_pins_warn_and_do_not_choose_a_version(self):
        self.package('client', 'pnpm@10.22.0', lock=True)
        self.package('worker', 'pnpm@9.15.6', lock=True)
        workflow, warnings = self.render()
        self.assert_setup(workflow)
        self.assertEqual(len(warnings), 1)
        for term in ('conflicting', 'client/package.json', 'worker/package.json', 'align'):
            self.assertIn(term, warnings[0])

    def test_lockfile_without_a_nonempty_pin_warns(self):
        for pin in (None, 'pnpm@', 'pnpm@  '):
            with self.subTest(pin=pin):
                self.package('client', pin, lock=True)
                workflow, warnings = self.render()
                self.assert_setup(workflow)
                self.assertEqual(len(warnings), 1)
                self.assertIn('pnpm@<version>', warnings[0])

    def test_expression_like_manifest_path_is_not_an_action_input(self):
        self.package('client-${{ literal }}', 'pnpm@10.22.0')
        workflow, warnings = self.render()
        self.assert_setup(workflow)
        self.assertEqual(len(warnings), 1)
        self.assertIn('safe', warnings[0])

    def test_linked_manifest_outside_checkout_is_not_an_action_input(self):
        outside = self.repo.parent / 'outside.json'
        outside.write_text('{"packageManager":"pnpm@10.22.0","scripts":{"test":"inert"}}', encoding='utf-8')
        manifest = self.repo / 'client' / 'package.json'
        manifest.parent.mkdir()
        try:
            manifest.symlink_to(outside)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'file symlinks unavailable: {exc}')
        workflow, warnings = self.render()
        self.assert_setup(workflow)
        self.assertEqual(len(warnings), 1)
        self.assertIn('safe', warnings[0])

    def test_release_only_render_reports_an_unresolved_setup_pin(self):
        (self.repo / 'Cargo.toml').write_text('[package]\nname = "fixture"\nversion = "0.1.0"\n', encoding='utf-8')
        (self.repo / 'src').mkdir()
        (self.repo / 'src' / 'main.rs').write_text('fn main() {}\n', encoding='utf-8')
        self.package('client', lock=True)
        workflow, warnings = self.render(mode='none', release=True)
        self.assert_setup(workflow)
        self.assertEqual(len(warnings), 1)
        self.assertIn('pnpm@<version>', warnings[0])


class CacheDependencyPathRender(unittest.TestCase):
    def render(self, *directories):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            backend = repo / 'backend'
            (backend / 'src').mkdir(parents=True)
            (backend / 'Cargo.toml').write_text(
                '[package]\nname = "backend"\nversion = "0.1.0"\nedition = "2021"\n', encoding='utf-8',
            )
            (backend / 'src' / 'main.rs').write_text('fn main() {}\n', encoding='utf-8')
            for directory in directories:
                frontend = repo / directory
                frontend.mkdir()
                (frontend / 'package.json').write_text(
                    json.dumps({'name': 'fixture', 'scripts': dict.fromkeys(
                        ('build', 'test', 'lint'), 'fixture-must-not-run',
                    )}), encoding='utf-8',
                )
                (frontend / 'package-lock.json').write_text('{}\n', encoding='utf-8')
            output = subprocess.run(
                [sys.executable, str(SCRIPT), 'render', str(repo), '--ci-mode', 'direct', '--ci-layout', 'single'],
                capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(output.returncode, 0, output.stderr)
            report = json.loads(output.stdout)
            self.assertFalse((repo / '.github' / 'workflows' / 'ci.yml').exists())
            return (repo / report['render_dir'] / 'ci.yml').read_text(encoding='utf-8')

    def cache_input(self, workflow):
        lines = workflow.splitlines()
        prefix = '          cache-dependency-path: '
        indexes = [index for index, line in enumerate(lines) if line.startswith(prefix)]
        self.assertEqual(len(indexes), 1, workflow)
        index = indexes[0]
        return lines[index].removeprefix(prefix), lines[index + 1:]

    def test_ordinary_single_dependency_paths_stay_plain(self):
        for directory in ['frontend', "frontend team's code"]:
            with self.subTest(directory=directory):
                value, _ = self.cache_input(self.render(directory))
                self.assertEqual(value, f'{directory}/package-lock.json')

    def test_yaml_sensitive_single_dependency_paths_are_literal(self):
        directories = ['frontend # notes', "frontend team's # notes"]
        if os.name != 'nt':
            directories.append('frontend: bin')
        for directory in directories:
            with self.subTest(directory=directory):
                value, _ = self.cache_input(self.render(directory))
                expected = f'{directory}/package-lock.json'
                # Either quote style represents these strings exactly in YAML.
                single_quoted = "'" + expected.replace("'", "''") + "'"
                self.assertIn(value, (single_quoted, json.dumps(expected)))

    def test_multiple_dependency_paths_stay_a_literal_block(self):
        directories = ['frontend # notes', "worker team's code"]
        value, remaining = self.cache_input(self.render(*directories))
        self.assertEqual(value, '|')
        self.assertEqual(remaining[:len(directories)], [
            f'            {directory}/package-lock.json' for directory in directories
        ])
        self.assertFalse(remaining[len(directories)].startswith('            '))


class PythonProjectDetection(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / 'setup.py').write_text('# Inert legacy metadata marker.\n', encoding='utf-8')

    def python_components(self):
        def snapshot():
            return {
                p.relative_to(self.repo).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                for p in self.repo.rglob('*')
            }

        before = snapshot()
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), \
                patch.object(harness.subprocess, 'Popen', side_effect=AssertionError('detect must not launch processes')), \
                patch.object(harness, 'run_path', side_effect=AssertionError('detect must not execute project files')):
            status = harness.main(['detect', str(self.repo)])
        self.assertEqual(status, 0, stderr.getvalue())
        self.assertEqual(stderr.getvalue(), '')
        self.assertEqual(snapshot(), before)
        return [
            (component['path'], component['build_tool'])
            for component in json.loads(stdout.getvalue())['components']
            if component['language'] == 'python'
        ]

    def test_legacy_python_root_is_detected_alongside_nested_pyproject(self):
        nested = self.repo / 'nested'
        nested.mkdir()
        (nested / 'pyproject.toml').write_text(
            "[project]\nname = 'nested-app'\nversion = '0.1.0'\n[tool.uv]\n", encoding='utf-8',
        )
        self.assertCountEqual(self.python_components(), [('.', 'pip'), ('nested', 'uv')])

    def test_root_pyproject_and_setup_are_one_python_component(self):
        (self.repo / 'pyproject.toml').write_text(
            "[tool.poetry]\nname = 'root-app'\nversion = '0.1.0'\n", encoding='utf-8',
        )
        self.assertEqual(self.python_components(), [('.', 'poetry')])


class GoProjectPlanning(unittest.TestCase):
    def go_plan(self, child_name, child_has_main=True):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / 'sample-go'
            cmd = repo / 'cmd' / child_name
            cmd.mkdir(parents=True)
            (repo / 'go.mod').write_text('module example.invalid/sample-go\n', encoding='utf-8')
            (repo / 'main.go').write_text('package main // marker only\n', encoding='utf-8')
            if child_has_main:
                (cmd / 'main.go').write_text('package main // marker only\n', encoding='utf-8')
            else:
                (cmd / 'NOTES.md').write_text('No Go command here.\n', encoding='utf-8')

            def snapshot():
                return {
                    p.relative_to(repo).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                    for p in repo.rglob('*')
                }

            before = snapshot()
            plan = None
            stdout, stderr = io.StringIO(), io.StringIO()

            class StopAfterPlanning(Exception):
                pass

            def capture_plan(_repo, _detected, _architecture, _storage, result):
                nonlocal plan
                plan = result
                raise StopAfterPlanning

            # Stop at the first renderer: exercise the real detection-to-plan
            # wiring without generating candidate files or executing recipes.
            with (
                redirect_stdout(stdout), redirect_stderr(stderr),
                patch.object(harness.subprocess, 'Popen', side_effect=AssertionError('planning launched a process')),
                patch.object(harness, 'run_path', side_effect=AssertionError('planning executed a file')),
                patch.object(harness, 'render_justfile', side_effect=capture_plan),
                patch.object(harness, 'write_candidate', side_effect=AssertionError('planning wrote a candidate')),
            ):
                self.assertEqual(harness.main(['detect', str(repo)]), 0)
                with self.assertRaises(StopAfterPlanning):
                    harness.main(['render', str(repo), '--architecture', 'local-dist', '--ci-mode', 'none'])
            self.assertIsNotNone(plan)
            self.assertEqual(stderr.getvalue(), '')
            self.assertEqual(snapshot(), before)
            return json.loads(stdout.getvalue()), plan

    def test_go_dist_includes_root_and_distinct_cmd_package(self):
        detected, plan = self.go_plan('worker')
        self.assertCountEqual(detected['distribution_hints']['binary_targets'], ['sample-go', 'worker'])
        self.assertTrue(plan['supported'], plan)
        self.assertFalse(plan.get('blocker'), plan)
        self.assertCountEqual(plan['go_targets'], [('.', '.', 'sample-go'), ('.', './cmd/worker', 'worker')])
        self.assertCountEqual([shlex.split(line)[-1] for line in plan['dist_build']], ['.', './cmd/worker'])

    def test_go_dist_blocks_root_and_cmd_with_same_output_name(self):
        _, plan = self.go_plan('sample-go')
        self.assertIn('ambiguous dist output', plan.get('blocker', ''), plan)
        self.assertIn('sample-go', plan['blocker'])

    def test_non_go_cmd_directory_does_not_hide_go_root_package(self):
        detected, plan = self.go_plan('sample-go', child_has_main=False)
        self.assertEqual(detected['distribution_hints']['binary_targets'], ['sample-go'])
        self.assertTrue(plan['supported'], plan)
        self.assertFalse(plan.get('blocker'), plan)
        self.assertEqual(plan['go_targets'], [('.', '.', 'sample-go')])
        self.assertEqual([shlex.split(line)[-1] for line in plan['dist_build']], ['.'])


class ComponentCommandLiteralSpacing(unittest.TestCase):
    def project(self, directory):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        repo = root / 'project'
        frontend, backend = repo / directory, repo / 'backend'
        frontend.mkdir(parents=True)
        (backend / 'src').mkdir(parents=True)
        (frontend / 'package.json').write_text(
            '{"name":"frontend","scripts":{"test":"fixture-must-not-run"}}\n', encoding='utf-8',
        )
        (frontend / 'package-lock.json').write_text('{}\n', encoding='utf-8')
        (backend / 'Cargo.toml').write_text(
            '[package]\nname = "backend"\nversion = "0.1.0"\nedition = "2021"\n', encoding='utf-8',
        )
        (backend / 'src' / 'main.rs').write_text('fn main() {}\n', encoding='utf-8')
        return root, repo

    def cli(self, repo, command, *args, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT.resolve()), command, str(repo), *args],
            cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20,
        )

    def test_dry_run_preserves_literal_component_path_without_forwarding_syntax(self):
        for directory in ['frontend', 'frontend  notes']:
            with self.subTest(directory=directory):
                _, repo = self.project(directory)
                output = self.cli(repo, 'run', 'test', '--dry-run')
                self.assertEqual(output.returncode, 0, output.stderr)
                self.assertIn(
                    f"(cd '{directory}' && npm run test --if-present)", output.stdout.splitlines(),
                )

    def test_direct_ci_and_release_previews_preserve_literal_component_path(self):
        directory = 'frontend  notes'
        _, repo = self.project(directory)
        output = self.cli(
            repo, 'render', '--ci-mode', 'direct', '--ci-layout', 'single', '--architecture', 'cross-os-dist',
        )
        self.assertEqual(output.returncode, 0, output.stderr)
        preview = repo / json.loads(output.stdout)['render_dir']
        for name in ['ci.yml', 'release-cross-os.yml']:
            with self.subTest(workflow=name):
                workflow = (preview / name).read_text(encoding='utf-8')
                commands = [line.strip() for line in workflow.splitlines() if line.lstrip().startswith('(cd ')]
                self.assertIn(f"(cd '{directory}' && npm ci)", commands)
                if name == 'ci.yml':
                    self.assertIn(f"(cd '{directory}' && npm run test --if-present)", commands)
                self.assertFalse((repo / '.github' / 'workflows' / name).exists())

    def test_repo_owned_extra_ci_command_is_not_normalized(self):
        extra = "printf '%s\\n' 'literal  {{args}}  value'"
        for layout in ['single', 'split']:
            with self.subTest(layout=layout):
                _, repo = self.project('frontend')
                output = self.cli(
                    repo, 'render', '--ci-mode', 'direct', '--ci-layout', layout, '--ci-extra-command', extra,
                )
                self.assertEqual(output.returncode, 0, output.stderr)
                preview = repo / json.loads(output.stdout)['render_dir'] / 'ci.yml'
                workflow = preview.read_text(encoding='utf-8')
                self.assertIn(
                    "      - name: Extra verification\n        shell: bash\n        run: |\n"
                    f"          {extra}\n",
                    workflow,
                )

    def test_extra_ci_command_block_preserves_leading_spaces_on_first_command(self):
        first, second = '  echo first', 'echo second'
        for layout in ['single', 'split']:
            with self.subTest(layout=layout):
                _, repo = self.project('frontend')
                output = self.cli(
                    repo, 'render', '--ci-mode', 'direct', '--ci-layout', layout,
                    '--ci-extra-command', first, '--ci-extra-command', second,
                )
                self.assertEqual(output.returncode, 0, output.stderr)
                preview = repo / json.loads(output.stdout)['render_dir'] / 'ci.yml'
                workflow = preview.read_text(encoding='utf-8')
                self.assertIn(
                    "      - name: Extra verification\n        shell: bash\n        run: |2\n"
                    f"          {first}\n          {second}\n",
                    workflow,
                )

    @unittest.skipUnless(os.name == 'posix' and Path('/bin/sh').is_file(), 'requires a POSIX shell')
    def test_fallback_executes_without_rewriting_the_working_directory(self):
        directory = 'frontend  notes'
        root, repo = self.project(directory)
        (repo / 'frontend notes').mkdir()
        bin_dir = root / 'bin'
        bin_dir.mkdir()
        trace = root / 'argv.jsonl'
        shell = bin_dir / 'bash'
        # A non-login POSIX shell behind the shim prevents host profiles from
        # changing PATH; npm and cargo must both resolve to our local recorders.
        shell.write_text(
            '#!/bin/sh\ncase "$1" in -lc|-c) exec /bin/sh -c "$2";; *) exit 97;; esac\n',
            encoding='utf-8',
        )
        shell.chmod(0o755)
        recorder = (
            'import json, os, sys\n'
            'with open(os.environ["HARNESS_TEST_TRACE"], "a", encoding="utf-8") as log:\n'
            '    log.write(json.dumps([sys.argv[1], os.getcwd(), sys.argv[2:]]) + "\\n")\n'
        )
        for name in ['npm', 'cargo']:
            tool = bin_dir / name
            tool.write_text(
                f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(recorder)} {name} "$@"\n',
                encoding='utf-8',
            )
            tool.chmod(0o755)

        output = self.cli(repo, 'run', 'test', env={
            'PATH': str(bin_dir), 'HARNESS_TEST_TRACE': str(trace),
        })
        self.assertEqual(output.returncode, 0, output.stdout + output.stderr)
        calls = [json.loads(line) for line in trace.read_text(encoding='utf-8').splitlines()]
        self.assertCountEqual(calls, [
            ['cargo', str(repo / 'backend'), ['test']],
            ['npm', str(repo / directory), ['run', 'test', '--if-present']],
        ])


if __name__ == '__main__':
    unittest.main()
