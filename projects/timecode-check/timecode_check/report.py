from typing import Tuple
from .check import Report


def render(report: Report, clip_count: int, rate: str) -> Tuple[str, int]:
    lines = report.lines + ["summary: {} findings in {} clips at {} fps".format(report.finding_count, clip_count, rate)]
    return "\n".join(lines) + "\n", 1 if report.finding_count else 0
