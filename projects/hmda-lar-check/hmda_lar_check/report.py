from typing import List, Tuple
from hmda_lar_check.check import Finding


def render(path: str, findings: List[Finding], row_count: int, strict_lei: bool) -> Tuple[str, int]:
    safe_path = path.encode('unicode_escape').decode('ascii')
    warnings = sum(f.kind == 'LEI-CHECKDIGIT' for f in findings)
    failures = len(findings) - warnings
    lines = ['{}: row {}: {}: {}\n'.format(safe_path, f.row, f.kind, f.detail) for f in findings]
    lines.append('summary: {} failures, {} warnings ({} rows)\n'.format(failures, warnings, row_count))
    return ''.join(lines), int(failures > 0 or (strict_lei and warnings > 0))
