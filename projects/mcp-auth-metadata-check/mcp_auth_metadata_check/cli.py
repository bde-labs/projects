import sys
from typing import List, TextIO
from .checks import check_bundle
from .parse import BundleError, parse_bundle, read_input
from .report import render


def main(argv: List[str], stdin: TextIO, stdout: TextIO, stderr: TextIO) -> int:
    if len(argv) != 1 or (argv[0] != "-" and argv[0].startswith("-")):
        stderr.write("error: expected one input path or -\n")
        return 2
    try:
        output, code = render(check_bundle(parse_bundle(read_input(argv[0], stdin))))
    except (BundleError, OSError):
        stderr.write("error: unable to read or parse bundle\n")
        return 2
    stdout.write(output)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], sys.stdin, sys.stdout, sys.stderr))
