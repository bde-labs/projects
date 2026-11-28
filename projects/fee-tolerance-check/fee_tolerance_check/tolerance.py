from decimal import Decimal, ROUND_CEILING, localcontext
from typing import List, NamedTuple, Optional, Tuple
from .fees import Fee


def fmt(value: Decimal) -> str:
    with localcontext() as context:
        context.prec = max(28, len(value.as_tuple().digits))
        text = format(value.normalize(), 'f')
    if '.' not in text:
        return text + '.00'
    return text + '0' * max(0, 2 - len(text.split('.')[1]))


def escape(value: str) -> str:
    return value[:40].encode('unicode_escape').decode('ascii') + ('...' if len(value) > 40 else '')


def bucket_of(fee: Fee) -> str:
    if fee.kind in ('prepaid_interest', 'property_insurance', 'escrow', 'property_tax'):
        return 'unlimited'
    if fee.kind == 'recording_fee':
        return 'ten_percent'
    if fee.kind in ('transfer_tax', 'lender_credit') or fee.paid_to in ('creditor', 'broker', 'affiliate'):
        return 'zero'
    if fee.paid_to == 'government' or not fee.required:
        return 'unlimited'
    if not fee.shoppable:
        return 'zero'
    return 'unlimited' if fee.on_list == 'N' else 'ten_percent'


class Finding(NamedTuple):
    row: int
    fee_id: str
    rule: str
    detail: str


class Result(NamedTuple):
    findings: List[Finding]
    totals: List[Tuple[str, str]]
    zero_excess: Decimal
    ten_excess: Decimal


def analyze(fees: List[Fee], stated: Optional[Decimal]) -> Result:
    amounts = [amount for fee in fees for amount in (fee.le_amount, fee.cd_amount, fee.revised_amount) if amount is not None]
    if stated is not None:
        amounts.append(stated)
    precision = max([28] + [len(amount.as_tuple().digits) + abs(amount.as_tuple().exponent) for amount in amounts])
    with localcontext() as context:
        context.prec = precision + len(str(len(fees) + 1)) + 10
        return _analyze(fees, stated)


def _analyze(fees: List[Fee], stated: Optional[Decimal]) -> Result:
    findings = []  # type: List[Finding]
    totals = []  # type: List[Tuple[str, str]]
    zero = Decimal(0)
    estimate = Decimal(0)
    actual = Decimal(0)
    reasons = ('changed_circumstance', 'eligibility', 'consumer_request', 'rate_lock', 'expiration', 'construction_delay')
    for fee in fees:
        baseline = fee.le_amount if fee.le_amount is not None else Decimal(0)
        rule, detail = '', ''
        if fee.revised_amount is not None:
            if fee.revision_reason not in reasons:
                rule, detail = 'revision-no-reason', 'revised amount has no allowed reason'
            elif fee.revision_reason == 'rate_lock' and not ((fee.kind == 'loan_cost' and fee.paid_to == 'creditor') or fee.kind == 'lender_credit'):
                rule, detail = 'rate-lock-scope', 'rate_lock applies only to loan costs paid to the creditor and to lender credits'
            else:
                baseline = fee.revised_amount
        elif fee.revision_reason:
            rule, detail = 'reason-no-amount', 'reason given but no revised amount'
        if rule:
            findings.append(Finding(fee.row, fee.fee_id, rule, detail))
        bucket = bucket_of(fee)
        if bucket == 'zero':
            excess = baseline - fee.cd_amount if fee.kind == 'lender_credit' else fee.cd_amount - baseline
            if excess > 0:
                zero += excess
                if fee.kind == 'lender_credit':
                    detail = 'credit fell from {} to {} by {}'.format(fmt(baseline), fmt(fee.cd_amount), fmt(excess))
                else:
                    detail = '{} is above the baseline {} by {}'.format(fmt(fee.cd_amount), fmt(baseline), fmt(excess))
                findings.append(Finding(fee.row, fee.fee_id, 'zero-tolerance', detail))
        elif bucket == 'ten_percent':
            if fee.performed:
                estimate += baseline
            actual += fee.cd_amount
    limit = estimate * Decimal('1.10')
    ten = Decimal(0)
    if actual > limit:
        ten = (actual - limit).quantize(Decimal('0.01'), rounding=ROUND_CEILING)
        totals.append(('ten-percent', 'actual {} is above 110 percent of the estimated {}, which is {}, by {}'.format(fmt(actual), fmt(estimate), fmt(limit), fmt(ten))))
    if stated is not None and stated != zero + ten:
        totals.append(('stated-excess-mismatch', 'stated {} but the computed total excess is {}'.format(fmt(stated), fmt(zero + ten))))
    order = {'revision-no-reason': 0, 'reason-no-amount': 1, 'rate-lock-scope': 2, 'zero-tolerance': 3}
    findings.sort(key=lambda item: (item.row, order[item.rule], item.fee_id, item.detail))
    return Result(findings, totals, zero, ten)
