import re
from typing import List, TextIO
from .load import InputError, parse_runs, read_text
from .analyze import analyze
from .report import render


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    try:
        paths = []  # type: List[str]
        min_runs = 5
        seen_option = False
        i = 0
        while i < len(argv):
            arg = argv[i]
            if arg == "--min-runs":
                if seen_option:
                    raise InputError("repeated option")
                seen_option = True
                i += 1
                if i >= len(argv) or not re.match(r"^[0-9]{1,4}\Z", argv[i]) or not 1 <= int(argv[i]) <= 1000:
                    raise InputError("--min-runs needs a whole number from 1 to 1000")
                min_runs = int(argv[i])
            elif arg.startswith("-"):
                raise InputError("unknown option")
            else:
                paths.append(arg)
            i += 1
        if len(paths) != 1:
            raise InputError("expected one LOG path")
        output, code = render(analyze(parse_runs(read_text(paths[0])), min_runs))
    except InputError as error:
        stderr.write("error: %s\n" % error)
        return 2
    stdout.write(output)
    return code
