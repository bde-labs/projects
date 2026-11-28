import io
import unittest
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from unittest.mock import patch
from draw_request_check.load import InputError, decode_text, read_text
from draw_request_check.draw import Draw, money, parse_csv
from draw_request_check.check import Finding, analyze, fmt
from draw_request_check.report import render
from draw_request_check.cli import main

HEADER = 'line,item,estimate,contract,pct_complete,previous,request,adjusted,draw_number,waived'


def make_draw(**changes: str) -> Draw:
    row = dict(line='1', item='Secret name', estimate='1500', contract='1200', pct_complete='50', previous='', request='600', adjusted='', draw_number='1', waived='')
    row.update(changes)
    total = dict(line='36', item='Totals', estimate='1500', contract='', pct_complete='', previous='0', request='600', adjusted='', draw_number='', waived='')
    return Draw(HEADER.split(','), {1: row, 36: total}, None)


def kinds(draw: Draw, program: Optional[str] = None) -> List[str]:
    return [f.kind for f in analyze(draw, program)]


def with_release(draw: Draw, total: str = '600', holdback: str = '60', net: str = '540') -> Draw:
    return Draw(draw.header, draw.rows, dict(total_this_draw=total, holdback=holdback, net_due=net))


def cli(args: List[str], data: bytes = b'') -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err, io.BytesIO(data))
    return code, out.getvalue(), err.getvalue()


