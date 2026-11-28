import io
import unittest
from typing import List, Optional, Tuple

from film_code_check.cli import main


def run_cli(data: bytes = b"", args: Optional[List[str]] = None) -> Tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    result = main(["-"] if args is None else args, io.BytesIO(data), stdout, stderr)
    return result, stdout.getvalue(), stderr.getvalue()


def document(instances: str = "", extra: str = "") -> bytes:
    return ("<file>" + extra + "<ALL_INSTANCES>" + instances + "</ALL_INSTANCES></file>").encode("utf-8")


def instance(identifier: str = "1", start: str = "0", end: str = "1", code: str = "Pass", extra: str = "") -> str:
    return "<instance><ID>{}</ID><start>{}</start><end>{}</end><code>{}</code>{}</instance>".format(identifier, start, end, code, extra)


class CliTests(unittest.TestCase):
    def assert_pass(self, data: bytes, count: int = 1) -> None:
        self.assertEqual(run_cli(data), (0, "PASS: {} instance(s)\n".format(count), ""))

    def assert_fail(self, data: bytes, problems: List[str], count: int = 1) -> None:
        output = "".join(problem + "\n" for problem in problems)
        output += "FAIL: {} problem(s) in {} instance(s)\n".format(len(problems), count)
        self.assertEqual(run_cli(data), (1, output, ""))

    def assert_error(self, data: bytes, message: str, args: Optional[List[str]] = None) -> None:
        result, stdout, stderr = run_cli(data, args)
        self.assertEqual(result, 2)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "error: " + message + "\n")

    def assert_parse_error(self, data: bytes) -> None:
        result, stdout, stderr = run_cli(data)
        self.assertEqual(result, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr.startswith("error: malformed XML: "))
        self.assertEqual(stderr.count("\n"), 1)

    def test_valid_sample(self) -> None:
        self.assertEqual(run_cli(args=["samples/valid.xml"]), (0, "PASS: 3 instance(s)\n", ""))

    def test_zero_instances(self) -> None:
        self.assert_pass(document(), 0)

    def test_ignored_children(self) -> None:
        self.assert_pass(document("<other/>" + instance(extra="<unknown/>"), "<SESSION_INFO/><ROWS/>"))

    def test_bom(self) -> None:
        self.assert_pass(b"\xef\xbb\xbf" + document(instance()))

    def test_utf8_declaration(self) -> None:
        self.assert_pass(b'<?xml version="1.0" encoding="UTF-8"?>' + document(instance()))

    def test_no_labels(self) -> None:
        self.assert_pass(document(instance()))

    def test_empty_label_values(self) -> None:
        self.assert_pass(document(instance(extra="<label><group/><text> </text></label>")))

    def test_root(self) -> None:
        self.assert_fail(b"<other/>", ["file: root element is <other>, expected <file>"], 0)

    def test_namespaced_root(self) -> None:
        self.assert_fail(b'<file xmlns="urn:a"/>', ["file: root element is <{urn:a}file>, expected <file>"], 0)

    def test_missing_container(self) -> None:
        self.assert_fail(b"<file/>", ["file: missing ALL_INSTANCES"], 0)

    def test_multiple_containers(self) -> None:
        self.assert_fail(b"<file><ALL_INSTANCES/><ALL_INSTANCES/></file>", ["file: more than one ALL_INSTANCES"], 0)

    def test_missing_id(self) -> None:
        data = instance().replace('<ID>1</ID>', '')
        self.assert_fail(document(data), ['instance 1: missing ID'])

    def test_multiple_id(self) -> None:
        data = instance().replace('<ID>1</ID>', '<ID>1</ID><ID>1</ID>')
        self.assert_fail(document(data), ['instance 1: more than one ID'])

    def test_empty_id(self) -> None:
        data = instance().replace('<ID>1</ID>', '<ID/>')
        self.assert_fail(document(data), ['instance 1: empty ID'])

    def test_missing_start(self) -> None:
        data = instance().replace('<start>0</start>', '')
        self.assert_fail(document(data), ['instance 1: missing start'])

    def test_multiple_start(self) -> None:
        data = instance().replace('<start>0</start>', '<start>0</start><start>0</start>')
        self.assert_fail(document(data), ['instance 1: more than one start'])

    def test_empty_start(self) -> None:
        data = instance().replace('<start>0</start>', '<start/>')
        self.assert_fail(document(data), ['instance 1: empty start'])

    def test_missing_end(self) -> None:
        data = instance().replace('<end>1</end>', '')
        self.assert_fail(document(data), ['instance 1: missing end'])

    def test_multiple_end(self) -> None:
        data = instance().replace('<end>1</end>', '<end>1</end><end>1</end>')
        self.assert_fail(document(data), ['instance 1: more than one end'])

    def test_empty_end(self) -> None:
        data = instance().replace('<end>1</end>', '<end/>')
        self.assert_fail(document(data), ['instance 1: empty end'])

    def test_missing_code(self) -> None:
        data = instance().replace('<code>Pass</code>', '')
        self.assert_fail(document(data), ['instance 1: missing code'])

    def test_multiple_code(self) -> None:
        data = instance().replace('<code>Pass</code>', '<code>Pass</code><code>Pass</code>')
        self.assert_fail(document(data), ['instance 1: more than one code'])

    def test_empty_code(self) -> None:
        data = instance().replace('<code>Pass</code>', '<code/>')
        self.assert_fail(document(data), ['instance 1: empty code'])

    def test_number_nan(self) -> None:
        self.assert_fail(document(instance(start='NaN')), ["instance 1: start is not a number"])

    def test_number_inf(self) -> None:
        self.assert_fail(document(instance(start='inf')), ["instance 1: start is not a number"])

    def test_number_exponent(self) -> None:
        self.assert_fail(document(instance(start='1e3')), ["instance 1: start is not a number"])

    def test_number_plus(self) -> None:
        self.assert_fail(document(instance(start='+1')), ["instance 1: start is not a number"])

    def test_number_leading_dot(self) -> None:
        self.assert_fail(document(instance(start='.5')), ["instance 1: start is not a number"])

    def test_number_trailing_dot(self) -> None:
        self.assert_fail(document(instance(start='1.')), ["instance 1: start is not a number"])

    def test_number_comma(self) -> None:
        self.assert_fail(document(instance(start='1,5')), ["instance 1: start is not a number"])

    def test_number_unicode_digit(self) -> None:
        self.assert_fail(document(instance(start='١')), ["instance 1: start is not a number"])

    def test_whitespace_empty(self) -> None:
        self.assert_fail(document(instance(code="  ")), ["instance 1: empty code"])

    def test_duplicate_id(self) -> None:
        self.assert_fail(document(instance() + instance()), ['instance 2: duplicate ID "1" (first at instance 1)'], 2)

    def test_duplicate_stripped_id(self) -> None:
        self.assert_fail(document(instance(identifier=" 1 ") + instance()), ['instance 2: duplicate ID "1" (first at instance 1)'], 2)

    def test_three_duplicate_ids(self) -> None:
        self.assert_fail(document(instance() * 3), ['instance 2: duplicate ID "1" (first at instance 1)', 'instance 3: duplicate ID "1" (first at instance 1)'], 3)

    def test_negative_start(self) -> None:
        self.assert_fail(document(instance(start="-0")), ["instance 1: start is negative"])

    def test_negative_end(self) -> None:
        self.assert_fail(document(instance(end="-1.2")), ["instance 1: end is negative"])

    def test_start_greater(self) -> None:
        self.assert_fail(document(instance(start="2")), ["instance 1: start is not less than end"])

    def test_start_equal(self) -> None:
        self.assert_fail(document(instance(start="1")), ["instance 1: start is not less than end"])

    def test_decimal_equal(self) -> None:
        self.assert_fail(document(instance(start="0.10", end="0.1")), ["instance 1: start is not less than end"])

    def test_decimal_valid(self) -> None:
        self.assert_pass(document(instance(start="0.10", end="0.11")))

    def test_invalid_time_skips_order(self) -> None:
        self.assert_fail(document(instance(start="bad", end="0")), ["instance 1: start is not a number"])

    def test_label_missing_group(self) -> None:
        self.assert_fail(document(instance(extra="<label><text/></label>")), ["instance 1 label 1: missing group"])

    def test_label_missing_text(self) -> None:
        self.assert_fail(document(instance(extra="<label><group/></label>")), ["instance 1 label 1: missing text"])

    def test_label_multiple_group(self) -> None:
        self.assert_fail(document(instance(extra="<label><group/><group/><text/></label>")), ["instance 1 label 1: more than one group"])

    def test_label_multiple_text(self) -> None:
        self.assert_fail(document(instance(extra="<label><group/><text/><text/></label>")), ["instance 1 label 1: more than one text"])

    def test_second_label(self) -> None:
        self.assert_fail(document(instance(extra="<label><group/><text/></label><label/>")), ["instance 1 label 2: missing group", "instance 1 label 2: missing text"])

    def test_problem_order(self) -> None:
        first = instance()
        second = '<instance><ID>1</ID><start>-1</start><end>bad</end><code/><label><text/><text/></label></instance>'
        self.assert_fail(document(first + second), ["instance 2: empty code", 'instance 2: duplicate ID "1" (first at instance 1)', "instance 2: start is negative", "instance 2: end is not a number", "instance 2 label 1: missing group", "instance 2 label 1: more than one text"], 2)

    def test_instance_order_and_counts(self) -> None:
        self.assert_fail(document(instance(start="bad") + instance(identifier="2", end="bad")), ["instance 1: start is not a number", "instance 2: end is not a number"], 2)

    def test_no_argument(self) -> None:
        self.assert_error(b"", "expected one input path or -", [])

    def test_two_arguments(self) -> None:
        self.assert_error(b"", "expected one input path or -", ["a", "b"])

    def test_option_argument(self) -> None:
        self.assert_error(b"", "expected one input path or -", ["-x"])

    def test_missing_path(self) -> None:
        self.assert_error(b"", "cannot read samples/no-such-file.xml", ["samples/no-such-file.xml"])

    def test_directory_path(self) -> None:
        self.assert_error(b"", "cannot read samples", ["samples"])

    def test_invalid_utf8(self) -> None:
        self.assert_error(b"\xff", "input is not valid UTF-8")

    def test_empty_input(self) -> None:
        self.assert_error(b"", "empty input")

    def test_whitespace_input(self) -> None:
        self.assert_error(b" \n\t", "empty input")

    def test_iso_encoding(self) -> None:
        self.assert_error(b'<?xml version="1.0" encoding="ISO-8859-1"?><file/>', "only UTF-8 input is supported")

    def test_utf16_encoding(self) -> None:
        self.assert_error(b'<?xml version="1.0" encoding="UTF-16"?><file/>', "only UTF-8 input is supported")

    def test_doctype(self) -> None:
        self.assert_error(b"", "DOCTYPE and entity declarations are not allowed", ["samples/doctype.xml"])

    def test_entity(self) -> None:
        self.assert_error(b'<!ENTITY x "x"><file/>', "DOCTYPE and entity declarations are not allowed")

    def test_doctype_in_comment(self) -> None:
        self.assert_error(b"<!-- <!DOCTYPE --><file/>", "DOCTYPE and entity declarations are not allowed")

    def test_mismatched_tag(self) -> None:
        self.assert_parse_error(b"<file><x></file>")

    def test_junk_after_root(self) -> None:
        self.assert_parse_error(b"<file/>junk")

    def test_undeclared_prefix(self) -> None:
        self.assert_parse_error(b"<x:file/>")

    def test_stdin(self) -> None:
        self.assert_pass(document(instance()))

    def test_broken_structure_sample(self) -> None:
        self.assertEqual(run_cli(args=["samples/broken-structure.xml"]), (1, "instance 1: missing code\nFAIL: 1 problem(s) in 1 instance(s)\n", ""))

    def test_broken_values_sample(self) -> None:
        self.assertEqual(run_cli(args=["samples/broken-values.xml"]), (1, "instance 1: start is not less than end\nFAIL: 1 problem(s) in 1 instance(s)\n", ""))
