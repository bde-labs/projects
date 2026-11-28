"""Command line entry point."""
import sys
from typing import BinaryIO, List, TextIO
from .checker import check_document
from .reader import InputError, read_document


def main(argv: List[str], stdin: BinaryIO, stdout: TextIO, stderr: TextIO) -> int:
    if len(argv) != 1 or (argv[0].startswith("-") and argv[0] != "-"):
        print("error: expected one input path or -", file=stderr)
        return 2
    try:
        root = read_document(argv[0], stdin)
    except InputError as error:
        print("error: {}".format(error), file=stderr)
        return 2
    problems, count = check_document(root)
    for problem in problems:
        print(problem, file=stdout)
    if problems:
        print("FAIL: {} problem(s) in {} instance(s)".format(len(problems), count), file=stdout)
        return 1
    print("PASS: {} instance(s)".format(count), file=stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], sys.stdin.buffer, sys.stdout, sys.stderr))
