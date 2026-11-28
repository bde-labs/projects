"""Command-line interface for figure evidence checks."""

import json
from pathlib import Path
import sys
from .checker import check


def reject_constant(value: str) -> None:
    raise ValueError('Invalid JSON constant')


def main(argv: list[str] | None = None, pages_data: dict[str, str] | None = None,
         answers_data: list[object] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or any(arg.startswith('-') for arg in args):
        print('Usage: python3 -m figure_evidence_check.cli PAGES ANSWERS', file=sys.stderr)
        return 2
    try:
        pages = pages_data if pages_data is not None else json.loads(
            Path(args[0]).read_text(encoding='utf-8'), parse_constant=reject_constant)
        answers = answers_data if answers_data is not None else json.loads(
            Path(args[1]).read_text(encoding='utf-8'), parse_constant=reject_constant)
        if (not isinstance(pages, dict)
                or not all(isinstance(k, str) and isinstance(v, str) for k, v in pages.items())
                or not isinstance(answers, list)):
            raise ValueError('Invalid input structure')
    except (OSError, UnicodeError, ValueError, RecursionError):
        print('Error: invalid or unreadable input', file=sys.stderr)
        return 2
    counts = {'pass': 0, 'fail': 0, 'ambiguous': 0}
    for index, answer in enumerate(answers, 1):
        verdict = check(answer, pages)
        print(f'{index}: {verdict}')
        counts[verdict.split(':', 1)[0]] += 1
    print(f"Summary: {counts['pass']} pass, {counts['fail']} fail, {counts['ambiguous']} ambiguous")
    return int(counts['fail'] > 0 or counts['ambiguous'] > 0)


if __name__ == '__main__':
    sys.exit(main())
