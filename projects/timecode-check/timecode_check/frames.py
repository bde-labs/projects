import re
from typing import Dict, List, NamedTuple, Optional, Tuple

RATES = {"23.976": (24, 0), "24": (24, 0), "25": (25, 0), "29.97": (30, 2), "30": (30, 0), "50": (50, 0), "59.94": (60, 4), "60": (60, 0)}  # type: Dict[str, Tuple[int, int]]
SHAPE = re.compile(r"\A([0-9]{2}):([0-9]{2}):([0-9]{2})([:;])([0-9]{2})\Z")


class Cell(NamedTuple):
    findings: List[Tuple[str, str]]
    separator: Optional[str]
    frame: Optional[int]


def to_frames(cell: str, rate: str) -> Cell:
    match = SHAPE.match(cell)
    if not match:
        return Cell([("bad-field", "not a timecode shape")], None, None)
    hh, mm, ss, separator, ff = match.groups()
    h, m, s, f = int(hh), int(mm), int(ss), int(ff)
    nominal, drop = RATES[rate]
    findings = []  # type: List[Tuple[str, str]]
    for invalid, detail in ((h > 23, "hours " + hh + " is above 23"), (m > 59, "minutes " + mm + " is above 59"), (s > 59, "seconds " + ss + " is above 59"), (f >= nominal, "frames " + ff + " is not below " + str(nominal))):
        if invalid:
            findings.append(("bad-field", detail))
    if findings:
        return Cell(findings, separator, None)
    if separator == ";" and not drop:
        return Cell([("df-separator-on-integer-rate", "';' is used at " + rate + " fps, which has no drop-frame")], separator, None)
    if separator == ";" and s == 0 and f < drop and m % 10 != 0:
        return Cell([("nonexistent-df-label", "label " + cell + " does not exist at " + rate + " fps")], separator, None)
    frame = (h * 3600 + m * 60 + s) * nominal + f
    if separator == ";":
        minutes = 60 * h + m
        frame -= drop * (minutes - minutes // 10)
    return Cell([], separator, frame)
