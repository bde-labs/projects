import re
from typing import Set, Tuple


def parse_allowlist(text: str) -> Set[Tuple[str, str]]:
    entries = set()  # type: Set[Tuple[str, str]]
    for number, line in enumerate(text.split('\n'), 1):
        if line.endswith('\r'):
            line = line[:-1]
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Za-z0-9._+-]+) ([0-9a-f]{64})', line)
        if match is None:
            raise ValueError('allowlist line {} is malformed'.format(number))
        entries.add((match.group(1), match.group(2)))
    return entries
