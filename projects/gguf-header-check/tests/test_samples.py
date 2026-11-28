import io
import unittest

from gguf_header_check.cli import main


class SampleTests(unittest.TestCase):
    def test_cli_good_exit_0(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/good.hex'], stdout, stderr), 0)
        self.assertEqual(stdout.getvalue(), 'summary: 0 findings, 0 info, 3 tensors, 2 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_magic_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-magic.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'bad-magic: first four bytes are not GGUF\nsummary: 1 findings, 0 info, 0 tensors, 0 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_version_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-version.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'unsupported-version: version 1 is not 2 or 3\nsummary: 1 findings, 0 info, 0 tensors, 0 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_big_endian_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/big-endian.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'possibly-big-endian: version reads as 3 in big-endian order\nsummary: 1 findings, 0 info, 0 tensors, 0 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_tables_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-tables.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'table-exceeds-file: tensor_count 1000000 at offset 8 needs 24000000 bytes but only 104 remain\nsummary: 1 findings, 0 info, 0 tensors, 0 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_metadata_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-metadata.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'bad-bool: key flag bool value is 2, not 0 or 1\nname-too-long: tensor nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn... name is 65 bytes, above 64\nbad-dimensions: tensor d.five has n_dimensions 5, not 1 to 4\nsummary: 3 findings, 0 info, 1 tensors, 2 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_overflow_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/overflow.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'size-overflow: tensor huge byte size 18446744073713745920 is above 18446744073709551615\noffset-out-of-bounds: tensor huge ends at 18446744073713746048 but the file has 128 bytes\nsummary: 2 findings, 0 info, 1 tensors, 1 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_sum_overflow_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/sum-overflow.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'size-overflow: total tensor byte size 18446744073709551616 is above 18446744073709551615\noffset-out-of-bounds: tensor big.one ends at 9223372036854775968 but the file has 160 bytes\noffset-out-of-bounds: tensor big.two ends at 18446744073709551776 but the file has 160 bytes\nsummary: 3 findings, 0 info, 2 tensors, 1 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_offsets_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-offsets.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'offset-misaligned: tensor m.b offset 8 is not a multiple of 32\noffset-misaligned: tensor m.c offset 100 is not a multiple of 32\noffset-out-of-bounds: tensor m.c ends at 372 but the file has 288 bytes\noffset-out-of-bounds: tensor m.far ends at 4368 but the file has 288 bytes\ntensor-overlap: tensors m.a and m.b overlap\ninfo size-not-checked: tensor m.q type 2 is not a fixed-width type\nsummary: 5 findings, 1 info, 5 tensors, 1 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

    def test_cli_bad_alignment_exit_1(self) -> None:
        stdout, stderr = io.StringIO(), io.StringIO()
        self.assertEqual(main(['--hex', 'samples/bad-alignment.hex'], stdout, stderr), 1)
        self.assertEqual(stdout.getvalue(), 'bad-alignment: general.alignment is 12, not a nonzero multiple of 8\nsummary: 1 findings, 0 info, 1 tensors, 2 metadata entries\n')
        self.assertEqual(stderr.getvalue(), '')

