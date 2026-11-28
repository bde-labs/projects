import sys
from typing import BinaryIO, List, Optional, TextIO
from .gguf import analyze
from .load import InputError, read_header, read_hex
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO, stdin: Optional[BinaryIO] = None) -> int:
    is_hex = False
    paths: List[str] = []
    for arg in argv:
        if arg == '--hex' and not is_hex:
            is_hex = True
        elif arg.startswith('-') and arg != '-':
            stderr.write('error: unknown option\n')
            return 2
        elif arg == '-':
            stderr.write('error: stdin is not supported\n')
            return 2
        elif paths:
            stderr.write('error: expected one FILE argument\n')
            return 2
        else:
            paths.append(arg)
    if len(paths) != 1:
        stderr.write('error: expected one FILE argument\n')
        return 2
    if paths[0] == '-':
        stderr.write('error: stdin is not supported\n')
        return 2
    try:
        if is_hex:
            data = read_hex(paths[0])
            size = len(data)
        else:
            data, size = read_header(paths[0])
    except InputError as error:
        stderr.write(f'error: {error}\n')
        return 2
    output, code = render(analyze(data, size))
    stdout.write(output)
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr, sys.stdin.buffer))
