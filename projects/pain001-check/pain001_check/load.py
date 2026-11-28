from typing import Callable, Optional


class InputError(Exception):
    pass


def read_input(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None) -> bytes:
    def read_file(name: str, limit: int) -> bytes:
        with open(name, "rb") as source:
            return source.read(limit)

    try:
        data = (read_bytes or read_file)(path, 1048577)
    except OSError:
        raise InputError("cannot read input")
    if not data:
        raise InputError("input is empty")
    if len(data) > 1048576:
        raise InputError("input is too large")
    return data
