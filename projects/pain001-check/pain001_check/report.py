from typing import Tuple

from .check import Report


def render(report: Report) -> Tuple[str, int]:
    lines = [f"{rule}: {detail}\n" for rule, detail in report.findings]
    lines.append(f"summary: {len(report.findings)} findings in {report.payments} payments, {report.batches} batches\n")
    return "".join(lines), int(bool(report.findings))
