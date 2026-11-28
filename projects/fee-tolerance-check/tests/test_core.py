import unittest
from decimal import Decimal as D
from fee_tolerance_check.load import InputError, decode_text, read_text
from fee_tolerance_check.fees import Fee, parse_csv
from fee_tolerance_check.tolerance import Finding, Result, analyze, bucket_of, escape, fmt
from fee_tolerance_check.report import render

HEADER = 'fee_id,name,kind,paid_to,required,shoppable,on_list,performed,le_amount,cd_amount,revised_amount,revision_reason'
ROW = 'id,secret,loan_cost,creditor,Y,N,,Y,100,100,,'


def fee(**changes: object) -> Fee:
    return Fee(1, 'id', 'loan_cost', 'creditor', True, False, '', True, D('100'), D('100'), None, '')._replace(**changes)


class Tests(unittest.TestCase):
    def test_read_bom_removed(self) -> None:
        self.assertEqual(read_text('x', lambda p, n: b'\xef\xbb\xbfabc'), 'abc')
    def test_read_not_utf8_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid UTF-8'): decode_text(b'\xff')
    def test_read_exactly_1048576_bytes_ok(self) -> None:
        self.assertEqual(len(decode_text(b'a' * 1048576)), 1048576)
    def test_read_1048577_bytes_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'too large'): read_text('x', lambda p, n: b'a' * n)
    def test_read_oserror_raises(self) -> None:
        def fail(path: str, limit: int) -> bytes: raise OSError()
        with self.assertRaisesRegex(InputError, 'cannot read input'): read_text('x', fail)
    def test_parse_ok(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n' + ROW)[0], fee())
    def test_parse_empty_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'input is empty'): parse_csv('')
    def test_parse_missing_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'missing column fee_id'): parse_csv('name')
    def test_parse_duplicate_column_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'duplicate column'): parse_csv('x,x')
    def test_parse_bad_csv_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'not valid CSV'): parse_csv('"broken')
    def test_parse_wrong_field_count_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'wrong number'): parse_csv(HEADER + '\nx')
    def test_parse_blank_middle_line_raises(self) -> None:
        with self.assertRaisesRegex(InputError, 'wrong number'): parse_csv(HEADER + '\n\n' + ROW)
    def bad(self, column: str, value: str) -> None:
        cells = ROW.split(','); cells[HEADER.split(',').index(column)] = value
        with self.assertRaisesRegex(InputError, 'bad ' + column): parse_csv(HEADER + '\n' + ','.join(cells))
    def test_parse_bad_kind_raises(self) -> None: self.bad('kind', 'other')
    def test_parse_bad_paid_to_raises(self) -> None: self.bad('paid_to', 'other')
    def test_parse_bad_yes_no_raises(self) -> None:
        for col in ('required', 'shoppable', 'performed'): self.bad(col, 'y')
    def test_parse_bad_on_list_raises(self) -> None: self.bad('on_list', 'y')
    def test_parse_empty_fee_id_raises(self) -> None: self.bad('fee_id', '')
    def test_parse_bad_amount_raises(self) -> None:
        for value in ('-1', '"1,000"', '$1', '1.001'):
            self.bad('le_amount', value)
    def test_parse_empty_cd_amount_raises(self) -> None: self.bad('cd_amount', '')
    def test_parse_optional_columns_absent_ok(self) -> None:
        self.assertEqual(parse_csv(','.join(HEADER.split(',')[:10]) + '\n' + ','.join(ROW.split(',')[:10]))[0], fee())
    def test_parse_extra_columns_ignored(self) -> None:
        self.assertEqual(parse_csv(HEADER + ',extra\n' + ROW + ',value')[0], fee())
    def test_parse_crlf_ok(self) -> None: self.assertEqual(parse_csv(HEADER + '\r\n' + ROW + '\r\n')[0], fee())
    def test_parse_unicode_line_separator_not_a_line_break(self) -> None:
        self.assertEqual(parse_csv(HEADER + '\n' + ROW.replace('secret', 'a\u2028b'))[0], fee())
    def test_bucket_prepaid_interest_unlimited(self) -> None: self.assertEqual(bucket_of(fee(kind='prepaid_interest')), 'unlimited')
    def test_bucket_property_insurance_unlimited(self) -> None: self.assertEqual(bucket_of(fee(kind='property_insurance')), 'unlimited')
    def test_bucket_escrow_unlimited(self) -> None: self.assertEqual(bucket_of(fee(kind='escrow')), 'unlimited')
    def test_bucket_property_tax_unlimited(self) -> None: self.assertEqual(bucket_of(fee(kind='property_tax')), 'unlimited')
    def test_bucket_recording_fee_ten_percent(self) -> None: self.assertEqual(bucket_of(fee(kind='recording_fee')), 'ten_percent')
    def test_bucket_transfer_tax_zero(self) -> None: self.assertEqual(bucket_of(fee(kind='transfer_tax', paid_to='government')), 'zero')
    def test_bucket_lender_credit_zero(self) -> None: self.assertEqual(bucket_of(fee(kind='lender_credit', paid_to='government')), 'zero')
    def test_bucket_creditor_zero(self) -> None: self.assertEqual(bucket_of(fee(paid_to='creditor')), 'zero')
    def test_bucket_broker_zero(self) -> None: self.assertEqual(bucket_of(fee(paid_to='broker')), 'zero')
    def test_bucket_affiliate_zero(self) -> None: self.assertEqual(bucket_of(fee(paid_to='affiliate')), 'zero')
    def test_bucket_government_loan_cost_unlimited(self) -> None: self.assertEqual(bucket_of(fee(paid_to='government')), 'unlimited')
    def test_bucket_third_party_not_required_unlimited(self) -> None: self.assertEqual(bucket_of(fee(paid_to='third_party', required=False)), 'unlimited')
    def test_bucket_third_party_required_not_shoppable_zero(self) -> None: self.assertEqual(bucket_of(fee(paid_to='third_party')), 'zero')
    def test_bucket_third_party_shoppable_on_list_ten_percent(self) -> None: self.assertEqual(bucket_of(fee(paid_to='third_party', shoppable=True, on_list='Y')), 'ten_percent')
    def test_bucket_third_party_shoppable_list_empty_ten_percent(self) -> None: self.assertEqual(bucket_of(fee(paid_to='third_party', shoppable=True)), 'ten_percent')
    def test_bucket_third_party_shoppable_off_list_unlimited(self) -> None: self.assertEqual(bucket_of(fee(paid_to='third_party', shoppable=True, on_list='N')), 'unlimited')
    def test_bucket_kind_beats_paid_to(self) -> None: self.assertEqual(bucket_of(fee(kind='recording_fee', paid_to='creditor')), 'ten_percent')
    def test_zero_increase_reported(self) -> None: self.assertEqual(analyze([fee(cd_amount=D('101'))], None).zero_excess, D('1'))
    def test_zero_equal_ok(self) -> None: self.assertFalse(analyze([fee()], None).findings)
    def test_zero_decrease_ok(self) -> None: self.assertFalse(analyze([fee(cd_amount=D('99'))], None).findings)
    def test_zero_missing_from_estimate_baseline_zero(self) -> None: self.assertEqual(analyze([fee(le_amount=None)], None).zero_excess, D('100'))
    def test_zero_lender_credit_cut_reported(self) -> None: self.assertEqual(analyze([fee(kind='lender_credit', le_amount=D('750'), cd_amount=D('500'))], None).zero_excess, D('250'))
    def test_zero_lender_credit_increase_ok(self) -> None: self.assertFalse(analyze([fee(kind='lender_credit', cd_amount=D('101'))], None).findings)
    def test_zero_excess_summed_across_rows(self) -> None: self.assertEqual(analyze([fee(cd_amount=D('101')), fee(cd_amount=D('102'))], None).zero_excess, D('3'))
    def test_large_amounts_keep_precision(self) -> None:
        result = analyze([fee(le_amount=D('999999999999999999999999999999'), cd_amount=D('1000000000000000000000000000000'))], None)
        self.assertEqual(result.zero_excess, D('1'))
        self.assertEqual(fmt(D('999999999999999999999999999999')), '999999999999999999999999999999.00')
    def test_zero_cent_precision(self) -> None: self.assertEqual(analyze([fee(cd_amount=D('100.01'))], None).zero_excess, D('.01'))
    def ten(self, *fees: Fee) -> Result: return analyze(list(fees), None)
    def test_ten_at_limit_ok(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', le_amount=D('1000'), cd_amount=D('1100'))).ten_excess, 0)
    def test_ten_one_cent_over_reported(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', cd_amount=D('110.01'))).ten_excess, D('.01'))
    def test_ten_notary_fee_missing_from_estimate(self) -> None:
        self.assertEqual(self.ten(fee(kind='recording_fee', le_amount=D('1000'), cd_amount=D('1100')), fee(kind='recording_fee', le_amount=None, cd_amount=D('10'))).ten_excess, D('10'))
    def test_ten_not_performed_left_out_of_estimate(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', performed=False, cd_amount=D('1'))).ten_excess, D('1'))
    def test_ten_sum_not_per_fee(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', cd_amount=D('120')), fee(kind='recording_fee', cd_amount=D('80'))).ten_excess, 0)
    def test_ten_excess_rounded_up_to_cent(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', le_amount=D('.01'), cd_amount=D('.02'))).ten_excess, D('.01'))
    def test_ten_limit_uses_exact_decimals(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', le_amount=D('.09'), cd_amount=D('.10'))).ten_excess, D('.01'))
    def test_ten_no_dollar_rounding(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', le_amount=D('1.00'), cd_amount=D('1.11'))).ten_excess, D('.01'))
    def test_ten_no_rows_ok(self) -> None: self.assertEqual(self.ten().ten_excess, 0)
    def test_unlimited_never_reported(self) -> None: self.assertFalse(analyze([fee(kind='escrow', cd_amount=D('999'))], None).findings)
    def test_revision_valid_reason_replaces_baseline(self) -> None:
        for reason in ('changed_circumstance', 'eligibility', 'consumer_request', 'rate_lock', 'expiration', 'construction_delay'):
            self.assertEqual(analyze([fee(revised_amount=D('150'), revision_reason=reason, cd_amount=D('151'))], None).zero_excess, D('1'))
    def test_revision_no_reason_reported_uses_le(self) -> None:
        result = analyze([fee(revised_amount=D('150'), cd_amount=D('110'))], None); self.assertEqual((result.findings[0].rule, result.zero_excess), ('revision-no-reason', D('10')))
    def test_revision_unknown_reason_reported_uses_le(self) -> None:
        result = analyze([fee(revised_amount=D('150'), revision_reason='weather', cd_amount=D('110'))], None); self.assertEqual((result.findings[0].rule, result.zero_excess), ('revision-no-reason', D('10')))
    def test_reason_no_amount_reported(self) -> None: self.assertEqual(analyze([fee(revision_reason='rate_lock')], None).findings[0].rule, 'reason-no-amount')
    def test_rate_lock_on_creditor_loan_cost_ok(self) -> None: self.assertFalse(analyze([fee(revised_amount=D('100'), revision_reason='rate_lock')], None).findings)
    def test_rate_lock_on_lender_credit_ok(self) -> None: self.assertFalse(analyze([fee(kind='lender_credit', paid_to='broker', revised_amount=D('100'), revision_reason='rate_lock')], None).findings)
    def test_rate_lock_on_other_row_reported_uses_le(self) -> None:
        result = analyze([fee(paid_to='broker', revised_amount=D('150'), revision_reason='rate_lock', cd_amount=D('110'))], None); self.assertEqual((result.findings[0].rule, result.zero_excess), ('rate-lock-scope', D('10')))
    def test_revision_baseline_feeds_ten_percent_estimate(self) -> None: self.assertEqual(self.ten(fee(kind='recording_fee', revised_amount=D('200'), revision_reason='eligibility', cd_amount=D('220'))).ten_excess, 0)
    def test_stated_equal_ok(self) -> None: self.assertFalse(analyze([fee()], D('0')).totals)
    def test_stated_differs_reported(self) -> None: self.assertEqual(analyze([fee()], D('1')).totals[0][0], 'stated-excess-mismatch')
    def test_stated_not_given_no_line(self) -> None: self.assertFalse(analyze([fee()], None).totals)
    def test_render_no_findings(self) -> None: self.assertEqual(render([fee()], analyze([fee()], None), False), ('summary: zero-tolerance excess 0.00, ten-percent excess 0.00, total 0.00 in 1 rows\n', 0))
    def test_render_findings_totals_summary(self) -> None:
        output, code = render([fee(cd_amount=D('101'))], analyze([fee(cd_amount=D('101'))], D('0')), False); self.assertEqual(code, 1); self.assertIn('total: stated-excess-mismatch:', output); self.assertIn('zero-tolerance:', output)
    def test_render_explain_lines_first(self) -> None: self.assertTrue(render([fee(cd_amount=D('101'))], analyze([fee(cd_amount=D('101'))], None), True)[0].startswith('row 1: id: bucket: zero\n'))
    def test_explain_alone_exit_0(self) -> None: self.assertEqual(render([fee()], analyze([fee()], None), True)[1], 0)
    def test_sort_row_then_rule(self) -> None:
        result = analyze([fee(row=2, cd_amount=D('101')), fee(row=1, revised_amount=D('1'), cd_amount=D('101'))], None); self.assertEqual([(f.row, f.rule) for f in result.findings], [(1, 'revision-no-reason'), (1, 'zero-tolerance'), (2, 'zero-tolerance')])
    def test_fmt_pads_two_decimals(self) -> None: self.assertEqual([fmt(D('600')), fmt(D('499.9')), fmt(D('1.001'))], ['600.00', '499.90', '1.001'])
    def test_escape_cuts_at_40(self) -> None: self.assertEqual(escape('x' * 40 + '\n'), 'x' * 40 + '...')
    def test_render_never_prints_names(self) -> None:
        fees = parse_csv(HEADER + '\n' + ROW); self.assertNotIn('secret', render(fees, analyze(fees, None), True)[0])
