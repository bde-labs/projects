import sys
from typing import BinaryIO, List, Optional, TextIO

from .check import analyze
from .load import InputError, read_input
from .parse import parse_pain
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO, stdin: Optional[BinaryIO] = None) -> int:
    try:
        for index, arg in enumerate(argv):
            if arg.startswith("-") and arg != "-":
                raise InputError("unknown option")
            if index > 0:
                raise InputError("expected one FILE argument")
        if len(argv) != 1:
            raise InputError("expected one FILE argument")
        data = (stdin if stdin is not None else sys.stdin.buffer).read(1048577) if argv[0] == "-" else read_input(argv[0])
        output, code = render(analyze(parse_pain(data)))
    except InputError as error:
        stderr.write(f"error: {error}\n")
        return 2
    stdout.write(output)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr, sys.stdin.buffer))
