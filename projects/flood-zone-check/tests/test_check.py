import io
import unittest
from unittest.mock import patch
from typing import Dict, List, Tuple
from flood_zone_check.load import InputError, decode_text, read_text
from flood_zone_check.rows import parse_csv
from flood_zone_check.check import Finding, analyze, escape, ZONES, AV
from flood_zone_check.report import render
from flood_zone_check.cli import main


class Tests(unittest.TestCase):
    def check_row(self, fields: Dict[str, str], rule: str, expected: bool = True) -> None:
        row = {"FLD_ZONE": "AE", "SFHA_TF": "T"}
        row.update(fields)
        self.assertEqual(any(f.rule == rule for f in analyze([row])), expected)

    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text("x", lambda p, n: b"\xef\xbb\xbfhello"), "hello")

    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, "not valid UTF-8"):
            decode_text(b"\xff")

    def test_read_exactly_8388608_bytes_ok(self) -> None:
        self.assertEqual(len(decode_text(b"a" * 8388608)), 8388608)

    def test_read_8388609_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, "too large"):
            read_text("x", lambda p, n: b"a" * n)

    def test_read_oserror_raises(self) -> None:
        def fail(path: str, size: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, "cannot read input"):
            read_text("x", fail)

    def test_parse_ok(self) -> None:
        self.assertEqual(parse_csv('FLD_ZONE,SFHA_TF\nAE,T\n'), [{"FLD_ZONE": "AE", "SFHA_TF": "T"}])

    def assert_parse_error(self, text: str, message: str) -> None:
        with self.assertRaisesRegex(InputError, message):
            parse_csv(text)

    def test_parse_empty_raises(self) -> None:
        self.assert_parse_error('', 'input is empty')

    def test_parse_missing_zone_column_raises(self) -> None:
        self.assert_parse_error('SFHA_TF\n', 'missing column FLD_ZONE')

    def test_parse_missing_sfha_column_raises(self) -> None:
        self.assert_parse_error('FLD_ZONE\n', 'missing column SFHA_TF')

    def test_parse_duplicate_column_raises(self) -> None:
        self.assert_parse_error('FLD_ZONE,FLD_ZONE\n', 'duplicate column')

    def test_parse_bad_csv_raises(self) -> None:
        self.assert_parse_error('FLD_ZONE,SFHA_TF\n"AE,T\n', 'not valid CSV')

    def test_parse_wrong_field_count_raises(self) -> None:
        self.assert_parse_error('FLD_ZONE,SFHA_TF\nAE\n', 'wrong number')

    def test_parse_blank_middle_line_raises(self) -> None:
        self.assert_parse_error('FLD_ZONE,SFHA_TF\n\nAE,T\n', 'wrong number')

    def test_parse_extra_columns_ignored(self) -> None:
        self.assertEqual(analyze(parse_csv('FLD_ZONE,SFHA_TF,OTHER\nAE,T,x\n')), [])

    def test_parse_crlf_ok(self) -> None:
        self.assertEqual(len(parse_csv('FLD_ZONE,SFHA_TF\r\nAE,T\r\n')), 1)

    def test_parse_header_only_has_no_rows(self) -> None:
        self.assertEqual(parse_csv('FLD_ZONE,SFHA_TF\n'), [])

    def test_parse_unicode_line_separator_not_a_line_break(self) -> None:
        self.assertEqual(parse_csv('FLD_ZONE,SFHA_TF\nAE,T\u2028x')[0]['SFHA_TF'], 'T\u2028x')

    def test_zone_ok_all_listed(self) -> None:
        for zone in ZONES:
            flag = 'T' if zone in AV else 'F' if zone in ('X', 'D') else ''
            self.assertEqual(analyze([{'FLD_ZONE': zone, 'SFHA_TF': flag}]), [])

    def test_zone_lowercase_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'ae'}, 'zone-domain', True)

    def test_zone_padded_reported(self) -> None:
        self.check_row({'FLD_ZONE': ' AE'}, 'zone-domain', True)

    def test_zone_empty_reported(self) -> None:
        self.check_row({'FLD_ZONE': ''}, 'zone-domain', True)

    def test_sfha_a_zone_needs_t(self) -> None:
        self.check_row({'FLD_ZONE': 'A', 'SFHA_TF': 'F'}, 'sfha-flag', True)

    def test_sfha_v_zone_needs_t(self) -> None:
        self.check_row({'FLD_ZONE': 'V', 'SFHA_TF': 'F'}, 'sfha-flag', True)

    def test_sfha_x_needs_f(self) -> None:
        self.check_row({'FLD_ZONE': 'X', 'SFHA_TF': 'T'}, 'sfha-flag', True)

    def test_sfha_d_needs_f(self) -> None:
        self.check_row({'FLD_ZONE': 'D', 'SFHA_TF': 'T'}, 'sfha-flag', True)

    def test_sfha_u_on_a_zone_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'A', 'SFHA_TF': 'U'}, 'sfha-flag', True)

    def test_sfha_empty_on_x_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'X', 'SFHA_TF': ''}, 'sfha-flag', True)

    def test_sfha_invalid_value_reported(self) -> None:
        self.check_row({'SFHA_TF': 'Q'}, 'sfha-flag', True)

    def test_sfha_open_water_not_checked(self) -> None:
        self.check_row({'FLD_ZONE': 'OPEN WATER', 'SFHA_TF': ''}, 'sfha-flag', False)

    def test_sfha_area_not_included_not_checked(self) -> None:
        self.check_row({'FLD_ZONE': 'AREA NOT INCLUDED', 'SFHA_TF': 'U'}, 'sfha-flag', False)

    def test_sfha_skipped_on_unlisted_zone(self) -> None:
        self.check_row({'FLD_ZONE': 'z', 'SFHA_TF': 'F'}, 'sfha-flag', False)

    def test_datum_without_bfe(self) -> None:
        self.check_row({'V_DATUM': 'x'}, 'conditional-fields', True)

    def test_datum_with_bfe_ok(self) -> None:
        self.check_row({'V_DATUM': 'x', 'STATIC_BFE': '1', 'LEN_UNIT': 'feet'}, 'conditional-fields', False)

    def test_len_unit_without_numbers(self) -> None:
        self.check_row({'LEN_UNIT': 'feet'}, 'conditional-fields', True)

    def test_len_unit_with_depth_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'AO', 'DEPTH': '1', 'LEN_UNIT': 'feet'}, 'conditional-fields', False)

    def test_bfe_without_len_unit(self) -> None:
        self.check_row({'STATIC_BFE': '1'}, 'conditional-fields', True)

    def test_depth_without_len_unit(self) -> None:
        self.check_row({'FLD_ZONE': 'AO', 'DEPTH': '1'}, 'conditional-fields', True)

    def test_velocity_without_unit(self) -> None:
        self.check_row({'VELOCITY': '1'}, 'conditional-fields', True)

    def test_vel_unit_without_velocity(self) -> None:
        self.check_row({'VEL_UNIT': 'fps'}, 'conditional-fields', True)

    def test_depth_on_non_ao_zone(self) -> None:
        self.check_row({'DEPTH': '1', 'LEN_UNIT': 'feet'}, 'conditional-fields', True)

    def test_depth_on_ao_zone_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'AO', 'DEPTH': '1', 'LEN_UNIT': 'feet'}, 'conditional-fields', False)

    def test_depth_zone_rule_skipped_on_unlisted_zone(self) -> None:
        self.check_row({'FLD_ZONE': 'z', 'DEPTH': '1', 'LEN_UNIT': 'feet'}, 'conditional-fields', False)

    def test_ar_revert_on_non_ar_zone(self) -> None:
        self.check_row({'AR_REVERT': 'AE'}, 'conditional-fields', True)

    def test_ar_revert_bad_value(self) -> None:
        self.check_row({'FLD_ZONE': 'AR', 'AR_REVERT': 'B'}, 'conditional-fields', True)

    def test_ar_revert_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'AR', 'AR_REVERT': 'AE'}, 'conditional-fields', False)

    def test_absent_optional_columns_ok(self) -> None:
        self.check_row({}, 'conditional-fields', False)

    def test_minus_9999_is_info(self) -> None:
        self.check_row({'STATIC_BFE': '-9999'}, 'sentinel', True)

    def test_minus_8888_is_info(self) -> None:
        self.check_row({'DEPTH': '-8888'}, 'sentinel', True)

    def test_minus_9999_decimal_form_is_info(self) -> None:
        self.check_row({'STATIC_BFE': '-9999.00'}, 'sentinel', True)

    def test_placeholder_not_usable_for_datum(self) -> None:
        self.check_row({'STATIC_BFE': '-9999', 'V_DATUM': 'x'}, 'conditional-fields', True)

    def test_placeholder_not_usable_for_len_unit(self) -> None:
        self.check_row({'DEPTH': '-8888', 'LEN_UNIT': 'feet'}, 'conditional-fields', True)

    def test_placeholder_depth_not_zone_checked(self) -> None:
        self.check_row({'DEPTH': '-9999'}, 'conditional-fields', False)

    def test_zero_is_a_real_zero(self) -> None:
        self.check_row({'STATIC_BFE': '0'}, 'conditional-fields', True)

    def test_not_a_number_reported(self) -> None:
        self.check_row({'STATIC_BFE': '1x'}, 'bad-number', True)

    def test_subtype_dashes_reported(self) -> None:
        self.check_row({'ZONE_SUBTY': 'A-B'}, 'subtype-dashes', True)

    def test_subtype_dashes_then_zone_checked(self) -> None:
        self.check_row({'ZONE_SUBTY': '0.2-PCT-ANNUAL-CHANCE FLOOD HAZARD'}, 'subtype-zone', True)

    def test_subtype_floodway_on_ae_ok(self) -> None:
        self.check_row({'ZONE_SUBTY': 'FLOODWAY'}, 'subtype-zone', False)

    def test_subtype_floodway_on_ao_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'AO', 'ZONE_SUBTY': 'FLOODWAY'}, 'subtype-zone', False)

    def test_subtype_floodway_on_x_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'X', 'SFHA_TF': 'F', 'ZONE_SUBTY': 'FLOODWAY'}, 'subtype-zone', True)

    def test_subtype_minimal_on_x_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'X', 'SFHA_TF': 'F', 'ZONE_SUBTY': 'AREA OF MINIMAL FLOOD HAZARD'}, 'subtype-zone', False)

    def test_subtype_minimal_on_ae_reported(self) -> None:
        self.check_row({'ZONE_SUBTY': 'AREA OF MINIMAL FLOOD HAZARD'}, 'subtype-zone', True)

    def test_subtype_02pct_on_x_ok(self) -> None:
        self.check_row({'FLD_ZONE': 'X', 'SFHA_TF': 'F', 'ZONE_SUBTY': '0.2 PCT ANNUAL CHANCE FLOOD HAZARD'}, 'subtype-zone', False)

    def test_subtype_on_open_water_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'OPEN WATER', 'ZONE_SUBTY': 'FLOODWAY'}, 'subtype-zone', True)

    def test_subtype_on_area_not_included_reported(self) -> None:
        self.check_row({'FLD_ZONE': 'AREA NOT INCLUDED', 'ZONE_SUBTY': 'x'}, 'subtype-zone', True)

    def test_subtype_unknown_not_checked(self) -> None:
        self.check_row({'ZONE_SUBTY': 'UNKNOWN'}, 'subtype-zone', False)

    def test_subtype_skipped_on_unlisted_zone(self) -> None:
        self.check_row({'FLD_ZONE': 'z', 'ZONE_SUBTY': 'FLOODWAY'}, 'subtype-zone', False)

    def test_info_only_exit_0(self) -> None:
        findings = analyze([{'FLD_ZONE': 'AE', 'SFHA_TF': 'T', 'STATIC_BFE': '-9999'}])
        self.assertTrue(findings[0].info)
        self.assertEqual(render(findings, 1)[1], 0)

    def test_render_no_findings(self) -> None:
        self.assertEqual(render([], 2), ('summary: 0 findings, 0 info in 2 rows\n', 0))

    def test_render_lines_and_summary(self) -> None:
        self.assertEqual(render([Finding(1, 'r', 'f', 'd', False)], 1), ('row 1: f: r: d\nsummary: 1 findings, 0 info in 1 rows\n', 1))

    def test_render_info_counted_separately(self) -> None:
        self.assertEqual(render([Finding(1, 'r', 'f', 'd', True)], 1)[0], 'row 1: f: r: d\nsummary: 0 findings, 1 info in 1 rows\n')

    def test_sort_row_then_rule_then_field(self) -> None:
        findings = analyze([{'FLD_ZONE': 'AE', 'SFHA_TF': 'F', 'V_DATUM': 'x', 'LEN_UNIT': 'x'}, {'FLD_ZONE': 'bad', 'SFHA_TF': 'Q'}])
        self.assertEqual([(f.row, f.rule, f.field) for f in findings], [(1, 'sfha-flag', 'SFHA_TF'), (1, 'conditional-fields', 'LEN_UNIT'), (1, 'conditional-fields', 'V_DATUM'), (2, 'zone-domain', 'FLD_ZONE'), (2, 'sfha-flag', 'SFHA_TF')])

    def test_escape_cuts_at_40(self) -> None:
        self.assertEqual(escape('a' * 41), 'a' * 40 + '...')

    def test_escape_escapes_newline_and_non_ascii(self) -> None:
        self.assertEqual(escape('\né'), r'\n\xe9')

    def invoke(self, args: List[str], data: bytes = b'') -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(args, out, err, io.BytesIO(data))
        return code, out.getvalue(), err.getvalue()

    def test_cli_clean_exit_0(self) -> None:
        self.assertEqual(self.invoke(['samples/clean.csv']), (0, 'summary: 0 findings, 0 info in 9 rows\n', ''))

    def test_cli_placeholder_exit_0(self) -> None:
        expected = ('row 1: STATIC_BFE: sentinel: info: -9999 is a FEMA Null placeholder, not a measurement\n'
                    'row 2: DEPTH: sentinel: info: -8888 is a FEMA not-populated placeholder, not a measurement\n'
                    'row 3: VELOCITY: sentinel: info: -9999 is a FEMA Null placeholder, not a measurement\n'
                    'summary: 0 findings, 3 info in 3 rows\n')
        self.assertEqual(self.invoke(['samples/placeholder.csv']), (0, expected, ''))

    def test_cli_bad_exit_1(self) -> None:
        expected = '''row 1: FLD_ZONE: zone-domain: zone "ae" is not in the FEMA zone list
row 2: SFHA_TF: sfha-flag: zone AE needs SFHA_TF T but it is F
row 3: SFHA_TF: sfha-flag: zone X needs SFHA_TF F but it is T
row 4: SFHA_TF: sfha-flag: SFHA_TF "Q" is not T, F, U or empty
row 5: V_DATUM: conditional-fields: V_DATUM is set but STATIC_BFE has no usable number
row 6: LEN_UNIT: conditional-fields: LEN_UNIT is set but neither STATIC_BFE nor DEPTH has a usable number
row 7: STATIC_BFE: conditional-fields: STATIC_BFE is set but LEN_UNIT is empty
row 8: DEPTH: conditional-fields: DEPTH is set but the zone is AE, not AO
row 9: VELOCITY: conditional-fields: VELOCITY is set but VEL_UNIT is empty
row 10: VEL_UNIT: conditional-fields: VEL_UNIT is set but VELOCITY has no usable number
row 11: AR_REVERT: conditional-fields: AR_REVERT is set but the zone is X, not AR
row 12: AR_REVERT: conditional-fields: AR_REVERT "B" is not one of AE, AO, AH, A, X
row 13: LEN_UNIT: conditional-fields: LEN_UNIT is set but neither STATIC_BFE nor DEPTH has a usable number
row 13: V_DATUM: conditional-fields: V_DATUM is set but STATIC_BFE has no usable number
row 13: STATIC_BFE: sentinel: info: -9999 is a FEMA Null placeholder, not a measurement
row 14: ZONE_SUBTY: subtype-dashes: subtype is written with dashes; FEMA delivered data uses spaces
row 14: ZONE_SUBTY: subtype-zone: subtype 0.2 PCT ANNUAL CHANCE FLOOD HAZARD is not used on zone AE
row 15: ZONE_SUBTY: subtype-zone: subtype AREA OF MINIMAL FLOOD HAZARD is not used on zone AE
row 16: ZONE_SUBTY: subtype-zone: subtype FLOODWAY is not used on zone X
row 17: ZONE_SUBTY: subtype-zone: a subtype is set on zone OPEN WATER, which takes none
row 18: STATIC_BFE: bad-number: value is not a number
summary: 20 findings, 1 info in 18 rows
'''
        self.assertEqual(self.invoke(['samples/bad.csv']), (1, expected, ''))

    def test_cli_stdin_dash(self) -> None:
        self.assertEqual(self.invoke(['-'], b'FLD_ZONE,SFHA_TF\nAE,T\n'), (0, 'summary: 0 findings, 0 info in 1 rows\n', ''))

    def test_cli_no_file(self) -> None:
        self.assertEqual(self.invoke([]), (2, '', 'error: expected one FILE argument\n'))

    def test_cli_two_files(self) -> None:
        self.assertEqual(self.invoke(['a', 'b']), (2, '', 'error: expected one FILE argument\n'))

    def test_cli_unknown_option(self) -> None:
        self.assertEqual(self.invoke(['--help']), (2, '', 'error: unknown option\n'))

    def test_cli_missing_file(self) -> None:
        with patch('flood_zone_check.cli.read_text', side_effect=InputError('cannot read input')):
            self.assertEqual(self.invoke(['missing']), (2, '', 'error: cannot read input\n'))

    def test_cli_missing_column_exit_2(self) -> None:
        self.assertEqual(self.invoke(['-'], b'FLD_ZONE\n'), (2, '', 'error: missing column SFHA_TF\n'))

    def test_cli_empty_stdout_on_error(self) -> None:
        self.assertEqual(self.invoke(['-'], b'\xff'), (2, '', 'error: input is not valid UTF-8\n'))
