import inspect
import io
import unittest
from typing import List, Tuple
from unittest.mock import patch

from gguf_header_check import cli
from gguf_header_check.gguf import Report, analyze
from gguf_header_check.load import InputError, decode_hex, decode_text, read_header, read_hex
from gguf_header_check.report import render


def u(value: int, width: int) -> bytes:
    return value.to_bytes(width, 'little')


def string(value: bytes) -> bytes:
    return u(len(value), 8) + value


def metadata(key: bytes, typ: int, value: bytes) -> bytes:
    return string(key) + u(typ, 4) + value


def tensor(name: bytes, dims: List[int], typ: int = 0, offset: int = 0) -> bytes:
    return string(name) + u(len(dims), 4) + b''.join(u(x, 8) for x in dims) + u(typ, 4) + u(offset, 8)


def build(meta: List[bytes], tensors: List[bytes], extra: int = 256) -> bytes:
    return b'GGUF' + u(3, 4) + u(len(tensors), 8) + u(len(meta), 8) + b''.join(meta + tensors) + bytes(extra)


def rules(data: bytes, size: int = -1) -> List[str]:
    return [rule for rule, _ in analyze(data, len(data) if size < 0 else size).findings]


class CoreTests(unittest.TestCase):
    def test_decode_hex_ok(self) -> None:
        self.assertEqual(decode_hex('00ff'), b'\x00\xff')

    def test_decode_hex_comments_and_spaces_ignored(self) -> None:
        self.assertEqual(decode_hex('#comment\n00 \tff'), b'\x00\xff')

    def test_decode_hex_crlf_ok(self) -> None:
        self.assertEqual(decode_hex('00\r\nff'), b'\x00\xff')

    def test_decode_hex_odd_digits_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid hex'):
            decode_hex('a')

    def test_decode_hex_bad_char_raises(self) -> None:
        with self.assertRaises(InputError):
            decode_hex('gg')

    def test_decode_hex_empty_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is empty'):
            decode_hex('')

    def test_decode_hex_comment_only_raises(self) -> None:
        with self.assertRaises(InputError):
            decode_hex('# a\n')

    def test_decode_hex_unicode_line_separator_not_a_line_break(self) -> None:
        with self.assertRaises(InputError):
            decode_hex('00\u2028ff')

    def test_read_hex_bom_removed(self) -> None:
        self.assertEqual(read_hex('', lambda path, limit: b'\xef\xbb\xbf00'), b'\0')

    def test_read_hex_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'UTF-8'):
            read_hex('', lambda path, limit: b'\xff')

    def test_read_hex_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(read_hex('', lambda path, limit: b'00' * 524288)), 524288)

    def test_read_hex_1048577_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'too large'):
            decode_text(b'0' * 1048577)

    def test_read_hex_oserror_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'cannot read input'):
            read_hex('/missing-file')

    def test_read_header_uses_seams(self) -> None:
        self.assertEqual(read_header('x', lambda path, limit: u(limit, 4), lambda path: 12), (u(67108864, 4), 12))

    def test_read_header_zero_size_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'empty'):
            read_header('', lambda path, limit: b'', lambda path: 0)

    def test_read_header_oserror_raises(self) -> None:
        with self.assertRaises(InputError):
            read_header('/missing-file')

    def test_good_file_no_findings(self) -> None:
        data = build([], [])
        self.assertEqual(rules(data), [])

    def test_bad_magic(self) -> None:
        self.assertEqual(rules(b'GGUX'), ['bad-magic'])

    def test_bad_magic_on_short_file(self) -> None:
        self.assertEqual(rules(b'GG'), ['bad-magic'])

    def test_version_1_unsupported(self) -> None:
        self.assertEqual(rules(b'GGUF' + u(1, 4)), ['unsupported-version'])

    def test_version_4_unsupported(self) -> None:
        self.assertEqual(rules(b'GGUF' + u(4, 4)), ['unsupported-version'])

    def test_version_2_and_3_accepted(self) -> None:
        for version in (2, 3):
            self.assertEqual(rules(b'GGUF' + u(version, 4) + bytes(16)), [])

    def test_byte_swapped_version_3(self) -> None:
        self.assertEqual(rules(b'GGUF\0\0\0\3'), ['possibly-big-endian'])

    def test_byte_swapped_version_2(self) -> None:
        self.assertEqual(rules(b'GGUF\0\0\0\2'), ['possibly-big-endian'])

    def test_file_shorter_than_header_exceeds(self) -> None:
        self.assertEqual(rules(b'GGUF'), ['table-exceeds-file'])

    def test_tensor_count_huge_exceeds_without_loop(self) -> None:
        data = b'GGUF' + u(3, 4) + u(2**64-1, 8) + bytes(108)
        self.assertEqual(rules(data), ['table-exceeds-file'])

    def test_metadata_count_huge_exceeds_without_loop(self) -> None:
        data = b'GGUF' + u(3, 4) + u(0, 8) + u(2**64-1, 8) + bytes(100)
        self.assertEqual(rules(data), ['table-exceeds-file'])

    def test_every_prefix_of_base_reported_without_raising(self) -> None:
        base = read_hex('samples/truncation-base.hex')
        for length in range(232):
            self.assertTrue(analyze(base[:length], length).findings, length)
        self.assertFalse(analyze(base[:232], 232).findings)

    def test_header_too_large_when_window_shorter_than_size(self) -> None:
        data = b'GGUF' + u(3, 4) + u(0, 8) + u(1, 8) + u(100, 8) + bytes(68)
        self.assertEqual(rules(data, 200000000), ['header-too-large'])

    def test_bool_2_reported(self) -> None:
        self.assertIn('bad-bool', rules(build([metadata(b'flag', 7, b'\2')], [])))

    def test_unknown_value_type_stops(self) -> None:
        self.assertEqual(rules(build([metadata(b'x', 13, b'')], [])), ['unknown-value-type'])

    def test_unknown_array_item_type_stops(self) -> None:
        self.assertEqual(rules(build([metadata(b'x', 9, u(13, 4))], [])), ['unknown-value-type'])

    def test_n_dimensions_0_stops(self) -> None:
        self.assertEqual(rules(build([], [tensor(b'x', [])])), ['bad-dimensions'])

    def test_n_dimensions_5_stops(self) -> None:
        self.assertEqual(rules(build([], [tensor(b'x', [1]*5)])), ['bad-dimensions'])

    def test_zero_dimension_gives_zero_size(self) -> None:
        self.assertEqual(rules(build([], [tensor(b'x', [0])])), [])

    def test_alignment_zero_reported(self) -> None:
        self.assertEqual(rules(build([metadata(b'general.alignment', 4, u(0, 4))], [])), ['bad-alignment'])

    def test_offset_misaligned(self) -> None:
        self.assertIn('offset-misaligned', rules(build([], [tensor(b'x', [1], offset=1)])))

    def test_overlap_adjacent_pair(self) -> None:
        self.assertIn('tensor-overlap', rules(build([], [tensor(b'a', [16]), tensor(b'b', [1], offset=32)])))

    def test_quantized_is_info_not_finding(self) -> None:
        report = analyze(build([], [tensor(b'x', [1], 2)]), 1024)
        self.assertEqual(report.findings, [])
        self.assertEqual(report.info[0][0], 'size-not-checked')

    def test_render_clean(self) -> None:
        self.assertEqual(render(Report([], [], 0, 0)), ('summary: 0 findings, 0 info, 0 tensors, 0 metadata entries\n', 0))

    def test_render_caps_findings_at_200(self) -> None:
        output, code = render(Report([('a', 'b')]*201, [], 0, 0))
        self.assertIn('... 1 more findings not shown\n', output)
        self.assertEqual(code, 1)

    def test_render_caps_info_at_200(self) -> None:
        output, code = render(Report([], [('a', 'b')]*201, 0, 0))
        self.assertIn('... 1 more info lines not shown\n', output)
        self.assertEqual(code, 0)

    def test_cli_good_exit_0(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(cli.main(['--hex', 'samples/good.hex'], out, err), 0)
        self.assertEqual(out.getvalue(), 'summary: 0 findings, 0 info, 3 tensors, 2 metadata entries\n')

    def test_cli_stdin_dash(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(cli.main(['-'], out, err), 2)
        self.assertEqual(err.getvalue(), 'error: stdin is not supported\n')
        self.assertEqual(out.getvalue(), '')

    def test_cli_module_runs_as_main(self) -> None:
        self.assertIn("if __name__ == '__main__':", inspect.getsource(cli))