class Tests(unittest.TestCase):
    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text('x', lambda p, n: b'\xef\xbb\xbfhello'), 'hello')
    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is not valid UTF-8'): decode_text(b'\xff')
    def test_read_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(decode_text(b'a' * 1048576)), 1048576)
    def test_read_1048577_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is too large'): read_text('x', lambda p, n: b'a' * n)
    def test_read_oserror_raises(self) -> None:
        def fail(path: str, size: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read input'): read_text('x', fail)
    def test_parse_ok(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n1,a,1,,100,,1,,1,\n').rows[1]['item'], 'a')
    def test_parse_empty_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is empty'): parse_csv('')
    def test_parse_missing_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'missing column line'): parse_csv('item')
    def test_parse_duplicate_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'duplicate column'): parse_csv('line,line')
    def test_parse_bad_csv_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid CSV'): parse_csv(HEADER + '\n"bad')
    def test_parse_wrong_field_count_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'wrong number'): parse_csv(HEADER + '\n1,a')
    def test_parse_line_zero_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'line numbers'): parse_csv(HEADER + '\n0,a,1,,1,,1,,1,')
    def test_parse_line_37_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'line numbers'): parse_csv(HEADER + '\n37,a,1,,1,,1,,1,')
    def test_parse_duplicate_line_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'duplicate line'): parse_csv(HEADER + '\n1,a,1,,1,,1,,1,\n1,a,1,,1,,1,,1,')
    def test_parse_release_section_ok(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n\ntotal_this_draw,1\nholdback,1\nnet_due,0\n').release['net_due'], '0')
    def test_parse_release_unknown_key_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'bad release'): parse_csv(HEADER + '\n\nunknown,1')
    def test_parse_release_missing_key_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'release section needs'): parse_csv(HEADER + '\n\nholdback,1')
    def test_parse_release_duplicate_key_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'bad release'): parse_csv(HEADER + '\n\nholdback,1\nholdback,2')
    def test_parse_no_release_is_none(self) -> None:
        self.assertIsNone(parse_csv(HEADER).release)
    def test_parse_quoted_commas_ok(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n1,"a,b",1,,1,,1,,1,').rows[1]['item'], 'a,b')
    def test_parse_crlf_ok(self) -> None:
        self.assertEqual(len(parse_csv(HEADER + '\r\n1,a,1,,1,,1,,1,\r\n').rows), 1)
    def test_parse_unicode_line_separator_not_a_line_break(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n1,a\u2028b,1,,1,,1,,1,').rows[1]['item'], 'a\u2028b')
    def test_render_no_findings(self) -> None:
        self.assertEqual(render([], 3), ('summary: 0 findings in 3 item lines\n', 0))
    def test_render_findings_and_summary(self) -> None:
        self.assertEqual(render([Finding(1, 'totals', 'x', 'bad')], 1), ('line 1: x: totals: bad\nsummary: 1 findings in 1 item lines\n', 1))
    def test_render_release_prefix(self) -> None:
        self.assertTrue(render([Finding(1000, 'holdback', 'holdback', 'bad')], 0)[0].startswith('release: holdback:'))
    def test_render_empty_column_form(self) -> None:
        self.assertTrue(render([Finding(36, 'totals', '', 'missing')], 0)[0].startswith('line 36: totals:'))
    def test_sort_line_then_kind_then_column(self) -> None:
        fs = analyze(make_draw(request='601', adjusted='700', previous='1'), None)
        self.assertEqual([f.kind for f in fs[:3]], ['request-cap', 'adjusted-not-above-request', 'first-draw-previous'])
        self.assertEqual([f.column for f in fs if f.line == 36 and f.kind == 'totals'], sorted(f.column for f in fs if f.line == 36 and f.kind == 'totals'))
    def test_fmt_pads_two_decimals(self) -> None:
        self.assertEqual([fmt(Decimal(x)) for x in ('600', '499.9', '0.001')], ['600.00', '499.90', '0.001'])
    def test_render_never_prints_item_names(self) -> None:
        self.assertNotIn('Secret name', render(analyze(make_draw(request='700'), None), 1)[0])
    def test_cli_first_draw_exit_0(self) -> None:
        self.assertEqual(cli(['samples/first-draw.csv']), (0, 'summary: 0 findings in 3 item lines\n', ''))
    def test_cli_second_draw_exit_0(self) -> None:
        self.assertEqual(cli(['samples/second-draw.csv']), (0, 'summary: 0 findings in 3 item lines\n', ''))
    def test_cli_waived_exit_0(self) -> None:
        self.assertEqual(cli(['samples/waived.csv']), (0, 'summary: 0 findings in 3 item lines\n', ''))
    def test_cli_second_standard_exit_0(self) -> None:
        self.assertEqual(cli(['--program', 'standard', 'samples/second-draw.csv']), (0, 'summary: 0 findings in 3 item lines\n', ''))
    def test_cli_stdin_dash(self) -> None:
        with open('samples/first-draw.csv', 'rb') as source: data = source.read()
        self.assertEqual(cli(['-'], data), (0, 'summary: 0 findings in 3 item lines\n', ''))
    def test_cli_program_bad_value(self) -> None:
        self.assertEqual(cli(['--program', 'other', 'x']), (2, '', 'error: --program must be limited or standard\n'))
    def test_cli_program_missing_value(self) -> None:
        self.assertEqual(cli(['--program']), (2, '', 'error: --program must be limited or standard\n'))
    def test_cli_no_file(self) -> None:
        self.assertEqual(cli([]), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_two_files(self) -> None:
        self.assertEqual(cli(['a', 'b']), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_unknown_option(self) -> None:
        self.assertEqual(cli(['--bad']), (2, '', 'error: unknown option\n'))
    def test_cli_missing_file(self) -> None:
        with patch('draw_request_check.cli.read_text', side_effect=InputError('cannot read input')):
            self.assertEqual(cli(['missing']), (2, '', 'error: cannot read input\n'))
    def test_cli_missing_column_exit_2(self) -> None:
        self.assertEqual(cli(['-'], b'item\n'), (2, '', 'error: missing column line\n'))
    def test_cli_empty_stdout_on_error(self) -> None:
        self.assertEqual(cli(['-'], b'\xff')[1], '')

BAD_OUTPUT = '''line 1: request: request-cap: previous plus request is 601.00 but the cap is 600.00
line 2: request: request-cap: previous plus request is 700.00 but the cap is 500.00
line 2: adjusted: adjusted-not-above-request: adjusted 700.00 is above request 600.00
line 2: previous: first-draw-previous: draw 1 has a previous amount
line 3: previous: previous-missing: draw 2 has no previous amount but the work is not 0 percent complete
line 4: waived: waived-not-complete: waived line is not 100 percent complete
line 5: estimate: bad-value: not a money amount
line 6: previous: previous-missing: draw 5 has no previous amount but the work is not 0 percent complete
line 36: adjusted: totals: line 36 is 2000.00 but lines 1 to 35 sum to 4221.00
line 36: previous: totals: line 36 is 0.00 but lines 1 to 35 sum to 100.00
line 36: request: totals: line 36 is 3000.00 but lines 1 to 35 sum to 4121.00
release: holdback: holdback: holdback 500.00 is outside 358.10 to 422.10
release: net_due: net-due: net due 3700.00 is not total 4221.00 minus holdback 500.00
summary: 13 findings in 6 item lines
'''


def test_cli_bad_exit_1(self: Tests) -> None:
    self.assertEqual(cli(['samples/bad.csv']), (1, BAD_OUTPUT, ''))


def test_cli_bad_limited_exit_1(self: Tests) -> None:
    expected = BAD_OUTPUT.replace('line 36: adjusted:', 'line 6: draw_number: draw-count: draw 5 is above the 4 allowed for limited\nline 36: adjusted:').replace('summary: 13 findings', 'summary: 14 findings')
    self.assertEqual(cli(['--program', 'limited', 'samples/bad.csv']), (1, expected, ''))


Tests.test_cli_bad_exit_1 = test_cli_bad_exit_1
Tests.test_cli_bad_limited_exit_1 = test_cli_bad_limited_exit_1

MONEY_CASES = {
    'plain': ('1234.00', Decimal('1234')), 'dollar_and_commas': ('$1,234.56', Decimal('1234.56')),
    'one_decimal': ('1.2', Decimal('1.2')), 'three_decimals_rejected': ('1.234', None),
    'negative_rejected': ('-1', None), 'bad_comma_group_rejected': ('12,34', None),
    'text_rejected': ('abc', None), 'empty_rejected': ('', None), 'no_float_rounding': ('0.29', Decimal('0.29')),
}


def money_test(raw: str, expected: Optional[Decimal]) -> object:
    def test(self: Tests) -> None:
        self.assertEqual(money(raw), expected)
    return test


for name, (raw, expected) in MONEY_CASES.items():
    setattr(Tests, 'test_money_' + name, money_test(raw, expected))

# Each case checks the named rule independently of unrelated findings.
RULE_CASES = {
    'cap_hud_example_1_at_cap_ok': ({}, 'request-cap', False, None),
    'cap_hud_example_1_one_cent_over': ({'request': '600.01'}, 'request-cap', True, None),
    'cap_hud_example_2_at_cap_ok': ({'contract': '1800', 'request': '750'}, 'request-cap', False, None),
    'cap_hud_example_2_one_cent_over': ({'contract': '1800', 'request': '750.01'}, 'request-cap', True, None),
    'cap_no_contract_uses_estimate': ({'contract': '', 'request': '751'}, 'request-cap', True, None),
    'cap_is_cumulative_with_previous': ({'previous': '100', 'request': '501'}, 'request-cap', True, None),
    'cap_exact_no_rounding': ({'estimate': '1', 'contract': '', 'pct_complete': '33.3', 'request': '0.34'}, 'request-cap', True, None),
    'cap_zero_percent': ({'pct_complete': '0', 'request': '0.01'}, 'request-cap', True, None),
    'cap_bad_cell_skips_rule': ({'estimate': 'bad', 'request': '9999'}, 'request-cap', False, None),
    'bad_percent_over_100': ({'pct_complete': '101'}, 'bad-value', True, None),
    'bad_percent_text': ({'pct_complete': 'abc'}, 'bad-value', True, None),
    'bad_draw_number_zero': ({'draw_number': '0'}, 'bad-value', True, None),
    'bad_waived_value': ({'waived': 'N'}, 'bad-value', True, None),
    'empty_estimate_is_bad_value': ({'estimate': ''}, 'bad-value', True, None),
    'adjusted_above_request': ({'adjusted': '601'}, 'adjusted-not-above-request', True, None),
    'adjusted_equal_ok': ({'adjusted': '600'}, 'adjusted-not-above-request', False, None),
    'adjusted_empty_ok': ({}, 'adjusted-not-above-request', False, None),
    'first_draw_previous_reported': ({'previous': '1'}, 'first-draw-previous', True, None),
    'first_draw_previous_zero_ok': ({'previous': '0'}, 'first-draw-previous', False, None),
    'first_draw_previous_empty_ok': ({}, 'first-draw-previous', False, None),
    'previous_missing_on_later_draw': ({'draw_number': '2'}, 'previous-missing', True, None),
    'previous_missing_zero_percent_ok': ({'draw_number': '2', 'pct_complete': '0'}, 'previous-missing', False, None),
    'draw_count_limited_5': ({'draw_number': '5'}, 'draw-count', True, 'limited'),
    'draw_count_limited_4_ok': ({'draw_number': '4'}, 'draw-count', False, 'limited'),
    'draw_count_standard_6': ({'draw_number': '6'}, 'draw-count', True, 'standard'),
    'draw_count_standard_5_ok': ({'draw_number': '5'}, 'draw-count', False, 'standard'),
    'draw_count_not_checked_without_program': ({'draw_number': '99'}, 'draw-count', False, None),
    'waived_not_complete': ({'waived': 'Y'}, 'waived-not-complete', True, None),
    'waived_complete_ok': ({'waived': 'Y', 'pct_complete': '100'}, 'waived-not-complete', False, None),
}


def rule_test(changes: Dict[str, str], kind: str, expected: bool, program: Optional[str]) -> object:
    def test(self: Tests) -> None:
        self.assertEqual(kind in kinds(make_draw(**changes), program), expected)
    return test


for name, (changes, kind, expected, program) in RULE_CASES.items():
    setattr(Tests, 'test_' + name, rule_test(changes, kind, expected, program))


class TotalsReleaseTests(unittest.TestCase):
    def test_totals_ok(self) -> None:
        self.assertNotIn('totals', kinds(make_draw()))
    def test_totals_estimate_mismatch(self) -> None:
        self.assertIn(Finding(36, 'totals', 'estimate', 'line 36 is 1500.00 but lines 1 to 35 sum to 1000.00'), analyze(make_draw(estimate='1000'), None))
    def test_totals_previous_empty_counts_zero(self) -> None:
        self.assertNotIn('totals', kinds(make_draw(previous='')))
    def test_totals_request_mismatch(self) -> None:
        self.assertTrue(any(f.kind == 'totals' and f.column == 'request' for f in analyze(make_draw(request='500'), None)))
    def test_totals_adjusted_uses_accepted_amounts(self) -> None:
        d = make_draw(adjusted='500')
        d.rows[36]['adjusted'] = '400'
        self.assertTrue(any(f.kind == 'totals' and f.column == 'adjusted' for f in analyze(d, None)))
    def test_totals_adjusted_not_checked_without_adjusted(self) -> None:
        self.assertFalse(any(f.column == 'adjusted' for f in analyze(make_draw(), None)))
    def test_totals_missing_line_36(self) -> None:
        d = make_draw()
        del d.rows[36]
        self.assertIn(Finding(36, 'totals', '', 'line 36 is missing'), analyze(d, None))
    def test_totals_empty_cell_is_bad_value(self) -> None:
        d = make_draw()
        d.rows[36]['request'] = ''
        self.assertIn(Finding(36, 'bad-value', 'request', 'not a money amount'), analyze(d, None))
    def test_totals_skipped_when_item_cell_bad(self) -> None:
        self.assertFalse(any(f.kind == 'totals' and f.column == 'estimate' for f in analyze(make_draw(estimate='x'), None)))
    def test_holdback_exact_ten_percent_ok(self) -> None:
        self.assertNotIn('holdback', kinds(with_release(make_draw())))
    def test_holdback_rounds_half_up(self) -> None:
        self.assertNotIn('holdback', kinds(with_release(make_draw(request='0.05'), '0.05', '0.01', '0.04')))
    def test_holdback_wrong(self) -> None:
        self.assertIn('holdback', kinds(with_release(make_draw(), holdback='61')))
    def test_holdback_waived_range_low_end_ok(self) -> None:
        self.assertNotIn('holdback', kinds(with_release(make_draw(waived='Y'), holdback='0', net='600')))
    def test_holdback_waived_range_high_end_ok(self) -> None:
        self.assertNotIn('holdback', kinds(with_release(make_draw(waived='Y'))))
    def test_holdback_waived_below_range(self) -> None:
        d = make_draw(waived='Y')
        d.rows[2] = dict(d.rows[1], line='2', waived='')
        self.assertIn('holdback', kinds(with_release(d, '1200', '59', '1141')))
    def test_holdback_waived_above_range(self) -> None:
        self.assertIn('holdback', kinds(with_release(make_draw(waived='Y'), holdback='61')))
    def test_net_due_wrong(self) -> None:
        self.assertIn('net-due', kinds(with_release(make_draw(), net='1')))
    def test_total_this_draw_mismatch(self) -> None:
        self.assertIn('total-this-draw', kinds(with_release(make_draw(), total='601')))
    def test_release_bad_money(self) -> None:
        self.assertIn(Finding(1000, 'bad-value', 'holdback', 'not a money amount'), analyze(with_release(make_draw(), holdback='x'), None))
    def test_no_release_section_no_findings(self) -> None:
        self.assertFalse(any(f.line == 1000 for f in analyze(make_draw(), None)))


class PrecisionRegressionTests(unittest.TestCase):
    def test_cap_high_precision_is_exact(self) -> None:
        draw = make_draw(estimate='1200', contract='',
                         pct_complete='49.9999999999999999999999999999', request='600')
        self.assertIn(
            Finding(1, 'request-cap', 'request',
                    'previous plus request is 600.00 but the cap is 599.9999999999999999999999999988'),
            analyze(draw, None))

    def test_large_totals_and_release_are_exact(self) -> None:
        draw = make_draw(estimate='9999999999999999999999999999.99', contract='',
                         pct_complete='100', request='9999999999999999999999999999.99')
        draw.rows[2] = dict(draw.rows[1], line='2', estimate='0.01', request='0.01')
        draw.rows[36].update(estimate='10000000000000000000000000000.00',
                             request='10000000000000000000000000000.00')
        draw = with_release(draw, '10000000000000000000000000000.00',
                            '1000000000000000000000000000.00',
                            '9000000000000000000000000000.00')
        self.assertEqual(analyze(draw, None), [])
        draw.rows[36]['request'] = '9999999999999999999999999999.99'
        self.assertIn(Finding(36, 'totals', 'request',
                              'line 36 is 9999999999999999999999999999.99 but lines 1 to 35 sum to 10000000000000000000000000000.00'),
                      analyze(draw, None))

    def test_cli_long_draw_number(self) -> None:
        number = '9' * 5000
        data = (HEADER + '\n1,a,1,,100,0,1,,' + number + ',\n'
                '36,Totals,1,,,0,1,,,\n').encode('ascii')
        code, out, err = cli(['--program', 'limited', '-'], data)
        self.assertEqual(code, 1)
        self.assertEqual(err, '')
        self.assertIn('draw ' + number + ' is above the 4 allowed for limited', out)
