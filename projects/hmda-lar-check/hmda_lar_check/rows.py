import datetime
import re
from typing import List


def parse_rows(text: str) -> List[List[str]]:
    if not text:
        return []
    lines = text.split('\n')
    if lines[-1] == '':
        lines.pop()
    return [(line[:-1] if line.endswith('\r') else line).split('|') for line in lines]


def uli_valid(text: str) -> bool:
    remainder = 0
    for char in text.upper():
        for digit in str(int(char, 36)):
            remainder = (remainder * 10 + int(digit)) % 97
    return remainder == 1


def lei_check_ok(text: str) -> bool:
    return uli_valid(text)


def real_date(text: str) -> bool:
    if not re.match(r'\A[0-9]{8}\Z', text):
        return False
    try:
        datetime.date(int(text[:4]), int(text[4:6]), int(text[6:]))
    except ValueError:
        return False
    return True
