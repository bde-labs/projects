import io
import unittest
from typing import Any, Dict, List, Tuple
from unittest.mock import patch
from tool_manifest_drift_check.load import InputError, load_snapshot, read_text
from tool_manifest_drift_check.compare import Result, compare
from tool_manifest_drift_check.report import render
from tool_manifest_drift_check.cli import main


def tool(name: Any, **fields: Any) -> Dict[str, Any]:
    return dict(name=name, **fields)


def findings(old: List[Dict[str, Any]], new: List[Dict[str, Any]], strict: bool = False) -> List[str]:
    return compare(old, new, strict).findings


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err)
    return code, out.getvalue(), err.getvalue()


class LoadingTests(unittest.TestCase):
    def error(self, text: str, message: str, label: str = 'pinned') -> None:
        with self.assertRaisesRegex(InputError, '^' + message + r'\Z'):
            load_snapshot(text, label)
    def test_load_ok_returns_tools(self) -> None:
        self.assertEqual(load_snapshot('{"tools":[{"name":"x"}]}', 'pinned'), [{'name': 'x'}])
    def test_load_invalid_json(self) -> None: self.error('{', 'pinned not valid JSON')
    def test_load_nan_rejected(self) -> None: self.error('{"tools":[],"x":NaN}', 'pinned not valid JSON')
    def test_load_repeated_key_rejected(self) -> None: self.error('{"tools":[{"x":1,"x":2}]}', 'pinned duplicate JSON key')
    def test_load_top_level_not_object(self) -> None: self.error('[]', 'pinned not a tools/list result')
    def test_load_tools_not_list(self) -> None: self.error('{"tools":{}}', 'pinned not a tools/list result')
    def test_load_tool_not_object_names_position(self) -> None: self.error('{"tools":[{},1]}', 'pinned tool 2 is not an object')
    def test_load_annotations_not_object(self) -> None: self.error('{"tools":[{"annotations":null}]}', 'pinned tool 1: annotations is not an object')
    def test_load_hint_not_bool(self) -> None: self.error('{"tools":[{"annotations":{"readOnlyHint":1}}]}', 'pinned tool 1: invalid hint value')
    def test_load_other_annotation_keys_accepted(self) -> None: self.assertEqual(load_snapshot('{"tools":[{"annotations":{"x":1}}]}', 'current')[0]['annotations'], {'x': 1})
    def test_load_error_has_label(self) -> None: self.error('{', 'current not valid JSON', 'current')


class ReadTests(unittest.TestCase):
    def test_read_bom_removed(self) -> None: self.assertEqual(read_text('x', lambda p, n: b'\xef\xbb\xbfhello'), 'hello')
    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is not valid UTF-8'): read_text('x', lambda p, n: b'\xff')
    def test_read_exactly_4194304_bytes_ok(self) -> None: self.assertEqual(len(read_text('x', lambda p, n: b'a' * 4194304)), 4194304)
    def test_read_4194305_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is too large'): read_text('x', lambda p, n: b'a' * n)
    def test_read_oserror_raises(self) -> None:
        def fail(p: str, n: int) -> bytes: raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read file'): read_text('x', fail)


class NameTests(unittest.TestCase):
    def test_name_valid_ok(self) -> None: self.assertEqual(findings([], [tool('A-z_0.9')]), ['added: A-z_0.9'])
    def test_name_empty_is_bad(self) -> None: self.assertEqual(findings([], [tool('')]), ['bad-name: current tool 1'])
    def test_name_129_chars_is_bad(self) -> None: self.assertEqual(findings([], [tool('a' * 129)]), ['bad-name: current tool 1'])
    def test_name_128_chars_ok(self) -> None: self.assertEqual(findings([], [tool('a' * 128)]), ['added: ' + 'a' * 128])
    def test_name_space_is_bad(self) -> None: self.assertEqual(findings([], [tool('a b')]), ['bad-name: current tool 1'])
    def test_name_missing_is_bad(self) -> None: self.assertEqual(findings([], [{}]), ['bad-name: current tool 1'])
    def test_name_not_string_is_bad(self) -> None: self.assertEqual(findings([], [tool(1)]), ['bad-name: current tool 1'])
    def test_name_trailing_newline_is_bad(self) -> None: self.assertEqual(findings([], [tool('a\n')]), ['bad-name: current tool 1'])
    def test_bad_name_reports_position_not_name(self) -> None: self.assertEqual(findings([], [tool('ok'), tool('secret name')]), ['bad-name: current tool 2', 'added: ok'])
    def test_duplicate_name_in_pinned(self) -> None: self.assertEqual(findings([tool('x'), tool('x')], []), ['duplicate-name: pinned x'])
    def test_duplicate_name_in_current(self) -> None: self.assertEqual(findings([], [tool('x'), tool('x')]), ['duplicate-name: current x'])
    def test_duplicate_not_reported_as_added_or_removed(self) -> None:
        self.assertEqual(findings([tool('x')], [tool('x'), tool('x')]), ['duplicate-name: current x'])
        self.assertEqual(findings([tool('x'), tool('x')], [tool('x')]), ['duplicate-name: pinned x'])
    def test_added_tool(self) -> None: self.assertEqual(findings([], [tool('x')]), ['added: x'])
    def test_removed_tool(self) -> None: self.assertEqual(findings([tool('x')], []), ['removed: x'])
    def test_added_and_removed_sorted_by_name(self) -> None: self.assertEqual(findings([tool('z'), tool('a')], [tool('y'), tool('b')]), ['removed: a', 'removed: z', 'added: b', 'added: y'])


