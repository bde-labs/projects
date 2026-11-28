from typing import List, TextIO
from .check import check_rows
from .load import InputError, parse_csv, read_text
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    paths = []  # type: List[str]
    allow = False
    for arg in argv:
        if arg == '--allow-same-instant':
            allow = True
        elif arg.startswith('-'):
            stderr.write('error: unknown option\n')
            return 2
        else:
            paths.append(arg)
    if len(paths) != 2:
        stderr.write('error: expected VINTAGES and FEATURES paths\n')
        return 2
    try:
        vintages = parse_csv(read_text(paths[0]), ['entity', 'field', 'period_end', 'value', 'available_at'])
        features = parse_csv(read_text(paths[1]), ['entity', 'decision_time', 'field', 'value'])
    except InputError as error:
        stderr.write('error: {}\n'.format(error))
        return 2
    output, code = render(check_rows(vintages, features, allow), (paths[0], paths[1]), len(vintages), len(features))
    stdout.write(output)
    return code
