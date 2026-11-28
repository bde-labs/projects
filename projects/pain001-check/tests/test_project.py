import inspect
import io
import unittest
from typing import List, Tuple
from unittest.mock import patch

from pain001_check import cli
from pain001_check.check import Report, analyze
from pain001_check.load import InputError, read_input
from pain001_check.parse import escape, parse_pain
from pain001_check.report import render


def payment(amount: str = '1.00', currency: str = 'EUR', refs: str = '') -> str:
    return f'<CdtTrfTxInf><PmtId>{refs}</PmtId><Amt><InstdAmt Ccy="{currency}">{amount}</InstdAmt></Amt></CdtTrfTxInf>'


def batch(payments: str, count: str = '1', total: str = '1.00', ref: str = '') -> str:
    return f'<PmtInf>{ref}<NbOfTxs>{count}</NbOfTxs><CtrlSum>{total}</CtrlSum>{payments}</PmtInf>'


def document(batches: str, count: str = '1', total: str = '1.00', ref: str = '') -> str:
    return f'<CstmrCdtTrfInitn><GrpHdr>{ref}<NbOfTxs>{count}</NbOfTxs><CtrlSum>{total}</CtrlSum></GrpHdr>{batches}</CstmrCdtTrfInitn>'


def findings(xml: str) -> str:
    return render(analyze(parse_pain(xml.encode('utf-8'))))[0]


