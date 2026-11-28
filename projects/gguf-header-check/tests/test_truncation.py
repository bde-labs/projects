import unittest

from gguf_header_check.gguf import analyze
from gguf_header_check.load import read_hex


ROWS = [(0, 'bad-magic: first four bytes are not GGUF'), (4, 'table-exceeds-file: version at offset 4 needs 4 bytes but only 0 remain'), (8, 'table-exceeds-file: tensor_count at offset 8 needs 8 bytes but only 0 remain'), (16, 'table-exceeds-file: metadata_kv_count at offset 16 needs 8 bytes but only 0 remain'), (24, 'table-exceeds-file: tensor_count 1 at offset 8 needs 24 bytes but only 0 remain'), (48, 'table-exceeds-file: metadata_kv_count 5 at offset 16 needs 65 bytes but only 24 remain'), (89, 'table-exceeds-file: string value length 60 at offset 39 needs 60 bytes but only 50 remain'), (107, 'table-exceeds-file: key length at offset 107 needs 8 bytes but only 0 remain'), (115, 'table-exceeds-file: key length 1 at offset 107 needs 1 bytes but only 8 remain'), (116, 'table-exceeds-file: value type at offset 116 needs 4 bytes but only 0 remain'), (120, 'table-exceeds-file: value at offset 120 needs 4 bytes but only 0 remain'), (137, 'table-exceeds-file: bool value at offset 137 needs 1 bytes but only 0 remain'), (151, 'table-exceeds-file: array type at offset 151 needs 4 bytes but only 0 remain'), (155, 'table-exceeds-file: array length at offset 155 needs 8 bytes but only 0 remain'), (163, 'table-exceeds-file: array length 2 at offset 155 needs 2 bytes but only 8 remain'), (178, 'table-exceeds-file: string value length at offset 178 needs 8 bytes but only 0 remain'), (186, 'table-exceeds-file: string value length 2 at offset 178 needs 2 bytes but only 8 remain'), (188, 'table-exceeds-file: tensor name length at offset 188 needs 8 bytes but only 0 remain'), (196, 'table-exceeds-file: tensor name length 1 at offset 188 needs 1 bytes but only 8 remain'), (197, 'table-exceeds-file: n_dimensions at offset 197 needs 4 bytes but only 0 remain'), (201, 'table-exceeds-file: dimension at offset 201 needs 8 bytes but only 0 remain'), (209, 'table-exceeds-file: tensor type at offset 209 needs 4 bytes but only 0 remain'), (213, 'table-exceeds-file: tensor offset at offset 213 needs 8 bytes but only 0 remain'), (221, 'offset-out-of-bounds: tensor t ends at 232 but the file has 221 bytes'), (222, 'offset-out-of-bounds: tensor t ends at 232 but the file has 222 bytes'), (223, 'offset-out-of-bounds: tensor t ends at 232 but the file has 223 bytes'), (224, 'offset-out-of-bounds: tensor t ends at 232 but the file has 224 bytes'), (225, 'offset-out-of-bounds: tensor t ends at 232 but the file has 225 bytes'), (226, 'offset-out-of-bounds: tensor t ends at 232 but the file has 226 bytes'), (227, 'offset-out-of-bounds: tensor t ends at 232 but the file has 227 bytes'), (228, 'offset-out-of-bounds: tensor t ends at 232 but the file has 228 bytes'), (229, 'offset-out-of-bounds: tensor t ends at 232 but the file has 229 bytes'), (230, 'offset-out-of-bounds: tensor t ends at 232 but the file has 230 bytes'), (231, 'offset-out-of-bounds: tensor t ends at 232 but the file has 231 bytes')]


class TruncationTests(unittest.TestCase):
    def test_truncation_table(self) -> None:
        base = read_hex('samples/truncation-base.hex')
        for length, expected in ROWS:
            report = analyze(base[:length], length)
            self.assertTrue(report.findings, length)
            rule, detail = report.findings[0]
            self.assertEqual(rule + ': ' + detail, expected, length)
        for length in range(232, 240):
            self.assertFalse(analyze(base[:length], length).findings)

    def test_truncation_table_covers_every_field_name(self) -> None:
        fields = ('version', 'tensor_count', 'metadata_kv_count', 'key length',
                  'value type', 'value', 'bool value', 'string value length',
                  'array type', 'array length', 'tensor name length',
                  'n_dimensions', 'dimension', 'tensor type', 'tensor offset')
        for field in fields:
            self.assertTrue(any(': ' + field + ' at offset' in line for _, line in ROWS), field)
