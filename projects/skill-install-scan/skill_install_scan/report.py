from typing import List, NamedTuple, Tuple


class Finding(NamedTuple):
    path: str
    line: int
    pattern: str
    third: str


ORDER = ('not-scanned', 'pipe-to-shell', 'sudo-install', 'install-from-url', 'download-to-file')


def scan(snapshot: 'Snapshot') -> List[Finding]:
    from .patterns import find_findings
    findings = list(snapshot.notes)
    for path, kind, text in snapshot.files:
        findings.extend(find_findings(path, text, kind))
    return sorted(findings, key=lambda f: (f.path, f.line, ORDER.index(f.pattern)))


def render(findings: List[Finding]) -> Tuple[str, int]:
    if not findings:
        return 'no risky install instructions\n', 0
    ordered = sorted(findings, key=lambda f: (f.path, f.line, ORDER.index(f.pattern)))
    return ''.join('{}:{}: {}: {}\n'.format(f.path.encode('unicode_escape').decode('ascii'), f.line, f.pattern, f.third) for f in ordered), 1
