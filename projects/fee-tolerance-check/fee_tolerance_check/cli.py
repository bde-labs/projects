from decimal import Decimal
from typing import BinaryIO, List, Optional, TextIO
from .fees import AMOUNT, parse_csv
from .load import InputError, decode_text, read_text
from .report import render
from .tolerance import analyze


def main(argv: List[str], stdout: TextIO, stderr: TextIO, stdin: Optional[BinaryIO] = None) -> int:
    try:
        files = []  # type: List[str]
        explain = False
        stated = None  # type: Optional[Decimal]
        i = 0
        while i < len(argv):
            arg = argv[i]
            if arg == '--explain':
                explain = True
            elif arg == '--stated-excess':
                i += 1
                if i >= len(argv) or not AMOUNT.fullmatch(argv[i]):
                    raise InputError('--stated-excess needs an amount like 12.50')
                stated = Decimal(argv[i])
            elif arg.startswith('-') and arg != '-':
                raise InputError('unknown option')
            else:
                files.append(arg)
            i += 1
        if len(files) != 1:
            raise InputError('expected one FILE argument')
        if files[0] == '-':
            if stdin is None:
                raise InputError('cannot read input')
            try:
                text = decode_text(stdin.read(1048577))
            except OSError:
                raise InputError('cannot read input')
        else:
            text = read_text(files[0])
        fees = parse_csv(text)
        output, code = render(fees, analyze(fees, stated), explain)
        stdout.write(output)
        return code
    except InputError as error:
        stderr.write('error: {}\n'.format(error))
        return 2
