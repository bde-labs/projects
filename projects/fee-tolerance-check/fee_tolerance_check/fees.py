import csv
import re
from decimal import Decimal
from typing import List, NamedTuple, Optional
from .load import InputError

AMOUNT = re.compile(r'\A[0-9]+(?:\.[0-9]{1,2})?\Z')
COLUMNS = ('fee_id', 'name', 'kind', 'paid_to', 'required', 'shoppable', 'on_list', 'performed', 'le_amount', 'cd_amount')
KINDS = ('loan_cost', 'recording_fee', 'transfer_tax', 'prepaid_interest', 'property_insurance', 'escrow', 'property_tax', 'lender_credit')
PAID = ('creditor', 'broker', 'affiliate', 'third_party', 'government')


class Fee(NamedTuple):
    row: int
    fee_id: str
    kind: str
    paid_to: str
    required: bool
    shoppable: bool
    on_list: str
    performed: bool
    le_amount: Optional[Decimal]
    cd_amount: Decimal
    revised_amount: Optional[Decimal]
    revision_reason: str


def _line(line: str) -> List[str]:
    try:
        return next(csv.reader([line], strict=True), [])
    except csv.Error:
        raise InputError('not valid CSV')


def parse_csv(text: str) -> List[Fee]:
    lines = text.split('\n')
    if lines[-1] == '':
        lines.pop()
    lines = [line[:-1] if line.endswith('\r') else line for line in lines]
    if not lines or not lines[0]:
        raise InputError('input is empty')
    header = _line(lines[0])
    if len(set(header)) != len(header):
        raise InputError('duplicate column')
    for name in COLUMNS:
        if name not in header:
            raise InputError('missing column ' + name)
    fees = []  # type: List[Fee]
    for row, line in enumerate(lines[1:], 1):
        cells = _line(line)
        if len(cells) != len(header):
            raise InputError('row has the wrong number of fields')
        values = dict(zip(header, cells))
        values.setdefault('revised_amount', '')
        values.setdefault('revision_reason', '')
        checks = [('fee_id', bool(values['fee_id'])), ('kind', values['kind'] in KINDS),
                  ('paid_to', values['paid_to'] in PAID), ('required', values['required'] in ('Y', 'N')),
                  ('shoppable', values['shoppable'] in ('Y', 'N')), ('on_list', values['on_list'] in ('Y', 'N', '')),
                  ('performed', values['performed'] in ('Y', 'N')),
                  ('le_amount', not values['le_amount'] or bool(AMOUNT.fullmatch(values['le_amount']))),
                  ('cd_amount', bool(AMOUNT.fullmatch(values['cd_amount']))),
                  ('revised_amount', not values['revised_amount'] or bool(AMOUNT.fullmatch(values['revised_amount'])))]
        for column, valid in checks:
            if not valid:
                raise InputError('row {}: bad {}'.format(row, column))
        fees.append(Fee(row, values['fee_id'], values['kind'], values['paid_to'], values['required'] == 'Y',
                        values['shoppable'] == 'Y', values['on_list'], values['performed'] == 'Y',
                        Decimal(values['le_amount']) if values['le_amount'] else None, Decimal(values['cd_amount']),
                        Decimal(values['revised_amount']) if values['revised_amount'] else None, values['revision_reason']))
    return fees
