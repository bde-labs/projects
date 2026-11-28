from typing import Tuple
from .gguf import Report


def render(report: Report) -> Tuple[str, int]:
    lines = [f'{rule}: {detail}\n' for rule, detail in report.findings[:200]]
    if len(report.findings) > 200:
        lines.append(f'... {len(report.findings) - 200} more findings not shown\n')
    lines.extend(f'info {rule}: {detail}\n' for rule, detail in report.info[:200])
    if len(report.info) > 200:
        lines.append(f'... {len(report.info) - 200} more info lines not shown\n')
    lines.append(f'summary: {len(report.findings)} findings, {len(report.info)} info, {report.tensors} tensors, {report.metadata} metadata entries\n')
    return ''.join(lines), int(bool(report.findings))
