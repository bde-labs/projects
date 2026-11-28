from dataclasses import dataclass
from typing import List, Tuple


@dataclass(frozen=True)
class Result:
    name: str
    expected: str
    actual: str
    output: str


def format_results(results: List[Result]) -> Tuple[str, int]:
    lines = []
    mismatches = 0
    for result in results:
        matched = result.actual == result.expected
        lines.append('{}: expected {}, got {}: {}'.format(result.name, result.expected, result.actual, 'ok' if matched else 'MISMATCH'))
        if not matched:
            mismatches += 1
            if result.output:
                lines.append('{} output (last 20 lines):'.format(result.name))
                lines.extend(result.output.splitlines()[-20:])
    lines.append('{} controls, {} mismatched'.format(len(results), mismatches))
    return '\n'.join(lines), int(mismatches > 0)
