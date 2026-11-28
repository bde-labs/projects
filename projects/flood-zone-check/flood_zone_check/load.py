from typing import Callable, Optional

LIMIT = 8388608


class InputError(Exception):
    pass


def decode_text(data: bytes) -> str:
    if len(data) > LIMIT:
        raise InputError("input is too large")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("input is not valid UTF-8")


def _read_bytes(path: str, size: int) -> bytes:
    with open(path, "rb") as source:
        return source.read(size)


def read_text(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None) -> str:
    try:
        return decode_text((read_bytes or _read_bytes)(path, LIMIT + 1))
    except OSError:
        raise InputError("cannot read input")
