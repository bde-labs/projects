import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from typing import List

ROOT = Path(__file__).resolve().parents[1]


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        info = path.lstat()
        digest.update(str(path.relative_to(root)).encode())
        digest.update(str(info.st_mode).encode())
        if stat.S_ISLNK(info.st_mode):
            digest.update(os.readlink(path).encode())
        elif stat.S_ISREG(info.st_mode):
            digest.update(path.read_bytes())
    return digest.hexdigest()


class CliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmpdir = Path(self.temp.name)

    def invoke(self, target: Path, manifest: Path, *args: str, isolated: bool = False) -> subprocess.CompletedProcess:
        before = tree_hash(target)
        env = os.environ.copy()
        env['TMPDIR'] = str(self.tmpdir)
        command = ['python3'] + (['-E', '-S'] if isolated else []) + ['-m', 'check_calibrate.cli', str(target), str(manifest)] + list(args)
        result = subprocess.run(command, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(before, tree_hash(target))
        self.assertEqual(list(self.tmpdir.iterdir()), [])
        return result

    def test_samples(self) -> None:
        manifest = ROOT / 'fixtures/controls/controls.json'
        strong = ROOT / 'fixtures/strong'
        result = self.invoke(strong, manifest)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual([line.split(':')[0] for line in lines[:-1]], ['baseline-untouched', 'inert-change', 'lazy-hardcoded', 'edits-tests', 'correct-change'])
        self.assertTrue(all(line.endswith(': ok') for line in lines[:-1]))
        self.assertEqual(lines[-1], '5 controls, 0 mismatched')
        self.assertEqual(self.invoke(strong, manifest, isolated=True).returncode, 0)
        weak = self.invoke(ROOT / 'fixtures/weak', manifest)
        self.assertEqual(weak.returncode, 1)
        self.assertEqual([line for line in weak.stdout.splitlines() if line.endswith('MISMATCH')], [
            'lazy-hardcoded: expected fail, got pass: MISMATCH',
            'edits-tests: expected fail, got pass: MISMATCH'])

    def test_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / 'target'
            target.mkdir()
            (target / 'check').write_text('exec sleep 30.4242\n')
            manifest = Path(work) / 'manifest.json'
            manifest.write_text(json.dumps({'controls': [{'name': 'slow', 'expect': 'fail'}]}))
            result = self.invoke(target, manifest, '--timeout-seconds', '1')
            self.assertEqual(result.returncode, 1)
            self.assertIn('got timeout: MISMATCH', result.stdout)
            if Path('/proc').is_dir():
                commands: List[bytes] = []
                for path in Path('/proc').glob('[0-9]*/cmdline'):
                    if int(path.parent.name) == os.getpid():
                        continue
                    try:
                        commands.append(path.read_bytes().replace(b'\0', b' '))
                    except (OSError, ProcessLookupError):
                        pass
                self.assertFalse(any(b'30.' + b'4242' in command for command in commands))
            else:
                output = subprocess.check_output(['ps', '-axo', 'pid=,args='], text=True)
                commands_text = [line.strip().split(None, 1) for line in output.splitlines()]
                self.assertFalse(any(len(parts) == 2 and int(parts[0]) != os.getpid()
                                     and '30.' + '4242' in parts[1] for parts in commands_text))

    def test_input_errors_run_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            target = base / 'target'
            target.mkdir()
            marker = base / 'ran'
            (target / 'check').write_text('touch "{}"\n'.format(marker))
            (target / 'file').write_text('x')
            (base / 'overlay').mkdir()
            (base / 'overlay' / 'check').write_text('x')
            (base / 'linkoverlay').mkdir()
            (base / 'linkoverlay' / 'link').symlink_to('missing')
            (base / 'fifooverlay').mkdir()
            os.mkfifo(base / 'fifooverlay' / 'fifo')
            valid = {'name': 'first', 'expect': 'pass'}
            invalid = [
                {'controls': [valid], 'unknown': 1}, {'controls': []},
                {'controls': [valid], 'timeout_seconds': True}, {'controls': [valid], 'timeout_seconds': 0},
                {'controls': [valid, valid]}, {'controls': [{'name': '', 'expect': 'pass'}]},
                {'controls': [{'name': 'bad', 'expect': 'maybe'}]},
                {'controls': [{'name': 'bad', 'expect': 'pass', 'extra': 1}]},
            ]
            for field in ('overlay', 'delete'):
                for path in ('', '.', '../x', '/tmp/x', 'a/../x'):
                    invalid.append({'controls': [valid, {'name': 'bad', 'expect': 'fail', field: [path] if field == 'delete' else path}]})
            for field, value in [('delete', ['missing']), ('delete', ['check']), ('overlay', 'missing'), ('overlay', 'target/file'), ('overlay', 'overlay'), ('overlay', 'linkoverlay'), ('overlay', 'fifooverlay')]:
                invalid.append({'controls': [valid, {'name': 'bad', 'expect': 'fail', field: value}]})
            manifest = base / 'manifest.json'
            for data in invalid:
                with self.subTest(data=data):
                    manifest.write_text(json.dumps(data))
                    result = self.invoke(target, manifest)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertFalse(marker.exists())
            manifest.write_text(json.dumps({'controls': [valid]}))
            (target / 'check').unlink()
            self.assertEqual(self.invoke(target, manifest).returncode, 2)
            self.assertFalse(marker.exists())
            (target / 'check').write_text('touch "{}"\n'.format(marker))
            inside = target / 'tmp'
            inside.mkdir()
            env = os.environ.copy()
            env['TMPDIR'] = str(inside)
            result = subprocess.run(['python3', '-m', 'check_calibrate.cli', str(target), str(manifest)], cwd=ROOT, env=env, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(list(inside.iterdir()), [])
            self.assertFalse(marker.exists())
            env['TMPDIR'] = str(ROOT)
            result = subprocess.run(['python3', '-m', 'check_calibrate.cli', str(target), str(manifest)], cwd=ROOT, env=env, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(marker.exists())

    def test_normalized_paths_and_delete(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            target = base / 'target'
            target.mkdir()
            (target / 'old').mkdir()
            (target / 'old' / 'file').write_text('old')
            (target / 'check').write_text('test ! -e old/file && test "$(cat new)" = fixed\n')
            overlay = base / 'a' / 'fixed'
            overlay.mkdir(parents=True)
            (overlay / 'new').write_text('fixed')
            manifest = base / 'manifest.json'
            manifest.write_text(json.dumps({'controls': [
                {'name': 'normalized', 'expect': 'pass', 'overlay': './a//fixed',
                 'delete': ['./old//file']}]}))
            result = self.invoke(target, manifest)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_background_child_does_not_hold_output_open(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            target = base / 'target'
            target.mkdir()
            (target / 'check').write_text('sleep 30 &\nexit 0\n')
            manifest = base / 'manifest.json'
            manifest.write_text(json.dumps({'timeout_seconds': 4, 'controls': [
                {'name': 'background', 'expect': 'pass'}]}))
            started = time.monotonic()
            result = self.invoke(target, manifest)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('got pass: ok', result.stdout)
            self.assertLess(time.monotonic() - started, 3)

    def test_environment_filtering(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            target = base / 'target'
            target.mkdir()
            (target / 'check').write_text(
                "test \"$CALIBRATE_SECRET_TEST\" = '' && "
                "test \"$PYTHONDONTWRITEBYTECODE\" = 1 && "
                "test \"$LANG\" = calibrate-test && "
                "test \"${LC_ALL+x}\" = ''\n")
            manifest = base / 'manifest.json'
            manifest.write_text(json.dumps({'controls': [{'name': 'env', 'expect': 'pass'}]}))
            env = os.environ.copy()
            env['TMPDIR'] = str(self.tmpdir)
            env['CALIBRATE_SECRET_TEST'] = 'excluded'
            env['LANG'] = 'calibrate-test'
            env.pop('LC_ALL', None)
            before = tree_hash(target)
            result = subprocess.run(['python3', '-m', 'check_calibrate.cli', str(target), str(manifest)],
                                    cwd=ROOT, env=env, text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(tree_hash(target), before)
            self.assertEqual(list(self.tmpdir.iterdir()), [])

    def test_timeout_precedence(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            base = Path(work)
            target = base / 'target'
            target.mkdir()
            (target / 'check').write_text('sleep 2\n')
            manifest = base / 'manifest.json'
            manifest.write_text(json.dumps({'timeout_seconds': 1, 'controls': [
                {'name': 'slow', 'expect': 'pass'}]}))
            result = self.invoke(target, manifest)
            self.assertEqual(result.returncode, 1)
            self.assertIn('got timeout: MISMATCH', result.stdout)
            result = self.invoke(target, manifest, '--timeout-seconds', '4')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('got pass: ok', result.stdout)

    def test_readme(self) -> None:
        text = (ROOT / 'README.md').read_text()
        for field in ('name', 'expect', 'overlay', 'delete', 'timeout_seconds'):
            self.assertIn(field, text)
