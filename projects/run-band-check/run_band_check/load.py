import json
import re
from typing import Any, Callable, Dict, List, NamedTuple, Optional


class InputError(Exception):
    pass


class Run(NamedTuple):
    task_id: str
    passed: bool
    termination: str
    tool_calls: int
    config: Dict[str, Any]


def _read_bytes(path: str, limit: int) -> bytes:
    with open(path, "rb") as source:
        return source.read(limit)


def read_text(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None) -> str:
    try:
        data = (read_bytes or _read_bytes)(path, 8388609)
    except OSError:
        raise InputError("cannot read file") from None
    if len(data) > 8388608:
        raise InputError("file is too large")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("file is not valid UTF-8") from None


def _reject_constant(value: str) -> None:
    raise ValueError("invalid constant")


def parse_runs(text: str) -> List[Run]:
    runs = []  # type: List[Run]
    seen = set()  # type: set
    for number, line in enumerate(text.split("\n"), 1):
        if line.endswith("\r"):
            line = line[:-1]
        if line == "":
            continue
        try:
            obj = json.loads(line, parse_constant=_reject_constant)
        except (ValueError, RecursionError):
            raise InputError("line %d: not valid JSON" % number) from None
        if not isinstance(obj, dict):
            raise InputError("line %d: not a JSON object" % number)
        for field in ("task_id", "run_id", "passed", "termination", "tool_calls", "config"):
            value = obj.get(field)
            if field in ("task_id", "run_id"):
                valid = isinstance(value, str) and re.match(r"^[A-Za-z0-9._-]{1,64}\Z", value) is not None
            elif field == "passed":
                valid = isinstance(value, bool)
            elif field == "termination":
                valid = isinstance(value, str)
            elif field == "tool_calls":
                valid = isinstance(value, int) and not isinstance(value, bool) and value >= 0
            else:
                valid = isinstance(value, dict)
            if not valid:
                raise InputError("line %d: missing or invalid %s" % (number, field))
        pair = (obj["task_id"], obj["run_id"])
        if pair in seen:
            raise InputError("line %d: duplicate task_id and run_id" % number)
        seen.add(pair)
        runs.append(Run(obj["task_id"], obj["passed"], obj["termination"], obj["tool_calls"], obj["config"]))
    if not runs:
        raise InputError("no runs")
    return runs
