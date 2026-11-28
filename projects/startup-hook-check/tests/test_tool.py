import hashlib
import io
import os
import unittest
import warnings
import zipfile
from typing import List, Tuple
from startup_hook_check.allow import parse_allowlist
from startup_hook_check.classify import classify
from startup_hook_check.cli import main
from startup_hook_check.load import Snapshot, load_folder, load_wheel
from startup_hook_check.report import Finding, render, scan


def wheel(entries: List[Tuple[str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(buffer, 'w') as archive:
            for name, data in entries:
                archive.writestr(name, data)
    return buffer.getvalue()


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err)
    return code, out.getvalue(), err.getvalue()


class ClassifyTests(unittest.TestCase):
    def test_pth_blank_and_whitespace_line_skipped(self) -> None:
        self.assertEqual(classify('pth', '\n   \n'), [])
    def test_pth_comment_skipped(self) -> None:
        self.assertEqual(classify('pth', '# comment'), [])
    def test_pth_plain_path_skipped(self) -> None:
        self.assertEqual(classify('pth', 'sub/dir'), [])
    def test_pth_windows_path_skipped(self) -> None:
        self.assertEqual(classify('pth', 'C:\\Program Files\\x'), [])
    def test_pth_import_space(self) -> None:
        self.assertEqual(classify('pth', 'import x'), [(1, 'pth-import', 'import x')])
    def test_pth_import_tab(self) -> None:
        self.assertEqual(classify('pth', 'import\tx')[0][1], 'pth-import')
    def test_pth_bare_word_import_is_path(self) -> None:
        self.assertEqual(classify('pth', 'import\nimportlib_x'), [])
    def test_pth_leading_space_import_unknown(self) -> None:
        self.assertEqual(classify('pth', ' import x')[0][1], 'unknown')
    def test_pth_import_semicolon_unknown(self) -> None:
        self.assertEqual(classify('pth', 'import;os')[0][1], 'unknown')
    def test_pth_non_ascii_unknown(self) -> None:
        self.assertEqual(classify('pth', 'café')[0][1], 'unknown')
    def test_pth_form_feed_splits_line(self) -> None:
        self.assertEqual(classify('pth', 'sample_dir\x0cimport x'), [(2, 'pth-import', 'import x')])
    def test_pth_crlf_line_numbers(self) -> None:
        self.assertEqual(classify('pth', '# x\r\nimport x\r\n')[0][0], 2)
    def test_start_entry_reported(self) -> None:
        self.assertEqual(classify('start', 'pkg:run'), [(1, 'start-entry', 'pkg:run')])
    def test_start_blank_and_comment_skipped(self) -> None:
        self.assertEqual(classify('start', '\n# test\n '), [])


class DecodingTests(unittest.TestCase):
    def test_leading_bom_removed(self) -> None:
        self.assertEqual(scan(Snapshot([('x.pth', 'pth', b'\xef\xbb\xbfimport x')], []), set())[0].rule, 'pth-import')
    def test_not_utf8_finding_only(self) -> None:
        result = scan(Snapshot([('x.pth', 'pth', b'import x\n\xff')], []), set())
        self.assertEqual([f.rule for f in result], ['not-utf8'])


class WheelTests(unittest.TestCase):
    def test_wheel_root_pth_scanned(self) -> None:
        self.assertEqual(scan(load_wheel('a.whl', wheel([('x.pth', b'import x')])), set())[0].rule, 'pth-import')
    def test_wheel_data_purelib_scanned(self) -> None:
        self.assertEqual(len(load_wheel('a', wheel([('demo.data/purelib/x.pth', b'import x')])).files), 1)
    def test_wheel_data_platlib_scanned(self) -> None:
        self.assertEqual(len(load_wheel('a', wheel([('demo.data/platlib/x.start', b'x')])).files), 1)
    def test_wheel_nested_pth_not_scanned(self) -> None:
        self.assertEqual(load_wheel('a', wheel([('demo/sub/n.pth', b'x')])).files, [])
    def test_wheel_uppercase_suffix_scanned(self) -> None:
        self.assertEqual(len(load_wheel('a', wheel([('X.PTH', b'x')])).files), 1)
    def test_wheel_duplicate_member_both_scanned(self) -> None:
        self.assertEqual(len(scan(load_wheel('a', wheel([('x.pth', b'import x'), ('x.pth', b'import y')])), set())), 2)
    def test_wheel_directory_member_skipped(self) -> None:
        self.assertEqual(load_wheel('a', wheel([('x.pth/', b'')])).files, [])
    def test_wheel_too_large_member(self) -> None:
        self.assertEqual(load_wheel('a', wheel([('x.pth', b'x' * 1048577)])).notes[0].rule, 'too-large')
    def test_wheel_display_path(self) -> None:
        self.assertEqual(load_wheel('a.whl', wheel([('x.pth', b'')])).files[0][0], 'a.whl!x.pth')


class FolderTests(unittest.TestCase):
    def test_folder_clean_sample(self) -> None:
        self.assertEqual(scan(load_folder('samples/clean'), set()), [])
    def test_folder_hook_sample(self) -> None:
        self.assertEqual(scan(load_folder('samples/hook'), set())[0].line, 3)
    def test_folder_start_sample(self) -> None:
        self.assertEqual(scan(load_folder('samples/start'), set())[0].rule, 'start-entry')
    def test_folder_symlink_file_finding(self) -> None:
        result = load_folder('samples/hook', lambda p: p.endswith('hook_demo.pth'))
        self.assertEqual(result.notes[0].rule, 'symlink')
        self.assertEqual(result.files, [])
    def test_folder_symlink_data_folder_finding(self) -> None:
        result = load_folder('samples/symlink', lambda p: p.endswith('demo.data'))
        self.assertEqual(result.notes[0].detail, 'folder is a symlink; not read')
        self.assertEqual(result.files, [])


class AllowTests(unittest.TestCase):
    def test_allow_sample_hash_matches_line(self) -> None:
        with open('samples/allow.txt', 'r', encoding='utf-8') as stream:
            entries = parse_allowlist(stream.read())
        self.assertIn(('hook_demo.pth', hashlib.sha256(b'import sample_inert_hook_module').hexdigest()), entries)
    def test_allow_exact_line_allowed_exit_0(self) -> None:
        snap = Snapshot([('x.pth', 'pth', b'import x')], [])
        allow = {('x.pth', hashlib.sha256(b'import x').hexdigest())}
        self.assertEqual(render(scan(snap, allow), 1)[1], 0)
        self.assertEqual(scan(snap, allow)[0].rule, 'allowed')
    def test_allow_one_char_changed_reported(self) -> None:
        allow = {('x.pth', hashlib.sha256(b'import x').hexdigest())}
        self.assertEqual(scan(Snapshot([('x.pth', 'pth', b'import y')], []), allow)[0].rule, 'pth-import')
    def test_allow_wrong_file_name_reported(self) -> None:
        allow = {('y.pth', hashlib.sha256(b'import x').hexdigest())}
        self.assertEqual(scan(Snapshot([('x.pth', 'pth', b'import x')], []), allow)[0].rule, 'pth-import')
    def test_allow_start_entry(self) -> None:
        allow = {('x.start', hashlib.sha256(b'pkg:run').hexdigest())}
        self.assertEqual(scan(load_wheel('w.whl', wheel([('x.start', b'pkg:run')])), allow)[0].rule, 'allowed')
    def test_allow_folder_name_with_exclamation_does_not_match_suffix(self) -> None:
        allow = {('hook.pth', hashlib.sha256(b'import x').hexdigest())}
        snapshot = Snapshot([('prefix!hook.pth', 'pth', b'import x')], [])
        self.assertEqual(scan(snapshot, allow)[0].rule, 'pth-import')
    def test_allow_wheel_member_with_exclamation_does_not_match_suffix(self) -> None:
        allow = {('hook.pth', hashlib.sha256(b'import x').hexdigest())}
        snapshot = load_wheel('prefix!wheel.whl', wheel([('prefix!hook.pth', b'import x')]))
        self.assertEqual(scan(snapshot, allow)[0].rule, 'pth-import')
    def test_allow_wheel_name_with_exclamation_matches_member(self) -> None:
        allow = {('hook.pth', hashlib.sha256(b'import x').hexdigest())}
        snapshot = load_wheel('prefix!wheel.whl', wheel([('hook.pth', b'import x')]))
        self.assertEqual(scan(snapshot, allow)[0].rule, 'allowed')
    def test_allow_never_clears_unknown(self) -> None:
        allow = {('x.pth', hashlib.sha256(b'import;os').hexdigest())}
        self.assertEqual(scan(Snapshot([('x.pth', 'pth', b'import;os')], []), allow)[0].rule, 'unknown')
    def test_allow_malformed_line_value_error(self) -> None:
        with self.assertRaises(ValueError):
            parse_allowlist('bad')
    def test_allow_comment_and_blank_skipped(self) -> None:
        self.assertEqual(parse_allowlist('# comment\r\n\r\n'), set())


class ReportTests(unittest.TestCase):
    def test_render_no_findings(self) -> None:
        self.assertEqual(render([], 1), ('no findings (1 files scanned)\n', 0))
    def test_render_findings_and_summary(self) -> None:
        self.assertEqual(render([Finding('x', 2, 'unknown', 'detail')], 1), ('x:2: unknown: detail\nfindings: 1, allowed: 0 (1 files scanned)\n', 1))
    def test_render_only_allowed_exit_0(self) -> None:
        self.assertEqual(render([Finding('x', 1, 'allowed', 'ok')], 1)[1], 0)
    def test_sort_order(self) -> None:
        notes = [Finding('z', 0, 'unknown', ''), Finding('a', 1, 'allowed', ''), Finding('a', 1, 'unknown', '')]
        self.assertEqual([f.rule for f in scan(Snapshot([], notes), set())], ['unknown', 'allowed', 'unknown'])
    def test_path_with_control_char_escaped(self) -> None:
        self.assertTrue(render([Finding('x\ny', 0, 'unknown', '')], 1)[0].startswith('x\\ny:0:'))


class CliTests(unittest.TestCase):
    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(run_cli(['samples/clean']), (0, 'no findings (1 files scanned)\n', ''))
    def test_cli_hook_exit_1(self) -> None:
        self.assertEqual(run_cli(['samples/hook']), (1, 'hook_demo.pth:3: pth-import: .pth line runs code at every Python start\nfindings: 1, allowed: 0 (1 files scanned)\n', ''))
    def test_cli_start_exit_1(self) -> None:
        self.assertEqual(run_cli(['samples/start'])[0], 1)
    def test_cli_allow_exit_0(self) -> None:
        self.assertEqual(run_cli(['--allow', 'samples/allow.txt', 'samples/hook'])[0], 0)
    def test_cli_no_args(self) -> None:
        self.assertEqual(run_cli([])[0], 2)
    def test_cli_two_targets(self) -> None:
        self.assertEqual(run_cli(['samples/clean', 'samples/hook'])[0], 2)
    def test_cli_dash_target(self) -> None:
        self.assertEqual(run_cli(['-x'])[0], 2)
    def test_cli_missing_target(self) -> None:
        self.assertEqual(run_cli(['samples/missing'])[0], 2)
    def test_cli_non_whl_file(self) -> None:
        self.assertEqual(run_cli(['samples/allow.txt'])[0], 2)
    def test_cli_missing_allow_file(self) -> None:
        self.assertEqual(run_cli(['--allow', 'samples/missing', 'samples/clean'])[0], 2)
    def test_cli_bad_allowlist_line(self) -> None:
        self.assertEqual(run_cli(['--allow', 'samples/hook/hook_demo.pth', 'samples/clean'])[2], 'error: allowlist line 2 is malformed\n')
    def test_cli_empty_stdout_on_error(self) -> None:
        code, out, err = run_cli(['samples/missing'])
        self.assertEqual((code, out), (2, ''))
        self.assertTrue(err.startswith('error: '))
        self.assertEqual(len(err.splitlines()), 1)
