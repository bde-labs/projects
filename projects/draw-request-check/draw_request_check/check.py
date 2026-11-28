import re
from decimal import Decimal, ROUND_HALF_UP, MAX_EMAX, MIN_EMIN, localcontext
from typing import Dict, List, NamedTuple, Optional
from .draw import Draw, money


class Finding(NamedTuple):
    line: int
    kind: str
    column: str
    detail: str


ORDER = ('request-cap', 'adjusted-not-above-request', 'first-draw-previous', 'previous-missing', 'draw-count', 'waived-not-complete', 'totals', 'holdback', 'net-due', 'total-this-draw', 'bad-value')


def fmt(value: Decimal) -> str:
    with localcontext() as context:
        context.prec = max(context.prec, len(value.as_tuple().digits))
        context.Emax = MAX_EMAX
        context.Emin = MIN_EMIN
        result = format(value.normalize(), 'f')
    if '.' not in result:
        return result + '.00'
    return result + '0' * max(0, 2 - len(result.split('.')[1]))


def analyze(draw: Draw, program: Optional[str]) -> List[Finding]:
    # The sum of input lengths bounds the digits needed for products and sums.
    size = sum(len(value) for row in draw.rows.values() for value in row.values())
    if draw.release is not None:
        size += sum(len(value) for value in draw.release.values())
    with localcontext() as context:
        context.prec = max(context.prec, size + 20)
        context.Emax = MAX_EMAX
        context.Emin = MIN_EMIN
        return _analyze(draw, program)


def _analyze(draw: Draw, program: Optional[str]) -> List[Finding]:
    findings: List[Finding] = []
    items: Dict[int, Dict[str, Optional[Decimal]]] = {}
    waived: Dict[int, str] = {}

    def add(line: int, kind: str, column: str, detail: str) -> None:
        findings.append(Finding(line, kind, column, detail))

    for number, row in draw.rows.items():
        if number == 36:
            continue
        values: Dict[str, Optional[Decimal]] = {}
        for column in ('estimate', 'previous', 'request', 'contract', 'adjusted'):
            raw = row.get(column, '').strip()
            value = money(raw) if raw else None
            if value is None and (raw or column in ('estimate', 'request')):
                add(number, 'bad-value', column, 'not a money amount')
            values[column] = value
        pct = row['pct_complete'].strip()
        values['pct_complete'] = Decimal(pct) if re.fullmatch(r'\A(?:100(?:\.0+)?|[0-9]{1,2}(?:\.[0-9]+)?)\Z', pct) else None
        if values['pct_complete'] is None:
            add(number, 'bad-value', 'pct_complete', 'not a percent from 0 to 100')
        raw_draw = row['draw_number'].strip()
        dn = raw_draw if re.fullmatch(r'\A[1-9][0-9]*\Z', raw_draw) else None
        if dn is None:
            add(number, 'bad-value', 'draw_number', 'not a whole number of 1 or more')
        w = row.get('waived', '').strip()
        if w not in ('', 'Y'):
            add(number, 'bad-value', 'waived', 'not Y or empty')
        waived[number] = w
        items[number] = values
        estimate, contract, previous, request, adjusted, percent = (values[x] for x in ('estimate', 'contract', 'previous', 'request', 'adjusted', 'pct_complete'))
        if estimate is not None and request is not None and percent is not None and (not row.get('contract', '').strip() or contract is not None) and (not row['previous'].strip() or previous is not None):
            base = min(estimate, contract) if contract is not None else estimate
            cap = percent * base / Decimal(100)
            total = (previous or Decimal(0)) + request
            if total > cap:
                add(number, 'request-cap', 'request', 'previous plus request is {} but the cap is {}'.format(fmt(total), fmt(cap)))
        if adjusted is not None and request is not None and adjusted > request:
            add(number, 'adjusted-not-above-request', 'adjusted', 'adjusted {} is above request {}'.format(fmt(adjusted), fmt(request)))
        if dn == '1' and previous is not None and previous != 0:
            add(number, 'first-draw-previous', 'previous', 'draw 1 has a previous amount')
        if dn is not None and dn != '1' and not row['previous'].strip() and percent is not None and percent != 0:
            add(number, 'previous-missing', 'previous', 'draw {} has no previous amount but the work is not 0 percent complete'.format(dn))
        limit = {'limited': 4, 'standard': 5}.get(program or '')
        if dn is not None and limit is not None and (len(dn) > 1 or dn > str(limit)):
            add(number, 'draw-count', 'draw_number', 'draw {} is above the {} allowed for {}'.format(dn, limit, program))
        if w == 'Y' and percent is not None and percent != 100:
            add(number, 'waived-not-complete', 'waived', 'waived line is not 100 percent complete')

    def accepted(number: int) -> Optional[Decimal]:
        row = draw.rows[number]
        v = items[number]
        if v['request'] is None or (row.get('adjusted', '').strip() and v['adjusted'] is None):
            return None
        return v['adjusted'] if row.get('adjusted', '').strip() else v['request']

    amounts = {n: accepted(n) for n in items}
    all_amounts = all(v is not None for v in amounts.values())
    totals = draw.rows.get(36)
    if totals is None:
        add(36, 'totals', '', 'line 36 is missing')
    else:
        columns = ['estimate', 'previous', 'request']
        if any(draw.rows[n].get('adjusted', '').strip() and items[n]['adjusted'] is not None for n in items):
            columns.append('adjusted')
        for column in columns:
            value = money(totals.get(column, ''))
            if value is None:
                add(36, 'bad-value', column, 'not a money amount')
                continue
            if column == 'adjusted':
                valid = all_amounts
                summed = sum((v for v in amounts.values() if v is not None), Decimal(0))
            else:
                valid = all(items[n][column] is not None or (column == 'previous' and not draw.rows[n]['previous'].strip()) for n in items)
                summed = sum((items[n][column] or Decimal(0) for n in items), Decimal(0))
            if valid and value != summed:
                add(36, 'totals', column, 'line 36 is {} but lines 1 to 35 sum to {}'.format(fmt(value), fmt(summed)))
    if draw.release is not None:
        release = {key: money(value) for key, value in draw.release.items()}
        for key, value in release.items():
            if value is None:
                add(1000, 'bad-value', key, 'not a money amount')
        total, holdback, net = (release[k] for k in ('total_this_draw', 'holdback', 'net_due'))
        if total is not None and all_amounts:
            summed = sum((v for v in amounts.values() if v is not None), Decimal(0))
            if total != summed:
                add(1000, 'total-this-draw', 'total_this_draw', 'release total is {} but the accepted amounts sum to {}'.format(fmt(total), fmt(summed)))
        if total is not None and holdback is not None:
            hi = (total * Decimal('0.10')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            if 'Y' not in waived.values():
                if holdback != hi:
                    add(1000, 'holdback', 'holdback', 'holdback {} is not 10 percent of {}, which is {}'.format(fmt(holdback), fmt(total), fmt(hi)))
            elif all_amounts:
                lo = (sum((amounts[n] for n in items if waived[n] != 'Y' and amounts[n] is not None), Decimal(0)) * Decimal('0.10')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                if not lo <= holdback <= hi:
                    add(1000, 'holdback', 'holdback', 'holdback {} is outside {} to {}'.format(fmt(holdback), fmt(lo), fmt(hi)))
        if total is not None and holdback is not None and net is not None and net != total - holdback:
            add(1000, 'net-due', 'net_due', 'net due {} is not total {} minus holdback {}'.format(fmt(net), fmt(total), fmt(holdback)))
    return sorted(findings, key=lambda f: (f.line, ORDER.index(f.kind), f.column, f.detail))
