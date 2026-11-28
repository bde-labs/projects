import hashlib
from dataclasses import dataclass
from typing import List, Set, Tuple
from .classify import classify

DETAILS = {'symlink': 'startup file is a symlink; not read',
           'too-large': 'file is over 1 MiB; not scanned',
           'not-utf8': 'file is not valid UTF-8; not scanned',
           'pth-import': '.pth line runs code at every Python start',
           'start-entry': '.start line names a start-up entry point',
           'unknown': 'line is not blank, comment, path or allowed',
           'allowed': 'matches allowlist entry'}
ORDER = {name: i for i, name in enumerate(('symlink', 'too-large', 'not-utf8', 'pth-import', 'start-entry', 'unknown', 'allowed'))}


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    detail: str


def scan(snapshot: 'Snapshot', allow: Set[Tuple[str, str]]) -> List[Finding]:
    findings = list(snapshot.notes)
    for path, kind, data in snapshot.files:
        if data.startswith(b'\xef\xbb\xbf'):
            data = data[3:]
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            findings.append(Finding(path, 0, 'not-utf8', DETAILS['not-utf8']))
            continue
        for number, rule, line in classify(kind, text):
            member = path
            if snapshot.wheel_prefix is not None:
                member = path[len(snapshot.wheel_prefix):]
            basename = member.rsplit('/', 1)[-1]
            digest = hashlib.sha256(line.encode('utf-8')).hexdigest()
            if rule in ('pth-import', 'start-entry') and (basename, digest) in allow:
                rule = 'allowed'
            findings.append(Finding(path, number, rule, DETAILS[rule]))
    return sorted(findings, key=lambda f: (f.path, f.line, ORDER[f.rule]))


def render(findings: List[Finding], scanned: int) -> Tuple[str, int]:
    if not findings:
        return 'no findings ({} files scanned)\n'.format(scanned), 0
    allowed = sum(f.rule == 'allowed' for f in findings)
    count = len(findings) - allowed
    lines = ['{}:{}: {}: {}\n'.format(f.path.encode('unicode_escape').decode('ascii'), f.line, f.rule, f.detail) for f in findings]
    lines.append('findings: {}, allowed: {} ({} files scanned)\n'.format(count, allowed, scanned))
    return ''.join(lines), int(count > 0)
