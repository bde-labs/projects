import sys
from typing import List, TextIO
from .load import InputError, load_snapshot, read_text
from .compare import compare
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    try:
        strict = False
        paths = []  # type: List[str]
        for arg in argv:
            if arg == '--strict':
                strict = True
            elif arg.startswith('-'):
                raise InputError('unknown option')
            else:
                paths.append(arg)
        if len(paths) != 2:
            raise InputError('expected PINNED and CURRENT paths')
        snapshots = []
        for label, path in zip(('pinned', 'current'), paths):
            try:
                text = read_text(path)
            except InputError as error:
                raise InputError(label + ' ' + str(error))
            snapshots.append(load_snapshot(text, label))
        output, code = render(compare(snapshots[0], snapshots[1], strict), len(snapshots[0]), len(snapshots[1]))
        stdout.write(output)
        return code
    except InputError as error:
        stderr.write('error: ' + str(error) + '\n')
        return 2
