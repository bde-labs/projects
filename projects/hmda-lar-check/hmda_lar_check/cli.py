from typing import List, TextIO
from hmda_lar_check.load import InputError, read_text
from hmda_lar_check.rows import parse_rows
from hmda_lar_check.check import check_rows
from hmda_lar_check.report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    paths = []  # type: List[str]
    strict = False
    for arg in argv:
        if arg == '--strict-lei':
            strict = True
        elif arg.startswith('-'):
            stderr.write('error: unknown option\n')
            return 2
        else:
            paths.append(arg)
    if len(paths) != 1:
        stderr.write('error: expected one FILE path\n')
        return 2
    try:
        rows = parse_rows(read_text(paths[0]))
    except InputError as error:
        stderr.write('error: {}\n'.format(error))
        return 2
    if not rows:
        stderr.write('error: file has no rows\n')
        return 2
    output, code = render(paths[0], check_rows(rows), len(rows), strict)
    stdout.write(output)
    return code
