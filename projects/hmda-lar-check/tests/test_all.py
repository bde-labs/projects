import io
import unittest
from unittest.mock import patch
from typing import List, Tuple
from hmda_lar_check.load import InputError, read_text
from hmda_lar_check.rows import parse_rows, uli_valid, lei_check_ok, real_date
from hmda_lar_check.check import Finding, check_rows
from hmda_lar_check.report import render
from hmda_lar_check.cli import main

LEI = 'SAMPLE0LEI0000TEST02'
ULI = 'SAMPLE0LEI0000TEST02LOAN000171'
BAD_LEI = 'SAMPLE0LEI0000TES900'


def trans(count: str = '1', lei: str = LEI, year: str = '2026') -> List[str]:
    row = [''] * 15
    row[0], row[2], row[12], row[14] = '1', year, count, lei
    return row


def lar(identifier: str = ULI, lei: str = LEI, app: str = '20260105', action: str = '1', date: str = '20260120') -> List[str]:
    row = [''] * 110
    row[0], row[1], row[2], row[3], row[10], row[11] = '2', lei, identifier, app, action, date
    return row


def kinds(rows: List[List[str]]) -> List[str]:
    return [f.kind for f in check_rows(rows)]


def cli(args: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(args, out, err)
    return code, out.getvalue(), err.getvalue()


class Tests(unittest.TestCase):
    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text('x', lambda p, n: b'\xef\xbb\xbfabc'), 'abc')

    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is not valid UTF-8'):
            read_text('x', lambda p, n: b'\xff')

    def test_read_exactly_16777216_bytes_ok(self) -> None:
        self.assertEqual(len(read_text('x', lambda p, n: b'a' * 16777216)), 16777216)

    def test_read_16777217_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'file is too large'):
            read_text('x', lambda p, n: b'a' * n)

    def test_read_oserror_raises(self) -> None:
        def fail(path: str, limit: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read file'):
            read_text('x', fail)

    def test_rows_split_on_newline(self) -> None:
        self.assertEqual(parse_rows('a\nb'), [['a'], ['b']])

    def test_rows_final_newline_not_a_row(self) -> None:
        self.assertEqual(parse_rows('a\n'), [['a']])

    def test_rows_crlf_cr_removed(self) -> None:
        self.assertEqual(parse_rows('a\r\nb\r'), [['a'], ['b']])

    def test_rows_unicode_line_separator_stays_in_field(self) -> None:
        self.assertEqual(parse_rows('a\u2028b'), [['a\u2028b']])

    def test_rows_empty_text_no_rows(self) -> None:
        self.assertEqual(parse_rows(''), [])

    def test_rows_fields_split_on_pipe(self) -> None:
        self.assertEqual(parse_rows('a||b'), [['a', '', 'b']])

    def test_rows_empty_middle_line_is_a_row(self) -> None:
        self.assertEqual(parse_rows('a\n\nb'), [['a'], [''], ['b']])

    def test_uli_appendix_c_example_valid(self) -> None:
        self.assertTrue(uli_valid('10Bx939c5543TqA1144M999143X38'))

    def test_uli_one_char_change_fails(self) -> None:
        self.assertFalse(uli_valid('10Bx939c5543TqA1144M999143X39'))

    def test_uli_lowercase_ok(self) -> None:
        self.assertTrue(uli_valid(ULI.lower()))

    def test_uli_sample_valid(self) -> None:
        self.assertTrue(uli_valid(ULI))

    def test_lei_check_ok_sample(self) -> None:
        self.assertTrue(lei_check_ok(LEI))

    def test_lei_check_bad(self) -> None:
        self.assertFalse(lei_check_ok(BAD_LEI))

    def test_real_date_ok(self) -> None:
        self.assertTrue(real_date('20260101'))

    def test_real_date_feb_30_rejected(self) -> None:
        self.assertFalse(real_date('20260230'))

    def test_real_date_month_13_rejected(self) -> None:
        self.assertFalse(real_date('20261301'))

    def test_real_date_leap_day_ok(self) -> None:
        self.assertTrue(real_date('20240229'))

    def test_real_date_short_rejected(self) -> None:
        self.assertFalse(real_date('2026011'))

    def test_real_date_fullwidth_digits_rejected(self) -> None:
        self.assertFalse(real_date('２０２６０１０１'))

    def test_clean_rows_no_findings(self) -> None:
        self.assertEqual(check_rows([trans(), lar()]), [])

    def test_s300_first_row_not_1(self) -> None:
        r = trans(); r[0] = '2'; self.assertIn('S300', kinds([r, lar()]))

    def test_s300_later_row_not_2(self) -> None:
        r = lar(); r[0] = '1'; self.assertIn('S300', kinds([trans(), r]))

    def test_field_count_transmittal(self) -> None:
        self.assertIn('field-count', kinds([trans()[:-1], lar()]))

    def test_field_count_lar(self) -> None:
        self.assertIn('field-count', kinds([trans(), lar()[:-1]]))

    def test_wrong_count_lar_row_skips_field_rules(self) -> None:
        self.assertEqual(kinds([trans(), ['2', 'bad']]), ['field-count'])

    def test_wrong_count_transmittal_skips_s304_and_s301(self) -> None:
        self.assertEqual(kinds([trans()[:-1], lar(lei=BAD_LEI)]), ['field-count', 'LEI-CHECKDIGIT'])

    def test_s304_mismatch(self) -> None:
        self.assertIn('S304', kinds([trans('2'), lar()]))

    def test_s304_not_a_number(self) -> None:
        self.assertIn('S304', kinds([trans('x'), lar()]))

    def test_s304_leading_zero_rejected(self) -> None:
        self.assertIn('S304', kinds([trans('01'), lar()]))

    def test_s304_zero_lar_rows_ok(self) -> None:
        self.assertEqual(check_rows([trans('0')]), [])

    def test_v600_transmittal_lei_form(self) -> None:
        self.assertIn('V600', kinds([trans(lei='short'), lar()]))

    def test_v600_lar_lei_form(self) -> None:
        self.assertIn('V600', kinds([trans(), lar(lei='short')]))

    def test_v600_21_chars_rejected(self) -> None:
        self.assertIn('V600', kinds([trans(lei=LEI+'1'), lar()]))

    def test_s301_mismatch(self) -> None:
        self.assertIn('S301', kinds([trans(), lar(lei=BAD_LEI)]))

    def test_s301_case_sensitive(self) -> None:
        self.assertIn('S301', kinds([trans(), lar(lei=LEI.lower())]))

    def test_lei_checkdigit_warning_transmittal(self) -> None:
        self.assertIn('LEI-CHECKDIGIT', kinds([trans(lei=BAD_LEI), lar(lei=BAD_LEI)]))

    def test_lei_checkdigit_lar_only_when_differs(self) -> None:
        self.assertEqual(kinds([trans(lei=BAD_LEI), lar(lei=BAD_LEI)]).count('LEI-CHECKDIGIT'), 1)

    def test_lei_checkdigit_is_not_a_failure(self) -> None:
        self.assertEqual(render('x', [Finding(1, 'LEI-CHECKDIGIT', 'warning')], 1, False)[1], 0)

    def test_v608_not_alphanumeric(self) -> None:
        self.assertIn('V608', kinds([trans(), lar(identifier='bad-1')]))

    def test_v608_empty(self) -> None:
        self.assertIn('V608', kinds([trans(), lar(identifier='')]))

    def test_v608_46_chars(self) -> None:
        self.assertIn('V608', kinds([trans(), lar(identifier='A'*46)]))

    def test_v608_bad_check_digit(self) -> None:
        self.assertIn('V608', kinds([trans(), lar(identifier=ULI[:-1]+'0')]))

    def test_identifier_22_chars_is_nuli(self) -> None:
        self.assertNotIn('V608', kinds([trans(), lar(identifier='A'*22)]))

    def test_identifier_23_chars_is_uli(self) -> None:
        self.assertIn('V608', kinds([trans(), lar(identifier='A'*23)]))

    def test_v609_na(self) -> None:
        self.assertIn('V609', kinds([trans(), lar(identifier='NA')]))

    def test_v609_exempt_case_insensitive(self) -> None:
        self.assertIn('V609', kinds([trans(), lar(identifier='Exempt')]))

    def test_v609_1111(self) -> None:
        self.assertIn('V609', kinds([trans(), lar(identifier='1111')]))

    def test_nuli_other_ok(self) -> None:
        self.assertEqual(check_rows([trans(), lar(identifier='NULI1')]), [])

    def test_s306_repeat(self) -> None:
        self.assertIn('S306', kinds([trans('2'), lar(), lar()]))

    def test_s306_only_action_taken_1(self) -> None:
        self.assertNotIn('S306', kinds([trans('2'), lar(), lar(action='2')]))

    def test_s306_third_reports_first(self) -> None:
        self.assertIn('repeats row 2;', check_rows([trans('3'), lar(), lar(), lar()])[-1].detail)

    def test_s306_case_insensitive(self) -> None:
        self.assertIn('S306', kinds([trans('2'), lar(), lar(identifier=ULI.lower())]))

    def test_v610_bad_application_date(self) -> None:
        self.assertIn('V610', kinds([trans(), lar(app='20261340')]))

    def test_v610_na_with_action_not_6(self) -> None:
        self.assertIn('V610', kinds([trans(), lar(app='NA')]))

    def test_v610_date_with_action_6(self) -> None:
        self.assertIn('V610', kinds([trans(), lar(action='6')]))

    def test_v610_na_with_6_ok(self) -> None:
        self.assertNotIn('V610', kinds([trans(), lar(app='NA', action='6')]))

    def test_v619_bad_action_date(self) -> None:
        self.assertIn('V619', kinds([trans(), lar(date='20260230')]))

    def test_v619_other_year(self) -> None:
        self.assertIn('V619', kinds([trans(), lar(date='20270101')]))

    def test_v619_before_application(self) -> None:
        self.assertIn('V619', kinds([trans(), lar(date='20260101')]))

    def test_v619_order_not_checked_for_action_6(self) -> None:
        self.assertNotIn('V619', kinds([trans(), lar(action='6', date='20260101')]))

    def test_v619_order_checked_for_action_8(self) -> None:
        self.assertIn('V619', kinds([trans(), lar(action='8', date='20260101')]))

    def test_v619_order_skipped_when_application_na(self) -> None:
        self.assertNotIn('V619', kinds([trans(), lar(app='NA', action='6', date='20260101')]))

    def test_v619_year_not_four_digits(self) -> None:
        self.assertEqual(kinds([trans(year='20x6'), lar(date='20270101')]), ['V619'])

    def test_render_no_findings(self) -> None:
        self.assertEqual(render('x', [], 2, False), ('summary: 0 failures, 0 warnings (2 rows)\n', 0))

    def test_render_findings_and_summary(self) -> None:
        self.assertEqual(render('x', [Finding(1, 'S300', 'bad')], 1, False), ('x: row 1: S300: bad\nsummary: 1 failures, 0 warnings (1 rows)\n', 1))

    def test_sort_row_then_kind_order(self) -> None:
        r = lar(lei='short', identifier='bad-1'); r[0] = '1'; self.assertEqual(kinds([trans('2'), r, ['2']]), ['S300', 'V600', 'S301', 'V608', 'field-count'])

    def test_render_warning_counted_separately(self) -> None:
        self.assertIn('0 failures, 1 warnings', render('x', [Finding(1, 'LEI-CHECKDIGIT', 'bad')], 1, False)[0])

    def test_strict_lei_makes_warning_exit_1(self) -> None:
        self.assertEqual(render('x', [Finding(1, 'LEI-CHECKDIGIT', 'bad')], 1, True)[1], 1)

    def test_without_strict_warning_exit_0(self) -> None:
        self.assertEqual(render('x', [Finding(1, 'LEI-CHECKDIGIT', 'bad')], 1, False)[1], 0)

    def test_path_with_control_char_escaped(self) -> None:
        self.assertTrue(render('a\nb', [Finding(1, 'S300', 'bad')], 1, False)[0].startswith('a\\nb:'))

    def test_render_never_prints_field_text(self) -> None:
        self.assertNotIn('secret', render('x', check_rows([trans(), lar(identifier='secret-')]), 2, False)[0])

    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(cli(['samples/clean.txt']), (0, 'summary: 0 failures, 0 warnings (5 rows)\n', ''))

    def test_cli_warn_exit_0(self) -> None:
        self.assertEqual(cli(['samples/warn.txt']), (0, WARN_OUTPUT, ''))

    def test_cli_warn_strict_exit_1(self) -> None:
        self.assertEqual(cli(['--strict-lei', 'samples/warn.txt']), (1, WARN_OUTPUT, ''))

    def test_cli_no_args(self) -> None:
        self.assertEqual(cli([]), (2, '', 'error: expected one FILE path\n'))

    def test_cli_two_paths(self) -> None:
        self.assertEqual(cli(['a', 'b']), (2, '', 'error: expected one FILE path\n'))

    def test_cli_unknown_option(self) -> None:
        self.assertEqual(cli(['--bad']), (2, '', 'error: unknown option\n'))

    def test_cli_missing_file(self) -> None:
        self.assertEqual(cli(['samples/missing.txt']), (2, '', 'error: cannot read file\n'))

    def test_cli_empty_stdout_on_error(self) -> None:
        self.assertEqual(cli(['--wrong'])[1], '')

    def test_cli_empty_file_exit_2(self) -> None:
        with patch('hmda_lar_check.cli.read_text', return_value=''):
            self.assertEqual(cli(['x']), (2, '', 'error: file has no rows\n'))

    def test_cli_bad_exit_1(self) -> None:
        self.assertEqual(cli(['samples/bad.txt']), (1, BAD_OUTPUT, ''))

BAD_OUTPUT = 'samples/bad.txt: row 1: S304: entry count is 9 but the file has 14 LAR rows\nsamples/bad.txt: row 3: S306: ULI (field 3) repeats row 2; both have Action Taken 1\nsamples/bad.txt: row 4: S301: LEI (field 2) differs from the transmittal sheet LEI\nsamples/bad.txt: row 4: LEI-CHECKDIGIT: LEI (field 2) fails the ISO 17442 check digit\nsamples/bad.txt: row 5: V600: LEI (field 2) is not 20 alphanumeric characters\nsamples/bad.txt: row 5: S301: LEI (field 2) differs from the transmittal sheet LEI\nsamples/bad.txt: row 6: V608: ULI (field 3) fails the check digit\nsamples/bad.txt: row 7: V609: NULI (field 3) is NA, Exempt or 1111\nsamples/bad.txt: row 8: V608: identifier (field 3) is not 1 to 45 alphanumeric characters\nsamples/bad.txt: row 9: V610: Application Date (field 4) is not a real YYYYMMDD date or NA\nsamples/bad.txt: row 10: V610: Application Date is NA but Action Taken (field 11) is not 6\nsamples/bad.txt: row 11: V610: Action Taken (field 11) is 6 but Application Date is not NA\nsamples/bad.txt: row 12: V619: Action Taken Date is before Application Date\nsamples/bad.txt: row 12: V619: Action Taken Date is not in calendar year 2026\nsamples/bad.txt: row 13: V619: Action Taken Date is before Application Date\nsamples/bad.txt: row 14: V619: Action Taken Date (field 12) is not a real YYYYMMDD date\nsamples/bad.txt: row 15: field-count: expected 110 fields, found 3\nsummary: 16 failures, 1 warnings (15 rows)\n'
WARN_OUTPUT = 'samples/warn.txt: row 1: LEI-CHECKDIGIT: LEI (field 15) fails the ISO 17442 check digit\nsummary: 0 failures, 1 warnings (2 rows)\n'
