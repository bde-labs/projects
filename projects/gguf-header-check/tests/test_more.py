import io
import unittest
from unittest.mock import patch
from gguf_header_check import cli
from gguf_header_check.gguf import Report, analyze
from gguf_header_check.report import render
from tests.test_core import build, metadata, tensor, u, rules


class MoreTests(unittest.TestCase):
    def test_key_65535_ok_and_65536_too_long(self) -> None:
        for n in (65535, 65536):
            self.assertEqual('key-too-long' in rules(build([metadata(b'x'*n, 0, b'\0')], [])), n == 65536)

    def test_bool_0_and_1_ok(self) -> None:
        for n in (0, 1):
            self.assertEqual(rules(build([metadata(b'x', 7, u(n, 1))], [])), [])

    def test_alignment_uint32_used(self) -> None:
        self.assertEqual(rules(build([metadata(b'general.alignment', 4, u(8, 4))], [tensor(b'x', [1], offset=8)])), [])

    def test_first_alignment_entry_wins(self) -> None:
        entries = [metadata(b'general.alignment', 4, u(8, 4)), metadata(b'general.alignment', 4, u(0, 4))]
        self.assertEqual(rules(build(entries, [])), [])

    def test_alignment_wrong_type_reported(self) -> None:
        self.assertEqual(rules(build([metadata(b'general.alignment', 0, b'\0')], [])), ['bad-alignment'])

    def test_key_text_escaped_and_cut(self) -> None:
        report = analyze(build([metadata(b'\n' * 65536, 0, b'\0')], []), 70000)
        self.assertIn('\\n', report.findings[0][1])
        self.assertIn('...', report.findings[0][1])

    def test_invalid_utf8_key_replaced(self) -> None:
        data = build([metadata(b'\xff', 13, b'')], [])
        self.assertIn('\\ufffd', analyze(data, len(data)).findings[0][1])

    def test_tensor_name_64_ok_65_too_long(self) -> None:
        for n in (64, 65):
            self.assertEqual('name-too-long' in rules(build([], [tensor(b'n'*n, [1])])), n == 65)

    def test_n_dimensions_1_to_4_ok(self) -> None:
        for n in range(1, 5):
            self.assertEqual(rules(build([], [tensor(b'x', [1]*n)])), [])

    def test_findings_before_stop_are_kept(self) -> None:
        self.assertEqual(rules(build([metadata(b'x', 7, b'\2')], [tensor(b'x', [])])), ['bad-bool', 'bad-dimensions'])

    def test_no_size_checks_after_stop(self) -> None:
        self.assertEqual(rules(build([], [tensor(b'x', [2**63]), tensor(b'y', [])])), ['bad-dimensions'])

    def test_element_count_2_63_minus_1_ok_and_2_63_overflows(self) -> None:
        for n in (2**63-1, 2**63):
            self.assertEqual('element count' in str(analyze(build([], [tensor(b'x', [n], 24)]), 2**65).findings), n == 2**63)

    def test_goal_shape_f32_byte_size_overflows(self) -> None:
        data = build([], [tensor(b'x', [1024, 1024, 2**42+1, 1])])
        self.assertIn('byte size', str(analyze(data, 2**70).findings))

    def test_each_fixed_width_type_width(self) -> None:
        for typ, width in ((0,4),(1,2),(24,1),(25,2),(26,4),(27,8),(28,8),(30,2)):
            data = build([], [tensor(b'x', [1], typ)], 0)
            start = (len(data)+31)//32*32
            self.assertEqual(rules(data, start+width), [])
            self.assertIn('offset-out-of-bounds', rules(data, start+width-1))

    def test_sum_overflow_when_each_fits(self) -> None:
        data = build([], [tensor(b'a', [2**60], 28), tensor(b'b', [2**60], 28, 2**63)])
        self.assertIn('total tensor byte size', str(analyze(data, 2**70).findings))

    def test_sum_not_reported_when_one_overflows(self) -> None:
        data = build([], [tensor(b'a', [2**63], 28)])
        self.assertNotIn('total tensor byte size', str(analyze(data, 2**70).findings))

    def test_non_fixed_width_not_in_sum(self) -> None:
        data = build([], [tensor(b'a', [2**63], 2)])
        self.assertNotIn('total tensor byte size', str(analyze(data, 2**70).findings))

    def test_alignment_not_multiple_of_8_reported(self) -> None:
        self.assertEqual(rules(build([metadata(b'general.alignment', 4, u(12, 4))], [])), ['bad-alignment'])

    def test_alignment_8_16_32_64_ok(self) -> None:
        for n in (8, 16, 32, 64):
            self.assertEqual(rules(build([metadata(b'general.alignment', 4, u(n, 4))], [])), [])

    def test_offset_checks_skipped_after_bad_alignment(self) -> None:
        self.assertEqual(rules(build([metadata(b'general.alignment', 4, u(0, 4))], [tensor(b'x', [999], offset=1)])), ['bad-alignment'])

    def test_offset_exact_end_ok(self) -> None:
        data = build([], [tensor(b'x', [2])], 0)
        size = (len(data)+31)//32*32 + 8
        self.assertEqual(rules(data, size), [])

    def test_offset_one_past_end_out_of_bounds(self) -> None:
        data = build([], [tensor(b'x', [2])], 0)
        size = (len(data)+31)//32*32 + 7
        self.assertEqual(rules(data, size), ['offset-out-of-bounds'])

    def test_data_start_rounded_up_to_alignment(self) -> None:
        data = build([], [tensor(b'x', [1])], 0)
        self.assertIn(str((len(data)+31)//32*32 + 4), analyze(data, len(data)).findings[0][1])

    def test_out_of_bounds_uses_exact_integers(self) -> None:
        data = build([], [tensor(b'x', [1], 0, 2**64-32)])
        self.assertIn(str(((len(data)-256+31)//32*32) + 2**64-32 + 4), str(analyze(data, len(data)).findings))

    def test_overlap_touching_ranges_ok(self) -> None:
        self.assertNotIn('tensor-overlap', rules(build([], [tensor(b'a', [8]), tensor(b'b', [1], offset=32)])))

    def test_overlap_zero_size_ignored(self) -> None:
        self.assertNotIn('tensor-overlap', rules(build([], [tensor(b'a', [0]), tensor(b'b', [1])])))

    def test_overlap_sorted_by_offset(self) -> None:
        data = build([], [tensor(b'b', [1], offset=32), tensor(b'a', [16])])
        self.assertIn(('tensor-overlap', 'tensors a and b overlap'), analyze(data, len(data)).findings)

    def test_info_lines_in_tensor_order(self) -> None:
        data = build([], [tensor(b'b', [1], 2), tensor(b'a', [1], 3)])
        self.assertIn('tensor b', analyze(data, len(data)).info[0][1])

    def test_render_findings_then_info_then_summary(self) -> None:
        text, code = render(Report([('a','b')], [('c','d')], 1, 2))
        self.assertEqual(text, 'a: b\ninfo c: d\nsummary: 1 findings, 1 info, 1 tensors, 2 metadata entries\n')
        self.assertEqual(code, 1)

    def test_render_info_only_exit_0(self) -> None:
        self.assertEqual(render(Report([], [('a','b')], 0, 0))[1], 0)

    def test_render_true_counts_in_summary(self) -> None:
        self.assertIn('201 findings, 202 info, 3 tensors, 4 metadata entries', render(Report([('a','b')]*201, [('c','d')]*202, 3, 4))[0])

    def test_cli_binary_path_uses_read_header(self) -> None:
        data = build([], [])
        with patch('gguf_header_check.cli.read_header', return_value=(data, len(data))) as reader:
            self.assertEqual(cli.main(['x'], io.StringIO(), io.StringIO()), 0)
            reader.assert_called_once_with('x')

    def test_cli_hex_flag_any_position(self) -> None:
        self.assertEqual(cli.main(['samples/good.hex', '--hex'], io.StringIO(), io.StringIO()), 0)

    def test_cli_no_file(self) -> None:
        self.assertEqual(cli.main([], io.StringIO(), io.StringIO()), 2)

    def test_cli_two_files(self) -> None:
        self.assertEqual(cli.main(['a','b'], io.StringIO(), io.StringIO()), 2)

    def test_cli_unknown_option(self) -> None:
        err = io.StringIO()
        self.assertEqual(cli.main(['--bad'], io.StringIO(), err), 2)
        self.assertEqual(err.getvalue(), 'error: unknown option\n')

    def test_cli_missing_file(self) -> None:
        err = io.StringIO()
        self.assertEqual(cli.main(['/missing-file'], io.StringIO(), err), 2)
        self.assertEqual(err.getvalue(), 'error: cannot read input\n')

    def test_cli_empty_stdout_on_error(self) -> None:
        out = io.StringIO()
        cli.main([], out, io.StringIO())
        self.assertEqual(out.getvalue(), '')

    def test_tensor_count_exact_fit_ok(self) -> None:
        data = b'GGUF' + u(3, 4) + u(1, 8) + u(0, 8) + bytes(24)
        self.assertEqual(rules(data), ['bad-dimensions'])

    def test_string_length_huge_exceeds(self) -> None:
        data = build([metadata(b'x', 8, u(2**64-1, 8))], [])
        self.assertEqual(rules(data), ['table-exceeds-file'])

    def test_array_length_huge_exceeds(self) -> None:
        data = build([metadata(b'x', 9, u(0, 4) + u(2**64-1, 8))], [])
        self.assertEqual(rules(data), ['table-exceeds-file'])

    def test_array_of_strings_length_checked_against_8_bytes_each(self) -> None:
        data = build([metadata(b'x', 9, u(8, 4) + u(2, 8))], [], 0)
        self.assertIn('needs 16 bytes', analyze(data, len(data)).findings[0][1])

    def test_offsets_in_exceeds_message(self) -> None:
        data = b'GGUF' + u(3, 4) + bytes(8)
        self.assertEqual(analyze(data, len(data)).findings[0][1], 'metadata_kv_count at offset 16 needs 8 bytes but only 0 remain')

    def test_arrays_nested_four_deep_ok_five_deep_stops(self) -> None:
        for depth in (4, 5):
            value = u(0, 4) + u(1, 8) + b'\0'
            for _ in range(depth - 1):
                value = u(9, 4) + u(1, 8) + value
            result = rules(build([metadata(b'x', 9, value)], []))
            self.assertEqual(result, [] if depth == 4 else ['unknown-value-type'])

    def test_every_known_value_type_skipped_correctly(self) -> None:
        widths = {0:1, 1:1, 2:2, 3:2, 4:4, 5:4, 6:4, 7:1, 10:8, 11:8, 12:8}
        for typ, width in widths.items():
            for value_type, value in ((typ, bytes(width)), (9, u(typ, 4) + u(1, 8) + bytes(width))):
                self.assertEqual(rules(build([metadata(b'x', value_type, value), metadata(b'y', 0, b'\0')], [])), [])
        for value in (u(8, 4) + u(1, 8) + u(1, 8) + b'x', u(9, 4) + u(1, 8) + u(0, 4) + u(1, 8) + b'\0'):
            self.assertEqual(rules(build([metadata(b'x', 9, value)], [])), [])
        self.assertEqual(rules(build([metadata(b'x', 8, u(1, 8) + b'x')], [])), [])

    def test_byte_size_2_64_minus_1_ok_and_2_64_overflows(self) -> None:
        for typ, dims, overflow in ((24, [2**64-1], False), (28, [2**61], True)):
            data = build([], [tensor(b'x', dims, typ)])
            self.assertEqual('byte size' in str(analyze(data, 2**70).findings), overflow)

    def test_finding_order(self) -> None:
        data = build([metadata(b'flag', 7, b'\2')], [tensor(b'a', [16]), tensor(b'b', [4], offset=8), tensor(b'q', [1], 2)])
        report = analyze(data, len(data))
        self.assertEqual([r for r, _ in report.findings], ['bad-bool', 'offset-misaligned', 'tensor-overlap'])
        self.assertEqual(report.info[0][0], 'size-not-checked')
