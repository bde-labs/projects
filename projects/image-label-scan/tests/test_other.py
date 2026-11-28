import inspect
import io
import os
from pathlib import Path
import unittest
from typing import Callable, List, Tuple

from image_label_scan import cli
from image_label_scan.load import InputError, read_source
from image_label_scan.report import render
from image_label_scan.scan import Finding, show

ROOT = Path(__file__).resolve().parent.parent


class OtherTests(unittest.TestCase):
    def test_show_short_unchanged(self) -> None:
        self.assertEqual(show('abc'), 'abc')
        self.assertEqual(show('x' * 40), 'x' * 40)

    def test_show_cuts_at_40_with_dots(self) -> None:
        self.assertEqual(show('x' * 41), 'x' * 40 + '...')

    def test_show_replaces_non_ascii_and_control(self) -> None:
        self.assertEqual(show('aé\tb'), 'a??b')
        self.assertEqual(show('a\x00b'), 'a?b')

    def test_show_empty(self) -> None:
        self.assertEqual(show(''), '')

    def read_data(self, data: bytes) -> str:
        return read_source('file', lambda path, size: data)

    def assert_read_error(self, data: bytes, message: str) -> None:
        with self.assertRaises(InputError) as caught:
            self.read_data(data)
        self.assertEqual(str(caught.exception), message)

    def test_read_ok(self) -> None:
        self.assertEqual(self.read_data(b'[]\n'), '[]\n')

    def test_read_bom_removed(self) -> None:
        self.assertEqual(self.read_data(b'\xef\xbb\xbf[]\n'), '[]\n')

    def test_read_empty_raises(self) -> None:
        self.assert_read_error(b'', 'input is empty')

    def test_read_blank_raises_empty(self) -> None:
        self.assert_read_error(b'  \n', 'input is empty')

    def test_read_bom_only_raises_empty(self) -> None:
        self.assert_read_error(b'\xef\xbb\xbf', 'input is empty')

    def test_read_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(self.read_data(b'x' * 1048576), 'x' * 1048576)

    def test_read_1048577_bytes_raises(self) -> None:
        self.assert_read_error(b'x' * 1048577, 'input is too large')

    def test_read_not_utf8_raises(self) -> None:
        self.assert_read_error(b'\xff\xfe', 'input is not valid UTF-8')

    def test_read_oserror_raises(self) -> None:
        def fail(path: str, size: int) -> bytes:
            raise OSError()
        with self.assertRaises(InputError) as caught:
            read_source('file', fail)
        self.assertEqual(str(caught.exception), 'cannot read input')

    def test_read_asks_for_1048577_bytes(self) -> None:
        calls: List[Tuple[str, int]] = []
        def reader(path: str, size: int) -> bytes:
            calls.append((path, size))
            return b'[]'
        self.assertEqual(read_source('some/path', reader), '[]')
        self.assertEqual(calls, [('some/path', 1048577)])

    def test_render_clean(self) -> None:
        self.assertEqual(render('oci-config', []), ('shape: oci-config\nsummary: 0 findings\n', 0))

    def test_render_findings_then_summary(self) -> None:
        findings = [Finding('a', 'autoupdate-label', 'd1'), Finding('b.c', 'checkpoint-annotation', 'd2')]
        self.assertEqual(render('oci-index', findings), ('shape: oci-index\na: autoupdate-label: d1\nb.c: checkpoint-annotation: d2\nsummary: 2 findings\n', 1))

    def assert_cli(self, args: List[str], reader: Callable[[str, int], bytes], expected_out: str, expected_err: str, code: int) -> None:
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(cli.main(args, out, err, reader), code)
        self.assertEqual(out.getvalue(), expected_out)
        self.assertEqual(err.getvalue(), expected_err)

    def sample(self, name: str, expected: str, code: int) -> None:
        def reader(path: str, size: int) -> bytes:
            return (ROOT / 'samples' / Path(path).name).read_bytes()[:size]
        self.assert_cli(['samples/' + name], reader, expected if code != 2 else '', expected if code == 2 else '', code)

    def cli_error(self, args: List[str], data: bytes, message: str) -> None:
        self.assert_cli(args, lambda path, size: data, '', 'error: ' + message + '\n', 2)

    def test_cli_inspect_clean_exit_0(self) -> None:
        self.sample('inspect-clean.json', 'shape: inspect-array\nsummary: 0 findings\n', 0)

    def test_cli_manifest_clean_exit_0(self) -> None:
        self.sample('manifest-clean.json', 'shape: oci-manifest\nsummary: 0 findings\n', 0)

    def test_cli_podman_inspect_exit_1(self) -> None:
        self.sample('podman-inspect.json', 'shape: inspect-array\n[0].Config.Labels: autoupdate-label: key io.containers.autoupdate (value registry)\n[0].Config.Labels: autoupdate-label: key io.containers.autoupdate.authfile (value /root/.docker/config.json)\n[0].Config.Labels: autoupdate-label: key PODMAN_SYSTEMD_UNIT (value demo.service)\n[0].Annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value demo-runtime)\nsummary: 4 findings\n', 1)

    def test_cli_config_autoupdate_exit_1(self) -> None:
        self.sample('config-autoupdate.json', 'shape: oci-config\nconfig.Labels: autoupdate-label: key io.containers.autoupdate (value local)\nsummary: 1 findings\n', 1)

    def test_cli_compose_manifest_exit_1(self) -> None:
        self.sample('compose-manifest.json', 'shape: oci-manifest\nannotations: compose-file-annotation: key com.docker.compose.file (value ..)\nlayers[1].annotations: compose-file-annotation: key com.docker.compose.file (value ../../outside/compose.yaml)\nlayers[2].annotations: compose-file-annotation: key com.docker.compose.envfile (value )\nsummary: 3 findings\n', 1)

    def test_cli_index_checkpoint_exit_1(self) -> None:
        self.sample('index-checkpoint.json', 'shape: oci-index\nmanifests[1].annotations: checkpoint-annotation: key io.podman.annotations.checkpoint.runtime.name (value demo-runtime)\nsummary: 1 findings\n', 1)

    def test_cli_bad_shape_exit_2(self) -> None:
        self.sample('bad-shape.json', 'error: unrecognized-input: unknown shape\n', 2)

    def test_cli_no_arguments(self) -> None:
        self.cli_error([], b'[]', 'expected one FILE argument')

    def test_cli_two_arguments(self) -> None:
        self.cli_error(['a', 'b'], b'[]', 'expected one FILE argument')

    def test_cli_unknown_option(self) -> None:
        self.cli_error(['--x'], b'[]', 'unknown option')

    def test_cli_dash_is_unknown_option(self) -> None:
        self.cli_error(['-'], b'[]', 'unknown option')

    def test_cli_unreadable(self) -> None:
        def fail(path: str, size: int) -> bytes:
            raise OSError()
        self.assert_cli(['file'], fail, '', 'error: cannot read input\n', 2)

    def test_cli_empty(self) -> None:
        self.cli_error(['file'], b'', 'input is empty')

    def test_cli_not_utf8(self) -> None:
        self.cli_error(['file'], b'\xff', 'input is not valid UTF-8')

    def test_cli_too_large(self) -> None:
        self.cli_error(['file'], b'x' * 1048577, 'input is too large')

    def test_cli_invalid_json(self) -> None:
        self.cli_error(['file'], b'{not json', 'unrecognized-input: invalid JSON')

    def test_cli_unknown_shape(self) -> None:
        self.cli_error(['file'], b'[]', 'unrecognized-input: unknown shape')

    def test_cli_error_does_not_echo_input(self) -> None:
        self.cli_error(['file'], b'{"config": {"Labels": {"secretvalue": 1}}}', 'unrecognized-input: non-string value at config.Labels')

    def test_cli_module_runs_as_main(self) -> None:
        source = inspect.getsource(cli)
        self.assertIn('if __name__ == "__main__":', source)
        self.assertIn('sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))', source)

    def test_check_script_is_executable(self) -> None:
        self.assertTrue(os.access(ROOT / 'check', os.X_OK))

    def test_code_has_no_forbidden_calls(self) -> None:
        forbidden = ['os.environ', 'os.getenv', 'import os', 'subprocess', 'importlib', 'eval(', 'exec(', 'socket', 'urllib', 'tempfile', 'splitlines']
        for path in (ROOT / 'image_label_scan').glob('*.py'):
            source = path.read_text()
            for word in forbidden:
                self.assertNotIn(word, source, str(path))