class ChangeTests(unittest.TestCase):
    def check_field(self, old: Dict[str, Any], new: Dict[str, Any], field: str) -> None:
        self.assertEqual(findings([dict(name='x', **old)], [dict(name='x', **new)]), ['changed: x fields=' + field])
    def test_changed_description(self) -> None: self.check_field({'description': 'a'}, {'description': 'b'}, 'description')
    def test_changed_title_removed(self) -> None: self.check_field({'title': 'a'}, {}, 'title')
    def test_changed_input_schema(self) -> None: self.check_field({'inputSchema': {}}, {'inputSchema': {'type': 'string'}}, 'inputSchema')
    def test_changed_output_schema_added(self) -> None: self.check_field({}, {'outputSchema': {}}, 'outputSchema')
    def test_changed_other_key_prints_no_key_name(self) -> None: self.check_field({}, {'secret': 'value'}, 'other')
    def test_changed_fields_in_fixed_order(self) -> None: self.check_field({}, {'outputSchema': {}, 'description': '', 'title': '', 'inputSchema': {}, 'x': 1}, 'title,description,inputSchema,outputSchema,other')
    def test_key_reorder_gives_no_finding(self) -> None: self.assertEqual(findings([tool('x', inputSchema={'a': 1, 'b': 2})], [tool('x', inputSchema={'b': 2, 'a': 1})]), [])
    def test_int_vs_float_differs(self) -> None: self.check_field({'inputSchema': {'x': 1}}, {'inputSchema': {'x': 1.0}}, 'inputSchema')


class AnnotationTests(unittest.TestCase):
    def test_hint_flip_reported(self) -> None: self.assertEqual(findings([tool('x', annotations={'readOnlyHint': True})], [tool('x')]), ['annotation-changed: x readOnlyHint: true -> false'])
    def test_hint_absent_to_explicit_default_no_finding(self) -> None: self.assertEqual(findings([tool('x')], [tool('x', annotations={'readOnlyHint': False})]), [])
    def test_hint_absent_to_false_destructive_reported(self) -> None: self.assertEqual(findings([tool('x')], [tool('x', annotations={'destructiveHint': False})]), ['annotation-changed: x destructiveHint: true -> false'])
    def test_hint_defaults_are_the_four_listed(self) -> None:
        self.assertEqual(findings([tool('x')], [tool('x', annotations={'readOnlyHint': False, 'destructiveHint': True, 'idempotentHint': False, 'openWorldHint': True})]), [])
        self.assertEqual(len(findings([tool('x')], [tool('x', annotations={'readOnlyHint': True, 'destructiveHint': False, 'idempotentHint': True, 'openWorldHint': False})])), 4)
    def test_other_annotation_key_changed_line(self) -> None: self.assertEqual(findings([tool('x')], [tool('x', annotations={'secret': 1})]), ['annotation-changed: x other annotations changed'])
    def test_annotations_absent_equals_empty(self) -> None: self.assertEqual(findings([tool('x')], [tool('x', annotations={})]), [])


class SchemaTests(unittest.TestCase):
    def test_open_schema_warning_without_strict(self) -> None: self.assertEqual(compare([], [tool('x', inputSchema={'type': 'object'})], False).warnings, ['warning: open-schema: x'])
    def test_open_schema_finding_with_strict(self) -> None: self.assertIn('open-schema: x', findings([], [tool('x', inputSchema={'type': 'object'})], True))
    def test_additional_properties_false_is_closed(self) -> None: self.assertEqual(compare([], [tool('x', inputSchema={'type': 'object', 'additionalProperties': False})], False).warnings, [])
    def test_additional_properties_true_is_open(self) -> None: self.assertEqual(compare([], [tool('x', inputSchema={'type': 'object', 'additionalProperties': True})], False).warnings, ['warning: open-schema: x'])
    def test_non_object_schema_type_not_checked(self) -> None: self.assertEqual(compare([], [tool('x', inputSchema={'type': 'string'})], False).warnings, [])
    def test_only_top_level_checked(self) -> None: self.assertEqual(compare([], [tool('x', inputSchema={'type': 'object', 'additionalProperties': False, 'properties': {'x': {'type': 'object'}}})], False).warnings, [])
    def test_open_schema_only_for_current_tools(self) -> None: self.assertEqual(compare([tool('x', inputSchema={'type': 'object'})], [], False).warnings, [])


