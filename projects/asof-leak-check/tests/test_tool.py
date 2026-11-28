import io
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Tuple
from unittest.mock import patch
from asof_leak_check.timeparse import parse_timestamp, parse_period_end, parse_value
from asof_leak_check.load import InputError, parse_csv, read_text
from asof_leak_check.check import Finding, check_rows
from asof_leak_check.report import render
from asof_leak_check.cli import main

V = ['a', 'x', '2026-01-01', '100', '2026-02-01T00:00:00Z']
F = ['a', '2026-03-01T00:00:00Z', 'x', '100']


class Tests(unittest.TestCase):
    def test_ts_z(self) -> None:
        self.assertEqual(parse_timestamp('2026-01-01T00:00:00Z'), datetime(2026, 1, 1, tzinfo=timezone.utc))
    def test_ts_numeric_offset_converts_to_utc(self) -> None:
        self.assertEqual(parse_timestamp('2026-01-01T01:00:00+01:00'), parse_timestamp('2026-01-01T00:00:00Z'))
    def test_ts_fraction_digits_one_to_six(self) -> None:
        for n in range(1, 7):
            self.assertEqual(parse_timestamp('2026-01-01T00:00:00.' + '1' * n + 'Z').microsecond, int(('1' * n).ljust(6, '0')))
    def test_ts_seven_fraction_digits_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T00:00:00.1234567Z'))
    def test_ts_no_offset_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T00:00:00'))
    def test_ts_space_separator_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01 00:00:00Z'))
    def test_ts_lowercase_t_or_z_invalid(self) -> None:
        for s in ('2026-01-01t00:00:00Z', '2026-01-01T00:00:00z'):
            self.assertIsNone(parse_timestamp(s))
    def test_ts_impossible_date_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-02-30T00:00:00Z'))
    def test_ts_hour_24_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T24:00:00Z'))
    def test_ts_leap_second_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T00:00:60Z'))
    def test_ts_offset_hours_over_23_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T00:00:00+24:00'))
    def test_ts_trailing_newline_invalid(self) -> None:
        self.assertIsNone(parse_timestamp('2026-01-01T00:00:00Z\n'))
    def test_period_end_date_is_midnight_utc(self) -> None:
        self.assertEqual(parse_period_end('2026-01-01'), datetime(2026, 1, 1, tzinfo=timezone.utc))
    def test_period_end_bad_date_invalid(self) -> None:
        self.assertIsNone(parse_period_end('2026-02-30'))
    def test_period_end_timestamp_accepted(self) -> None:
        self.assertEqual(parse_period_end('2026-01-01T00:00:00Z'), parse_timestamp('2026-01-01T00:00:00Z'))
    def test_value_decimal_ok(self) -> None:
        self.assertEqual(parse_value('12.5'), Decimal('12.5'))
    def test_value_equal_ignores_trailing_zero(self) -> None:
        self.assertEqual(parse_value('100.50'), parse_value('100.5'))
    def test_value_nan_invalid(self) -> None:
        for s in ('NaN', 'sNaN'):
            self.assertIsNone(parse_value(s))
    def test_value_infinity_invalid(self) -> None:
        self.assertIsNone(parse_value('Infinity'))
    def test_value_text_invalid(self) -> None:
        self.assertIsNone(parse_value('abc'))
    def test_csv_ok(self) -> None:
        self.assertEqual(parse_csv('a,b\n1,2\n', ['a', 'b']), [['1', '2']])
    def test_csv_header_only_is_empty(self) -> None:
        self.assertEqual(parse_csv('a,b\n', ['a', 'b']), [])
    def test_csv_wrong_header_raises(self) -> None:
        with self.assertRaises(InputError): parse_csv('a,c\n', ['a', 'b'])
    def test_csv_header_case_sensitive(self) -> None:
        with self.assertRaises(InputError): parse_csv('A,b\n', ['a', 'b'])
    def test_csv_short_record_raises(self) -> None:
        with self.assertRaises(InputError): parse_csv('a,b\n1\n', ['a', 'b'])
    def test_csv_long_record_raises(self) -> None:
        with self.assertRaises(InputError): parse_csv('a,b\n1,2,3\n', ['a', 'b'])
    def test_csv_quoted_comma_one_field(self) -> None:
        self.assertEqual(parse_csv('a,b\n"1,2",3\n', ['a', 'b']), [['1,2', '3']])
    def test_csv_empty_text_raises(self) -> None:
        with self.assertRaises(InputError): parse_csv('', ['a'])
    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text('x', lambda p, n: b'\xef\xbb\xbfhello'), 'hello')
    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaises(InputError): read_text('x', lambda p, n: b'\xff')
    def test_read_exactly_16777216_bytes_ok(self) -> None:
        self.assertEqual(len(read_text('x', lambda p, n: b'a' * (n - 1))), 16777216)
    def test_read_16777217_bytes_raises(self) -> None:
        with self.assertRaises(InputError): read_text('x', lambda p, n: b'a' * n)
    def test_read_oserror_raises(self) -> None:
        with patch('asof_leak_check.load._read_bytes', side_effect=OSError):
            with self.assertRaises(InputError): read_text('x')
    def test_vintage_empty_available_at(self) -> None:
        self.assertEqual(check_rows([V[:4] + ['']], [], False)[0].reason, 'available_at is empty')
    def test_vintage_naive_available_at(self) -> None:
        self.assertEqual(check_rows([V[:4] + ['2026-02-01']], [], False)[0].kind, 'naive-time')
    def test_vintage_naive_period_end(self) -> None:
        self.assertEqual(check_rows([V[:2] + ['bad'] + V[3:]], [], False)[0].kind, 'naive-time')
    def test_vintage_bad_value(self) -> None:
        self.assertEqual(check_rows([V[:3] + ['NaN'] + V[4:]], [], False)[0].reason, 'value is not a finite decimal')
    def test_vintage_available_before_period_end_stays_usable(self) -> None:
        rows = check_rows([V[:2] + ['2026-03-01'] + V[3:]], [F], False)
        self.assertEqual([f.kind for f in rows], ['bad-vintage'])
    def test_vintage_unusable_row_not_matched(self) -> None:
        self.assertEqual(check_rows([V[:4] + ['']], [F], False)[-1].kind, 'unmatched')
    def test_feature_clean_no_finding(self) -> None:
        self.assertEqual(check_rows([V], [F], False), [])
    def test_feature_lookahead_reports_earliest_available_at(self) -> None:
        later = V[:4] + ['2026-04-01T00:00:00Z']
        earlier = V[:4] + ['2026-03-02T00:00:00Z']
        self.assertIn(earlier[4], check_rows([later, earlier], [F], False)[0].reason)
    def test_feature_earlier_matching_vintage_wins(self) -> None:
        self.assertEqual(check_rows([V, V[:4] + ['2026-04-01T00:00:00Z']], [F], False), [])
    def test_feature_restated_value_lookahead(self) -> None:
        self.assertEqual(check_rows([V, V[:3] + ['90', '2026-04-01T00:00:00Z']], [F[:3] + ['90']], False)[0].kind, 'lookahead')
    def test_feature_same_instant_reported(self) -> None:
        self.assertEqual(check_rows([V], [[F[0], V[4], F[2], F[3]]], False)[0].kind, 'same-instant')
    def test_feature_same_instant_allowed_with_flag(self) -> None:
        self.assertEqual(check_rows([V], [[F[0], V[4], F[2], F[3]]], True), [])
    def test_feature_unmatched_other_entity(self) -> None:
        self.assertEqual(check_rows([V], [['b'] + F[1:]], False)[0].kind, 'unmatched')
    def test_feature_unmatched_other_field(self) -> None:
        self.assertEqual(check_rows([V], [F[:2] + ['y', F[3]]], False)[0].kind, 'unmatched')
    def test_feature_unmatched_non_decimal_value(self) -> None:
        self.assertEqual(check_rows([V], [F[:3] + ['NaN']], False)[0].kind, 'unmatched')
    def test_feature_naive_decision_time_only_naive_finding(self) -> None:
        self.assertEqual([x.kind for x in check_rows([], [F[:1] + ['bad'] + F[2:]], False)], ['naive-time'])
    def test_feature_offset_decision_time_compared_in_utc(self) -> None:
        self.assertEqual(check_rows([V], [F[:1] + ['2026-01-31T19:00:00-05:00'] + F[2:]], False)[0].kind, 'same-instant')
    def test_feature_decimal_equality_100_50(self) -> None:
        self.assertEqual(check_rows([V[:3] + ['100.5'] + V[4:]], [F[:3] + ['100.50']], False), [])
    def test_render_no_findings(self) -> None:
        self.assertEqual(render([], ('v', 'f'), 1, 2), ('no findings (1 vintage rows, 2 feature rows)\n', 0))
    def test_render_findings_and_summary(self) -> None:
        self.assertEqual(render([Finding(1, 2, 'unmatched', 'no')], ('v', 'f'), 1, 2), ('f:2: unmatched: no\nfindings: 1 (1 vintage rows, 2 feature rows)\n', 1))
    def test_sort_order_file_row_kind(self) -> None:
        rows = check_rows([['a', 'x', 'bad', 'bad', 'bad']], [['a', 'bad', 'x', 'bad']], False)
        self.assertEqual([(f.file_index, f.kind) for f in rows], [(0, 'naive-time'), (0, 'naive-time'), (0, 'bad-vintage'), (1, 'naive-time')])
    def test_path_with_control_char_escaped(self) -> None:
        self.assertTrue(render([Finding(0, 1, 'unmatched', 'no')], ('a\nb', 'f'), 1, 0)[0].startswith('a\\nb:1:'))
    def test_render_never_prints_cell_text(self) -> None:
        findings = check_rows([V], [['secret', F[1], F[2], 'secret']], False)
        self.assertNotIn('secret', render(findings, ('v', 'f'), 1, 1)[0])
    def cli(self, args: List[str]) -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(args, out, err)
        return code, out.getvalue(), err.getvalue()
    def sample(self, name: str) -> List[str]:
        return ['samples/' + name + '/vintages.csv', 'samples/' + name + '/features.csv']
    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(self.cli(self.sample('clean')), (0, 'no findings (3 vintage rows, 3 feature rows)\n', ''))
    def test_cli_lookahead_exit_1(self) -> None:
        self.assertEqual(self.cli(self.sample('lookahead')), (1, 'samples/lookahead/features.csv:2: lookahead: value first available at 2026-08-05T20:00:00Z, after decision_time\nfindings: 1 (3 vintage rows, 2 feature rows)\n', ''))
    def test_cli_same_instant_exit_1(self) -> None:
        self.assertEqual(self.cli(self.sample('same-instant')), (1, 'samples/same-instant/features.csv:1: same-instant: matching vintage became available at decision_time\nfindings: 1 (1 vintage rows, 1 feature rows)\n', ''))
    def test_cli_same_instant_flag_exit_0(self) -> None:
        self.assertEqual(self.cli(['--allow-same-instant'] + self.sample('same-instant')), (0, 'no findings (1 vintage rows, 1 feature rows)\n', ''))
    def test_cli_mixed_exit_1(self) -> None:
        expected = ('samples/mixed/vintages.csv:2: bad-vintage: available_at is empty\n'
                    'samples/mixed/vintages.csv:3: bad-vintage: available_at is earlier than period_end\n'
                    'samples/mixed/vintages.csv:4: naive-time: available_at is not RFC 3339 with an explicit offset or Z\n'
                    'samples/mixed/features.csv:2: unmatched: no usable vintage has this entity, field and value\n'
                    'samples/mixed/features.csv:3: naive-time: decision_time is not RFC 3339 with an explicit offset or Z\n'
                    'samples/mixed/features.csv:4: unmatched: no usable vintage has this entity, field and value\n'
                    'findings: 6 (4 vintage rows, 5 feature rows)\n')
        self.assertEqual(self.cli(self.sample('mixed')), (1, expected, ''))
    def test_cli_flag_before_between_after_paths(self) -> None:
        paths = self.sample('same-instant')
        for args in ([ '--allow-same-instant'] + paths, paths[:1] + ['--allow-same-instant'] + paths[1:], paths + ['--allow-same-instant']):
            self.assertEqual(self.cli(args)[0], 0)
    def test_cli_no_args(self) -> None:
        self.assertEqual(self.cli([]), (2, '', 'error: expected VINTAGES and FEATURES paths\n'))
    def test_cli_one_path(self) -> None:
        self.assertEqual(self.cli(['x']), (2, '', 'error: expected VINTAGES and FEATURES paths\n'))
    def test_cli_three_paths(self) -> None:
        self.assertEqual(self.cli(['x', 'y', 'z']), (2, '', 'error: expected VINTAGES and FEATURES paths\n'))
    def test_cli_unknown_option(self) -> None:
        self.assertEqual(self.cli(['--unknown']), (2, '', 'error: unknown option\n'))
    def test_cli_dash_path(self) -> None:
        self.assertEqual(self.cli(['-file', 'x']), (2, '', 'error: unknown option\n'))
    def test_cli_missing_file(self) -> None:
        self.assertEqual(self.cli(['missing', 'missing']), (2, '', 'error: cannot read file\n'))
    def test_cli_wrong_header_file(self) -> None:
        self.assertEqual(self.cli([self.sample('clean')[1], self.sample('clean')[1]]), (2, '', 'error: wrong header or malformed CSV\n'))
    def test_cli_empty_stdout_on_error(self) -> None:
        with patch('asof_leak_check.cli.read_text', side_effect=InputError('file is not valid UTF-8')):
            self.assertEqual(self.cli(['a', 'b']), (2, '', 'error: file is not valid UTF-8\n'))
