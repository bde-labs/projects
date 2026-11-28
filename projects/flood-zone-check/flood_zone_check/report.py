from typing import List, Tuple
from .check import Finding


def render(findings: List[Finding], row_count: int) -> Tuple[str, int]:
    lines = ["row {}: {}: {}: {}\n".format(f.row, f.field, f.rule, f.detail) for f in findings]
    info = sum(f.info for f in findings)
    count = len(findings) - info
    lines.append("summary: {} findings, {} info in {} rows\n".format(count, info, row_count))
    return "".join(lines), int(count > 0)
