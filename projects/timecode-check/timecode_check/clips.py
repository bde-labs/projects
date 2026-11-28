import csv
from typing import List, NamedTuple
from .load import InputError


class Clip(NamedTuple):
    row: int
    clip: str
    start: str
    end: str


def escape(value: str) -> str:
    return value[:40].encode("unicode_escape").decode("ascii") + ("..." if len(value) > 40 else "")


def parse_clips(text: str) -> List[Clip]:
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    lines = [line[:-1] if line.endswith("\r") else line for line in lines]
    if not lines or not lines[0]:
        raise InputError("input is empty")
    def fields(line: str) -> List[str]:
        try:
            return next(csv.reader([line], strict=True), [])
        except csv.Error:
            raise InputError("not valid CSV")
    header = fields(lines[0])
    if len(set(header)) != len(header):
        raise InputError("duplicate column")
    for name in ("clip", "start", "end"):
        if name not in header:
            raise InputError("missing column " + name)
    clips = []  # type: List[Clip]
    for row, line in enumerate(lines[1:], 1):
        cells = fields(line)
        if len(cells) != len(header):
            raise InputError("row has the wrong number of fields")
        name = cells[header.index("clip")]
        clips.append(Clip(row, escape(name) if name else "-", cells[header.index("start")], cells[header.index("end")]))
    return clips
