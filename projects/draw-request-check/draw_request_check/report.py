from typing import List, Tuple
from .check import Finding


def render(findings: List[Finding], item_count: int) -> Tuple[str, int]:
    output = []
    for finding in findings:
        prefix = 'release' if finding.line == 1000 else 'line {}'.format(finding.line)
        column = ': ' + finding.column if finding.column else ''
        output.append('{}{}: {}: {}\n'.format(prefix, column, finding.kind, finding.detail))
    output.append('summary: {} findings in {} item lines\n'.format(len(findings), item_count))
    return ''.join(output), int(bool(findings))
