import csv
from typing import Dict, List
from .load import InputError


def parse_csv(text: str) -> List[Dict[str, str]]:
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0] in ("", "\r"):
        raise InputError("input is empty")
    parsed = []  # type: List[List[str]]
    for line in lines:
        if line.endswith("\r"):
            line = line[:-1]
        try:
            parsed.append(next(csv.reader([line], strict=True), []))
        except csv.Error:
            raise InputError("not valid CSV")
    header = parsed[0]
    if len(set(header)) != len(header):
        raise InputError("duplicate column")
    for name in ("FLD_ZONE", "SFHA_TF"):
        if name not in header:
            raise InputError("missing column " + name)
    rows = []  # type: List[Dict[str, str]]
    for cells in parsed[1:]:
        if len(cells) != len(header):
            raise InputError("row has the wrong number of fields")
        rows.append(dict(zip(header, cells)))
    return rows
