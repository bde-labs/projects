from typing import List, Tuple
from .check import Finding


def render(findings: List[Finding], paths: Tuple[str, str], v_count: int, f_count: int) -> Tuple[str, int]:
    counts = '({} vintage rows, {} feature rows)\n'.format(v_count, f_count)
    if not findings:
        return 'no findings ' + counts, 0
    lines = ['{}:{}: {}: {}\n'.format(paths[f.file_index].encode('unicode_escape').decode('ascii'), f.row, f.kind, f.reason) for f in findings]
    return ''.join(lines) + 'findings: {} '.format(len(findings)) + counts, 1
