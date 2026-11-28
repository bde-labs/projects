import sys
from typing import Callable, List, Optional, TextIO, Tuple

from image_label_scan.load import InputError, read_source
from image_label_scan.report import render
from image_label_scan.scan import scan_text


def check_text(text: str) -> Tuple[str, int]:
    shape, findings = scan_text(text)
    return render(shape, findings)


def main(
    argv: List[str],
    stdout: TextIO,
    stderr: TextIO,
    read_bytes: Optional[Callable[[str, int], bytes]] = None,
) -> int:
    for arg in argv:
        if arg.startswith("-"):
            stderr.write("error: unknown option\n")
            return 2
    if len(argv) != 1:
        stderr.write("error: expected one FILE argument\n")
        return 2
    try:
        out, code = check_text(read_source(argv[0], read_bytes))
    except InputError as exc:
        stderr.write("error: %s\n" % exc)
        return 2
    stdout.write(out)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
