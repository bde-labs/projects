import io
import unittest
from typing import List, Tuple
from unittest.mock import patch
from fee_tolerance_check.cli import main

OK = 'summary: zero-tolerance excess 0.00, ten-percent excess 0.00, total 0.00 in 7 rows\n'
CFPB = ('row 4: F-04: zero-tolerance: 2050.00 is above the baseline 2000.00 by 50.00\n'
        'row 5: F-05: zero-tolerance: credit fell from 750.00 to 500.00 by 250.00\n'
        'total: ten-percent: actual 1110.00 is above 110 percent of the estimated 1000.00, which is 1100.00, by 10.00\n')
CFPB_SUM = 'summary: zero-tolerance excess 300.00, ten-percent excess 10.00, total 310.00 in 5 rows\n'
BAD = ('row 1: F-01: revision-no-reason: revised amount has no allowed reason\n'
       'row 2: F-02: reason-no-amount: reason given but no revised amount\n'
       'row 3: F-03: rate-lock-scope: rate_lock applies only to loan costs paid to the creditor and to lender credits\n'
       'row 4: F-04: zero-tolerance: 90.00 is above the baseline 80.00 by 10.00\n'
       'row 5: F-05: revision-no-reason: revised amount has no allowed reason\n'
       'total: ten-percent: actual 130.00 is above 110 percent of the estimated 100.00, which is 110.00, by 20.00\n')
BAD_SUM = 'summary: zero-tolerance excess 10.00, ten-percent excess 20.00, total 30.00 in 12 rows\n'
EXPLAIN = ('row 1: F-01: bucket: zero\nrow 2: F-02: bucket: zero\nrow 3: F-03: bucket: zero\nrow 4: F-04: bucket: zero\nrow 5: F-05: bucket: zero\nrow 6: F-06: bucket: unlimited\nrow 7: F-07: bucket: unlimited\nrow 8: F-08: bucket: zero\nrow 9: F-09: bucket: unlimited\nrow 10: F-10: bucket: ten_percent\nrow 11: F-11: bucket: ten_percent\nrow 12: F-12: bucket: unlimited\n')


class CliTests(unittest.TestCase):
    def run_cli(self, args: List[str], data: bytes = b'') -> Tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = main(args, out, err, io.BytesIO(data))
        return code, out.getvalue(), err.getvalue()
    def test_cli_ok_exit_0(self) -> None: self.assertEqual(self.run_cli(['samples/ok.csv']), (0, OK, ''))
    def test_cli_cfpb_exit_1(self) -> None: self.assertEqual(self.run_cli(['samples/cfpb-examples.csv']), (1, CFPB + CFPB_SUM, ''))
    def test_cli_cfpb_stated_310_exact(self) -> None: self.assertEqual(self.run_cli(['--stated-excess', '310.00', 'samples/cfpb-examples.csv']), (1, CFPB + CFPB_SUM, ''))
    def test_cli_cfpb_stated_300_exact(self) -> None: self.assertEqual(self.run_cli(['--stated-excess', '300.00', 'samples/cfpb-examples.csv']), (1, CFPB + 'total: stated-excess-mismatch: stated 300.00 but the computed total excess is 310.00\n' + CFPB_SUM, ''))
    def test_cli_bad_explain_exact(self) -> None: self.assertEqual(self.run_cli(['--explain', 'samples/bad.csv']), (1, EXPLAIN + BAD + BAD_SUM, ''))
    def test_cli_bad_stated_25_exact(self) -> None: self.assertEqual(self.run_cli(['--stated-excess', '25.00', 'samples/bad.csv']), (1, BAD + 'total: stated-excess-mismatch: stated 25.00 but the computed total excess is 30.00\n' + BAD_SUM, ''))
    def test_cli_stdin_dash(self) -> None:
        with open('samples/ok.csv', 'rb') as source: data = source.read()
        self.assertEqual(self.run_cli(['-'], data), (0, OK, ''))
    def test_cli_stated_missing_value(self) -> None: self.assertEqual(self.run_cli(['--stated-excess']), (2, '', 'error: --stated-excess needs an amount like 12.50\n'))
    def test_cli_stated_bad_amount(self) -> None: self.assertEqual(self.run_cli(['--stated-excess', '-1', 'x']), (2, '', 'error: --stated-excess needs an amount like 12.50\n'))
    def test_cli_no_file(self) -> None: self.assertEqual(self.run_cli([]), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_two_files(self) -> None: self.assertEqual(self.run_cli(['x', 'y']), (2, '', 'error: expected one FILE argument\n'))
    def test_cli_unknown_option(self) -> None: self.assertEqual(self.run_cli(['--other']), (2, '', 'error: unknown option\n'))
    def test_cli_missing_file(self) -> None: self.assertEqual(self.run_cli(['samples/missing.csv']), (2, '', 'error: cannot read input\n'))
    def test_cli_bad_row_value_exit_2(self) -> None:
        with patch('fee_tolerance_check.cli.read_text', return_value='fee_id,name,kind,paid_to,required,shoppable,on_list,performed,le_amount,cd_amount\nid,name,bad,creditor,Y,N,,Y,1,1'):
            self.assertEqual(self.run_cli(['x']), (2, '', 'error: row 1: bad kind\n'))
    def test_cli_empty_stdout_on_error(self) -> None: self.assertEqual(self.run_cli(['-'], b'\xff')[1:], ('', 'error: input is not valid UTF-8\n'))
