import os.path
import re
from typing import Callable, Optional, Tuple


class InputError(Exception):
    pass


def decode_text(data: bytes) -> str:
    if len(data) > 1048576:
        raise InputError('input is too large')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise InputError('input is not valid UTF-8')


def decode_hex(text: str) -> bytes:
    text = ''.join(line for line in text.split('\n') if not line.startswith('#'))
    text = text.replace(' ', '').replace('\t', '').replace('\r', '')
    if re.match(r'\A(?:[0-9a-fA-F]{2})*\Z', text) is None:
        raise InputError('not valid hex')
    if not text:
        raise InputError('input is empty')
    return bytes.fromhex(text)


def _read(path: str, limit: int) -> bytes:
    with open(path, 'rb') as source:
        return source.read(limit)


def read_hex(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None) -> bytes:
    try:
        data = (read_bytes or _read)(path, 1048577)
    except OSError:
        raise InputError('cannot read input')
    return decode_hex(decode_text(data))


def read_header(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None,
                file_size: Optional[Callable[[str], int]] = None) -> Tuple[bytes, int]:
    try:
        data = (read_bytes or _read)(path, 67108864)
        size = (file_size or os.path.getsize)(path)
    except OSError:
        raise InputError('cannot read input')
    if size == 0:
        raise InputError('input is empty')
    return data, size
