from decimal import localcontext
from typing import List, Tuple
from .fees import Fee
from .tolerance import Result, bucket_of, escape, fmt


def render(fees: List[Fee], result: Result, explain: bool) -> Tuple[str, int]:
    lines = []  # type: List[str]
    if explain:
        lines.extend('row {}: {}: bucket: {}'.format(f.row, escape(f.fee_id), bucket_of(f)) for f in fees)
    lines.extend('row {}: {}: {}: {}'.format(f.row, escape(f.fee_id), f.rule, f.detail) for f in result.findings)
    lines.extend('total: {}: {}'.format(rule, detail) for rule, detail in result.totals)
    with localcontext() as context:
        context.prec = max(28, len(result.zero_excess.as_tuple().digits), len(result.ten_excess.as_tuple().digits)) + 3
        total = result.zero_excess + result.ten_excess
    lines.append('summary: zero-tolerance excess {}, ten-percent excess {}, total {} in {} rows'.format(fmt(result.zero_excess), fmt(result.ten_excess), fmt(total), len(fees)))
    return '\n'.join(lines) + '\n', int(bool(result.findings or result.totals))
