import re
from typing import List, Tuple

PATH = re.compile(r'[A-Za-z0-9_./\\~][A-Za-z0-9_./\\:+@~ -]*')


def classify(kind: str, text: str) -> List[Tuple[int, str, str]]:
    result = []  # type: List[Tuple[int, str, str]]
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        if kind == 'start':
            result.append((number, 'start-entry', line))
        elif line.startswith(('import ', 'import\t')):
            result.append((number, 'pth-import', line))
        elif not PATH.fullmatch(line.rstrip()):
            result.append((number, 'unknown', line))
    return result
