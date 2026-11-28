import os
import sys
from typing import List, TextIO
from .load import SkillFolderError, load_skill
from .report import render, scan


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    try:
        if len(argv) != 1 or argv[0].startswith('-'):
            raise ValueError('expected one target directory')
        if not os.path.isdir(argv[0]):
            raise ValueError('target is not a directory: {}'.format(argv[0]))
        output, code = render(scan(load_skill(argv[0])))
    except (ValueError, SkillFolderError, OSError) as error:
        stderr.write('error: {}\n'.format(str(error).replace('\n', '\\n').replace('\r', '\\r')))
        return 2
    stdout.write(output)
    return code


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:], sys.stdout, sys.stderr))
