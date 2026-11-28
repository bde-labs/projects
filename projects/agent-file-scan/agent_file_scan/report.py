from typing import List, Tuple
from .rules import Finding, ORDER


def render(findings: List[Finding], scanned: int) -> Tuple[str, int]:
    if not findings:
        return 'no findings ({} files scanned)\n'.format(scanned), 0
    lines = []  # type: List[str]
    for finding in sorted(findings, key=lambda f: (f.path, f.line, ORDER[f.rule])):
        path = finding.path.encode('unicode_escape').decode('ascii')
        lines.append('{}:{}: {}: {}'.format(path, finding.line, finding.rule, finding.detail))
    lines.append('findings: {} ({} files scanned)'.format(len(findings), scanned))
    return '\n'.join(lines) + '\n', 1
