import inspect
import io
import unittest
from unittest.mock import patch
from typing import List, Tuple

from timecode_check import cli
from timecode_check.check import Report, analyze
from timecode_check.clips import Clip, escape, parse_clips
from timecode_check.frames import RATES, to_frames
from timecode_check.load import InputError, decode_text, read_text
from timecode_check.report import render


class Tests(unittest.TestCase):
    def test_read_bom_removed(self) -> None:
        self.assertEqual(decode_text(b'\xef\xbb\xbfabc'), 'abc')

    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is not valid UTF-8'):
            decode_text(b'\xff')

    def test_read_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(read_text('x', lambda p, n: b'a' * 1048576)), 1048576)

    def test_read_1048577_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is too large'):
            read_text('x', lambda p, n: b'a' * n)

    def test_read_oserror_raises(self) -> None:
        def fail(path: str, limit: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read input'):
            read_text('x', fail)

    def test_parse_ok(self) -> None:
        self.assertEqual(parse_clips('clip,start,end\nx,a,b\n'), [Clip(1, 'x', 'a', 'b')])

    def test_parse_empty_raises(self) -> None:
        for text in ('', '\nabc'):
            with self.assertRaisesRegex(InputError, 'input is empty'):
                parse_clips(text)

    def test_parse_missing_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'missing column clip'):
            parse_clips('start,end')

    def test_parse_duplicate_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'duplicate column'):
            parse_clips('clip,start,end,clip')

    def test_parse_bad_csv_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid CSV'):
            parse_clips('clip,start,end\n"bad,a,b')

    def test_parse_wrong_field_count_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'wrong number'):
            parse_clips('clip,start,end\nx,a')

    def test_parse_blank_middle_line_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'wrong number'):
            parse_clips('clip,start,end\n\nx,a,b')

    def test_parse_extra_columns_ignored(self) -> None:
        self.assertEqual(parse_clips('extra,end,clip,start\nz,b,x,a')[0], Clip(1, 'x', 'a', 'b'))

    def test_parse_empty_clip_is_dash(self) -> None:
        self.assertEqual(parse_clips('clip,start,end\n,a,b')[0].clip, '-')

    def test_parse_clip_escaped_and_cut(self) -> None:
        self.assertEqual(escape('é' * 41), '\\xe9' * 40 + '...')

    def test_parse_crlf_ok(self) -> None:
        self.assertEqual(parse_clips('clip,start,end\r\nx,a,b\r\n')[0].end, 'b')

    def test_parse_unicode_line_separator_not_a_line_break(self) -> None:
        self.assertEqual(parse_clips('clip,start,end\nx\u2028y,a,b')[0].clip, 'x\\u2028y')

    def test_field_hours_24(self) -> None:
        self.assertIn(('bad-field', 'hours 24 is above 23'), to_frames('24:00:00:00', '30').findings)

    def test_field_minutes_60(self) -> None:
        self.assertIn(('bad-field', 'minutes 60 is above 59'), to_frames('00:60:00:00', '30').findings)

    def test_field_seconds_60(self) -> None:
        self.assertIn(('bad-field', 'seconds 60 is above 59'), to_frames('00:00:60:00', '30').findings)

    def test_field_frames_45_at_29_97(self) -> None:
        self.assertTrue(to_frames('00:00:00:45', '29.97').findings)

    def test_field_frames_30_at_29_97(self) -> None:
        self.assertTrue(to_frames('00:00:00:30', '29.97').findings)

    def test_field_frames_29_ok_at_29_97(self) -> None:
        self.assertEqual(to_frames('00:00:00:29', '29.97').frame, 29)

    def test_field_frames_at_each_nominal_count(self) -> None:
        for rate in ('24', '25', '30', '50', '60'):
            n = RATES[rate][0]
            self.assertTrue(to_frames('00:00:00:{:02}'.format(n), rate).findings)
            self.assertFalse(to_frames('00:00:00:{:02}'.format(n - 1), rate).findings)

    def test_field_one_digit_fields_rejected(self) -> None:
        self.assertTrue(to_frames('0:00:00:00', '30').findings)

    def test_field_three_digit_frames_rejected(self) -> None:
        self.assertTrue(to_frames('00:00:00:000', '30').findings)

    def test_field_wrong_separator_shape_rejected(self) -> None:
        for value in ('00:00:10;00:00', '00.00.10.00'):
            self.assertIsNone(to_frames(value, '30').separator)

    def test_field_trailing_newline_or_space_rejected(self) -> None:
        for suffix in ('\n', ' '):
            self.assertIsNone(to_frames('00:00:00:00' + suffix, '30').frame)

    def test_field_non_ascii_digits_rejected(self) -> None:
        self.assertIsNone(to_frames('００:00:00:00', '30').separator)

    def test_field_empty_cell_rejected(self) -> None:
        self.assertTrue(to_frames('', '30').findings)

    def test_field_each_problem_reported_separately(self) -> None:
        self.assertEqual(len(to_frames('24:60:60:30', '30').findings), 4)

    def test_df_label_00_01_00_00_missing_at_29_97(self) -> None:
        self.assertEqual(to_frames('00:01:00;00', '29.97').findings[0][0], 'nonexistent-df-label')

    def test_df_label_00_01_00_01_missing_at_29_97(self) -> None:
        self.assertTrue(to_frames('00:01:00;01', '29.97').findings)

    def test_df_label_00_01_00_02_exists_at_29_97(self) -> None:
        self.assertFalse(to_frames('00:01:00;02', '29.97').findings)

    def test_df_label_00_10_00_00_exists_at_29_97(self) -> None:
        self.assertFalse(to_frames('00:10:00;00', '29.97').findings)

    def test_df_label_missing_frames_0_to_3_at_59_94(self) -> None:
        for n in range(4):
            self.assertTrue(to_frames('00:01:00;{:02}'.format(n), '59.94').findings)

    def test_df_label_00_01_00_04_exists_at_59_94(self) -> None:
        self.assertFalse(to_frames('00:01:00;04', '59.94').findings)

    def test_df_label_00_20_00_00_exists_at_59_94(self) -> None:
        self.assertFalse(to_frames('00:20:00;00', '59.94').findings)

    def test_df_label_nonzero_seconds_always_exist(self) -> None:
        self.assertFalse(to_frames('00:01:01;00', '29.97').findings)

    def test_df_label_hour_start_00_00_00_00_exists(self) -> None:
        self.assertFalse(to_frames('01:00:00;00', '29.97').findings)

    def test_colon_label_at_29_97_is_valid_non_drop(self) -> None:
        self.assertFalse(to_frames('00:01:00:00', '29.97').findings)

    def test_df_separator_on_integer_rates(self) -> None:
        for rate in ('23.976', '24', '25', '30', '50', '60'):
            self.assertEqual(to_frames('00:00:00;00', rate).findings[0][0], 'df-separator-on-integer-rate')

    def test_df_separator_ok_at_29_97_and_59_94(self) -> None:
        for rate in ('29.97', '59.94'):
            self.assertFalse(to_frames('00:00:00;00', rate).findings)

    def test_mixed_separators_reported_once(self) -> None:
        report = analyze([Clip(1, 'x', '00:00:00:00', '00:00:01;00')], '29.97')
        self.assertEqual(report.finding_count, 1)

    def test_mixed_separators_first_row_of_each_form(self) -> None:
        report = analyze([Clip(1, 'x', '00:00:00;00', '00:00:01;00'), Clip(2, 'y', '00:00:00:00', '00:00:01:00')], '29.97')
        self.assertIn("first ':' timecode on row 2, first ';' timecode on row 1", report.lines[-1])

    def test_mixed_separators_counts_bad_range_cells(self) -> None:
        self.assertIn('mixed-separators', analyze([Clip(1, 'x', '24:00:00:00', '00:00:01;00')], '29.97').lines[-1])

    def test_single_separator_file_ok(self) -> None:
        self.assertEqual(analyze([Clip(1, 'x', '00:00:00:00', '00:00:01:00')], '30').finding_count, 0)

    def test_mixed_separators_not_counted_for_bad_shape(self) -> None:
        self.assertNotIn('mixed-separators', '\n'.join(analyze([Clip(1, 'x', 'bad;', '00:00:01:00')], '30').lines))

    def test_frames_29_97_df_01_00_00_00_is_107892(self) -> None:
        self.assertEqual(to_frames('01:00:00;00', '29.97').frame, 107892)

    def test_frames_29_97_df_00_10_00_00_is_17982(self) -> None:
        self.assertEqual(to_frames('00:10:00;00', '29.97').frame, 17982)

    def test_frames_29_97_df_00_01_00_02_is_1800(self) -> None:
        self.assertEqual(to_frames('00:01:00;02', '29.97').frame, 1800)

    def test_frames_59_94_df_01_00_00_00_is_215784(self) -> None:
        self.assertEqual(to_frames('01:00:00;00', '59.94').frame, 215784)

    def test_frames_30_ndf_01_00_00_00_is_108000(self) -> None:
        self.assertEqual(to_frames('01:00:00:00', '30').frame, 108000)

    def test_frames_25_ndf(self) -> None:
        self.assertEqual(to_frames('00:00:10:00', '25').frame, 250)

    def test_frames_df_minute_boundary_is_consecutive(self) -> None:
        self.assertEqual(to_frames('00:00:59;29', '29.97').frame, 1799)
        self.assertEqual(to_frames('00:01:00;02', '29.97').frame, 1800)

    def test_frames_df_ten_minute_boundary_is_consecutive(self) -> None:
        self.assertEqual(to_frames('00:09:59;29', '29.97').frame, 17981)
        self.assertEqual(to_frames('00:10:00;00', '29.97').frame, 17982)

    def test_frames_ndf_at_29_97_does_not_drop(self) -> None:
        self.assertEqual(to_frames('01:00:00:00', '29.97').frame, 108000)

    def test_end_before_start_reported(self) -> None:
        self.assertIn('end-not-after-start', analyze([Clip(1, 'x', '00:00:02:00', '00:00:01:00')], '30').lines[0])

    def test_end_equal_start_reported(self) -> None:
        self.assertIn('end-not-after-start', analyze([Clip(1, 'x', '00:00:01:00', '00:00:01:00')], '30').lines[0])

    def test_end_after_start_prints_frames(self) -> None:
        self.assertIn('frames: 0 30 30', analyze([Clip(1, 'x', '00:00:00:00', '00:00:01:00')], '30').lines[0])

    def test_end_check_skipped_when_a_cell_has_a_finding(self) -> None:
        self.assertNotIn('end-not-after-start', '\n'.join(analyze([Clip(1, 'x', 'bad', '00:00:00:00')], '30').lines))

    def test_render_no_findings(self) -> None:
        self.assertEqual(render(Report([], 0), 0, '25'), ('summary: 0 findings in 0 clips at 25 fps\n', 0))

    def test_render_lines_and_summary(self) -> None:
        self.assertEqual(render(Report(['finding'], 1), 1, '25'), ('finding\nsummary: 1 findings in 1 clips at 25 fps\n', 1))

    def test_render_frames_line_not_a_finding(self) -> None:
        self.assertEqual(render(Report(['frames'], 0), 1, '25')[1], 0)

    def test_render_row_with_finding_has_no_frames_line(self) -> None:
        self.assertNotIn('frames:', '\n'.join(analyze([Clip(1, 'x', 'bad', '00:00:01:00')], '30').lines))

    def test_render_file_line_after_rows(self) -> None:
        self.assertTrue(analyze([Clip(1, 'x', '00:00:00:00', '00:00:01;00')], '29.97').lines[-1].startswith('file:'))

    def test_render_rate_as_given(self) -> None:
        self.assertIn('23.976 fps', render(Report([], 0), 0, '23.976')[0])

    def run_cli(self, args: List[str], data: bytes = b'') -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(args, out, err, io.BytesIO(data))
        return code, out.getvalue(), err.getvalue()

    def test_cli_ndf25_exit_0(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25', 'samples/ndf25.csv']), (0, 'row 1: Sample opener: frames: 250 324 74\nrow 2: Sample middle: frames: 45000 90000 45000\nsummary: 0 findings in 2 clips at 25 fps\n', ''))

    def test_cli_df2997_exit_0(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '29.97', 'samples/df2997.csv']), (0, 'row 1: Sample hour mark: frames: 107891 107892 1\nrow 2: Sample ten minutes: frames: 0 17982 17982\nrow 3: Sample minute: frames: 1799 1800 1\nrow 4: Sample hour: frames: 0 107892 107892\nsummary: 0 findings in 4 clips at 29.97 fps\n', ''))

    def test_cli_df5994_exit_0(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '59.94', 'samples/df5994.csv']), (0, 'row 1: Sample hour: frames: 0 215784 215784\nrow 2: Sample minute: frames: 3599 3600 1\nsummary: 0 findings in 2 clips at 59.94 fps\n', ''))

    def test_cli_bad_2997_exit_1(self) -> None:
        expected = '''row 1: Sample frame 45: start: bad-field: frames 45 is not below 30
row 2: Sample hours: start: bad-field: hours 24 is above 23
row 2: Sample hours: end: bad-field: hours 24 is above 23
row 3: Sample shape: start: bad-field: not a timecode shape
row 3: Sample shape: end: bad-field: not a timecode shape
row 4: Sample missing label: start: nonexistent-df-label: label 00:01:00;00 does not exist at 29.97 fps
row 5: Sample reversed: end: end-not-after-start: end frame 300 is not after start frame 600
row 6: Sample equal: end: end-not-after-start: end frame 900 is not after start frame 900
row 7: Sample drop form: frames: 3598 3746 148
row 8: Sample minutes: start: bad-field: minutes 60 is above 59
row 9: Sample good: frames: 30 60 30
file: mixed-separators: first ':' timecode on row 1, first ';' timecode on row 4
summary: 10 findings in 9 clips at 29.97 fps
'''
        self.assertEqual(self.run_cli(['--rate', '29.97', 'samples/bad.csv']), (1, expected, ''))

    def test_cli_bad_30_exit_1(self) -> None:
        expected = '''row 1: Sample frame 45: start: bad-field: frames 45 is not below 30
row 2: Sample hours: start: bad-field: hours 24 is above 23
row 2: Sample hours: end: bad-field: hours 24 is above 23
row 3: Sample shape: start: bad-field: not a timecode shape
row 3: Sample shape: end: bad-field: not a timecode shape
row 4: Sample missing label: start: df-separator-on-integer-rate: ';' is used at 30 fps, which has no drop-frame
row 4: Sample missing label: end: df-separator-on-integer-rate: ';' is used at 30 fps, which has no drop-frame
row 5: Sample reversed: end: end-not-after-start: end frame 300 is not after start frame 600
row 6: Sample equal: end: end-not-after-start: end frame 900 is not after start frame 900
row 7: Sample drop form: start: df-separator-on-integer-rate: ';' is used at 30 fps, which has no drop-frame
row 7: Sample drop form: end: df-separator-on-integer-rate: ';' is used at 30 fps, which has no drop-frame
row 8: Sample minutes: start: bad-field: minutes 60 is above 59
row 9: Sample good: frames: 30 60 30
file: mixed-separators: first ':' timecode on row 1, first ';' timecode on row 4
summary: 13 findings in 9 clips at 30 fps
'''
        self.assertEqual(self.run_cli(['--rate', '30', 'samples/bad.csv']), (1, expected, ''))

    def test_cli_stdin_dash(self) -> None:
        self.assertEqual(self.run_cli(['-', '--rate', '25'], b'clip,start,end\nx,00:00:00:00,00:00:01:00\n')[0], 0)

    def test_cli_rate_required(self) -> None:
        self.assertEqual(self.run_cli(['x']), (2, '', 'error: --rate is required\n'))

    def test_cli_rate_bad_value(self) -> None:
        for rate in ('29.970', '30.0', '119.88', ''):
            self.assertEqual(self.run_cli(['--rate', rate, 'x'])[2], 'error: --rate must be one of 23.976, 24, 25, 29.97, 30, 50, 59.94, 60\n')

    def test_cli_rate_missing_value(self) -> None:
        self.assertEqual(self.run_cli(['--rate'])[2], 'error: --rate needs a value\n')

    def test_cli_no_file(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25'])[2], 'error: expected one FILE argument\n')

    def test_cli_two_files(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25', 'a', 'b'])[2], 'error: expected one FILE argument\n')

    def test_cli_unknown_option(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25', 'a', '--bad'])[2], 'error: unknown option\n')

    def test_cli_missing_file(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25', 'samples/missing.csv'])[2], 'error: cannot read input\n')

    def test_cli_missing_column_exit_2(self) -> None:
        self.assertEqual(self.run_cli(['--rate', '25', '-'], b'clip,start\n'), (2, '', 'error: missing column end\n'))

    def test_cli_empty_stdout_on_error(self) -> None:
        with patch('timecode_check.cli.read_text', side_effect=InputError('cannot read input')):
            self.assertEqual(self.run_cli(['--rate', '25', 'x']), (2, '', 'error: cannot read input\n'))

    def test_cli_module_runs_as_main(self) -> None:
        self.assertIn('sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr, sys.stdin.buffer))', inspect.getsource(cli))
