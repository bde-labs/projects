from typing import Tuple
from .compare import Result


def render(result: Result, p: int, c: int) -> Tuple[str, int]:
    lines = result.findings + result.warnings
    lines.append(f'summary: {len(result.findings)} findings, {len(result.warnings)} warnings ({p} pinned tools, {c} current tools)')
    return '\n'.join(lines) + '\n', int(bool(result.findings))
