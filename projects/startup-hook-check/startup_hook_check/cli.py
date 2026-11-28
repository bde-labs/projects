import os
import sys
import zipfile
import zlib
from typing import List, TextIO
from .allow import parse_allowlist
from .load import load_folder, load_wheel
from .report import render, scan


def main(argv: List[str], stdout: TextIO, stderr: TextIO) -> int:
    try:
        if len(argv) == 1:
            target = argv[0]
            allow = set()
        elif len(argv) == 3 and argv[0] == '--allow':
            target = argv[2]
            with open(argv[1], 'rb') as stream:
                allow = parse_allowlist(stream.read().decode('utf-8'))
        else:
            raise ValueError('invalid arguments')
        if not target or target.startswith('-'):
            raise ValueError('invalid target')
        if os.path.isdir(target):
            snapshot = load_folder(target)
        elif os.path.isfile(target) and target.lower().endswith('.whl'):
            with open(target, 'rb') as stream:
                snapshot = load_wheel(os.path.basename(target), stream.read())
        else:
            raise ValueError('invalid target')
        # Folder symlinks are notes but are not startup files.
        scanned = len(snapshot.files) + sum(note.detail != 'folder is a symlink; not read' for note in snapshot.notes)
        output, code = render(scan(snapshot, allow), scanned)
    except (ValueError, UnicodeDecodeError, OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, zlib.error) as error:
        stderr.write('error: {}\n'.format(' '.join(str(error).splitlines())))
        return 2
    stdout.write(output)
    return code


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:], sys.stdout, sys.stderr))
