from typing import BinaryIO, List, Optional, TextIO
from .check import analyze
from .draw import parse_csv
from .load import InputError, decode_text, read_text
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO, stdin: Optional[BinaryIO] = None) -> int:
    try:
        args = list(argv)
        program = None
        if args and args[0] == '--program':
            if len(args) < 2 or args[1] not in ('limited', 'standard'):
                raise InputError('--program must be limited or standard')
            program = args[1]
            args = args[2:]
        if any(arg.startswith('-') and arg != '-' for arg in args):
            raise InputError('unknown option')
        if len(args) != 1:
            raise InputError('expected one FILE argument')
        if args[0] == '-':
            if stdin is None:
                raise InputError('cannot read input')
            try:
                text = decode_text(stdin.read(1048577))
            except OSError:
                raise InputError('cannot read input')
        else:
            text = read_text(args[0])
        draw = parse_csv(text)
        output, result = render(analyze(draw, program), sum(1 for n in draw.rows if n != 36))
        stdout.write(output)
        return result
    except InputError as error:
        stderr.write('error: {}\n'.format(error))
        return 2
