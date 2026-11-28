import sys
from typing import BinaryIO, List, Optional, TextIO
from .check import analyze
from .clips import parse_clips
from .frames import RATES
from .load import InputError, decode_text, read_text
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO, stdin: Optional[BinaryIO] = None) -> int:
    def error(message: str) -> int:
        stderr.write("error: " + message + "\n")
        return 2
    if "--rate" not in argv:
        return error("--rate is required")
    index = argv.index("--rate")
    if index == len(argv) - 1:
        return error("--rate needs a value")
    rate = argv[index + 1]
    if rate not in RATES:
        return error("--rate must be one of " + ", ".join(RATES))
    rest = argv[:index] + argv[index + 2:]
    files = [arg for arg in rest if not arg.startswith("-") or arg == "-"]
    if len(files) != 1:
        return error("expected one FILE argument")
    if len(files) != len(rest):
        return error("unknown option")
    try:
        if files[0] == "-":
            source = stdin if stdin is not None else sys.stdin.buffer
            text = decode_text(source.read(1048577))
        else:
            text = read_text(files[0])
        clips = parse_clips(text)
    except (InputError, OSError) as exc:
        return error(str(exc) if isinstance(exc, InputError) else "cannot read input")
    output, code = render(analyze(clips, rate), len(clips), rate)
    stdout.write(output)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr, sys.stdin.buffer))
