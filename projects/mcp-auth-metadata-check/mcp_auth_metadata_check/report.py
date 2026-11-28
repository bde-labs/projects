from typing import List, Tuple
from .checks import Finding


def render(findings: List[Finding]) -> Tuple[str, int]:
    if not findings:
        return "no findings\n", 0
    return "".join("{}: {}\n".format(item.check_id, item.detail) for item in findings), 1
