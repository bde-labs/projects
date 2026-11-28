import io
import json
import unittest
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import patch

from run_band_check.load import InputError, Run, parse_runs, read_text
from run_band_check.analyze import TaskResult, analyze
from run_band_check.report import percent, render
from run_band_check.cli import main


def line(**changes: Any) -> str:
    obj = {'task_id': 't-a', 'run_id': 'r1', 'passed': True, 'termination': 'completed', 'tool_calls': 12, 'config': {'model': 'x'}}  # type: Dict[str, Any]
    obj.update(changes)
    return json.dumps(obj)


def run(passed: bool = True, termination: str = 'completed', tool_calls: int = 12, config: Optional[Dict[str, Any]] = None, task: str = 't-a') -> Run:
    return Run(task, passed, termination, tool_calls, {'model': 'x'} if config is None else config)


def cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err)
    return code, out.getvalue(), err.getvalue()


class LoadingTests(unittest.TestCase):
    def assert_error(self, text: str, message: str) -> None:
        with self.assertRaises(InputError) as error:
            parse_runs(text)
        self.assertEqual(str(error.exception), message)

    def test_parse_ok_fields(self) -> None:
        self.assertEqual(parse_runs(line()), [run()])
    def test_parse_empty_line_skipped_and_numbers_count_it(self) -> None:
        self.assert_error('\n' + line() + '\n!', 'line 3: not valid JSON')
    def test_parse_crlf_line_ok(self) -> None:
        self.assertEqual(parse_runs(line() + '\r\n'), [run()])
    def test_parse_extra_keys_ignored(self) -> None:
        self.assertEqual(parse_runs(line(extra=42)), [run()])
    def test_parse_invalid_json(self) -> None:
        self.assert_error('{', 'line 1: not valid JSON')
    def test_parse_nan_rejected(self) -> None:
        self.assert_error('{"x":NaN}', 'line 1: not valid JSON')
    def test_parse_not_an_object(self) -> None:
        self.assert_error('[]', 'line 1: not a JSON object')
    def test_parse_missing_task_id(self) -> None:
        self.assert_error('{}', 'line 1: missing or invalid task_id')
    def test_parse_task_id_bad_characters(self) -> None:
        self.assert_error(line(task_id='a b'), 'line 1: missing or invalid task_id')
    def test_parse_passed_not_bool(self) -> None:
        self.assert_error(line(passed=1), 'line 1: missing or invalid passed')
    def test_parse_tool_calls_bool_rejected(self) -> None:
        self.assert_error(line(tool_calls=True), 'line 1: missing or invalid tool_calls')
    def test_parse_tool_calls_negative_rejected(self) -> None:
        self.assert_error(line(tool_calls=-1), 'line 1: missing or invalid tool_calls')
    def test_parse_termination_not_string(self) -> None:
        self.assert_error(line(termination=1), 'line 1: missing or invalid termination')
    def test_parse_config_not_object(self) -> None:
        self.assert_error(line(config=[]), 'line 1: missing or invalid config')
    def test_parse_duplicate_run(self) -> None:
        self.assert_error(line() + '\n' + line(), 'line 2: duplicate task_id and run_id')
    def test_parse_no_runs(self) -> None:
        self.assert_error('\n\r\n', 'no runs')
    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text('unused', lambda path, limit: b'\xef\xbb\xbfabc'), 'abc')
    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is not valid UTF-8'):
            read_text('unused', lambda path, limit: b'\xff')
    def test_read_exactly_8388608_bytes_ok(self) -> None:
        self.assertEqual(len(read_text('unused', lambda path, limit: b'a' * 8388608)), 8388608)
    def test_read_8388609_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is too large'):
            read_text('unused', lambda path, limit: b'a' * limit)
    def test_read_oserror_raises(self) -> None:
        def fail(path: str, limit: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read file'):
            read_text('unused', fail)


class VerdictTests(unittest.TestCase):
    def result(self, runs: List[Run], minimum: int = 5) -> TaskResult:
        return analyze(runs, minimum)[0]
    def test_all_pass_stable_pass(self) -> None:
        self.assertEqual(self.result([run()] * 5).verdict, 'stable-pass')
    def test_all_fail_stable_fail(self) -> None:
        self.assertEqual(self.result([run(False)] * 5).verdict, 'stable-fail')
    def test_mixed_outcomes_varied(self) -> None:
        self.assertEqual(self.result([run()] * 3 + [run(False)] * 2).verdict, 'varied')
    def test_varied_below_min_runs_is_still_varied(self) -> None:
        self.assertEqual(self.result([run(), run(False)]).verdict, 'varied')
    def test_infra_nonzero_termination_excluded(self) -> None:
        self.assertEqual(self.result([run(termination='sandbox_died')]).infra, 1)
    def test_infra_zero_tool_calls_excluded(self) -> None:
        self.assertEqual(self.result([run(tool_calls=0)]).n, 0)
    def test_four_passes_one_infra_is_stable_pass_4_of_4(self) -> None:
        text = '\n'.join(line(run_id='r%d' % i) for i in range(1, 5)) + '\n' + line(run_id='r5', passed=False, termination='sandbox_died', tool_calls=0)
        result = self.result(parse_runs(text), 4)
        self.assertEqual(result, TaskResult('t-a', 'stable-pass', 4, 4, 1, []))
        self.assertTrue(render([result])[0].startswith('t-a: stable-pass 4/4 infra=1\n'))
    def test_too_few_runs_insufficient_not_stable_pass(self) -> None:
        self.assertEqual(self.result([run()] * 4).verdict, 'insufficient-runs')
    def test_too_few_failing_runs_insufficient(self) -> None:
        self.assertEqual(self.result([run(False)] * 4).verdict, 'insufficient-runs')
    def test_min_runs_override(self) -> None:
        self.assertEqual(self.result([run()] * 3, 3).verdict, 'stable-pass')
    def test_zero_valid_runs_insufficient(self) -> None:
        self.assertEqual(self.result([run(tool_calls=0)]).verdict, 'insufficient-runs')
    def test_mixed_config_names_keys(self) -> None:
        self.assertEqual(self.result([run(config={'b': 1, 'a': 1}), run(config={'b': 2, 'a': 2})]).differing, ['a', 'b'])
    def test_mixed_config_beats_varied(self) -> None:
        self.assertEqual(self.result([run(config={'a': 1}), run(False, config={'a': 2})]).verdict, 'mixed-config')
    def test_config_key_missing_in_one_run_differs(self) -> None:
        self.assertEqual(self.result([run(config={'a': None}), run(config={})]).differing, ['a'])
    def test_config_nested_key_order_ignored(self) -> None:
        self.assertEqual(self.result([run(config={'a': {'x': 1, 'y': 2}}), run(config={'a': {'y': 2, 'x': 1}})]).differing, [])
    def test_config_int_vs_float_differ(self) -> None:
        self.assertEqual(self.result([run(config={'a': 600}), run(config={'a': 600.0})]).differing, ['a'])
    def test_config_ignores_infra_runs(self) -> None:
        self.assertEqual(self.result([run(config={'a': 1}), run(tool_calls=0, config={'a': 2})]).differing, [])
    def test_results_sorted_by_task_id(self) -> None:
        self.assertEqual([r.task_id for r in analyze([run(task='z'), run(task='a')], 1)], ['a', 'z'])


class ReportTests(unittest.TestCase):
    def test_percent_rounding_half_up(self) -> None:
        self.assertEqual([percent(11, 18), percent(1, 16), percent(2, 5), percent(1, 1), percent(0, 4)], ['61.1%', '6.3%', '40.0%', '100.0%', '0.0%'])
    def test_percent_zero_denominator(self) -> None:
        self.assertEqual(percent(0, 0), 'n/a')
    def test_summary_counts_and_rates(self) -> None:
        text, code = render([TaskResult('a', 'stable-pass', 5, 5, 0, []), TaskResult('b', 'stable-fail', 0, 5, 0, [])])
        self.assertIn('summary: 2 tasks; stable-pass=1 stable-fail=1 varied=0 insufficient-runs=0 mixed-config=0; mean single-run pass rate 50.0%; all-valid-runs-passed 50.0%\n', text)
        self.assertEqual(code, 0)
    def test_summary_excludes_mixed_config_from_rates(self) -> None:
        text, _ = render([TaskResult('a', 'stable-pass', 1, 1, 0, []), TaskResult('b', 'mixed-config', 0, 10, 0, ['x'])])
        self.assertIn('mean single-run pass rate 100.0%; all-valid-runs-passed 50.0%', text)
    def test_render_mixed_config_line(self) -> None:
        text, _ = render([TaskResult('a', 'mixed-config', 1, 2, 3, ['x', 'y'])])
        self.assertTrue(text.startswith('a: mixed-config differing=x,y infra=3\n'))
    def test_render_exit_codes(self) -> None:
        for verdict in ('varied', 'insufficient-runs', 'mixed-config'):
            self.assertEqual(render([TaskResult('a', verdict, 1, 2, 0, ['x'])])[1], 1)
    def test_stable_fail_alone_exit_0(self) -> None:
        self.assertEqual(render([TaskResult('a', 'stable-fail', 0, 5, 0, [])])[1], 0)
    def test_key_with_control_char_escaped(self) -> None:
        self.assertIn('differing=a\\nb', render([TaskResult('a', 'mixed-config', 0, 1, 0, ['a\nb'])])[0])
    def test_render_never_prints_log_path(self) -> None:
        self.assertNotIn('samples/', render([TaskResult('a', 'stable-pass', 1, 1, 0, [])])[0])


class CliTests(unittest.TestCase):
    def assert_cli_error(self, args: List[str], message: str) -> None:
        self.assertEqual(cli(args), (2, '', 'error: ' + message + '\n'))
    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(cli(['samples/clean.jsonl']), (0, 't-alpha: stable-pass 5/5 infra=0\nt-bravo: stable-fail 0/5 infra=0\nsummary: 2 tasks; stable-pass=1 stable-fail=1 varied=0 insufficient-runs=0 mixed-config=0; mean single-run pass rate 50.0%; all-valid-runs-passed 50.0%\n', ''))
    def test_cli_messy_exit_1(self) -> None:
        self.assertEqual(cli(['samples/messy.jsonl']), (1, 't-alpha: stable-pass 5/5 infra=1\nt-bravo: varied 3/5 infra=0\nt-charlie: insufficient-runs 3/3 infra=0\nt-delta: mixed-config differing=time_limit_s infra=0\nt-echo: stable-fail 0/5 infra=0\nsummary: 5 tasks; stable-pass=1 stable-fail=1 varied=1 insufficient-runs=1 mixed-config=1; mean single-run pass rate 61.1%; all-valid-runs-passed 40.0%\n', ''))
    def test_cli_min_runs_override_changes_verdict(self) -> None:
        self.assertIn('t-charlie: stable-pass 3/3 infra=0\n', cli(['--min-runs', '3', 'samples/messy.jsonl'])[1])
    def test_cli_option_before_and_after_path(self) -> None:
        self.assertEqual(cli(['--min-runs', '3', 'samples/messy.jsonl']), cli(['samples/messy.jsonl', '--min-runs', '3']))
    def test_cli_no_args(self) -> None:
        self.assert_cli_error([], 'expected one LOG path')
    def test_cli_two_paths(self) -> None:
        self.assert_cli_error(['a', 'b'], 'expected one LOG path')
    def test_cli_unknown_option(self) -> None:
        self.assert_cli_error(['--other'], 'unknown option')
    def test_cli_dash_path(self) -> None:
        self.assert_cli_error(['-file'], 'unknown option')
    def test_cli_min_runs_missing_value(self) -> None:
        self.assert_cli_error(['--min-runs'], '--min-runs needs a whole number from 1 to 1000')
    def test_cli_min_runs_zero(self) -> None:
        self.assert_cli_error(['--min-runs', '0'], '--min-runs needs a whole number from 1 to 1000')
    def test_cli_min_runs_1001(self) -> None:
        self.assert_cli_error(['--min-runs', '1001'], '--min-runs needs a whole number from 1 to 1000')
    def test_cli_min_runs_repeated(self) -> None:
        self.assert_cli_error(['--min-runs', '1', '--min-runs', '2'], 'repeated option')
    def test_cli_missing_file(self) -> None:
        self.assert_cli_error(['samples/does-not-exist.jsonl'], 'cannot read file')
    def test_cli_bad_line_error_has_line_number(self) -> None:
        with patch('run_band_check.cli.read_text', return_value='\n{'):
            self.assert_cli_error(['unused'], 'line 2: not valid JSON')
    def test_cli_empty_stdout_on_error(self) -> None:
        self.assertEqual(cli(['--bad'])[1], '')