class Tests(unittest.TestCase):
    def test_read_ok(self) -> None:
        self.assertEqual(read_input('x', lambda p, n: b'x'), b'x')
    def test_read_empty_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is empty'): read_input('x', lambda p, n: b'')
    def test_read_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(read_input('x', lambda p, n: b'x' * 1048576)), 1048576)
    def test_read_1048577_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is too large'): read_input('x', lambda p, n: b'x' * n)
    def test_read_oserror_raises(self) -> None:
        def fail(p: str, n: int) -> bytes:
            raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read input'): read_input('x', fail)
    def test_parse_good_returns_init_element(self) -> None:
        self.assertEqual(parse_pain(b'<CstmrCdtTrfInitn/>').tag, 'CstmrCdtTrfInitn')
    def test_parse_namespace_09_and_03_same(self) -> None:
        for version in ('09', '03'):
            self.assertEqual(analyze(parse_pain(read_input('samples/good' + ('-v03' if version == '03' else '') + '.xml'))).findings, [])
    def test_parse_no_namespace_ok(self) -> None:
        self.assertEqual(analyze(parse_pain(document(batch(payment())).encode())).payments, 1)
    def test_parse_init_element_not_the_root_ok(self) -> None:
        self.assertEqual(parse_pain(b'<a><CstmrCdtTrfInitn/></a>').tag, 'CstmrCdtTrfInitn')
    def test_parse_no_init_element_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not a pain.001 file'): parse_pain(b'<a/>')
    def test_parse_not_xml_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid XML'): parse_pain(b'<a>')
    def test_parse_doctype_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'DOCTYPE is not allowed'): parse_pain(b'<!DOCTYPE a><a/>')
    def test_parse_entity_declaration_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'DOCTYPE is not allowed'): parse_pain(b'<!ENTITY a "x">')
    def test_parse_utf16_declarations_refused(self) -> None:
        for encoding in ('utf-16', 'utf-16-le', 'utf-16-be'):
            for declaration in ('<!DOCTYPE CstmrCdtTrfInitn [<!ENTITY a "x">]>', '<!ENTITY a "x">'):
                with self.subTest(encoding=encoding, declaration=declaration):
                    data = (declaration + '<CstmrCdtTrfInitn/>').encode(encoding)
                    with self.assertRaisesRegex(InputError, 'DOCTYPE is not allowed'):
                        parse_pain(data)
    def test_parse_utf16_without_declarations(self) -> None:
        for encoding in ('utf-16', 'utf-16-le', 'utf-16-be'):
            with self.subTest(encoding=encoding):
                self.assertEqual(parse_pain('<CstmrCdtTrfInitn/>'.encode(encoding)).tag, 'CstmrCdtTrfInitn')
    def test_parse_billion_laughs_raises_doctype(self) -> None:
        with self.assertRaisesRegex(InputError, 'DOCTYPE is not allowed'): parse_pain(b'<!DOCTYPE a [<!ENTITY a "lol">]><a>&a;</a>')
    def test_parse_empty_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is empty'): parse_pain(b'')
    def test_parse_deeply_nested_raises_not_valid_xml(self) -> None:
        with patch('pain001_check.parse.ET.fromstring', side_effect=RecursionError):
            with self.assertRaisesRegex(InputError, 'not valid XML'): parse_pain(b'<a/>')
    def test_escape_cut_and_escaped(self) -> None:
        self.assertEqual(escape('a' * 39 + '\n' + 'x'), 'a' * 39 + r'\n...')
    def test_missing_grphdr(self) -> None:
        self.assertIn('GrpHdr is missing', findings('<CstmrCdtTrfInitn/>'))
    def test_missing_grphdr_nboftxs_and_ctrlsum(self) -> None:
        text = findings('<CstmrCdtTrfInitn><GrpHdr/></CstmrCdtTrfInitn>')
        self.assertIn('GrpHdr NbOfTxs is missing', text); self.assertIn('GrpHdr CtrlSum is missing', text)
    def test_missing_batch_nboftxs_and_ctrlsum(self) -> None:
        text = findings(document('<PmtInf/>', '0', '0'))
        self.assertIn('PmtInf 1 NbOfTxs is missing', text); self.assertIn('PmtInf 1 CtrlSum is missing', text)
    def test_missing_instdamt(self) -> None:
        self.assertIn('InstdAmt is missing', findings(document(batch('<CdtTrfTxInf/>'))))
    def test_nboftxs_not_whole_number(self) -> None:
        self.assertIn('not a whole number', findings(document(batch(payment()), '1.0')))
    def test_nboftxs_16_digits_bad(self) -> None:
        self.assertIn('not a whole number', findings(document(batch(payment()), '1234567890123456')))
    def test_ctrlsum_bad_number_forms(self) -> None:
        for value in ('abc', '-1.00', '1e3', ' 5.00', '5,00', ''):
            with self.subTest(value=value): self.assertIn('not a plain decimal number', findings(document(batch(payment()), total=value)))
    def test_instdamt_bad_number(self) -> None:
        self.assertIn('InstdAmt abc is not a plain decimal number', findings(document(batch(payment('abc')))))
    def test_bad_number_skips_sum_check(self) -> None:
        self.assertNotIn('sum-mismatch', findings(document(batch(payment('abc')))))
    def test_plain_decimal_without_fraction_ok(self) -> None:
        self.assertNotIn('number', findings(document(batch(payment('1'), total='1'), total='1')))
    def test_batch_count_mismatch(self) -> None:
        self.assertIn('PmtInf 1 NbOfTxs declares 2 but it has 1 payments', findings(document(batch(payment(), '2'))))
    def test_group_count_mismatch(self) -> None:
        self.assertIn('GrpHdr NbOfTxs declares 2 but the file has 1 payments', findings(document(batch(payment()), '2')))
    def test_counts_match_no_finding(self) -> None:
        self.assertNotIn('count-mismatch', findings(document(batch(payment()))))
    def test_nested_payments_counted_below_batch(self) -> None:
        self.assertNotIn('count-mismatch', findings(document(batch('<wrapper>' + payment() + '</wrapper>'))))
    def test_payment_outside_batch_counted_in_group(self) -> None:
        self.assertIn('file has 2 payments', findings(document(batch(payment()) + payment())))
    def test_count_mismatch_message_numbers(self) -> None:
        self.assertIn('declares 3 but it has 1 payments', findings(document(batch(payment(), '3'))))
    def test_batch_sum_mismatch(self) -> None:
        self.assertIn('PmtInf 1 CtrlSum declares 2 but its payments add up to 1.00', findings(document(batch(payment(), total='2'))))
    def test_group_sum_mismatch(self) -> None:
        self.assertIn('GrpHdr CtrlSum declares 2 but the payments add up to 1.00', findings(document(batch(payment()), total='2')))
    def test_sum_matches_by_value_150_2_vs_150_20(self) -> None:
        self.assertNotIn('sum-mismatch', findings(document(batch(payment('150.20'), total='150.2'), total='150.2')))
    def test_one_cent_rounded_sum_case(self) -> None:
        self.assertIn('sum-mismatch', findings(document(batch(payment('10.00') * 3, '3', '30.01'), '3', '30.01')))
    def test_sum_uses_decimal_not_float(self) -> None:
        self.assertNotIn('sum-mismatch', findings(document(batch(payment('0.1') + payment('0.2'), '2', '0.3'), '2', '0.3')))
    def test_sum_large_values_exact(self) -> None:
        self.assertNotIn('sum-mismatch', findings(document(batch(payment('999999999.99') * 2, '2', '1999999999.98'), '2', '1999999999.98')))
    def test_sum_skipped_when_amount_missing(self) -> None:
        self.assertNotIn('sum-mismatch', findings(document(batch('<CdtTrfTxInf/>', total='5'), total='5')))
    def test_group_sum_skipped_when_payment_outside_batch(self) -> None:
        self.assertNotIn('GrpHdr CtrlSum declares', findings(document(batch(payment()) + payment(), '2', '9')))
    def test_sum_mismatch_prints_values_as_parsed(self) -> None:
        self.assertIn('declares 2.00 but its payments add up to 1.0', findings(document(batch(payment('1.0'), total='2.00'))))
    def test_more_than_two_decimals(self) -> None:
        self.assertIn('more than two decimal places', findings(document(batch(payment('1.001')))))
    def test_trailing_zeros_not_counted(self) -> None:
        self.assertNotIn('decimal places', findings(document(batch(payment('1250.000'), total='1250'), total='1250')))
    def test_ctrlsum_more_than_two_decimals(self) -> None:
        self.assertIn('GrpHdr CtrlSum 1.001 has more', findings(document(batch(payment()), total='1.001')))
    def test_amount_below_0_01(self) -> None:
        self.assertIn('outside 0.01', findings(document(batch(payment('0')))))
    def test_amount_0_01_ok(self) -> None:
        self.assertNotIn('outside 0.01', findings(document(batch(payment('0.01')))))
    def test_amount_above_999999999_99(self) -> None:
        self.assertIn('outside 0.01', findings(document(batch(payment('1000000000')))))
    def test_amount_999999999_99_ok(self) -> None:
        self.assertNotIn('outside 0.01', findings(document(batch(payment('999999999.99')))))
    def test_ctrlsum_range_not_checked(self) -> None:
        self.assertNotIn('outside 0.01', findings(document(batch(payment()), total='0')))
    def test_currency_not_eur(self) -> None:
        self.assertIn('currency USD is not EUR', findings(document(batch(payment(currency='USD')))))
    def test_currency_missing(self) -> None:
        self.assertIn('currency none is not EUR', findings(document(batch(payment().replace(' Ccy="EUR"', '')))))
    def test_currency_lowercase_eur_rejected(self) -> None:
        self.assertIn('currency eur is not EUR', findings(document(batch(payment(currency='eur')))))
    def test_ref_ok_all_allowed_characters(self) -> None:
        self.assertNotIn('reference-chars', findings(document(batch(payment()), ref='<MsgId>Az09/-?:().,\'+ </MsgId>')))
    def test_ref_underscore_rejected(self) -> None:
        self.assertIn('outside the EPC Latin set', findings(document(batch(payment()), ref='<MsgId>a_b</MsgId>')))
    def test_ref_non_ascii_rejected(self) -> None:
        self.assertIn(r'\u20ac', findings(document(batch(payment()), ref='<MsgId>€</MsgId>')))
    def test_ref_starts_with_slash(self) -> None:
        self.assertIn('starts or ends with /', findings(document(batch(payment()), ref='<MsgId>/a</MsgId>')))
    def test_ref_ends_with_slash(self) -> None:
        self.assertIn('starts or ends with /', findings(document(batch(payment()), ref='<MsgId>a/</MsgId>')))
    def test_ref_double_slash(self) -> None:
        self.assertIn('contains //', findings(document(batch(payment()), ref='<MsgId>a//b</MsgId>')))
    def test_ref_three_independent_findings(self) -> None:
        self.assertEqual(findings(document(batch(payment()), ref='<MsgId>/_//</MsgId>')).count('reference-chars:'), 3)
    def test_ref_no_trimming(self) -> None:
        self.assertIn('outside the EPC Latin set', findings(document(batch(payment()), ref='<MsgId>a\n</MsgId>')))
    def test_ref_absent_not_checked(self) -> None:
        self.assertNotIn('reference-chars', findings(document(batch(payment()))))
    def test_ref_fields_checked(self) -> None:
        text = findings(document(batch(payment(refs='<InstrId>_</InstrId><EndToEndId>_</EndToEndId>'), ref='<PmtInfId>_</PmtInfId>'), ref='<MsgId>_</MsgId>'))
        for field in ('MsgId', 'PmtInfId', 'InstrId', 'EndToEndId'): self.assertIn(field + ' _ has', text)
    def test_finding_order_group_then_batches_then_group_mismatches(self) -> None:
        text = findings(document(batch(payment(), '2', ref='<PmtInfId>_</PmtInfId>'), '2', ref='<MsgId>_</MsgId>'))
        self.assertLess(text.index('MsgId'), text.index('PmtInfId')); self.assertLess(text.index('PmtInfId'), text.index('GrpHdr NbOfTxs declares'))
    def test_payment_findings_in_payment_order(self) -> None:
        text = findings(document(batch(payment('0') + payment('0'), '2', '0'), '2', '0'))
        self.assertLess(text.index('payment 1'), text.index('payment 2'))
    def test_render_clean(self) -> None:
        self.assertEqual(render(Report([], 0, 0)), ('summary: 0 findings in 0 payments, 0 batches\n', 0))
    def test_render_findings_then_summary(self) -> None:
        self.assertEqual(render(Report([('x', 'y')], 1, 2))[0], 'x: y\nsummary: 1 findings in 1 payments, 2 batches\n')
    def test_render_exit_1_with_findings(self) -> None:
        self.assertEqual(render(Report([('x', 'y')], 0, 0))[1], 1)
    def test_render_counts_in_summary(self) -> None:
        self.assertIn('4 payments, 3 batches', render(Report([], 4, 3))[0])

    def run_cli(self, args: List[str], data: bytes = b'') -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(args, out, err, io.BytesIO(data))
        return code, out.getvalue(), err.getvalue()
    def test_cli_good_exit_0(self) -> None:
        self.assertEqual(self.run_cli(["samples/good.xml"]), (0, 'summary: 0 findings in 3 payments, 2 batches\n', ""))
    def test_cli_good_v03_exit_0(self) -> None:
        self.assertEqual(self.run_cli(["samples/good-v03.xml"]), (0, 'summary: 0 findings in 1 payments, 1 batches\n', ""))
    def test_cli_bad_counts_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/bad-counts.xml"]), (1, 'count-mismatch: PmtInf 1 NbOfTxs declares 3 but it has 2 payments\ncount-mismatch: GrpHdr NbOfTxs declares 4 but the file has 3 payments\nsummary: 2 findings in 3 payments, 2 batches\n', ""))
    def test_cli_bad_sums_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/bad-sums.xml"]), (1, 'sum-mismatch: PmtInf 1 CtrlSum declares 150.20 but its payments add up to 150.25\nsum-mismatch: GrpHdr CtrlSum declares 350.51 but the payments add up to 350.50\nsummary: 2 findings in 3 payments, 2 batches\n', ""))
    def test_cli_one_cent_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/one-cent.xml"]), (1, 'sum-mismatch: PmtInf 1 CtrlSum declares 30.01 but its payments add up to 30.00\nsum-mismatch: GrpHdr CtrlSum declares 30.01 but the payments add up to 30.00\nsummary: 2 findings in 3 payments, 1 batches\n', ""))
    def test_cli_bad_amounts_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/bad-amounts.xml"]), (1, 'amount-format: GrpHdr CtrlSum 1000001261.005 has more than two decimal places\namount-format: PmtInf 1 CtrlSum 1000001261.005 has more than two decimal places\namount-format: PmtInf 1 payment 1 InstdAmt 10.005 has more than two decimal places\namount-format: PmtInf 1 payment 3 InstdAmt 0.00 is outside 0.01 to 999999999.99\namount-format: PmtInf 1 payment 4 InstdAmt 1000000000.00 is outside 0.01 to 999999999.99\namount-format: PmtInf 1 payment 5 InstdAmt currency USD is not EUR\nsummary: 6 findings in 5 payments, 1 batches\n', ""))
    def test_cli_missing_fields_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/missing-fields.xml"]), (1, 'missing-field: GrpHdr NbOfTxs is missing\nmissing-field: GrpHdr CtrlSum is missing\nmissing-field: PmtInf 1 NbOfTxs is missing\nmissing-field: PmtInf 1 CtrlSum is missing\nmissing-field: PmtInf 1 payment 1 InstdAmt is missing\nbad-number: PmtInf 1 payment 2 InstdAmt abc is not a plain decimal number\nsummary: 6 findings in 3 payments, 1 batches\n', ""))
    def test_cli_bad_refs_exit_1(self) -> None:
        self.assertEqual(self.run_cli(["samples/bad-refs.xml"]), (1, 'reference-chars: GrpHdr MsgId MSG_\\u20ac1 has a character outside the EPC Latin set\nreference-chars: PmtInf 1 PmtInfId /PMT starts or ends with /\nreference-chars: PmtInf 1 payment 1 InstrId A//B contains //\nreference-chars: PmtInf 1 payment 1 EndToEndId trail/ starts or ends with /\nsummary: 4 findings in 1 payments, 1 batches\n', ""))
    def test_cli_stdin_dash(self) -> None:
        self.assertEqual(self.run_cli(['-'], document(batch(payment())).encode())[0], 0)
    def test_cli_malformed_xml_exit_2(self) -> None:
        self.assertEqual(self.run_cli(['-'], b'<a>'), (2, '', 'error: not valid XML\n'))
    def test_cli_doctype_exit_2(self) -> None:
        self.assertEqual(self.run_cli(['-'], b'<!DOCTYPE a><a/>'), (2, '', 'error: DOCTYPE is not allowed\n'))
    def test_cli_no_file(self) -> None:
        self.assertEqual(self.run_cli([]), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_two_files(self) -> None:
        self.assertEqual(self.run_cli(['a', 'b']), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_unknown_option(self) -> None:
        self.assertEqual(self.run_cli(['--bad']), (2, '', 'error: unknown option\n'))
    def test_cli_missing_file(self) -> None:
        with patch('pain001_check.cli.read_input', side_effect=InputError('cannot read input')):
            self.assertEqual(self.run_cli(['missing']), (2, '', 'error: cannot read input\n'))
    def test_cli_empty_stdout_on_error(self) -> None:
        self.assertEqual(self.run_cli(['-'], b'')[1], '')
    def test_cli_module_runs_as_main(self) -> None:
        self.assertIn('sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr, sys.stdin.buffer))', inspect.getsource(cli))