class ReportTests(unittest.TestCase):
    def test_render_no_findings(self) -> None: self.assertEqual(render(Result([], []), 1, 2), ('summary: 0 findings, 0 warnings (1 pinned tools, 2 current tools)\n', 0))
    def test_render_findings_and_summary(self) -> None: self.assertEqual(render(Result(['added: x'], []), 0, 1), ('added: x\nsummary: 1 findings, 0 warnings (0 pinned tools, 1 current tools)\n', 1))
    def test_finding_group_order(self) -> None:
        old = [tool('z'), tool('a', description='old', annotations={'readOnlyHint': True}), tool('dup'), tool('dup'), tool('bad name')]
        new = [tool('b', inputSchema={'type': 'object'}), tool('a', description='new'), tool('dup'), tool('dup'), tool('bad name')]
        self.assertEqual(findings(old, new, True), ['bad-name: pinned tool 5', 'bad-name: current tool 5', 'duplicate-name: pinned dup', 'duplicate-name: current dup', 'removed: z', 'added: b', 'changed: a fields=description', 'annotation-changed: a readOnlyHint: true -> false', 'open-schema: b'])
    def test_warnings_only_exit_0(self) -> None: self.assertEqual(render(Result([], ['warning: open-schema: x']), 0, 1)[1], 0)
    def test_render_never_prints_values(self) -> None:
        output, _ = render(compare([tool('x', description='secret')], [tool('x', description='private')], False), 1, 1)
        self.assertNotIn('secret', output); self.assertNotIn('private', output)


class CliTests(unittest.TestCase):
    def sample(self, name: str, expected: str, code: int, strict: bool = False) -> None:
        args = (['--strict'] if strict else []) + ['samples/pinned.json' if name != 'open' else 'samples/open.json', 'samples/' + name + '.json']
        self.assertEqual(run_cli(args), (code, expected, ''))
    def test_cli_same_exit_0(self) -> None: self.sample('same', 'summary: 0 findings, 0 warnings (3 pinned tools, 3 current tools)\n', 0)
    def test_cli_drift_exit_1(self) -> None: self.sample('drift', 'removed: note_list\nadded: note_export\nchanged: note_read fields=title,description,other\nchanged: note_write fields=inputSchema\nannotation-changed: note_read readOnlyHint: true -> false\nannotation-changed: note_write destructiveHint: true -> false\nsummary: 6 findings, 0 warnings (3 pinned tools, 3 current tools)\n', 1)
    def test_cli_names_exit_1(self) -> None: self.sample('names', 'bad-name: current tool 3\nbad-name: current tool 4\nduplicate-name: current note_read\nremoved: note_list\nremoved: note_write\nadded: note_ok\nsummary: 6 findings, 0 warnings (3 pinned tools, 5 current tools)\n', 1)
    def test_cli_open_exit_0(self) -> None: self.sample('open', 'warning: open-schema: note_write\nsummary: 0 findings, 1 warnings (3 pinned tools, 3 current tools)\n', 0)
    def test_cli_open_strict_exit_1(self) -> None: self.sample('open', 'open-schema: note_write\nsummary: 1 findings, 0 warnings (3 pinned tools, 3 current tools)\n', 1, True)
    def test_cli_strict_flag_any_position(self) -> None:
        paths = ['samples/open.json', 'samples/open.json']
        for i in range(3):
            args = paths[:i] + ['--strict'] + paths[i:]
            self.assertEqual(run_cli(args)[0], 1)
    def test_cli_no_args(self) -> None: self.assertEqual(run_cli([]), (2, '', 'error: expected PINNED and CURRENT paths\n'))
    def test_cli_one_path(self) -> None: self.assertEqual(run_cli(['a'])[2], 'error: expected PINNED and CURRENT paths\n')
    def test_cli_three_paths(self) -> None: self.assertEqual(run_cli(['a', 'b', 'c'])[2], 'error: expected PINNED and CURRENT paths\n')
    def test_cli_unknown_option(self) -> None: self.assertEqual(run_cli(['--bad'])[2], 'error: unknown option\n')
    def test_cli_dash_path(self) -> None: self.assertEqual(run_cli(['-file', 'b'])[2], 'error: unknown option\n')
    def test_cli_missing_file(self) -> None: self.assertEqual(run_cli(['samples/pinned.json', 'missing'])[2], 'error: current cannot read file\n')
    def test_cli_pinned_checked_first(self) -> None:
        with patch('tool_manifest_drift_check.cli.read_text', return_value='{') as reader:
            self.assertEqual(run_cli(['first', 'second'])[2], 'error: pinned not valid JSON\n')
            self.assertEqual(reader.call_count, 1)
    def test_cli_empty_stdout_on_error(self) -> None: self.assertEqual(run_cli(['missing', 'also-missing'])[1], '')
